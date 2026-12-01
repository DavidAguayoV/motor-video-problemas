"""Piezas de interfaz comunes a todos los videos.

Cabecera, indicador de progreso (puntos), chips de datos, enunciado, pila de
ecuaciones y caja de resultado. Ninguna sabe nada del sistema físico.
"""
from __future__ import annotations

import os

import numpy as np
from manim import (BOLD, DOWN, NORMAL, UP, AnimationGroup, Circle, FadeIn, FadeOut,
                   LaggedStart, Line, MathTex, RoundedRectangle, SurroundingRectangle,
                   Tex, TexTemplate, Text, Transform, VGroup, VMobject)

from .estilos import Estilo, Layout


def crear_tex_template(estilo: Estilo) -> TexTemplate:
    """Plantilla LaTeX con los colores de la paleta como nombres xcolor.

    En los YAML se escribe ``\\col{peso}{mg}`` y el color lo decide la paleta.
    """
    colores = dict(estilo.roles)
    colores.update(acento=estilo.acento, primario=estilo.primario, suave=estilo.texto_suave)
    from .estilos import ALIAS_GENERALES
    for rol in ALIAS_GENERALES:                 # \col{entrada}{...}, \col{incognita}{...}
        colores.setdefault(rol, estilo.color(rol))
    defs = "\n".join(rf"\definecolor{{{k}}}{{HTML}}{{{v.lstrip('#')}}}" for k, v in colores.items())
    t = TexTemplate()
    t.add_to_preamble(r"\usepackage{xcolor}" + "\n" + defs + r"""
\newcommand{\col}[2]{{\color{#1}#2}}
\newcommand{\sen}{\operatorname{sen}}
\newcommand{\unidad}[1]{\,\mathrm{#1}}
""")
    return t


def texto(s: str, estilo: Estilo, tam: float = 30, color: str | None = None,
          negrita: bool = False) -> Text:
    return Text(s, font=estilo.fuente, font_size=tam, color=color or estilo.texto,
                weight=BOLD if negrita else NORMAL)


def grilla(estilo: Estilo, L: Layout, paso: float = 0.75) -> VGroup:
    lineas = VGroup()
    for x in np.arange(-L.ancho / 2, L.ancho / 2 + 1e-6, paso):
        lineas.add(Line([x, -L.alto / 2, 0], [x, L.alto / 2, 0]))
    for y in np.arange(-L.alto / 2, L.alto / 2 + 1e-6, paso):
        lineas.add(Line([-L.ancho / 2, y, 0], [L.ancho / 2, y, 0]))
    return lineas.set_stroke(estilo.grilla, width=1.5)


def cabecera(problema, estilo: Estilo, L: Layout) -> VGroup:
    grupo = VGroup()
    if problema.tema:
        tema = texto(problema.tema.upper(), estilo, 21, estilo.primario, negrita=True)
        grupo.add(tema.move_to([L.cx, L.y_tema, 0]))
    titulo = texto(problema.titulo, estilo, 42, negrita=True)
    if titulo.width > L.segura.ancho:
        titulo.scale_to_fit_width(L.segura.ancho)
    grupo.add(titulo.move_to([L.cx, L.y_titulo, 0]))
    return grupo


class IndicadorProgreso(VGroup):
    """Una fila de puntos: enunciado, cada paso, sustitución y resultado."""

    def __init__(self, n: int, estilo: Estilo, L: Layout):
        super().__init__()
        self.estilo = estilo
        self.puntos = [self._punto("pendiente") for _ in range(n)]
        self.add(*self.puntos)
        self.arrange(buff=0.30).move_to([L.cx, L.y_puntos, 0])

    def _punto(self, estado: str) -> Circle:
        e = self.estilo
        if estado == "actual":
            return Circle(radius=0.11).set_fill(e.primario, 1).set_stroke(width=0)
        if estado == "hecho":
            return Circle(radius=0.075).set_fill(e.primario, 0.55).set_stroke(width=0)
        return Circle(radius=0.075).set_fill(opacity=0).set_stroke(e.texto_suave, 2.5)

    def activar(self, i: int) -> AnimationGroup:
        anims = []
        for j, p in enumerate(self.puntos):
            estado = "hecho" if j < i else "actual" if j == i else "pendiente"
            anims.append(Transform(p, self._punto(estado).move_to(p.get_center())))
        return AnimationGroup(*anims)


