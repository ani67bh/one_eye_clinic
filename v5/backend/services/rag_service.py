import logging
import os
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi
from services.trace_service import trace_rag
from services import cost_service

_log = logging.getLogger(__name__)

DB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../chroma_db"))

# ── Routing keyword maps ──────────────────────────────────────────────────────

_PATIENT_KW = [
    "patient", "who has", "which patient", "medical notes", "condition", "diagnosis",
    "history", "allergy", "prescribed", "retinopathy", "cataract", "myopia",
    "glaucoma", "conjunctivitis", "diabetic", "hba1c", "surgery", "serious",
    "critical", "urgent", "worst", "sickest", "priority", "attention", "concern",
    "all patients", "compare", "everyone", "each patient", "priya", "arjun",
    "sunita", "rahul", "sharma", "mehta", "verma", "nair",
]

_POLICY_KW = [
    "policy", "cancellation", "cancel", "fee", "cost", "price", "hours",
    "open", "close", "rules", "refund", "reschedule", "book", "appointment",
    "walk-in", "insurance", "payment", "emergency",
]

_MEDICAL_KW = [
    "what is", "what are", "what causes", "how does", "how is", "symptoms",
    "treatment", "cure", "prevent", "diagnosis", "disease", "condition",
    "explain", "define", "difference between", "types of", "signs of",
]

COMPARATIVE_KW = [
    "serious", "critical", "urgent", "worst", "most", "sickest", "priority",
    "attention", "concern", "all patients", "which patient", "compare",
    "summary", "overview", "list", "everyone", "each patient",
]


_MEDICAL_OPENERS = ["what is", "what are", "what causes", "what cause",
                    "how does", "how do", "how is", "why does", "why do",
                    "explain", "define", "describe", "tell me about",
                    "symptoms of", "treatment for", "difference between"]


def _classify(question: str) -> str:
    q = question.lower()
    patient_score = sum(1 for kw in _PATIENT_KW if kw in q)
    policy_score  = sum(1 for kw in _POLICY_KW  if kw in q)
    medical_score = sum(1 for kw in _MEDICAL_KW if kw in q)

    # Explicit patient name keywords (not disease names — those also appear in
    # general medical questions like "What is glaucoma?")
    _NAME_KW = ["priya", "arjun", "sunita", "rahul",
                "sharma", "mehta", "verma", "nair"]
    has_patient_name = any(n in q for n in _NAME_KW)

    # Boost medical score when question uses an educational opener,
    # but NOT when a specific patient name is present — "What is Priya's
    # condition?" is a patient record lookup, not general medical education.
    if policy_score == 0 and not has_patient_name and any(op in q for op in _MEDICAL_OPENERS):
        medical_score += 2

    best = max(patient_score, policy_score, medical_score)
    if best == 0:
        return "general"
    if policy_score == best:
        return "policy"
    # Named patient wins over medical on a tie — an explicit name signals
    # a specific patient record lookup, not general medical education.
    if has_patient_name and patient_score == best:
        return "patient"
    if medical_score == best:
        return "medical"
    if patient_score == best:
        return "patient"
    return "general"


def _is_comparative(question: str) -> bool:
    q = question.lower()
    return any(kw in q for kw in COMPARATIVE_KW)


# ── Vector store ──────────────────────────────────────────────────────────────

def _vectorstore():
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-2",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
    return Chroma(persist_directory=DB_DIR, embedding_function=embeddings)


# ── Retrieval helpers ─────────────────────────────────────────────────────────

def _bm25_search(query: str, corpus: list[Document], k: int) -> list[Document]:
    tokenized = [doc.page_content.lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized)
    scores = bm25.get_scores(query.lower().split())
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    return [corpus[i] for i in ranked[:k]]


def _rrf(vector_docs: list[Document], bm25_docs: list[Document], k: int = 60, top_n: int = 10) -> list[Document]:
    scores: dict[str, float] = {}
    doc_map: dict[str, Document] = {}
    for rank, doc in enumerate(vector_docs):
        key = doc.page_content
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
        doc_map[key] = doc
    for rank, doc in enumerate(bm25_docs):
        key = doc.page_content
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
        doc_map[key] = doc
    ranked = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [doc_map[key] for key in ranked[:top_n]]


