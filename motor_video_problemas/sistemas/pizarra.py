r"""Sistemas generales, para problemas de cualquier asignatura (no solo física).

``pizarra``: tarjetas con datos, relaciones o resultados, y flechas entre ellas.
Es el sistema por defecto: un guion **sin** sección ``sistema:`` usa la pizarra
con una tarjeta por dato y una tarjeta «?» por incógnita, que se revela sola en
el resultado. Sirve para química, economía, estadística, contabilidad...::

    sistema:
      tipo: pizarra
      tarjetas:
        - {id: H2,  titulo: Hidrógeno, tex: '[[mH2]]', rol: entrada}
        - {id: O2,  titulo: Oxígeno,   tex: '[[mO2]]', rol: entrada}
        - {id: H2O, titulo: Agua,      tex: 'm = \mathord{?}', revela: '[[mH2O]]', rol: incognita}
      filas: [[H2, O2], [H2O]]        # opcional; por defecto, de a dos
      flechas:
        - {de: H2, a: H2O}
        - {de: O2, a: H2O, tex: '2\,:\,1'}

``grafico``: ejes y una o más curvas y = f(x) que se trazan durante el video::

    sistema:
      tipo: grafico
      x: {desde: 0, hasta: 10, tex: 't\,(\text{años})'}
      y: {desde: 0, hasta: 2, tex: 'C\,(\text{millones})'}     # hasta: auto
      curvas:
        - {id: C, expr: 'C0*(1 + r/100)**x', rol: salida, tex: 'C(t)'}
      puntos:
        - {id: P, x: n, rol: incognita, tex: '[[Cn]]'}

Las expresiones usan los datos y resultados del guion, más la variable ``x``.

Acciones de ambos: ``mostrar``, ``resaltar``, ``atenuar``, ``restaurar``, ``ocultar``.
Solo pizarra: ``revelar`` (la tarjeta pasa de su ``tex`` a su ``revela``).
Solo gráfico: ``trazar`` (dibuja las curvas) y ``punto`` (marca un punto con sus guías).
En el resultado se revela o marca solo lo que aún falte.
"""
from __future__ import annotations

import math

import numpy as np
from manim import (DOWN, LEFT, RIGHT, UP, Arrow, Create, DashedLine, Dot, FadeIn, LaggedStart, Line, MathTex,
                   RoundedRectangle, Transform, VGroup, VMobject, there_and_back)

from ..componentes import texto
from ..config import _MARCADOR, FUNCIONES, ErrorConfig, formatear_numero
from . import registrar
from .base import Sistema, accion


