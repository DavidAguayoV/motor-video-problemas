r"""Matrices: operaciones, transpuesta, determinante e inversa, con números o con letras.

    matrices    una o dos líneas de matrices y símbolos; las acciones llenan,
                colorean y mueven sus casillas

Parámetros del YAML (cada casilla nombra un dato; también vale LaTeX)::

    sistema:
      tipo: matrices
      matrices:
        B:  {filas: [[b1, b2]]}                # b1, b2... son claves de 'datos'
        A:
          filas: [[a11, a12], [a21, a22]]
          rot_filas: [Integral, Centeno]       # opcional: rótulos de filas y columnas
          rot_cols: [Norte, Sur]
        C:  {producto: [B, A]}                 # se calcula sola
      enunciado:
        - {mostrar: [['B =', 'B'], ['A =', 'A']]}

Una matriz se define con 'filas' o se calcula con uno de estos::

    producto: [A, B]     suma: [A, B]     resta: [A, B]
    escalar: [k, A]      transpuesta: A      potencia: [A, n]    identidad: n
    inversa: A           cada entrada ya dividida por el determinante
    intercambiada: A     2×2: la diagonal cambia de lugar y las otras dos, de signo. Es la
                         inversa sin dividir por el determinante
    evaluar: [A, {m: v}] reemplaza la letra m por el dato v

Las casillas pueden llevar letras ('m-1', '\frac{k}{2}'): para calcular se usa SymPy
(pip install sympy). Cuidado: si la letra es también una clave de 'datos', se usa su valor.
En una ficha o en una nota, '@det(A)' escribe el determinante de A.

Opcionales por matriz: 'generico' (la letra de las casillas vacías: c da c_{11},
c_{12}...; por defecto, su id en minúscula), 'rot_filas', 'rot_cols' y 'casos'
([{si: 'i <= j', rol: normal, tex: 'i \le j'}]: color de cada casilla según su lugar).

Acciones ('t' son segundos; si no se indica, se ajusta a la fase)::

    mostrar: [[fichas], [fichas]]    una o dos líneas; una ficha es el id de una matriz
                                     o LaTeX ('=', '+', 'A^T ='). Reemplaza lo anterior.
                                     {lineas: [[...]], vacias: [C]} deja C por llenar
    llenar: {matriz: C, junto: [A, B]}
                                     llena C casilla por casilla; 'junto' ilumina la misma
                                     casilla en otras matrices (sumas y restas)
    producto: {a: A, b: B, c: C}     C = AB, fila por columna: se enmarcan la fila y la
                                     columna, aparece la suma de productos y el resultado
                                     entra a su casilla ('primera': segundos de la primera)
    transponer: {de: A, a: T}        cada fila de A vuela a la columna de T
    determinante: {matriz: A}        2×2: las dos diagonales; 3×3: por la primera fila o, con
                                     metodo: sarrus, por diagonales. Con 'vale: d' comprueba
                                     que el determinante sea d
    inversa: {de: A, a: N}           2×2: la diagonal de A se intercambia y las otras dos
                                     entradas cambian de signo al llegar a N
    marcar: {A: [[1, 2]], rol: peso} enmarca casillas hasta 'limpiar'; 'diag' marca la
                                     diagonal y sin casillas (A: ~) toda la matriz
    nota: 'LaTeX'                    línea al pie (nota: ~ la borra)
    resaltar: [C]                    un pulso alrededor de las matrices indicadas
    limpiar                          quita marcas y colores
"""
from __future__ import annotations

import math
import re

import numpy as np
from manim import MathTex, Rectangle, RoundedRectangle, ValueTracker, VGroup, VMobject

from . import _algebra as alg, registrar
from ..config import ErrorConfig
from .base import Sistema, accion

PARES = ["peso", "normal", "acel", "friccion"]     # colores de los pares de coeficientes
FS = 40
INF = math.inf


def _num(s: str):
    """El valor de una casilla si es un número simple ('-3', '0{,}2'), si no None."""
    t = str(s).replace("{,}", ".").replace(",", ".").replace(" ", "")
    try:
        return float(t)
    except ValueError:
        return None


def _fmt(v: float) -> str:
    v = round(v, 6)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.10g}".replace(".", "{,}")


def _paren(s: str) -> str:
    s = str(s)
    return f"({s})" if s.lstrip().startswith("-") or alg.es_suma(s) else s


def _factor(s: str, primero: bool) -> str:
    """Un factor de un producto: el primero solo lleva paréntesis si es una suma."""
    return str(s) if primero and not alg.es_suma(s) else _paren(s)


def _ventana(t, ta, tb, sube=0.25, baja=0.25):
    if t < ta or t > tb:
        return 0.0
    a = min(1.0, (t - ta) / sube) if sube > 0 else 1.0
    b = min(1.0, (tb - t) / baja) if (baja > 0 and tb < INF) else 1.0
    return max(0.0, min(a, b))


