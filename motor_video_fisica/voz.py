"""Narración automática con edge-tts: un audio continuo por video + el instante de cada palabra.

Flujo:
    textos 'voz' del YAML -> hablar()  -> generar_voz() -> .mp3 + .srt palabra a palabra
                          -> generar_timestamps() -> inicio de cada fase
                          -> alinear() -> los trozos escritos con su instante
La escena usa esos instantes para sincronizar ecuaciones, acciones (al_decir)
y subtítulos.

Normalización: el guion se escribe con notación física normal (v_0, μ_k,
9,8 m/s²) y `motor.normalizar_narracion.hablar()` lo convierte a español
hablado antes de sintetizar; edge-tts no acepta SSML propio, así que esta es la
única forma de controlar la pronunciación. **Todo** texto pasa por ahí.

Los subtítulos NO usan el texto normalizado: `Narracion.palabras` trae la forma
escrita ("9,8 m/s²") con los tiempos del audio hablado ("nueve coma ocho metros
por segundo al cuadrado").

Las tablas de pronunciación están en `pronunciacion.yaml`, en la raíz.
"""
from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass
from pathlib import Path

from .config import ErrorConfig
from .normalizar_narracion import Segmento, hablar, segmentar, tablas
from .timestamps import Marca, Palabra, alinear, generar_timestamps

VOZ_POR_DEFECTO = "es-CL-LorenzoNeural"
VELOCIDAD_POR_DEFECTO = "+10%"

# Palabra escrita -> cómo escribirla para que la voz la diga bien
# ("newtons" -> "niutons"). Es la tabla 'palabras' de pronunciacion.yaml: se
# deja aquí con el nombre de siempre porque hay código que la amplía en
# caliente.
PRONUNCIACION = tablas().palabras


def para_pronunciar(texto: str) -> str:
    """El texto como se dice (alias histórico de `hablar()`)."""
    return hablar(texto)


async def generar_voz(texto: str, mp3: Path, srt: Path, voz: str = VOZ_POR_DEFECTO,
                      velocidad: str = VELOCIDAD_POR_DEFECTO) -> tuple[Path, Path]:
    """Narra `texto` en un solo audio continuo (.mp3) y guarda en `srt` el
    instante de cada palabra (una línea del .srt por palabra).

    edge-tts 7 solo informa oraciones completas por defecto: se pide
    boundary="WordBoundary" para tener tiempos palabra a palabra.
    """
    import edge_tts

    mp3, srt = Path(mp3), Path(srt)
    mp3.parent.mkdir(parents=True, exist_ok=True)
    comunicar = edge_tts.Communicate(texto, voz, rate=velocidad, boundary="WordBoundary")
    subtitulos = edge_tts.SubMaker()
    with open(mp3, "wb") as f:
        async for trozo in comunicar.stream():
            if trozo["type"] == "audio":
                f.write(trozo["data"])
            elif trozo["type"] == "WordBoundary":
                subtitulos.feed(trozo)
    srt.write_text(subtitulos.get_srt(), encoding="utf-8")
    return mp3, srt


@dataclass
class Narracion:
    mp3: Path
    srt: Path
    palabras: list[Palabra]   # forma escrita (para subtítulos y 'al_decir')
    marcas: list[Marca]       # inicio y fin de cada fase dentro del audio

    @property
    def fin(self) -> float:
        return self.palabras[-1].fin


def _trozos(texto: str) -> list[Segmento]:
    """Los trozos de una fase, sin los que no se dicen (un paréntesis suelto)."""
    segs = segmentar(texto)
    utiles: list[Segmento] = []
    for s in segs:
        if s.hablado.strip(" .,;:¿?¡!()[]"):
            utiles.append(s)
        elif utiles:                       # signo sin sonido: va con el trozo anterior
            utiles[-1].escrito += s.escrito
    return utiles


def narrar_video(textos: list[str | None], carpeta: Path, voz: str = VOZ_POR_DEFECTO,
                 velocidad: str = VELOCIDAD_POR_DEFECTO, nombre: str = "") -> Narracion:
    """Una narración continua para todas las fases (con caché por texto y voz)."""
    faltan = [i for i, t in enumerate(textos) if not t]
    if faltan:
        raise ErrorConfig(f"{nombre}: para narrar, todas las fases necesitan 'voz' "
                          f"(faltan las fases {faltan}; 0 = enunciado)")
    trozos = [_trozos(str(t)) for t in textos]
    hablados = [" ".join(s.hablado for s in ts) for ts in trozos]
    guion = " ".join(hablados)
    clave = hashlib.sha1(f"{voz}|{velocidad}|{guion}".encode()).hexdigest()[:16]
    carpeta = Path(carpeta)
    mp3, srt = carpeta / f"{clave}.mp3", carpeta / f"{clave}.srt"
    if not (mp3.exists() and srt.exists()):
        asyncio.run(generar_voz(guion, mp3, srt, voz, velocidad))
    marcas = generar_timestamps(srt, hablados)
    planos = [s for ts in trozos for s in ts]
    return Narracion(
        mp3=mp3, srt=srt,
        palabras=alinear(srt, [s.hablado for s in planos], [s.escrito for s in planos]),
        marcas=[Marca(textos[i], m.inicio, m.fin) for i, m in enumerate(marcas)],
    )
