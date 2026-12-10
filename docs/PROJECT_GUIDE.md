# Enterprise Knowledge Agent: Project Guide

A reference for every file and folder in the project: what it does, what goes in, what comes out, whether
it is necessary, and (most important) what the limitations are and how to improve them.

---

## 1. The project in one paragraph

Employees ask questions about company policy PDFs in a chat page. The server looks up who is asking
(their role), searches only the PDFs that role may read, drafts an answer with an LLM, checks that the
answer is supported by the retrieved text, retries with a rewritten search if it is not, and refuses if it
still cannot ground the answer. The search runs on its own MCP server. Every run can be traced in LangSmith.

---

## 2. What happens to one question (end to end)

```mermaid
sequenceDiagram
    participant B as Browser (index.html)
    participant A as FastAPI (main.py)
    participant G as LangGraph (agent.py)
    participant M as MCP server (server.py)
    participant L as OpenAI model
    B->>A: POST /ask  {question} + header x-user-email
    A->>A: auth.py looks up the role
    A->>G: run_agent(question, role)
    G->>M: retrieve: search_docs(query, role)
    M-->>G: chunks from folders this role may read
    G->>L: draft: answer + which passages were used
    G->>L: check: is every claim supported?
    alt grounded
        G-->>A: answer + sources
    else not grounded, retries left
        G->>L: rewrite the search query
        G->>M: retrieve again
    else retries used up
        G-->>A: refusal
    end
    A-->>B: {answer, sources, refused, retries}
```

Step by step:

1. The browser sends the question and the chosen user's email.
2. `auth.py` turns the email into a role. **The role never comes from the request body.**
3. `agent.py` runs the graph: `retrieve` then `draft` then `check`, looping through `rewrite` up to 2 times.
4. `retrieve` calls the MCP server, which searches only the folders that role may read.
5. The final state becomes an `AskResponse` and the page shows the answer, source chips, and a refusal style if needed.

---

## 3. File-by-file reference

Legend for "Needed?": **Essential** = the app breaks without it. **Supporting** = needed for a good project
but the app runs without it. **Remove** = leftover, safe to delete.

### 3.1 Project root

| File | What it does | Takes in | Gives out | Needed? |
|---|---|---|---|---|
| `Dockerfile` | Recipe for the container image: Python 3.12, installs packages, copies `app`, `data`, `mcp_server`, runs as a non-root user, starts uvicorn. | `requirements.txt`, the code folders | A Docker image | Essential for Docker |
| `docker-compose.yml` | Starts two services from that image: `api` (port 8000, gets `MCP_URL`) and `mcp-server` (command `python -m mcp_server.server`, port not published). | The Dockerfile, `.env` | Two running containers on one network | Essential for Docker |
| `.dockerignore` | Files Docker must not copy into the image (`.env`, `.venv`, `.git`, notebooks...). Keeps secrets out and the image small. | n/a | n/a | Supporting (important for safety) |
| `.env` | **Your real secrets**: `OPENAI_API_KEY`, LangSmith keys. Never goes to GitHub. | You type it | Read by `config.py`, `main.py` and Docker (`env_file`) | Essential (local only) |
| `.env.example` | A template with placeholders, so others know which variables to set. Safe to publish. | n/a | n/a | Supporting |
| `.gitignore` | Tells Git to ignore `.env`, `.venv`, `__pycache__`, etc. | n/a | n/a | Essential for safety |
| `requirements.txt` | The Python packages (pinned versions) installed in the image. | n/a | Read by `pip install` in the Dockerfile | Essential |
| `README.md` | The front page of the repo: what it is, how to run it, diagrams, results, limitations. | n/a | n/a | Supporting (very important for hiring managers) |
| `.venv/` | Your local Python environment. Never committed. | n/a | n/a | Local only |
| `__pycache__/` | Python's auto-generated cache. Never edit, never commit. | n/a | n/a | Ignore |

### 3.2 `app/`: the API and the agent

