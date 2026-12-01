"""Renderiza videos cortos de problemas resueltos de cualquier asignatura (9:16) a partir de guiones YAML.

Ejemplos:
    motor-video-problemas ejemplos/01_bloque_horizontal.yaml
    motor-video-problemas ejemplos/01_bloque_horizontal.yaml --calidad borrador
    motor-video-problemas ejemplos/                       # todos los .yaml de la carpeta
    motor-video-problemas guion.yaml --validar            # revisa el guion sin renderizar
    motor-video-problemas guion.yaml --color rojo --firma "@micuenta"
    motor-video-problemas guion.yaml --sin-voz            # video mudo, sin conexión a internet

Salida: <salida>/<id>.mp4 (borradores en <salida>/borrador/) y <id>.resumen.json al lado.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

# La consola de Windows usa cp1252: un rótulo con θ o una tilde en el informe
# hacía reventar el render al redirigir la salida a un archivo.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8", errors="replace")

from .config import ErrorConfig, cargar_problema, formatear_numero  # noqa: E402
from .tiempos import planificar  # noqa: E402
from .voz import VELOCIDAD_POR_DEFECTO, VOZ_POR_DEFECTO, narrar_video  # noqa: E402


def _cache_por_defecto() -> Path:
    """Carpeta de trabajo (fragmentos de Manim, LaTeX y voz), fuera de carpetas
    sincronizadas: Dropbox/OneDrive bloquean los .svg temporales y el render falla."""
    if os.environ.get("MVF_CACHE"):
        return Path(os.environ["MVF_CACHE"])
    if sys.platform.startswith("win"):
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "motor-video-problemas"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "motor-video-problemas"


CALIDADES = {
    "borrador": (540, 960, 30),
    "alta": (1080, 1920, 30),
    "fluida": (1080, 1920, 60),
}


def recolectar(rutas: list[str]) -> list[Path]:
    archivos = []
    for r in map(Path, rutas):
        archivos.extend(sorted(r.glob("*.yaml")) if r.is_dir() else [r])
    return archivos


def resumen(problema) -> str:
    plan = planificar([p.peso for p in problema.pasos], problema.duracion)
    filas = [f"  {problema.id}: {problema.titulo}  ({plan.total:.1f} s sin voz)"]
    nombres = (["enunciado"] + [f"paso {i}" for i in range(1, len(problema.pasos) + 1)]
               + ["sustitución", "resultado"])
    filas += [f"    {n:<12} {d:5.2f} s  ({100 * d / plan.total:4.1f} %)" for n, d in zip(nombres, plan.fases)]
    for m in problema.magnitudes.values():
        tipo = "resultado" if m.incognita else "dato"
        filas.append(f"    {tipo:<9} {m.clave} = {formatear_numero(m.valor, m.cifras).replace('{,}', ',')} {m.unidad}")
    return "\n".join(filas)


def renderizar(problema, estilo, calidad: str, salida: Path, cache: Path, narracion=None,
               subtitulos: bool = True, trabajador: int = 0) -> Path:
    from manim import tempconfig

    from .estilo_v2 import LAYOUT_V2, EscenaProblemaV2

    ancho, alto, fps = CALIDADES[calidad]
    # Cada proceso paralelo usa su propia carpeta de fragmentos y de LaTeX: Manim borra
    # los intermedios de LaTeX tras cada fórmula y dos procesos se los quitarían.
    propio = cache / "trozos" / f"{problema.id}_{calidad}_t{trabajador}"
    media = cache / ("media" if trabajador == 0 else f"media_t{trabajador}")
    opciones = {
        "pixel_width": ancho, "pixel_height": alto, "frame_rate": fps,
        "frame_width": LAYOUT_V2.ancho, "frame_height": LAYOUT_V2.alto,
        "background_color": estilo.fondo,
        "media_dir": str(media),
        "video_dir": str(propio),
        "partial_movie_dir": str(propio / "trozos"),
        "output_file": f"{problema.id}_{calidad}",
        "disable_caching": bool(os.environ.get("MVF_SIN_CACHE")),
        "verbosity": "WARNING",
        "progress_bar": os.environ.get("MVF_PROGRESO", "none"),
    }
    with tempconfig(opciones):
        escena = EscenaProblemaV2(problema, estilo, narracion=narracion, subtitulos=subtitulos)
        escena.render()
        origen = Path(escena.renderer.file_writer.movie_file_path)

    carpeta = salida / ("borrador" if calidad == "borrador" else "")
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{problema.id}.mp4"
    shutil.copy2(origen, destino)
    escribir_resumen(problema, escena, destino, calidad, (ancho, alto, fps), narracion, estilo)
    return destino


def escribir_resumen(problema, escena, destino: Path, calidad: str,
                     whf: tuple[int, int, int], narracion, estilo) -> Path:
    """``<id>.resumen.json`` junto al .mp4: resolución, fases, narración y las líneas
    ``REVISION`` del gestor de rótulos (superposiciones detectadas)."""
    ancho, alto, fps = whf
    datos = {
        "id": problema.id,
        "titulo": problema.titulo,
        "calidad": calidad,
        "resolucion": [ancho, alto],
        "fps": fps,
        "mp4": str(destino),
        "color": getattr(estilo, "curso", ""),
        "duracion_plan_s": round(escena.plan.total, 2),
        "fases_inicio_s": [round(escena.plan.inicio(i), 2) for i in range(len(escena.plan.fases))],
        "fases_dur_s": [round(d, 2) for d in escena.plan.fases],
        "narracion_s": round(narracion.fin, 2) if narracion is not None else None,
        "palabras": sum(len(str(x).split()) for x in problema.textos_voz),
        "conflictos_rotulos": len(getattr(escena, "conflictos", [])),
        "acciones_tarde": len(getattr(escena, "atrasos", [])),
        "revision": list(getattr(escena, "revision", [])),
        "metricas": getattr(escena, "metricas_v2", {}),
    }
    ruta = destino.with_suffix(".resumen.json")
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return ruta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="motor-video-problemas", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rutas", nargs="+", help="archivos .yaml o carpetas")
    ap.add_argument("--calidad", default="alta", choices=list(CALIDADES))
    ap.add_argument("--salida", default="videos", help="carpeta de los .mp4 (por defecto ./videos)")
    ap.add_argument("--validar", action="store_true", help="solo valida el YAML y muestra el plan")
    ap.add_argument("--color", help="tema de color (azul, rojo, ambar, verde, violeta, turquesa, gris, lila)")
    ap.add_argument("--firma", help="marca de agua, p. ej. @micuenta (por defecto, ninguna)")
    ap.add_argument("--extension", action="append", default=[],
                    help="archivo .py con figuras o sistemas propios (se puede repetir)")
    ap.add_argument("--voz", default=VOZ_POR_DEFECTO,
                    help="voz de edge-tts (es-CL-LorenzoNeural, es-CL-CatalinaNeural, es-MX-DaliaNeural…)")
    ap.add_argument("--velocidad", default=VELOCIDAD_POR_DEFECTO, help="velocidad de la voz: +10%%, -5%%…")
    ap.add_argument("--sin-voz", action="store_true", help="ignora los textos 'voz' (video mudo)")
    ap.add_argument("--sin-subtitulos", action="store_true", help="narración sin subtítulos")
    ap.add_argument("--cache", default=None, help="carpeta de trabajo (por defecto, fuera del proyecto)")
    ap.add_argument("--trabajador", type=int, default=0,
                    help="número de proceso si renderizas varios a la vez (cada uno con su LaTeX)")
    args = ap.parse_args(argv)

    cache = Path(args.cache) if args.cache else _cache_por_defecto()
    try:
        from .extensiones import cargar_extension
        for ext in args.extension:
            cargar_extension(ext)
        problemas = [cargar_problema(r) for r in recolectar(args.rutas)]
    except ErrorConfig as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    if not problemas:
        print("ERROR: no encontré guiones .yaml", file=sys.stderr)
        return 1
    for p in problemas:
        print(resumen(p))
    if args.validar:
        return 0

    from . import temas
    from .estilo_v2 import estilo_curso

    fallidos = []
    for p in problemas:
        if args.firma is not None:
            p.firma = args.firma
        try:
            estilo = estilo_curso(temas.curso_elegido(args.color or p.color), etiqueta=p.nivel or None)
            narracion = None
            if not args.sin_voz and any(p.textos_voz):
                narracion = narrar_video(p.textos_voz, cache / "voz", args.voz, args.velocidad, p.ruta.name)
            t0 = time.time()
            destino = renderizar(p, estilo, args.calidad, Path(args.salida), cache, narracion,
                                 subtitulos=not args.sin_subtitulos, trabajador=args.trabajador)
            print(f"OK  {destino}  ({time.time() - t0:.0f} s de render)")
        except (ErrorConfig, ValueError) as err:
            print(f"ERROR: {p.id}: {err}", file=sys.stderr)
            fallidos.append(p.id)
        except Exception:                      # un video roto no detiene el lote
            import traceback
            traceback.print_exc()
            print(f"ERROR: {p.id} falló (ver traza arriba)", file=sys.stderr)
            fallidos.append(p.id)
    if fallidos:
        print(f"FALLARON {len(fallidos)}: {', '.join(fallidos)}", file=sys.stderr)
    return 1 if fallidos else 0


if __name__ == "__main__":
    sys.exit(main())
