import os
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

DB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../chroma_db"))

COMPARATIVE_KEYWORDS = [
    "serious", "critical", "urgent", "worst", "most", "sickest", "priority",
    "attention", "concern", "all patients", "which patient", "compare", "summary",
    "overview", "list", "everyone", "each patient",
]


def _is_comparative(question: str) -> bool:
    q = question.lower()
    return any(kw in q for kw in COMPARATIVE_KEYWORDS)


def _vectorstore():
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-2",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
    return Chroma(persist_directory=DB_DIR, embedding_function=embeddings)


def _bm25_search(query: str, all_docs: list[Document], k: int) -> list[Document]:
    tokenized_corpus = [doc.page_content.lower().split() for doc in all_docs]
    bm25 = BM25Okapi(tokenized_corpus)
    scores = bm25.get_scores(query.lower().split())
    ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    return [all_docs[i] for i in ranked_indices[:k]]


def _reciprocal_rank_fusion(
    vector_docs: list[Document],
    bm25_docs: list[Document],
    k: int = 60,
    top_n: int = 10,
) -> list[Document]:
    """Merge two ranked lists using Reciprocal Rank Fusion."""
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


def ask(question: str, k: int = 5) -> dict:
    if not os.path.exists(DB_DIR):
        return {"answer": "Vector store not found. Run ingest.py first.", "sources": []}

    effective_k = 20 if _is_comparative(question) else k

    vs = _vectorstore()

    # Vector search
    vector_docs = vs.as_retriever(search_kwargs={"k": effective_k}).invoke(question)

    # BM25 search over all stored documents
    all_docs = vs.get()
    bm25_corpus = [
        Document(page_content=text, metadata=meta)
        for text, meta in zip(all_docs["documents"], all_docs["metadatas"])
    ]
    bm25_docs = _bm25_search(question, bm25_corpus, k=effective_k)

    # Merge with Reciprocal Rank Fusion
    fused_docs = _reciprocal_rank_fusion(vector_docs, bm25_docs, top_n=effective_k)

    # Build numbered citations list and group context by source
    citations = []
    grouped: dict[str, list[str]] = {}
    for doc in fused_docs:
        label = doc.metadata.get("patient_name") or doc.metadata.get("source", "unknown")
        grouped.setdefault(label, []).append(doc.page_content)
        citations.append({"id": len(citations) + 1, "source": label, "text": doc.page_content})

    # Build numbered context so LLM can reference [1], [2] etc.
    context_parts = []
    for citation in citations:
        context_parts.append(f"[{citation['id']}] ({citation['source']})\n{citation['text']}")
    context = "\n\n".join(context_parts)

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
    prompt = ChatPromptTemplate.from_messages([
        ("human", """You are a clinical assistant for One Eye Clinic with access to patient records and clinic policies.
Each context block is numbered [1], [2], etc. with a source label.

Rules:
- Always refer to patients by name.
- Cite the source numbers inline in your answer where relevant, e.g. "Arjun Mehta has diabetic retinopathy [2]."
- For questions about severity, urgency, or which patient needs attention: analyse ALL patients and rank or compare them explicitly.
- Consider diabetic conditions, uncontrolled systemic disease, drug allergies, overdue surgeries, and vision-threatening diagnoses as serious.
- Piece together information across all blocks — do not answer based on a single block alone.
- Only say "I don't have that information" if the topic is genuinely absent from the context.

Context:
{context}

Question: {question}""")
    ])
    result = (prompt | llm).invoke({"context": context, "question": question})
    content = result.content
    if isinstance(content, list):
        content = "".join(c.get("text", "") if isinstance(c, dict) else str(c) for c in content)

    return {
        "answer": content.strip(),
        "sources": list(grouped.keys()),
        "citations": citations,
    }
