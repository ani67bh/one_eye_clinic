import os
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate

DB_DIR = os.path.join(os.path.dirname(__file__), "chroma_db")


def _vectorstore():
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-2",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
    return Chroma(persist_directory=DB_DIR, embedding_function=embeddings)


def ask(question: str, k: int = 5) -> dict:
    if not os.path.exists(DB_DIR):
        return {"answer": "Vector store not found. Please run db_ingest.py first.", "sources": []}

    retriever = _vectorstore().as_retriever(search_kwargs={"k": k})
    chunks = retriever.invoke(question)
    context_parts = []
    for c in chunks:
        label = c.metadata.get("patient_name") or c.metadata.get("source", "")
        context_parts.append(f"[{label}]\n{c.page_content}")
    context = "\n\n".join(context_parts)

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
    prompt = ChatPromptTemplate.from_messages([
        ("human", """You are a helpful assistant for One Eye Clinic with access to patient records and clinic policies.
Each context block is labelled with [Patient Name] or [source]. Always refer to patients by their name in your answer.
Piece together related information across blocks to form a complete answer.
If the answer truly cannot be found in the context, say "I don't have that information."

Context:
{context}

Question: {question}""")
    ])
    result = (prompt | llm).invoke({"context": context, "question": question})
    content = result.content
    if isinstance(content, list):
        content = "".join(c.get("text", "") if isinstance(c, dict) else str(c) for c in content)

    sources = list({c.metadata.get("patient_name") or c.metadata.get("source", "") for c in chunks})
    return {"answer": content.strip(), "sources": sources}
