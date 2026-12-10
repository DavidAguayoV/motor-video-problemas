r"""Volúmenes de revolución: una región plana gira en torno a un eje.

    volumen_revolucion   discos, arandelas o cascarones, con eje horizontal o vertical

El método decide en qué variable se integra y cómo se escriben las curvas:

    eje         metodo       curvas      elemento de volumen
    horizontal  discos       y = f(x)    pi (R^2 - r^2) dx
    vertical    discos       x = g(y)    pi (R^2 - r^2) dy
    vertical    cascarones   y = f(x)    2 pi r h dx
    horizontal  cascarones   x = g(y)    2 pi r h dy

Parámetros del YAML (los números van en ``datos`` y aquí se nombran)::

    sistema:
      tipo: volumen_revolucion
      eje: horizontal        # o vertical
      eje_en: k              # opcional: gira en torno a y = k (o x = k); por defecto 0
      metodo: discos         # o cascarones
      curva: 'sqrt(x)'       # borde de la región; la variable es x o y según la tabla
      piso: '0'              # el otro borde (por defecto 0)
      desde: a
      hasta: b
      tex: 'y=\sqrt{x}'      # opcional: rótulo de la curva
      corte: c               # opcional: dónde se muestra el elemento (entre desde y hasta)
      laminas: n             # opcional: cuántos elementos se apilan (por defecto 8)
      volumen: V             # opcional: comprueba que V es de verdad el volumen

En las curvas, ``sen``, ``cos``, ``tan``... van en **radianes** (en ``resultados`` el
motor los usa en grados). ``^`` sirve como potencia.

Acciones (``t`` son segundos; si no se indica, se ajusta a la fase)::

    region              los ejes y la región, vistos de frente
    girar_solido        la región da la vuelta y arma el sólido; la vista pasa a 3D
    elemento            un disco, arandela o cascarón, con su radio (y su altura)
    recorrer            el elemento se desplaza desde un extremo de la región al otro
    laminas             los elementos se van sumando hasta llenar el sólido
    mirar: frente       vuelve a la vista plana (mirar: lado, a la 3D)
    pulsar              destello del elemento
    ocultar: [solido]   oculta region, solido, elemento o laminas

El sólido se proyecta aquí mismo: no necesita la cámara 3D de Manim ni cambios en la
escena base.
"""
from __future__ import annotations

import math

import numpy as np
from manim import DEGREES, ManimColor, ValueTracker, VGroup, VMobject, interpolate_color, there_and_back

from ..config import ErrorConfig
from . import registrar
from .base import Sistema, accion

RADIANES = {
    "sen": math.sin, "sin": math.sin, "cos": math.cos, "tan": math.tan, "atan": math.atan,
    "asen": math.asin, "acos": math.acos, "sqrt": math.sqrt, "raiz": math.sqrt, "exp": math.exp,
    "ln": math.log, "abs": abs, "min": min, "max": max, "pi": math.pi,
}
EPS = 1e-6


