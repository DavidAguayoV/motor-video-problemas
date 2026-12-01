r"""Estilo v2 — look moderno para cortos (9:16) y largos (16:9).

Se monta sobre ``estilos.py``, ``componentes.py`` y ``escena.py`` sin cambiarlos.
Este módulo trae

* ``ESTILO_V2``: paleta reducida (1 acento + 4 familias semánticas), fondo con
  degradé y tipografía sans (texto: Segoe UI Variable Display; fórmulas: LaTeX
  con ``newtxsf``, la versión sans de las matemáticas);
* ``layout_v2(problema)``: la diagramación 9:16 nueva (15 % arriba y 25 % abajo
  libres; franja de datos · escena · álgebra);
* las piezas nuevas (fichas de datos que se iluminan, barra de progreso,
  pila de ecuaciones de una previa, caja de resultado con brillo, subtítulos
  con la palabra activa en una píldora, cierre con la firma);
* ``EscenaProblemaV2``: subclase de la escena base que
  **reusan toda su sincronía** (plan con voz, ``al_decir``, informe de rótulos) y
  solo cambian las piezas visuales mientras dura ``construct``.

Se renderiza con la línea de comandos ``motor-video-problemas``.

Costos de render (medidos en la demo, ver la guía): la escena base redibuja
todo en cada cuadro (el reloj del sistema tiene updater y va primero), así que
cada pieza v2 se pensó chica: fondo de 4 formas, una barra, una píldora y el
halo del resultado.
"""
from __future__ import annotations

import contextlib
import math
import re
from dataclasses import dataclass, replace

import numpy as np
import yaml
from manim import (BOLD, DOWN, LEFT, RIGHT, UP, AnimationGroup, Circle, Dot, Ellipse, FadeIn,
                   FadeOut, LaggedStart, Line, MathTex, Rectangle, RoundedRectangle, Text,
                   Transform, VGroup, VMobject, smooth)

from . import componentes as C
from . import temas as T
from .estilos import FUENTE_POR_DEFECTO, Estilo, Firma, Layout, Zona, ZonaSegura

# ---------------------------------------------------------------------------
# Paleta
# ---------------------------------------------------------------------------
# Un solo acento (ámbar) para lo que el ojo tiene que encontrar: la incógnita,
# el resultado, la palabra que se está diciendo, el paso actual. Las variables
# físicas van en cuatro familias semánticas, no en un color por rol:
#
#   campo       coral     peso, potencial gravitatoria, segunda onda
#   contacto    celeste   normal, tensión, fuerza aplicada, momento, onda
#   disipación  lavanda   fricción, energía térmica, calor, trabajo
#   movimiento  menta     aceleración, velocidad, energía cinética
#
# Todos pasan 4,5:1 de contraste contra el fondo (WCAG AA para texto).
ACENTO = "#FFC53D"
CAMPO = "#FF6B6B"
CONTACTO = "#4FC3F7"
DISIPACION = "#B79CFF"
MOVIMIENTO = "#3DDC97"
NEUTRO = "#B8C7DA"          # datos sin rol (masas, longitudes): mismo gris en la ficha y en la escena

FONDO_BAJO = "#0A1320"      # el degradé va de abajo (más oscuro) ...
FONDO_ALTO = "#14263F"      # ... hacia arriba
HALO = "#1E3A5F"            # resplandor detrás de la escena

ESTILO_V2 = Estilo(
    nombre="v2",
    fondo=FONDO_BAJO,
    grilla="#18304D",
    texto="#F4F7FB",
    texto_suave="#8FA3BF",
    primario="#8FB4E0",       # cromo de la interfaz (tema, números de paso): no compite con el acento
    acento=ACENTO,
    superficie="#8FA3BF",
    cuerpo="#1C3352",
    cuerpo_borde="#8CB8E8",
    panel="#15263D",
    roles={
        "peso": CAMPO, "potencial": CAMPO, "onda2": CAMPO,
        "normal": CONTACTO, "tension": CONTACTO, "aplicada": CONTACTO,
        "momento": CONTACTO, "onda": CONTACTO,
        "friccion": DISIPACION, "termica": DISIPACION, "calor": DISIPACION, "trabajo": DISIPACION,
        "acel": MOVIMIENTO, "velocidad": MOVIMIENTO, "cinetica": MOVIMIENTO,
        "dato": NEUTRO,
        "resultante": ACENTO,
        "entrada": CONTACTO, "salida": CAMPO, "perdida": DISIPACION, "cambio": MOVIMIENTO,
        "incognita": ACENTO,
    },
    fuente=FUENTE_POR_DEFECTO,
)


# ---------------------------------------------------------------------------
# Temas por curso (temas.py)
# ---------------------------------------------------------------------------
# ``ESTILO_V2`` de arriba queda como la paleta de la marca (fotos de perfil, banners).
# Los videos se renderizan con ``estilo_curso(clave)``: mismo estilo, con el fondo y
# el acento del curso. El acento marca la incógnita, el resultado, el borde de la
# caja de resultado, la barra de progreso y el número de paso; las fuerzas y demás
# vectores siguen en sus cuatro familias. Si el acento de un curso cae encima de una
# familia (dinámica = menta, FÍSICA 2 ≈ coral), esa familia pasa a su alternativa.
FAMILIAS = {                       # la primera es la de siempre; las demás, el desempate
    "campo": (CAMPO, "#FF9F43", "#FF7EB6"),
    "contacto": (CONTACTO, "#F5D547", "#9CB7FF"),
    "disipacion": (DISIPACION, "#FF8FD0", "#F5D547"),
    "movimiento": (MOVIMIENTO, "#C5E66B", "#F5D547"),
    "neutro": (NEUTRO, "#E8D7B0"),
}
ROL_FAMILIA = {
    "peso": "campo", "potencial": "campo", "onda2": "campo",
    "normal": "contacto", "tension": "contacto", "aplicada": "contacto",
    "momento": "contacto", "onda": "contacto",
    "friccion": "disipacion", "termica": "disipacion", "calor": "disipacion", "trabajo": "disipacion",
    "acel": "movimiento", "velocidad": "movimiento", "cinetica": "movimiento",
    "dato": "neutro",
    "entrada": "contacto", "salida": "campo", "perdida": "disipacion", "cambio": "movimiento",
}
DIST_ACENTO = 34        # ΔE mínimo entre una familia y el acento del curso
DIST_FAMILIAS = 40      # ΔE mínimo entre una alternativa y las otras familias