| File | What it does | Takes in | Gives out | Needed? |
|---|---|---|---|---|
| `main.py` | Creates the FastAPI app. Loads `.env` first (so OpenAI and LangSmith settings reach LangChain). Warms up the agent at startup. Defines three routes: `/` (the chat page), `/health`, `POST /ask`. | HTTP requests | The HTML page, `{"status":"ok"}`, or an `AskResponse` | Essential |
| `config.py` | One `Settings` class: reads settings from environment variables or `.env`, with defaults (model name, `docs_dir`, `retrieval_k=3`, `max_retries=2`, `mcp_url`). | `.env` / environment | A `settings` object used everywhere | Essential |
| `schemas.py` | Pydantic shapes for the API. `AskRequest` (a question of 5 to 1000 chars). `AskResponse` (answer, sources, refused, retries). FastAPI rejects bad input with 422 before any LLM cost. | JSON from the client | Validated objects | Essential |
| `auth.py` | `USERS` dictionary (email to role) and `get_role`: reads the `x-user-email` header, returns the role, or 401 if unknown. | The header | A role string | Essential (but demo-grade, see limitations) |
| `agent.py` | The brain. Defines the graph state (`State_schema`), the LLM reply shapes (`Draft`, `Check`), and inside `get_agent()` the five nodes and the graph. Also `run_agent` (runs it) and `source_names` (turns used passages into PDF names). | question, role | The final state: answer, grounded, used chunks, retries | Essential |
| `retrieval.py` | `ROLE_FOLDERS` (which folders each role reads), `build_store` (load PDFs, add folder metadata, split into 400-character chunks, embed, store in in-memory Qdrant) and `search_store` (similarity search with the role filter). | PDF files; a question + role | A vector store; matching chunks | Essential |
| `mcp_client.py` | `search_via_mcp`: opens a connection to the MCP server, calls the `search_docs` tool, converts the JSON reply back into chunks. | query, role | A list of LangChain `Document`s | Essential when `MCP_URL` is set |
| `static/index.html` | The chat page: user picker, message bubbles, source chips, refusal style, example questions. Calls `POST /ask`. Writes text with `textContent`, never `innerHTML`, so model output cannot inject HTML. | The user's typing | Requests to `/ask`; the rendered chat | Supporting (this is what makes it usable) |
| `rag/` | Leftover from earlier steps (`corpus.py`, maybe the notebook). Not used by the running app. | n/a | n/a | **Remove** (or move the notebook to `notebooks/`) |

### 3.3 Other folders

| Folder / file | What it does | Needed? |
|---|---|---|
| `mcp_server/server.py` | Your own MCP server. Builds the index at startup and exposes one tool, `search_docs(query, user_role, k)`, which returns JSON (`text` and `source` for each match). The tool's docstring is the description an AI client reads. Port 8001, endpoint `/mcp`. | Essential |
| `data/docs/all`, `hr`, `it`, `finance` | The PDFs. **The folder name is the access rule**: `all` is for everyone; `hr`, `it`, `finance` are for that role plus admin. | Essential (the knowledge itself) |
| `scripts/make_sample_pdfs.py` | Creates the five sample PDFs with reportlab. Run once. Not used at runtime. | Supporting |
| `notebooks/rag_agent.ipynb` | Where the pipeline was built step by step, and where the 22-question evaluation lives. Good proof of how you worked. | Supporting |

Tip: add an empty `__init__.py` to `app/` and `mcp_server/` for tidiness. Python currently works without
them, but explicit packages avoid surprises.

---

## 4. The agent in detail (`agent.py`)

**State** (the form passed between steps): `question`, `role`, `query`, `chunks`, `used`, `answer`,
`grounded`, `feedback`, `retries`. A node can only pass information on through a box that exists here;
anything else is silently dropped.

| Node | Reads | Does | Returns |
|---|---|---|---|
| `retrieve` | `query`, `role` | Search through MCP (or in-process if `MCP_URL` is empty) | `chunks` |
| `draft` | `chunks`, `question` | LLM writes an answer as a `Draft` (can it answer, the answer, passage numbers used) | `answer`, `used` |
| `check` | `answer`, `chunks` | LLM judges if every claim is supported (`Check`: grounded and feedback) | `grounded`, `feedback` |
| `rewrite` | `question`, `query`, `feedback` | LLM writes a better short search query | new `query`, `retries + 1` |
| `refuse` | nothing | Sets a fixed refusal message | `answer` |

`decide` (a router, not a node): grounded goes to done; otherwise rewrite while `retries < 2`; otherwise refuse.

Worst case for one refused question: 3 searches, 3 drafts, 2 rewrites (plus up to 3 checks if the model
keeps writing answers that fail). That is why refusals take longer.

