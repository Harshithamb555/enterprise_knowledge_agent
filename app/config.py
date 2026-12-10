from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Enterprise Knowledge Agent"
    openai_api_key: str = ""
    llm_model: str = "gpt-5-nano"
    embedding_model: str = "text-embedding-3-small"
    docs_dir: str = "data/docs"
    retrieval_k: int = 3
    max_retries: int = 2
    mcp_url: str = ""  # empty = search inside this process; set = search through the MCP server

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