@dataclass(frozen=True)
class EstiloCurso(Estilo):
    """``Estilo`` + lo que solo usa el v2: el tope del degradé, el halo y el curso."""
    fondo_alto: str = FONDO_ALTO
    halo: str = HALO
    curso: str = ""
    nombre_curso: str = ""


def familias_para(acento: str) -> dict:
    """Color de cada familia para un acento: la de siempre, o su alternativa si choca."""
    elegidos: dict = {}
    for fam, opciones in FAMILIAS.items():
        if T.distancia(opciones[0], acento) >= DIST_ACENTO:
            elegidos[fam] = opciones[0]
            continue
        otras = [c for f, c in elegidos.items()] + [FAMILIAS[f][0] for f in FAMILIAS
                                                     if f not in elegidos and f != fam]
        elegidos[fam] = next((c for c in opciones[1:] if T.distancia(c, acento) >= DIST_ACENTO
                              and all(T.distancia(c, o) >= DIST_FAMILIAS for o in otras)),
                             opciones[-1])
    return elegidos


def estilo_curso(curso=None, etiqueta: str | None = None) -> EstiloCurso:
    """La paleta v2 completa. ``curso``: clave de ``temas.CURSOS`` o un diccionario
    ``{fondo, acento}`` (``None``: el de por defecto). ``etiqueta``: el texto de la
    píldora de arriba (por defecto, el nombre del tema)."""
    t = T.get_tema(curso, etiqueta)
    base, bajo, acento, texto = t.fondo, t.fondo_bajo, t.acento, t.texto
    fam = familias_para(acento)
    roles = {rol: fam[f] for rol, f in ROL_FAMILIA.items()}
    roles["resultante"] = acento
    roles["incognita"] = acento
    suave = T.mezclar(texto, base, 0.42)
    return EstiloCurso(
        nombre=ESTILO_V2.nombre,            # "v2": las carpetas de salida y el QA no cambian
        fondo=bajo, fondo_alto=base,
        grilla=T.mezclar(base, texto, 0.07),
        texto=texto,
        texto_suave=suave,
        primario=T.mezclar(texto, base, 0.32),
        acento=acento,
        superficie=suave,
        cuerpo=T.mezclar(base, texto, 0.09),
        cuerpo_borde=T.mezclar(texto, base, 0.28),
        panel=T.mezclar(base, texto, 0.04),
        roles=roles,
        fuente=ESTILO_V2.fuente,
        halo=T.mezclar(base, acento, 0.14),
        curso=t.clave, nombre_curso=t.nombre,
    )


# ---------------------------------------------------------------------------
# Diagramación 9:16 (marco de 9 × 16 unidades, 120 px por unidad)
# ---------------------------------------------------------------------------
#   franja superior   15 % = 288 px  ->  y <= +5.60   (buscador, pestañas)
#   franja inferior   25 % = 480 px  ->  y >= -4.00   (caption, comentarios)
#   columna derecha   120 px         ->  x <= +3.50   (íconos)
#   margen izquierdo   40 px         ->  x >= -4.167
#
# Zona segura: 7,667 × 9,6 unidades. Reparto de su alto:
#   datos    y  5.60 -> ~3.20   pregunta + 1 o 2 filas de fichas  (20–25 %)
#   escena   y ~3.20 -> -1.00   sistema físico y cuerpos           (~44 %)
#   álgebra  y -1.00 -> -4.00   paso, ecuación, subtítulo         (~31 %)
SEGURA_V2 = ZonaSegura(x_min=-4.167, x_max=3.5, y_min=-4.0, y_max=5.6)
CX = SEGURA_V2.cx                      # -0.333: la composición va corrida a la izquierda

Y_BARRA = 5.57                         # barra de progreso
Y_TEMA = 5.29
Y_PREGUNTA = 4.76
Y_FICHAS = 4.16                        # primera fila de fichas
ALTO_FICHA = 0.58
SEP_FILAS = 0.14
POR_FILA = 4                           # más de 4 fichas -> dos filas (máximo 8)
PISO_ESCENA = -1.0
Y_PASO = -1.24
Y_EC_PREVIA = -1.72
Y_EC = -2.48
Y_EC_ALTA = -2.24                      # ecuación de varias líneas: ocupa el lugar de la previa
ALTO_EC_ALTA = 1.42
Y_SUBTITULO = -3.52
ESCALA_MIN_EC = 0.72                   # bajo esto la fórmula deja de leerse en un teléfono

# Gancho: los primeros segundos deciden si el video se mira. La pregunta nace grande,
# en la zona del álgebra (vacía durante el enunciado), y a los ~3,6 s se funde con la
# de la cabecera (fundido cruzado: si volara hacia arriba, cruzaría el dibujo).
Y_GANCHO = -2.0
ESCALA_GANCHO = 1.4                    # respecto de los 44 px de la cabecera (~62 px)
T_GANCHO = 3.6                         # s en que empieza a subir
DUR_GANCHO = 0.5

LAYOUT_V2 = Layout(
    ancho=9.0, alto=16.0,
    y_tema=Y_TEMA, y_titulo=Y_PREGUNTA, y_puntos=Y_BARRA, y_chips=Y_FICHAS,
    zona_sistema=Zona(CX, (3.72 + PISO_ESCENA) / 2, 7.5, 3.72 - PISO_ESCENA),
    y_titulo_paso=Y_PASO, y_ec_actual=Y_EC, ancho_max_ec=7.3, alto_max_ec=1.0,
    y_resultado=-2.2, y_subtitulos=Y_SUBTITULO,
    segura=SEGURA_V2,
    firma=Firma(),                     # abajo a la izquierda, igual que hoy (y = -4.85)
)


def layout_v2(problema) -> Layout:
    """El Layout de un corto: la escena crece o se achica según las filas de fichas."""
    filas = 1 if len(problema.chips) <= POR_FILA else 2
    techo = Y_FICHAS - ALTO_FICHA / 2 - (filas - 1) * (ALTO_FICHA + SEP_FILAS) - 0.14
    firma = replace(LAYOUT_V2.firma, texto=str(getattr(problema, "firma", "") or ""))
    return replace(LAYOUT_V2, zona_sistema=Zona(CX, (techo + PISO_ESCENA) / 2, 7.5, techo - PISO_ESCENA),
                   firma=firma)


