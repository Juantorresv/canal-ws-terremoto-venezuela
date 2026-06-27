"""Normalización y estandarización **compartida** por todo el programa.

Punto único de verdad para: plegado de acentos/mayúsculas, detección de
valores vacíos (placeholders), limpieza de celdas, normalización de edad y
cédula, separación nombre/apellido y canonicalización de lugar/hospital.

Cualquier módulo que necesite normalizar debe importar de aquí, para que la
limpieza al **ingresar** datos y al **leer/mostrar** datos no diverjan.
"""
from __future__ import annotations

import re
import unicodedata

# --------------------------------------------------------------------------- #
# Plegado base (acentos + minúsculas)
# --------------------------------------------------------------------------- #
def normalize(text: str | None) -> str:
    """Minúsculas y sin acentos, para comparaciones tolerantes."""
    if text is None:
        return ""
    nfkd = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c)).strip()


# --------------------------------------------------------------------------- #
# Valores que significan "vacío" y limpieza de celdas
# --------------------------------------------------------------------------- #
PLACEHOLDERS = {
    "", "no documentado", "sin informacion", "sin informacion.", "s/i", "s/n",
    "n/a", "-", "s/p", "no aplica", "nd", "no se tiene informacion",
    "no especifica", "desconocido", "no posee", "ninguna", "ninguno", "(?)",
}

# Partículas de nombres/apellidos y artículos: no aportan a la búsqueda por
# tokens y suelen aparecer como relleno ("de la cruz", "del valle").
PARTICLES = {
    "de", "del", "la", "las", "los", "el", "y", "e", "san", "santa",
    "da", "do", "dos", "un", "una", "a",
}

# Tokens basura que no forman parte de un nombre propio.
JUNK_TOKENS = {
    "sr", "sra", "srta", "menor", "nino", "nina", "piso", "hijo", "hija",
    "esposa", "esposo", "madre", "padre", "bebe",
} | PARTICLES

CEDULA_MIN_DIGITS = 6  # mínimo de dígitos para tratar una cédula como válida
CEDULA_MAX_DIGITS = 9

_PAREN_RE = re.compile(r"\(([^)]*)\)")


def clean(value) -> str | None:
    """Texto limpio o None si el valor representa "vacío"."""
    if value is None:
        return None
    s = str(value).replace("\xa0", " ").replace("\\", " ").strip()
    s = re.sub(r"\s+", " ", s).strip(" ·|")
    if normalize(s) in PLACEHOLDERS:
        return None
    return s or None


