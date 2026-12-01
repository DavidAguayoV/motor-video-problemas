r"""Bloque sobre una superficie horizontal (con o sin fricción).

Parámetros en la sección ``sistema:`` del YAML::

    tipo: bloque_horizontal
    masa: m                    # dato cuyo símbolo va escrito en el bloque
    aceleracion: a             # expresión que gobierna el movimiento
    superficie: lisa           # lisa | rugosa
    fuerzas:
      - {id: F, rol: aplicada, dir: derecha, mag: F, tex: '\vec F'}
      - {id: peso, rol: peso, dir: abajo, mag: m*g, tex: 'm\vec g'}
    fantasma:                  # opcional: segundo bloque para comparar casos
      aceleracion: a0
      etiqueta: 'sin fricción'

Las flechas se dibujan con largo proporcional a ``mag`` (la mayor mide
LARGO_MAX), así la verificación visual es honesta: si N = mg, miden igual.
``origen`` de cada fuerza: ``centro`` (defecto del peso), ``borde`` (cara del
bloque en la dirección de la fuerza, defecto del resto) o ``base``.

Acciones: fuerzas, dcl, resaltar, atenuar, restaurar, ocultar, ejes, mover.
"""
from __future__ import annotations

import numpy as np
from manim import DOWN, RIGHT, FadeIn, Line, VGroup, VMobject

from . import registrar
from .base import Cuerpo, Sistema, Vector


def piso(sistema: Sistema, y: float, izq: float, der: float, rugosa: bool) -> VGroup:
    """Línea de suelo con achurado; con zigzag del color de fricción si es rugosa."""
    e = sistema.estilo
    linea = Line([izq, y, 0], [der, y, 0]).set_stroke(e.superficie, 4)
    rayas = VGroup(*[Line([x, y, 0], [x - 0.22, y - 0.22, 0]) for x in np.arange(izq + 0.2, der, 0.28)])
    rayas.set_stroke(e.superficie, 2, opacity=0.45)
    grupo = VGroup(rayas, linea)
    if rugosa:
        xs = np.arange(izq, der, 0.09)
        pts = [[x, y + (0.05 if i % 2 else 0.0), 0] for i, x in enumerate(xs)]
        grupo.add(VMobject().set_points_as_corners(pts).set_stroke(sistema.color("friccion"), 2.5))
    return grupo


@registrar("bloque_horizontal")
class BloqueHorizontal(Sistema):
    BRAZOS_LIBRES = True          # sin cuerdas: la alegría puede levantar los brazos
    ANCHO, ALTO = 2.0, 1.3

    def construir(self):
        z = self.zona
        if "cuerpo" in self.p:        # opcional: tamaño de la caja
            self.ANCHO, self.ALTO = (float(v) for v in self.p["cuerpo"])
        self.y_piso = z.abajo + 1.1
        self.x0 = z.izq + 1.4
        self.x_fin = z.der - 2.0
        self.a = self.val(self.p.get("aceleracion", 0))
        yc = self.y_piso + self.ALTO / 2

        mag = self.prob.magnitudes.get(self.p.get("masa", "m"))
        self.bloque = Cuerpo(self, lambda t: np.array([self.x0 + self.s(t, self.a), yc, 0.0]),
                             self.ANCHO, self.ALTO, mag.tex if mag else "m", tam_rotulo=62)
        self.cuerpos_moviles = [self.bloque]

        suelo = piso(self, self.y_piso, z.izq - 0.4, z.der + 0.4, self.p.get("superficie") == "rugosa")
        extra = VGroup()
        fan = self.p.get("fantasma")
        self.a_fantasma = self.val(fan["aceleracion"]) if fan else None
        if fan:
            extra.add(self.crear_fantasma(
                lambda t: np.array([self.x0 + self.s(t, self.a_fantasma), yc, 0.0]),
                self.ANCHO, self.ALTO, 0.0, fan.get("etiqueta", ""), referencia=self.bloque.centro))

        self.crear_fuerzas(self.p.get("fuerzas", []), {"bloque": self.bloque})
        # Si hay fuerzas hacia la izquierda (fricción), el bloque parte más a la
        # derecha para que la flecha y su rótulo no se salgan de la pantalla.
        izq = max([v.largo() for v in self.vectores.values() if v.dir()[0] < -0.5], default=0.0)
        self.x0 = max(self.x0, z.izq + self.ANCHO / 2 + izq + 0.55)
        self.bloque.mob.move_to(self.bloque.centro())

        # Cinemática sobre el bloque: aceleración constante y velocidad que crece con t.
        c = self.bloque.centro
        y_a = self.y_piso + self.ALTO + self.LARGO_MAX + 0.3
        y_v = y_a + 0.6
        self.vectores["_a"] = Vector(self, lambda: np.array([c()[0] - 0.7, y_a, 0]), RIGHT, 1.3,
                                     "acel", r"\vec a", lado=RIGHT, grosor=8)
        self.vectores["_v"] = Vector(self, lambda: np.array([c()[0] - 0.7, y_v, 0]), RIGHT,
                                     lambda: 2.0 * self.t / self.T_mov, "velocidad", r"\vec v",
                                     lado=RIGHT, grosor=8)

        ejes = self.crear_ejes(self.bloque)
        flechas = VGroup(*[v.grupo for v in self.vectores.values()])
        self.capa.add(suelo, self.estela, extra, self.bloque.mob, ejes, flechas)
        return [FadeIn(suelo), FadeIn(self.bloque.mob, shift=DOWN * 0.3)]

    def recorrido(self):
        return self.x_fin - self.x0, max(abs(self.a), abs(self.a_fantasma or 0.0))

    def obstaculos_extra(self):
        z, y = self.zona, self.y_piso
        return {"segmentos": [((z.izq - 0.4, y), (z.der + 0.4, y), 0.6, "el suelo")]}
