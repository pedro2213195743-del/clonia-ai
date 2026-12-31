"""Configuración centralizada de CLONIA AI Backend v1.0.0 Release Candidate (sin secretos embebidos)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Settings:
    app_name: str = "CLONIA AI API"
    app_version: str = "1.0.0"
    environment: str = os.getenv("CLONIA_ENV", "development")
    database_path: str = os.getenv("CLONIA_SQLITE_PATH", "./clonia_ai.db")
    postgres_dsn: str = os.getenv("DATABASE_URL", "")
    jwt_secret: str = os.getenv(
        "CLONIA_JWT_SECRET",
        "DEV_ONLY_EPHEMERAL_SECRET_CHANGE_IN_ENV_BEFORE_PRODUCTION_32B",
    )
    access_token_ttl_minutes: int = int(os.getenv("CLONIA_ACCESS_TOKEN_TTL_MIN", "30"))
    refresh_token_ttl_days: int = int(os.getenv("CLONIA_REFRESH_TOKEN_TTL_DAYS", "14"))

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "")

    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    whatsapp_cloud_token: str = os.getenv("WHATSAPP_CLOUD_TOKEN", "")
    whatsapp_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    whatsapp_verify_token: str = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
    whatsapp_app_secret: str = os.getenv("WHATSAPP_APP_SECRET", "")

    chofi_rate_per_km_mxn: Decimal = Decimal(os.getenv("CHOFI_RATE_PER_KM_MXN", "15.00"))
    chofi_routing_api_key: str = os.getenv("CHOFI_ROUTING_API_KEY", "")
    autoceo_api_base_url: str = os.getenv("AUTOCEO_API_BASE_URL", "")
    autoceo_api_token: str = os.getenv("AUTOCEO_API_TOKEN", "")

    google_play_package_name: str = os.getenv("GOOGLE_PLAY_PACKAGE_NAME", "com.clonia.ai")
    google_play_service_account_json: str = os.getenv("GOOGLE_PLAY_SERVICE_ACCOUNT_JSON", "")

    quotes_output_dir: str = os.getenv("CLONIA_QUOTES_DIR", "./generated_quotes")


def get_settings() -> Settings:
    return Settings()
