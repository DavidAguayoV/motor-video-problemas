"""Registro de sistemas físicos animados.

Cada archivo de esta carpeta define uno o más sistemas y los registra con
``@registrar("nombre")``. Se importan solos: para agregar un sistema nuevo
basta con crear el archivo, sin tocar la escena base ni este registro.
"""
from __future__ import annotations

import importlib
import pkgutil

from ..config import ErrorConfig

_REGISTRO: dict[str, type] = {}


def registrar(nombre: str):
    def deco(cls):
        _REGISTRO[nombre] = cls
        cls.tipo = nombre
        return cls
    return deco


def _cargar_modulos():
    for info in pkgutil.iter_modules(__path__):
        if info.name != "base":
            importlib.import_module(f"{__name__}.{info.name}")


def tipos_disponibles() -> list[str]:
    _cargar_modulos()
    return sorted(_REGISTRO)


def clase_sistema(tipo: str, donde: str = "") -> type:
    """La clase registrada con ese nombre (sirve para saber, antes de armar la
    escena, si el sistema necesita la cámara 3D: ``ES_3D``)."""
    _cargar_modulos()
    if tipo not in _REGISTRO:
        raise ErrorConfig(f"{donde or 'el guion'}: sistema '{tipo}' no existe. "
                          f"Disponibles: {', '.join(sorted(_REGISTRO))}")
    return _REGISTRO[tipo]


def es_3d(tipo: str) -> bool:
    return bool(getattr(clase_sistema(tipo), "ES_3D", False))


def crear_sistema(problema, estilo, zona, tpl):
    tipo = problema.sistema["tipo"]
    klass = clase_sistema(tipo, problema.ruta.name)
    params = {k: v for k, v in problema.sistema.items() if k != "tipo"}
    return klass(problema, params, estilo, zona, tpl)
