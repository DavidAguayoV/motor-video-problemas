"""Tiempos de la narración a partir del .srt palabra a palabra (edge-tts SubMaker).

    palabras = leer_srt("narracion.srt")                  # [Palabra(texto, inicio, fin)]
    marcas = generar_timestamps("narracion.srt", frases)  # [Marca(frase, inicio, fin)]
    t = instante_de(palabras, "aceleración", despues_de=marcas[1].inicio)

Las frases del guion se alinean con las palabras del .srt con difflib, así que
se toleran pequeñas diferencias entre el texto escrito y lo que informa el
servicio de voz (signos, mayúsculas, tildes, "¿Cuál" vs "Cuál").

También se puede usar desde la terminal:
    python -m motor.timestamps narracion.srt
"""
from __future__ import annotations

import difflib
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

_TIEMPO = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)")
_TOKEN = re.compile(r"\d+(?:,\d+)?|[a-z]+")


@dataclass
class Palabra:
    texto: str
    inicio: float
    fin: float
    peso: int = 1        # cuántas palabras dice la voz de este trozo escrito


@dataclass
class Marca:
    frase: str
    inicio: float
    fin: float


def _segundos(s: str) -> float:
    h, m, seg, ms = _TIEMPO.search(s).groups()
    return int(h) * 3600 + int(m) * 60 + int(seg) + int(ms) / 10 ** len(ms)


def _tokens(texto: str) -> list[str]:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", texto.lower())
                         if not unicodedata.combining(c))
    return _TOKEN.findall(sin_tildes)


def leer_srt(ruta) -> list[Palabra]:
    palabras = []
    for bloque in re.split(r"\n\s*\n", Path(ruta).read_text(encoding="utf-8").strip()):
        lineas = [l for l in bloque.splitlines() if l.strip()]
        if len(lineas) < 3 or "-->" not in lineas[1]:
            continue
        ini, fin = lineas[1].split("-->")
        palabras.append(Palabra(" ".join(lineas[2:]).strip(), _segundos(ini), _segundos(fin)))
    return palabras


def dividir_en_frases(guion: str) -> list[str]:
    """Separa un guion en oraciones (., ?, !)."""
    return [f.strip() for f in re.split(r"(?<=[.?!])\s+", guion.strip()) if f.strip()]


def _ubicar(srt, trozos: list[str]) -> tuple[list[tuple[float, float]], list[list[int]]]:
    """Para cada trozo del guion, qué tokens del audio le corresponden."""
    # Tokens del audio, cada uno con su intervalo (si una línea del .srt trae
    # varios tokens, su intervalo se reparte).
    toks_audio, tiempos = [], []
    for p in leer_srt(srt):
        ts = _tokens(p.texto)
        for k, t in enumerate(ts):
            paso = (p.fin - p.inicio) / len(ts)
            toks_audio.append(t)
            tiempos.append((p.inicio + k * paso, p.inicio + (k + 1) * paso))
    toks_guion, trozo_de = [], []
    for i, f in enumerate(trozos):
        for t in _tokens(f):
            toks_guion.append(t)
            trozo_de.append(i)

    mapa = {}
    for b in difflib.SequenceMatcher(None, toks_guion, toks_audio, autojunk=False).get_matching_blocks():
        for k in range(b.size):
            mapa[b.a + k] = b.b + k
    indices = [[] for _ in trozos]
    for j, i in enumerate(trozo_de):
        if j in mapa:
            indices[i].append(mapa[j])
    return tiempos, indices


def generar_timestamps(srt, frases: list[str] | str) -> list[Marca]:
    """Inicio y fin (s) de cada frase del guion dentro del audio narrado.

    `frases` puede ser la lista de frases/pasos o el guion completo (se divide
    en oraciones).
    """
    if isinstance(frases, str):
        frases = dividir_en_frases(frases)
    tiempos, indices = _ubicar(srt, frases)
    marcas = []
    for i, (f, idx) in enumerate(zip(frases, indices)):
        if not idx:
            raise ValueError(f"No encontré la frase {i + 1} en la narración: {f!r}")
        marcas.append(Marca(f, tiempos[min(idx)][0], tiempos[max(idx)][1]))
    return marcas


def alinear(srt, hablados: list[str], escritos: list[str]) -> list[Palabra]:
    """Los trozos del guion *como se escriben*, con los tiempos del audio.

    `hablados[i]` es lo que la voz dice de `escritos[i]`. Sirve para que los
    subtítulos muestren "9,8 m/s²" en el instante en que la voz dice "nueve
    coma ocho metros por segundo al cuadrado".

    A diferencia de `generar_timestamps()`, un trozo que no calza (un signo
    solo, una palabra que el servicio de voz se comió) no es un error: se le da
    el instante del trozo anterior.
    """
    tiempos, indices = _ubicar(srt, hablados)
    fin_previo = tiempos[0][0] if tiempos else 0.0
    palabras = []
    for escrito, hablado, idx in zip(escritos, hablados, indices):
        if idx:
            ini, fin = tiempos[min(idx)][0], tiempos[max(idx)][1]
            fin_previo = fin
        else:
            ini = fin = fin_previo
        palabras.append(Palabra(escrito, ini, fin, max(len(hablado.split()), 1)))
    return palabras


def instante_de(palabras: list[Palabra], palabra: str, despues_de: float = 0.0,
                antes_de: float = float("inf")) -> float:
    """Instante en que se dice `palabra` por primera vez entre `despues_de` y `antes_de`.

    Una línea del .srt puede traer varias palabras ("2,5 kilogramos"): basta
    con que la buscada esté contenida en ella.
    """
    buscada = _tokens(palabra)
    for p in palabras:
        if p.inicio < despues_de - 1e-6:
            continue
        if p.inicio >= antes_de:
            break
        ts = _tokens(p.texto)
        if any(ts[k:k + len(buscada)] == buscada for k in range(len(ts) - len(buscada) + 1)):
            return p.inicio
    raise ValueError(f"La palabra {palabra!r} no aparece en la narración entre "
                     f"{despues_de:.2f} s y {antes_de:.2f} s")


if __name__ == "__main__":
    ruta = sys.argv[1]
    for m in generar_timestamps(ruta, " ".join(p.texto for p in leer_srt(ruta))):
        print(f"{m.inicio:6.2f} – {m.fin:6.2f} s  {m.frase}")
