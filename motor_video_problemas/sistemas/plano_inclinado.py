r"""Bloque que desliza por un plano inclinado (sube hacia la izquierda).

Parámetros en la sección ``sistema:`` del YAML::

    tipo: plano_inclinado
    angulo: theta              # dato en grados
    masa: m
    aceleracion: a             # positiva = baja por el plano
    superficie: lisa           # lisa | rugosa
    fuerzas:
      - {id: peso, rol: peso,   dir: abajo,        mag: m*g,            tex: 'm\vec g'}
      - {id: N,    rol: normal, dir: normal_plano, mag: m*g*cos(theta), tex: '\vec N'}
      - {id: par,  rol: peso,   dir: baja_plano,   mag: m*g*sen(theta), tex: '...', componente: true}
    fantasma: {aceleracion: a0, etiqueta: 'sin fricción'}   # opcional
    cuerpo: [1.3, 1.4]         # opcional: ancho y alto del cuerpo (por defecto 1,5 x 1,0);
    largo_max: 5.2             # opcional: largo máximo del plano (por defecto 6,0)
    largo_flechas: 1.1         # opcional: largo de la flecha más grande (por defecto 1,4)

Para que la animación dure lo que dice la física: ``{mover: {tiempo: fisico, recorrido: L}}``
(ver ``Sistema._mover_fisico``).

Direcciones propias: baja_plano, sube_plano, normal_plano, contra_plano.
Las fuerzas con ``componente: true`` se dibujan más delgadas y no entran en ``dcl``.
"""
from __future__ import annotations

import numpy as np
from manim import DOWN, PI, Arc, FadeIn, Polygon, VGroup, VMobject

from . import registrar
from ..config import ErrorConfig
from ..etiquetas import caja_mobject
from .base import Cuerpo, Sistema, Vector
from .bloque_horizontal import piso


