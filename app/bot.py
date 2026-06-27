"""Orquestación del bot: interpretar → buscar → responder.

Flujo lineal sencillo (sin framework de grafos): se extrae el nombre buscado
(LLM opcional o heurística), se consultan API + Excel local, se combinan y
deduplican, y se formatea la respuesta para WhatsApp.
"""

from __future__ import annotations

import re

from .config import settings
from .dedup import dedup_merge
from .formatting import format_results
from .local_source import LocalSource
from .localizados_client import LocalizadosClient
from .models import Localizado
from .normalize import normalize

# Palabras de cortesía/relleno que no forman parte de un nombre. Incluye
# partículas ("de", "la"...) para limpiar frases como "busco a la señora X";
# si el apellido es una partícula compuesta ("De La Cruz"), la búsqueda local
# igual lo encuentra por el token significativo ("cruz").
_STOPWORDS = {
    "hola", "buenas", "buenos", "dias", "días", "tardes", "noches", "por", "favor",
    "porfavor", "busco", "buscar", "busca", "informacion", "información", "sobre",
    "de", "del", "la", "el", "los", "las", "a", "quiero", "saber", "consultar",
    "consulta", "necesito", "ayuda", "una", "un", "persona", "señor", "señora",
    "familiar", "mi", "se", "llama", "nombre", "apellido", "donde", "está", "esta",
    "gracias", "hello", "hi",
}

ONBOARDING_MSG = (
    "👋 ¡Hola! Soy el asistente del registro de *Localizados Venezuela*.\n\n"
    "Para buscar a una persona, envíame su *nombre*, *apellido* o *ambos*.\n\n"
    "Ejemplos:\n"
    "• _González_\n"
    "• _María_\n"
    "• _María González_\n\n"
    "Te mostraré las coincidencias con su *edad* y el *lugar* donde fue localizada. 🔎"
)

ERROR_MSG = (
    "⚠️ Hubo un problema al consultar el registro. "
    "Intenta de nuevo en unos minutos."
)


# --------------------------- Interpretar ---------------------------

def _heuristic_query(text: str) -> str:
    """Extrae un nombre/apellido limpiando cortesías y signos.

    Devuelve cadena vacía si tras limpiar no queda nada que parezca un nombre
    (p. ej. un saludo). Eso enruta al onboarding en vez de buscar basura.
    """
    cleaned = re.sub(r"[^\wáéíóúñÁÉÍÓÚÑ\s]", " ", text, flags=re.UNICODE)
    tokens = [t for t in cleaned.split() if t.lower() not in _STOPWORDS and not t.isdigit()]
    return " ".join(tokens).strip()


def _llm_query(text: str) -> str:
    """Usa un LLM (si hay ANTHROPIC_API_KEY) para extraer el nombre buscado."""
    try:
        from langchain_anthropic import ChatAnthropic
        from langchain_core.messages import HumanMessage, SystemMessage

        llm = ChatAnthropic(
            model=settings.llm_model,
            api_key=settings.anthropic_api_key,
            temperature=0,
            max_tokens=64,
        )
        system = (
            "Eres un extractor. El usuario busca a una persona en un registro de "
            "localizados/heridos de Venezuela. Devuelve SOLO el nombre y/o apellido "
            "a buscar, sin explicaciones, sin saludos. Si no hay un nombre claro, "
            "devuelve una cadena vacía."
        )
        resp = llm.invoke([SystemMessage(content=system), HumanMessage(content=text)])
        out = (resp.content if isinstance(resp.content, str) else str(resp.content)).strip()
        # Limpia comillas o prefijos que el modelo pudiera añadir.
        out = out.strip(" \"'`.")
        return out or _heuristic_query(text)
    except Exception:
        # Cualquier fallo del LLM cae a la heurística.
        return _heuristic_query(text)


def interpret(text: str) -> str:
    """Devuelve el término de búsqueda, o cadena vacía si no hay nombre."""
    text = (text or "").strip()
    if not text:
        return ""
    return _llm_query(text) if settings.llm_enabled else _heuristic_query(text)


# --------------------------- Buscar ---------------------------

async def _search(query: str) -> tuple[list[Localizado], int, str | None]:
    """Consulta el API y el Excel local, combina y elimina duplicados.

    Devuelve (resultados, total, error). `error` solo es no-nulo si alguna
    fuente falló **y** no se obtuvo ningún resultado.
    """
    api_results: list[Localizado] = []
    local_results: list[Localizado] = []
    errors: list[str] = []

    try:
        api_results, _ = await LocalizadosClient().search(query)
    except Exception as exc:  # red/timeout/HTTP
        errors.append(f"api: {exc}")

    if settings.enable_local_source:
        try:
            local_results = LocalSource().search(query)
        except Exception as exc:
            errors.append(f"local: {exc}")

    combined = dedup_merge(api_results + local_results)
    combined.sort(key=lambda r: normalize(r.nombre_completo))

    error = "; ".join(errors) if (errors and not combined) else None
    return combined, len(combined), error


# --------------------------- Punto de entrada ---------------------------

async def handle_message(text: str) -> str:
    """Recibe el texto del usuario y devuelve la respuesta para WhatsApp."""
    query = interpret(text)
    if not query:
        return ONBOARDING_MSG
    results, total, error = await _search(query)
    if error:
        return ERROR_MSG
    return format_results(results, total, query)
