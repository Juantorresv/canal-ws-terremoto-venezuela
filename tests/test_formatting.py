"""Pruebas de parseo y formateo (no requieren red)."""

import asyncio

from app.formatting import format_results
from app.bot import ONBOARDING_MSG, _heuristic_query, handle_message
from app.models import Localizado


def _loc(**kw) -> Localizado:
    base = {"slug": "x", "nombreCompleto": kw.pop("nombreCompleto", "GONZALEZ EDGAR")}
    base.update(kw)
    return Localizado.model_validate(base)


def test_split_apellido_por_query():
    loc = _loc(nombreCompleto="GONZALEZ EDGAR")
    nombre, apellido = loc.split_nombre_apellido(query="gonzalez")
    assert apellido.lower() == "gonzalez"
    assert nombre.lower() == "edgar"


def test_split_con_acentos_y_query():
    loc = _loc(nombreCompleto="Albimar González")
    nombre, apellido = loc.split_nombre_apellido(query="gonzalez")
    assert apellido == "González"
    assert nombre == "Albimar"


def test_split_mayusculas_sin_query():
    loc = _loc(nombreCompleto="GONZALEZ MAURA")
    nombre, apellido = loc.split_nombre_apellido()
    assert apellido == "GONZALEZ"
    assert nombre == "MAURA"


def test_heuristic_query_limpia_cortesias():
    assert _heuristic_query("Hola, busco a la señora González por favor").lower() == "gonzález"
    assert "maría" in _heuristic_query("quiero saber de María Gonzalez").lower()


def test_heuristic_query_saludo_vacio():
    # Saludos puros no deben producir término de búsqueda.
    assert _heuristic_query("Hola") == ""
    assert _heuristic_query("buenas tardes, por favor") == ""
    assert _heuristic_query("12345") == ""


def test_onboarding_ante_saludo():
    # "Hola" no busca: dispara el onboarding.
    reply = asyncio.run(handle_message("Hola"))
    assert reply == ONBOARDING_MSG
    assert "nombre" in reply and "apellido" in reply


def test_onboarding_ante_texto_vacio():
    reply = asyncio.run(handle_message("   "))
    assert reply == ONBOARDING_MSG


def test_format_sin_resultados():
    out = format_results([], 0, "Pérez")
    assert "No encontré" in out
    assert "Pérez" in out
    assert "apellido" in out  # guía al usuario


def test_format_con_resultados_y_limite():
    results = [
        _loc(nombreCompleto="GONZALEZ EDGAR", edad="40", cedula="16310437", lugarNombre="HUC"),
        _loc(nombreCompleto="GONZALEZ ROSI", edad="41", lugarNombre="Vargas"),
    ]
    out = format_results(results, total=80, query="González", max_items=1)
    assert "80 coincidencias" in out
    assert "Mostrando las primeras 1" in out
    assert "GONZALEZ EDGAR" in out
    assert "Edad: 40" in out
    assert "Cédula: V-16310437" in out  # estandarizada por el modelo
    assert "GONZALEZ ROSI" not in out  # recortado por max_items


def test_format_omite_cedula_si_falta():
    out = format_results([_loc(nombreCompleto="GONZALEZ MAURA")], total=1, query="González")
    assert "Cédula" not in out  # no se muestra cuando no hay dato
