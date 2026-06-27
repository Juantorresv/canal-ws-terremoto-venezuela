"""Envío de mensajes vía Meta WhatsApp Cloud API."""

from __future__ import annotations

import logging

import httpx

from .config import settings

logger = logging.getLogger(__name__)


def _graph_url() -> str:
    return (
        f"https://graph.facebook.com/{settings.whatsapp_api_version}/"
        f"{settings.whatsapp_phone_number_id}/messages"
    )


async def send_text(to: str, body: str) -> None:
    """Envía un mensaje de texto a un número (formato internacional, sin '+')."""
    if not settings.whatsapp_configured:
        logger.warning("WhatsApp no configurado; respuesta para %s:\n%s", to, body)
        return

    headers = {
        "Authorization": f"Bearer {settings.whatsapp_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": body[:4096]},
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(_graph_url(), headers=headers, json=payload)
        if resp.status_code >= 400:
            logger.error("Error enviando a WhatsApp (%s): %s", resp.status_code, resp.text)
        resp.raise_for_status()


def extract_incoming_messages(payload: dict) -> list[dict]:
    """Extrae mensajes de texto entrantes del webhook de Meta.

    Devuelve una lista de dicts: {"from": <wa_id>, "text": <str>}.
    Ignora estados de entrega y tipos no soportados.
    """
    mensajes: list[dict] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                if msg.get("type") == "text":
                    mensajes.append(
                        {
                            "from": msg.get("from", ""),
                            "text": msg.get("text", {}).get("body", ""),
                        }
                    )
    return mensajes