def _suave(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _num(v: float) -> str:
    return f"{v:.4g}".replace(".", "{,}")


@registrar("volumen_revolucion")
class VolumenRevolucion(Sistema):
    N_CURVA = 24        # muestras de cada borde de la región
    N_VUELTA = 28       # pasos de una vuelta completa
    PARTES = ("region", "solido", "elemento", "laminas")

    # ---- lectura ---------------------------------------------------------------------
    def _error(self, texto: str):
        return ErrorConfig(f"{self.prob.ruta.name} (volumen_revolucion): {texto}")

    def _opcion(self, clave: str, opciones: tuple, defecto: str) -> str:
        v = str(self.p.get(clave, defecto))
        if v not in opciones:
            raise self._error(f"'{clave}' debe ser {' o '.join(opciones)}, no '{v}'")
        return v

    def _funcion(self, expr):
        texto = str(expr).replace("^", "**")
        ns = {k: m.valor for k, m in self.prob.magnitudes.items()}

        def f(s: float) -> float:
            try:
                return float(eval(texto, {"__builtins__": {}}, {**RADIANES, **ns, self.var: s}))
            except Exception as err:  # noqa: BLE001 — se reporta con contexto
                raise self._error(f"no pude evaluar '{expr}' en {self.var} = {s:g}: {err}") from err
        return f

    def _leer(self):
        self.horizontal = self._opcion("eje", ("horizontal", "vertical"), "horizontal") == "horizontal"
        self.discos = self._opcion("metodo", ("discos", "cascarones"), "discos") == "discos"
        self.var = "x" if self.horizontal == self.discos else "y"
        for k in ("curva", "desde", "hasta"):
            if k not in self.p:
                raise self._error(f"falta '{k}'")
        self.F, self.G = self._funcion(self.p["curva"]), self._funcion(self.p.get("piso", 0))
        self.a, self.b = self.val(self.p["desde"]), self.val(self.p["hasta"])
        if self.b <= self.a:
            raise self._error("'hasta' debe ser mayor que 'desde'")
        self.k = self.val(self.p.get("eje_en", 0))
        self.n = int(self.val(self.p.get("laminas", 8)))
        self.corte = self.val(self.p["corte"]) if "corte" in self.p else self.a + 0.6 * (self.b - self.a)
        if not self.a <= self.corte <= self.b:
            raise self._error("'corte' debe estar entre 'desde' y 'hasta'")

        ss = np.linspace(self.a, self.b, 81)
        if self.discos:
            cruza = any((self.F(s) - self.k) * (self.G(s) - self.k) < -EPS for s in ss)
        else:
            cruza = self.a + EPS < self.k < self.b - EPS
        if cruza:
            raise self._error("el eje de giro atraviesa la región: el sólido quedaría contado dos veces")
        if "volumen" in self.p:
            dado, real = self.val(self.p["volumen"]), self._volumen()
            if abs(dado - real) > 0.005 * max(abs(real), EPS):
                raise self._error(f"el volumen calculado es {real:.5g}, pero '{self.p['volumen']}' vale {dado:.5g}")

    def _volumen(self, n: int = 4000) -> float:
        h = (self.b - self.a) / n
        total = 0.0
        for i in range(n):                              # regla del punto medio
            s = self.a + (i + 0.5) * h
            f, g = self.F(s), self.G(s)
            total += (math.pi * abs((f - self.k) ** 2 - (g - self.k) ** 2) if self.discos
                      else 2 * math.pi * abs(s - self.k) * abs(f - g)) * h
        return total

    # ---- geometría del modelo -----------------------------------------------------------
    # Un punto es (u, rho, phi): u a lo largo del eje, rho la distancia (con signo) al eje y
    # phi el ángulo girado. En phi = 0 se está en el plano de la región.
    def _modelo(self, u, rho, phi) -> np.ndarray:
        c, s = rho * np.cos(phi), rho * np.sin(phi)
        return np.array([u, self.k + c, s] if self.horizontal else [self.k + c, u, s], dtype=float)

    def _punto(self, s: float, valor: float) -> tuple[float, float]:
        """(u, rho) del punto de la región de parámetro s y borde ``valor``."""
        return (s, valor - self.k) if self.discos else (valor, s - self.k)

    def _borde(self, f) -> list:
        # más muestras cerca de los extremos, donde una curva como sqrt(x) dobla de golpe
        w = np.linspace(0, 1, self.N_CURVA)
        ss = self.a + (self.b - self.a) * (0.4 * w + 0.3 * (1 - np.cos(math.pi * w)))
        vs = np.array([f(s) for s in ss])
        recta = vs[0] + (vs[-1] - vs[0]) * (ss - self.a) / (self.b - self.a)
        if np.allclose(vs, recta, atol=1e-4 * (1 + abs(vs).max())):       # basta un segmento
            ss, vs = ss[[0, -1]], vs[[0, -1]]
        return [self._punto(s, v) for s, v in zip(ss, vs)]

    def _tubo(self, s0: float, s1: float) -> tuple[float, float, float, float]:
        """(u0, u1, radio interior, radio exterior) del elemento entre s0 y s1."""
        m = (s0 + s1) / 2
        f, g = self.F(m), self.G(m)
        if self.discos:
            d = sorted((abs(f - self.k), abs(g - self.k)))
            return s0, s1, d[0], d[1]
        d = sorted((abs(s0 - self.k), abs(s1 - self.k)))
        return min(f, g), max(f, g), d[0], d[1]

    # ---- proyección ---------------------------------------------------------------------
    def _girar(self, P, q: float) -> np.ndarray:
        """Coordenadas (derecha, arriba, hacia el espectador) con la vista en q (0 a 1)."""
        P = np.asarray(P, dtype=float).reshape(-1, 3)
        psi, th = q * self.psi, q * self.theta
        x = P[:, 0] * math.cos(psi) + P[:, 2] * math.sin(psi)
        d = -P[:, 0] * math.sin(psi) + P[:, 2] * math.cos(psi)
        y = P[:, 1] * math.cos(th) - d * math.sin(th)
        return np.stack([x, y, d * math.cos(th) + P[:, 1] * math.sin(th)], axis=1)

    def _caja(self, P, q: float) -> tuple[float, np.ndarray]:
        S = self._girar(P, q)[:, :2]
        lo, hi = S.min(axis=0), S.max(axis=0)
        ancho, alto = np.maximum(hi - lo, 1e-3)
        return min((self.zona.ancho - 1.3) / ancho, (self.zona.alto - 0.8) / alto), (lo + hi) / 2

    def _pantalla(self, P) -> np.ndarray:
        S = self._girar(P, self.q)
        esc = self.esc0 + (self.esc1 - self.esc0) * self.q
        c = self.c0 + (self.c1 - self.c0) * self.q
        S[:, 0] = self.zona.cx + esc * (S[:, 0] - c[0])
        S[:, 1] = self.zona.cy + esc * (S[:, 1] - c[1])
        return S

    # ---- montaje ------------------------------------------------------------------------
    def construir(self) -> list:
        self._leer()
        self.psi, self.theta = (-34 * DEGREES, 16 * DEGREES) if self.horizontal else (-14 * DEGREES, 24 * DEGREES)
        self.q, self.q_desde, self.q_hasta = 0.0, 0.0, 0.0
        arriba, abajo = self._borde(self.F), self._borde(self.G)
        self.lazo = arriba + abajo[::-1]                          # contorno de la región
        plano = np.array([self._modelo(u, r, 0.0) for u, r in self.lazo])
        us = [u for u, _ in self.lazo]
        largo = max(us) - min(us)
        R = max(abs(r) for _, r in self.lazo)
        self.eje_giro = [self._modelo(u, 0.0, 0.0) for u in (min(us) - 0.12 * largo, max(us) + 0.12 * largo)]

        # ejes x e y: pasan por el origen y cubren la región (y el eje de giro)
        pts = np.vstack([plano, *[p.reshape(1, 3) for p in self.eje_giro], np.zeros((1, 3))])
        (x0, y0), (x1, y1) = pts[:, :2].min(axis=0), pts[:, :2].max(axis=0)
        mx, my = 0.10 * max(x1 - x0, EPS), 0.10 * max(y1 - y0, EPS)
        # en 3D la tapa del sólido avanza hacia el espectador: el eje largo sale por delante
        lx, ly = (2.6 * mx, my) if self.horizontal else (mx, 2.0 * my)
        self.ejes = [([x0 - mx / 2, 0, 0], [x1 + lx, 0, 0], "x"), ([0, y0 - my / 2, 0], [0, y1 + ly, 0], "y")]
        puntas = [p for e in self.ejes for p in e[:2]]

        vuelta = [self._modelo(u, r, t) for u, r in self.lazo for t in np.linspace(0, 2 * math.pi, 13)]
        self.esc0, self.c0 = self._caja(np.vstack([plano, puntas, self.eje_giro]), 0.0)
        self.esc1, self.c1 = self._caja(np.vstack([vuelta, self.eje_giro, puntas]), 1.0)

        self.op = {k: ValueTracker(0.0) for k in (*self.PARTES, "ejes", "cotas")}
        self.t_barrido = self.t_laminas = self.t_recorrer = self.t_vista = 1.0
        e = self.estilo
        self.col = {k: ManimColor(self.color(r)) for k, r in
                    {"region": "normal", "elem": "peso", "radio": "acel", "alto": "friccion"}.items()}
        self.col["suave"], self.col["luz"] = ManimColor(e.texto_suave), ManimColor(e.texto)
        self.col["eje"] = ManimColor(e.acento)

        self.capa_caras, self.capa_lineas, self.capa_rotulos = VGroup(), VGroup(), VGroup()
        self.rot = {}

        def rotulo(clave, tex, tam, color):
            self.rot[clave] = self.tex(tex, font_size=tam).set_color(color).set_opacity(0)
            self.capa_rotulos.add(self.rot[clave])
        rotulo("x", "x", 34, e.texto_suave)
        rotulo("y", "y", 34, e.texto_suave)
        rotulo("r", "r", 40, self.col["radio"])
        rotulo("R", "R", 40, self.col["radio"])
        rotulo("h", "h", 40, self.col["alto"])
        for k, v in (("a", self.a), ("b", self.b)):
            rotulo(k, _num(v), 30, e.texto_suave)
        if self.p.get("tex"):
            rotulo("curva", str(self.p["tex"]), 36, self.col["region"])

        self._clave = None
        self.capa.add(self.capa_caras, self.capa_lineas, self.capa_rotulos)
        self.capa.add_updater(lambda _m: self._cuadro())
        self._cuadro()
        return []

    # ---- cada cuadro ----------------------------------------------------------------------
    def _cuadro(self):
        if "vista" in self.cronos:
            self.q = self.q_desde + (self.q_hasta - self.q_desde) * self.progreso("vista", self.t_vista)
        vuelta = 2 * math.pi * self.progreso("barrido", self.t_barrido) if "barrido" in self.cronos else 0.0
        llenas = self.n * self.progreso("laminas", self.t_laminas, suave=False) if "laminas" in self.cronos else 0.0
        s = self.corte
        if "recorrer" in self.cronos:                   # de a hasta b, y de vuelta al corte
            x = min(1.0, self.tc("recorrer") / self.t_recorrer)
            s = (self.a + (self.b - self.a) * _suave(x / 0.8) if x < 0.8
                 else self.b + (self.corte - self.b) * _suave((x - 0.8) / 0.2))
        op = {k: float(t.get_value()) for k, t in self.op.items()}
        clave = (round(self.q, 4), round(vuelta, 4), round(llenas, 3), round(s, 4),
                 *[round(v, 3) for v in op.values()])
        if clave == self._clave:
            return                                      # nada cambió: se reutiliza el dibujo
        self._clave = clave
        self._i_cara = self._i_linea = 0
        self._caras(op, vuelta, llenas, s)
        self._trazos(op, s)
        for capa, usados in ((self.capa_caras, self._i_cara), (self.capa_lineas, self._i_linea)):
            for m in capa[usados:]:
                m.set_points(np.zeros((0, 3)))

    @staticmethod
    def _pieza(capa, i) -> VMobject:
        if i >= len(capa):
            capa.add(VMobject())
        return capa[i]

    def _caras(self, op, vuelta, llenas, s):
        """Todas las caras, de la más lejana a la más cercana."""
        caras = []                                      # (puntos del modelo, color, relleno, trazo)
        if op["solido"] > 0.01 and vuelta > 0.01:
            tenue = 1.0 - 0.75 * max(op["elemento"], op["laminas"])
            pasos = max(1, math.ceil(self.N_VUELTA * vuelta / (2 * math.pi) - 1e-9))
            ang = np.minimum(np.arange(pasos + 1) * 2 * math.pi / self.N_VUELTA, vuelta)
            for (u0, r0), (u1, r1) in zip(self.lazo, self.lazo[1:] + self.lazo[:1]):
                if (abs(r0) < EPS and abs(r1) < EPS) or (abs(u0 - u1) < EPS and abs(r0 - r1) < EPS):
                    continue
                for t0, t1 in zip(ang, ang[1:]):
                    caras.append(([self._modelo(u0, r0, t0), self._modelo(u1, r1, t0),
                                   self._modelo(u1, r1, t1), self._modelo(u0, r0, t1)],
                                  self.col["region"], 0.42 * tenue * op["solido"], 0.16 * tenue * op["solido"]))
            if vuelta < 2 * math.pi - 0.01:             # la región, mientras gira
                caras.append(([self._modelo(u, r, vuelta) for u, r in self.lazo],
                              self.col["eje"], 0.5 * op["solido"], 0.9 * op["solido"]))
        if op["laminas"] > 0.01 and llenas > 0:
            ds = (self.b - self.a) / self.n
            for i in range(self.n):
                f = min(1.0, llenas - i)
                if f <= 0:
                    break
                s0 = self.a + i * ds
                caras += self._caras_tubo(s0, s0 + ds, self.col["elem"], 0.40 * f * op["laminas"],
                                          0.55 * f * op["laminas"])
        if op["elemento"] > 0.01:
            d = (self.b - self.a) / self.n / 2
            c = min(max(s, self.a + d), self.b - d)
            caras += self._caras_tubo(c - d, c + d, self.col["elem"], 0.40 * op["elemento"], 0.9 * op["elemento"])

        listas = []
        for P, color, relleno, trazo in caras:
            G = self._girar(P, self.q)
            S = self._pantalla(P)
            n = np.cross(G[1] - G[0], G[2] - G[0])
            luz = abs(n[0] * 0.3 + n[1] * 0.55 + n[2] * 0.78) / (np.linalg.norm(n) + 1e-12)
            listas.append((G[:, 2].mean(), S, interpolate_color(color, self.col["luz"], 0.35 * min(1.0, luz)),
                           relleno, trazo))
        listas.sort(key=lambda c: c[0])
        if op["region"] > 0.01:                         # plana y delante, hasta que hay sólido
            o = op["region"] * (1.0 - 0.8 * op["solido"])
            P = [self._modelo(u, r, 0.0) for u, r in self.lazo]
            listas.append((0.0, self._pantalla(P), self.col["region"], 0.40 * o, 1.0 * o))
        for _, S, color, relleno, trazo in listas:
            m = self._pieza(self.capa_caras, self._i_cara)
            self._i_cara += 1
            Q = np.column_stack([S[:, :2], np.zeros(len(S))])
            m.set_points_as_corners(np.vstack([Q, Q[:1]]))
            m.set_fill(color, relleno).set_stroke(color, 1.6 if len(S) == 4 else 3, opacity=trazo)

    def _caras_tubo(self, s0, s1, color, relleno, trazo) -> list:
        u0, u1, r0, r1 = self._tubo(s0, s1)
        if u1 - u0 < EPS or r1 < EPS:
            return []
        ang = np.linspace(0, 2 * math.pi, self.N_VUELTA + 1)
        caras = []

        def cinta(p, q, borde):
            for t0, t1 in zip(ang, ang[1:]):
                caras.append(([self._modelo(*p, t0), self._modelo(*q, t0),
                               self._modelo(*q, t1), self._modelo(*p, t1)], color, relleno, borde))
        cinta((u0, r1), (u1, r1), 0.25 * trazo)
        if r0 > EPS:
            cinta((u0, r0), (u1, r0), 0.2 * trazo)
        for u in (u0, u1):
            if r0 > EPS:
                cinta((u, r0), (u, r1), 0.0)
            else:
                caras.append(([self._modelo(u, r1, t) for t in ang[:-1]], color, relleno, 0.0))
        return caras

    def _linea(self, p, q, color, grosor, op, trazos: int = 0):
        if op < 0.01:
            return
        p, q = np.asarray(p, dtype=float), np.asarray(q, dtype=float)
        tramos = [(p, q)] if not trazos else [
            (p + (q - p) * i / trazos, p + (q - p) * (i + 0.6) / trazos) for i in range(trazos)]
        for a, b in tramos:
            S = self._pantalla([a, b])
            S[:, 2] = 0
            m = self._pieza(self.capa_lineas, self._i_linea)
            self._i_linea += 1
            m.set_points_as_corners(S).set_fill(opacity=0).set_stroke(color, grosor, opacity=op)

    def _rotular(self, clave, ancla, op, dx=0.0, dy=0.0):
        if clave in self.rot:
            S = self._pantalla([ancla])[0]
            self.rot[clave].move_to([S[0] + dx, S[1] + dy, 0]).set_opacity(op)

    def _trazos(self, op, s):
        ej = op["ejes"]
        for p, q, nombre in self.ejes:
            self._linea(p, q, self.col["suave"], 2.5, ej)
            self._rotular(nombre, q, ej, *((0.24, 0.0) if nombre == "x" else (0.0, 0.24)))
        self._linea(*self.eje_giro, self.col["eje"], 4, ej, trazos=18)
        for k, v in (("a", self.a), ("b", self.b)):     # los límites, sobre el eje de su variable
            base = [v, 0, 0] if self.var == "x" else [0, v, 0]
            self._rotular(k, base, ej * (1 - op["solido"]) if abs(v) > EPS else 0.0,
                          *((0.0, -0.26) if self.var == "x" else (-0.28, 0.0)))
        if "curva" in self.rot:
            u, r = self._punto(self.a + 0.6 * (self.b - self.a), self.F(self.a + 0.6 * (self.b - self.a)))
            lado = -1 if self.F(self.corte) < self.G(self.corte) else 1
            m = self.rot["curva"]
            despl = ((-0.2 - m.width / 2, lado * 0.38) if self.var == "x"
                     else (lado * (m.width / 2 + 0.25), 0.1))
            self._rotular("curva", self._modelo(u, r, 0.0), op["region"] * (1 - op["solido"]), *despl)

        c = op["cotas"] * min(1.0, op["elemento"])
        d = (self.b - self.a) / self.n / 2
        s = min(max(s, self.a + d), self.b - d)
        u0, u1, r0, r1 = self._tubo(s - d, s + d)
        if self.discos:
            # sobre la cara que se ve; R hacia el borde lejano, r (si hay hueco) a otro ángulo
            signo = -1 if self.F(s) + self.G(s) < 2 * self.k - EPS else 1
            hueco = r0 > EPS
            fin = self._modelo(u1, signo * r1, 0.0 if self.horizontal else 0.0)
            ini = self._modelo(u1, 0.0, 0.0)
            self._linea(ini, fin, self.col["radio"], 6, c)
            medio = self._modelo(u1, signo * r1 * (0.72 if hueco else 0.5), 0.0)
            self._rotular("R" if hueco else "r", medio, c, *((0.26, 0.0) if self.horizontal else (0.0, 0.26)))
            if hueco:
                a2 = 110 * DEGREES
                self._linea(ini, self._modelo(u1, signo * r0, a2), self.col["radio"], 6, c)
                self._rotular("r", self._modelo(u1, signo * r0 * 0.5, a2), c,
                              *((0.0, -0.26) if self.horizontal else (-0.1, -0.24)))
        else:
            signo = -1 if s < self.k else 1
            rm = (r0 + r1) / 2
            self._linea(self._modelo(u1, 0.0, 0.0), self._modelo(u1, signo * rm, 0.0), self.col["radio"], 6, c)
            self._rotular("r", self._modelo(u1, signo * rm / 2, 0.0), c,
                          *((0.0, 0.26) if not self.horizontal else (0.26, 0.0)))
            self._linea(self._modelo(u0, signo * r1, 0.0), self._modelo(u1, signo * r1, 0.0),
                        self.col["alto"], 6, c)
            self._rotular("h", self._modelo((u0 + u1) / 2, signo * r1, 0.0), c,
                          *((0.28 * signo, 0.0) if not self.horizontal else (0.0, 0.28 * signo)))

    # ---- acciones ------------------------------------------------------------------------
    def recorrido(self):
        return 0.0, 0.0

    @staticmethod
    def _duracion(args, ctx, defecto: float) -> float:
        if isinstance(args, dict) and "t" in args:
            args = args["t"]
        if isinstance(args, (int, float)) and not isinstance(args, bool):
            return float(args)
        return max(1.5, min(defecto, 0.7 * ctx.duracion_fase))

    def _mirar(self, hasta: float, t: float):
        if abs(self.q_hasta - hasta) < EPS:
            return
        self.q_desde, self.q_hasta, self.t_vista = self.q, hasta, t
        self.arrancar("vista", t)

    def _ver(self, **valores) -> list:
        return [self.op[k].animate.set_value(v) for k, v in valores.items()]

    @accion("region")
    def a_region(self, args, ctx):
        return self._ver(ejes=1.0, region=1.0)

    @accion("girar_solido")
    def a_girar_solido(self, args, ctx):
        self.t_barrido = self._duracion(args, ctx, 5.0)
        self.arrancar("barrido", self.t_barrido)
        self._mirar(1.0, 0.6 * self.t_barrido)
        return self._ver(ejes=1.0, region=1.0, solido=1.0)

    @accion("elemento")
    def a_elemento(self, args, ctx):
        self._mirar(1.0, 1.2)
        return self._ver(ejes=1.0, elemento=1.0, cotas=1.0, laminas=0.0)

    @accion("recorrer")
    def a_recorrer(self, args, ctx):
        self.t_recorrer = self._duracion(args, ctx, 5.0)
        self.arrancar("recorrer", self.t_recorrer)
        return self.a_elemento(None, ctx)

    @accion("laminas")
    def a_laminas(self, args, ctx):
        self.t_laminas = self._duracion(args, ctx, 5.0)
        self.arrancar("laminas", self.t_laminas)
        self._mirar(1.0, 1.2)
        return self._ver(ejes=1.0, laminas=1.0, elemento=0.0, cotas=0.0)

    @accion("mirar")
    def a_mirar(self, args, ctx):
        if args not in ("frente", "lado"):
            raise self._error("'mirar' acepta frente o lado")
        self._mirar(0.0 if args == "frente" else 1.0, 1.5)
        return None

    @accion("pulsar")
    def a_pulsar(self, args, ctx):
        clave = "elemento" if self.op["elemento"].get_value() > 0.5 else "laminas"
        return self.op[clave].animate(rate_func=there_and_back).set_value(0.2)

    @accion("resaltar")
    def a_resaltar(self, args, ctx):
        return self.a_pulsar(args, ctx)

    @accion("ocultar")
    def a_ocultar(self, args, ctx):
        ids = [args] if isinstance(args, str) else list(args or ("elemento", "laminas"))
        for i in ids:
            if i not in self.PARTES:
                raise self._error(f"'ocultar' no conoce '{i}'. Opciones: {', '.join(self.PARTES)}")
        return self._ver(**{i: 0.0 for i in ids})
