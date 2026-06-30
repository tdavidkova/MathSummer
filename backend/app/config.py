"""Application configuration loaded from environment / .env file."""
from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-08-01-preview"
    azure_openai_deployment: str = "gpt-4o"

    data_dir: str = "../data"
    config_dir: str = "./config"
    store_dir: str = "./store"

    cors_origins: str = "http://localhost:5173"

    # Generation: categories whose problems are short and should be grouped
    # as N sub-exercises per generated problem.
    compound_category_ids: str = "събиране-и-изваждане,умножение-и-деление"
    compound_subcount: int = 3

    def _resolve(self, p: str) -> Path:
        path = Path(p)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        return path

    @property
    def data_path(self) -> Path:
        return self._resolve(self.data_dir)

    @property
    def config_path(self) -> Path:
        path = self._resolve(self.config_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def store_path(self) -> Path:
        path = self._resolve(self.store_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def categories_file(self) -> Path:
        return self.config_path / "categories.json"

    @property
    def problems_file(self) -> Path:
        return self.store_path / "problems.json"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def compound_category_id_set(self) -> set[str]:
        return {c.strip() for c in self.compound_category_ids.split(",") if c.strip()}

    @property
    def is_configured(self) -> bool:
        return bool(self.azure_openai_endpoint and self.azure_openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
