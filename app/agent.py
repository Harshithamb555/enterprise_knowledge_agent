"""The RAG agent: load PDFs -> chunk -> embed -> store -> LangGraph workflow.
This is the notebook code, moved into one file."""
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from app.config import settings
from app.mcp_client import search_via_mcp
from app.retrieval import build_store, search_store


class State_schema(TypedDict):
    question: str
    role: str
    query: str
    chunks: list
    used: list
    answer: str
    grounded: bool
    feedback: str
    retries: int


class Draft(BaseModel):
    can_answer: bool
    answer: str
    used: list[int]  # numbers of the passages the answer came from


class Check(BaseModel):
    grounded: bool
    feedback: str  # why it passed or failed, in one sentence


def make_context(chunks):
    return "\n\n".join(f"[{i}] {c.page_content}" for i, c in enumerate(chunks, start=1))


@lru_cache
def get_agent():
    """Build everything once (the first call is slow) and reuse it for every request."""
    # With an MCP server configured, the search happens there; otherwise we search in this process.
    store = None if settings.mcp_url else build_store()
    llm = ChatOpenAI(model=settings.llm_model, api_key=settings.openai_api_key or None)

    # ---- nodes (they live inside get_agent so they can use `llm` and `search`) ----
    async def retrieve(state):
        if settings.mcp_url:
            chunks = await search_via_mcp(state["query"], state["role"])
        else:
            chunks = search_store(store, state["query"], state["role"], settings.retrieval_k)
        return {"chunks": chunks}

    def draft(state):
        prompt = f"""Answer the question using ONLY the context below.
If the context does not contain the answer, set can_answer to false.
In `used`, list the numbers of the passages you used to write the answer.

Context:
{make_context(state["chunks"])}

Question: {state["question"]}"""
        result = llm.with_structured_output(Draft).invoke(prompt)
        return {
            "answer": result.answer if result.can_answer else "",
            "used": result.used if result.can_answer else [],
        }

    def check(state):
        if not state["answer"]:
            return {"grounded": False, "feedback": "No answer was produced from the retrieved context."}
        prompt = f"""Is every claim in the ANSWER supported by the CONTEXT?

Context:
{make_context(state["chunks"])}

ANSWER: {state["answer"]}"""
        verdict = llm.with_structured_output(Check).invoke(prompt)
        return {"grounded": verdict.grounded, "feedback": verdict.feedback}

    def rewrite(state):
        prompt = f"""Rewrite this question as a short search query for a company policy document.
Return only the query.

Question: {state["question"]}
Previous query (found nothing useful): {state["query"]}
Why the last attempt failed: {state["feedback"]}"""
        new_query = llm.invoke(prompt).content.strip()
        return {"query": new_query, "retries": state["retries"] + 1}

    def refuse(state):
        return {"answer": "I couldn't find a reliable answer in the documents available to you."}

    def decide(state):
        if state["grounded"]:
            return "done"
        return "rewrite" if state["retries"] < settings.max_retries else "refuse"

    # ---- the graph ----
    graph = StateGraph(State_schema)
    graph.add_node("retrieve", retrieve)
    graph.add_node("draft", draft)
    graph.add_node("check", check)
    graph.add_node("rewrite", rewrite)
    graph.add_node("refuse", refuse)

    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "draft")
    graph.add_edge("draft", "check")
    graph.add_conditional_edges("check", decide, {"done": END, "rewrite": "rewrite", "refuse": "refuse"})
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("refuse", END)
    return graph.compile()


async def run_agent(question: str, role: str) -> dict:
    """Run the workflow for one question and return the final state."""
    return await get_agent().ainvoke(
        {
            "question": question,
            "role": role,
            "query": question,
            "chunks": [],
            "used": [],
            "answer": "",
            "grounded": False,
            "feedback": "",
            "retries": 0,
        }
    )


def source_names(result: dict) -> list[str]:
    """PDF names of the chunks the answer actually used (empty for a refusal)."""
    if not result["grounded"]:
        return []
    chunks = result["chunks"]
    used = [chunks[i - 1] for i in result["used"] if 1 <= i <= len(chunks)]
    return sorted({Path(c.metadata["source"]).name for c in used})