class Chips(VGroup):
    """Datos del problema siempre visibles; las incógnitas muestran '?' hasta el final."""

    ALTO = 0.66

    def __init__(self, problema, estilo: Estilo, L: Layout, tpl: TexTemplate):
        super().__init__()
        self.problema, self.estilo, self.L, self.tpl = problema, estilo, L, tpl
        self.items = {k: self._chip(problema.magnitudes[k], resuelto=False) for k in problema.chips}
        self.add(*self.items.values())
        self._ordenar(self)

    def _ordenar(self, grupo: VGroup) -> VGroup:
        grupo.arrange(buff=0.2)
        # La fila entera tiene que caber en la zona segura: al resolver la
        # incognita el chip crece ("a = ?" -> "a = 2,54 m/s^2") y una fila
        # calculada sobre el ancho del cuadro se salia por la izquierda.
        if grupo.width > self.L.segura.ancho:
            grupo.scale_to_fit_width(self.L.segura.ancho)
        return grupo.move_to([self.L.cx, self.L.y_chips, 0])

    def _chip(self, mag, resuelto: bool) -> VGroup:
        e = self.estilo
        pendiente = mag.incognita and not resuelto
        valor = r"\col{acento}{?}" if pendiente else mag.valor_tex()
        tex = MathTex(rf"{mag.simbolo_tex()} = {valor}", tex_template=self.tpl,
                      font_size=34, color=e.texto)
        caja = RoundedRectangle(corner_radius=0.2, width=tex.width + 0.44, height=self.ALTO)
        if mag.incognita:
            caja.set_fill(e.acento, 0.14 if resuelto else 0.06).set_stroke(e.acento, 2.5)
        else:
            caja.set_fill(e.panel, 1).set_stroke(e.texto_suave, 1.5, opacity=0.6)
        return VGroup(caja, tex.move_to(caja))

    def aparecer(self):
        return LaggedStart(*[FadeIn(c, shift=DOWN * 0.15) for c in self.items.values()],
                           lag_ratio=0.15)

    def resolver(self) -> AnimationGroup:
        nuevos = VGroup(*[self._chip(self.problema.magnitudes[k], resuelto=True)
                          for k in self.items])
        self._ordenar(nuevos)
        return AnimationGroup(*[Transform(viejo, nuevo)
                                for viejo, nuevo in zip(self.items.values(), nuevos)])


def enunciado(problema, estilo: Estilo, L: Layout, tpl: TexTemplate) -> VGroup:
    cuerpo = Tex(r"\begin{minipage}{6.6cm}\raggedright\linespread{1.2}\selectfont "
                 + problema.enunciado + r"\end{minipage}", tex_template=tpl, color=estilo.texto)
    cuerpo.scale_to_fit_width(L.segura.ancho)
    if cuerpo.height > 2.8:          # deja libre la franja de subtítulos
        cuerpo.scale_to_fit_height(2.8)
    barra = Line(UP, DOWN).set_stroke(estilo.primario, 5)
    barra.set_height(cuerpo.height + 0.2).next_to(cuerpo, direction=np.array([-1, 0, 0]), buff=0.25)
    grupo = VGroup(barra, cuerpo)
    # La barra vertical se suma a la izquierda del texto: quien tiene que caber
    # en la zona segura es el grupo completo, no solo el párrafo.
    if grupo.width > L.segura.ancho:
        grupo.scale_to_fit_width(L.segura.ancho)
    return grupo.move_to([L.cx, (L.y_titulo_paso + L.y_ec_actual) / 2 - 0.05, 0])


def titulo_paso(numero: str | None, titulo: str, estilo: Estilo, L: Layout,
                color: str | None = None) -> VGroup:
    color = color or estilo.primario
    rotulo = texto(titulo, estilo, 30, color, negrita=True)
    grupo = VGroup()
    if numero:
        insignia = Circle(radius=0.25).set_fill(color, 1).set_stroke(width=0)
        num = texto(numero, estilo, 24, estilo.fondo, negrita=True).move_to(insignia)
        grupo.add(VGroup(insignia, num))
    grupo.add(rotulo).arrange(buff=0.22)
    if grupo.width > L.segura.ancho:
        grupo.scale_to_fit_width(L.segura.ancho)
    return grupo.move_to([L.cx, L.y_titulo_paso, 0])


