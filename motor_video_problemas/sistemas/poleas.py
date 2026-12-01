r"""Sistemas con polea ideal: máquina de Atwood y bloque sobre mesa + masa colgante.

Parámetros comunes en la sección ``sistema:`` del YAML::

    masas: [m1, m2]            # claves de los datos (m2 es la que baja)
    aceleracion: a             # magnitud común de la aceleración
    fuerzas:                   # cada fuerza indica sobre qué cuerpo actúa
      - {id: T1, cuerpo: m1, rol: tension, dir: arriba, mag: T, tex: '\vec T'}

Tipos:
    atwood       m1 a la izquierda (sube), m2 a la derecha (baja)
    mesa_polea   m1 sobre la mesa (se mueve a la derecha), m2 colgando (baja);
                 opción ``superficie: rugosa``
"""
from __future__ import annotations

import numpy as np
from manim import (DOWN, LEFT, PI, RIGHT, UP, Arc, Circle, FadeIn, Line, Rectangle, VGroup,
                   VMobject, always_redraw)

from . import registrar
from .base import Cuerpo, Sistema, Vector, poligono_circulo, poligono_rect


class _ConPolea(Sistema):
    R = 0.5
    OPACIDAD_ESTELA = 0.2   # las marcas verticales se apilan: más tenues

    def _masas(self):
        k1, k2 = self.p.get("masas", ["m1", "m2"])
        return self.prob.magnitudes[k1], self.prob.magnitudes[k2]

    def _polea(self, centro: np.ndarray, sentido: float) -> VGroup:
        """Polea que gira según el desplazamiento de la cuerda (sentido ±1)."""
        e = self.estilo
        disco = Circle(radius=self.R).set_fill(e.panel, 1).set_stroke(e.cuerpo_borde, 3).move_to(centro)
        eje = Circle(radius=0.07).set_fill(e.cuerpo_borde, 1).set_stroke(width=0).move_to(centro)

        def rayos():
            phi = sentido * self.s(self.t, self.a) / self.R
            g = VGroup(*[Line(centro, centro + 0.8 * self.R * np.array([np.cos(phi + k * 2 * PI / 3),
                                                                          np.sin(phi + k * 2 * PI / 3), 0]))
                         for k in range(3)])
            return g.set_stroke(e.cuerpo_borde, 3, opacity=0.8)
        return VGroup(disco, always_redraw(rayos), eje)

    def _cuerda(self, p, q):
        return Line(p, q).set_stroke(self.estilo.texto_suave, 3.5)

    def _cinematica(self, cuerpo: Cuerpo, d: np.ndarray, desplazamiento: np.ndarray,
                    lado: np.ndarray, sufijo: str, largo_a: float = 1.0, largo_v: float = 1.4,
                    separacion: float = 0.55):
        """Flechas a y v junto a un cuerpo; `desplazamiento` las ubica respecto al centro."""
        base_a = lambda: cuerpo.centro() + desplazamiento - d * 0.5
        base_v = lambda: cuerpo.centro() + desplazamiento + lado * separacion - d * 0.5
        # rótulos más allá de la punta: al costado chocarían con la flecha vecina
        self.vectores["_a" + sufijo] = Vector(self, base_a, d, largo_a, "acel", r"\vec a",
                                              lado=d, grosor=8)
        self.vectores["_v" + sufijo] = Vector(self, base_v, d, lambda: largo_v * self.t / self.T_mov,
                                              "velocidad", r"\vec v", lado=d, grosor=8)