_PLANTILLA_BASE = C.crear_tex_template      # la original: la escena v2 parcha C.crear_tex_template


# ---------------------------------------------------------------------------
# Métricas para el QA
# ---------------------------------------------------------------------------
# La escena v2 anota aquí lo que el QA no puede medir en los píxeles: la escala
# real de cada texto, cuándo se encendió cada ficha y qué flecha quedó bajo un
# cuerpo. la línea de comandos lo copia al ``<id>.resumen.json`` (clave ``metricas``)
# para revisarlo sin abrir el video.
METRICAS: dict = {}


def _escala(pieza: str, escala: float, texto: str = ""):
    """Anota la escala a la que quedó un texto (1 = tamaño de diseño)."""
    METRICAS.setdefault("escalas", []).append(
        {"pieza": pieza, "escala": round(float(escala), 3), "texto": texto[:70]})


def plantilla_v2(estilo: Estilo):
    """La plantilla de LaTeX de siempre (``\\col``, ``\\sen``) + matemática sans."""
    t = _PLANTILLA_BASE(estilo)
    # \mathrm -> \mathsf: con newtxsf las unidades (\mathrm{kg}) seguían en serif junto a números sans
    t.add_to_preamble(r"\usepackage{newtxsf}" + "\n" + r"\renewcommand{\familydefault}{\sfdefault}"
                      + "\n" + r"\let\mathrm\mathsf")
    return t


def _texto(s, tam, color, negrita=True, estilo=ESTILO_V2):
    return Text(s, font=estilo.fuente, font_size=tam, color=color,
                weight=BOLD if negrita else "NORMAL", disable_ligatures=True)


# ---------------------------------------------------------------------------
# Fondo, cabecera y barra de progreso
# ---------------------------------------------------------------------------
def fondo(estilo: Estilo, L: Layout) -> VGroup:
    """Degradé vertical + halo suave tras la escena.

    Ojo con el costo: el reloj del sistema es el primer objeto de la escena y
    tiene updater, así que Manim redibuja TODO en cada cuadro. Una textura de
    576 puntos (probada) sumaba segundos de render sin que se notara en el
    teléfono; por eso el fondo son 4 formas y nada más.

    Con un ``EstiloCurso`` el degradé va del fondo del curso (arriba) a una
    versión un 18 % más oscura (abajo); con ``ESTILO_V2``, el azul de siempre."""
    base = Rectangle(width=L.ancho + 0.2, height=L.alto + 0.2).set_stroke(width=0)
    alto = getattr(estilo, "fondo_alto", FONDO_ALTO)
    bajo = estilo.fondo if hasattr(estilo, "fondo_alto") else FONDO_BAJO
    base.set_fill(color=[bajo, alto], opacity=1).set_sheen_direction(UP)
    z = L.zona_sistema
    halo = VGroup(*[Ellipse(width=z.ancho * f, height=z.alto * f * 0.9)
                    .set_fill(getattr(estilo, "halo", HALO), op).set_stroke(width=0).move_to(z.centro)
                    for f, op in ((1.45, 0.10), (1.15, 0.12), (0.85, 0.14))])
    return VGroup(base, halo)


ALTO_ETIQUETA = 0.36


def _extremos_cabecera(L: Layout) -> tuple[float, float]:
    """Los extremos de la barra de progreso: la etiqueta y el tema se alinean con ellos."""
    ancho = min(L.segura.ancho, 7.4)
    return L.cx - ancho / 2, L.cx + ancho / 2


def etiqueta_curso(estilo: Estilo, L: Layout):
    """El nombre del curso en una píldora, siempre en el mismo lugar (arriba a la
    izquierda, en la línea del tema, alineada con el inicio de la barra de progreso):
    la categoría se lee sin depender del color."""
    nombre = getattr(estilo, "nombre_curso", "")
    if not nombre:
        return None
    t = _texto(nombre, 18, estilo.texto)
    pildora = RoundedRectangle(corner_radius=ALTO_ETIQUETA / 2, width=t.width + 0.36, height=ALTO_ETIQUETA)
    pildora.set_fill(estilo.acento, 0.16).set_stroke(estilo.acento, 2.2)
    g = VGroup(pildora, t.move_to(pildora))
    return g.move_to([_extremos_cabecera(L)[0] + g.width / 2, L.y_tema, 0])


def cabecera(problema, estilo: Estilo, L: Layout) -> VGroup:
    """Etiqueta del curso + tema chico + la pregunta en UNA línea (el título del YAML).

    Con etiqueta, el tema va alineado a la derecha en la misma línea; sin ella
    (paleta de la marca), centrado como antes."""
    g = VGroup()
    etiqueta = etiqueta_curso(estilo, L)
    if etiqueta is not None:
        g.add(etiqueta)
    if problema.tema:
        tema = _texto(problema.tema.upper(), 20, estilo.texto_suave)
        if etiqueta is None:
            if tema.width > L.segura.ancho:
                tema.scale_to_fit_width(L.segura.ancho)
            g.add(tema.move_to([L.cx, L.y_tema, 0]))
        else:
            x_der = _extremos_cabecera(L)[1]
            libre = x_der - etiqueta.get_right()[0] - 0.3
            if tema.width > libre:
                _escala("tema", libre / tema.width, problema.tema)
                tema.scale_to_fit_width(libre)
            g.add(tema.move_to([x_der - tema.width / 2, L.y_tema, 0]))
    pregunta = _texto(problema.titulo, 44, estilo.texto)
    escala = min(1.0, L.segura.ancho / pregunta.width)
    _escala("pregunta", escala, problema.titulo)
    if escala < 1.0:
        pregunta.scale(escala)
        if escala < 0.72:
            print(f"REVISION {problema.id}: la pregunta no cabe en una línea (escala {escala:.2f}); acortar el título")
    return g.add(pregunta.move_to([L.cx, L.y_titulo, 0]))