class PilaEcuaciones:
    """La ecuación del paso actual va abajo y grande; las anteriores suben,
    se achican y se atenúan (se ven como máximo `max_previas`)."""

    ESCALA_PREVIA = 0.66

    def __init__(self, estilo: Estilo, L: Layout, tpl: TexTemplate, max_previas: int = 2):
        self.estilo, self.L, self.tpl, self.max_previas = estilo, L, tpl, max_previas
        self.ecs: list[MathTex] = []

    def crear(self, eq: str) -> MathTex:
        m = MathTex(eq, tex_template=self.tpl, font_size=54, color=self.estilo.texto)
        if m.width > self.L.ancho_max_ec:
            m.scale_to_fit_width(self.L.ancho_max_ec)
        if m.height > self.L.alto_max_ec:
            m.scale_to_fit_height(self.L.alto_max_ec)
        m.previa = False
        return m.move_to([self.L.cx, self.L.y_ec_actual, 0])

    def empujar(self, nueva: MathTex) -> list:
        """Anima las ecuaciones previas hacia arriba y reserva el lugar de `nueva`
        (que la escena escribe después con Write)."""
        anims = []
        limite = self.L.y_titulo_paso - 0.45
        y_base = nueva.get_top()[1] + 0.3
        quedan = []
        for m in reversed(self.ecs):
            factor = 1.0 if m.previa else self.ESCALA_PREVIA
            alto = m.height * factor
            y_centro = y_base + alto / 2
            if len(quedan) >= self.max_previas or y_centro + alto / 2 > limite:
                anims.append(FadeOut(m, shift=UP * 0.3))
                continue
            anims.append(m.animate.scale(factor).move_to([self.L.cx, y_centro, 0]).set_opacity(0.38))
            m.previa = True
            quedan.insert(0, m)
            y_base = y_centro + alto / 2 + 0.22
        self.ecs = quedan + [nueva]
        return anims

    def limpiar(self) -> list:
        anims = [FadeOut(m, shift=UP * 0.3) for m in self.ecs]
        self.ecs = []
        return anims


def caja_resultado(eq: str, estilo: Estilo, L: Layout, tpl: TexTemplate) -> VGroup:
    m = MathTex(eq, tex_template=tpl, font_size=70, color=estilo.texto)
    # La caja (texto + 2 x 0,38 de borde) no puede salirse de la zona segura: con el
    # tope fijo de 7,4 medía 8,16 y en los resultados anchos invadía el margen
    # izquierdo y la columna de botones.
    ancho_max = min(7.4, L.segura.ancho - 2 * 0.38 - 0.1)
    if m.width > ancho_max:
        m.scale_to_fit_width(ancho_max)
    caja = SurroundingRectangle(m, buff=0.38, corner_radius=0.22)
    caja.set_stroke(estilo.acento, 5).set_fill(estilo.acento, 0.10)
    return VGroup(caja, m).move_to([L.cx, L.y_resultado, 0])


