from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: str = Field(alias="BOT_TOKEN")
    admin_chat_id: int = Field(alias="ADMIN_CHAT_ID")
    database_url: str = Field(default="sqlite:///./price_bot.db", alias="DATABASE_URL")
    app_url: str = Field(default="https://example.vercel.app", alias="APP_URL")
    telegram_webhook_secret: str = Field(default="change-me-secret", alias="TELEGRAM_WEBHOOK_SECRET")
    price_source: str = Field(default="local_excel", alias="PRICE_SOURCE")
    price_file_path: Path = Field(default=Path("./sample_data/pricelist.xlsx"), alias="PRICE_FILE_PATH")
    google_sheets_csv_url: str = Field(default="", alias="GOOGLE_SHEETS_CSV_URL")
    price_source_url: str = Field(default="", alias="PRICE_SOURCE_URL")
    price_cache_ttl: int = Field(default=300, alias="PRICE_CACHE_TTL")
    support_text: str = Field(default="Для консультации напишите менеджеру.", alias="SUPPORT_TEXT")
    support_url: str = Field(default="https://t.me/your_manager", alias="SUPPORT_URL")
    delivery_text: str = Field(default="Самовывоз и доставка согласовываются после заказа.", alias="DELIVERY_TEXT")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
