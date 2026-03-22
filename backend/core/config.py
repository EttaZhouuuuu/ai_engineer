import os
from pydantic_settings import BaseSettings
from typing import Optional

# 设置 HuggingFace 镜像（解决国内网络问题）
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")


class Settings(BaseSettings):
    # OpenAI
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")

    # Vector DB
    chroma_persist_directory: str = os.getenv("CHROMA_PERSIST_DIR", "./data/chroma_db")

    # API Config
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "8000"))

    # RAG Config（中文知识库建议用多语言嵌入模型）
    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL",
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    )
    rag_top_k: int = int(os.getenv("RAG_TOP_K", "6"))
    # Chroma similarity_search_with_score 返回的是「距离」，越小越相似；旧版误用 0.35 导致永远筛空
    rag_max_distance: float = float(os.getenv("RAG_MAX_DISTANCE", "2.5"))
    # 兼容旧环境变量（已弃用，请用 RAG_MAX_DISTANCE）
    rag_score_threshold: float = float(os.getenv("RAG_SCORE_THRESHOLD", "2.5"))

    # Market Data
    yfinance_cache_ttl: int = int(os.getenv("YFCACHE_TTL", "300"))  # 5 min
    yfinance_max_retries: int = int(os.getenv("YFINANCE_MAX_RETRIES", "3"))
    yfinance_retry_delay_sec: float = float(os.getenv("YFINANCE_RETRY_DELAY_SEC", "1.2"))
    # 可选：Alpha Vantage 备用行情（免费 Key 有调用限额）
    alpha_vantage_api_key: str = os.getenv("ALPHA_VANTAGE_API_KEY", "")
    market_http_timeout_sec: float = float(os.getenv("MARKET_HTTP_TIMEOUT_SEC", "12"))

    class Config:
        env_file = ".env"
        extra = "allow"


settings = Settings()
