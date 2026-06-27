"""Fuente local: registro maestro de pacientes desde el Excel consolidado.

Lee la hoja "BUSCAR PACIENTES" (consolidado de todos los hospitales) y la
expone como una lista de `Localizado`, igual que el API, para poder combinar
ambas fuentes de forma uniforme.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import openpyxl

from .config import settings
from .models import Fuente, Localizado
from .normalize import PARTICLES, clean, normalize, slug


def _resolve_path(path_str: str) -> Path:
    p = Path(path_str)
    if p.is_absolute():
        return p
    # Raíz del proyecto = carpeta padre del paquete `app`.
    return Path(__file__).resolve().parent.parent / p


def _find_header(rows: list[tuple]) -> int | None:
    """Localiza la fila de encabezados (la que tiene APELLIDOS y HOSPITAL)."""
    for i, row in enumerate(rows):
        joined = " ".join(normalize(c) for c in row if c)
        if "apellidos" in joined and "hospital" in joined:
            return i
    return None


def _col_index(header: list[str], needle: str) -> int | None:
    for j, h in enumerate(header):
        if needle in h:
            return j
    return None


def _col_exact(header: list[str], name: str) -> int | None:
    for j, h in enumerate(header):
        if h == name:
            return j
    return None


@lru_cache(maxsize=4)
def _load_records(path_str: str, _mtime: float) -> tuple[Localizado, ...]:
    """Carga y cachea los registros del Excel.

    La clave incluye `_mtime`, así que si el archivo se actualiza el cache se
    invalida solo (no hay que reiniciar el servidor).
    """
    path = _resolve_path(path_str)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)

    # Hoja maestra consolidada (incluye la columna HOSPITAL).
    ws = next((s for s in wb.worksheets if "BUSCAR" in s.title.upper()), None)
    if ws is None:
        ws = wb.worksheets[0]

    rows = list(ws.iter_rows(values_only=True))
    header_idx = _find_header(rows)
    if header_idx is None:
        return tuple()

    header = [normalize(c) if c else "" for c in rows[header_idx]]
    c_hosp = _col_index(header, "hospital")
    c_full = _col_index(header, "apellidos")     # "APELLIDOS Y NOMBRES"
    c_nombre = _col_exact(header, "nombre")       # columnas explícitas (si están)
    c_apellido = _col_exact(header, "apellido")
    c_edad = _col_index(header, "edad")
    c_ced = _col_index(header, "cedula")
    c_dir = _col_index(header, "direccion")
    c_obs = _col_index(header, "observ")

    def cell(row, idx):
        if idx is None or idx >= len(row):
            return None
        return clean(row[idx])

    fuente = Fuente(
        tipo="excel",
        nombre=path.name,
        notas="Registro maestro consolidado — sismo Venezuela 2026",
    )

    records: list[Localizado] = []
    for n, row in enumerate(rows[header_idx + 1 :], start=1):
        if not row:
            continue
        full = cell(row, c_full)
        if not full:
            continue
        hosp = cell(row, c_hosp)
        records.append(
            Localizado(
                slug=f"local-{n}-{slug(full) or 'x'}",
                nombre_completo=full,
                nombre=cell(row, c_nombre),
                apellido=cell(row, c_apellido),
                edad=cell(row, c_edad),
                cedula=cell(row, c_ced),
                direccion=cell(row, c_dir),
                observaciones=cell(row, c_obs),
                condicion="desconocido",
                lugar_nombre=hosp,
                lugar_slug=slug(hosp),
                fuente=fuente,
            )
        )
    return tuple(records)


class LocalSource:
    """Búsqueda en memoria sobre el Excel consolidado."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or settings.local_data_path

    def all(self) -> tuple[Localizado, ...]:
        try:
            resolved = _resolve_path(self.path)
            mtime = resolved.stat().st_mtime  # invalida el cache si cambia
            return _load_records(self.path, mtime)
        except Exception:
            # Si el Excel falta o está corrupto, la fuente local queda vacía.
            return tuple()

    def search(self, query: str) -> list[Localizado]:
        tokens = [normalize(t) for t in re.split(r"[\s/]+", query or "") if t.strip()]
        # Ignora partículas ("de", "la"...) salvo que sea lo único escrito.
        significant = [t for t in tokens if t not in PARTICLES]
        needed = significant or tokens
        if not needed:
            return []
        out: list[Localizado] = []
        for rec in self.all():
            name_n = normalize(rec.nombre_completo)
            if all(tok in name_n for tok in needed):
                out.append(rec)
        return out
