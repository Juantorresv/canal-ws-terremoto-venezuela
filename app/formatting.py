"""Formateo de resultados para mostrarlos en WhatsApp (texto plano)."""

from __future__ import annotations

from .config import settings
from .models import Localizado


def format_one(loc: Localizado, query: str | None = None, index: int | None = None) -> str:
    """Una ficha legible: nombre, apellido, edad y lugar."""
    nombre, apellido = loc.split_nombre_apellido(query)

    prefix = f"{index}. " if index is not None else ""
    lines = [f"{prefix}*{loc.nombre_completo}*"]

    detalle: list[str] = []
    if nombre:
        detalle.append(f"   • Nombre: {nombre or '—'}")
    if apellido:
        detalle.append(f"   • Apellido: {apellido}")
    if loc.cedula:
        detalle.append(f"   • Cédula: {loc.cedula}")
    detalle.append(f"   • Edad: {loc.edad or 'no indicada'}")
    detalle.append(f"   • Lugar: {loc.lugar_nombre or 'no indicado'}")
    if loc.condicion and loc.condicion.lower() != "desconocido":
        detalle.append(f"   • Condición: {loc.condicion}")

    lines.extend(detalle)
    return "\n".join(lines)


def format_results(
    results: list[Localizado],
    total: int,
    query: str,
    max_items: int | None = None,
) -> str:
    """Construye el mensaje completo de respuesta."""
    max_items = max_items or settings.whatsapp_max_items

    if not results:
        return (
            f"😕 No encontré registros para *{query}*.\n\n"
            "Verifica la ortografía e intenta de nuevo enviando el *nombre*, "
            "*apellido* o *ambos*.\n"
            "Ejemplos: _González_ · _María_ · _María González_."
        )

    shown = results[:max_items]
    header = (
        f"🔎 Resultados para *{query}*: {total} "
        f"{'coincidencia' if total == 1 else 'coincidencias'}."
    )
    if total > len(shown):
        header += f"\nMostrando las primeras {len(shown)}."

    bloques = [format_one(loc, query=query, index=i) for i, loc in enumerate(shown, 1)]
    cuerpo = "\n\n".join(bloques)

    footer = ""
    if total > len(shown):
        footer = "\n\nEnvía un nombre o apellido más específico para afinar la búsqueda."

    return f"{header}\n\n{cuerpo}{footer}"
