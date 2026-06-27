"""Modelos de datos del registro de Localizados."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from .normalize import normalize as _normalize
from .normalize import norm_cedula, norm_edad
from .normalize import split_nombre_apellido as _split_na

# Reexportado por compatibilidad: el plegado base vive en `normalize`.
__all__ = ["Fuente", "Localizado", "Meta", "_normalize"]


class Fuente(BaseModel):
    tipo: str | None = None
    nombre: str | None = None
    notas: str | None = None
    url: str | None = None
    fecha: str | None = None


class Localizado(BaseModel):
    """Una persona/registro tal como lo devuelve el API o el Excel local."""

    slug: str
    nombre_completo: str = Field(alias="nombreCompleto")
    # Separación explícita (la trae el Excel consolidado); si falta, se calcula
    # best-effort desde `nombre_completo` al mostrar.
    nombre: str | None = None
    apellido: str | None = None
    edad: str | None = None
    cedula: str | None = None
    direccion: str | None = None
    observaciones: str | None = None
    condicion: str | None = None
    lugar_slug: str | None = Field(default=None, alias="lugarSlug")
    lugar_nombre: str | None = Field(default=None, alias="lugarNombre")
    fuente: Fuente | None = None
    publicado_en: str | None = Field(default=None, alias="publicadoEn")

    model_config = {"populate_by_name": True, "extra": "ignore"}

    @field_validator("edad", mode="before")
    @classmethod
    def _v_edad(cls, v):
        # Estandariza la edad venga de donde venga (API o Excel).
        return norm_edad(v)

    @field_validator("cedula", mode="before")
    @classmethod
    def _v_cedula(cls, v):
        # Estandariza la cédula a formato canónico (V-XXXXXXXX) en toda fuente.
        return norm_cedula(v)

    def split_nombre_apellido(self, query: str | None = None) -> tuple[str, str]:
        """(nombre, apellido). Usa los campos explícitos si existen; si no,
        separa best-effort desde el nombre completo (ver `normalize`)."""
        if self.nombre or self.apellido:
            return (self.nombre or "", self.apellido or "")
        return _split_na(self.nombre_completo, query)


class Meta(BaseModel):
    page: int = 1
    limit: int = 20
    total: int = 0
    total_pages: int = Field(default=0, alias="totalPages")

    model_config = {"populate_by_name": True, "extra": "ignore"}
