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
    retriever = _vectorstore().as_retriever(search_kwargs={"k": k})
    chunks = retriever.invoke(question)
    context = "\n\n".join([c.page_content for c in chunks])

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
    prompt = ChatPromptTemplate.from_messages([
        ("human", """You are a helpful assistant for One Eye Clinic.
Use the context below to answer the question. The context may be split across multiple chunks — piece together related information to form a complete answer.
If the answer truly cannot be found anywhere in the context, say "I don't have that information."

Context:
{context}

Question: {question}""")
    ])
    result = (prompt | llm).invoke({"context": context, "question": question})
    content = result.content
    if isinstance(content, list):
        content = "".join(c.get("text", "") if isinstance(c, dict) else str(c) for c in content)

    sources = list({os.path.basename(c.metadata.get("source", "")) for c in chunks})
    return {"answer": content.strip(), "sources": sources}
