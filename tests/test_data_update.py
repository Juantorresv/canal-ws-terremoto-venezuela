"""Pruebas del parseo y construcción de registros desde el consolidado.md."""

from app.data_update import _build, _parse_listado, _records_from_md

_MD = """\
# Consolidado

## Resumen

| Hospital | Personas |
| --- | ---: |
| X | 1 |

## Listado consolidado

| Hospital / Área | Nombre | Edad | Cédula | Procedencia / Zona | Servicio / Lista | Nota |
| --- | --- | :--: | --- | --- | --- | --- |
| Hosp. Vargas de Caracas | Aguero Johanna | 26 | 37454987 | Nuevo Jesús | Registro | Fuente: dropbox |
| Hosp. Vargas de Caracas | Álvarez Maikeli |  | 300454425 | La Guaira | Reporte | Politraumatismo |
| Periférico de Catia | Solo |  |  |  | Lista | sin apellido |

## Notas de consolidación

- nota final
"""


def test_build_requiere_nombre_y_apellido():
    assert _build("Hosp", "SoloApellido", None, None, None, None, None) is None
    assert _build("Hosp", "", None, None, None, None, None) is None
    assert _build("Hosp", "Perez Juan", None, None, None, None, None) is not None


def test_build_convencion_apellido_primero():
    r = _build("Hosp", "Aguero Johanna", "26", "37454987", None, None, None)
    assert r.apellido == "AGUERO" and r.nombre == "JOHANNA"
    assert r.edad == "26" and r.cedula == "V-37454987"


def test_parse_listado_extrae_filas_de_datos():
    rows = _parse_listado(_MD)
    assert len(rows) == 3            # excluye encabezado y separador
    assert all(len(r) == 7 for r in rows)
    assert rows[0][1] == "Aguero Johanna"


def test_records_descarta_nombre_de_un_solo_token():
    recs = _records_from_md(_MD)
    # "Solo" no tiene apellido -> se descarta; quedan 2
    assert len(recs) == 2
    r = recs[0]
    assert r.apellido == "AGUERO" and r.nombre == "JOHANNA"
    assert r.hospital == "Hosp. Vargas de Caracas"        # se conserva tal cual
    assert r.direccion == "Nuevo Jesús"


def test_records_es_determinista():
    assert len(_records_from_md(_MD)) == len(_records_from_md(_MD))
