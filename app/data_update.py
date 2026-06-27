"""Actualización del registro maestro desde el `consolidado.md` (GitHub).

Fuente: el documento Markdown consolidado del repositorio
``ecrespo/OCR-data_Terremoto_Venezuela_24062026`` (tabla «Listado consolidado»),
que ya viene **deduplicado** y con los nombres de hospital unificados. Cada
fila es una persona. Se regenera ``data/pacientes.xlsx`` (lo que lee el bot).

La normalización (nombre/apellido, edad, cédula, limpieza) vive en
``app/normalize.py`` y se comparte con el resto del programa.

Uso por consola::

    python run_update.py             # descarga, normaliza y escribe
    python run_update.py --dry-run   # solo reporta, sin escribir
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import httpx
import openpyxl
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from .config import settings
from .normalize import (
    clean,
    norm_cedula,
    norm_edad,
    normalize,
    parentheticals,
    split_nombre_apellido,
)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_CELL_SPLIT = re.compile(r"(?<!\\)\|")  # divide la fila Markdown por '|' sin escapar


def _split(full: str) -> tuple[str, str]:
    # Las listas vienen en convención "Apellido Nombre".
    return split_nombre_apellido(full, apellido_primero=True)


# --------------------------------------------------------------------------- #
# Registro
# --------------------------------------------------------------------------- #
class _Rec:
    __slots__ = ("hospital", "full", "nombre", "apellido", "edad",
                 "cedula", "direccion", "obs")


def _build(hospital, nombre_full, edad, cedula, procedencia, servicio, nota) -> _Rec | None:
    full = clean(nombre_full)
    if not full:
        return None
    nombre, apellido = _split(full)
    if not nombre or not apellido:  # mandatorios
        return None
    r = _Rec()
    r.hospital = clean(hospital)
    r.full = full.upper()
    r.nombre = nombre.upper()
    r.apellido = apellido.upper()
    r.edad = norm_edad(edad)
    r.cedula = norm_cedula(cedula)
    r.direccion = clean(procedencia)
    paren = parentheticals(full)
    notas = [x for x in (clean(servicio), clean(nota),
                         (paren.upper() if paren else None)) if x]
    r.obs = " · ".join(dict.fromkeys(notas)) if notas else None
    return r


# --------------------------------------------------------------------------- #
# Carga de la fuente (Markdown)
# --------------------------------------------------------------------------- #
def _fetch_md(url: str, timeout: float) -> str:
    resp = httpx.get(url, timeout=timeout, follow_redirects=True)
    resp.raise_for_status()
    return resp.text


def _parse_listado(md_text: str) -> list[list[str]]:
    """Extrae las filas de datos de la tabla «Listado consolidado»."""
    lines = md_text.splitlines()
    start = next((i for i, l in enumerate(lines)
                  if l.strip().lower().startswith("## listado consolidado")), None)
    if start is None:
        raise ValueError("No se encontró la sección «## Listado consolidado» en el documento.")
    end = next((i for i, l in enumerate(lines) if i > start and l.startswith("## ")), len(lines))

    rows = []
    for l in lines[start:end]:
        if not l.lstrip().startswith("|"):
            continue
        cells = [c.strip().replace("\\|", "|") for c in _CELL_SPLIT.split(l.strip())[1:-1]]
        rows.append(cells)
    if len(rows) < 3:
        raise ValueError("La tabla «Listado consolidado» no tiene filas de datos.")
    # rows[0]=encabezado, rows[1]=separador (---), resto=datos
    return [r for r in rows[2:] if len(r) == 7]


def _records_from_md(md_text: str) -> list[_Rec]:
    out = []
    for c in _parse_listado(md_text):
        hospital, nombre, edad, cedula, procedencia, servicio, nota = c
        rec = _build(hospital, nombre, edad, cedula, procedencia, servicio, nota)
        if rec:
            out.append(rec)
    return out


# --------------------------------------------------------------------------- #
# Escritura
# --------------------------------------------------------------------------- #
_HEADER = ["N°", "HOSPITAL", "APELLIDOS Y NOMBRES", "NOMBRE", "APELLIDO",
           "EDAD", "CÉDULA / ID", "DIRECCIÓN", "OBSERVACIONES"]


def _resolve(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else _PROJECT_ROOT / p


def _write(master: list[_Rec], out_path: Path) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "🔍 BUSCAR PACIENTES"
    ws.append(["REGISTRO MAESTRO DE PACIENTES – SISMO VENEZUELA 2026"])
    ws.append(["Para buscar: use Ctrl+F (Windows) o Cmd+F (Mac) y escriba el nombre o cédula"
               "   |   Fuente: consolidado.md (OCR-data_Terremoto_Venezuela_24062026)"])
    ws.append(["Datos transcritos por OCR y registros civiles; pueden contener errores y variar. "
               "Mandatorio: nombre y apellido. Edad/Cédula normalizadas."])
    ws.append(_HEADER)
    for c in ws[4]:
        c.font = Font(bold=True)

    master.sort(key=lambda r: (normalize(r.apellido), normalize(r.nombre)))
    for i, r in enumerate(master, start=1):
        ws.append([i, r.hospital, r.full, r.nombre, r.apellido, r.edad,
                   r.cedula, r.direccion, r.obs])

    for j, w in enumerate([6, 42, 34, 22, 22, 10, 16, 26, 40], start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "A5"
    wb.save(out_path)


# --------------------------------------------------------------------------- #
# Punto de entrada
# --------------------------------------------------------------------------- #
def actualizar(
    md_url: str | None = None,
    out_path: str | None = None,
    *,
    dry_run: bool = False,
    timeout: float = 30.0,
) -> dict:
    """Descarga el consolidado.md, normaliza y regenera el Excel maestro.

    Si la descarga falla, lanza la excepción **sin tocar** el archivo existente.
    Devuelve un diccionario con estadísticas del resultado.
    """
    md_url = md_url or settings.consolidado_md_url
    out = _resolve(out_path or settings.local_data_path)

    md_text = _fetch_md(md_url, timeout)
    master = _records_from_md(md_text)
    if not master:
        raise ValueError("El documento no produjo registros válidos; se aborta para no borrar datos.")

    stats = {
        "fuente": md_url,
        "consolidado": len(master),
        "con_cedula": sum(1 for r in master if r.cedula),
        "con_edad": sum(1 for r in master if r.edad),
        "con_hospital": sum(1 for r in master if r.hospital),
        "hospitales_unicos": len({r.hospital for r in master if r.hospital}),
        "salida": str(out),
        "escrito": False,
    }
    if dry_run:
        return stats

    if out.exists():  # respaldo rotativo antes de sobrescribir
        shutil.copy2(out, out.with_suffix(".prev.xlsx"))
    _write(master, out)
    stats["escrito"] = True
    return stats
