"""motor-video-problemas: videos cortos de problemas resueltos (cualquier asignatura) con Manim, a partir de un guion YAML.

Un video es un archivo YAML con el enunciado, los datos, los pasos simbólicos, la
sustitución numérica y el resultado. El motor calcula los resultados, narra el guion
(edge-tts), sincroniza la animación con la voz y renderiza un .mp4 vertical 9:16.
"""
from .config import ErrorConfig, Problema, cargar_problema
from .tiempos import planificar

__version__ = "0.1.0"
__all__ = ["ErrorConfig", "Problema", "cargar_problema", "planificar", "__version__"]
