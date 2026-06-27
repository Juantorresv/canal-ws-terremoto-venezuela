"""App FastAPI: webhook de WhatsApp Cloud API + grafo de LangGraph."""

from __future__ import annotations

import logging

from fastapi import BackgroundTasks, FastAPI, Query, Request, Response

from .config import settings
from .bot import handle_message
from .whatsapp import extract_incoming_messages, send_text

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Localizados Venezuela — Bot WhatsApp", version="0.1.0")


@app.get("/")
async def health() -> dict:
    return {"status": "ok", "whatsapp_configured": settings.whatsapp_configured}


@app.get("/webhook")
async def verify_webhook(
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
) -> Response:
    """Verificación del webhook que exige Meta al configurarlo."""
    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        return Response(content=challenge, media_type="text/plain")
    return Response(content="Forbidden", status_code=403)


async def _process_message(sender: str, text: str) -> None:
    try:
        reply = await handle_message(text)
        await send_text(sender, reply)
    except Exception:
        logger.exception("Fallo procesando mensaje de %s", sender)


@app.post("/webhook")
async def receive_webhook(request: Request, background: BackgroundTasks) -> dict:
    """Recibe mensajes entrantes. Responde 200 rápido y procesa en background."""
    payload = await request.json()
    for msg in extract_incoming_messages(payload):
        if msg["from"] and msg["text"]:
            background.add_task(_process_message, msg["from"], msg["text"])
    return {"status": "received"}
