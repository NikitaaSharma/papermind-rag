from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "PaperMind — Technical Research Assistant"
    ollama_base_url: str = "http://localhost:11434"
    chat_model: str = "mistral"
    embedding_model: str = "nomic-embed-text"
    data_dir: str = str(PROJECT_ROOT / "data")
    chroma_persist_dir: str = str(PROJECT_ROOT / "storage" / "chroma")

    @property
    def resolved_data_dir(self):
        return PROJECT_ROOT / self.data_dir

    @property
    def resolved_chroma_persist_dir(self):
        return PROJECT_ROOT / self.chroma_persist_dir


settings = Settings()