class _Pieza:
    """Un mobject que se prende y se apaga cada cuadro. Apagado queda sin puntos, porque
    Manim igual dibuja lo que tiene opacidad cero y con muchas casillas el render se arrastra."""

    def __init__(self, mob):
        self.mob = mob
        self.subs = [s for s in mob.get_family() if len(s.points) > 0]
        self.pts = [s.points for s in self.subs]
        self.vis, self.ultimo = True, None

    def visible(self, si: bool):
        if si == self.vis:
            return
        for s, p in zip(self.subs, self.pts):
            s.points = p if si else np.zeros((0, 3))
        self.vis = si

    def tex(self, op: float, color=None):
        """Texto: solo toca el mobject si algo cambió."""
        estado = (round(op, 3), color)
        if estado == self.ultimo:
            return
        self.ultimo = estado
        self.visible(op > 0.003)
        if color is not None:
            self.mob.set_color(color)
        self.mob.set_opacity(op)

    def linea(self, op: float):
        """Corchetes: solo trazo; set_opacity les pintaría también el relleno."""
        if round(op, 3) != self.ultimo:
            self.ultimo = round(op, 3)
            self.visible(op > 0.003)
            self.mob.set_stroke(opacity=op).set_fill(opacity=0)

    def caja(self, op: float, relleno: float):
        if round(op, 3) != self.ultimo:
            self.ultimo = round(op, 3)
            self.visible(op > 0.003)
            self.mob.set_stroke(opacity=op).set_fill(opacity=op * relleno)

    def tinte(self, op: float, color):
        estado = (round(op, 3), color)
        if estado != self.ultimo:
            self.ultimo = estado
            self.visible(op > 0.003)
            self.mob.set_fill(color, op)