---

## 5. Settings reference (`config.py`)

| Setting | Default | Meaning |
|---|---|---|
| `openai_api_key` | empty | Your key (from `.env`) |
| `llm_model` | `gpt-5-nano` | Model for drafting, checking, rewriting |
| `embedding_model` | `text-embedding-3-small` | Model that turns text into vectors |
| `docs_dir` | `data/docs` | Where the PDFs are |
| `retrieval_k` | 3 | How many chunks each search returns |
| `max_retries` | 2 | How many rewrites before refusing |
| `mcp_url` | empty | Empty means search inside the process; set means search via the MCP server (Docker sets it) |

---

## 6. Roles and access

| Role | Can read folders |
|---|---|
| employee | `all` |
| hr | `all`, `hr` |
| it | `all`, `it` |
| finance | `all`, `finance` |
| admin | everything |

The filter runs **inside the vector search**, so a restricted chunk is never retrieved, never reaches the
LLM prompt, and cannot be leaked by a clever question.

---

## 7. Limitations and how to improve them

Be ready to state these yourself in an interview. Knowing them is a strength.

### 7.1 Security and access

| # | Limitation | Why it matters | Improvement |
|---|---|---|---|
| 1 | **Demo sign-in.** Anyone can send any email in the header and become that person. | The whole access-control story rests on trusting the identity. | Real authentication (SSO/OAuth, or JWT). The server reads the role from a verified token. |
| 2 | **The MCP server trusts the `user_role` it is given.** It is safe only because its port is not published. | Anyone who can reach port 8001 can ask as `admin`. | Pass a signed token to the MCP server and derive the role there; add authentication to the MCP endpoint. |
| 3 | **Access rules are folders.** A document needed by two roles must be copied; no per-user or per-group rules. | Does not match real organisations (groups, projects, document owners). | Store `allowed_roles` (or group IDs) per document in a manifest or database, and sync permissions from the source system (SharePoint, Drive). |
| 4 | **Documents are trusted.** A PDF could contain hidden instructions ("ignore your rules..."). The evaluation only covers *user* injection. | Indirect prompt injection is a real attack. | Treat retrieved text as untrusted data in the prompt, add guardrails, and add injection-in-document tests. |
| 5 | **Questions and document text go to OpenAI and LangSmith.** | Company data policy may forbid it. | Check the data policy, use a private/enterprise deployment, or redact before tracing. |
| 6 | **No audit trail, rate limiting or abuse protection.** | Cannot answer "who asked what", and one user could run up your bill. | Log every query (user, time, refused, latency) to Postgres; add rate limits. |

### 7.2 Retrieval quality

| # | Limitation | Improvement |
|---|---|---|
| 7 | **Vector search only.** Exact terms (codes, names, "L2") can be missed. | Hybrid search (keywords plus vectors) and a reranker. |
| 8 | **Fixed `k=3` and fixed 400-character chunks.** Ignores headings, tables and lists; a question needing several documents may not fit in 3 chunks. | Structure-aware chunking, tune `k` using the evaluation, add the document title and section to each chunk. |
| 9 | **PDF text extraction is basic.** Tables and multi-column layouts come out jumbled; scanned PDFs have no text at all. | A better parser for layouts and tables; OCR for scans. |
| 10 | **No conversation memory.** "And what about contractors?" has nothing to refer to. | Keep chat history in the state and rewrite follow-ups into standalone questions. |

### 7.3 Answer quality and evaluation

| # | Limitation | Improvement |
|---|---|---|
| 11 | **Small, self-written test set (22 questions) that lives in a notebook.** A perfect score on an easy test says little. | Grow to 50 to 100 questions including hard and adversarial ones; measure retrieval (was the right chunk found?) separately from answer quality; use LangSmith datasets or a framework such as RAGAS. |
| 12 | **The groundedness check is an LLM judging an LLM**, and can be too lenient. | Spot-check judge decisions by hand, use a stronger judge model, add rule-based checks (every number in the answer appears in the sources). |
| 13 | **Refusal is a dead end.** | Offer an escalation: create a ticket or name the team to contact. |
| 14 | **No confidence score is returned** to the user. | Return the judge's score, and show low-confidence answers differently. |

### 7.4 Performance and cost