@registrar("atwood")
class Atwood(_ConPolea):
    R = 0.9
    ANCHO = 1.2
    LARGO_MAX, LARGO_MIN = 1.2, 0.45
    RECORRIDO = 1.0

    def construir(self):
        z, e = self.zona, self.estilo
        self.a = self.val(self.p.get("aceleracion", 0))
        M1, M2 = self._masas()
        m_max = max(M1.valor, M2.valor)
        h1, h2 = 1.1 * M1.valor / m_max, 1.1 * M2.valor / m_max
        pc = np.array([z.cx, z.arriba - 0.95, 0.0])
        x1, x2 = pc[0] - self.R, pc[0] + self.R
        y1, y2 = z.abajo + 1.25, z.abajo + 2.35      # m1 abajo, m2 arriba: se cruzan
        self.m1 = Cuerpo(self, lambda t: np.array([x1, y1 + self.s(t, self.a), 0]), self.ANCHO, h1,
                         M1.tex, tam_rotulo=50)
        self.m2 = Cuerpo(self, lambda t: np.array([x2, y2 - self.s(t, self.a), 0]), self.ANCHO, h2,
                         M2.tex, tam_rotulo=50)
        self.cuerpos_moviles = [self.m1, self.m2]

        techo_y = z.arriba - 0.1
        techo = VGroup(Line([pc[0] - 1.6, techo_y, 0], [pc[0] + 1.6, techo_y, 0]).set_stroke(e.superficie, 4),
                       *[Line([x, techo_y, 0], [x + 0.18, techo_y + 0.18, 0]).set_stroke(e.superficie, 2, opacity=0.45)
                         for x in np.arange(pc[0] - 1.5, pc[0] + 1.5, 0.25)])
        soporte = Line([pc[0], techo_y, 0], pc).set_stroke(e.superficie, 5)
        arco = Arc(radius=self.R, start_angle=0, angle=PI, arc_center=pc).set_stroke(e.texto_suave, 3.5)
        cuerdas = VGroup(
            always_redraw(lambda: self._cuerda([x1, pc[1], 0], self.m1.centro() + UP * h1 / 2)),
            always_redraw(lambda: self._cuerda([x2, pc[1], 0], self.m2.centro() + UP * h2 / 2)))
        montaje = VGroup(techo, soporte, cuerdas, arco, self._polea(pc, sentido=-1.0))
        self._geo = {"pc": pc, "x1": x1, "x2": x2, "h1": h1, "h2": h2, "techo_y": techo_y}

        self.crear_fuerzas(self.p.get("fuerzas", []), {"m1": self.m1, "m2": self.m2})
        fuera = self.ANCHO / 2 + 0.45
        self._cinematica(self.m1, UP, LEFT * fuera, LEFT, "1")
        self._cinematica(self.m2, DOWN, RIGHT * fuera, RIGHT, "2")

        flechas = VGroup(*[v.grupo for v in self.vectores.values()])
        self.capa.add(self.estela, montaje, self.m1.mob, self.m2.mob, flechas)
        return [FadeIn(montaje), FadeIn(self.m1.mob, shift=DOWN * 0.2), FadeIn(self.m2.mob, shift=DOWN * 0.2)]

    def recorrido(self):
        return self.RECORRIDO, abs(self.a)

    def obstaculos_extra(self):
        g = self._geo
        pc = g["pc"]
        tope1 = self.m1.centro() + UP * g["h1"] / 2
        tope2 = self.m2.centro() + UP * g["h2"] / 2
        return {
            "segmentos": [((g["x1"], pc[1]), tope1, 0.8, "la cuerda"),
                          ((g["x2"], pc[1]), tope2, 0.8, "la cuerda"),
                          ((pc[0] - 1.6, g["techo_y"]), (pc[0] + 1.6, g["techo_y"]), 0.6, "el techo")],
            "poligonos": [(poligono_circulo(pc, self.R), 1.2, "la polea")],
        }