class Subtitulos(VGroup):
    """Subtítulos palabra a palabra a partir del .srt de la narración.

    Muestra bloques de hasta MAX_PALABRAS (se corta también en cada pausa de
    la voz) y resalta la palabra que se está diciendo. Las letras deletreadas
    del guion se muestran como símbolos: "eme uno ge" -> "m₁ g".
    """

    MAX_PALABRAS = 6
    PAUSA_CORTE = 0.28           # s de silencio que abre un bloque nuevo
    PERMANENCIA = 0.7            # s que un bloque sigue visible tras su última palabra
    # El ancho de la zona segura: la columna de botones de la app se come el
    # borde derecho y un bloque más ancho se mete debajo de ella. El valor real
    # sale de ``L.segura.ancho``; este es el tope por si el layout no lo trae.
    ANCHO_MAX = 7.0
    # Letras deletreadas en la narración -> símbolo en el subtítulo. Solo
    # palabras que en el guion nunca se usan con otro sentido ("te" no se usa
    # como pronombre ni "ve" como verbo; por eso "ve" solo aparece en pares).
    SIMBOLOS = {"efe": "F", "eme": "m", "ge": "g", "ene": "N", "te": "T", "ka": "k",
                "ele": "L", "erre": "R", "equis": "x", "hache": "h", "omega": "ω",
                "lambda": "λ", "gamma": "γ", "mu": "μ"}
    PARES = {"mu ka": "μₖ", "mu ese": "μₛ", "eme uno": "m₁", "eme dos": "m₂",
             "ve cero": "v₀", "ve uno": "v₁", "ve dos": "v₂", "te uno": "T₁", "te dos": "T₂",
             "equis uno": "x₁", "equis dos": "x₂", "efe uno": "f₁", "efe dos": "f₂",
             "ere uno": "r₁", "ere dos": "r₂", "erre uno": "r₁", "erre dos": "r₂",
             "ene uno": "N₁", "ene dos": "N₂", "a uno": "a₁", "a dos": "a₂", "efe ese": "fₛ",
             "efe ka": "fₖ", "ve cuadrado": "v²"}

    def __init__(self, palabras, estilo: Estilo, L: Layout, simbolos: dict | None = None,
                 y_min: float | None = None, reloj=None):
        super().__init__()
        # Reloj de la escena (``lambda: escena.renderer.time``). Sumar los dt del
        # updater atrasa los subtítulos: Manim entrega dt = 0 en el primer cuadro
        # de cada play/wait, así que se pierde 1/30 s por animación (~1,5 s al final
        # de un corto con 45 animaciones). Sin reloj se usa la suma de dt, como antes.
        self.reloj = reloj
        self.estilo = estilo
        self.y_min = y_min   # borde inferior permitido (franja que tapa la red social)
        self.frases = {**self.SIMBOLOS, **self.PARES,
                       **{k.lower(): v for k, v in (simbolos or {}).items()}}
        self.largo_frase = max(len(k.split()) for k in self.frases)
        self.bloques = self._agrupar(self._como_simbolos(palabras))
        self.modelos = [self._armar(b, L) for b in self.bloques]
        # Cada bloque tiene un casillero fijo en la escena y los ocultos quedan sin
        # puntos (Manim no los dibuja). No se cambian los hijos a mitad de una
        # animación: Manim fija al comienzo de cada una qué objetos dibuja, y un
        # bloque retirado seguiría apareciendo como imagen fantasma.
        self.casilleros = [m.copy() for m in self.modelos]
        for c in self.casilleros:
            self._vaciar(c)
        self.add(*self.casilleros)
        inicios = [b[0].inicio for b in self.bloques]
        self.intervalos = [(ini, min(b[-1].fin + self.PERMANENCIA, sig))
                           for ini, b, sig in zip(inicios, self.bloques, inicios[1:] + [float("inf")])]
        self.t, self.estado = 0.0, None
        self.add_updater(self._actualizar)

    @staticmethod
    def _limpia(texto: str) -> str:
        return texto.lower().strip(".,;:¿?¡!\"'()")

    def _como_simbolos(self, palabras):
        """Reemplaza las frases deletreadas más largas primero ("mu ka" antes que "mu")."""
        from .timestamps import Palabra
        salida, i = [], 0
        while i < len(palabras):
            for n in range(min(self.largo_frase, len(palabras) - i), 0, -1):
                frase = " ".join(self._limpia(p.texto) for p in palabras[i:i + n])
                if frase in self.frases:
                    salida.append(Palabra(self.frases[frase], palabras[i].inicio, palabras[i + n - 1].fin))
                    i += n
                    break
            else:
                salida.append(palabras[i])
                i += 1
        return salida

    def _agrupar(self, palabras):
        # Un trozo escrito puede valer varias palabras: "9,8 m/s²" ocupa dos en
        # pantalla y siete en la voz. Pesa por el máximo de ambas, o el bloque
        # sale ancho (se mete en la columna de botones) o dura demasiado.
        bloques, actual, peso = [], [], 0
        for p in palabras:
            suyo = max(len(p.texto.split()), getattr(p, "peso", 1), 1)
            if actual and (peso + suyo > self.MAX_PALABRAS
                           or p.inicio - actual[-1].fin > self.PAUSA_CORTE):
                bloques.append(actual)
                actual, peso = [], 0
            actual.append(p)
            peso += suyo
        if actual:
            bloques.append(actual)
        return bloques

    def _armar(self, bloque, L: Layout) -> VGroup:
        e = self.estilo
        ancho_max = min(self.ANCHO_MAX, L.segura.ancho)
        palabras = [p.texto for p in bloque]
        frase = " ".join(palabras)
        texto_ = Text(frase, font=e.fuente, font_size=34, weight=BOLD, color=e.texto, disable_ligatures=True)
        if texto_.width > ancho_max:            # dos líneas, cortando al medio
            corte = len(palabras) // 2
            frase = " ".join(palabras[:corte]) + "\n" + " ".join(palabras[corte:])
            texto_ = Text(frase, font=e.fuente, font_size=34, weight=BOLD, color=e.texto,
                          disable_ligatures=True, line_spacing=0.8)
            if texto_.width > ancho_max:
                texto_.scale_to_fit_width(ancho_max)
        panel = RoundedRectangle(corner_radius=0.18, width=texto_.width + 0.5, height=texto_.height + 0.32)
        panel.set_fill(e.fondo, 0.78).set_stroke(width=0)
        y = L.y_subtitulos
        if self.y_min is not None:
            y = max(y, self.y_min + panel.height / 2)
        grupo = VGroup(panel, texto_.move_to(panel)).move_to([L.cx, y, 0])
        grupo.rangos = self._rangos(frase, palabras, len(texto_.submobjects))
        return grupo

    @staticmethod
    def _rangos(frase: str, palabras: list[str], n_glifos: int) -> list[tuple[int, int]]:
        """Rango de submobjects de cada palabra. Según la versión de Manim, los
        espacios y saltos de línea cuentan o no como submobjects: se deduce del total."""
        if n_glifos == len(frase):
            cuenta = lambda ch: True
        elif n_glifos == len(frase.replace("\n", "")):
            cuenta = lambda ch: ch != "\n"
        else:
            cuenta = lambda ch: not ch.isspace()
        mapa, g = [], 0
        for ch in frase:
            mapa.append(g if cuenta(ch) else None)
            g += cuenta(ch)
        rangos, pos = [], 0
        for w in palabras:
            ini = frase.find(w, pos)
            pos = ini + len(w)
            idx = [mapa[k] for k in range(ini, pos) if mapa[k] is not None]
            rangos.append((min(idx), max(idx) + 1) if idx else (0, 0))
        return rangos

    @staticmethod
    def _vaciar(g):
        for s in g.get_family():
            s.points = np.zeros((0, 3))

    @staticmethod
    def _llenar(g, modelo):
        for s, m in zip(g.get_family(), modelo.get_family()):
            s.points = m.points.copy()

    def _actualizar(self, _m, dt):
        self.t = self.reloj() if self.reloj is not None else self.t + dt
        b = next((k for k, (ini, fin) in enumerate(self.intervalos) if ini - 0.05 <= self.t < fin), None)
        w = None
        if b is not None:
            w = max((k for k, p in enumerate(self.bloques[b]) if p.inicio <= self.t), default=None)
        if (b, w) == self.estado:
            return
        anterior = self.estado[0] if self.estado else None
        self.estado = (b, w)
        if anterior is not None and anterior != b:
            self._vaciar(self.casilleros[anterior])
        if b is None:
            return
        casillero = self.casilleros[b]
        if anterior != b:
            self._llenar(casillero, self.modelos[b])
        texto_ = casillero[1]
        texto_.set_color(self.estilo.texto)
        if w is not None:
            a, c = self.modelos[b].rangos[w]
            texto_[a:c].set_color(self.estilo.acento)


