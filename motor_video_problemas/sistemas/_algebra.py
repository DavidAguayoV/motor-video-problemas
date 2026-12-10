r"""Cálculo con letras para el sistema 'matrices': lee LaTeX sencillo y lo devuelve en LaTeX.

Entiende números (3, -2, 0{,}5), letras (m, k, a_{11}, \alpha), + - \cdot /, \frac, \sqrt,
potencias y paréntesis. Dos letras seguidas se multiplican: 'ab' es a por b.
Usa SymPy (pip install sympy), que solo se carga si un video lo necesita.
"""
from __future__ import annotations

import re

GRIEGAS = set("alpha beta gamma delta epsilon varepsilon theta lambda mu nu pi rho sigma tau phi "
              "varphi omega Delta Omega".split())
_FICHA = re.compile(r"\d+(?:(?:\{[,.]\}|[,.])\d+)?|\\[A-Za-z]+|\\[,;!: ]|[A-Za-z]|[-−+*/^_{}()\[\]]|\s+|.")


def sympy():
    try:
        import sympy as sp
    except ImportError:
        raise ValueError("falta SymPy para calcular con letras: pip install sympy") from None
    return sp


class _Lector:
    def __init__(self, texto: str):
        self.sp, self.texto = sympy(), str(texto)
        self.f = [x for x in _FICHA.findall(self.texto)
                  if x.strip() and x not in (r"\left", r"\right", r"\,", r"\;", r"\!", r"\:", "\\ ")]
        self.i = 0

    def error(self):
        return ValueError(f"no entiendo '{self.texto}'")

    @property
    def ve(self):
        return self.f[self.i] if self.i < len(self.f) else None

    def toma(self, esperado=None):
        x = self.ve
        if x is None or (esperado and x != esperado):
            raise self.error()
        self.i += 1
        return x

    def todo(self):
        e = self.suma()
        if self.ve is not None:
            raise self.error()
        return e

    def suma(self):
        signo = -1 if self.ve in ("-", "−") else 1
        if self.ve in ("-", "−", "+"):
            self.toma()
        e = signo * self.termino()
        while self.ve in ("+", "-", "−"):
            e = e + self.termino() if self.toma() == "+" else e - self.termino()
        return e

    def termino(self):
        e = self.potencia()
        while self.ve is not None and self.ve not in ("+", "-", "−", "}", ")", "]"):
            if self.ve in ("*", r"\cdot", r"\times"):
                self.toma()
                e = e * self.potencia()
            elif self.ve == "/":
                self.toma()
                e = e / self.potencia()
            else:
                e = e * self.potencia()
        return e

    def potencia(self):
        if self.ve in ("-", "−"):              # 3\cdot -2
            self.toma()
            return -self.potencia()
        b = self.atomo()
        if self.ve == "^":
            self.toma()
            b = b ** (self.grupo() if self.ve == "{" else self.atomo())
        return b

    def grupo(self):
        self.toma("{")
        e = self.suma()
        self.toma("}")
        return e

    def atomo(self):
        x = self.toma()
        if x[0].isdigit():
            return self.sp.Rational(x.replace("{", "").replace("}", "").replace(",", "."))
        if x in "([":
            e = self.suma()
            self.toma(")" if x == "(" else "]")
            return e
        if x == "{":
            self.i -= 1
            return self.grupo()
        if x in (r"\frac", r"\dfrac", r"\tfrac"):
            a = self.grupo()
            return a / self.grupo()
        if x == r"\sqrt":
            return self.sp.sqrt(self.grupo())
        if x.isalpha() or x[1:] in GRIEGAS:
            if self.ve == "_":
                self.toma()
                if self.ve == "{":
                    self.toma()
                    sub = ""
                    while self.ve != "}":
                        sub += self.toma()
                    self.toma()
                else:
                    sub = self.toma()
                x = f"{x}_{{{sub}}}"
            return self.sp.Symbol(x, real=True)
        raise self.error()


def leer(texto):
    """LaTeX -> expresión de SymPy."""
    return _Lector(texto).todo()


def escribir(e, decimales: bool = False) -> str:
    """Expresión -> LaTeX; las fracciones exactas quedan con coma si los datos traían coma."""
    sp = sympy()
    e = sp.sympify(e)
    if decimales and e.is_Rational and not e.is_Integer:
        q = int(e.q)
        for p in (2, 5):
            while q % p == 0:
                q //= p
        if q == 1:
            return f"{float(e):.10g}".replace(".", "{,}")
    return sp.latex(e).strip()


def es_suma(t: str) -> bool:
    """True si al multiplicar hay que ponerle paréntesis: 'm-1' sí, '\\frac{m-1}{2}' no."""
    n = 0
    for k, c in enumerate(str(t).strip()):
        n += (c in "{([") - (c in "})]")
        if n == 0 and k and c in "+-":
            return True
    return False