class BarraProgreso(VGroup):
    """Reemplaza a los puntos: una barra que se llena en tiempo real, con una
    marca por fase. Da movimiento continuo a todo el video (nunca hay un cuadro
    idéntico al anterior) por el costo de una línea."""

    def __init__(self, n: int, estilo: Estilo, L: Layout, escena=None):
        super().__init__()
        self.estilo, self.escena = estilo, escena
        ancho = min(L.segura.ancho, 7.4)
        self.x0, self.x1, y = L.cx - ancho / 2, L.cx + ancho / 2, L.y_puntos
        pista = Line([self.x0, y, 0], [self.x1, y, 0]).set_stroke(estilo.texto_suave, 5, opacity=0.22)
        self.relleno = Line([self.x0, y, 0], [self.x0 + 0.01, y, 0]).set_stroke(estilo.acento, 5)
        self.marcas = VGroup()
        plan = getattr(escena, "plan", None)
        total = plan.total if plan else 1.0
        for i in range(n):
            t = plan.inicio(i) / total if plan else i / max(n, 1)
            self.marcas.add(Dot([self.x0 + t * ancho, y, 0], radius=0.055)
                            .set_fill(estilo.texto_suave, 0.6).set_stroke(width=0))
        self.add(pista, self.relleno, self.marcas)
        self.total, self.y = total, y
        self.relleno.add_updater(self._llenar)

    def _llenar(self, m):
        t = self.escena.renderer.time if self.escena is not None else 0.0
        f = min(max(t / self.total, 0.0), 1.0)
        m.put_start_and_end_on(np.array([self.x0, self.y, 0]),
                               np.array([self.x0 + max(f * (self.x1 - self.x0), 0.01), self.y, 0]))

    def activar(self, i: int):
        if i >= len(self.marcas):
            return AnimationGroup()
        return self.marcas[i].animate.set_fill(self.estilo.acento, 1).scale(1.35)


# ---------------------------------------------------------------------------
# Fichas de datos
# ---------------------------------------------------------------------------
class Fichas(VGroup):
    """Los datos del enunciado como fichas redondeadas, en el color de su vector.

    Estados: ``normal`` · ``activo`` (el dato está entrando en el desarrollo:
    se ilumina y suelta un anillo) · ``resuelto`` (la incógnita ya tiene valor).
    La incógnita arranca con "?" en ámbar y se completa al revelarse.

    Compatible con ``componentes.Chips`` (``aparecer``, ``resolver``, ``L``,
    ``_ordenar``), así el formato largo la usa sin cambios.
    """

    FONT = 32

    def __init__(self, problema, estilo: Estilo, L: Layout, tpl, por_fila: int = POR_FILA):
        super().__init__()
        self.problema, self.estilo, self.L, self.tpl, self.por_fila = problema, estilo, L, tpl, por_fila
        self.reloj = None                  # la escena lo conecta a renderer.time
        self.eventos: list[dict] = []      # (t, clave, estado): lo revisa el QA
        self.claves = list(problema.chips)
        self.estado = {k: "normal" for k in self.claves}
        self.resuelto = {k: False for k in self.claves}
        self.items = {k: self._ficha(k) for k in self.claves}
        self.add(*self.items.values())
        self._ordenar(self)

    # -- dibujo --------------------------------------------------------------
    def _color(self, mag) -> str:
        if mag.incognita and not self.resuelto.get(mag.clave):
            return self.estilo.acento
        return self.estilo.color(mag.rol) if mag.rol else self.estilo.roles.get("dato", NEUTRO)

    def _ficha(self, k: str) -> VGroup:
        e, mag = self.estilo, self.problema.magnitudes[k]
        resuelto, estado = self.resuelto[k], self.estado[k]
        color = e.acento if (mag.incognita and resuelto) else self._color(mag)
        simbolo = rf"{{\color[HTML]{{{color.lstrip('#')}}}{mag.tex}}}"
        if mag.incognita and not resuelto:
            valor = rf"{{\color[HTML]{{{e.acento.lstrip('#')}}}?}}"
        elif mag.incognita:
            valor = rf"{{\color[HTML]{{{e.acento.lstrip('#')}}}{mag.valor_tex(con_color=False)}}}"
        else:
            valor = mag.valor_tex(con_color=False)
        tex = MathTex(rf"{simbolo} = {valor}", tex_template=self.tpl, font_size=self.FONT, color=e.texto)
        alto = ALTO_FICHA
        pildora = RoundedRectangle(corner_radius=alto / 2, width=tex.width + 0.46, height=alto)
        relleno = {"normal": 0.10, "activo": 0.30}.get(estado, 0.10) + (0.08 if resuelto else 0.0)
        pildora.set_fill(color, relleno).set_stroke(color, 3.6 if estado == "activo" else 2.2,
                                                    opacity=1.0 if estado == "activo" else 0.75)
        return VGroup(pildora, tex.move_to(pildora))

    def _ordenar(self, grupo: VGroup) -> VGroup:
        """Una o dos filas centradas en la zona segura (las filas se equilibran: 7 = 4 + 3)."""
        items = list(grupo.submobjects)
        n = len(items)
        filas = max(1, math.ceil(n / self.por_fila))
        por = math.ceil(n / filas) if n else 1
        y = self.L.y_chips
        for f in range(filas):
            fila = VGroup(*items[f * por:(f + 1) * por]).arrange(RIGHT, buff=0.16)
            if fila.width > self.L.segura.ancho:
                _escala("fichas", self.L.segura.ancho / fila.width, f"fila {f + 1}")
                fila.scale_to_fit_width(self.L.segura.ancho)
            fila.move_to([self.L.cx, y, 0])
            y -= ALTO_FICHA + SEP_FILAS
        return grupo

    def _destinos(self) -> VGroup:
        nuevos = VGroup(*[self._ficha(k) for k in self.claves])
        return self._ordenar(nuevos)

    # -- animaciones -------------------------------------------------------------
    def aparecer(self):
        return LaggedStart(*[FadeIn(c, shift=DOWN * 0.18, scale=0.85) for c in self.items.values()],
                           lag_ratio=0.12)

    def _transicion(self, anillos: list[str]) -> list:
        destinos = self._destinos()
        anims = [Transform(viejo, nuevo) for viejo, nuevo in zip(self.items.values(), destinos)]
        for k, nuevo in zip(self.claves, destinos):
            if k in anillos:
                color = nuevo[0].get_stroke_color()
                anillo = nuevo[0].copy().set_fill(opacity=0).set_stroke(color, 5, opacity=0.9)
                anims.append(FadeOut(anillo, scale=1.28))
        return anims

    def _anotar(self, claves, estado):
        t = round(self.reloj(), 2) if self.reloj else None
        self.eventos += [{"t": t, "clave": k, "estado": estado} for k in claves]

    def iluminar(self, claves, exclusivo: bool = True) -> list:
        """Enciende las fichas de ``claves``; con ``exclusivo`` apaga las demás."""
        claves = [k for k in claves if k in self.estado]
        self._anotar(claves, "activo")
        nuevas = [k for k in claves if self.estado[k] != "activo"]
        if exclusivo:
            for k in self.claves:
                self.estado[k] = "activo" if k in claves else "normal"
        else:
            for k in claves:
                self.estado[k] = "activo"
        if not claves and not exclusivo:
            return []
        return self._transicion(nuevas)

    def resolver(self, claves=None):
        """La incógnita se completa con su valor (sin argumento: todas las que queden)."""
        pendientes = [k for k in (claves or self.claves)
                      if k in self.resuelto and self.problema.magnitudes[k].incognita and not self.resuelto[k]]
        for k in pendientes:
            self.resuelto[k] = True
        self._anotar(pendientes, "resuelto")
        if claves is None:
            for k in self.claves:
                self.estado[k] = "activo" if k in pendientes else "normal"
        return AnimationGroup(*self._transicion(pendientes))


