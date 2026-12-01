"""Paletas y diagramación del formato reel (1080x1920, 9:16).

Los archivos de problema nunca nombran colores: nombran *roles* (``peso``,
``normal``, ``aplicada``...). Cada paleta asigna un color a cada rol, así que
cambiar de estética no obliga a tocar ningún YAML.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# Roles disponibles para vectores, datos y resaltados en las ecuaciones.
ROLES = (
    "aplicada",   # fuerza externa aplicada (F)
    "peso",       # mg
    "normal",     # N
    "friccion",   # f_k, f_s
    "tension",    # T
    "acel",       # aceleración
    "velocidad",  # velocidad
    "dato",       # resaltado genérico de un dato
    "cinetica",   # energía cinética K
    "potencial",  # energía potencial U (gravitatoria o elástica)
    "termica",    # energía disipada por fricción / energía interna ΔU
    "momento",    # momento lineal p
    "calor",      # calor Q
    "trabajo",    # trabajo W
    "onda",       # primera onda (o la única)
    "onda2",      # segunda onda (interferencia, batido)
    "resultante", # superposición / suma
    # Roles generales, para cualquier asignatura (no solo física):
    "entrada",    # lo que entra o se aplica (capital, reactivo, insumo)
    "salida",     # lo que se obtiene (producto, ingreso, rendimiento)
    "perdida",    # lo que se pierde o se descuenta (costo, impuesto, merma)
    "cambio",     # tasas y variaciones (interés, velocidad de reacción, pendiente)
    "incognita",  # lo que se busca (usa el acento del curso)
)

# Si una paleta no define un rol general, usa el de física equivalente.
ALIAS_GENERALES = {"entrada": "aplicada", "salida": "peso", "perdida": "friccion",
                   "cambio": "velocidad", "incognita": "acento"}



# Segoe UI viene con Windows; en macOS y Linux se usa una sans libre muy común.
import sys as _sys  # noqa: E402
FUENTE_POR_DEFECTO = "Segoe UI" if _sys.platform.startswith("win") else "DejaVu Sans"

@dataclass(frozen=True)
class Estilo:
    nombre: str
    fondo: str
    grilla: str
    texto: str
    texto_suave: str
    primario: str        # títulos, indicador de progreso
    acento: str          # caja de resultado, incógnita
    superficie: str      # piso, mesa, plano inclinado
    cuerpo: str          # relleno de bloques
    cuerpo_borde: str
    panel: str           # fondo de chips
    roles: dict = field(default_factory=dict)
    fuente: str = FUENTE_POR_DEFECTO

    def color(self, rol: str) -> str:
        if rol in self.roles:
            return self.roles[rol]
        if hasattr(self, rol):
            return getattr(self, rol)
        if rol in ALIAS_GENERALES:
            return self.color(ALIAS_GENERALES[rol])
        raise KeyError(f"Rol de color desconocido: '{rol}'. Disponibles: {', '.join(ROLES)}")


PROTOTIPO = Estilo(
    nombre="prototipo",
    fondo="#0e1117",
    grilla="#171d28",
    texto="#e8ecf2",
    texto_suave="#8a93a6",
    primario="#4aa8ff",
    acento="#ffd23f",
    superficie="#8a93a6",
    cuerpo="#1f2a3a",
    cuerpo_borde="#9fb3cf",
    panel="#161c27",
    roles={
        "aplicada": "#ffd23f",
        "peso": "#ff5a5a",
        "normal": "#4aa8ff",
        "friccion": "#ff9f43",
        "tension": "#c792ff",
        "acel": "#5cff9d",
        "velocidad": "#b8c4d6",
        "dato": "#ffd23f",
        "cinetica": "#4fe3a1",
        "potencial": "#6b8cff",
        "termica": "#ff9f43",
        "momento": "#ffd23f",
        "calor": "#ff7a45",
        "trabajo": "#6b8cff",
        "onda": "#4aa8ff",
        "onda2": "#ff9f43",
        "resultante": "#ffd23f",
    },
)

# Variante clásica: fondo azul petróleo oscurecido para que los
# acentos (#00AFD8, #E31C23, #00A651, #FF9500) mantengan contraste en pantalla.
CLASICO = Estilo(
    nombre="clasico",
    fondo="#0b2330",
    grilla="#10303f",
    texto="#f2f6f8",
    texto_suave="#8fb0bf",
    primario="#00AFD8",
    acento="#00AFD8",
    superficie="#8fb0bf",
    cuerpo="#12384A",
    cuerpo_borde="#7fd6ea",
    panel="#12384A",
    roles={
        "aplicada": "#FF9500",
        "peso": "#FF4A52",     # rojo aclarado para contraste en pantalla
        "normal": "#00AFD8",
        "friccion": "#F5D547",
        "tension": "#C792FF",
        "acel": "#00A651",
        "velocidad": "#a9c1cd",
        "dato": "#FF9500",
        # energía, momento, termodinámica y ondas (videos 11-36)
        "cinetica": "#3DDC97",
        "potencial": "#5B8CFF",
        "termica": "#F5D547",
        "momento": "#FF9500",
        "calor": "#FF7A45",
        "trabajo": "#5B8CFF",
        "onda": "#00AFD8",
        "onda2": "#FF9500",
        "resultante": "#F5D547",
    },
)

ESTILOS = {e.nombre: e for e in (PROTOTIPO, CLASICO)}


@dataclass(frozen=True)
class Zona:
    """Rectángulo de pantalla en unidades de Manim."""
    cx: float
    cy: float
    ancho: float
    alto: float

    @property
    def centro(self):
        return np.array([self.cx, self.cy, 0.0])

    @property
    def izq(self):
        return self.cx - self.ancho / 2

    @property
    def der(self):
        return self.cx + self.ancho / 2

    @property
    def arriba(self):
        return self.cy + self.alto / 2

    @property
    def abajo(self):
        return self.cy - self.alto / 2


@dataclass(frozen=True)
class ZonaSegura:
    """Rectángulo libre de la interfaz de la app, en unidades de Manim.

    En vertical, TikTok, Instagram Reels y YouTube Shorts superponen sus propios
    controles sobre el video: una columna de botones a la derecha (me gusta,
    seguir, comentar, compartir), una franja inferior con el caption y el acceso
    a comentarios, y una franja superior con el buscador y las pestañas. Nada
    que haga falta para entender el problema puede quedar ahí.

    Presupuesto del formato 9:16 (1080 x 1920 px, 120 px por unidad):

        columna derecha   120 px (11,1 %)  ->  x <= +3.5
        franja inferior   420 px (21,9 %)  ->  y >= -4.5
        franja superior   220 px (11,5 %)  ->  y <= +6.167
        margen izquierdo   40 px           ->  x >= -4.167

    Los 420 px de abajo se verificaron fotograma a fotograma en videos publicados.
    La columna derecha reserva 120 px: medido en un teléfono, los íconos (me gusta,
    comentar, compartir) pueden rozar un borde de la composición, pero no tapan
    contenido.

    La zona resultante mide 7,667 x 10,667 unidades y está centrada en
    (-0.333, +0.833): la composición sigue corrida a la izquierda, menos que antes.
    """
    x_min: float
    x_max: float
    y_min: float
    y_max: float

    @property
    def cx(self) -> float:
        return (self.x_min + self.x_max) / 2

    @property
    def cy(self) -> float:
        return (self.y_min + self.y_max) / 2

    @property
    def ancho(self) -> float:
        return self.x_max - self.x_min

    @property
    def alto(self) -> float:
        return self.y_max - self.y_min

    def contiene(self, x_izq: float, x_der: float, y_abajo: float, y_arriba: float) -> bool:
        return (x_izq >= self.x_min and x_der <= self.x_max
                and y_abajo >= self.y_min and y_arriba <= self.y_max)


@dataclass(frozen=True)
class Firma:
    """La marca de agua fija, dibujada por el motor en el render original.

    Antes se estampaba después con ffmpeg (``firmar.sh``), lo que obligaba a
    recodificar el video entero y a guardar una copia sin firmar. Ahora viaja en
    la escena: mismo texto, mismo tamaño y misma posición, sin segunda pasada.

    En vertical va en la esquina inferior izquierda, *dentro* de la franja que
    tapa la interfaz pero por encima del caption (378 px desde el borde
    inferior). Si el QA detecta que la app la tapa, ``FISICA_REELS_FIRMA_DY``
    la sube sin sacarla de la esquina; el tope es el piso de la zona segura.
    """
    texto: str = ""          # vacío = sin firma (se fija con firma: en el YAML o --firma)
    x: float = -4.0          # 60 px desde el borde izquierdo
    y: float = -4.85         # 378 px desde el borde inferior
    tam: float = 30
    opacidad: float = 0.55
    anclaje: str = "izq"     # "izq" (corto 9:16) | "der" (largo 16:9)
    y_tope: float = -4.5     # hasta dónde puede subir el ajuste del QA


@dataclass(frozen=True)
class Layout:
    """Diagramación vertical. Marco de 9 x 16 unidades (y de +8 a -8).

    Todo lo que el espectador necesita leer vive dentro de ``segura`` (ver
    ``ZonaSegura``). La única excepción deliberada es la firma, que va en la
    franja inferior a propósito.
    """
    ancho: float = 9.0
    alto: float = 16.0
    y_tema: float = 5.85
    y_titulo: float = 5.30
    y_puntos: float = 4.62
    y_chips: float = 3.95
    zona_sistema: Zona = Zona(-0.333, 1.35, 7.5, 4.35)   # x de -4.083 a 3.417, y de -0.825 a 3.525
    y_titulo_paso: float = -1.40
    y_ec_actual: float = -2.60
    ancho_max_ec: float = 7.2
    alto_max_ec: float = 1.15
    y_resultado: float = -2.40
    y_subtitulos: float = -3.80    # dos líneas bajan hasta -4.35, sobre el piso de -4.5
    segura: ZonaSegura = ZonaSegura(x_min=-4.167, x_max=3.5, y_min=-4.5, y_max=6.167)
    firma: Firma = Firma()

    @property
    def cx(self) -> float:
        """Eje de composición: el centro de la zona segura, no el del cuadro."""
        return self.segura.cx


LAYOUT = Layout()
