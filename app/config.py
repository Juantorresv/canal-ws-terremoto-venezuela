"""Configuración cargada desde variables de entorno (.env)."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- API de Localizados ---
    localizados_base_url: str = "https://localizadosvenezuela.com/api/v1/localizados"
    localizados_page_size: int = 20
    localizados_max_results: int = 40

    # --- Fuente local (Excel) ---
    enable_local_source: bool = True
    # Ruta al Excel consolidado que lee el bot; si es relativa, se resuelve
    # desde la raíz del proyecto.
    local_data_path: str = "data/pacientes.xlsx"

    # --- Actualización del registro desde el consolidado.md (GitHub) ---
    consolidado_md_url: str = (
        "https://raw.githubusercontent.com/ecrespo/"
        "OCR-data_Terremoto_Venezuela_24062026/main/consolidado.md"
    )

    # --- WhatsApp / presentación ---
    whatsapp_max_items: int = 10
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_api_version: str = "v21.0"
    whatsapp_verify_token: str = "cambia-este-token"

    # --- LLM opcional ---
    anthropic_api_key: str = ""
    llm_model: str = "claude-haiku-4-5-20251001"

    @property
    def whatsapp_configured(self) -> bool:
        return bool(self.whatsapp_token and self.whatsapp_phone_number_id)

    @property
    def llm_enabled(self) -> bool:
        return bool(self.anthropic_api_key)


settings = Settings()