# ---------------------------------------------------------------------------
# Álgebra: título del paso, pila de ecuaciones, resultado
# ---------------------------------------------------------------------------
def titulo_paso(numero, titulo, estilo: Estilo, L: Layout, color=None) -> VGroup:
    """Píldora con el número del paso (ámbar) y el título al lado."""
    es_resultado = color is not None
    g = VGroup()
    if numero:
        disco = Circle(radius=0.22).set_fill(estilo.acento, 1).set_stroke(width=0)
        g.add(VGroup(disco, _texto(numero, 22, estilo.fondo).move_to(disco)))
    g.add(_texto(titulo, 30, estilo.acento if es_resultado else estilo.texto))
    g.arrange(RIGHT, buff=0.2)
    if g.width > L.segura.ancho:
        g.scale_to_fit_width(L.segura.ancho)
    return g.move_to([L.cx, L.y_titulo_paso, 0])


class PilaEcuaciones:
    """La ecuación del paso grande abajo y **una sola** previa arriba, tenue.
    Con dos previas (v1) la anterior quedaba en ~20 px de alto: ilegible."""

    ALTO_PREVIA = 0.46

    def __init__(self, estilo: Estilo, L: Layout, tpl, max_previas: int = 1, id_=""):
        self.estilo, self.L, self.tpl, self.id = estilo, L, tpl, id_
        self.ecs: list = []

    def crear(self, eq: str):
        m = MathTex(eq, tex_template=self.tpl, font_size=56, color=self.estilo.texto)
        # Varias líneas (la sustitución suele traer dos): se queda sola en la zona del
        # álgebra, con más alto, en vez de encogerse a la mitad bajo una previa.
        m.alta = r"\begin{gathered}" in eq or r"\\" in eq
        alto = ALTO_EC_ALTA if m.alta else self.L.alto_max_ec
        escala = min(1.0, self.L.ancho_max_ec / m.width, alto / m.height)
        _escala("ecuacion", escala, eq)
        m.escala = escala
        if escala < 1.0:
            m.scale(escala)
        if escala < ESCALA_MIN_EC:
            print(f"REVISION {self.id}: ecuación encogida a {escala:.2f} (mínimo legible {ESCALA_MIN_EC}); "
                  f"partirla en dos pasos: {eq[:60]}")
        return m.move_to([self.L.cx, Y_EC_ALTA if m.alta else self.L.y_ec_actual, 0])

    def empujar(self, nueva) -> list:
        anims = []
        if getattr(nueva, "alta", False):
            anims = [FadeOut(m, shift=UP * 0.25) for m in self.ecs]
            self.ecs = [nueva]
            return anims
        for m in self.ecs[:-1]:
            anims.append(FadeOut(m, shift=UP * 0.25))
        if self.ecs:
            previa = self.ecs[-1]
            f = min(self.ALTO_PREVIA / previa.height, 6.6 / previa.width, 0.7)
            if getattr(previa, "escala", 1.0) * f < 0.45:
                # Una fracción alta achicada a ese punto es una mancha ilegible: se retira.
                anims.append(FadeOut(previa, shift=UP * 0.25))
                self.ecs = [nueva]
            else:
                anims.append(previa.animate.scale(f).move_to([self.L.cx, Y_EC_PREVIA, 0]).set_opacity(0.42))
                self.ecs = [previa, nueva]
        else:
            self.ecs = [nueva]
        return anims

    def limpiar(self) -> list:
        anims = [FadeOut(m, shift=UP * 0.25) for m in self.ecs]
        self.ecs = []
        return anims


def caja_resultado(eq: str, estilo: Estilo, L: Layout, tpl) -> VGroup:
    """Recuadro ámbar con halo. ``caja[0]`` = halo + borde, ``caja[1]`` = fórmula
    (la escena base anima justo esas dos piezas)."""
    m = MathTex(eq, tex_template=tpl, font_size=72, color=estilo.texto)
    ancho_max = L.segura.ancho - 2 * 0.36 - 0.1
    if m.width > ancho_max:
        m.scale_to_fit_width(ancho_max)
    borde = RoundedRectangle(corner_radius=0.24, width=m.width + 0.72, height=m.height + 0.62)
    borde.set_fill(estilo.acento, 0.12).set_stroke(estilo.acento, 4.5)
    halo = VGroup(*[borde.copy().set_fill(opacity=0).set_stroke(estilo.acento, w, opacity=o)
                    for w, o in ((30, 0.05), (18, 0.10), (10, 0.18))])
    marco = VGroup(halo, borde)
    return VGroup(marco, m.move_to(borde)).move_to([L.cx, L.y_resultado, 0])