# --------------------------------------------------------------------------- #
# Edad
# --------------------------------------------------------------------------- #
def norm_edad(value) -> str | None:
    """Edad estandarizada: número (1-129), "N meses", "N años", "N-M años"."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        n = int(value)
        return str(n) if 0 < n < 130 else None
    s = clean(value)
    if not s:
        return None
    low = normalize(s)
    if low in PLACEHOLDERS:
        return None
    if low.isdigit():
        n = int(low)
        return str(n) if 0 < n < 130 else None
    m = re.match(r"^(\d+)\s*(m|mes|meses)\b", low)
    if m:
        return f"{int(m.group(1))} meses"
    m = re.match(r"^(\d+)\s*(a|ano|anos|year|years|año|años)\b", low)
    if m:
        return f"{int(m.group(1))} años"
    m = re.match(r"^(\d+)\s*-\s*(\d+)$", low)
    if m:
        return f"{m.group(1)}-{m.group(2)} años"
    return None


# --------------------------------------------------------------------------- #
# Cédula
# --------------------------------------------------------------------------- #
def norm_cedula(value) -> str | None:
    """Cédula canónica ``V-XXXXXXXX`` cuando hay dígitos suficientes."""
    s = clean(value)
    if not s:
        return None
    if normalize(s) in PLACEHOLDERS:
        return None
    prefix = "V"
    mp = re.match(r"^\s*([veEjJgGV])\b", s)
    if mp:
        prefix = mp.group(1).upper()
    digits = re.sub(r"\D", "", s)
    if CEDULA_MIN_DIGITS <= len(digits) <= CEDULA_MAX_DIGITS:
        return f"{prefix}-{digits}"
    return s.upper()


def cedula_digits(value: str | None) -> str:
    """Solo los dígitos de una cédula (para comparar/deduplicar)."""
    return re.sub(r"\D", "", value or "")


def slug(text: str | None) -> str | None:
    """Slug en minúsculas, sin acentos, separado por guiones."""
    if not text:
        return None
    s = re.sub(r"[^a-z0-9]+", "-", normalize(text)).strip("-")
    return s or None


# --------------------------------------------------------------------------- #
# Nombre / apellido
# --------------------------------------------------------------------------- #
def parentheticals(full: str) -> str:
    """Texto entre paréntesis (p. ej. "(MENOR)"), unido por espacios."""
    return " ".join(p.strip() for p in _PAREN_RE.findall(full or "")).strip()


def _name_tokens(full: str) -> list[str]:
    base = _PAREN_RE.sub(" ", full or "").replace("/", " ")
    base = re.sub(r"^\s*\d+\s*[-.)]\s*", " ", base)  # numeración de lista
    tokens = [t for t in re.split(r"\s+", base.strip()) if t]
    return [t for t in tokens
            if not any(ch.isdigit() for ch in t) and normalize(t) not in JUNK_TOKENS]


def split_nombre_apellido(
    full: str,
    query: str | None = None,
    apellido_primero: bool | None = None,
) -> tuple[str, str]:
    """Separa ``full`` en (nombre, apellido). Best-effort.

    - ``query``: si se da y coincide con un token, ese token es el apellido
      (útil al mostrar resultados de una búsqueda por apellido).
    - ``apellido_primero``: convención del texto. ``True`` = "Apellido Nombre"
      (planillas), ``False`` = "Nombre Apellido". ``None`` = autodetecta por
      mayúsculas (MAYÚSCULAS ⇒ apellido primero).
    """
    tokens = _name_tokens(full)
    if not tokens:
        return ("", "")
    if len(tokens) == 1:
        return ("", tokens[0])

    if query:
        q = normalize(query)
        for i, tok in enumerate(tokens):
            if q and q in normalize(tok):
                nombre = " ".join(tokens[:i] + tokens[i + 1:])
                return (nombre, tok)

    if apellido_primero is None:
        apellido_primero = (full or "").isupper()

    if apellido_primero:
        if len(tokens) == 2:
            return (tokens[1], tokens[0])
        if len(tokens) == 3:
            return (tokens[2], " ".join(tokens[:2]))
        return (" ".join(tokens[2:]), " ".join(tokens[:2]))
    return (tokens[0], " ".join(tokens[1:]))


# --------------------------------------------------------------------------- #
# Lugar / hospital (canonicalización para deduplicar entre fuentes)
# --------------------------------------------------------------------------- #
_LUGAR_RULES = [
    ("perez carreno", "Hospital Miguel Pérez Carreño"),
    ("domingo luciani", "Hospital Dr. Domingo Luciani"),
    ("carlos arvelo", "Hospital Militar Dr. Carlos Arvelo"),
    ("perez de leon", "Hospital Ana Francisca Pérez de León II"),
    ("ana francisca", "Hospital Ana Francisca Pérez de León II"),
    ("ricardo baquero", "Hospital Dr. Ricardo Baquero González"),
    ("universitario de caracas", "Hospital Universitario de Caracas"),
    ("ucv", "Hospital Universitario de Caracas"),
    ("materno infantil del valle", "Hospital Materno Infantil del Valle"),
    ("hugo chavez", "Hospital Materno Infantil del Valle"),
    ("jose gregorio hernandez", "Hospital Dr. José Gregorio Hernández"),
    ("general del oeste", "Hospital Dr. José Gregorio Hernández"),
    ("de los rios", "Hospital J.M. de los Ríos"),
    ("pariata", "Hospital de Pariata"),
    ("clinica el avila", "Clínica El Ávila"),
    ("centro de acopio caraballeda", "Centro de Acopio Caraballeda"),
    ("campo de golf", "Sobrevivientes Campo de Golf Caribe"),
    ("playa los cocos", "Sobrevivientes Campo de Golf Caribe"),
    ("seguro social la guaira", "Seguro Social La Guaira (IVSS)"),
    ("nuevas generaciones", "IVSS — Misiones Nuevas Generaciones"),
    ("chacao", "Rescatados — Alcaldía de Chacao"),
    ("terremoto", "Sobrevivientes — Terremoto 24/06"),
]


def canon_lugar(value) -> str | None:
    """Nombre canónico del lugar/hospital, para comparar entre fuentes.

    Distingue los dos «Vargas» (La Guaira vs Caracas) y unifica el resto de
    variantes de transcripción a un nombre estable. Devuelve None si el valor
    no identifica un lugar.
    """
    s = clean(value)
    if not s:
        return None
    n = normalize(s)
    if n in PLACEHOLDERS or n == "hospital":
        return None
    if "no se tiene informacion" in n or "sin identificar" in n or n.startswith("personas en residencias"):
        return None
    if "vargas" in n:
        if any(k in n for k in ("guaira", "jose maria", "maria vargas")):
            return "Hospital José María Vargas (La Guaira)"
        return "Hospital Vargas de Caracas"
    if "catia" in n:
        return "Periférico de Catia"
    if "cruz roja" in n:
        return "Cruz Roja"
    for key, canonical in _LUGAR_RULES:
        if key in n:
            return canonical
    return s
