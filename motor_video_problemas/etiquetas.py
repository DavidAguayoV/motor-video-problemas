"""Ubicación automática de los rótulos de vectores, sin superposiciones.

Cada cuadro, después de mover cuerpos y flechas, el gestor recorre los rótulos
visibles en orden (fuerzas y luego cinemática) y elige para cada uno la
posición candidata de menor costo. Penaliza cruzar flechas, cuerpos, cuerdas,
superficies u otros rótulos, y salir de la zona del sistema. Para que los
rótulos no salten de un lado a otro, la posición actual se conserva salvo que
otra sea claramente mejor, y el cambio se hace con una transición corta.

Los conflictos que no logra evitar quedan registrados y la escena los informa
al terminar el render (sirve de control de calidad automático).
"""
from __future__ import annotations

import numpy as np
from manim import Mobject

MARGEN = 0.05          # holgura alrededor de cada rótulo
HISTERESIS = 0.3       # ventaja mínima para cambiar de posición
T_TRANSICION = 0.3     # s que tarda un rótulo en cambiar de lado
DURACION_MINIMA = 0.2  # s: conflictos más breves no se informan


def caja_de(centro, ancho: float, alto: float, margen: float = 0.0):
    x, y = centro[0], centro[1]
    return (x - ancho / 2 - margen, y - alto / 2 - margen, x + ancho / 2 + margen, y + alto / 2 + margen)


def caja_mobject(m):
    return (m.get_left()[0], m.get_bottom()[1], m.get_right()[0], m.get_top()[1])


def solape(a, b) -> float:
    dx = min(a[2], b[2]) - max(a[0], b[0])
    dy = min(a[3], b[3]) - max(a[1], b[1])
    return dx * dy if dx > 0 and dy > 0 else 0.0


def segmento_cruza(p, q, c) -> bool:
    """Liang–Barsky: ¿el segmento pq toca la caja c?"""
    x0, y0, x1, y1 = c
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pk) < 1e-12:
            if qk < 0:
                return False
        else:
            r = qk / pk
            if pk < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return True


def poligono_cruza(poly: np.ndarray, c) -> bool:
    """Ejes separadores: ¿el polígono convexo toca la caja c?"""
    rect = np.array([[c[0], c[1]], [c[2], c[1]], [c[2], c[3]], [c[0], c[3]]])
    ejes = [np.array([1.0, 0.0]), np.array([0.0, 1.0])]
    for i in range(len(poly)):
        borde = poly[(i + 1) % len(poly)] - poly[i]
        ejes.append(np.array([-borde[1], borde[0]]))
    for eje in ejes:
        a, b = poly @ eje, rect @ eje
        if a.max() < b.min() or b.max() < a.min():
            return False
    return True


class GestorEtiquetas:
    def __init__(self, sistema):
        self.s = sistema
        self.estado: dict[str, dict] = {}
        self.conflictos: dict[tuple, list] = {}
        self.t = 0.0
        self.mob = Mobject()
        self.mob.add_updater(lambda _m, dt: self.actualizar(dt))

    # ---- cuadro a cuadro -------------------------------------------------------
    def actualizar(self, dt: float):
        self.t += dt
        s, z = self.s, self.s.zona
        segs, polys, cajas = s.obstaculos()
        # abajo queda el título del paso: los rótulos no pueden bajar tanto
        limites = (max(z.izq, -4.4), z.abajo - 0.25, min(z.der, 4.4), z.arriba + 0.05)
        for vid, v in s.rotulos_ordenados():     # fuerzas, rótulos libres, cinemática
            m = v.etiqueta
            op = v.opacidad_rotulo()
            if op < 0.05:
                m.set_opacity(0)
                self.estado.pop(vid, None)
                continue
            cands = v.candidatos_rotulo()
            evaluados = {}
            for k, (clave, centro) in enumerate(cands):
                costo, motivos = self._costo(vid, centro, v.ancho_etq, v.alto_etq, segs, polys, cajas, limites)
                evaluados[clave] = (costo + 0.15 * k, motivos, centro)
            mejor = min(evaluados, key=lambda c: evaluados[c][0])

            est = self.estado.get(vid)
            if est is None:
                est = self.estado[vid] = {"clave": mejor, "previa": None, "mezcla": 1.0}
            elif mejor != est["clave"] and evaluados[mejor][0] + HISTERESIS < evaluados[est["clave"]][0]:
                est.update(previa=est["clave"], clave=mejor, mezcla=0.0)
            est["mezcla"] = min(1.0, est["mezcla"] + dt / T_TRANSICION)

            pos = evaluados[est["clave"]][2]
            if est["previa"] is not None and est["mezcla"] < 1.0:
                a = est["mezcla"] ** 2 * (3 - 2 * est["mezcla"])
                pos = (1 - a) * evaluados[est["previa"]][2] + a * pos
            m.move_to(pos)
            m.set_opacity(op)
            cajas.append((caja_de(pos, v.ancho_etq, v.alto_etq), vid))
            for motivo, peso in evaluados[est["clave"]][1]:
                if peso >= 0.5:          # lo liviano (p.ej. el fantasma translúcido) no se informa
                    self._registrar(vid, motivo)

    def _costo(self, vid, centro, w, h, segs, polys, cajas, lim):
        c = caja_de(centro, w, h, MARGEN)
        costo, motivos = 0.0, []
        for p, q, peso, nombre, dueno in segs:
            if dueno != vid and segmento_cruza(p, q, c):
                costo += peso
                motivos.append((nombre, peso))
        for poly, peso, nombre in polys:
            if poligono_cruza(poly, c):
                costo += peso
                motivos.append((nombre, peso))
        for otra, nombre in cajas:
            a = solape(c, otra)
            if a > 0:
                costo += 0.8 + 30 * a
                motivos.append((f"el rótulo '{nombre}'" if not nombre.startswith(("un", "el")) else nombre, 1.0))
        if c[0] < lim[0] or c[2] > lim[2] or c[1] < lim[1] or c[3] > lim[3]:
            costo += 3.0
            motivos.append(("el borde de la zona", 3.0))
        return costo, motivos

    # ---- informe ----------------------------------------------------------------
    def _registrar(self, vid, motivo):
        clave = (vid, motivo)
        tramos = self.conflictos.setdefault(clave, [])
        if tramos and self.t - tramos[-1][1] < 0.1:
            tramos[-1][1] = self.t
        else:
            tramos.append([self.t, self.t])

    def informe(self) -> list[str]:
        lineas = []
        for (vid, motivo), tramos in sorted(self.conflictos.items()):
            for t0, t1 in tramos:
                if t1 - t0 >= DURACION_MINIMA:
                    lineas.append(f"rótulo '{vid}' toca {motivo}: {t0:.1f}–{t1:.1f} s")
        return lineas
