"""Loading the PDFs and searching them. Shared by the API and the MCP server."""
from pathlib import Path

from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader
from langchain_openai import OpenAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client.models import FieldCondition, Filter, MatchAny

from app.config import settings

# Which folders each role may read. The folder name is the access rule.
ROLE_FOLDERS = {
    "employee": ["all"],
    "hr": ["all", "hr"],
    "it": ["all", "it"],
    "finance": ["all", "finance"],
    "admin": ["all", "hr", "it", "finance"],
}


def build_store():
    """Read every PDF, remember its folder, cut it into chunks, embed and store them."""
    docs = DirectoryLoader(settings.docs_dir, glob="**/*.pdf", loader_cls=PyPDFLoader).load()
    for d in docs:
        d.metadata["folder"] = Path(d.metadata["source"]).parent.name
    chunks = RecursiveCharacterTextSplitter(chunk_size=400, chunk_overlap=80).split_documents(docs)
    embeddings = OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key or None,
        check_embedding_ctx_length=False,  # chunks are short; skips a tokenizer download at startup
    )
    return QdrantVectorStore.from_documents(
        chunks, embeddings, location=":memory:", collection_name="company_docs"
    )


def search_store(store, question, role, k):
    """Find the k best chunks, looking ONLY inside folders this role may read."""
    folders = ROLE_FOLDERS.get(role, [])
    if not folders:  # unknown role: nothing is readable
        return []
    role_filter = Filter(must=[FieldCondition(key="metadata.folder", match=MatchAny(any=folders))])
    return store.similarity_search(question, k=k, filter=role_filter)
