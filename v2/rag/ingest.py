"""Run once to embed documents and build the vector store."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../backend"))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../backend/.env"))

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

DOCS_DIR = os.path.join(os.path.dirname(__file__), "documents")
DB_DIR   = os.path.join(os.path.dirname(__file__), "chroma_db")

print("Loading documents...")
loader = DirectoryLoader(DOCS_DIR, glob="*.txt", loader_cls=TextLoader)
docs = loader.load()
print(f"  Loaded {len(docs)} files.")

print("Splitting into chunks...")
splitter = RecursiveCharacterTextSplitter(chunk_size=150, chunk_overlap=30)
chunks = splitter.split_documents(docs)
print(f"  Created {len(chunks)} chunks.")

print("Embedding and saving to vector store...")
embeddings = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-2",
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)
vectorstore = Chroma.from_documents(chunks, embeddings, persist_directory=DB_DIR)
print(f"  Vector store saved to: {DB_DIR}")
print("Done. You can now run test.py to query the RAG pipeline.")
