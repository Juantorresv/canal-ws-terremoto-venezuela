"""Pruebas de la normalización compartida (app/normalize.py) y el modelo."""

from app.models import Localizado
from app.normalize import (
    canon_lugar,
    clean,
    norm_cedula,
    norm_edad,
    slug,
    split_nombre_apellido,
)


def _loc(**kw) -> Localizado:
    base = {"slug": "s", "nombreCompleto": kw.pop("nombreCompleto", "GONZALEZ EDGAR")}
    base.update(kw)
    return Localizado.model_validate(base)


# --------------------------- clean / placeholders ---------------------------

def test_clean_placeholders_y_espacios():
    assert clean("No documentado") is None
    assert clean("  Sin   información ") is None
    assert clean("\xa0Edgar\\ ") == "Edgar"


# --------------------------- edad ---------------------------

def test_norm_edad():
    assert norm_edad(35) == "35"
    assert norm_edad("Sin información") is None
    assert norm_edad("9 meses") == "9 meses"
    assert norm_edad("8 a") == "8 años"
    assert norm_edad("8 años") == "8 años"      # idempotente
    assert norm_edad("200") is None


# --------------------------- cédula ---------------------------

def test_norm_cedula_canonica_e_idempotente():
    assert norm_cedula("37454987") == "V-37454987"
    assert norm_cedula("24.140.952") == "V-24140952"
    assert norm_cedula("V-24140952") == "V-24140952"   # idempotente
    assert norm_cedula("E-12345678") == "E-12345678"
    assert norm_cedula("No documentado") is None


# --------------------------- split nombre/apellido ---------------------------

def test_split_apellido_primero():
    assert split_nombre_apellido("Aguero Johanna", apellido_primero=True) == ("Johanna", "Aguero")


def test_split_nombre_primero():
    assert split_nombre_apellido("Johanna Aguero", apellido_primero=False) == ("Johanna", "Aguero")


def test_split_autodetecta_por_mayusculas():
    # MAYÚSCULAS -> apellido primero
    assert split_nombre_apellido("GONZALEZ EDGAR") == ("EDGAR", "GONZALEZ")
    # capitalizado -> nombre primero
    assert split_nombre_apellido("Edgar Gonzalez") == ("Edgar", "Gonzalez")


def test_split_con_query_identifica_apellido():
    nombre, apellido = split_nombre_apellido("EDGAR GONZALEZ PEREZ", query="gonzalez")
    assert apellido == "GONZALEZ"


def test_split_descarta_numeracion_y_basura():
    nombre, apellido = split_nombre_apellido("13- Carmen Carmona 137", apellido_primero=True)
    assert not any(c.isdigit() for c in nombre + apellido)


# --------------------------- canon lugar ---------------------------

def test_canon_lugar_unifica_variantes():
    a = canon_lugar("Hospital Pérez Carreño")
    b = canon_lugar("Hosp. Miguel Pérez Carreño (Caracas / La Yaguara)")
    assert a == b


def test_canon_lugar_distingue_los_dos_vargas():
    guaira = canon_lugar("Hosp. Gral. Dr. José María Vargas (La Guaira)")
    caracas = canon_lugar("Hospital Vargas de Caracas")
    assert guaira != caracas and "Guaira" in guaira


def test_slug():
    assert slug("Hospital Pérez Carreño") == "hospital-perez-carreno"
    assert slug(None) is None


# --------------------------- modelo: validadores y split ---------------------

def test_modelo_normaliza_edad_y_cedula():
    loc = _loc(edad="8 a", cedula="24.140.952")
    assert loc.edad == "8 años" and loc.cedula == "V-24140952"


def test_modelo_usa_columnas_explicitas_si_existen():
    loc = _loc(nombreCompleto="RARO ORDEN", nombre="JUAN", apellido="PEREZ")
    assert loc.split_nombre_apellido() == ("JUAN", "PEREZ")


def test_modelo_split_fallback_sin_columnas():
    loc = _loc(nombreCompleto="GONZALEZ EDGAR")  # sin nombre/apellido explícitos
    assert loc.split_nombre_apellido() == ("EDGAR", "GONZALEZ")