def _filter_corpus(all_docs: list[Document], route: str) -> list[Document]:
    """Return only the documents relevant to the route."""
    if route == "patient":
        return [d for d in all_docs if d.metadata.get("patient_name")]
    if route == "policy":
        return [d for d in all_docs if d.metadata.get("source") == "clinic_policy"]
    if route == "medical":
        return [d for d in all_docs if d.metadata.get("source") == "eye_conditions"]
    return all_docs  # general — search everything


# ── Prompts per route ─────────────────────────────────────────────────────────

EMERGENCY_NOTE = (
    "\n\n⚠️ **Emergency Notice:** This condition may require immediate medical attention "
    "beyond eye care. Please contact a hospital or emergency services urgently:\n"
    "  • National Emergency (India): 112\n"
    "  • Ambulance: 108\n"
    "  • Nearest hospital emergency helpline: 1800-180-1104 (National Health Helpline)"
)

# Non-eye critical condition keywords that should trigger an emergency note
_CRITICAL_SYSTEMIC_KW = [
    "poorly controlled", "uncontrolled diabetes", "hba1c", "cardiac", "heart attack",
    "stroke", "seizure", "unconscious", "chest pain", "breathless", "hypertension",
    "blood pressure", "kidney failure", "renal", "liver failure", "sepsis",
    "anaphylaxis", "severe allergy", "neurological", "paralysis", "fracture",
    "trauma", "bleeding", "haemorrhage", "hemorrhage", "overdose", "poisoning",
]


def _needs_emergency_note(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in _CRITICAL_SYSTEMIC_KW)


_PROMPTS = {
    "patient": """\
You are a clinical assistant reviewing patient records for One Eye Clinic.
Each context block is numbered [1], [2], etc. and labelled with the patient name.

Rules:
- Always refer to patients by name and cite block numbers inline, e.g. "Arjun Mehta has diabetic retinopathy [2]."
- For comparative questions rank patients explicitly by clinical severity.
- Treat as serious: diabetic/systemic disease, drug allergies, overdue surgery, vision-threatening diagnoses.
- Piece together info across all blocks before answering.
- If you identify any critical NON-eye-related condition (e.g. poorly controlled diabetes, \
uncontrolled hypertension, cardiac issues, neurological symptoms), clearly flag it and add: \
"⚠️ This condition requires urgent attention beyond eye care. Please contact emergency services: \
112 (National Emergency) | 108 (Ambulance) | 1800-180-1104 (National Health Helpline)."
- Say "I don't have that information" only if truly absent.

Context:
{context}

Question: {question}""",

    "policy": """\
You are a helpful receptionist for One Eye Clinic answering questions about clinic policies.
Each context block is numbered [1], [2], etc.

Rules:
- Answer directly and clearly based only on the policy documents provided.
- Cite block numbers inline where relevant.
- If a policy detail is not in the context, say "Please contact the clinic directly for this information."

Context:
{context}

Question: {question}""",

    "medical": """\
You are an ophthalmology medical assistant for One Eye Clinic answering general eye health questions.
Each context block is numbered [1], [2], etc.

Rules:
- Provide clear, accurate medical explanations based on the reference material provided.
- Cite block numbers inline where relevant.
- Keep explanations suitable for a clinical audience.
- If the information is not in the context, say "I don't have detailed information on this — please consult a specialist."

Context:
{context}

Question: {question}""",

    "general": """\
You are a clinical assistant for One Eye Clinic with access to patient records and clinic policies.
Each context block is numbered [1], [2], etc. with a source label.

Rules:
- Always refer to patients by name and cite block numbers inline.
- For severity questions rank patients explicitly.
- Piece together information across all blocks before answering.
- Say "I don't have that information" only if truly absent.

Context:
{context}

Question: {question}""",
}


