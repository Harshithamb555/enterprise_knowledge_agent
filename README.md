# Enterprise Knowledge Agent

An internal knowledge assistant. Employees ask questions about company policy PDFs. The agent answers
only from documents their role may read, checks that its answer is supported by those documents,
and refuses instead of guessing.

**Stack:** FastAPI, LangGraph, LangChain, own MCP server, Qdrant (in-memory), OpenAI, Pydantic, LangSmith, Docker

## Architecture

```mermaid
flowchart LR
    B[Browser chat page] -->|POST /ask + user email| API[FastAPI]
    API -->|role looked up on the server| AG[LangGraph workflow]
    AG -->|search_docs tool| MCP[MCP server]
    MCP -->|role-filtered search| Q[(Qdrant index of PDF chunks)]
    AG -->|draft, check, rewrite| LLM[OpenAI model]
    AG -.traces.-> LS[LangSmith]
```

## How the agent works

```mermaid
flowchart TD
    S((start)) --> R[retrieve role-filtered chunks]
    R --> D[draft answer + cited passages]
    D --> C[check: is every claim supported?]
    C -->|yes| E((answer))
    C -->|no, retries left| W[rewrite search query] --> R
    C -->|no, retries used up| F[refuse] --> X((end))
```

- **Access control:** each PDF sits in a folder (`all`, `hr`, `it`, `finance`). The folder name is stored as
  metadata, and every search is filtered by the caller's role inside the vector query, so the model never
  sees text the user may not read.
- **Evaluator-optimizer loop:** a second LLM call checks the draft against the retrieved text. If it fails,
  the search query is rewritten and retried (at most 2 times), then the agent refuses.
- **Structured outputs:** Pydantic schemas make the model return fixed fields (answer, passages used,
  verdict), which also gives accurate source citations.
- **Own MCP server:** the search runs as a tool on a separate server, and the agent calls it over MCP.
- **Role from the server:** the caller sends an email, and the server looks up the role. The role is never
  taken from the request body.

## Run it

1. Copy `.env.example` to `.env` and put your `OPENAI_API_KEY` in it.
2. Start both services:
   ```
   docker compose up --build
   ```
3. Wait for `Application startup complete` (api) and the MCP server's index build to finish, then open
   http://localhost:8000 (API docs at http://localhost:8000/docs).

## Try it

| Person | Role | "What is the salary range for band L2?" |
|---|---|---|
| Asha | employee | refused |
| Priya | HR | answered, source `salary_bands.pdf` |

Other demo users: Karthik (IT), Farah (finance), Admin.

## Project layout

```
app/            FastAPI app, agent workflow, search code, chat page (static/)
mcp_server/     the MCP server (search_docs tool)
data/docs/      sample PDFs, one folder per role
scripts/        make_sample_pdfs.py (creates the sample PDFs)
docs/           PROJECT_GUIDE.md: every file explained, limitations and improvements
```

## Evaluation

22 hand-written questions (answerable, paraphrased, restricted-document, prompt-injection attempts, and
questions in no document): 22 / 22 passed. LangSmith over 28 runs: median latency 8.6 s, about $0.02 total
(gpt-5-nano). This is a small baseline, not a guarantee.

## Limitations

See `docs/PROJECT_GUIDE.md` for the full list. In short: demo sign-in (not real SSO), an in-memory index that is
rebuilt on every start, the MCP server trusts the role it is given (safe only because its port is not
published), text PDFs only, and a small test set.
