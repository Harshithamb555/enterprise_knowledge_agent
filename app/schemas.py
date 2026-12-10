from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=1000)


class AskResponse(BaseModel):
    answer: str
    sources: list[str] = []  # PDF file names the answer came from
    refused: bool = False  # True when the agent could not give a reliable answer
    retries: int = 0  # how many times the search was rewritten
