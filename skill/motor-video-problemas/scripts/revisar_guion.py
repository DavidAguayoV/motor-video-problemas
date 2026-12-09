"""Revisa un guion de motor-video-problemas contra las reglas del skill, sin renderizar.

    python revisar_guion.py guion.yaml [otro.yaml ...]

Mide lo que se puede medir en el texto: palabras de voz, números en los pasos,
título-pregunta, LaTeX en la voz, fichas, acciones cuya palabra no está en la voz.
No reemplaza a `motor-video-problemas guion.yaml --validar` (que calcula los
resultados y revisa la sintaxis): se corren los dos.

Salida: una línea por hallazgo, GRAVE (corregir antes de renderizar) o AVISO
(revisar). Código de salida 1 si hay algo GRAVE.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

PALABRAS_MIN, PALABRAS_MAX, PALABRAS_TOPE = 100, 165, 190
NUMERO = re.compile(r"(?<![\w\\\[{_^])\d+(?:[.,]\d+)?")      # un número suelto, no un subíndice
CLAVE = re.compile(r"\[\[[^\]]+\]\]")


def _sin_claves(texto: str) -> str:
    return CLAVE.sub(" ", texto or "")


def _palabras(texto) -> int:
    return len(_sin_claves(str(texto or "")).split()) + len(CLAVE.findall(str(texto or "")))


def _acciones(lista):
    if lista is None:
        return []
    if isinstance(lista, (str, dict)):
        lista = [lista]
    return [a for a in lista if isinstance(a, dict)]


def revisar(ruta: Path) -> list[tuple[str, str]]:
    g: list[tuple[str, str]] = []
    try:
        d = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        return [("GRAVE", f"YAML inválido: {e}")]
    if not isinstance(d, dict):
        return [("GRAVE", "el archivo no es un diccionario YAML")]

    # --- título: una pregunta, una línea
    titulo = str(d.get("titulo", "")).strip()
    if not titulo:
        g.append(("GRAVE", "falta 'titulo' (la pregunta-gancho)"))
    elif not titulo.endswith("?"):
        g.append(("AVISO", f"el título no es una pregunta: «{titulo}»"))
    if len(titulo) > 40:
        g.append(("AVISO", f"título largo ({len(titulo)} caracteres): el gancho se lee en una línea"))

    # --- voz: cuántas palabras, sin LaTeX, abre con la pregunta
    pasos = d.get("pasos") or []
    sus = d.get("sustitucion") or {}
    res = d.get("resultado") or {}
    voces = [("voz_enunciado", d.get("voz_enunciado"))]
    voces += [(f"paso {i}", (p or {}).get("voz")) for i, p in enumerate(pasos, 1)]
    voces += [("sustitucion", sus.get("voz")), ("resultado", res.get("voz"))]
    total = sum(_palabras(v) for _, v in voces)
    if total > PALABRAS_TOPE:
        g.append(("GRAVE", f"{total} palabras de voz: el video pasará de 55 s (objetivo ~150)"))
    elif total > PALABRAS_MAX or total < PALABRAS_MIN:
        g.append(("AVISO", f"{total} palabras de voz (objetivo {PALABRAS_MIN}–{PALABRAS_MAX}, ~150)"))
    for donde, v in voces:
        if v is None:
            if donde != "sustitucion":
                g.append(("AVISO", f"{donde}: sin voz"))
            continue
        limpio = _sin_claves(str(v))
        if re.search(r"[$\\^_{}]", limpio):
            g.append(("GRAVE", f"{donde}: la voz tiene LaTeX o símbolos; escribirla como se pronuncia"))
        if NUMERO.search(limpio):
            g.append(("AVISO", f"{donde}: un número escrito en la voz; usar [[clave]] o escribirlo con palabras"))
    ve = str(d.get("voz_enunciado") or "")
    if titulo and ve and titulo.rstrip("?").strip("¿ ").lower()[:15] not in ve.lower():
        g.append(("AVISO", "la voz del enunciado no abre con la pregunta del título (gancho en 4 s)"))

    # --- números solo en la sustitución
    # (un 1 o un 2 estructural, como en 1 + r o 2 H2, está bien; el valor de un dato, no)
    valores = set()
    for v in (d.get("datos") or {}).values():
        if isinstance(v, dict) and v.get("valor") is not None:
            t = str(v["valor"]).strip()
            if "," in t or "." in t or len(t.lstrip("0")) >= 2:
                valores |= {t, t.replace(",", "."), t.replace(",", "{,}")}
    for i, p in enumerate(pasos, 1):
        eq_crudo = str((p or {}).get("eq", ""))
        en_eq = [v for v in valores if re.search(r"(?<![\d.,])" + re.escape(v) + r"(?!\d)", eq_crudo)]
        if CLAVE.search(eq_crudo) or en_eq:
            g.append(("AVISO", f"paso {i}: la ecuación tiene el valor de un dato; los números van solo en 'sustitucion'"))
        if not (p or {}).get("eq"):
            g.append(("GRAVE", f"paso {i}: falta 'eq'"))
    if not pasos:
        g.append(("GRAVE", "'pasos' está vacío"))
    if len(pasos) > 6:
        g.append(("AVISO", f"{len(pasos)} pasos: para un corto, 3 a 5"))

    # --- resultados calculados y fichas
    datos = d.get("datos") or {}
    resultados = d.get("resultados") or {}
    for k, r in resultados.items():
        if not isinstance(r, dict) or "expr" not in r:
            g.append(("GRAVE", f"resultado '{k}' sin 'expr': los resultados se calculan, no se escriben"))
    incognitas = [k for k, r in resultados.items() if isinstance(r, dict) and r.get("incognita", True)]
    chips = d.get("chips") or []
    if len(chips) > 8:
        g.append(("GRAVE", f"{len(chips)} fichas en 'chips' (máximo 8)"))
    for k in chips:
        if k not in datos and k not in resultados:
            g.append(("GRAVE", f"ficha '{k}' no está en 'datos' ni en 'resultados'"))
    if chips:
        for k in incognitas:
            if k not in chips:
                g.append(("AVISO", f"la incógnita '{k}' no está en 'chips'"))
        for k in datos:
            if k not in chips:
                g.append(("AVISO", f"el dato '{k}' no está en 'chips' (todas las fichas: datos + incógnita)"))
    for k, v in datos.items():
        if isinstance(v, dict) and not isinstance(v.get("valor"), str):
            g.append(("AVISO", f"dato '{k}': 'valor' sin comillas; con comillas («\"2,50\"») se conservan las cifras significativas"))

    # --- acciones: la palabra de al_decir tiene que estar en la voz de ese paso
    for i, p in enumerate(pasos, 1):
        voz = str((p or {}).get("voz") or "").lower()
        for a in _acciones((p or {}).get("sistema")):
            palabra = a.get("al_decir")
            if palabra and str(palabra).lower() not in voz:
                g.append(("GRAVE", f"paso {i}: al_decir «{palabra}» no aparece en la voz del paso"))
    sis = d.get("sistema") or {}
    if isinstance(sis, dict):
        ve_l = ve.lower()
        for a in _acciones(sis.get("enunciado")):
            palabra = a.get("al_decir")
            if palabra and str(palabra).lower() not in ve_l:
                g.append(("GRAVE", f"sistema.enunciado: al_decir «{palabra}» no aparece en voz_enunciado"))

    # --- resultado: que diga qué significa
    if _palabras(res.get("voz")) < 10:
        g.append(("AVISO", "la voz del resultado solo da el número: decir qué significa (comparación, caso límite)"))
    return g


def main(argv=None) -> int:
    rutas = [Path(a) for a in (argv if argv is not None else sys.argv[1:])]
    if not rutas:
        print(__doc__)
        return 2
    grave = False
    for ruta in rutas:
        hallazgos = revisar(ruta)
        print(f"== {ruta.name}: " + ("sin observaciones" if not hallazgos else f"{len(hallazgos)} observaciones"))
        for nivel, msg in hallazgos:
            print(f"  {nivel:5}  {msg}")
            grave |= nivel == "GRAVE"
    return 1 if grave else 0


if __name__ == "__main__":
    sys.exit(main())