@registrar("mesa_polea")
class MesaPolea(_ConPolea):
    R = 0.4
    LARGO_MAX, LARGO_MIN = 1.0, 0.33

    def construir(self):
        z, e = self.zona, self.estilo
        self.a = self.val(self.p.get("aceleracion", 0))
        M1, M2 = self._masas()
        w1, h1 = 1.5, 0.9
        lado2 = 0.9 * (M2.valor / M1.valor) ** (1 / 3)
        y_mesa = z.arriba - 2.15
        x_borde = z.cx + 1.5
        y_cuerda = y_mesa + h1 / 2
        pc = np.array([x_borde + 0.45, y_cuerda - self.R, 0.0])
        x2 = pc[0] + self.R

        # Recorrido: m2 parte cerca de la polea y baja hasta el borde inferior de la zona.
        y2_ini = pc[1] - 0.3 - lado2 / 2
        y2_min = z.abajo + 0.1 + self.LARGO_MAX * M2.valor / M1.valor + lado2 / 2
        self.D = max(y2_ini - y2_min, 0.5)
        x1_fin = x_borde - 0.62 - w1 / 2      # m1 frena antes de llegar a la polea
        x1_ini = x1_fin - self.D

        self.m1 = Cuerpo(self, lambda t: np.array([x1_ini + self.s(t, self.a), y_mesa + h1 / 2, 0]),
                         w1, h1, M1.tex, tam_rotulo=54)
        self.m2 = Cuerpo(self, lambda t: np.array([x2, y2_ini - self.s(t, self.a), 0]),
                         lado2, lado2, M2.tex, tam_rotulo=46)
        self.cuerpos_moviles = [self.m1, self.m2]

        # Mesa: cubierta + pata; soporte de la polea en la esquina.
        izq = z.izq - 0.4
        cubierta = Rectangle(width=x_borde - izq, height=0.25).move_to([(x_borde + izq) / 2, y_mesa - 0.125, 0])
        cubierta.set_fill(e.panel, 1).set_stroke(e.superficie, 3)
        # la pata termina en el borde de la zona para no invadir el texto de abajo
        pata = Rectangle(width=0.25, height=y_mesa - 0.25 - z.abajo)
        pata.move_to([x_borde - 0.5, (y_mesa - 0.25 + z.abajo) / 2, 0]).set_fill(e.panel, 1).set_stroke(e.superficie, 2)
        mesa = VGroup(pata, cubierta)
        if self.p.get("superficie") == "rugosa":
            xs = np.arange(izq, x_borde, 0.09)
            pts = [[x, y_mesa + (0.045 if i % 2 else 0.0), 0] for i, x in enumerate(xs)]
            mesa.add(VMobject().set_points_as_corners(pts).set_stroke(self.color("friccion"), 2.5))
        soporte = Line([x_borde, y_mesa, 0], pc).set_stroke(e.superficie, 5)
        arco = Arc(radius=self.R, start_angle=0, angle=PI / 2, arc_center=pc).set_stroke(e.texto_suave, 3.5)
        cuerdas = VGroup(
            always_redraw(lambda: self._cuerda(self.m1.centro() + RIGHT * w1 / 2, [pc[0], y_cuerda, 0])),
            always_redraw(lambda: self._cuerda([x2, pc[1], 0], self.m2.centro() + UP * lado2 / 2)))
        montaje = VGroup(mesa, soporte, cuerdas, arco, self._polea(pc, sentido=-1.0))
        self._geo = {"pc": pc, "x2": x2, "w1": w1, "lado2": lado2, "y_cuerda": y_cuerda,
                     "y_mesa": y_mesa, "x_borde": x_borde, "izq": izq,
                     "pata_c": pata.get_center(), "pata_h": pata.height}

        self.crear_fuerzas(self.p.get("fuerzas", []), {"m1": self.m1, "m2": self.m2})
        # m1: flechas bajo la cubierta de la mesa; m2: a la derecha del bloque colgante.
        self._cinematica(self.m1, RIGHT, DOWN * (h1 / 2 + 0.7) + RIGHT * 0.65, DOWN, "1",
                         largo_a=0.9, largo_v=1.2, separacion=0.72)
        self._cinematica(self.m2, DOWN, RIGHT * (lado2 / 2 + 0.58), RIGHT, "2", separacion=0.66)

        flechas = VGroup(*[v.grupo for v in self.vectores.values()])
        self.capa.add(self.estela, montaje, self.m1.mob, self.m2.mob, flechas)
        return [FadeIn(montaje), FadeIn(self.m1.mob, shift=DOWN * 0.2), FadeIn(self.m2.mob, shift=DOWN * 0.2)]

    def recorrido(self):
        return self.D, abs(self.a)

    def obstaculos_extra(self):
        g = self._geo
        pc = g["pc"]
        cara = self.m1.centro() + RIGHT * g["w1"] / 2
        tope2 = self.m2.centro() + UP * g["lado2"] / 2
        return {
            "segmentos": [(cara, (pc[0], g["y_cuerda"]), 0.8, "la cuerda"),
                          ((g["x2"], pc[1]), tope2, 0.8, "la cuerda"),
                          ((g["izq"], g["y_mesa"]), (g["x_borde"], g["y_mesa"]), 0.6, "la mesa")],
            "poligonos": [(poligono_circulo(pc, self.R), 1.2, "la polea"),
                          (poligono_rect(g["pata_c"], 0.25, g["pata_h"]), 0.3, "la pata")],
        }
