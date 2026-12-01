"""Carga y validación de los archivos de problema (YAML).

Este módulo no depende de Manim: se puede usar para validar un problema
(``motor-video-problemas guion.yaml --validar``) sin renderizar nada.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .normalizar_narracion import tablas, unidad_hablada


class ErrorConfig(ValueError):
    pass


# --------------------------------------------------------------------------
# Formato numérico (coma decimal, cifras significativas)
# --------------------------------------------------------------------------

def _partes(valor: float, cifras: int) -> tuple[str, int | None]:
    """(mantisa con punto decimal, exponente o None si va sin notación científica).

    Notación científica cuando el número no puede mostrar sus cifras
    significativas sin ambigüedad (2,08 × 10⁵ en vez de 208000) o es muy
    pequeño (5,00 × 10⁻³ en vez de 0,00500).
    """
    exponente = math.floor(math.log10(abs(valor)))
    if exponente >= cifras or exponente <= -3:
        mantisa = round(valor / 10 ** exponente, cifras - 1)
        if abs(mantisa) >= 10:                      # 9,999 -> 10,0: corre el exponente
            mantisa, exponente = mantisa / 10, exponente + 1
        return f"{mantisa:.{cifras - 1}f}", exponente
    decimales = max(cifras - 1 - exponente, 0)
    return f"{valor:.{decimales}f}", None


def formatear_numero(valor: float, cifras: int) -> str:
    if valor == 0:
        return "0"
    mantisa, exponente = _partes(valor, cifras)
    mantisa = mantisa.replace(".", "{,}")
    return mantisa if exponente is None else rf"{mantisa}\times 10^{{{exponente}}}"


def formatear_unidad(unidad: str) -> str:
    unidad = (unidad or "").strip()
    if not unidad:
        return ""
    if unidad in ("°", "grados", "deg"):
        return r"^{\circ}"
    if unidad == "°C":
        return r"\,^{\circ}\mathrm{C}"
    if unidad == "%":
        return r"\,\mathrm{\%}"
    unidad = unidad.replace("·", r"{\cdot}")     # el · suelto no se imprime en \mathrm (salía «kgm²»)
    return rf"\,\mathrm{{{unidad}}}"


# Unidades leídas en voz alta (narración). La tabla vive en pronunciacion.yaml
# (raíz del proyecto); se expone con el nombre de siempre porque hay código que
# la amplía en caliente.
UNIDADES_VOZ = tablas().unidades

_EXPONENTES_VOZ = {1: "diez", 2: "diez a la dos", 3: "diez a la tres"}


def numero_voz(valor: float, cifras: int) -> str:
    """Como se dice en voz alta: coma decimal, sin ceros finales (12,0 -> 12);
    la notación científica se lee "2,08 por diez a la cinco"."""
    if valor == 0:
        return "0"
    mantisa, exponente = _partes(valor, cifras)
    mantisa = mantisa.replace(".", ",")
    if "," in mantisa:
        mantisa = mantisa.rstrip("0").rstrip(",")
    if exponente is None:
        return mantisa
    potencia = (_EXPONENTES_VOZ.get(exponente) if exponente > 0 else None) or (
        f"diez a la {exponente}" if exponente > 0 else f"diez a la menos {-exponente}")
    return f"{mantisa} por {potencia}"


def _contar_cifras(texto: str) -> int:
    mantisa = texto.lower().lstrip("+-").split("e")[0]
    digitos = mantisa.replace(".", "").lstrip("0")
    return max(len(digitos), 1)


# --------------------------------------------------------------------------
# Magnitudes (datos y resultados)
# --------------------------------------------------------------------------

@dataclass
class Magnitud:
    clave: str
    valor: float
    cifras: int
    unidad: str = ""
    tex: str = ""
    rol: str | None = None
    incognita: bool = False
    # Problemas en letras (2026-11-26): LaTeX que se muestra en lugar del número
    # (ficha y [[x]] en eq/pantalla), p. ej. '\tfrac12 Mg'. El valor numérico
    # sigue sirviendo a la escala del sistema. La voz no lo usa: no poner [[x]] en voz.
    muestra: str = ""

    def valor_tex(self, con_unidad: bool = True, con_color: bool = True) -> str:
        if self.muestra:
            s = self.muestra
            return rf"\col{{{self.rol}}}{{{s}}}" if (con_color and self.rol) else s
        s = formatear_numero(self.valor, self.cifras)
        if con_unidad:
            s += formatear_unidad(self.unidad)
        if con_color and self.rol:
            s = rf"\col{{{self.rol}}}{{{s}}}"
        return s

    def simbolo_tex(self) -> str:
        return rf"\col{{{self.rol}}}{{{self.tex}}}" if self.rol else self.tex

    def valor_voz(self, con_unidad: bool = True) -> str:
        n = numero_voz(self.valor, self.cifras)
        if not con_unidad or not self.unidad:
            return n
        return f"{n} {unidad_hablada(self.unidad, singular=self.valor == 1)}"


def _grados(f):
    return lambda x: f(math.radians(x))


# Funciones disponibles en las expresiones de 'resultados' y del sistema.
# Los ángulos se escriben en grados, como en clase.
FUNCIONES = {
    "sen": _grados(math.sin), "sin": _grados(math.sin),
    "cos": _grados(math.cos), "tan": _grados(math.tan),
    "asen": lambda x: math.degrees(math.asin(x)),
    "acos": lambda x: math.degrees(math.acos(x)),
    "atan": lambda x: math.degrees(math.atan(x)),
    "sqrt": math.sqrt, "raiz": math.sqrt, "pi": math.pi,
    "abs": abs, "min": min, "max": max, "ln": math.log, "log10": math.log10, "exp": math.exp,
}

_MARCADOR = re.compile(r"\[\[\s*([A-Za-z_]\w*)\s*(?::\s*(\w+))?\s*\]\]")


# --------------------------------------------------------------------------
# Estructura del guion
# --------------------------------------------------------------------------

@dataclass
class Accion:
    """Instrucción para el sistema físico, p.ej. ``mover`` o ``{resaltar: [F]}``.

    Con ``al_decir: palabra`` se ejecuta cuando la narración dice esa palabra
    (dentro de la misma fase); si no, al comenzar la fase.
    """
    nombre: str
    args: object = None
    al_decir: str | None = None


@dataclass
class Paso:
    titulo: str
    eq: str
    acciones: list[Accion] = field(default_factory=list)
    peso: float = 1.0
    nota: str | None = None
    voz: str | None = None       # texto narrado durante la fase


@dataclass
class Problema:
    ruta: Path
    id: str
    tema: str
    titulo: str
    enunciado: str
    magnitudes: dict[str, Magnitud]
    chips: list[str]
    sistema: dict
    acciones_enunciado: list[Accion]
    pasos: list[Paso]
    sustitucion: Paso
    resultado: Paso
    duracion: float | None = None
    voz_enunciado: str | None = None
    nivel: str = ""                                        # etiqueta del curso (píldora de arriba)
    caption: str = ""                                      # texto para Instagram/TikTok (formato viejo)
    hashtags: list[str] = field(default_factory=list)
    # Título, descripción y hashtags de la publicación, por formato:
    #   publicacion: {corto: {titulo, descripcion, hashtags}, largo: {...}}
    # El .txt que acompaña al video lo arma `entrega.py` con esto. Antes se
    # escribía a mano, archivo por archivo, sin ningún script que lo generara.
    publicacion: dict = field(default_factory=dict)
    color: object = None        # clave de temas.CURSOS o {fondo, acento}
    firma: str = ""             # marca de agua opcional (p. ej. @micuenta)
    simbolos_voz: dict[str, str] = field(default_factory=dict)   # "ve uno" -> "V₁" en subtítulos

    @property
    def textos_voz(self) -> list[str | None]:
        """Narración de cada fase: enunciado, pasos, sustitución, resultado."""
        return [self.voz_enunciado, *[p.voz for p in self.pasos], self.sustitucion.voz, self.resultado.voz]

    def evaluar(self, expr) -> float:
        """Evalúa una expresión numérica con los datos del problema."""
        if isinstance(expr, (int, float)):
            return float(expr)
        ns = {k: m.valor for k, m in self.magnitudes.items()}
        try:
            return float(eval(str(expr), {"__builtins__": {}}, {**FUNCIONES, **ns}))
        except Exception as e:  # noqa: BLE001 — se reporta con contexto
            raise ErrorConfig(f"{self.ruta.name}: no pude evaluar '{expr}': {e}") from e


CLAVES_RAIZ = {
    "id", "tema", "titulo", "duracion", "enunciado", "datos", "resultados",
    "chips", "sistema", "pasos", "sustitucion", "resultado", "voz_enunciado",
    "nivel", "caption", "hashtags", "simbolos_voz", "publicacion", "color", "firma",
}


def _acciones(crudo, donde: str) -> list[Accion]:
    if crudo is None:
        return []
    if isinstance(crudo, (str, dict)):
        crudo = [crudo]
    salida = []
    for a in crudo:
        if isinstance(a, str):
            salida.append(Accion(a))
            continue
        if isinstance(a, dict):
            a = dict(a)
            palabra = a.pop("al_decir", None)
            if len(a) == 1:
                (nombre, args), = a.items()
                salida.append(Accion(nombre, args, str(palabra) if palabra else None))
                continue
        raise ErrorConfig(f"{donde}: acción inválida {a!r} "
                          f"(usa 'nombre', {{nombre: args}} o {{nombre: args, al_decir: palabra}})")
    return salida


def _eq(crudo, donde: str) -> str:
    if isinstance(crudo, list):
        return r"\begin{gathered}" + r" \\[4pt] ".join(crudo) + r"\end{gathered}"
    if not isinstance(crudo, str) or not crudo.strip():
        raise ErrorConfig(f"{donde}: falta 'eq' (la ecuación en LaTeX)")
    return crudo.strip()


def cargar_problema(ruta: str | Path) -> Problema:
    ruta = Path(ruta)
    try:
        raw = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ErrorConfig(f"{ruta.name}: YAML inválido:\n{e}") from e
    if not isinstance(raw, dict):
        raise ErrorConfig(f"{ruta.name}: el archivo debe ser un diccionario YAML")

    desconocidas = set(raw) - CLAVES_RAIZ
    if desconocidas:
        raise ErrorConfig(f"{ruta.name}: claves desconocidas {sorted(desconocidas)}. "
                          f"Válidas: {sorted(CLAVES_RAIZ)}")
    for clave in ("titulo", "enunciado", "datos", "pasos", "sustitucion", "resultado"):
        if clave not in raw:
            raise ErrorConfig(f"{ruta.name}: falta la clave obligatoria '{clave}'")

    mags: dict[str, Magnitud] = {}
    for clave, d in (raw.get("datos") or {}).items():
        mags[clave] = _leer_dato(ruta, clave, d)

    problema = Problema(
        ruta=ruta, id=str(raw.get("id", ruta.stem)), tema=raw.get("tema", ""),
        titulo=raw["titulo"], enunciado="", magnitudes=mags, chips=[],
        sistema={}, acciones_enunciado=[], pasos=[],
        sustitucion=None, resultado=None, duracion=raw.get("duracion"),
        nivel=str(raw.get("nivel", "")), caption=str(raw.get("caption", "")).strip(),
        hashtags=list(raw.get("hashtags") or []), simbolos_voz=dict(raw.get("simbolos_voz") or {}),
        publicacion=dict(raw.get("publicacion") or {}),
        color=raw.get("color"), firma=str(raw.get("firma") or ""),
    )

    # Resultados: se calculan en orden, pueden usar datos y resultados previos.
    for clave, d in (raw.get("resultados") or {}).items():
        if not isinstance(d, dict) or "expr" not in d:
            raise ErrorConfig(f"{ruta.name}: resultado '{clave}' necesita 'expr'")
        mags[clave] = Magnitud(
            clave=clave, valor=problema.evaluar(d["expr"]), cifras=int(d.get("cifras", 3)),
            unidad=d.get("unidad", ""), tex=d.get("tex", clave), rol=d.get("rol"),
            incognita=d.get("incognita", True), muestra=str(d.get("muestra", "")),
        )

    def expandir(texto: str, donde: str) -> str:
        def reemplazo(m):
            k, modo = m.group(1), m.group(2)
            if k not in mags:
                raise ErrorConfig(f"{ruta.name} ({donde}): [[{k}]] no está en 'datos' ni en 'resultados'")
            mag = mags[k]
            if modo in (None, "u"):
                return mag.valor_tex()
            if modo == "n":
                return mag.valor_tex(con_unidad=False)
            if modo == "s":
                return mag.simbolo_tex()
            raise ErrorConfig(f"{ruta.name} ({donde}): modo '[[{k}:{modo}]]' desconocido (usa :n o :s)")
        return _MARCADOR.sub(reemplazo, texto)

    def expandir_voz(texto: str, donde: str) -> str:
        """[[x]] -> '2,5 kilogramos'; [[x:n]] -> '2,5' (para narrar)."""
        def reemplazo(m):
            k, modo = m.group(1), m.group(2)
            if k not in mags:
                raise ErrorConfig(f"{ruta.name} ({donde}, voz): [[{k}]] no está en 'datos' ni en 'resultados'")
            return mags[k].valor_voz(con_unidad=modo != "n")
        return " ".join(_MARCADOR.sub(reemplazo, str(texto)).split())

    problema.enunciado = expandir(str(raw["enunciado"]).strip(), "enunciado")
    if raw.get("voz_enunciado"):
        problema.voz_enunciado = expandir_voz(raw["voz_enunciado"], "voz_enunciado")

    chips = raw.get("chips")
    if chips is None:
        chips = [k for k in mags if k != "g"]
    for k in chips:
        if k not in mags:
            raise ErrorConfig(f"{ruta.name}: chip '{k}' no está en 'datos' ni en 'resultados'")
    problema.chips = list(chips)

    sistema = raw.get("sistema") or {"tipo": "pizarra"}    # sin sistema: pizarra (cualquier asignatura)
    if not isinstance(sistema, dict) or "tipo" not in sistema:
        raise ErrorConfig(f"{ruta.name}: 'sistema' debe tener al menos 'tipo'")
    problema.acciones_enunciado = _acciones(sistema.pop("enunciado", None), "sistema.enunciado")
    problema.sistema = sistema

    def leer_paso(d, donde, titulo_defecto=""):
        if isinstance(d, str):
            d = {"eq": d}
        if not isinstance(d, dict):
            raise ErrorConfig(f"{ruta.name}: {donde} debe ser un diccionario")
        return Paso(
            titulo=d.get("titulo", titulo_defecto),
            eq=expandir(_eq(d.get("eq"), f"{ruta.name} {donde}"), donde),
            acciones=_acciones(d.get("sistema"), f"{donde}.sistema"),
            peso=float(d.get("peso", 1.0)),
            nota=expandir(d["nota"], donde) if d.get("nota") else None,
            voz=expandir_voz(d["voz"], donde) if d.get("voz") else None,
        )

    if not raw["pasos"]:
        raise ErrorConfig(f"{ruta.name}: 'pasos' no puede estar vacío")
    problema.pasos = [leer_paso(p, f"pasos[{i + 1}]") for i, p in enumerate(raw["pasos"])]
    problema.sustitucion = leer_paso(raw["sustitucion"], "sustitucion", "Reemplazamos los datos")
    problema.resultado = leer_paso(raw["resultado"], "resultado", "Resultado")
    return problema


def _leer_dato(ruta: Path, clave: str, d) -> Magnitud:
    if not isinstance(d, dict):
        d = {"valor": d}
    if "valor" not in d:
        raise ErrorConfig(f"{ruta.name}: dato '{clave}' necesita 'valor'")
    v = d["valor"]
    cifras = d.get("cifras")
    if isinstance(v, str):
        texto = v.strip().replace(",", ".")
        try:
            valor = float(texto)
        except ValueError as e:
            raise ErrorConfig(f"{ruta.name}: valor de '{clave}' no es un número: {v!r}") from e
        cifras = cifras or _contar_cifras(texto)
    elif isinstance(v, (int, float)):
        valor, cifras = float(v), cifras or 3
    else:
        raise ErrorConfig(f"{ruta.name}: valor de '{clave}' no es un número: {v!r}")
    return Magnitud(clave=clave, valor=valor, cifras=int(cifras), unidad=d.get("unidad", ""),
                    tex=d.get("tex", clave), rol=d.get("rol"), incognita=False,
                    muestra=str(d.get("muestra", "")))
