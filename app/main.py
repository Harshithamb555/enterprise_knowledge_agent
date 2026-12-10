from dotenv import load_dotenv

load_dotenv()  # puts OPENAI_* and LANGSMITH_* from .env into the environment

from contextlib import asynccontextmanager  # noqa: E402
from pathlib import Path  # noqa: E402

from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402

from app.agent import get_agent, run_agent, source_names  # noqa: E402
from app.auth import get_role  # noqa: E402
from app.config import settings  # noqa: E402
from app.schemas import AskRequest, AskResponse  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_agent()  # load PDFs and build the index once, at startup
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
async def ask(payload: AskRequest, role: str = Depends(get_role)):
    result = await run_agent(payload.question, role)
    return AskResponse(
        answer=result["answer"],
        sources=source_names(result),
        refused=not result["grounded"],
        retries=result["retries"],
    )