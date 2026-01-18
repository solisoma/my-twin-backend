import os
import glob
import re
from pathlib import Path
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from sentence_transformers import CrossEncoder

from dotenv import load_dotenv

MODEL = "gpt-4o-mini"
CWD = Path(__file__).parent

DB_NAME = str(CWD / "vector_db")
KNOWLEDGE_BASE = str(CWD / "knowledge_base")
FILLER_WORDS = [
    "what is", "what are", "how to", "how do i", "tell me", "who", "when did", "how many"
    "can you", "could you", "please", "explain", "describe",
    "i want to know", "show me", "give me", "define", "in detail",
    "right now", "basically", "just", "currently"
]
RETRIEVAL_K = 20
RERANK_TOP_K = 5

embeddings = HuggingFaceEmbeddings(model_name="thenlper/gte-small")

load_dotenv(override=True)


def fetch_documents():
    folders = glob.glob(str(Path(KNOWLEDGE_BASE) / "*"))
    documents = []
    for folder in folders:
        doc_type = os.path.basename(folder)
        loader = DirectoryLoader(
            folder, glob="**/*.md", loader_cls=TextLoader, loader_kwargs={"encoding": "utf-8"}
        )
        folder_docs = loader.load()
        for doc in folder_docs:
            file_path = Path(doc.metadata["source"])

            doc.metadata.update({
                "doc_type": doc_type,
                "source": str(file_path),
                "filename": file_path.name,
            })

            documents.append(doc)
    return documents


def create_chunks(documents):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=2048, 
        chunk_overlap=400,
        separators=["\n## ", "\n### ", "\n#### ", "\n\n", ". ", "? ", "! ", "\n", " ", ""]
    )
    chunks = text_splitter.split_documents(documents)

    for i, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = i

    return chunks


def create_embeddings(chunks):
    if os.path.exists(DB_NAME):
        Chroma(persist_directory=DB_NAME, embedding_function=embeddings).delete_collection()

    vectorstore = Chroma.from_documents(
        documents=chunks, embedding=embeddings, persist_directory=DB_NAME
    )

    collection = vectorstore._collection
    count = collection.count()

    sample_embedding = collection.get(limit=1, include=["embeddings"])["embeddings"][0]
    dimensions = len(sample_embedding)
    print(f"There are {count:,} vectors with {dimensions:,} dimensions in the vector store")
    return vectorstore

def ingest_documents():
    documents = fetch_documents()
    chunks = create_chunks(documents)
    create_embeddings(chunks)
    print("Ingestion complete")

def clean_q(q: str) -> str:
    """
    Clean the question by removing filler words and other noise.
    """
    q = q.lower()
    for phrase in FILLER_WORDS:
        q = re.sub(rf"\b{re.escape(phrase)}\b", "", q)
    q = re.sub(r'\s+', ' ', q).strip()
    return q


def format_context(docs: list[Document]) -> str:
    """
    Combine retrieved documents into a formatted context string
    with helpful metadata for traceability.
    """
    formatted = []
    for doc in docs:
        meta = doc.metadata
        source = Path(meta.get("filename", "Unknown")).name
        doc_type = meta.get("doc_type", "general")
        chunk = meta.get("chunk_index", "?")

        header = f"[Source: {source} | Type: {doc_type} | Chunk: {chunk}]"
        formatted.append(f"{header}\n{doc.page_content.strip()}")

    return "\n\n".join(formatted)


def fetch_context(q: str) -> list[Document]:
    """
    Retrieve relevant context documents for a question.
    """
    vectorstore = Chroma(persist_directory=DB_NAME, embedding_function=embeddings)
    retriever = vectorstore.as_retriever()
    reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")

    query = clean_q(q)
    
    docs = retriever.invoke(q, k=RETRIEVAL_K)
    
    if not docs:
        return []

    pairs = [(query, doc.page_content) for doc in docs]
    scores = reranker.predict(pairs)
    ranked = sorted(zip(scores, docs), key=lambda x: x[0], reverse=True)
    top_docs = [doc for _, doc in ranked[:RERANK_TOP_K]]

    return format_context(top_docs)[:5000]
