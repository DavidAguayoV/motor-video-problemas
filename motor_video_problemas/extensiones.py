"""Punto de extensión para dibujar los cuerpos con figuras propias.

Por defecto cada cuerpo es un bloque redondeado con su rótulo. Si quieres que un
cuerpo se dibuje distinto (un carrito, una caja con textura, un personaje propio),
registra una función que reciba el ``Cuerpo`` y devuelva un mobject de Manim que
siga su posición, y pídela desde el YAML con ``figura:``::

    from manim import Circle, VGroup
    from motor_video_problemas.extensiones import registrar_figura

    @registrar_figura("pelota")
    def pelota(cuerpo, rotulo, tam_rotulo):
        g = VGroup(Circle(radius=min(cuerpo.ancho, cuerpo.alto) / 2).set_fill("#FFB000", 1))
        g.add_updater(lambda m: m.move_to(cuerpo.centro()))
        return g

En el YAML, dentro de ``sistema:``::

    figura: pelota                          # todos los cuerpos
    figura: {tipo: pelota, cuerpos: [m1]}   # solo algunos
    figura: {m1: pelota}                    # una figura por cuerpo

El módulo donde registres tus figuras se carga con ``--extension mis_figuras.py``.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Callable

from .config import ErrorConfig

FIGURAS: dict[str, Callable] = {}


def registrar_figura(nombre: str):
    """Decorador: ``@registrar_figura("pelota")``."""
    def deco(funcion):
        FIGURAS[nombre] = funcion
        return funcion
    return deco


def _tipo(nombre) -> str:
    if nombre not in FIGURAS:
        disponibles = ", ".join(sorted(FIGURAS)) or "ninguna registrada"
        raise ErrorConfig(f"figura '{nombre}' desconocida (disponibles: {disponibles}). "
                          "Regístrala con @registrar_figura y cárgala con --extension.")
    return nombre


def figura_de(sistema, rotulo: str) -> str | None:
    """Qué figura pide el YAML para el cuerpo con este rótulo (None = bloque)."""
    p = getattr(sistema, "p", {}).get("figura")
    if not p:
        return None
    if isinstance(p, str):
        return _tipo(p)
    if not isinstance(p, dict):
        raise ErrorConfig(f"'figura' debe ser un nombre, {{tipo: ..., cuerpos: [...]}} "
                          f"o {{m1: nombre}}; no {p!r}")
    mags = sistema.prob.magnitudes
    tex_de = lambda k: mags[k].tex if k in mags else k
    if "tipo" in p:
        cuerpos = p.get("cuerpos")
        if cuerpos is not None and rotulo not in {tex_de(k) for k in cuerpos}:
            return None
        return _tipo(p["tipo"])
    for k, t in p.items():
        if tex_de(k) == rotulo:
            return _tipo(t)
    return None


def cargar_extension(ruta: str | Path) -> None:
    """Importa un archivo .py del usuario (que registra figuras o sistemas nuevos)."""
    ruta = Path(ruta).resolve()
    if not ruta.is_file():
        raise ErrorConfig(f"no existe la extensión {ruta}")
    spec = importlib.util.spec_from_file_location(f"extension_{ruta.stem}", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