@registrar("plano_inclinado")
class PlanoInclinado(Sistema):
    BRAZOS_LIBRES = True          # sin cuerdas: la alegría puede levantar los brazos
    ANCHO, ALTO = 1.5, 1.0
    LARGO_MAX, LARGO_MIN = 1.4, 0.5
    ALTO_MAX, ANCHO_MAX = 2.7, 7.4

    def direcciones(self):
        return {"baja_plano": self.u, "sube_plano": -self.u,
                "normal_plano": self.n, "contra_plano": -self.n}

    def construir(self):
        z, e = self.zona, self.estilo
        if "cuerpo" in self.p:        # opcional: tamaño del cuerpo (tapa la constante de clase)
            self.ANCHO, self.ALTO = (float(v) for v in self.p["cuerpo"])
        if "largo_flechas" in self.p:
            self.LARGO_MAX = float(self.p["largo_flechas"])
        mag = self.prob.magnitudes.get(self.p.get("masa", "m"))
        rotulo = mag.tex if mag else "m"
        th = np.radians(self.val(self.p.get("angulo", "theta")))
        self.u = np.array([np.cos(th), -np.sin(th), 0.0])     # hacia abajo del plano
        self.n = np.array([np.sin(th), np.cos(th), 0.0])      # normal saliente
        largo = min(float(self.p.get("largo_max", 6.0)), self.ALTO_MAX / np.sin(th), self.ANCHO_MAX / np.cos(th))
        alto, ancho = largo * np.sin(th), largo * np.cos(th)
        y_b = z.abajo + 0.95     # espacio bajo el suelo para el rótulo del peso al final
        x_izq, x_der = z.cx - 0.3 - ancho / 2, z.cx - 0.3 + ancho / 2
        self.cima = np.array([x_izq, y_b + alto, 0.0])
        s0 = 0.25 + self.ANCHO / 2
        self.s_fin = largo - 0.25 - self.ANCHO / 2
        self.s0 = s0

        self.a = self.val(self.p.get("aceleracion", 0))
        pos = lambda a: (lambda t: self.cima + self.u * (s0 + self.s(t, a)) + self.n * (self.ALTO / 2))
        self.bloque = Cuerpo(self, pos(self.a), self.ANCHO, self.ALTO, rotulo,
                             angulo=-th, tam_rotulo=54)
        self.cuerpos_moviles = [self.bloque]

        # Montaje: suelo, cuña y ángulo.
        suelo = piso(self, y_b, z.izq - 0.4, z.der + 0.4, rugosa=False)
        cuna = Polygon(self.cima, [x_izq, y_b, 0], [x_der, y_b, 0])
        cuna.set_fill(e.panel, 1).set_stroke(e.superficie, 3)
        montaje = VGroup(suelo, cuna)
        if self.p.get("superficie") == "rugosa":
            pts = [self.cima + self.u * s + self.n * (0.045 if i % 2 else 0.0)
                   for i, s in enumerate(np.arange(0, largo, 0.09))]
            montaje.add(VMobject().set_points_as_corners(pts).set_stroke(self.color("friccion"), 2.5))
        arco = Arc(radius=0.9, start_angle=PI - th, angle=th, arc_center=[x_der, y_b, 0])
        arco.set_stroke(e.texto_suave, 3)
        rotulo_th = self.tex(r"\theta", font_size=44).set_color(e.texto_suave)
        rotulo_th.move_to(np.array([x_der, y_b, 0]) + 1.25 * np.array([np.cos(PI - th / 2), np.sin(PI - th / 2), 0]))
        montaje.add(arco, rotulo_th)
        self._geo = {"base_izq": (x_izq, y_b), "base_der": (x_der, y_b), "rotulo_th": rotulo_th}

        extra = VGroup()
        fan = self.p.get("fantasma")
        self.a_fantasma = self.val(fan["aceleracion"]) if fan else None
        if fan:
            # rótulo del fantasma sobre la cuña (bajo la superficie), lejos de las flechas
            extra.add(self.crear_fantasma(pos(self.a_fantasma), self.ANCHO, self.ALTO, -th,
                                          fan.get("etiqueta", ""), lado=-self.n,
                                          referencia=self.bloque.centro))

        self.crear_fuerzas(self.p.get("fuerzas", []), {"bloque": self.bloque})

        # Cinemática: flechas paralelas al plano, sobre la cara superior del bloque.
        c = self.bloque.centro
        base_a = lambda: c() + self.n * (self.ALTO / 2 + 0.4) + self.u * 0.2
        base_v = lambda: c() + self.n * (self.ALTO / 2 + 0.95) + self.u * 0.2
        self.vectores["_a"] = Vector(self, base_a, self.u, 1.1, "acel", r"\vec a", lado=self.u, grosor=8)
        self.vectores["_v"] = Vector(self, base_v, self.u, lambda: 1.3 * self._t_velocidad() / self.T_mov,
                                     "velocidad", r"\vec v", lado=self.u, grosor=8)

        ejes = self.crear_ejes(self.bloque, angulo=-th)
        flechas = VGroup(*[v.grupo for v in self.vectores.values()])
        self.capa.add(montaje, self.estela, extra, self.bloque.mob, ejes, flechas)
        return [FadeIn(montaje), FadeIn(self.bloque.mob, shift=DOWN * 0.3)]

    def _t_velocidad(self):
        """Tiempo que lleva acelerando el cuerpo real: con 'mover' físico se detiene al
        llegar abajo (y su flecha de velocidad deja de crecer); si no, el reloj de siempre."""
        if self.s_tope is None or not self.escala or not self.a:
            return self.t
        return min(self.t, float(np.sqrt(2 * self.s_tope / (abs(self.a) * self.escala))))

    def recorrido(self):
        return self.s_fin - self.s0, max(abs(self.a), abs(self.a_fantasma or 0.0))

    def aceleraciones(self):
        return [self.a] + ([self.a_fantasma] if self.a_fantasma is not None else [])

    def obstaculos_extra(self):
        g, z = self._geo, self.zona
        y_b = g["base_der"][1]
        cima = tuple(self.cima[:2])
        return {
            "segmentos": [(cima, g["base_der"], 0.6, "el plano"),
                          (cima, g["base_izq"], 0.4, "la cuña"),
                          ((z.izq - 0.4, y_b), (z.der + 0.4, y_b), 0.6, "el suelo")],
            "cajas": [(caja_mobject(g["rotulo_th"]), "el rótulo θ")],
        }