# ---------------------------------------------------------------------------
# Subtítulos: una línea, palabra activa en una píldora ámbar
# ---------------------------------------------------------------------------
class Subtitulos(C.Subtitulos):
    """Hereda el agrupado, los símbolos deletreados y el reloj de la escena.

    Aspecto (igual que en v1): letra blanca en
    negrita sobre un panel oscuro semitransparente y la palabra que se está
    diciendo en azul. Lo que cambia respecto de v1 es solo la diagramación: **una
    sola línea**, más grande y dentro de la zona segura. (La variante con una
    píldora ámbar bajo la palabra se probó y se descartó; ``PILDORA = True`` la
    vuelve a encender.)"""

    MAX_PALABRAS = 5
    TAM = 38
    ACTIVO = "#00AFD8"          # el azul de los subtítulos de siempre (azul de la serie original)
    PILDORA = False

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        e = self.estilo
        self.marcador = RoundedRectangle(corner_radius=0.12, width=1.0, height=0.62)
        self.marcador.set_fill(e.acento, 0).set_stroke(width=0)
        self.remove(*self.casilleros)
        self.add(self.marcador, *self.casilleros)
        self._pos = None            # posición y ancho actuales de la píldora (se deslizan)

    def cortar(self, t: float):
        """Ningún bloque sigue en pantalla después de ``t`` (entra la tarjeta de cierre)."""
        self.intervalos = [(ini, min(fin, t)) for ini, fin in self.intervalos]
        for c in self.casilleros:            # y se vacía ya, no en el próximo cuadro
            self._vaciar(c)
        self.marcador.set_fill(opacity=0)
        self.estado, self._pos = (None, None), None

    def _armar(self, bloque, L: Layout) -> VGroup:
        e = self.estilo
        ancho_max = min(7.4 if L.ancho < 10 else 7.6, L.segura.ancho)   # 16:9: la firma empieza en x ≈ 4,4
        palabras = [p.texto for p in bloque]
        frase = " ".join(palabras)
        t = Text(frase, font=e.fuente, font_size=self.TAM, weight=BOLD, color=e.texto,
                 disable_ligatures=True)
        if t.width > ancho_max:
            _escala("subtitulo", ancho_max / t.width, frase)
            t.scale_to_fit_width(ancho_max)
        panel = RoundedRectangle(corner_radius=0.18, width=t.width + 0.5, height=t.height + 0.32)
        if self.PILDORA:
            t.set_stroke(e.fondo, 7, opacity=0.85, background=True)
            panel.set_fill(opacity=0).set_stroke(width=0)
        else:
            panel.set_fill(e.fondo, 0.78).set_stroke(width=0)
        g = VGroup(panel, t.move_to(panel)).move_to([L.cx, L.y_subtitulos, 0])
        g.rangos = self._rangos(frase, palabras, len(t.submobjects))
        return g

    def _actualizar(self, _m, dt):
        self.t = self.reloj() if self.reloj is not None else self.t + dt
        b = next((k for k, (ini, fin) in enumerate(self.intervalos) if ini - 0.05 <= self.t < fin), None)
        w = None
        if b is not None:
            w = max((k for k, p in enumerate(self.bloques[b]) if p.inicio <= self.t), default=None)
        if (b, w) != self.estado:
            anterior = self.estado[0] if self.estado else None
            self.estado = (b, w)
            if anterior is not None and anterior != b:
                self._vaciar(self.casilleros[anterior])
                self._pos = None
            if b is not None:
                if anterior != b:
                    self._llenar(self.casilleros[b], self.modelos[b])
                texto_ = self.casilleros[b][1]
                texto_.set_fill(self.estilo.texto)      # set_fill, no set_color: el contorno sigue oscuro
                if w is not None:
                    a, c = self.modelos[b].rangos[w]
                    texto_[a:c].set_fill(self.estilo.fondo if self.PILDORA else self.ACTIVO)
        self._mover_marcador(dt)

    def _mover_marcador(self, dt):
        b, w = self.estado if self.estado else (None, None)
        if not self.PILDORA or b is None or w is None:
            self.marcador.set_fill(opacity=0)
            return
        a, c = self.modelos[b].rangos[w]
        glifos = self.casilleros[b][1][a:c]
        if len(glifos) == 0:
            self.marcador.set_fill(opacity=0)
            return
        caja = VGroup(*glifos)
        linea = self.casilleros[b][1]           # la altura de la línea, no la de la palabra (sin saltos)
        objetivo = np.array([caja.get_center()[0], linea.get_center()[1], caja.width + 0.22])
        if self._pos is None:
            self._pos = objetivo
        else:                       # se desliza de palabra en palabra (~60 ms)
            k = min(1.0, max(dt, 1 / 30) * 28)
            self._pos = self._pos + (objetivo - self._pos) * k
        x, y, ancho = self._pos
        self.marcador.stretch_to_fit_width(max(ancho, 0.2))
        self.marcador.stretch_to_fit_height(0.6)
        self.marcador.move_to([x, y, 0]).set_fill(self.estilo.acento, 1)


class SubtitulosLargo(Subtitulos):
    MAX_PALABRAS = 7             # en 16:9 cabe una línea más larga


# ---------------------------------------------------------------------------
# Qué fichas entran en cada fase
# ---------------------------------------------------------------------------
_MARCADOR = re.compile(r"\[\[(\w+)")


def _eqs_crudas(ruta, largo: bool = False) -> list[str]:
    """Las ``eq`` del YAML tal como se escribieron (con ``[[x]]``), una por fase."""
    raw = yaml.safe_load(ruta.read_text(encoding="utf-8"))

    def plano(eq):
        if eq is None:
            return ""
        return " ".join(eq) if isinstance(eq, list) else str(eq)
    if largo:
        return [plano(b.get("eq")) for b in raw.get("bloques", [])]
    return (["", *[plano(p.get("eq")) for p in raw.get("pasos", [])],
             plano((raw.get("sustitucion") or {}).get("eq")), plano((raw.get("resultado") or {}).get("eq"))])


def claves_en(eq: str, problema, candidatas) -> list[str]:
    """Fichas que aparecen en una ecuación: por marcador ``[[x]]`` o por símbolo."""
    usadas = set(_MARCADOR.findall(eq))
    limpia = re.sub(r"\\col\{\w+\}", "", eq)
    for k in candidatas:
        tex = problema.magnitudes[k].tex
        # Un símbolo con barra (\theta, \mu_s) empieza su propio comando: puede ir
        # pegado a una letra ("d\cos\theta"). Uno sin barra (a, m_1) no debe ser parte
        # de una palabra ni de un comando ("\dfrac" contiene una a).
        antes = r"(?<!\\)" if tex.startswith("\\") else r"(?<![A-Za-z\\])"
        patron = antes + re.escape(tex) + r"(?![A-Za-z0-9])"
        if re.search(patron, limpia):
            usadas.add(k)
    return [k for k in candidatas if k in usadas]


