r"""Del guion escrito al guion hablado: `hablar()` deja el texto listo para el TTS.

El guion se escribe con notación física normal y este módulo lo traduce a
español hablado antes de mandarlo a edge-tts (que no acepta SSML propio):

    hablar("v_0 = 9,8 m/s² y μ_k = 0,35")
    -> "ve cero igual a nueve coma ocho metros por segundo al cuadrado
        y mu ka igual a cero coma treinta y cinco"

Las tablas están en ``pronunciacion.yaml`` (raíz del proyecto), editable sin
tocar código. ``FISICA_REELS_PRONUNCIACION`` apunta a otro archivo.

Los subtítulos NO usan esta traducción: ``segmentar()`` devuelve cada trozo en
sus dos formas —como se escribe y como se dice— y ``voz.py`` alinea la
forma escrita con los tiempos del audio hablado.

    segmentar("v_0 = 9,8 m/s²")
    -> [Segmento('v₀', 've cero'), Segmento('=', 'igual a'),
        Segmento('9,8 m/s²', 'nueve coma ocho metros por segundo al cuadrado')]

``pendientes()`` es el chequeo de QA: lista lo que quedó sin traducir (dígitos,
símbolos, subíndices, letras sueltas) para agregarlo a ``pronunciacion.yaml``.

Desde la terminal, para comparar guion escrito y guion hablado:

    python -m motor.normalizar_narracion "v_0 = 9,8 m/s^2"
    python -m motor.normalizar_narracion --yaml problemas/dinamica/p01.yaml
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# La tabla viaja con el paquete. Otra tabla: variable FISICA_REELS_PRONUNCIACION.
RUTA_POR_DEFECTO = Path(__file__).resolve().parent / "pronunciacion.yaml"

# Super/subíndices Unicode <-> forma ASCII interna (^2, _0).
_SUPER = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7",
          "⁸": "8", "⁹": "9", "⁻": "-", "⁺": "+", "ⁿ": "n", "ᵐ": "m", "ᵏ": "k"}
_SUB = {"₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6", "₇": "7",
        "₈": "8", "₉": "9", "₊": "+", "₋": "-", "ₐ": "a", "ₑ": "e", "ₕ": "h", "ᵢ": "i",
        "ⱼ": "j", "ₖ": "k", "ₗ": "l", "ₘ": "m", "ₙ": "n", "ₒ": "o", "ₚ": "p", "ᵣ": "r",
        "ₛ": "s", "ₜ": "t", "ᵤ": "u", "ᵥ": "v", "ₓ": "x"}
_A_SUPER = {v: k for k, v in _SUPER.items()}
_A_SUB = {v: k for k, v in _SUB.items()}

# Palabras que pueden ir justo después de un número sin ser una unidad.
_TRAS_NUMERO = {"de", "del", "en", "y", "o", "u", "a", "al", "con", "por", "para", "más", "mas",
                "menos", "veces", "cada", "que", "es", "son", "vale", "si", "no", "como", "sobre",
                "entre", "hasta", "desde", "coma", "punto"}


# --------------------------------------------------------------------------
# Tablas
# --------------------------------------------------------------------------
@dataclass
class Tablas:
    """Las tablas de ``pronunciacion.yaml``, ya listas para buscar en ellas.

    Los diccionarios son los mismos objetos que exponen ``motor.voz`` y
    ``motor.config``: un ``.update()`` desde fuera (p. ej.
    un módulo de unidades propio) se nota aquí de inmediato.
    """
    numeros: dict = field(default_factory=dict)
    unidades: dict = field(default_factory=dict)
    unidades_singular: dict = field(default_factory=dict)
    unidades_solo_con_numero: set = field(default_factory=set)
    griegas: dict = field(default_factory=dict)
    letras: dict = field(default_factory=dict)
    letras_que_son_palabras: set = field(default_factory=set)
    subindices: dict = field(default_factory=dict)
    variables: dict = field(default_factory=dict)
    operadores: dict = field(default_factory=dict)
    potencias: dict = field(default_factory=dict)
    funciones: dict = field(default_factory=dict)
    palabras: dict = field(default_factory=dict)
    frases: dict = field(default_factory=dict)

    _firma: tuple = ()

    def preparar(self):
        """Recompila los índices si alguna tabla cambió de tamaño."""
        firma = tuple(len(d) for d in (self.unidades, self.unidades_singular, self.griegas,
                                       self.letras, self.subindices, self.variables,
                                       self.operadores, self.potencias, self.funciones,
                                       self.palabras, self.frases))
        if firma == self._firma:
            return self
        self._firma = firma
        self.unidades_idx = {clave_unidad(k): v for k, v in self.unidades.items()}
        self.singular_idx = {clave_unidad(k): v for k, v in self.unidades_singular.items()}
        self.variables_idx = {clave_variable(k): v for k, v in self.variables.items()}
        self.palabras_re = (re.compile(r"\b(" + "|".join(sorted(map(re.escape, self.palabras),
                                                                key=len, reverse=True)) + r")\b",
                                       re.IGNORECASE) if self.palabras else None)
        self.frases_re = (re.compile("(" + "|".join(sorted(map(re.escape, self.frases),
                                                           key=len, reverse=True)) + ")",
                                     re.IGNORECASE) if self.frases else None)
        return self


_TABLAS: Tablas | None = None


def tablas(ruta=None, recargar: bool = False) -> Tablas:
    """Las tablas de pronunciación (se leen una vez por proceso)."""
    global _TABLAS
    if _TABLAS is None or recargar or ruta is not None:
        ruta = Path(ruta or os.environ.get("FISICA_REELS_PRONUNCIACION") or RUTA_POR_DEFECTO)
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
        datos = datos or {}
        _TABLAS = Tablas(
            numeros=dict(datos.get("numeros") or {}),
            unidades=dict(datos.get("unidades") or {}),
            unidades_singular=dict(datos.get("unidades_singular") or {}),
            unidades_solo_con_numero=set(datos.get("unidades_solo_con_numero") or
                                         ["cal", "bar", "min", "rev", "u", "t"]),
            griegas=dict(datos.get("griegas") or {}),
            letras=dict(datos.get("letras") or {}),
            letras_que_son_palabras=set(datos.get("letras_que_son_palabras") or []),
            subindices=dict(datos.get("subindices") or {}),
            variables=dict(datos.get("variables") or {}),
            operadores=dict(datos.get("operadores") or {}),
            potencias={str(k): v for k, v in (datos.get("potencias") or {}).items()},
            funciones=dict(datos.get("funciones") or {}),
            palabras=dict(datos.get("palabras") or {}),
            frases=dict(datos.get("frases") or {}),
        )
    return _TABLAS.preparar()


def clave_unidad(texto: str) -> str:
    """Forma canónica de una unidad: m/s², m/s^2 y m / s^{2} son la misma."""
    t = _a_ascii(texto)
    t = t.replace("\\cdot", "·").replace("\\,", "").replace("×", "·").replace("*", "·")
    t = t.replace("{", "").replace("}", "")
    return re.sub(r"\s+", "", t)


def clave_variable(texto: str) -> str:
    """Forma canónica de una variable: v₀, v_0 y v_{0} son la misma."""
    t = _a_ascii(texto)
    return re.sub(r"[{}\s]", "", t)


def _a_ascii(texto: str) -> str:
    """Super/subíndices Unicode a la forma interna: v₀ -> v_0, m/s² -> m/s^2."""
    salida, i = [], 0
    while i < len(texto):
        c = texto[i]
        tabla, marca = (_SUPER, "^") if c in _SUPER else ((_SUB, "_") if c in _SUB else (None, ""))
        if tabla is None:
            salida.append(c)
            i += 1
            continue
        grupo = ""
        while i < len(texto) and texto[i] in tabla:
            grupo += tabla[texto[i]]
            i += 1
        salida.append(marca + (grupo if len(grupo) == 1 else "{" + grupo + "}"))
    return "".join(salida)


def bonito(texto: str) -> str:
    """La forma que se muestra en el subtítulo: v_0 -> v₀, m/s^2 -> m/s²."""
    def sub(m):
        tabla = _A_SUPER if m.group(1) == "^" else _A_SUB
        # Unicode no tiene subíndices en mayúscula: F_N se muestra "Fₙ".
        cuerpo = m.group(2) if m.group(1) == "^" else m.group(2).lower()
        if all(c in tabla for c in cuerpo):
            return "".join(tabla[c] for c in cuerpo)
        return m.group(0)
    return re.sub(r"([_^])\{?([^{}\s]+?)\}?(?=$|[^\w{}])", sub, texto)


# --------------------------------------------------------------------------
# Limpieza de LaTeX
# --------------------------------------------------------------------------
_LATEX_SIMBOLO = {
    r"\cdot": "·", r"\times": "×", r"\approx": "≈", r"\neq": "≠", r"\leq": "≤", r"\le": "≤",
    r"\geq": "≥", r"\ge": "≥", r"\pm": "±", r"\div": "/", r"\rightarrow": " ", r"\to": " ",
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ", r"\Delta": "Δ",
    r"\epsilon": "ε", r"\varepsilon": "ε", r"\zeta": "ζ", r"\eta": "η", r"\theta": "θ",
    r"\Theta": "Θ", r"\iota": "ι", r"\kappa": "κ", r"\lambda": "λ", r"\Lambda": "Λ",
    r"\mu": "μ", r"\nu": "ν", r"\xi": "ξ", r"\pi": "π", r"\Pi": "Π", r"\rho": "ρ",
    r"\sigma": "σ", r"\Sigma": "Σ", r"\tau": "τ", r"\upsilon": "υ", r"\phi": "φ",
    r"\varphi": "φ", r"\Phi": "Φ", r"\chi": "χ", r"\psi": "ψ", r"\Psi": "Ψ",
    r"\omega": "ω", r"\Omega": "Ω", r"\circ": "°", r"\%": "%", r"\infty": " infinito ",
    r"\parallel": " paralelo ", r"\perp": " perpendicular ",
}
_LATEX_VACIO = [r"\left", r"\right", r"\displaystyle", r"\limits", r"\!", r"\,", r"\;", r"\:",
                r"\quad", r"\qquad", r"\ ", r"\\"]


def _llaves(texto: str, i: int) -> tuple[str, int]:
    """Contenido de ``{...}`` que empieza en i (o el carácter suelto)."""
    if i >= len(texto):
        return "", i
    if texto[i] != "{":
        if texto[i] == "\\":
            m = re.match(r"\\[a-zA-Z]+", texto[i:])
            return (m.group(0), i + m.end()) if m else (texto[i], i + 1)
        return texto[i], i + 1
    nivel, j = 0, i
    while j < len(texto):
        nivel += (texto[j] == "{") - (texto[j] == "}")
        j += 1
        if nivel == 0:
            return texto[i + 1:j - 1], j
    return texto[i + 1:], len(texto)


def _expandir(texto: str, orden: str, plantilla) -> str:
    """Reescribe \\frac{a}{b} y \\sqrt{x} en la forma que se dice."""
    salida, i = [], 0
    while True:
        k = texto.find(orden, i)
        if k < 0:
            salida.append(texto[i:])
            return "".join(salida)
        salida.append(texto[i:k])
        j = k + len(orden)
        args = []
        while len(args) < plantilla.__code__.co_argcount:
            a, j = _llaves(texto, j)
            args.append(_limpiar_latex(a))
        salida.append(plantilla(*args))
        i = j


def _limpiar_latex(texto: str) -> str:
    t = texto.replace("$", " ").replace("{,}", ",").replace("{.}", ".")
    for orden in (r"\dfrac", r"\tfrac", r"\frac"):
        t = _expandir(t, orden, lambda a, b: f" {a} / {b} ")
    t = _expandir(t, r"\sqrt", lambda a: f" √ {a} ")
    for orden in (r"\vec", r"\mathrm", r"\text", r"\mathbf", r"\bar", r"\hat", r"\operatorname"):
        t = _expandir(t, orden, lambda a: f" {a} ")
    for k in sorted(_LATEX_SIMBOLO, key=len, reverse=True):
        t = t.replace(k, _LATEX_SIMBOLO[k])
    for k in _LATEX_VACIO:
        t = t.replace(k, " ")
    t = re.sub(r"\\([a-zA-Z]+)", r" \1 ", t)          # \sen theta -> sen theta
    t = t.replace("{", " ").replace("}", " ")
    return re.sub(r"[ \t]+", " ", t)


def limpiar_latex(texto: str) -> str:
    """Quita los restos de LaTeX de un texto narrado."""
    return _limpiar_latex(texto).strip()


# --------------------------------------------------------------------------
# Tokenización
# --------------------------------------------------------------------------
_L = "A-Za-zÀ-ÖØ-öø-ÿ"          # letras latinas, con tildes y ñ
_G = "Α-Ωα-ω"                   # letras griegas
_NUM = r"\d+(?:[.,]\d+)?"
_IND = r"\{?-?[\w/]+\}?"

_ESCANER = re.compile(
    rf"(?P<esp>\s+)"
    rf"|(?P<cient>{_NUM}\s*[x×·*]\s*10\s*\^\s*\{{?-?\d+\}}?)"
    rf"|(?P<diez>\b10\s*\^\s*\{{?-?\d+\}}?)"
    rf"|(?P<expo>{_NUM}[eE][+-]?\d+)(?![{_L}])"
    rf"|(?P<num>{_NUM})"
    rf"|(?P<var>[{_L}{_G}]+_{_IND}(?:\^{_IND})?)"
    rf"|(?P<pot>[{_L}{_G}]+\^{_IND})"
    rf"|(?P<pal>[{_L}]{{2,}})"
    rf"|(?P<sim>[{_L}{_G}])"
    rf"|(?P<solto>\^{_IND})"
    rf"|(?P<op>[=≈≠+\-*/·×√±<>≤≥%])"
    rf"|(?P<otro>.)"
)


@dataclass
class _Tok:
    tipo: str
    txt: str
    ini: int
    fin: int


def _tokenizar(texto: str) -> list[_Tok]:
    return [_Tok(m.lastgroup, m.group(0), m.start(), m.end()) for m in _ESCANER.finditer(texto)]


# --------------------------------------------------------------------------
# Números
# --------------------------------------------------------------------------
def _entero_en_palabras(n: int) -> str:
    from num2words import num2words
    return num2words(n, lang="es")


def _apocope(palabra: str) -> str:
    """'uno' delante de una unidad se dice 'un' (y 'veintiuno' -> 'veintiún')."""
    if palabra == "uno":
        return "un"
    if palabra.endswith("iuno"):
        return palabra[:-3] + "ún"
    if palabra.endswith(" uno"):
        return palabra[:-3] + "un"
    return palabra


def numero_en_palabras(texto: str, T: Tablas | None = None, ante_unidad: bool = False) -> str:
    """'9,8' -> 'nueve coma ocho'. El punto también es decimal: nunca miles."""
    T = T or tablas()
    coma = T.numeros.get("separador_decimal", "coma")
    modo = T.numeros.get("modo_decimales", "auto")
    entero, _, dec = texto.replace(".", ",").partition(",")
    palabra = _entero_en_palabras(int(entero or 0))
    if not dec:
        return _apocope(palabra) if ante_unidad else palabra
    if modo == "digitos" or dec.startswith("0") or (modo == "auto" and len(dec) > 2):
        hablado = " ".join(_entero_en_palabras(int(d)) for d in dec)
    else:
        hablado = _entero_en_palabras(int(dec))
    return f"{palabra} {coma} {hablado}"


def _cientifico(texto: str, T: Tablas) -> str:
    m = re.match(rf"({_NUM})\s*(?:[x×·*]\s*10|[eE])\s*\^?\s*\{{?(-?\d+)\}}?", texto)
    if not m:
        return numero_en_palabras(texto, T)
    mantisa, exp = m.group(1), int(m.group(2))
    plantilla = (T.numeros.get("potencia_negativa", "por diez a la menos") if exp < 0
                 else T.numeros.get("potencia", "por diez a la"))
    return f"{numero_en_palabras(mantisa, T)} {plantilla} {_entero_en_palabras(abs(exp))}"


def _diez_a_la(texto: str, T: Tablas) -> str:
    exp = int(re.search(r"-?\d+", texto.split("^", 1)[1]).group(0))
    plantilla = (T.numeros.get("potencia_negativa", "por diez a la menos") if exp < 0
                 else T.numeros.get("potencia", "por diez a la"))
    return f"{plantilla.replace('por ', '')} {_entero_en_palabras(abs(exp))}".strip()


# --------------------------------------------------------------------------
# Símbolos
# --------------------------------------------------------------------------
def _letra(c: str, T: Tablas) -> str | None:
    return T.griegas.get(c) or T.letras.get(c.lower())


def _indice(texto: str, T: Tablas) -> str:
    """Cómo se dice lo que va en un subíndice: 0 -> cero, k -> ka, max -> máximo."""
    t = texto.strip("{}")
    if t in T.subindices:
        return T.subindices[t]
    if t.lower() in T.subindices:
        return T.subindices[t.lower()]
    if t.isdigit():
        return _entero_en_palabras(int(t))
    if len(t) == 1:
        return _letra(t, T) or t
    return " ".join(_letra(c, T) or (_entero_en_palabras(int(c)) if c.isdigit() else c) for c in t)


def _potencia(texto: str, T: Tablas) -> str:
    t = texto.lstrip("^").strip("{}")
    if t in T.potencias:
        return T.potencias[t]
    if t.lstrip("-").isdigit():
        n = int(t)
        return f"elevado a {'menos ' if n < 0 else ''}{_entero_en_palabras(abs(n))}"
    return f"elevado a {_indice(t, T)}"


def _base(texto: str, T: Tablas) -> str:
    """La letra de la izquierda: 'v' -> 've', 'μ' -> 'mu', 'mu' -> 'mu' (ya escrita)."""
    return (_letra(texto, T) or texto) if len(texto) == 1 else _palabra(texto, T)


def _variable(texto: str, T: Tablas) -> str:
    """v_0 -> 've cero', μ_k -> 'mu ka', F_N -> 'fuerza normal' (tabla 'variables')."""
    clave = clave_variable(texto)
    if clave in T.variables_idx:
        return T.variables_idx[clave]
    base, _, resto = clave.partition("_")
    indice, _, exp = resto.partition("^")
    partes = [_base(base, T)]
    if indice:
        partes.append(_indice(indice, T))
    if exp:
        partes.append(_potencia(exp, T))
    return " ".join(p for p in partes if p)


def _unidad(clave: str, T: Tablas, singular: bool) -> str:
    if singular and clave in T.singular_idx:
        return T.singular_idx[clave]
    return T.unidades_idx[clave]


def unidad_hablada(unidad: str, singular: bool = False, T: Tablas | None = None) -> str:
    """Cómo se dice una unidad ('m/s^2' -> 'metros por segundo al cuadrado').

    Si no está en la tabla devuelve el símbolo tal cual: lo dirá mal, y el QA
    lo reporta como pendiente de ``pronunciacion.yaml``.
    """
    T = T or tablas()
    clave = clave_unidad(unidad or "")
    if clave in T.unidades_idx:
        return _unidad(clave, T, singular)
    return unidad or ""


def _buscar_unidad(toks: list[_Tok], j: int, T: Tablas, tras_numero: bool) -> tuple[int, str] | None:
    """Unidad que empieza en el token j (tokens pegados, sin espacios adentro)."""
    if j >= len(toks) or toks[j].tipo == "esp":
        return None
    fin = j
    while fin < len(toks) and toks[fin].tipo != "esp" and fin - j < 8:
        fin += 1
    for n in range(fin - j, 0, -1):
        clave = clave_unidad("".join(t.txt for t in toks[j:j + n]))
        if clave not in T.unidades_idx:
            continue
        if tras_numero:
            return j + n, clave
        compuesta = any(c in clave for c in "/·^°%")
        if compuesta or (len(clave) > 1 and clave not in T.unidades_solo_con_numero):
            return j + n, clave
    return None


# --------------------------------------------------------------------------
# Segmentación: cada trozo en sus dos formas
# --------------------------------------------------------------------------
@dataclass
class Segmento:
    escrito: str            # como se ve en el subtítulo
    hablado: str            # como se dice
    duda: str = ""          # por qué habría que revisarlo (lo usa el QA)
    pegado: bool = False    # venía sin espacio delante (Δ y x son un solo "Δx")


def _aplicar_frases(texto: str, T: Tablas) -> str:
    if not T.frases_re:
        return texto
    bajas = {k.lower(): v for k, v in T.frases.items()}
    return T.frases_re.sub(lambda m: bajas[m.group(0).lower()], texto)


def _bien_dichas(texto: str, T: Tablas) -> str:
    """La tabla 'palabras': newtons -> niutons. Se aplica al final de cada
    trozo, también a las unidades ya traducidas ('1 J' -> 'un joule' -> 'un yul')."""
    if T.palabras_re is None:
        return texto
    def rep(m):
        nueva = T.palabras[m.group(0).lower()]
        return nueva.capitalize() if m.group(0)[0].isupper() else nueva
    return T.palabras_re.sub(rep, texto)


def _palabra(texto: str, T: Tablas, funcion: bool = False) -> str:
    if funcion and texto.lower() in T.funciones:
        return T.funciones[texto.lower()]
    return texto


def _vecino(toks: list[_Tok], i: int, paso: int) -> _Tok | None:
    j = i + paso
    while 0 <= j < len(toks) and toks[j].tipo == "esp":
        j += paso
    return toks[j] if 0 <= j < len(toks) else None


def _es_funcion(toks: list[_Tok], i: int, T: Tablas) -> bool:
    """'sen θ' es una función; 'sin fricción' es la preposición. Se distinguen
    por lo que viene después: una función siempre lleva su argumento."""
    if toks[i].txt.lower() not in T.funciones:
        return False
    v = _vecino(toks, i, 1)
    return v is not None and (v.tipo in ("sim", "var", "pot", "num", "cient", "diez")
                              or v.txt in "([")


def segmentar(texto: str, T: Tablas | None = None) -> list[Segmento]:
    """El texto partido en trozos, cada uno como se escribe y como se dice."""
    T = T or tablas()
    limpio = _aplicar_frases(limpiar_latex(str(texto)), T)
    toks = _tokenizar(limpio)
    segs: list[Segmento] = []
    # Lo que abre y va con lo que viene: "(" (que no se dice) y "¿" (que sí,
    # porque de él depende la entonación de la pregunta).
    pendiente, pendiente_hab, pendiente_ini = "", "", -1

    def agregar(ini: int, fin: int, hablado: str, duda: str = ""):
        nonlocal pendiente, pendiente_hab, pendiente_ini
        arranque = pendiente_ini if pendiente else ini
        pegado = bool(segs) and limpio[:arranque].rstrip() == limpio[:arranque]
        segs.append(Segmento(pendiente + bonito(limpio[ini:fin]).strip(),
                             pendiente_hab + _bien_dichas(hablado.strip(), T), duda, pegado))
        pendiente, pendiente_hab, pendiente_ini = "", "", -1

    def reservar(txt: str, ini: int, se_dice: bool):
        nonlocal pendiente, pendiente_hab, pendiente_ini
        pendiente_ini = ini if not pendiente else pendiente_ini
        pendiente += txt
        if se_dice:
            pendiente_hab += txt

    def pegar(txt: str, ini: int, se_dice: bool = True):
        """Puntuación: va con el trozo anterior (no abre uno nuevo)."""
        if not segs:
            reservar(txt, ini, se_dice)
            return
        segs[-1].escrito += txt
        if se_dice:
            segs[-1].hablado += txt

    i = 0
    while i < len(toks):
        t = toks[i]
        if t.tipo == "esp":
            i += 1
            continue

        if t.tipo in ("num", "cient", "expo", "diez"):
            if t.tipo == "num":
                hablado, valor = None, t.txt.replace(".", ",")
            elif t.tipo == "diez":
                hablado, valor = _diez_a_la(t.txt, T), None
            else:
                hablado, valor = _cientifico(t.txt, T), None
            j = i + 1 + (1 if i + 1 < len(toks) and toks[i + 1].tipo == "esp" else 0)
            unidad = _buscar_unidad(toks, j, T, tras_numero=True)
            duda = ""
            if unidad is None and j < len(toks) and toks[j].tipo in ("pal", "sim") \
                    and len(toks[j].txt) <= 4 and toks[j].txt.lower() not in _TRAS_NUMERO \
                    and toks[j].txt.lower() not in T.palabras:
                duda = f"'{toks[j].txt}' va detrás de un número y no está en 'unidades'"
            if unidad is None:
                agregar(t.ini, t.fin, hablado or numero_en_palabras(valor, T), duda)
                i += 1
                continue
            fin_tok, clave = unidad
            singular = valor is not None and valor.replace(",", ".") == "1"   # "1,0 kg" se lee en plural
            if hablado is None:
                hablado = numero_en_palabras(valor, T, ante_unidad=True)
            agregar(t.ini, toks[fin_tok - 1].fin, f"{hablado} {_unidad(clave, T, singular)}")
            i = fin_tok
            continue

        if t.tipo in ("pal", "sim") or (t.tipo == "otro" and t.txt in ("°", "%")):
            unidad = _buscar_unidad(toks, i, T, tras_numero=False)
            if unidad is not None:
                fin_tok, clave = unidad
                agregar(t.ini, toks[fin_tok - 1].fin, _unidad(clave, T, singular=False))
                i = fin_tok
                continue

        if t.tipo == "var":
            agregar(t.ini, t.fin, _variable(t.txt, T))
        elif t.tipo == "pot":
            base, _, exp = t.txt.partition("^")
            agregar(t.ini, t.fin, f"{_base(base, T)} {_potencia(exp, T)}")
        elif t.tipo == "solto":
            agregar(t.ini, t.fin, _potencia(t.txt, T))
        elif t.tipo == "pal":
            agregar(t.ini, t.fin, _palabra(t.txt, T, funcion=_es_funcion(toks, i, T)))
        elif t.tipo == "sim":
            nombre = _letra(t.txt, T)
            # "y" es la conjunción, no la letra: las de 'letras_que_son_palabras'
            # nunca se deletrean solas (para eso está la tabla 'frases').
            comun = t.txt.lower() in T.letras_que_son_palabras
            agregar(t.ini, t.fin, t.txt if (comun or not nombre) else nombre)
        elif t.tipo == "op":
            hablado = T.operadores.get(t.txt)
            agregar(t.ini, t.fin, hablado if hablado else t.txt)
        elif t.txt in "([":                        # abre y no se dice
            reservar(t.txt, t.ini, se_dice=False)
        elif t.txt in "¿¡":                        # abre y sí se dice (entonación)
            reservar(t.txt, t.ini, se_dice=True)
        elif t.txt in ")]":
            pegar(t.txt, t.ini, se_dice=False)
        else:
            pegar(t.txt, t.ini)
        i += 1
    return _juntar(segs)


def _juntar(segs: list[Segmento]) -> list[Segmento]:
    """Lo que en el guion va sin espacio es una sola palabra del subtítulo."""
    salida: list[Segmento] = []
    for s in segs:
        if s.pegado and salida:
            salida[-1].escrito += s.escrito
            salida[-1].hablado = f"{salida[-1].hablado} {s.hablado}".strip()
            salida[-1].duda = salida[-1].duda or s.duda
            continue
        salida.append(s)
    return salida


def hablar(texto: str, T: Tablas | None = None) -> str:
    """El guion como se dice: lo que se le entrega a edge-tts."""
    dicho = " ".join(s.hablado for s in segmentar(texto, T) if s.hablado)
    dicho = re.sub(r"\s+([,.;:!?])", r"\1", dicho)
    return re.sub(r"\s+", " ", dicho).strip()


def para_subtitulo(texto: str, T: Tablas | None = None) -> str:
    """El guion como se ve: sin LaTeX y con los índices en Unicode."""
    return re.sub(r"\s+([,.;:!?])", r"\1",
                  " ".join(s.escrito for s in segmentar(texto, T) if s.escrito)).strip()


# --------------------------------------------------------------------------
# QA: lo que quedó sin traducir
# --------------------------------------------------------------------------
_SOSPECHOSO = [
    (re.compile(r"\d"), "GRAVE", "quedó un dígito sin convertir a palabras"),
    (re.compile(r"[\\${}]"), "GRAVE", "quedó un resto de LaTeX"),
    (re.compile(r"[_^]"), "GRAVE", "quedó un subíndice o un exponente sin traducir"),
    (re.compile("[" + "".join(_SUB) + "".join(_SUPER) + "]"), "GRAVE",
     "quedó un índice Unicode sin traducir"),
    (re.compile(r"[Α-Ωα-ω]"), "GRAVE", "quedó una letra griega sin nombre (tabla 'griegas')"),
    (re.compile(r"[=≈≠<>≤≥±√·×°%]"), "GRAVE", "quedó un símbolo sin traducir (tabla 'operadores')"),
    (re.compile(r"(?<=\w)/(?=\w)"), "MEDIO", "quedó una barra: ¿es una unidad que falta?"),
]
_LETRA_SOLA = re.compile(rf"^[{_L}{_G}]$")


def pendientes(texto: str, T: Tablas | None = None) -> list[dict]:
    """Lo que ``hablar()`` no supo decir, para agregarlo a pronunciacion.yaml."""
    T = T or tablas()
    fuera = []
    for s in segmentar(texto, T):
        if s.duda:
            fuera.append({"severidad": "MEDIO", "escrito": s.escrito, "hablado": s.hablado,
                          "motivo": s.duda})
        if (_LETRA_SOLA.match(s.escrito) and s.hablado == s.escrito
                and s.escrito.lower() not in T.letras_que_son_palabras):
            fuera.append({"severidad": "MEDIO", "escrito": s.escrito, "hablado": s.hablado,
                          "motivo": "letra suelta que se dice tal cual (tabla 'letras' o "
                                    "'letras_que_son_palabras')"})
            continue
        for patron, severidad, motivo in _SOSPECHOSO:
            m = patron.search(s.hablado)
            if m:
                fuera.append({"severidad": severidad, "escrito": s.escrito, "hablado": s.hablado,
                              "motivo": f"{motivo}: «{m.group(0)}»"})
                break
    return fuera


def revisar(textos, T: Tablas | None = None) -> list[dict]:
    """``pendientes()`` sobre varios textos (los del guion completo)."""
    T = T or tablas()
    fuera, vistos = [], set()
    for i, t in enumerate(textos):
        if not t:
            continue
        for p in pendientes(str(t), T):
            clave = (p["escrito"], p["motivo"])
            if clave in vistos:
                continue
            vistos.add(clave)
            fuera.append({**p, "fase": i})
    return fuera


# --------------------------------------------------------------------------
def _imprimir(textos, etiquetas=None):
    etiquetas = etiquetas or [f"fase {i}" for i in range(len(textos))]
    for etiqueta, t in zip(etiquetas, textos):
        if not t:
            continue
        print(f"\n[{etiqueta}]")
        print(f"  escrito: {t}")
        print(f"  hablado: {hablar(str(t))}")
    problemas = revisar(textos)
    print("\nSin pendientes: todo tiene cómo decirse." if not problemas
          else f"\n{len(problemas)} pendientes para pronunciacion.yaml:")
    for p in problemas:
        print(f"  [{p['severidad']}] fase {p['fase']}  «{p['escrito']}» -> «{p['hablado']}»  {p['motivo']}")
    return 1 if any(p["severidad"] == "GRAVE" for p in problemas) else 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--yaml"]:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from .config import cargar_problema

        p = cargar_problema(argv[1])
        nombres = (["enunciado"] + [f"paso {i}" for i in range(1, len(p.pasos) + 1)]
                   + ["sustitución", "resultado"])
        return _imprimir(p.textos_voz, nombres)
    if not argv:
        print(__doc__)
        return 0
    return _imprimir(argv, [f"texto {i + 1}" for i in range(len(argv))])


if __name__ == "__main__":
    sys.exit(main())
