from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """所有敏感配置与外部服务地址均从后端 .env 读取，禁止硬编码。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "燃动 FitCoach API"
    app_env: str = "dev"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    database_url: str = "mysql+pymysql://root:root@127.0.0.1:3306/fitness_db?charset=utf8mb4"
    sql_echo: bool = False

    jwt_secret: str = "please-change-this-jwt-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    # 业务聊天使用的外部大模型（OpenAI 兼容接口），必须由 .env 提供。
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_temperature: float = 0.7
    llm_max_tokens: int = 0
    llm_timeout: int = 90

    # RAG 向量化使用的外部 Embedding 服务（OpenAI 兼容接口）。
    embedding_base_url: str = ""
    embedding_api_key: str = ""
    embedding_model: str = ""
    embedding_timeout: int = 60

    chroma_persist_dir: str = "./data/chroma"
    chroma_collection: str = "fitness_knowledge"

    # 社区动态图片：本地磁盘 + 静态挂载，Docker 里挂 volume
    upload_dir: str = "./data/uploads"
    upload_max_mb: int = 5
    upload_max_side: int = 1600

    # 对话上下文预算：超出后从最旧的历史开始丢弃，最近 N 条无条件保留。
    context_max_tokens: int = 3000
    context_keep_recent: int = 10
    rag_top_k: int = 4
    # 两阶段检索：先按向量召回更多候选（recall_k），再用 LLM 重排取回 top_k。
    rag_recall_k: int = 10
    rag_rerank_enabled: bool = True
    rag_rerank_max_chars: int = 200
    rag_auto_seed: bool = True

    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8080,http://127.0.0.1:8080"
    )

    disclaimer: str = (
        "本方案仅作参考，不能替代医生、专业营养师；身体出现刺痛立刻停止训练。"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def embedding_base(self) -> str:
        # Embedding 未单独配置时，回退到 LLM 的 OpenAI 兼容地址。
        return (self.embedding_base_url or self.llm_base_url).rstrip("/")

    @property
    def embedding_key(self) -> str:
        return self.embedding_api_key or self.llm_api_key

    @property
    def embedding_configured(self) -> bool:
        return bool(self.embedding_base and self.embedding_model)

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
