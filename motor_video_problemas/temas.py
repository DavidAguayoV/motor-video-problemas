"""Temas de color para el estilo v2: uno por curso, o el que quieras.

Cada tema fija dos colores: el **fondo** (oscuro y desaturado, arriba del
degradé) y el **acento** (brillante: la incógnita, el resultado, el borde de la
caja de resultado, la barra de progreso y el número de paso). Tipografía,
diagramación y animaciones son las mismas en todos los temas.

Se elige así, en este orden:

    motor-video-problemas guion.yaml --color rojo           # línea de comandos
    color: rojo                                          # en el YAML
    color: {fondo: "#2B1838", acento: "#D9A6F2"}         # en el YAML, a medida
    MVP_COLOR=verde motor-video-problemas guion.yaml        # variable de entorno
    (sin nada)                                           # azul

La etiqueta de arriba a la izquierda es el ``nivel:`` del YAML (p. ej. «FÍSICA 1»);
sin ``nivel:``, el nombre del tema.

Este módulo no importa Manim: se puede leer sin costo.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

CURSOS = {
    "azul":     {"nombre": "MI CURSO", "fondo": "#0B1F3A", "acento": "#4DA3FF"},
    "rojo":     {"nombre": "MI CURSO", "fondo": "#3A0F14", "acento": "#FF5A5F"},
    "ambar":    {"nombre": "MI CURSO", "fondo": "#3A2C05", "acento": "#FFC72C"},
    "verde":    {"nombre": "MI CURSO", "fondo": "#0C2B1E", "acento": "#3DDC97"},
    "violeta":  {"nombre": "MI CURSO", "fondo": "#24123F", "acento": "#B388FF"},
    "turquesa": {"nombre": "MI CURSO", "fondo": "#062E33", "acento": "#2DD4D4"},
    "gris":     {"nombre": "MI CURSO", "fondo": "#1F2933", "acento": "#9AA5B1"},
    "lila":     {"nombre": "MI CURSO", "fondo": "#2B1838", "acento": "#D9A6F2"},
}

TEXTO = "#F5F7FA"                 # texto principal, igual en todos los temas
CURSO_POR_DEFECTO = "azul"
VARIABLE_ENTORNO = "MVP_COLOR"
OSCURECER = 0.18                  # el pie del degradé es un 18 % más oscuro que el fondo


@dataclass(frozen=True)
class Tema:
    clave: str
    nombre: str       # la etiqueta fija de arriba (se lee sin depender del color)
    fondo: str        # color base, arriba del degradé
    acento: str
    texto: str = TEXTO

    @property
    def fondo_bajo(self) -> str:
        """El pie del degradé: el mismo tono, ``OSCURECER`` más oscuro."""
        return oscurecer(self.fondo, OSCURECER)


def _hex_valido(c) -> bool:
    return isinstance(c, str) and len(c) == 7 and c.startswith("#") and         all(x in "0123456789abcdefABCDEF" for x in c[1:])


def get_tema(curso=None, etiqueta: str | None = None) -> Tema:
    """El tema pedido: una clave de ``CURSOS`` o un diccionario ``{fondo, acento}``."""
    if isinstance(curso, dict):
        fondo, acento = curso.get("fondo"), curso.get("acento")
        if not (_hex_valido(fondo) and _hex_valido(acento)):
            raise ValueError(f"color a medida: fondo y acento deben ser '#RRGGBB'; no {curso!r}")
        return Tema(clave="propio", nombre=etiqueta or curso.get("nombre", "FÍSICA"),
                    fondo=fondo, acento=acento)
    clave = (curso or CURSO_POR_DEFECTO).strip().lower()
    if clave not in CURSOS:
        raise ValueError(f"Color desconocido: '{curso}'. Disponibles: {', '.join(CURSOS)} "
                         "o un diccionario {fondo: '#RRGGBB', acento: '#RRGGBB'}")
    datos = dict(CURSOS[clave])
    if etiqueta:
        datos["nombre"] = etiqueta
    return Tema(clave=clave, **datos)


def curso_elegido(argumento=None):
    """El tema pedido: el argumento, si no la variable de entorno, si no el de por defecto."""
    return (argumento or os.environ.get(VARIABLE_ENTORNO) or os.environ.get("MVF_COLOR")   # nombre antiguo
            or CURSO_POR_DEFECTO)


# ---------------------------------------------------------------------------
# Aritmética de colores (hex '#RRGGBB')
# ---------------------------------------------------------------------------
def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in rgb)


def mezclar(a: str, b: str, t: float) -> str:
    """``a`` con una fracción ``t`` de ``b`` (t = 0 -> a, t = 1 -> b)."""
    return _hex(x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b)))


def oscurecer(color: str, f: float) -> str:
    return _hex(c * (1 - f) for c in _rgb(color))


def _lab(h: str) -> tuple[float, float, float]:
    """CIELAB (D65): la distancia entre dos colores tal como la ve el ojo."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = map(lin, _rgb(h))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def distancia(a: str, b: str) -> float:
    """ΔE (CIE76). Bajo ~30 dos colores de flecha se confunden en un teléfono."""
    return sum((p - q) ** 2 for p, q in zip(_lab(a), _lab(b))) ** 0.5


def luminancia(h: str) -> float:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = map(lin, _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    """Razón de contraste WCAG entre dos colores."""
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
