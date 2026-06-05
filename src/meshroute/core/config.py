from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_log_level: str = "INFO"

    # LLM
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = "gpt-4o-mini"
    local_llm_base_url: str = "http://localhost:11434/v1"
    local_llm_model: str = "llama3:8b"
    use_local_llm: bool = False

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_consumer_group: str = "meshroute"

    # MongoDB
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db: str = "meshroute"

    # Geo
    geocoding_user_agent: str = "meshroute/0.1"

    # Simulation defaults
    sim_packages: int = 10_000
    sim_vehicles: int = 500
    sim_hubs: int = 20
    sim_region: str = "Madrid"


@lru_cache
def get_settings() -> Settings:
    return Settings()
