r"""Curvas y áreas en coordenadas polares.

    polares     curvas r = f(theta) que se trazan al girar el rayo, la región que
                encierran y el sector elemental 1/2 r^2 d(theta)

Parámetros del YAML (los números van en ``datos`` y aquí se nombran)::

    sistema:
      tipo: polares
      curvas:
        - {id: c, expr: 'a*(1 + cos(t))', rol: normal, tex: 'r=a(1+\cos\theta)'}
        #  opcionales por curva:  desde, hasta   (por defecto, una vuelta: 0 a 2 pi)
      region:                                  # opcional: uno o más tramos de ángulo
        - {desde: t0, hasta: t1, ext: c}       # del polo a la curva
        # {desde: t0, hasta: t1, ext: c, int: d}   entre dos curvas
      sector: ts          # opcional: el ángulo en que se muestra el sector o el arco
      sectores: n         # opcional: cuántos sectores llenan la región (por defecto 24)
      r_negativo: si      # opcional: un r negativo se dibuja en la dirección opuesta
                          #   (por defecto, ahí no hay curva: r^2 = a^2 cos 2 theta)
      area: A             # opcional: comprueba que A es de verdad el área de 'region'

La variable de ``expr`` es ``t`` (theta), y los ángulos van en **radianes** (en
``resultados`` el motor usa ``sen`` y ``cos`` en grados, pero ``pi`` es el de siempre).

Acciones (``t`` son segundos; si no se indica, se ajusta a la fase)::

    ejes                la malla polar
    trazar: [ids]       el rayo gira y deja dibujada la curva (todas si no se indica);
                        {curvas: [c], t: 4} fija la duración
    sombrear            pinta la región barriendo el ángulo
    sector              un sector delgado, con su radio r y su ángulo d(theta)
    sectores            los sectores llenan la región, uno tras otro
    arco                el elemento de longitud ds con sus catetos dr y r d(theta)
    rayo: t1            un rayo a trazos en ese ángulo (vale una lista)
    pulsar              destello del sector (o del arco)
    ocultar: [sector]   oculta region, sector, sectores, arco o rayos
"""
from __future__ import annotations

import math

import numpy as np
from manim import (Arc, Circle, DashedLine, Line, Polygon, ValueTracker, VGroup, VMobject, always_redraw,
                   there_and_back)

from ..config import ErrorConfig
from . import registrar
from .base import Sistema, accion

RADIANES = {
    "sen": math.sin, "sin": math.sin, "cos": math.cos, "tan": math.tan, "atan": math.atan,
    "asen": math.asin, "acos": math.acos, "sqrt": math.sqrt, "raiz": math.sqrt, "exp": math.exp,
    "ln": math.log, "abs": abs, "min": min, "max": max, "pi": math.pi,
}
VUELTA = 2 * math.pi