def _claves_de_accion(accion, candidatas) -> list[str]:
    args = accion.args
    if isinstance(args, str):
        args = [args]
    if isinstance(args, (list, tuple)):
        return [a for a in args if isinstance(a, str) and a in candidatas]
    return []


@contextlib.contextmanager
def parches(modulo, **reemplazos):
    """Cambia atributos de un módulo mientras dura el bloque y los devuelve después."""
    viejos = {k: getattr(modulo, k) for k in reemplazos}
    try:
        for k, v in reemplazos.items():
            setattr(modulo, k, v)
        yield
    finally:
        for k, v in viejos.items():
            setattr(modulo, k, v)


# ---------------------------------------------------------------------------
# Escena corta
# ---------------------------------------------------------------------------
from . import escena as _escena                            # noqa: E402
from .sistemas import base as _base                        # noqa: E402
from manim import Mobject                                  # noqa: E402

PASO_MUESTREO = 0.25        # s entre dos revisiones de flechas tapadas


def _fraccion_dentro(o, d, largo, cuerpo) -> float:
    """Qué fracción de la flecha (o -> o + d·largo) cae dentro de la caja del cuerpo."""
    c = cuerpo.centro()
    ca, sa = math.cos(-cuerpo.angulo), math.sin(-cuerpo.angulo)
    w, h = 0.95 * cuerpo.ancho / 2, 0.95 * cuerpo.alto / 2
    dentro = 0
    muestras = np.linspace(0.02, 0.98, 25)
    for s_ in muestras:
        p = o + d * largo * s_ - c
        x, y = ca * p[0] - sa * p[1], sa * p[0] + ca * p[1]
        dentro += abs(x) <= w and abs(y) <= h
    return dentro / len(muestras)