class _General(Sistema):
    """Lo común: expansión de [[x]], elementos con id y las acciones de visibilidad."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.elementos: dict[str, VGroup] = {}
        self.visibles: set[str] = set()

    # [[x]] -> valor con unidad, como en las ecuaciones del guion
    def expandir(self, s: str) -> str:
        mags = self.prob.magnitudes

        def rem(m):
            k, modo = m.group(1), m.group(2)
            if k not in mags:
                raise ErrorConfig(f"{self.prob.ruta.name} (sistema): [[{k}]] no está en 'datos' ni en 'resultados'")
            if modo == "s":
                return mags[k].simbolo_tex()
            return mags[k].valor_tex(con_unidad=modo != "n")
        return _MARCADOR.sub(rem, str(s))

    def tex_ajustado(self, s: str, ancho: float, tam: float = 46, color=None) -> MathTex:
        m = MathTex(self.expandir(s), tex_template=self.tpl, font_size=tam, color=color or self.estilo.texto)
        if m.width > ancho:
            m.scale_to_fit_width(ancho)
        return m

    def evaluar_x(self, expr, x: float) -> float:
        ns = {k: m.valor for k, m in self.prob.magnitudes.items()}
        try:
            return float(eval(str(expr), {"__builtins__": {}}, {**FUNCIONES, **ns, "x": x}))
        except Exception as e:  # noqa: BLE001
            raise ErrorConfig(f"{self.prob.ruta.name}: no pude evaluar '{expr}' con x = {x}: {e}") from e

    def ids(self, args) -> list[str]:
        if args is None:
            return list(self.elementos)
        lista = [args] if isinstance(args, str) else list(args)
        for i in lista:
            if i not in self.elementos:
                raise ErrorConfig(f"{self.prob.ruta.name}: no existe '{i}' en el sistema. "
                                  f"Definidos: {', '.join(self.elementos)}")
        return lista

    def recorrido(self):
        return 0.0, 0.0

    def al_resultado(self) -> list:
        return []

    # ---- acciones (reemplazan las de flechas de la base) ----------------------------
    @accion("mostrar")
    def a_mostrar(self, args, ctx):
        nuevos = [i for i in self.ids(args) if i not in self.visibles]
        self.visibles.update(nuevos)
        return LaggedStart(*[self.elementos[i].animate.set_opacity(1) for i in nuevos],
                           lag_ratio=0.3) if nuevos else None

    @accion("resaltar")
    def a_resaltar(self, args, ctx):
        anims = []
        for i in self.ids(args):
            el = self.elementos[i]
            if i not in self.visibles:
                self.visibles.add(i)
                el.set_opacity(1)
            anims.append(el.animate(rate_func=there_and_back).scale(1.12))
        return anims

    @accion("atenuar")
    def a_atenuar(self, args, ctx):
        return [self.elementos[i].animate.set_opacity(0.3) for i in self.ids(args) if i in self.visibles]

    @accion("restaurar")
    def a_restaurar(self, args, ctx):
        return [self.elementos[i].animate.set_opacity(1.0) for i in self.ids(args) if i in self.visibles]

    @accion("ocultar")
    def a_ocultar(self, args, ctx):
        quitar = [i for i in self.ids(args) if i in self.visibles]
        self.visibles.difference_update(quitar)
        return [self.elementos[i].animate.set_opacity(0) for i in quitar]


@registrar("pizarra")
class Pizarra(_General):
    ANCHO_TARJETA, ALTO_TARJETA = 3.35, 1.25
    SEP_X, SEP_Y = 0.45, 0.75

    def _tarjetas_por_defecto(self) -> list[dict]:
        """Una tarjeta por ficha: los datos con su valor y las incógnitas con «?»."""
        salida = []
        for k in self.prob.chips:
            m = self.prob.magnitudes[k]
            if m.incognita:
                salida.append({"id": k, "tex": rf"{m.simbolo_tex()} = \mathord{{?}}", "revela": rf"{m.simbolo_tex()} = [[{k}]]",
                               "rol": "incognita"})
            else:
                salida.append({"id": k, "tex": rf"{m.simbolo_tex()} = [[{k}]]", "rol": m.rol or "dato"})
        return salida

    def construir(self):
        z, e = self.zona, self.estilo
        specs = self.p.get("tarjetas") or self._tarjetas_por_defecto()
        self.revela: dict[str, str] = {}
        self.textos: dict[str, MathTex] = {}
        ids = [str(t["id"]) for t in specs]
        if len(set(ids)) != len(ids):
            raise ErrorConfig(f"{self.prob.ruta.name}: hay tarjetas con el mismo id")
        filas = self.p.get("filas") or [ids[i:i + 2] for i in range(0, len(ids), 2)]
        if self.p.get("flechas"):            # espacio para las flechas y sus rótulos
            self.SEP_X, self.SEP_Y = 1.2, 0.85
        n_filas = len(filas)
        alto_total = n_filas * self.ALTO_TARJETA + (n_filas - 1) * self.SEP_Y
        escala = min(1.0, z.alto / alto_total)
        alto_t, sep_y = self.ALTO_TARJETA * escala, self.SEP_Y * escala
        y0 = z.cy + (n_filas * alto_t + (n_filas - 1) * sep_y) / 2 - alto_t / 2
        pos = {}
        for r, fila in enumerate(filas):
            ancho = min(self.ANCHO_TARJETA, (z.ancho - (len(fila) - 1) * self.SEP_X) / max(len(fila), 1))
            total = len(fila) * ancho + (len(fila) - 1) * self.SEP_X
            for c, i in enumerate(fila):
                if i not in ids:
                    raise ErrorConfig(f"{self.prob.ruta.name}: 'filas' nombra '{i}', que no es una tarjeta")
                pos[i] = (np.array([z.cx - total / 2 + ancho / 2 + c * (ancho + self.SEP_X),
                                    y0 - r * (alto_t + sep_y), 0.0]), ancho)
        faltan = [i for i in ids if i not in pos]
        if faltan:
            raise ErrorConfig(f"{self.prob.ruta.name}: las tarjetas {faltan} no están en 'filas'")

        ocultas_todas = bool(self.p.get("ocultas", False))
        for t in specs:
            i = str(t["id"])
            centro, ancho = pos[i]
            color = e.color(t.get("rol", "dato"))
            caja = RoundedRectangle(corner_radius=0.2, width=ancho, height=alto_t)
            caja.set_fill(e.panel, 1).set_stroke(color, 3)
            caja.move_to(centro)
            grupo = VGroup(caja)
            y_tex = centro[1]
            if t.get("titulo"):
                tit = texto(str(t["titulo"]), e, tam=24, color=e.texto_suave)
                if tit.width > ancho - 0.3:
                    tit.scale_to_fit_width(ancho - 0.3)
                tit.move_to(centro + UP * (alto_t / 2 - 0.08 - tit.height / 2))
                grupo.add(tit)
                y_tex = centro[1] - 0.17 * escala
            m = self.tex_ajustado(t.get("tex", i), ancho - 0.35, color=color if t.get("rol") else None)
            m.move_to([centro[0], y_tex, 0])
            grupo.add(m)
            self.textos[i] = m
            if t.get("revela"):
                self.revela[i] = str(t["revela"])
            self.elementos[i] = grupo
            if not (ocultas_todas or t.get("oculta")):
                self.visibles.add(i)

        self.flechas = VGroup()
        for f in self.p.get("flechas") or []:
            a, b = str(f["de"]), str(f["a"])
            for k in (a, b):
                if k not in self.elementos:
                    raise ErrorConfig(f"{self.prob.ruta.name}: flecha con '{k}', que no es una tarjeta")
            ca, cb = self.elementos[a][0], self.elementos[b][0]
            d = cb.get_center() - ca.get_center()
            d /= np.linalg.norm(d)
            ini = ca.get_center() + d * self._al_borde(ca, d)
            fin = cb.get_center() - d * self._al_borde(cb, -d)
            color = e.color(f.get("rol", "dato"))
            flecha = VGroup(Arrow(ini, fin, buff=0.05, stroke_width=6, color=color,
                                  max_tip_length_to_length_ratio=0.35))
            if f.get("tex"):
                etq = self.tex_ajustado(f["tex"], 2.4, tam=36, color=color)
                normal = np.array([-d[1], d[0], 0.0])
                etq.move_to((ini + fin) / 2 + normal * (0.22 + etq.width / 2 * abs(normal[0]) + etq.height / 2 * abs(normal[1])))
                flecha.add(etq)
            fid = str(f.get("id", f"{a}_{b}"))
            self.elementos[fid] = flecha
            self.flechas.add(flecha)
            if not (ocultas_todas or f.get("oculta") or a not in self.visibles or b not in self.visibles):
                self.visibles.add(fid)

        tarjetas = VGroup(*[self.elementos[str(t["id"])] for t in specs])
        self.capa.add(self.flechas, tarjetas)
        for k, el in self.elementos.items():
            if k not in self.visibles:
                el.set_opacity(0)
        visibles = [self.elementos[k] for k in self.elementos if k in self.visibles]
        for el in visibles:
            el.set_opacity(0)
        return [LaggedStart(*[el.animate.set_opacity(1) for el in visibles], lag_ratio=0.2)] if visibles else []

    @staticmethod
    def _al_borde(caja, d) -> float:
        tx = (caja.width / 2) / abs(d[0]) if abs(d[0]) > 1e-9 else math.inf
        ty = (caja.height / 2) / abs(d[1]) if abs(d[1]) > 1e-9 else math.inf
        return min(tx, ty)

    @accion("revelar")
    def a_revelar(self, args, ctx):
        lista = list(self.revela) if args is None else self.ids(args)
        anims = []
        for i in lista:
            if i not in self.revela:
                raise ErrorConfig(f"{self.prob.ruta.name}: la tarjeta '{i}' no tiene 'revela'")
            viejo = self.textos[i]
            caja = self.elementos[i][0]
            nuevo = self.tex_ajustado(self.revela.pop(i), caja.width - 0.35, color=viejo.get_color())
            nuevo.move_to(viejo)
            anims += [Transform(viejo, nuevo), caja.animate(rate_func=there_and_back).set_stroke(width=8)]
            if i not in self.visibles:
                self.visibles.add(i)
                anims.append(self.elementos[i].animate.set_opacity(1))
        return anims

    def al_resultado(self):
        return self.a_revelar(list(self.revela), None) if self.revela else []


@registrar("grafico")
class Grafico(_General):
    MUESTRAS = 160

    def _rango(self, eje: dict, nombre: str, valores=None) -> tuple[float, float]:
        desde = self.val(eje.get("desde", 0))
        hasta = eje.get("hasta", "auto")
        if hasta == "auto":
            if valores is None:
                raise ErrorConfig(f"{self.prob.ruta.name}: el eje {nombre} necesita 'hasta'")
            hasta = max(valores) * 1.1 if max(valores) > desde else desde + 1
        else:
            hasta = self.val(hasta)
        if hasta <= desde:
            raise ErrorConfig(f"{self.prob.ruta.name}: en el eje {nombre}, 'hasta' debe ser mayor que 'desde'")
        return desde, hasta

    def a_pantalla(self, x: float, y: float) -> np.ndarray:
        return np.array([self.ox + (x - self.x0) / (self.x1 - self.x0) * self.ancho_ejes,
                         self.oy + (y - self.y0) / (self.y1 - self.y0) * self.alto_ejes, 0.0])

    @staticmethod
    def _num(v: float) -> str:
        if abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return formatear_numero(v, 3)

    def construir(self):
        z, e = self.zona, self.estilo
        ex, ey = self.p.get("x") or {}, self.p.get("y") or {}
        specs = self.p.get("curvas") or []
        if not specs:
            raise ErrorConfig(f"{self.prob.ruta.name}: el gráfico necesita al menos una curva en 'curvas'")
        self.x0, self.x1 = self._rango(ex, "x")
        xs = np.linspace(self.x0, self.x1, self.MUESTRAS)
        datos = {str(c["id"]): [self.evaluar_x(c["expr"], x) for x in xs] for c in specs}
        self.y0, self.y1 = self._rango(ey, "y", [v for vs in datos.values() for v in vs])

        self.ox, self.oy = z.izq + 1.0, z.abajo + 0.75
        self.ancho_ejes, self.alto_ejes = z.ancho - 1.9, z.alto - 1.25
        eje_x = Arrow(self.a_pantalla(self.x0, self.y0) + LEFT * 0.1, self.a_pantalla(self.x1, self.y0) + RIGHT * 0.35,
                      buff=0, stroke_width=4, color=e.texto_suave, max_tip_length_to_length_ratio=0.04)
        eje_y = Arrow(self.a_pantalla(self.x0, self.y0) + DOWN * 0.1, self.a_pantalla(self.x0, self.y1) + UP * 0.35,
                      buff=0, stroke_width=4, color=e.texto_suave, max_tip_length_to_length_ratio=0.06)
        ejes = VGroup(eje_x, eje_y)
        tam = 30
        for v in ex.get("marcas") or [self.x0, self.x1]:
            v = self.val(v)
            p = self.a_pantalla(v, self.y0)
            ejes.add(Line(p + UP * 0.07, p + DOWN * 0.07, color=e.texto_suave, stroke_width=3),
                     MathTex(self._num(v), font_size=tam, color=e.texto_suave, tex_template=self.tpl)
                     .next_to(p, DOWN, buff=0.15))
        for v in ey.get("marcas") or [self.y0, self.y1]:
            v = self.val(v)
            p = self.a_pantalla(self.x0, v)
            ejes.add(Line(p + LEFT * 0.07, p + RIGHT * 0.07, color=e.texto_suave, stroke_width=3),
                     MathTex(self._num(v), font_size=tam, color=e.texto_suave, tex_template=self.tpl)
                     .next_to(p, LEFT, buff=0.15))
        if ex.get("tex"):
            etq = self.tex_ajustado(ex["tex"], 3.2, tam=36, color=e.texto)
            etq.next_to(eje_x.get_end(), UP, buff=0.15).align_to(eje_x.get_end(), RIGHT)
            ejes.add(etq)
        if ey.get("tex"):
            etq = self.tex_ajustado(ey["tex"], 3.2, tam=36, color=e.texto)
            etq.next_to(eje_y.get_end(), RIGHT, buff=0.2)
            ejes.add(etq)

        for k, c in enumerate(specs):
            cid = str(c["id"])
            pts = [self.a_pantalla(x, min(max(y, self.y0), self.y1)) for x, y in zip(xs, datos[cid])]
            color = e.color(c.get("rol", "salida"))
            curva = VMobject().set_points_smoothly(pts).set_stroke(color, 7)
            grupo = VGroup(curva)
            if c.get("tex"):
                etq = self.tex_ajustado(c["tex"], 2.6, tam=36, color=color)
                # rótulo a 60 % del recorrido (el final queda libre para los puntos):
                # la primera curva arriba de su trazo, las demás abajo
                ancla = pts[int(0.6 * (len(pts) - 1))]
                etq.next_to(ancla, UP + LEFT if k == 0 else DOWN + RIGHT, buff=0.12)
                grupo.add(etq)
            self.elementos[cid] = grupo
        self.curvas = [str(c["id"]) for c in specs]

        self.puntos = []
        for pt in self.p.get("puntos") or []:
            pid, curva = str(pt["id"]), str(pt.get("curva", self.curvas[0]))
            spec = next((c for c in specs if str(c["id"]) == curva), None)
            if spec is None:
                raise ErrorConfig(f"{self.prob.ruta.name}: el punto '{pid}' nombra la curva '{curva}', que no existe")
            xv = self.val(pt["x"])
            yv = self.evaluar_x(spec["expr"], xv)
            p = self.a_pantalla(xv, yv)
            color = e.color(pt.get("rol", "incognita"))
            g = VGroup(DashedLine(self.a_pantalla(xv, self.y0), p, color=color, stroke_width=3, dash_length=0.1),
                       DashedLine(self.a_pantalla(self.x0, yv), p, color=color, stroke_width=3, dash_length=0.1),
                       Dot(p, radius=0.11, color=color))
            if pt.get("tex"):
                etq = self.tex_ajustado(pt["tex"], 3.0, tam=38, color=color)
                lado = LEFT if p[0] > self.ox + 0.6 * self.ancho_ejes else RIGHT
                etq.next_to(p, UP + lado, buff=0.1)
                g.add(etq)
            self.elementos[pid] = g
            self.puntos.append(pid)

        self.capa.add(ejes, *[self.elementos[k] for k in self.elementos])
        for k in self.elementos:
            self.elementos[k].set_opacity(0)
        return [FadeIn(ejes)]

    @accion("trazar")
    def a_trazar(self, args, ctx):
        lista = self.curvas if args is None else self.ids(args)
        anims = []
        for i in lista:
            if i in self.visibles:
                continue
            self.visibles.add(i)
            g = self.elementos[i]
            g[0].set_stroke(opacity=1)
            anims.append(Create(g[0]))
            if len(g) > 1:
                anims.append(g[1].animate.set_opacity(1))
        return anims

    @accion("punto")
    def a_punto(self, args, ctx):
        lista = self.puntos if args is None else self.ids(args)
        nuevos = [i for i in lista if i not in self.visibles]
        self.visibles.update(nuevos)
        return [self.elementos[i].animate.set_opacity(1) for i in nuevos]

    def al_resultado(self):
        return [*self.a_trazar(None, None), *self.a_punto(None, None)]