| # | Limitation | Improvement |
|---|---|---|
| 15 | **Slow.** Your LangSmith dashboard showed a median of 8.6 s and a slowest 1% of 21 s. A reasoning model thinks before every call, and the steps run one after another. | Stream the answer, use a faster model for the check step, lower the reasoning effort, cache repeated questions, skip the check for very high-similarity matches. |
| 16 | **3 to 8 model calls per question.** | Fewer calls on the happy path; cache; batch evaluation runs. |
| 17 | **A new MCP connection per search.** Adds handshake time and causes the harmless `ClosedResourceError` log noise. | Keep one long-lived MCP session, or use LangChain's MCP adapters. |
| 18 | **Synchronous LLM calls inside an async server.** LangGraph runs them in worker threads, which limits concurrency. | Use the async `ainvoke` calls throughout. |

### 7.5 Infrastructure

| # | Limitation | Improvement |
|---|---|---|
| 19 | **The index is in memory.** It is rebuilt (and re-embedded, costing API calls) every time the MCP server starts, and lost when it stops. | Run Qdrant as its own persistent Docker service; build the index in a separate ingestion job. |
| 20 | **Changing a document means restarting.** No upload, no incremental update. | An ingestion pipeline that detects new or changed files (by hash), re-embeds only those, and removes deleted ones. |
| 21 | **No database.** No history, feedback or analytics. | Postgres for users, query logs and thumbs-up/down feedback; a dashboard of refused questions to find documentation gaps. |
| 22 | **No automated tests or CI.** | pytest for the role filter, auth, validation and the graph routing (with a fake LLM), and a GitHub Actions workflow. |
| 23 | **Local only.** No HTTPS, no health checks, no restart policy, no monitoring beyond LangSmith. | Deploy to a cloud service, add container health checks, structured logs and alerts. |

### 7.6 The chat page

No streaming, no saved history, no Markdown rendering, no real login, and basic accessibility only.
Improvement: stream tokens, persist conversations, add feedback buttons, render Markdown safely.

---

## 8. Improvement roadmap (what to do first)

If you have one week, in this order (most value per hour first):

1. **pytest + GitHub Actions.** Test that an employee can never retrieve HR chunks, that bad input gets 422, and that the graph retries and refuses (fake LLM). Shows engineering discipline.
2. **Bigger evaluation set + retrieval metrics**, moved out of the notebook into a script, with a pass threshold in CI.
3. **Persistent Qdrant + an ingestion script** (Docker service). Removes the biggest "toy" feeling.
4. **Real authentication** (JWT) and a signed role token to the MCP server.
5. **Conversation memory + streaming** in the API and the page.
6. **Postgres query log and feedback buttons.**
7. **Hybrid search + reranker**, measured against your evaluation set to prove it helped.

Rule for every improvement: **change one thing, re-run the evaluation, and write the before and after numbers
in the README.** That habit is what hiring managers remember.

---

## 9. How to talk about it in an interview

- **One sentence:** "A role-aware RAG assistant: it only retrieves documents the user may read, checks its own answer against the sources, retries with a rewritten search, and refuses instead of guessing."
- **Why LangGraph:** the retry loop and three-way routing (answer, retry, refuse) are cycles and branches, which a plain chain cannot express.
- **Why the filter is in the vector query:** restricted text never reaches the model, so it cannot leak.
- **Why an MCP server:** the search is a reusable tool behind a standard protocol, so other clients and agents could use it too.
- **Biggest weaknesses (say them first):** demo login, in-memory index, small test set, latency.
- **What you would do next:** the roadmap in section 8, starting with tests, evaluation, and a persistent vector store.

---

## 10. Cleanup checklist before you push

- [ ] Delete `app/rag/` (or move the notebook to `notebooks/` and delete the rest).
- [ ] Add empty `__init__.py` to `app/` and `mcp_server/`.
- [ ] Commit `app/mcp_client.py` and the other modified files (they show an `M` in VS Code).
- [ ] Pin every package in `requirements.txt` (`==`).
- [ ] `.env` is not tracked (`git ls-files .env` prints nothing).
- [ ] No API key in any notebook output.
- [ ] README has the screenshot and the diagrams render on GitHub.
- [ ] Test from a fresh clone: `copy .env.example .env`, add your key, `docker compose up --build`, open `http://localhost:8000`.
