"""Calls our MCP server's `search_docs` tool."""
import json

from langchain_core.documents import Document
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.config import settings


async def search_via_mcp(query: str, role: str) -> list[Document]:
    async with streamablehttp_client(settings.mcp_url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "search_docs",
                {"query": query, "user_role": role, "k": settings.retrieval_k},
            )
    text = "".join(block.text for block in result.content if getattr(block, "text", None))
    return [
        Document(page_content=item["text"], metadata={"source": item["source"]})
        for item in json.loads(text or "[]")
    ]