@registrar("polares")
class Polares(Sistema):
    MUESTRAS = 241
    PARTES = ("region", "sector", "sectores", "arco", "rayos")

    # ---- lectura -----------------------------------------------------------------------
    def _error(self, texto: str):
        return ErrorConfig(f"{self.prob.ruta.name} (polares): {texto}")

    def _funcion(self, expr):
        texto = str(expr).replace("^", "**")
        ns = {k: m.valor for k, m in self.prob.magnitudes.items()}
        negativo = bool(self.p.get("r_negativo", False))

        def f(t: float):
            try:
                r = float(eval(texto, {"__builtins__": {}}, {**RADIANES, **ns, "t": t}))
            except (ValueError, ZeroDivisionError, OverflowError):
                return None                              # raíz de un negativo: ahí no hay curva
            except Exception as err:  # noqa: BLE001 — se reporta con contexto
                raise self._error(f"no pude evaluar '{expr}' en t = {t:g}: {err}") from err
            if not math.isfinite(r):
                return None
            if -1e-9 < r < 0:
                r = 0.0
            return r if (r >= 0 or negativo) else None
        return f

    def _curva(self, ref):
        if ref not in self.f:
            raise self._error(f"la región nombra la curva '{ref}', que no está en 'curvas'")
        return self.f[ref]

    def _leer(self):
        specs = self.p.get("curvas")
        if not specs:
            raise self._error("falta 'curvas'")
        self.f, self.info, self.rango = {}, {}, {}
        for c in specs:
            if "id" not in c or "expr" not in c:
                raise self._error("cada curva necesita 'id' y 'expr'")
            i = str(c["id"])
            self.info[i], self.f[i] = c, self._funcion(c["expr"])
            self.rango[i] = (self.val(c["desde"]) if "desde" in c else 0.0,
                             self.val(c["hasta"]) if "hasta" in c else VUELTA)
        self.tramos = []
        for d in self.p.get("region") or []:
            for k in ("desde", "hasta", "ext"):
                if k not in d:
                    raise self._error(f"a un tramo de 'region' le falta '{k}'")
            t0, t1 = self.val(d["desde"]), self.val(d["hasta"])
            if t1 <= t0:
                raise self._error("en 'region', 'hasta' debe ser mayor que 'desde'")
            self.tramos.append((t0, t1, self._curva(str(d["ext"])),
                                self._curva(str(d["int"])) if "int" in d else (lambda t: 0.0)))
        self.total = sum(t1 - t0 for t0, t1, _, _ in self.tramos)
        self.n = int(self.val(self.p.get("sectores", 24)))
        base = self.tramos[0][:2] if self.tramos else next(iter(self.rango.values()))
        self.ts = self.val(self.p["sector"]) if "sector" in self.p else base[0] + 0.12 * (base[1] - base[0])
        if "area" in self.p:
            dado, real = self.val(self.p["area"]), self._area()
            if abs(dado - real) > 0.005 * max(abs(real), 1e-9):
                raise self._error(f"el área calculada es {real:.5g}, pero '{self.p['area']}' vale {dado:.5g}")

    def _area(self, n: int = 3000) -> float:
        total = 0.0
        for t0, t1, ext, int_ in self.tramos:
            h = (t1 - t0) / n
            for i in range(n):
                t = t0 + (i + 0.5) * h
                total += 0.5 * ((ext(t) or 0.0) ** 2 - (int_(t) or 0.0) ** 2) * h
        return total

    # ---- pantalla -------------------------------------------------------------------------
    def xy(self, r, t: float) -> np.ndarray:
        r = r or 0.0
        return self.polo + self.esc * np.array([r * math.cos(t), r * math.sin(t), 0.0])

    def _encuadrar(self):
        pts = [(0.0, 0.0)]
        for i, f in self.f.items():
            for t in np.linspace(*self.rango[i], self.MUESTRAS):
                r = f(t)
                if r is not None:
                    pts.append((r * math.cos(t), r * math.sin(t)))
        P = np.array(pts)
        lo, hi = P.min(axis=0), P.max(axis=0)
        ancho, alto = np.maximum(hi - lo, 1e-6)
        z = self.zona
        self.esc = min((z.ancho - 1.2) / ancho, (z.alto - 0.8) / alto)
        c = (lo + hi) / 2
        self.polo = np.array([z.cx - self.esc * c[0], z.cy - self.esc * c[1], 0.0])
        self.R = float(np.hypot(P[:, 0], P[:, 1]).max())
        self.caja = (lo, hi)

    def _malla(self) -> VGroup:
        """Círculos r = constante y rayos cada 30°, recortados a la zona del sistema."""
        e, z = self.estilo, self.zona
        g = VGroup()
        paso = 10 ** math.floor(math.log10(self.R))
        while self.R / paso < 2.5:
            paso /= 2
        while self.R / paso > 5:
            paso *= 2

        def dentro(p):
            return z.izq + 0.1 <= p[0] <= z.der - 0.1 and z.abajo + 0.1 <= p[1] <= z.arriba - 0.1

        def cortado(puntos, ancho, op):
            tramo = []
            for p in [*puntos, None]:
                if p is not None and dentro(p):
                    tramo.append(p)
                    continue
                if len(tramo) > 1:
                    g.add(VMobject().set_points_as_corners(tramo).set_stroke(e.texto_suave, ancho, opacity=op))
                tramo = []
        tope = self.R * 1.12
        k = 1
        while k * paso <= tope + 1e-9:
            cortado([self.xy(k * paso, t) for t in np.linspace(0, VUELTA, 241)], 1.4, 0.28)
            k += 1
        for j in range(12):
            principal = j % 3 == 0
            cortado([self.xy(r, j * math.pi / 6) for r in np.linspace(0, tope * 1.6 if principal else tope, 160)],
                    2.4 if principal else 1.2, 0.75 if principal else 0.22)
        return g

    def construir(self) -> list:
        self._leer()
        self._encuadrar()
        z = self.zona
        self.op_malla = ValueTracker(0.0)
        self.op_curva = {i: ValueTracker(0.0) for i in self.f}
        self.t_trazo = {i: 1.0 for i in self.f}
        self.op = {k: ValueTracker(0.0) for k in self.PARTES}
        self.t_region = self.t_sectores = 1.0
        self.angulos_rayos: list[float] = []

        self.malla = self._malla()
        self.trazos = {i: self._puntos_curva(i) for i in self.f}
        self.rotulos = VGroup()
        for i, c in self.info.items():                   # fórmulas, en la esquina más despejada
            if not c.get("tex"):
                continue
            m = self.tex(str(c["tex"]), font_size=36).set_color(self.color(c.get("rol", "normal")))
            m.curva = i
            self.rotulos.add(m)
        self._ubicar_rotulos()
        self.rot_r = self.tex("r", font_size=40).set_color(self.color("acel"))
        self.rot_dt = self.tex(r"d\theta", font_size=36).set_color(self.color("peso"))
        self.rot_arco = {k: self.tex(t, font_size=34).set_color(self.color(c)) for k, (t, c) in
                         {"ds": ("ds", "peso"), "dr": ("dr", "acel"), "rdt": (r"r\,d\theta", "friccion")}.items()}

        opacidades = [(m, m.get_stroke_opacity()) for m in self.malla]

        def ver_malla(_m):
            o = self.op_malla.get_value()
            for m, base in opacidades:
                m.set_stroke(opacity=base * o)
        self.malla.add_updater(ver_malla)
        ver_malla(None)
        self.rotulos.add_updater(lambda g: [m.set_opacity(self.op_curva[m.curva].get_value()) for m in g])
        for m in self.rotulos:
            m.set_opacity(0)
        self.capa.add(self.malla, self.rotulos,
                      *[always_redraw(f) for f in (self._d_region, self._d_sectores, self._d_curvas,
                                                   self._d_rayos, self._d_sector, self._d_arco)])
        return []

    def _ubicar_rotulos(self):
        if not len(self.rotulos):
            return
        z = self.zona
        ancho = max(m.width for m in self.rotulos)
        alto = sum(m.height + 0.18 for m in self.rotulos)
        pts = [p for tr in self.trazos.values() for _, p in tr if p is not None]
        mejor = None
        for izq, arriba in ((True, True), (False, True), (True, False), (False, False)):
            x0 = z.izq + 0.15 if izq else z.der - 0.15 - ancho
            y1 = z.arriba - 0.2 if arriba else z.abajo + 0.2 + alto
            # distancia de la curva al recuadro de las fórmulas (0 si lo toca)
            libre = min((math.hypot(max(x0 - p[0], 0, p[0] - x0 - ancho), max(y1 - alto - p[1], 0, p[1] - y1))
                         for p in pts), default=1.0)
            if mejor is None or libre > mejor[0] + 0.05:
                mejor = (libre, x0, y1)
        _, x0, y = mejor
        for m in self.rotulos:
            m.move_to([x0 + m.width / 2, y - m.height / 2, 0])
            y -= m.height + 0.18

    def _puntos_curva(self, i) -> list:
        """[(theta, punto o None)] de la curva completa."""
        salida = []
        for t in np.linspace(*self.rango[i], self.MUESTRAS):
            r = self.f[i](t)
            salida.append((t, None if r is None else self.xy(r, t)))
        return salida

    # ---- dibujos que cambian cada cuadro ------------------------------------------------------
    def _d_curvas(self):
        g = VGroup()
        for i, pts in self.trazos.items():
            op = self.op_curva[i].get_value()
            if op < 0.01:
                continue
            t0, t1 = self.rango[i]
            av = self.progreso(f"trazo_{i}", self.t_trazo[i], suave=False)
            hasta = t0 + (t1 - t0) * av
            color = self.color(self.info[i].get("rol", "normal"))
            tramo = []
            ultimo = None
            for t, p in [*[q for q in pts if q[0] <= hasta + 1e-9], (0.0, None)]:
                if p is not None:
                    tramo.append(p)
                    ultimo = p
                    continue
                if len(tramo) > 1:
                    g.add(VMobject().set_points_as_corners(tramo).set_stroke(color, 6, opacity=op))
                tramo = []
            if av < 1.0 and ultimo is not None:          # el rayo que va girando
                r = self.f[i](hasta)
                if r is not None:
                    g.add(Line(self.polo, self.xy(r, hasta)).set_stroke(self.color("acel"), 4, opacity=op))
                if hasta > 0.05:
                    g.add(Arc(radius=0.4, start_angle=0, angle=hasta, arc_center=self.polo)
                          .set_stroke(self.color("acel"), 3, opacity=op))
        return g

    def _cuna(self, t0, t1, ext, int_, n: int = 8) -> list:
        ts = np.linspace(t0, t1, n)
        return [self.xy(ext(t), t) for t in ts] + [self.xy(int_(t), t) for t in ts[::-1]]

    def _d_region(self):
        op, g = self.op["region"].get_value(), VGroup()
        queda = self.total * (self.progreso("region", self.t_region) if "region" in self.cronos else 0.0)
        if op < 0.01:
            return g
        for t0, t1, ext, int_ in self.tramos:
            largo = min(queda, t1 - t0)
            queda -= largo
            if largo > 1e-3:
                g.add(Polygon(*self._cuna(t0, t0 + largo, ext, int_, 90)).set_stroke(width=0)
                      .set_fill(self.color("resultante"), 0.38 * op))
        return g

    def _d_sectores(self):
        op, g = self.op["sectores"].get_value(), VGroup()
        if op < 0.01 or not self.tramos:
            return g
        llenos = self.n * self.progreso("sectores", self.t_sectores, suave=False)
        j = 0
        for t0, t1, ext, int_ in self.tramos:
            n = max(1, round(self.n * (t1 - t0) / self.total))
            h = (t1 - t0) / n
            for i in range(n):
                f = min(1.0, llenos - j)
                j += 1
                if f > 0:
                    g.add(Polygon(*self._cuna(t0 + i * h, t0 + (i + 1) * h, ext, int_, 6))
                          .set_stroke(self.color("peso"), 2, opacity=0.9 * f * op)
                          .set_fill(self.color("peso"), 0.28 * f * op))
        return g

    def _tramo_de(self, t: float):
        for tr in self.tramos:
            if tr[0] - 1e-9 <= t <= tr[1] + 1e-9:
                return tr
        raise self._error(f"el sector (ángulo {t:.3g}) queda fuera de 'region'")

    def _d_sector(self):
        op, g = self.op["sector"].get_value(), VGroup()
        if op < 0.01:
            return g
        t0, t1, ext, int_ = self._tramo_de(self.ts)
        ancho = min(0.16, t1 - self.ts)
        if ancho < 0.02:
            self.ts, ancho = t1 - 0.16, 0.16
        g.add(Polygon(*self._cuna(self.ts, self.ts + ancho, ext, int_))
              .set_stroke(self.color("peso"), 3, opacity=op).set_fill(self.color("peso"), 0.6 * op))
        r, medio = ext(self.ts) or 0.0, self.ts + ancho / 2
        g.add(Line(self.polo, self.xy(r, self.ts)).set_stroke(self.color("acel"), 5, opacity=op))
        normal = np.array([math.sin(self.ts), -math.cos(self.ts), 0.0])
        g.add(self.rot_r.copy().move_to(self.xy(0.55 * r, self.ts) + 0.28 * normal).set_opacity(op))
        rf = ext(medio) or 0.0
        fuera = np.array([math.cos(medio), math.sin(medio), 0.0])
        g.add(self.rot_dt.copy().move_to(self.xy(rf, medio) + 0.36 * fuera).set_opacity(op))
        return g

    def _d_arco(self):
        op, g = self.op["arco"].get_value(), VGroup()
        if op < 0.01:
            return g
        f = self._tramo_de(self.ts)[2] if self.tramos else next(iter(self.f.values()))
        t0, t1 = self.ts, self.ts + 0.22
        r0, r1 = f(t0), f(t1)
        if r0 is None or r1 is None:
            return g
        ts = np.linspace(t0, t1, 14)
        for t, r in ((t0, r0), (t1, max(r0, r1))):
            g.add(Line(self.polo, self.xy(r, t)).set_stroke(self.color("dato"), 1.8, opacity=0.6 * op))
        g.add(VMobject().set_points_as_corners([self.xy(r0, t) for t in ts])
              .set_stroke(self.color("friccion"), 5, opacity=op),
              Line(self.xy(r0, t1), self.xy(r1, t1)).set_stroke(self.color("acel"), 5, opacity=op),
              VMobject().set_points_as_corners([self.xy(f(t), t) for t in ts])
              .set_stroke(self.color("peso"), 7, opacity=op))
        m = (t0 + t1) / 2
        rad, tan = np.array([math.cos(m), math.sin(m), 0.0]), np.array([-math.sin(t1), math.cos(t1), 0.0])
        s = 1 if r1 >= r0 else -1
        for clave, pos in (("ds", self.xy(f(m), m) + s * 0.32 * rad), ("rdt", self.xy(r0, m) - s * 0.36 * rad),
                           ("dr", self.xy((r0 + r1) / 2, t1) + 0.32 * tan)):
            g.add(self.rot_arco[clave].copy().move_to(pos).set_opacity(op))
        return g

    def _d_rayos(self):
        op, g = self.op["rayos"].get_value(), VGroup()
        if op > 0.01:
            for t in self.angulos_rayos:
                # hasta 0.95 R, sin salirse de la zona del sistema
                c, s, z = math.cos(t), math.sin(t), self.zona
                largo = min(0.95 * self.R * self.esc,
                            ((z.der if c > 0 else z.izq) - self.polo[0]) / c if abs(c) > 1e-6 else math.inf,
                            ((z.arriba if s > 0 else z.abajo) - self.polo[1]) / s if abs(s) > 1e-6 else math.inf)
                g.add(DashedLine(self.polo, self.xy(largo / self.esc, t), dash_length=0.12)
                      .set_stroke(self.color("resultante"), 3, opacity=op))
        return g

    # ---- acciones ---------------------------------------------------------------------------
    def recorrido(self):
        return 0.0, 0.0

    @staticmethod
    def _duracion(args, ctx, defecto: float) -> float:
        if isinstance(args, dict) and "t" in args:
            args = args["t"]
        if isinstance(args, (int, float)) and not isinstance(args, bool):
            return float(args)
        return max(1.5, min(defecto, 0.7 * ctx.duracion_fase))

    @accion("ejes")
    def a_ejes(self, args, ctx):
        return self.op_malla.animate.set_value(1.0)

    @accion("trazar")
    def a_trazar(self, args, ctx):
        ids = args.get("curvas") if isinstance(args, dict) else args
        ids = list(self.f) if ids is None else [ids] if isinstance(ids, str) else list(ids)
        anims = [self.op_malla.animate.set_value(1.0)]
        for i in ids:
            if i not in self.f:
                raise self._error(f"no existe la curva '{i}'. Definidas: {', '.join(self.f)}")
            self.t_trazo[i] = self._duracion(args, ctx, 5.0)
            self.arrancar(f"trazo_{i}", self.t_trazo[i])
            anims.append(self.op_curva[i].animate.set_value(1.0))
        return anims

    def _con_region(self):
        if not self.tramos:
            raise self._error("esta acción necesita 'region'")

    @accion("sombrear")
    def a_sombrear(self, args, ctx):
        self._con_region()
        self.t_region = self._duracion(args, ctx, 3.0)
        self.arrancar("region", self.t_region)
        return self.op["region"].animate.set_value(1.0)

    @accion("sector")
    def a_sector(self, args, ctx):
        self._con_region()
        return self.op["sector"].animate.set_value(1.0)

    @accion("sectores")
    def a_sectores(self, args, ctx):
        self._con_region()
        self.t_sectores = self._duracion(args, ctx, 5.0)
        self.arrancar("sectores", self.t_sectores)
        return [self.op["sectores"].animate.set_value(1.0), self.op["sector"].animate.set_value(0.0)]

    @accion("arco")
    def a_arco(self, args, ctx):
        return self.op["arco"].animate.set_value(1.0)

    @accion("rayo")
    def a_rayo(self, args, ctx):
        self.angulos_rayos += [self.val(t) for t in (args if isinstance(args, list) else [args])]
        return self.op["rayos"].animate.set_value(1.0)

    @accion("pulsar")
    def a_pulsar(self, args, ctx):
        for k in ("sector", "arco", "sectores", "region"):
            if self.op[k].get_value() > 0.5:
                return self.op[k].animate(rate_func=there_and_back).set_value(0.2)
        return None

    @accion("resaltar")
    def a_resaltar(self, args, ctx):
        return self.a_pulsar(args, ctx)

    @accion("ocultar")
    def a_ocultar(self, args, ctx):
        ids = [args] if isinstance(args, str) else list(args or self.PARTES)
        for i in ids:
            if i not in self.op:
                raise self._error(f"'ocultar' no conoce '{i}'. Opciones: {', '.join(self.PARTES)}")
        return [self.op[i].animate.set_value(0.0) for i in ids]
