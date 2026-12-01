"""Plan temporal del video.

Sin narración (reglas de guion validadas en el prototipo):
    Enunciado ............ 12 %
    Pasos simbólicos ..... 60 %   (repartido según el 'peso' de cada paso)
    Sustitución numérica . 15 %
    Resultado ............ 13 %
Si el YAML no fija 'duracion', cada paso dura ~4,5 s (4 pasos -> 30 s).

Con narración "la voz manda": cada fase empieza cuando la voz empieza su frase
(un poco antes, para que título y ecuación estén listos) y el video termina
poco después de la última palabra.
"""
from __future__ import annotations

from dataclasses import dataclass

FRACCIONES = {"enunciado": 0.12, "pasos": 0.60, "sustitucion": 0.15, "resultado": 0.13}
T_PASO_REFERENCIA = 4.5
DURACION_MINIMA = 20.0
ADELANTO_VOZ = 0.35   # s que la fase se adelanta a su frase
COLA_VOZ = 1.8        # s de cierre después de la última palabra


@dataclass
class Plan:
    enunciado: float
    pasos: list[float]
    sustitucion: float
    resultado: float

    @property
    def fases(self) -> list[float]:
        return [self.enunciado, *self.pasos, self.sustitucion, self.resultado]

    @property
    def total(self) -> float:
        return sum(self.fases)

    def inicio(self, i: int) -> float:
        """Instante en que empieza la fase i (0 = enunciado)."""
        return sum(self.fases[:i])

    @property
    def inicio_resultado(self) -> float:
        return self.inicio(len(self.fases) - 1)


def _desde_duraciones(fases: list[float]) -> Plan:
    return Plan(enunciado=fases[0], pasos=fases[1:-2], sustitucion=fases[-2], resultado=fases[-1])


def planificar(pesos: list[float], duracion: float | None = None) -> Plan:
    n = sum(pesos)
    if duracion is None:
        duracion = max(DURACION_MINIMA, T_PASO_REFERENCIA * n / FRACCIONES["pasos"])
    t_pasos = FRACCIONES["pasos"] * duracion
    return Plan(
        enunciado=FRACCIONES["enunciado"] * duracion,
        pasos=[t_pasos * p / n for p in pesos],
        sustitucion=FRACCIONES["sustitucion"] * duracion,
        resultado=FRACCIONES["resultado"] * duracion,
    )


def planificar_con_voz(inicios_frases: list[float], fin_audio: float) -> Plan:
    """Fases alineadas con la narración: `inicios_frases[i]` es cuándo empieza a
    hablarse la fase i dentro del audio continuo."""
    comienzos = [0.0] + [max(t - ADELANTO_VOZ, 0.0) for t in inicios_frases[1:]]
    for i in range(1, len(comienzos)):
        comienzos[i] = max(comienzos[i], comienzos[i - 1] + 0.8)
    fin = max(fin_audio + COLA_VOZ, comienzos[-1] + 3.0)
    return _desde_duraciones([b - a for a, b in zip(comienzos, comienzos[1:] + [fin])])
