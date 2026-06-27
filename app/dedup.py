"""Deduplicación de resultados combinados (API + Excel).

Una misma persona suele aparecer en ambas fuentes (el API se construye a partir
del Excel). Se considera duplicado:

- Misma *cédula* (cuando hay una cédula válida), o
- Mismo conjunto de palabras del *nombre* + mismo *lugar canónico* (cuando no
  hay cédula). El lugar se canonicaliza para que variantes de transcripción
  ("Hospital Pérez Carreño" ≈ "Hosp. Miguel Pérez Carreño (La Yaguara)") cuenten
  como el mismo sitio.

Al detectar un duplicado se conserva el primero y se completan sus campos
vacíos con los del duplicado (lo mejor de ambas fuentes).
"""

from __future__ import annotations

import re

from .models import Localizado
from .normalize import CEDULA_MIN_DIGITS, canon_lugar, cedula_digits, normalize

_MERGE_FIELDS = (
    "nombre", "apellido", "edad", "cedula", "direccion",
    "observaciones", "lugar_nombre", "lugar_slug",
)


def dedup_key(rec: Localizado):
    ced = cedula_digits(rec.cedula)
    if len(ced) >= CEDULA_MIN_DIGITS:
        return ("ced", ced)
    tokens = frozenset(
        normalize(t) for t in re.split(r"[\s/]+", rec.nombre_completo) if t.strip()
    )
    return ("nl", tokens, normalize(canon_lugar(rec.lugar_nombre) or ""))


def _merge_into(keep: Localizado, other: Localizado) -> None:
    for field in _MERGE_FIELDS:
        if not getattr(keep, field, None) and getattr(other, field, None):
            setattr(keep, field, getattr(other, field))


def dedup_merge(records: list[Localizado]) -> list[Localizado]:
    """Devuelve los registros únicos, en el orden de primera aparición."""
    seen: dict = {}
    order: list = []
    for rec in records:
        key = dedup_key(rec)
        if key in seen:
            _merge_into(seen[key], rec)
        else:
            seen[key] = rec
            order.append(key)
    return [seen[key] for key in order]
