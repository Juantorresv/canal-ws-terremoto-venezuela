"""Pruebas de la fuente local (Excel) y la deduplicación."""

from app.dedup import dedup_key, dedup_merge
from app.local_source import LocalSource
from app.models import Localizado


def _loc(**kw) -> Localizado:
    base = {"slug": kw.pop("slug", "s"), "nombreCompleto": kw.pop("nombreCompleto", "GONZALEZ EDGAR")}
    base.update(kw)
    return Localizado.model_validate(base)


# --------------------------- Deduplicación ---------------------------

def test_dedup_por_cedula_aunque_formato_difiera():
    a = _loc(nombreCompleto="GONZALEZ EDGAR", cedula="16310437")
    b = _loc(nombreCompleto="EDGAR GONZALEZ", cedula="16.310.437")  # misma cédula
    out = dedup_merge([a, b])
    assert len(out) == 1


def test_dedup_por_nombre_y_lugar_sin_cedula():
    a = _loc(nombreCompleto="GONZALEZ MAURA", lugarNombre="Hospital Vargas")
    b = _loc(nombreCompleto="MAURA GONZALEZ", lugarNombre="Hospital Vargas")  # orden distinto
    out = dedup_merge([a, b])
    assert len(out) == 1


def test_no_dedup_si_distinto_lugar():
    a = _loc(nombreCompleto="GONZALEZ MAURA", lugarNombre="Hospital Vargas")
    b = _loc(nombreCompleto="GONZALEZ MAURA", lugarNombre="Clínica El Ávila")
    out = dedup_merge([a, b])
    assert len(out) == 2  # podrían ser personas distintas


def test_dedup_fusiona_campos_faltantes():
    a = _loc(nombreCompleto="GONZALEZ EDGAR", cedula="16310437")  # sin edad
    b = _loc(nombreCompleto="GONZALEZ EDGAR", cedula="16310437", edad="40", direccion="La Guaira")
    out = dedup_merge([a, b])
    assert len(out) == 1
    assert out[0].edad == "40"
    assert out[0].direccion == "La Guaira"


def test_dedup_key_estable_por_set_de_tokens():
    assert dedup_key(_loc(nombreCompleto="A B", lugarNombre="X")) == dedup_key(
        _loc(nombreCompleto="B A", lugarNombre="X")
    )


# --------------------------- Fuente local ---------------------------

def test_local_source_carga_y_busca():
    src = LocalSource()
    recs = src.all()
    assert len(recs) > 1000  # el consolidado tiene ~2900 pacientes

    hits = src.search("Gonzalez")
    assert hits, "debería encontrar apellidos González en el Excel"
    r = hits[0]
    assert r.fuente and r.fuente.tipo == "excel"
    assert r.lugar_nombre  # cada registro trae su hospital


def test_local_source_busqueda_multipalabra():
    # Todos los tokens deben aparecer en el nombre.
    hits = LocalSource().search("gonzalez maura")
    assert all("gonzalez" in h.nombre_completo.lower() for h in hits)
