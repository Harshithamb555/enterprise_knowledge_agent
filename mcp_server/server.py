"""Our own MCP server. It exposes the document search as a tool.
Run:  python -m mcp_server.server        (listens on port 8001, endpoint /mcp)

Security note: the caller passes `user_role`. That is OK here because only our API can reach this
server (docker-compose does not publish its port). A real system would pass a signed token."""
import json
import os
from functools import lru_cache

from mcp.server.fastmcp import FastMCP

from app.config import settings
from app.retrieval import build_store, search_store

mcp = FastMCP(
    "enterprise-knowledge",
    host=os.getenv("MCP_HOST", "0.0.0.0"),
    port=int(os.getenv("MCP_PORT", "8001")),
)


@lru_cache
def get_store():
    return build_store()


@mcp.tool()
def search_docs(query: str, user_role: str, k: int = 3) -> str:
    """Search the company PDFs that the given role is allowed to read.
    Returns a JSON list of matches, each with `text` and `source` (the PDF path)."""
    docs = search_store(get_store(), query, user_role, k)
    return json.dumps([{"text": d.page_content, "source": d.metadata["source"]} for d in docs])


if __name__ == "__main__":
    get_store()  # load the PDFs and build the index at startup
    print(f"MCP server ready, docs from {settings.docs_dir}")
    mcp.run(transport="streamable-http")