def nota(s: str, estilo: Estilo, tpl: TexTemplate, debajo_de: VMobject,
         y_min: float | None = None, ancho_max: float = 7.4) -> Tex:
    """Nota bajo la caja de resultado. Si se da `y_min`, se achica para no bajar de ahí."""
    t = Tex(r"\begin{minipage}{6.2cm}\centering " + s + r"\end{minipage}",
            tex_template=tpl, color=estilo.texto_suave)
    t.scale_to_fit_width(ancho_max)
    if t.height > 1.3:
        t.scale_to_fit_height(1.3)
    t.next_to(debajo_de, DOWN, buff=0.4 if y_min is None else 0.3)
    if y_min is not None and t.get_bottom()[1] < y_min:
        tope = t.get_top()[1]
        t.scale_to_fit_height(max(0.3, tope - y_min)).align_to([0, tope, 0], UP)
    return t


def firma(estilo: Estilo, L: Layout) -> Text:
    """La marca de agua fija del canal, dibujada dentro del render.

    Va en la esquina que corresponde al formato (inferior izquierda en el corto
    vertical, inferior derecha en el largo horizontal) y es el único elemento
    que puede quedar fuera de la zona segura: en el corto vive a propósito
    dentro de la franja que tapa la interfaz, por encima del caption.

    ``FISICA_REELS_FIRMA_DY`` la sube (en unidades de Manim) cuando el QA
    detecta que la app la está tapando; el tope es ``L.firma.y_tope``.
    """
    f = L.firma
    if f is None or not f.texto:
        return VGroup()
    t = Text(f.texto, font=estilo.fuente, font_size=f.tam, color=estilo.texto,
             disable_ligatures=True)
    t.set_opacity(f.opacidad)
    t.set_stroke(estilo.fondo, width=2.2, opacity=0.35, background=True)
    y = min(f.y + float(os.environ.get("FISICA_REELS_FIRMA_DY", 0.0)), f.y_tope)
    if f.anclaje == "der":
        t.move_to([f.x - t.width / 2, y, 0])
    else:
        t.move_to([f.x + t.width / 2, y, 0])
    return t