class EscenaProblemaV2(_escena.EscenaProblema):
    """``EscenaProblema`` con las piezas v2. La lógica (plan, voz, ``al_decir``,
    informe) es la de la escena base, sin copiarla."""

    def construct(self):
        P = self.problema
        L = layout_v2(P)
        self._eqs = _eqs_crudas(P.ruta)
        self._fichas = None
        self._caja = None
        escena = self

        def chips(problema, estilo, L_, tpl):
            escena._fichas = Fichas(problema, estilo, L_, tpl)
            escena._fichas.reloj = lambda: escena.renderer.time
            return escena._fichas

        def caja(eq, estilo, L_, tpl):
            escena._caja = caja_resultado(eq, estilo, L_, tpl)
            return escena._caja

        def crear_sistema(*a, **k):
            s = _crear_sistema(*a, **k)
            escena._envolver_sistema(s)
            return s

        def cab(problema, estilo, L_):
            g = cabecera(problema, estilo, L_)
            g.add(escena._gancho(g[-1], L_))
            return g

        def subtitulos(*a, **k):
            escena._subs = Subtitulos(*a, **k)
            return escena._subs

        self._subs = None
        METRICAS.clear()
        self.metricas_v2 = METRICAS
        self._cuerpos, self._tapados, self._geo_tapados, self._prox_muestra = [], {}, {}, 0.0
        init_cuerpo = _base.Cuerpo.__init__

        def registrar_cuerpo(c, *a, **k):          # cada Cuerpo que arma el sistema
            init_cuerpo(c, *a, **k)
            escena._cuerpos.append(c)

        from .sistemas import crear_sistema as _crear_sistema
        with parches(C, grilla=fondo, cabecera=cab, Chips=chips, crear_tex_template=plantilla_v2,
                     IndicadorProgreso=lambda n, E, L_: BarraProgreso(n, E, L_, escena),
                     enunciado=lambda *a: VGroup(), titulo_paso=titulo_paso,
                     PilaEcuaciones=lambda E, L_, tpl: PilaEcuaciones(E, L_, tpl, id_=P.id),
                     caja_resultado=caja, Subtitulos=subtitulos), \
             parches(_escena, LAYOUT=L, crear_sistema=crear_sistema),              parches(_base.Cuerpo, __init__=registrar_cuerpo):
            super().construct()
        self._cerrar_metricas()

    # -- métricas para el QA ---------------------------------------------------------
    def _muestrear(self, _m):
        """Cada 0,25 s: ¿alguna flecha visible queda bajo un cuerpo que se dibuja encima?"""
        t = self.renderer.time
        if t < self._prox_muestra:
            return
        self._prox_muestra = t + PASO_MUESTREO
        sis = self.sistema
        cuerpos = list({id(c): c for c in [*self._cuerpos, *getattr(sis, "cuerpos", [])]}.values())
        if not cuerpos or not sis.vectores:
            return
        orden = {id(m): i for i, m in enumerate(self.get_mobject_family_members())}
        for vid, v in sis.vectores.items():
            if v.crec.get_value() < 0.05 or v.opac.get_value() * v.opacidad < 0.15:
                continue
            o, d, largo = v.geometria()
            iv = orden.get(id(v.grupo))
            if largo < 0.05 or iv is None:
                continue
            for k, c in enumerate(cuerpos):
                ic = orden.get(id(c.mob))
                if ic is None or iv > ic:                # la flecha va encima: no la tapa
                    continue
                f = _fraccion_dentro(o, d, largo, c)
                if f >= 0.5:
                    self._tapados.setdefault((vid, k), []).append((round(t, 2), round(f, 2)))
                    self._geo_tapados.setdefault((vid, k), {
                        "origen": [round(float(x), 2) for x in o[:2]], "largo": round(float(largo), 2),
                        "dir": [round(float(x), 2) for x in d[:2]],
                        "cuerpo_centro": [round(float(x), 2) for x in c.centro()[:2]],
                        "cuerpo_caja": [round(c.ancho, 2), round(c.alto, 2)],
                        "orden_flecha": iv, "orden_cuerpo": ic})

    def _gancho(self, pregunta, L):
        """Devuelve la copia grande de la pregunta (en el centro de la zona del álgebra)
        y programa el fundido cruzado con la de la cabecera a T_GANCHO. Si el primer paso
        empieza antes, el cambio se adelanta: nunca pisa la ecuación del paso 1."""
        k0 = min(ESCALA_GANCHO, 0.98 * L.segura.ancho / pregunta.width)
        grande = pregunta.copy().scale(k0).move_to([L.cx, Y_GANCHO, 0.0])
        t0 = T_GANCHO
        if len(self.plan.fases) > 1:
            t0 = max(0.8, min(T_GANCHO, self.plan.inicio(1) - DUR_GANCHO - 0.1))
        METRICAS["gancho"] = {"escala": round(k0, 2), "cambia_en_s": round(t0, 2)}
        pregunta.set_opacity(0.0)
        estado = {"k": 1.0, "listo": False}

        def fundir(_m):
            if estado["listo"]:
                return
            a = smooth(min(max((self.renderer.time - t0) / DUR_GANCHO, 0.0), 1.0))
            k = 1.0 - 0.08 * a                       # la grande se encoge un poco al irse
            grande.scale(k / estado["k"])
            estado["k"] = k
            grande.set_opacity(1.0 - a)
            pregunta.set_opacity(a)
            estado["listo"] = a >= 1.0
        grande.add_updater(fundir)
        return grande

    def _cerrar_metricas(self):
        f = self._fichas
        if f is not None:
            METRICAS["fichas"] = {
                "claves": f.claves,
                "incognitas": [k for k in f.claves if self.problema.magnitudes[k].incognita],
                "filas": 1 if len(f.claves) <= POR_FILA else 2,
                "eventos": f.eventos,
            }
        tapados = []
        for (vid, k), muestras in self._tapados.items():
            tramo = [muestras[0]]
            for t, fr in muestras[1:] + [(None, None)]:
                if t is not None and t - tramo[-1][0] <= 1.5 * PASO_MUESTREO:
                    tramo.append((t, fr))
                    continue
                tapados.append({"flecha": vid, "cuerpo": k + 1, "desde": tramo[0][0],
                                "hasta": tramo[-1][0], "fraccion_max": max(x[1] for x in tramo),
                                "geometria": self._geo_tapados.get((vid, k))})
                if t is not None:
                    tramo = [(t, fr)]
        METRICAS["tapados"] = tapados
        METRICAS["duracion_s"] = round(self.renderer.time, 2)
        if self.narracion is not None:
            METRICAS["narracion_fin_s"] = round(self.narracion.fin, 2)

    # -- las fichas siguen al desarrollo ------------------------------------------
    def _envolver_sistema(self, sistema):
        """Cada acción que nombra un dato (``masa: m1``, ``destacar: a``) enciende su
        ficha en el mismo instante; ``revelar`` la completa."""
        ejecutar = sistema.ejecutar

        def con_fichas(acciones, ctx):
            anims = ejecutar(acciones, ctx)
            f = self._fichas
            if f is None:
                return anims
            for a in acciones:
                claves = _claves_de_accion(a, f.claves)
                if not claves:
                    continue
                if a.nombre == "revelar":
                    anims.append(f.resolver(claves))
                else:
                    anims += f.iluminar(claves, exclusivo=False)
            return anims
        sistema.ejecutar = con_fichas

    def _fase(self, i, entrada, principal, acciones, t_entrada=None):
        if i == 0:
            muestreador = Mobject()
            muestreador.add_updater(self._muestrear)
            self.add(muestreador)
        f, ultima = self._fichas, len(self.plan.fases) - 1
        if f is not None and 0 < i < ultima:
            principal = [*principal, *f.iluminar(claves_en(self._eqs[i], self.problema, f.claves))]
        if i == ultima and self._caja is not None:
            # La escena base hace entrar la fórmula desde 1,2×: en un resultado ancho ese
            # primer cuadro se sale del marco (164 v3, 44 s). En v2 entra desde 1,06×.
            formula = self._caja[1]
            principal = [FadeIn(formula, scale=1.06)
                         if isinstance(a, FadeIn) and a.mobject is formula else a for a in principal]
            anillo = self._caja[0][1].copy().set_fill(opacity=0).set_stroke(self.estilo.acento, 6)
            # El anillo crece hasta 1,18× salvo que no quepa: un resultado de 7,6 u lo
            # llevaba a los 9 u del cuadro entero (tocaba el borde, GRAVE en el QA).
            crece = min(1.18, (layout_v2(self.problema).segura.ancho + 0.4) / anillo.width)
            principal = [*principal, FadeOut(anillo, scale=max(crece, 1.02))]
            self._respirar(self._caja[0][0])
            self._cerrar = True
        super()._fase(i, entrada, principal, acciones, t_entrada)

    def _respirar(self, halo):
        """El halo del resultado late suave (1,6 s por ciclo) hasta el final."""
        bases = [s.get_stroke_opacity() for s in halo]

        def latir(g):
            k = 0.7 + 0.3 * math.sin(2 * math.pi * self.renderer.time / 1.6)
            for s, b in zip(g, bases):
                s.set_stroke(opacity=b * k)
        halo.add_updater(latir)

    def _esperar_hasta(self, t: float):
        """En la cola del último paso (voz terminada) entra la firma de cierre."""
        if getattr(self, "_cerrar", False) and t >= self.plan.total - 1e-3 and self.narracion is not None:
            self._cerrar = False
            t_cierre = max(self.narracion.fin + 0.2, self.renderer.time)
            if t - t_cierre > 0.9:
                super()._esperar_hasta(t_cierre)
                anims = [FadeIn(cierre(self.estilo, layout_v2(self.problema)), shift=UP * 0.2)]
                if self._subs is not None:
                    # el último subtítulo sale en la misma animación (cortar() solo no
                    # alcanza: el grupo seguía dibujándose durante el fundido)
                    self._subs.cortar(t_cierre)
                    anims.append(FadeOut(self._subs))
                self.play(*anims, run_time=0.4, rate_func=smooth)
        super()._esperar_hasta(t)


def cierre(estilo: Estilo, L: Layout) -> VGroup:
    """Tarjeta final: la firma en grande, en la franja del subtítulo (que a esa altura
    ya está vacía). Sin firma, no hay tarjeta."""
    texto = L.firma.texto if L.firma is not None else ""
    if not texto:
        return VGroup()
    return _texto(texto, 34, estilo.texto).move_to([L.cx, L.y_subtitulos, 0])


# ---------------------------------------------------------------------------
# Escena larga (16:9)
# ---------------------------------------------------------------------------
def fondo_largo(estilo: Estilo, L: Layout) -> VGroup:
    """Mismo fondo, en 16:9: degradé, halo detrás de la animación (izquierda) y textura."""
    return fondo(estilo, L)