@registrar("matrices")
class Matrices(Sistema):

    def construir(self):
        self.specs = self.p.get("matrices", {})
        if not self.specs:
            raise ErrorConfig(f"{self.prob.ruta.name}: el sistema matrices necesita 'matrices'")
        self._armar_specs()
        z = self.zona
        self.y_calc = z.cy - z.alto / 2 + 0.95
        self.y_nota = z.cy - z.alto / 2 + 0.32
        self.ancho_util = min(z.ancho - 0.3, 6.5)     # fuera de la columna de botones de la red
        self.tableros = []          # [{grupo, op, celdas, mats, id}]
        self.items = []             # apariciones con ventana de tiempo
        self.tonos = []             # (clave, ta, tb, color, persistente)
        self.voladores = []         # copias que viajan de una casilla a otra
        self.nota_item = None
        self.n_tab = 0
        self.cont = VGroup()
        self.extras = VGroup()
        self.arrancar("g")
        self.cont.add_updater(lambda m: self._actualizar())
        self.capa.add(self.cont, self.extras)
        return []

    # ---- lectura ----------------------------------------------------------------------
    CALCULOS = ("producto", "suma", "resta", "escalar", "transpuesta", "potencia", "identidad",
                "inversa", "intercambiada", "evaluar")

    def _error(self, texto: str):
        return ErrorConfig(f"{self.prob.ruta.name} (matrices): {texto}")

    def _armar_specs(self):
        """Deja cada matriz con sus 'filas' en LaTeX, calculando las que se definen por otras."""
        crudas, listas, en_curso = self.specs, {}, []
        mags = self.prob.magnitudes

        def casilla(x):
            x = str(x)
            return _fmt(mags[x].valor) if x in mags else x

        def numeros(mid):
            """Las casillas como números o, si alguna lleva letras o fracciones, None."""
            vs = [[_num(x) for x in f] for f in armar(mid)["filas"]]
            return None if any(v is None for f in vs for v in f) else vs

        def armar(mid):
            mid = str(mid)
            if mid in listas:
                return listas[mid]
            if mid not in crudas:
                raise self._error(f"no existe la matriz '{mid}'")
            if mid in en_curso:
                raise self._error(f"la matriz '{mid}' se define por sí misma")
            en_curso.append(mid)
            s = dict(crudas[mid])
            calc = [k for k in self.CALCULOS if k in s]
            if len(calc) + bool(s.get("filas")) != 1:
                raise self._error(f"la matriz '{mid}' necesita 'filas' o un cálculo ({', '.join(self.CALCULOS)})")
            if not calc:
                s["filas"] = [[casilla(x) for x in f] for f in s["filas"]]
            else:
                op, arg = calc[0], s[calc[0]]
                if op == "transpuesta":
                    s["filas"] = [list(f) for f in zip(*armar(arg)["filas"])]
                elif op == "identidad":
                    n = int(self.val(arg))
                    s["filas"] = [[str(int(i == j)) for j in range(n)] for i in range(n)]
                else:
                    self._calcular(s, op, arg, armar, numeros)
            if any(len(f) != len(s["filas"][0]) for f in s["filas"]):
                raise self._error(f"las filas de '{mid}' no tienen el mismo largo")
            en_curso.pop()
            listas[mid] = s
            return s
        self.specs = {str(mid): armar(mid) for mid in crudas}

    def _calcular(self, s, op, arg, armar, numeros):
        """Llena s['filas'] (y 'detalle'). Con puros números, en decimales; si hay letras o
        fracciones, o se pide una inversa, exacto y con SymPy."""
        args = list(arg) if isinstance(arg, (list, tuple)) else [arg]
        ids = args[1:] if op == "escalar" else args[:2] if op in ("producto", "suma", "resta") else args[:1]
        tam = [(len(armar(x)["filas"]), len(armar(x)["filas"][0])) for x in ids]
        if op == "producto" and tam[0][1] != tam[1][0]:
            raise self._error(f"no se puede calcular {ids[0]}·{ids[1]}: "
                              f"{tam[0][0]}×{tam[0][1]} por {tam[1][0]}×{tam[1][1]}")
        if op in ("suma", "resta") and tam[0] != tam[1]:
            raise self._error(f"'{ids[0]}' y '{ids[1]}' no tienen el mismo tamaño")
        if op in ("potencia", "inversa") and tam[0][0] != tam[0][1]:
            raise self._error(f"'{ids[0]}' no es cuadrada")
        if op == "intercambiada" and tam[0] != (2, 2):
            raise self._error("'intercambiada' es solo para matrices de 2×2")

        k, k_num = None, True
        if op == "escalar":
            try:
                k = self.val(args[0])
            except Exception:  # noqa: BLE001 — no es un dato ni un número: es una letra
                k, k_num = str(args[0]), False
        nums = [numeros(x) for x in ids]
        exacto = op in ("potencia", "inversa", "intercambiada", "evaluar") or not k_num or None in nums
        if not exacto:
            A = nums[0]
            B = nums[1] if len(nums) > 1 else None
            if op == "escalar":
                s["filas"] = [[_fmt(k * v) for v in f] for f in A]
                s.setdefault("detalle", [[rf"{_fmt(k)}\cdot {_paren(_fmt(v))}" for v in f] for f in A])
            elif op == "producto":
                s["filas"] = [[_fmt(sum(x * y for x, y in zip(f, c))) for c in zip(*B)] for f in A]
            else:
                sg = 1 if op == "suma" else -1
                s["filas"] = [[_fmt(x + sg * y) for x, y in zip(f, g)] for f, g in zip(A, B)]
                s.setdefault("detalle", [[f"{_fmt(x)} {'+' if sg > 0 else '-'} {_paren(_fmt(y))}"
                                          for x, y in zip(f, g)] for f, g in zip(A, B)])
            return

        try:
            sp = alg.sympy()
            textos = [armar(x)["filas"] for x in ids]
            M = [sp.Matrix([[alg.leer(x) for x in f] for f in t]) for t in textos]
            dec = any(re.search(r"\d(\{[,.]\}|[,.])\d", x) for t in textos for f in t for x in f)
            A = M[0]
            if op == "escalar":
                kt = _fmt(k) if k_num else k
                R = alg.leer(kt) * A
                s.setdefault("detalle", [[rf"{_factor(kt, True)}\cdot {_paren(x)}" for x in f] for f in textos[0]])
            elif op == "producto":
                R = A * M[1]
            elif op in ("suma", "resta"):
                R = A + M[1] if op == "suma" else A - M[1]
                g = "+" if op == "suma" else "-"
                pon = (lambda y: f"({y})" if y.lstrip().startswith("-") else y) if op == "suma" else _paren
                s.setdefault("detalle", [[f"{x} {g} {pon(y)}" for x, y in zip(f, h)]
                                         for f, h in zip(*textos)])
            elif op == "potencia":
                n = int(self.val(args[1]))
                if n < 1:
                    raise self._error("'potencia' necesita un exponente entero desde 1 (para -1, use 'inversa')")
                R = A ** n
            elif op == "evaluar":
                R = A.subs({alg.leer(x): alg.leer(_fmt(self.val(v))) for x, v in dict(args[1]).items()})
            else:
                N = A.adjugate().applyfunc(sp.expand)
                R = N
                if op == "inversa":
                    d = sp.factor(A.det())
                    if sp.simplify(d) == 0:
                        raise self._error(f"'{ids[0]}' no tiene inversa: su determinante es 0")
                    R = N.applyfunc(lambda x: sp.factor(sp.cancel(x / d)))
                    s["filas"] = [[alg.escribir(x, dec) for x in R.row(i)] for i in range(R.rows)]
                    s.setdefault("detalle", [[rf"\frac{{{alg.escribir(x, dec)}}}{{{alg.escribir(d, dec)}}}"
                                              for x in N.row(i)] for i in range(N.rows)])
                    return
            R = R.applyfunc(lambda x: sp.expand(sp.cancel(x)) if sp.denom(sp.cancel(x)).is_number
                            else sp.factor(sp.cancel(x)))
            s["filas"] = [[alg.escribir(x, dec) for x in R.row(i)] for i in range(R.rows)]
        except ErrorConfig:
            raise
        except ValueError as err:
            raise self._error(str(err)) from None

    def _det(self, filas, factorizado=False):
        """Determinante en LaTeX de una lista de filas en LaTeX, y su expresión."""
        sp = alg.sympy()
        try:
            M = sp.Matrix([[alg.leer(x) for x in f] for f in filas])
        except ValueError as err:
            raise self._error(str(err)) from None
        if M.rows != M.cols:
            raise self._error("el determinante es solo para matrices cuadradas")
        d = sp.factor(M.det()) if factorizado else sp.expand(M.det())
        return alg.escribir(d, any(re.search(r"\d(\{[,.]\}|[,.])\d", x) for f in filas for x in f)), d

    def _con_det(self, texto: str) -> str:
        def pon(m):
            if m[1] not in self.specs:
                raise self._error(f"'@det({m[1]})' nombra una matriz que no existe")
            return self._det(self.specs[m[1]]["filas"], factorizado=True)[0]
        return re.sub(r"@det\((\w+)\)", pon, str(texto))

    def recorrido(self):
        return 0.0, 0.0

    def _t(self, args, ctx, defecto: float) -> float:
        """Duración pedida o, si no hay, la que cabe en la fase."""
        return float(self.val(args["t"])) if "t" in args else max(1.5, min(defecto, 0.75 * ctx.duracion_fase))

    # ---- reloj ------------------------------------------------------------------------
    @property
    def ahora(self) -> float:
        return self.tc("g")

    # ---- armado -------------------------------------------------------------------------
    def _matriz(self, mid: str, oculta: bool):
        s = self.specs[mid]
        filas = [[str(x) for x in f] for f in s["filas"]]
        m, n = len(filas), len(filas[0])
        e = self.estilo
        gen = str(s.get("generico", mid[0].lower()))
        vals = [[self.tex(x, font_size=FS) for x in f] for f in filas]
        phs = [[self.tex(f"{gen}_{{{i + 1}{j + 1}}}", font_size=FS * 0.78).set_color(e.texto_suave)
                for j in range(n)] for i in range(m)] if oculta else None
        cw = [max(max(vals[i][j].width, phs[i][j].width if phs else 0) for i in range(m)) + 0.45
              for j in range(n)]
        rh = [max(0.62, max(max(vals[i][j].height, phs[i][j].height if phs else 0) for j in range(n)) + 0.3)
              for i in range(m)]
        rot_cols = [self._rotulo(r) for r in s.get("rot_cols", []) or []]
        for j, (t, _) in enumerate(rot_cols):           # la columna se ensancha si su rótulo no cabe
            cw[j] = max(cw[j], t.width + 0.22)
        W, H = sum(cw), sum(rh)
        xs = [-W / 2 + sum(cw[:j]) + cw[j] / 2 for j in range(n)]
        ys = [H / 2 - sum(rh[:i]) - rh[i] / 2 for i in range(m)]
        g = VGroup()
        tintes, celdas = VGroup(), {}
        casos = s.get("casos", [])
        detalle = s.get("detalle")
        for i in range(m):
            for j in range(n):
                c = np.array([xs[j], ys[i], 0.0])
                vals[i][j].move_to(c)
                t = Rectangle(width=cw[j] - 0.08, height=rh[i] - 0.08).move_to(c)
                t.set_stroke(width=0).set_fill(e.texto, 0)
                tintes.add(t)
                caso = None
                for k in casos:
                    try:
                        if eval(str(k["si"]), {"__builtins__": {}}, {"i": i + 1, "j": j + 1}):
                            caso = k
                            break
                    except Exception as err:  # noqa: BLE001
                        raise ErrorConfig(f"{self.prob.ruta.name}: no pude evaluar el caso '{k['si']}': {err}")
                celdas[(i, j)] = {
                    "val": vals[i][j], "ph": phs[i][j].move_to(c) if phs else None, "tinte": t,
                    "tex": filas[i][j], "oculta": oculta, "t_lleno": None,
                    "caso": caso, "caso_desde": INF, "caso_hasta": INF,
                    "detalle": str(detalle[i][j]) if detalle else None,
                    "gen": f"{gen}_{{{i + 1}{j + 1}}}", "w": cw[j], "h": rh[i]}
        corchetes = VGroup()
        for lado in (-1, 1):
            x0 = lado * W / 2
            v = VMobject().set_points_as_corners([
                [x0 - lado * 0.16, H / 2, 0], [x0, H / 2, 0], [x0, -H / 2, 0], [x0 - lado * 0.16, -H / 2, 0]])
            corchetes.add(v.set_stroke(e.texto, 3.5))
        g.add(tintes, corchetes)
        estaticos = []
        lineas = [*corchetes]
        if phs:
            g.add(*[celdas[k]["ph"] for k in celdas])
        g.add(*[celdas[k]["val"] for k in celdas])
        for j, (t, bajo) in enumerate(rot_cols):        # todos sobre la misma línea de base
            t.move_to([xs[j], H / 2 + 0.18 - bajo + t.height / 2, 0])
            g.add(t)
            estaticos.append(t)
        for i, r in enumerate(s.get("rot_filas", []) or []):
            t = self.tex(r"\text{" + str(r) + "}", font_size=24).set_color(e.texto_suave)
            g.add(t.next_to([-W / 2 - 0.2, ys[i], 0], np.array([-1.0, 0, 0]), buff=0.05))
            estaticos.append(t)
        return g, celdas, estaticos, lineas, (m, n)

    def _rotulo(self, texto):
        """El rótulo de una columna y cuánto baja bajo la línea de base (por la g, la p...)."""
        ref, t = MathTex(r"\text{H}", r"\text{" + str(texto) + "}", tex_template=self.tpl, font_size=24)
        bajo = ref.get_bottom()[1] - t.get_bottom()[1]
        return t.copy().set_color(self.estilo.texto_suave), bajo

    def _tablero(self, lineas, vacias):
        z = self.zona
        grupo, celdas, estaticos, lineas_m, mats = VGroup(), {}, [], [], {}
        filas_mob = VGroup()
        for linea in lineas:
            fila = VGroup()
            for ficha in linea:
                ficha = str(ficha)
                if ficha in self.specs:
                    if ficha in mats:
                        raise ErrorConfig(f"{self.prob.ruta.name}: la matriz '{ficha}' aparece dos veces")
                    g, cs, est, lin, dim = self._matriz(ficha, ficha in vacias)
                    mats[ficha] = {"grupo": g, "dim": dim}
                    lineas_m += lin
                    for (i, j), c in cs.items():
                        celdas[(ficha, i, j)] = c
                    estaticos += est
                    fila.add(g)
                else:
                    t = self.tex(self._con_det(ficha), font_size=FS)
                    estaticos.append(t)
                    fila.add(t)
            fila.arrange(np.array([1.0, 0, 0]), buff=0.22)
            filas_mob.add(fila)
        filas_mob.arrange(np.array([0, -1.0, 0]), buff=0.4)
        alto_disp = (z.cy + z.alto / 2 - 0.1) - (self.y_calc + 0.35)
        esc = min(1.3, self.ancho_util / filas_mob.width, alto_disp / filas_mob.height)
        filas_mob.scale(esc)
        filas_mob.move_to([z.cx, self.y_calc + 0.35 + alto_disp / 2, 0])
        grupo.add(filas_mob)
        self.n_tab += 1
        for mat in mats.values():
            g = mat["grupo"]
            mat["geo"] = (g.get_center(), g.width, g.height)
        for c in celdas.values():      # ya escaladas: lo apagado guarda sus puntos definitivos
            c["geo"] = (c["tinte"].get_center(), c["tinte"].width, c["tinte"].height)
            c["p_val"] = _Pieza(c["val"])
            c["p_ph"] = _Pieza(c["ph"]) if c["ph"] is not None else None
            c["p_tinte"] = _Pieza(c["tinte"])
        return {"grupo": grupo, "op": ValueTracker(0.0), "celdas": celdas,
                "estaticos": [_Pieza(m) for m in estaticos], "lineas": [_Pieza(m) for m in lineas_m],
                "mats": mats, "id": self.n_tab}

    # ---- utilidades -----------------------------------------------------------------------
    @property
    def tab(self):
        if not self.tableros:
            raise ErrorConfig(f"{self.prob.ruta.name}: falta 'mostrar' antes de esta acción")
        return self.tableros[-1]

    def _celda(self, mid, i, j):
        k = (str(mid), i, j)
        if k not in self.tab["celdas"]:
            raise ErrorConfig(f"{self.prob.ruta.name}: la matriz '{mid}' no está en pantalla "
                              f"o no tiene la casilla ({i + 1},{j + 1})")
        return self.tab["celdas"][k]

    def _dim(self, mid):
        if str(mid) not in self.tab["mats"]:
            raise ErrorConfig(f"{self.prob.ruta.name}: la matriz '{mid}' no está en pantalla. "
                              f"En pantalla: {', '.join(self.tab['mats'])}")
        return self.tab["mats"][str(mid)]["dim"]

    @staticmethod
    def _geo_celdas(celdas):
        """Centro, ancho y alto del rectángulo que encierra varias casillas."""
        x0 = min(c["geo"][0][0] - c["geo"][1] / 2 for c in celdas)
        x1 = max(c["geo"][0][0] + c["geo"][1] / 2 for c in celdas)
        y0 = min(c["geo"][0][1] - c["geo"][2] / 2 for c in celdas)
        y1 = max(c["geo"][0][1] + c["geo"][2] / 2 for c in celdas)
        return np.array([(x0 + x1) / 2, (y0 + y1) / 2, 0.0]), x1 - x0, y1 - y0

    def _caja(self, geo, rol, ta, tb, relleno=0.0, buff=0.06, persistente=False, ancho=3.0):
        centro, w, h = geo
        r = RoundedRectangle(corner_radius=0.08, width=w + 2 * buff, height=h + 2 * buff)
        r.move_to(centro).set_stroke(self.color(rol), ancho, opacity=0).set_fill(self.color(rol), 0)
        self.extras.add(r)
        self.items.append({"mob": r, "pieza": _Pieza(r), "ta": ta, "tb": tb, "tipo": "caja", "relleno": relleno,
                           "tab": self.tab["id"], "persistente": persistente})
        return r

    def _caja_celda(self, c, rol, ta, tb, relleno=0.12, persistente=False):
        centro, w, h = c["geo"]
        r = RoundedRectangle(corner_radius=0.08, width=w + 0.02, height=h + 0.02)
        r.move_to(centro).set_stroke(self.color(rol), 3, opacity=0).set_fill(self.color(rol), 0)
        self.extras.add(r)
        self.items.append({"mob": r, "pieza": _Pieza(r), "ta": ta, "tb": tb, "tipo": "caja", "relleno": relleno,
                           "tab": self.tab["id"], "persistente": persistente})

    def _linea(self, partes, colores, ta, tb, y=None, tab=True, font_size=FS):
        """Línea de cálculo al pie: MathTex por partes, cada una con su color (o None)."""
        t = MathTex(*partes, tex_template=self.tpl, font_size=font_size, color=self.estilo.texto)
        for sub, col in zip(t, colores):
            if col:
                sub.set_color(col)
        z = self.zona
        if t.width > self.ancho_util:
            t.scale(self.ancho_util / t.width)
        t.move_to([z.cx, self.y_calc if y is None else y, 0]).set_opacity(0)
        self.extras.add(t)
        item = {"mob": t, "pieza": _Pieza(t), "ta": ta, "tb": tb, "tipo": "tex",
                "tab": self.tab["id"] if tab else None,
                "persistente": False}
        self.items.append(item)
        return item

    def _tono(self, clave, ta, tb, rol, persistente=False):
        self.tonos.append([clave, ta, tb, self.color(rol), persistente])

    def _volar(self, origen, destino, rol, ta, tb):
        estaba = origen["p_val"].vis
        origen["p_val"].visible(True)
        copia = origen["val"].copy().set_color(self.color(rol)).set_opacity(0)
        origen["p_val"].visible(estaba)
        self.extras.add(copia)
        self.voladores.append({"mob": copia, "pieza": _Pieza(copia), "p0": origen["geo"][0],
                               "p1": destino["geo"][0], "ta": ta, "tb": tb,
                               "tab": self.tab["id"]})

    # ---- cada cuadro ------------------------------------------------------------------------
    def _actualizar(self):
        t = self.ahora
        e = self.estilo
        color_tono = {}
        for clave, ta, tb, col, _ in self.tonos:
            if ta <= t < tb:
                color_tono[clave] = col
        for tab in self.tableros:
            op = tab["op"].get_value()
            for p in tab["estaticos"]:
                p.tex(op)
            for p in tab["lineas"]:
                p.linea(op)
            for clave, c in tab["celdas"].items():
                if not c["oculta"]:
                    k = 1.0
                elif c["t_lleno"] is None or t < c["t_lleno"]:
                    k = 0.0
                else:
                    k = min(1.0, (t - c["t_lleno"]) / 0.3)
                col = e.texto
                caso_on = c["caso"] is not None and c["caso_desde"] <= t < c["caso_hasta"]
                if tab is self.tableros[-1] and clave in color_tono:
                    col = color_tono[clave]
                c["p_val"].tex(op * k, col)
                if c["p_ph"] is not None:
                    c["p_ph"].tex(op * 0.55 * (1 - k))
                if caso_on:
                    tinte = 0.3 * min(1.0, (t - c["caso_desde"]) / 0.3)
                    c["p_tinte"].tinte(op * tinte, self.color(c["caso"]["rol"]))
                else:
                    c["p_tinte"].tinte(0.0, e.texto)
        for it in self.items:
            w = _ventana(t, it["ta"], it["tb"])
            if it["tipo"] == "caja":
                it["pieza"].caja(w, it["relleno"])
            else:
                it["pieza"].tex(w)
        for v in self.voladores:
            m = v["mob"]
            if t < v["ta"] or t > v["tb"] + 0.2:
                v["pieza"].tex(0.0)
                continue
            v["pieza"].visible(True)
            x = min(1.0, (t - v["ta"]) / max(1e-6, v["tb"] - v["ta"]))
            x = x * x * (3 - 2 * x)
            m.move_to(v["p0"] + (v["p1"] - v["p0"]) * x)
            v["pieza"].tex(1.0 if t <= v["tb"] else max(0.0, 1 - (t - v["tb"]) / 0.2))

    # ---- acciones ---------------------------------------------------------------------------
    def _tramos(self, n: int, dur: float, primera):
        """(inicio, fin) de n tramos seguidos desde ahora; 'primera' alarga el primero, el
        que la voz explica con calma, y los demás se reparten el resto."""
        t0 = self.ahora
        if primera is None or n < 2:
            d = dur / n
            return [(t0 + k * d, t0 + (k + 1) * d) for k in range(n)]
        p = float(self.val(primera))
        d = max(0.3, (dur - p) / (n - 1))
        return [(t0, t0 + p)] + [(t0 + p + k * d, t0 + p + (k + 1) * d) for k in range(n - 1)]

    @accion("mostrar")
    def a_mostrar(self, args, ctx):
        if isinstance(args, dict):
            lineas, vacias = args.get("lineas"), set(map(str, args.get("vacias", []) or []))
        else:
            lineas, vacias = args, set()
        if not lineas:
            raise ErrorConfig(f"{self.prob.ruta.name}: mostrar necesita al menos una línea de fichas")
        if not isinstance(lineas[0], (list, tuple)):
            lineas = [lineas]
        t = self.ahora
        anims = []
        if self.tableros:
            viejo = self.tableros[-1]
            anims.append(viejo["op"].animate.set_value(0.0))
            for it in self.items:
                if it["tab"] == viejo["id"]:
                    it["tb"] = min(it["tb"], t + 0.3)
            for v in self.voladores:
                if v["tab"] == viejo["id"]:
                    v["tb"] = min(v["tb"], t)
            for tono in self.tonos:
                tono[2] = min(tono[2], t + 0.3)
            # los tableros que ya se apagaron del todo salen de la escena
            for tab in self.tableros[:-1]:
                self.cont.remove(tab["grupo"])
            self.tableros = self.tableros[-1:]
        nuevo = self._tablero(lineas, vacias)
        self.tableros.append(nuevo)
        self.cont.add(nuevo["grupo"])
        self._actualizar()
        anims.append(nuevo["op"].animate.set_value(1.0))
        return anims

    @accion("llenar")
    def a_llenar(self, args, ctx):
        mid = str(args["matriz"])
        m, n = self._dim(mid)
        dur = self._t(args, ctx, 1.5 * m * n)
        celdas = [(int(a) - 1, int(b) - 1) for a, b in args["celdas"]] if args.get("celdas") \
            else [(i, j) for i in range(m) for j in range(n)]
        junto = [str(x) for x in args.get("junto", []) or []]
        for (i, j), (ta, tb) in zip(celdas, self._tramos(len(celdas), dur, args.get("primera"))):
            d = tb - ta
            c = self._celda(mid, i, j)
            rol = c["caso"]["rol"] if c["caso"] else "resultante"
            col = self.color(rol)
            self._caja_celda(c, rol, ta, tb)
            for o in junto:
                self._caja_celda(self._celda(o, i, j), "dato", ta, tb)
                self._tono((o, i, j), ta, tb, "dato")
            lleno = ta + 0.45 * d
            if c["oculta"] and c["t_lleno"] is None:
                c["t_lleno"] = lleno
            c["caso_desde"] = min(c["caso_desde"], lleno)
            partes, colores = [c["gen"]], [col]
            if c["detalle"] and c["detalle"] != c["tex"]:
                partes += ["=", c["detalle"]]
                colores += [None, None]
            partes += ["=", c["tex"]]
            colores += [None, col]
            if c["caso"] and c["caso"].get("tex"):
                partes += [r"\qquad", "(" + str(c["caso"]["tex"]) + ")"]
                colores += [None, col]
            self._linea(partes, colores, ta + 0.05, tb - 0.02)
        return []

    @accion("producto")
    def a_producto(self, args, ctx):
        A, B, C = str(args["a"]), str(args["b"]), str(args["c"])
        (m, n), (n2, p), (m3, p3) = self._dim(A), self._dim(B), self._dim(C)
        if n != n2 or (m, p) != (m3, p3):
            raise ErrorConfig(f"{self.prob.ruta.name}: producto {A}·{B} = {C} con tamaños "
                              f"{m}×{n}, {n2}×{p}, {m3}×{p3}")
        celdas = [(int(a) - 1, int(b) - 1) for a, b in args["celdas"]] if args.get("celdas") \
            else [(i, j) for i in range(m) for j in range(p)]
        dur = self._t(args, ctx, 3.0 * len(celdas))
        for (i, j), (ta, tb) in zip(celdas, self._tramos(len(celdas), dur, args.get("primera"))):
            d = tb - ta
            fa = [self._celda(A, i, q) for q in range(n)]
            cb = [self._celda(B, q, j) for q in range(n)]
            cc = self._celda(C, i, j)
            self._caja(self._geo_celdas(fa), "dato", ta, tb, relleno=0.08, buff=0.03)
            self._caja(self._geo_celdas(cb), "dato", ta, tb, relleno=0.08, buff=0.03)
            for q in range(n):
                self._tono((A, i, q), ta, tb, PARES[q % 4])
                self._tono((B, q, j), ta, tb, PARES[q % 4])
            lleno = ta + 0.55 * d
            if cc["oculta"] and cc["t_lleno"] is None:
                cc["t_lleno"] = lleno
            self._caja_celda(cc, "resultante", ta, tb)
            self._tono((C, i, j), ta, tb, "resultante")
            # c_ij = a·b + a·b (= productos) = resultado
            partes, colores = [cc["gen"], "="], [self.color("resultante"), None]
            nums = []
            for q in range(n):
                a, b = fa[q]["tex"], cb[q]["tex"]
                if q:
                    partes.append("+")
                    colores.append(None)
                col = self.color(PARES[q % 4])
                partes += [_factor(a, q == 0), r"\cdot", _paren(b)]
                colores += [col, col, col]
                va, vb = _num(a), _num(b)
                nums.append(None if va is None or vb is None else va * vb)
            if n > 1 and all(x is not None for x in nums) and args.get("productos", True):
                partes.append("=")
                colores.append(None)
                for q, x in enumerate(nums):
                    if q:
                        partes.append("+")
                        colores.append(None)
                    partes.append(_paren(_fmt(x)) if q else _fmt(x))
                    colores.append(self.color(PARES[q % 4]))
            partes += ["=", cc["tex"]]
            colores += [None, self.color("resultante")]
            self._linea(partes, colores, ta + 0.05, tb - 0.02)
        return []

    def _mover(self, de, a, mapa, dur, grupos):
        t0 = self.ahora
        d = dur / len(grupos)
        for g, celdas in enumerate(grupos):
            ta, tb = t0 + g * d, t0 + (g + 1) * d
            rol = PARES[g % 4]
            for (i, j) in celdas:
                o = self._celda(de, i, j)
                ii, jj = mapa(i, j)
                dst = self._celda(a, ii, jj)
                self._tono((de, i, j), ta, INF, rol, persistente=True)
                self._tono((a, ii, jj), ta, INF, rol, persistente=True)
                self._volar(o, dst, rol, ta + 0.1 * d, ta + 0.8 * d)
                if dst["oculta"] and dst["t_lleno"] is None:
                    dst["t_lleno"] = ta + 0.8 * d

    @accion("transponer")
    def a_transponer(self, args, ctx):
        de, a = str(args["de"]), str(args["a"])
        m, n = self._dim(de)
        if self._dim(a) != (n, m):
            raise ErrorConfig(f"{self.prob.ruta.name}: '{a}' no tiene el tamaño de la transpuesta de '{de}'")
        self._mover(de, a, lambda i, j: (j, i), self._t(args, ctx, 1.5 * m),
                    [[(i, j) for j in range(n)] for i in range(m)])
        return []

    @accion("inversa")
    def a_inversa(self, args, ctx):
        de, a = str(args["de"]), str(args["a"])
        if self._dim(de) != (2, 2) or self._dim(a) != (2, 2):
            raise self._error("la acción 'inversa' es solo para matrices de 2×2")
        fs, gs = self.specs[de]["filas"], self.specs[a]["filas"]
        for (i, j), sg in (((0, 0), 1), ((0, 1), -1), ((1, 0), -1), ((1, 1), 1)):
            o = fs[1 - i][1 - j] if i == j else fs[i][j]
            if alg.sympy().simplify(alg.leer(gs[i][j]) - sg * alg.leer(o)) != 0:
                raise self._error(f"'{a}' debe ser 'intercambiada: {de}' para esta animación")
        mapa = {(0, 0): (1, 1), (1, 1): (0, 0), (0, 1): (0, 1), (1, 0): (1, 0)}
        self._mover(de, a, lambda i, j: mapa[(i, j)], self._t(args, ctx, 5.0),
                    [[(0, 0), (1, 1)], [(0, 1), (1, 0)]])
        return []

    def _pasos_det(self, x, metodo: str):
        """([(casillas y colores, línea)...], línea final); una línea es [(LaTeX, rol)]."""
        n = len(x)

        def prod(casillas, tras_menos=False):
            return r"\cdot ".join(_factor(x[i][j], q == 0 and not tras_menos) for q, (i, j) in enumerate(casillas))

        def sumado(valores):                      # v1 + v2 - v3, sin los ceros y con paréntesis
            valores = [t for t in valores if t[1] != "0"] or valores[:1]
            return [pieza for q, (sg, v, rol) in enumerate(valores)
                    for pieza in ([(sg, None)] if q or sg == "-" else [])
                    + [(_paren(v) if q or sg == "-" else v, rol)]]

        def valor(casillas):
            e = alg.sympy().Integer(1)
            for i, j in casillas:
                e *= alg.leer(x[i][j])
            dec = any(re.search(r"\d(\{[,.]\}|[,.])\d", x[i][j]) for i, j in casillas)
            return alg.escribir(alg.sympy().expand(e), dec)
        if n == 2:
            d, o = [(0, 0), (1, 1)], [(0, 1), (1, 0)]
            uno = [(prod(d), "acel")]
            dos = uno + [("-", None), (prod(o, True), "peso")]
            return [([(c, "acel") for c in d], uno), ([(c, "peso") for c in o], dos)], dos
        if metodo == "sarrus":
            pasos, vals = [], []
            for sg, filas in (("+", [(0, k, 1, k + 1, 2, k + 2) for k in range(3)]),
                              ("-", [(0, k, 1, k - 1, 2, k - 2) for k in (2, 0, 1)])):
                for f in filas:
                    cs = [(f[0], f[1] % 3), (f[2], f[3] % 3), (f[4], f[5] % 3)]
                    rol = "acel" if sg == "+" else "peso"
                    vals.append((sg, valor(cs), rol))
                    inicio = [(r"\text{se resta: }", None)] if sg == "-" else []
                    pasos.append(([(c, rol) for c in cs],
                                  inicio + [(prod(cs), rol), ("=", None), (vals[-1][1], rol)]))
            return pasos, sumado(vals)
        pasos, vals = [], []
        for j in range(3):
            c = [q for q in range(3) if q != j]
            menor, _ = self._det([[x[1][c[0]], x[1][c[1]]], [x[2][c[0]], x[2][c[1]]]])
            sg = "-" if j == 1 else "+"
            dec = any("{,}" in y for f in x for y in f)
            v = alg.escribir(alg.sympy().expand(alg.leer(x[0][j]) * alg.leer(menor)), dec)
            vals.append((sg, v, PARES[j]))
            linea = ([(sg, None)] if j else []) + [
                (_factor(x[0][j], j == 0), PARES[j]), (r"\cdot", None),
                (r"\left(" + prod([(1, c[0]), (2, c[1])]) + "-" + prod([(1, c[1]), (2, c[0])], True) + r"\right)", "dato"),
                ("=", None)] + ([(sg, None)] if j else []) + [(_paren(v) if j else v, PARES[j])]
            pasos.append(([((0, j), PARES[j])] + [((i, k), "dato") for i in (1, 2) for k in c], linea))
        return pasos, sumado(vals)

    @accion("determinante")
    def a_determinante(self, args, ctx):
        args = args if isinstance(args, dict) else {"matriz": args}
        mid = str(args["matriz"])
        m, n = self._dim(mid)
        metodo = str(args.get("metodo", "fila"))
        if m != n or n not in (2, 3):
            raise self._error("la acción 'determinante' es para matrices de 2×2 o 3×3")
        if metodo not in ("fila", "sarrus"):
            raise self._error(f"metodo '{metodo}' desconocido (use fila o sarrus)")
        x = self.specs[mid]["filas"]
        total, expr = self._det(x)
        if "vale" in args:
            v = str(args["vale"])
            mags = self.prob.magnitudes
            dado = alg.leer(_fmt(mags[v].valor) if v in mags else v)
            if alg.sympy().simplify(dado - expr) != 0:
                raise self._error(f"el determinante de '{mid}' es {total}, pero 'vale' dice {v}")
        pasos, final = self._pasos_det(x, metodo)
        nombre = rf"\det({self.specs[mid].get('nombre', mid)})"
        tramos = self._tramos(len(pasos) + 1, self._t(args, ctx, 3.0 * (len(pasos) + 1)), args.get("primera"))

        def escribir(linea, ta, tb):
            return self._linea([p for p, _ in linea], [self.color(r) if r else None for _, r in linea], ta, tb)
        for k, ((casillas, linea), (ta, tb)) in enumerate(zip(pasos, tramos)):
            hasta = tramos[-1][0] if n == 2 else tb       # en 2×2 quedan a la vista las dos diagonales
            for (i, j), rol in casillas:
                self._caja_celda(self._celda(mid, i, j), rol, ta, hasta)
                self._tono((mid, i, j), ta, hasta, rol)
            escribir(([(nombre + "=", None)] if n == 2 else []) + linea, ta + 0.05, tb - 0.02)
        escribir([(nombre + "=", None)] + final + [("=", None), (total, "resultante")],
                 tramos[-1][0] + 0.05, INF)["persistente"] = True
        return []

    @accion("marcar")
    def a_marcar(self, args, ctx):
        args = dict(args)
        rol = str(args.pop("rol", "resultante"))
        t = self.ahora
        for mid, cs in args.items():
            m, n = self._dim(mid)
            if cs is None:
                self._caja(self.tab["mats"][str(mid)]["geo"], rol, t, INF, buff=0.1, persistente=True)
                continue
            if cs == "diag":
                cs = [[i + 1, i + 1] for i in range(min(m, n))]
            for a, b in cs:
                c = self._celda(mid, int(a) - 1, int(b) - 1)
                self._caja_celda(c, rol, t, INF, relleno=0.15, persistente=True)
                self._tono((str(mid), int(a) - 1, int(b) - 1), t, INF, rol, persistente=True)
        return []

    @accion("limpiar")
    def a_limpiar(self, args, ctx):
        t = self.ahora
        for it in self.items:
            if it["persistente"]:
                it["tb"] = min(it["tb"], t + 0.3)
        for tono in self.tonos:
            if tono[4]:
                tono[2] = min(tono[2], t)
        for c in self.tab["celdas"].values():
            c["caso_hasta"] = min(c["caso_hasta"], t)
        return []

    @accion("nota")
    def a_nota(self, args, ctx):
        t = self.ahora
        if self.nota_item is not None:
            self.nota_item["tb"] = min(self.nota_item["tb"], t + 0.3)
            self.nota_item = None
        if args:
            self.nota_item = self._linea([self._con_det(args)], [self.estilo.texto_suave], t, INF,
                                         y=self.y_nota, tab=False, font_size=34)
        return []

    @accion("resaltar")
    def a_resaltar(self, args, ctx):
        t = self.ahora
        ids = [args] if isinstance(args, str) else list(args or self.tab["mats"])
        for mid in ids:
            self._dim(mid)
            self._caja(self.tab["mats"][str(mid)]["geo"], "resultante", t, t + 1.6, relleno=0.1,
                       buff=0.12, ancho=5)
        return []