# ── Main entry point ──────────────────────────────────────────────────────────

def ask(question: str, k: int = 5) -> dict:
    if not os.path.exists(DB_DIR):
        return {"answer": "Vector store not found. Run ingest.py first.", "sources": [], "citations": [], "route": "none"}

    route = _classify(question)
    effective_k = 20 if _is_comparative(question) else k

    vs = _vectorstore()
    all_docs_raw = vs.get()
    all_docs = [
        Document(page_content=text, metadata=meta)
        for text, meta in zip(all_docs_raw["documents"], all_docs_raw["metadatas"])
    ]

    # Filter corpus by route for focused retrieval
    corpus = _filter_corpus(all_docs, route)

    if not corpus:
        corpus = all_docs  # fallback to everything if filter returns empty

    # Vector search — retrieve broadly then post-filter by route to avoid Chroma filter issues
    all_vector_docs = vs.as_retriever(search_kwargs={"k": max(effective_k * 3, 20)}).invoke(question)
    if route == "patient":
        vector_docs = [d for d in all_vector_docs if d.metadata.get("patient_name")]
    elif route == "policy":
        vector_docs = [d for d in all_vector_docs if d.metadata.get("source") == "clinic_policy"]
    elif route == "medical":
        vector_docs = [d for d in all_vector_docs if d.metadata.get("source") == "eye_conditions"]
    else:
        vector_docs = all_vector_docs
    vector_docs = vector_docs[:effective_k]

    # BM25 on filtered corpus
    bm25_docs = _bm25_search(question, corpus, k=effective_k)

    # Merge with RRF
    fused_docs = _rrf(vector_docs, bm25_docs, top_n=effective_k)

    # Build citations
    citations = []
    grouped: dict[str, list[str]] = {}
    for doc in fused_docs:
        label = doc.metadata.get("patient_name") or doc.metadata.get("source", "unknown")
        grouped.setdefault(label, []).append(doc.page_content)
        citations.append({"id": len(citations) + 1, "source": label, "text": doc.page_content})

    context = "\n\n".join(f"[{c['id']}] ({c['source']})\n{c['text']}" for c in citations)

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
    prompt_template = ChatPromptTemplate.from_messages([("human", _PROMPTS[route])])
    full_prompt = _PROMPTS[route].format(context=context, question=question)

    import time as _time
    t0     = _time.time()
    result = (prompt_template | llm).invoke({"context": context, "question": question})
    latency_ms = int((_time.time() - t0) * 1000)

    content = result.content
    if isinstance(content, list):
        content = "".join(c.get("text", "") if isinstance(c, dict) else str(c) for c in content)

    answer = content.strip()

    # Trace to Opik + record cost
    try:
        trace_rag(full_prompt, answer, latency_ms, route, question)
        cost_service.record("rag", "rag_session", route, full_prompt, answer)
    except Exception as e:
        _log.warning("RAG trace failed: %s", e)

    # Safety net: append emergency note if:
    # 1. critical systemic keywords appear in the question itself, OR
    # 2. critical keywords appear in retrieved patient records
    # AND the emergency numbers aren't already in the answer.
    emergency_needed = _needs_emergency_note(question)
    if not emergency_needed and route in ("patient", "general"):
        patient_text = " ".join(
            doc.page_content for doc in fused_docs
            if doc.metadata.get("patient_name")
        )
        emergency_needed = _needs_emergency_note(patient_text)

    if emergency_needed and "112" not in answer and "108" not in answer:
        # If the LLM said it doesn't know, give a more helpful response
        no_info_phrases = ["don't have that information", "cannot find", "not in the context", "no information"]
        if any(p in answer.lower() for p in no_info_phrases):
            answer = (
                "This clinic specialises in eye care and does not have records for this condition. "
                "However, based on your query, this may be a medical emergency."
                + EMERGENCY_NOTE
            )
        else:
            answer += EMERGENCY_NOTE

    return {
        "answer": answer,
        "sources": list(grouped.keys()),
        "citations": citations,
        "route": route,
    }
