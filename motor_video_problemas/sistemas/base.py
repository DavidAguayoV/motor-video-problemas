"""Clase base de los sistemas físicos animados.

Un sistema dibuja el montaje (bloques, planos, poleas), expone *acciones* que
los YAML invocan paso a paso (``fuerzas``, ``resaltar``, ``mover``...) y avanza
su propia simulación con un reloj que corre en paralelo a las ecuaciones.

Todo lo que se mueve se controla con ValueTrackers (crecer, enfatizar,
atenuar, tiempo simulado) y se redibuja cada cuadro. Así una flecha puede
resaltarse mientras el bloque que la lleva está acelerando, sin conflictos
entre animaciones. Los rótulos de las flechas los ubica ``GestorEtiquetas``
(etiquetas.py) para que no se superpongan.

Piezas reutilizables para escribir sistemas nuevos:
    Cuerpo             bloque rectangular (opcionalmente inclinado) que sigue pos_en(t)
    Vector             flecha con rótulo anclada a un punto móvil
    crear_fuerzas()    fuerzas del YAML con largo proporcional a su magnitud
    crear_ejes()       ejes x-y punteados que acompañan a un cuerpo
    crear_fantasma()   segundo bloque translúcido para comparar casos
    s(t, a)            desplazamiento en pantalla de un MRUA (½·a·t²·escala)
    obstaculos_extra() cuerdas, superficies y rótulos fijos que los rótulos deben evitar
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from manim import (DOWN, LEFT, RIGHT, UP, Arrow, DashedLine, FadeIn, LaggedStart, MathTex, Mobject,
                   Rectangle, RoundedRectangle, ValueTracker, VGroup, VMobject, always_redraw,
                   there_and_back)

from ..config import ErrorConfig
from ..etiquetas import GestorEtiquetas, caja_mobject


@dataclass
class Contexto:
    """Tiempos que la escena le entrega al sistema al ejecutar una acción."""
    duracion_fase: float
    t_restante: float          # hasta el final del video
    t_hasta_resultado: float   # hasta que empieza la fase de resultado
    duracion_resultado: float


def accion(nombre: str):
    """Marca un método como acción invocable desde el YAML."""
    def deco(f):
        f._accion = nombre
        return f
    return deco


DIRECCIONES = {"derecha": RIGHT, "izquierda": LEFT, "arriba": UP, "abajo": DOWN}


def direccion(valor) -> np.ndarray:
    """'derecha' | 'izquierda' | 'arriba' | 'abajo' | ángulo en grados | vector."""
    if isinstance(valor, str):
        if valor not in DIRECCIONES:
            raise ErrorConfig(f"dirección '{valor}' desconocida (usa {', '.join(DIRECCIONES)} o un ángulo)")
        return DIRECCIONES[valor].astype(float)
    if isinstance(valor, (int, float)):
        ang = np.radians(float(valor))
        return np.array([np.cos(ang), np.sin(ang), 0.0])
    v = np.asarray(valor, dtype=float)
    return v / np.linalg.norm(v)


def _funcion(x):
    return x if callable(x) else (lambda: x)


def poligono_rect(centro, ancho: float, alto: float, angulo: float = 0.0) -> np.ndarray:
    ca, sa = np.cos(angulo), np.sin(angulo)
    return np.array([[centro[0] + ca * sx * ancho / 2 - sa * sy * alto / 2,
                      centro[1] + sa * sx * ancho / 2 + ca * sy * alto / 2]
                     for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def poligono_circulo(centro, radio: float, lados: int = 12) -> np.ndarray:
    ang = np.linspace(0, 2 * np.pi, lados, endpoint=False)
    return np.column_stack([centro[0] + radio * np.cos(ang), centro[1] + radio * np.sin(ang)])


class Vector:
    """Flecha con rótulo que sigue a un punto móvil.

    `lado` es la posición preferida del rótulo; si ahí choca con algo, el
    gestor de etiquetas prueba las otras candidatas (ver `candidatos`).
    """

    def __init__(self, sistema: "Sistema", origen, dir_, largo, rol: str,
                 etiqueta: str | None = None, lado=None, grosor: float = 9.0,
                 tam_etiqueta: float = 50, opacidad: float = 1.0):
        self.largo_variable = callable(largo)    # p.ej. la velocidad, que nace con largo cero
        self.origen, self.dir, self.largo = _funcion(origen), _funcion(dir_), _funcion(largo)
        self.color = sistema.color(rol)
        self.grosor = grosor
        self.lado = direccion(lado) if lado is not None else None
        self.opacidad = opacidad
        self.crec = ValueTracker(0.0)   # 0 = oculta, 1 = largo completo
        self.enf = ValueTracker(0.0)    # énfasis (grosor extra)
        self.opac = ValueTracker(1.0)   # atenuación
        self.flecha = always_redraw(self._dibujar)
        self.grupo = VGroup(self.flecha)
        self.etiqueta = None
        if etiqueta:
            self.etiqueta = sistema.tex(etiqueta, color=self.color, font_size=tam_etiqueta)
            self.ancho_etq, self.alto_etq = self.etiqueta.width, self.etiqueta.height
            self.etiqueta.set_opacity(0)
            self.grupo.add(self.etiqueta)

    def geometria(self):
        o = np.array(self.origen(), dtype=float)
        d = np.array(self.dir(), dtype=float)
        d /= np.linalg.norm(d)
        return o, d, float(self.largo()) * self.crec.get_value()

    def candidatos(self, o, d, L) -> list[tuple[str, np.ndarray]]:
        """Posiciones posibles del rótulo, en orden de preferencia."""
        punta = o + d * L
        p1 = np.array([-d[1], d[0], 0.0])
        ext = lambda n: abs(n[0]) * self.ancho_etq / 2 + abs(n[1]) * self.alto_etq / 2 + 0.12
        # Un rótulo lateral nunca se extiende por detrás del origen de su flecha
        # (ahí suele estar el cuerpo): importa en flechas cortas.
        minimo = ext(d) - 0.07
        junto = o + d * max(L - min(0.2, L / 4), minimo)
        medio = o + d * max(L * 0.5, minimo)
        pos = {"lado1": junto + p1 * ext(p1), "lado2": junto - p1 * ext(p1),
               "punta": punta + d * ext(d),
               "medio1": medio + p1 * ext(p1), "medio2": medio - p1 * ext(p1)}
        pref = self.lado if self.lado is not None else (RIGHT if abs(d[1]) > abs(d[0]) else UP)
        a, b = ("1", "2") if np.dot(pref, p1) >= 0 else ("2", "1")
        if abs(np.dot(pref, d)) > 0.5:
            orden = ["punta", "lado" + a, "lado" + b, "medio" + a, "medio" + b]
        else:
            orden = ["lado" + a, "punta", "lado" + b, "medio" + a, "medio" + b]
        return [(k, pos[k]) for k in orden]

    def opacidad_rotulo(self) -> float:
        """Opacidad del rótulo: aparece en la segunda mitad del crecimiento (así no
        choca con el cuerpo) y, en flechas que nacen con largo cero, espera a que crezcan."""
        o, d, L = self.geometria()
        aparicion = min(1.0, max(0.0, (self.crec.get_value() - 0.5) / 0.4))
        visible = min(1.0, max(0.0, (L - 0.25) / 0.35)) if self.largo_variable else min(1.0, L / 0.35)
        return self.opac.get_value() * visible * aparicion

    def candidatos_rotulo(self):
        return self.candidatos(*self.geometria())

    def _dibujar(self):
        o, d, L = self.geometria()
        # una flecha que nace con largo cero (velocidad) se vería como un punto suelto
        if L < (0.12 if self.largo_variable else 0.03):
            return VMobject()
        e = self.enf.get_value()
        f = Arrow(o, o + d * L, buff=0, stroke_width=self.grosor * (1 + 0.9 * e),
                  tip_length=min(0.32, 0.5 * L) * (self.grosor / 9) ** 0.5 * (1 + 0.3 * e),
                  max_tip_length_to_length_ratio=1, max_stroke_width_to_length_ratio=1000,
                  color=self.color)
        return f.set_opacity(self.opac.get_value() * self.opacidad)

    def crecer(self):
        return self.crec.animate.set_value(1.0)

    def enfatizar(self):
        return self.enf.animate(rate_func=there_and_back).set_value(1.0)

    def atenuar(self, valor: float = 0.3):
        return self.opac.animate.set_value(valor)


class RotuloLibre:
    """Rótulo que no pertenece a una flecha (p.ej. 'sin fricción' del bloque
    fantasma). El gestor de etiquetas lo ubica en la dirección candidata que no
    choque con nada, igual que a los rótulos de las fuerzas."""

    def __init__(self, id_: str, etiqueta, centro, distancia_borde, direcciones, opacidad):
        self.id, self.etiqueta = id_, etiqueta
        self.centro, self.distancia_borde = centro, distancia_borde
        self.direcciones, self.opacidad = direcciones, opacidad
        self.ancho_etq, self.alto_etq = etiqueta.width, etiqueta.height

    def opacidad_rotulo(self) -> float:
        return self.opacidad()

    def candidatos_rotulo(self):
        c = np.asarray(self.centro(), dtype=float)
        salida = []
        for clave, d in self.direcciones:
            ext = abs(d[0]) * self.ancho_etq / 2 + abs(d[1]) * self.alto_etq / 2 + 0.12
            salida.append((clave, c + d * (self.distancia_borde(d) + ext)))
        return salida


def distancia_al_borde(ancho: float, alto: float, angulo: float, d) -> float:
    """Distancia del centro de un rectángulo (girado `angulo`) a su borde en la dirección d."""
    c, s = np.cos(angulo), np.sin(angulo)
    dx, dy = c * d[0] + s * d[1], -s * d[0] + c * d[1]
    tx = (ancho / 2) / abs(dx) if abs(dx) > 1e-9 else np.inf
    ty = (alto / 2) / abs(dy) if abs(dy) > 1e-9 else np.inf
    return min(tx, ty)


class Cuerpo:
    """Bloque rectangular (inclinado `angulo` rad) cuyo centro es pos_en(t)."""

    def __init__(self, sistema: "Sistema", pos_en, ancho: float, alto: float,
                 rotulo: str = "", angulo: float = 0.0, tam_rotulo: float = 56):
        self.sis, self.pos_en = sistema, pos_en
        self.ancho, self.alto, self.angulo = ancho, alto, angulo
        e = sistema.estilo
        caja = RoundedRectangle(corner_radius=0.08, width=ancho, height=alto)
        caja.set_fill(e.cuerpo, 1).set_stroke(e.cuerpo_borde, 3).rotate(angulo)
        self.mob = VGroup(caja)
        if rotulo:
            self.mob.add(sistema.tex(rotulo, font_size=tam_rotulo).move_to(caja))
        self.mob.add_updater(lambda m: m.move_to(self.centro()))
        self.mob.move_to(self.centro())
        # 'figura: <nombre>' en el sistema del YAML: el cuerpo se dibuja con una figura
        # registrada por el usuario (motor_video_problemas/extensiones.py). Sin la clave, bloque.
        from ..extensiones import FIGURAS, figura_de
        figura = figura_de(sistema, rotulo)
        if figura:
            self.mob = FIGURAS[figura](self, rotulo, tam_rotulo)

    def centro(self) -> np.ndarray:
        return np.asarray(self.pos_en(self.sis.t), dtype=float)

    def normal(self) -> np.ndarray:
        return np.array([-np.sin(self.angulo), np.cos(self.angulo), 0.0])

    def poligono(self) -> np.ndarray:
        return poligono_rect(self.centro(), self.ancho, self.alto, self.angulo)

    def borde(self, d: np.ndarray) -> np.ndarray:
        """Punto del contorno en la dirección d desde el centro."""
        c, s = np.cos(self.angulo), np.sin(self.angulo)
        dx, dy = c * d[0] + s * d[1], -s * d[0] + c * d[1]      # d en ejes del bloque
        tx = (self.ancho / 2) / abs(dx) if abs(dx) > 1e-9 else np.inf
        ty = (self.alto / 2) / abs(dy) if abs(dy) > 1e-9 else np.inf
        return self.centro() + d * min(tx, ty)

    def origen(self, tipo: str, d: np.ndarray):
        if tipo == "centro":
            return self.centro
        if tipo == "base":
            return lambda: self.centro() - self.normal() * self.alto / 2
        if tipo == "borde":
            return lambda: self.borde(d)
        raise ErrorConfig(f"origen '{tipo}' desconocido (usa centro, borde o base)")

    def marca_en(self, t: float) -> Rectangle:
        r = Rectangle(width=self.ancho, height=self.alto).rotate(self.angulo)
        return r.move_to(self.pos_en(t)).set_stroke(self.sis.estilo.cuerpo_borde, 2,
                                                    opacity=self.sis.OPACIDAD_ESTELA)


class Crono:
    """Reloj de simulación independiente (oscilación, choque, expansión...).

    Corre en paralelo a las ecuaciones: una acción lo arranca y el movimiento
    sigue su curso en las fases siguientes, sin depender de la duración de la
    animación que lo disparó.
    """

    def __init__(self):
        self.t, self.corriendo, self.t_max, self.ritmo = 0.0, False, None, 1.0

    def tick(self, dt: float):
        if not self.corriendo:
            return
        self.t += dt * self.ritmo
        if self.t_max is not None and self.t >= self.t_max:
            self.t, self.corriendo = self.t_max, False


class Sistema:
    """Interfaz que la escena base espera de cualquier sistema físico."""

    tipo = "?"
    LARGO_MAX, LARGO_MIN = 1.3, 0.45     # largo de la flecha más grande / más chica
    OPACIDAD_ESTELA = 0.35
    # reacciones con brazos (alegría, duda): solo donde ninguna cuerda se amarra a la
    # punta de la aleta; en el resto se piden con {tipo: alegria, brazos: true}
    BRAZOS_LIBRES = False
    MARCAS = 7                           # marcas estroboscópicas que deja 'mover'

    def __init__(self, problema, params: dict, estilo, zona, tpl):
        self.prob, self.p, self.estilo, self.zona, self.tpl = problema, params, estilo, zona, tpl
        self.t = 0.0             # tiempo simulado [s]
        self.t_max = None
        self.corriendo = False
        self.T_mov = 1.0         # duración total del movimiento
        self.escala = 0.0        # unidades de pantalla por metro
        self.capa = VGroup()     # todo lo que la escena agrega a pantalla
        self.estela = VGroup()   # marcas estroboscópicas
        self.cuerpos_moviles: list[Cuerpo] = []
        self.dt_marca = 0.0
        self.prox_marca = 0.0
        self.vectores: dict[str, Vector] = {}
        self.fuerzas: list[str] = []
        self.op_fantasma = None
        self.op_ejes = None
        self._rotulos_ejes = None
        self._fantasma = None
        self.rotulos_libres: list[RotuloLibre] = []
        self.cronos: dict[str, Crono] = {}
        self.gestor = GestorEtiquetas(self)
        # 'mover: {tiempo: fisico}': el reloj simulado avanza a 'ritmo' × el real (cámara
        # lenta) y cada cuerpo se detiene al completar el recorrido (s_tope, en pantalla).
        # Por defecto 1,0 y None: 'mover' se comporta exactamente como siempre.
        self.ritmo = 1.0
        self.s_tope = None
        self._rotulo_ritmo = None
        self.animos = {}         # extensiones con estado propio por cuerpo (vacío por defecto)

    # ---- relojes independientes ------------------------------------------------------
    def crono(self, nombre: str) -> Crono:
        return self.cronos.setdefault(nombre, Crono())

    def arrancar(self, nombre: str, duracion: float | None = None, ritmo: float = 1.0) -> Crono:
        """Pone el reloj `nombre` en cero y lo echa a andar (se detiene en `duracion`)."""
        c = self.crono(nombre)
        c.t, c.t_max, c.ritmo, c.corriendo = 0.0, duracion, ritmo, True
        return c

    def detener(self, nombre: str):
        self.crono(nombre).corriendo = False

    def tc(self, nombre: str) -> float:
        """Tiempo transcurrido en el reloj `nombre` (0 si nunca arrancó)."""
        c = self.cronos.get(nombre)
        return c.t if c is not None else 0.0

    def progreso(self, nombre: str, duracion: float, suave: bool = True) -> float:
        """Fracción [0, 1] del reloj `nombre` respecto de `duracion` (con suavizado)."""
        x = min(1.0, max(0.0, self.tc(nombre) / duracion)) if duracion > 0 else 1.0
        return x * x * (3 - 2 * x) if suave else x

    # ---- lo que cada sistema implementa ------------------------------------------
    def construir(self) -> list:
        """Arma los mobjects en ``self.capa`` y devuelve las animaciones de aparición."""
        raise NotImplementedError

    def recorrido(self) -> tuple[float, float]:
        """(recorrido disponible en pantalla, aceleración máxima en m/s²) para `mover`."""
        raise NotImplementedError

    def aceleraciones(self) -> list[float]:
        """Aceleraciones (m/s²) de los cuerpos que mueve 'mover', el real primero y luego
        los fantasmas. Lo usa ``mover: {tiempo: fisico}``; por defecto, la máxima."""
        return [self.recorrido()[1]]

    def al_resultado(self) -> list:
        """Animaciones que el sistema agrega solo en la fase de resultado (la pizarra
        revela sus incógnitas; el gráfico marca sus puntos). Por defecto, ninguna."""
        return []

    def direcciones(self) -> dict:
        """Nombres de dirección propios del sistema (p.ej. 'baja_plano')."""
        return {}

    def obstaculos_extra(self) -> dict:
        """Lo que los rótulos deben evitar además de flechas y cuerpos:
        {'segmentos': [(p, q, peso, nombre)], 'poligonos': [(pts, peso, nombre)],
         'cajas': [(caja, nombre)]}."""
        return {}

    def cajas_visibles(self, nombre: str) -> list:
        """Las cajas de ``self._cajas`` que de verdad se ven en este cuadro.

        Una entrada puede ser la caja ya calculada —cuenta siempre— o el
        componente mismo. Si el componente lleva un tracker ``op`` (las barras
        de energía, que aparecen a mitad del video), solo estorba mientras está
        visible: contarlo desde el principio alejaba rótulos de un obstáculo
        que todavía no existía, y llenaba el informe de conflictos fantasma.
        """
        salida = []
        for c in getattr(self, "_cajas", ()):
            if isinstance(c, (tuple, list)):
                salida.append((c, nombre))
                continue
            op = getattr(c, "op", None)
            if op is None or op.get_value() > 0.15:
                salida.append((c.caja(), nombre))
        return salida

    # ---- API usada por la escena ------------------------------------------------
    def ejecutar(self, acciones, ctx: Contexto) -> list:
        metodos = self._metodos()
        anims = []
        for a in acciones:
            if a.nombre not in metodos:
                raise ErrorConfig(f"{self.prob.ruta.name}: el sistema '{self.tipo}' no tiene la acción "
                                  f"'{a.nombre}'. Disponibles: {', '.join(sorted(metodos))}")
            r = metodos[a.nombre](a.args, ctx)
            if r:
                anims.extend(r if isinstance(r, list) else [r])
        return anims

    def reloj(self) -> Mobject:
        """Mobject invisible cuyo updater avanza la simulación cuadro a cuadro."""
        m = Mobject()
        m.add_updater(lambda _m, dt: self._tick(dt))
        return m

    def obstaculos(self):
        """Segmentos, polígonos y cajas visibles, para el gestor de etiquetas."""
        segs = []
        for vid, v in self.vectores.items():
            if v.crec.get_value() < 0.05 or v.opac.get_value() * v.opacidad < 0.15:
                continue
            o, d, L = v.geometria()
            if L > 0.05:
                segs.append((o, o + d * L, 1.0, f"la flecha '{vid}'", vid))
        polys = [(c.poligono(), 1.5, "un cuerpo") for c in self.cuerpos_moviles]
        cajas = []
        if self._rotulo_ritmo is not None:
            cajas.append((caja_mobject(self._rotulo_ritmo), "el rótulo de cámara lenta"))
        for animo in self.animos.values():
            cajas += animo.cajas()
        if self.op_ejes is not None and self.op_ejes.get_value() > 0.3:
            cajas += [(caja_mobject(r), "un rótulo de eje") for r in self._rotulos_ejes]
        if self.op_fantasma is not None and self.op_fantasma.get_value() > 0.3:
            pos_en, ancho, alto, angulo = self._fantasma
            # translúcido: un rótulo encima se lee bien, así que casi no penaliza
            polys.append((poligono_rect(pos_en(self.t), ancho, alto, angulo), 0.25, "el bloque fantasma"))
        extra = self.obstaculos_extra()
        segs += [(np.asarray(p), np.asarray(q), peso, nombre, None)
                 for p, q, peso, nombre in extra.get("segmentos", [])]
        polys += extra.get("poligonos", [])
        cajas += extra.get("cajas", [])
        return segs, polys, cajas

    def rotulos_ordenados(self) -> list:
        """Rótulos que ubica el gestor, en orden de prioridad: fuerzas, rótulos
        libres (fantasma) y al final la cinemática (a, v)."""
        fuerzas = [(k, v) for k, v in self.vectores.items() if v.etiqueta is not None and not k.startswith("_")]
        cinematica = [(k, v) for k, v in self.vectores.items() if v.etiqueta is not None and k.startswith("_")]
        return fuerzas + [(r.id, r) for r in self.rotulos_libres] + cinematica

    # ---- simulación ----------------------------------------------------------------
    def s(self, t: float, a: float) -> float:
        """Desplazamiento en pantalla de un MRUA que parte del reposo (con tope si
        'mover' es físico: el cuerpo se detiene al final del recorrido)."""
        s = 0.5 * a * t * t * self.escala
        if self.s_tope is not None:
            s = max(-self.s_tope, min(s, self.s_tope))
        return s

    def _tick(self, dt: float):
        for c in self.cronos.values():
            c.tick(dt)
        if not self.corriendo:
            return
        self.t += dt * self.ritmo
        if self.t_max is not None and self.t >= self.t_max:
            self.t, self.corriendo = self.t_max, False
        while self.dt_marca and self.t >= self.prox_marca - 1e-9 and self.prox_marca <= self.T_mov + 1e-9:
            for c in self.cuerpos_moviles:
                self.estela.add(c.marca_en(self.prox_marca))
            self.prox_marca += self.dt_marca

    # ---- piezas reutilizables --------------------------------------------------------
    def dir(self, valor) -> np.ndarray:
        propias = self.direcciones()
        if isinstance(valor, str) and valor in propias:
            return direccion(propias[valor])
        return direccion(valor)

    def crear_fuerzas(self, specs: list, cuerpos: dict[str, Cuerpo]):
        """Crea las fuerzas del YAML. Largo ∝ magnitud (común a todo el sistema)."""
        mags = {f["id"]: abs(self.val(f.get("mag", 1))) for f in specs}
        m_max = max(mags.values(), default=1.0) or 1.0
        por_defecto = next(iter(cuerpos))
        for f in specs:
            fid = f["id"]
            clave = f.get("cuerpo", por_defecto)
            if clave not in cuerpos:
                raise ErrorConfig(f"{self.prob.ruta.name}: fuerza '{fid}' sobre cuerpo '{clave}' "
                                  f"inexistente (hay: {', '.join(cuerpos)})")
            d = self.dir(f.get("dir", "derecha"))
            comp = bool(f.get("componente", False))
            largo = max(self.LARGO_MIN, self.LARGO_MAX * mags[fid] / m_max)
            origen = f.get("origen", "centro" if comp or f.get("rol") == "peso" else "borde")
            lado = self.dir(f["lado_etiqueta"]) if "lado_etiqueta" in f else None
            desfase = np.array([*f.get("desfase", [0.0, 0.0]), 0.0], dtype=float)
            cuerpo = cuerpos[clave]
            base = (lambda: cuerpo.centro()) if origen == "empuje" else cuerpo.origen(origen, d)
            v = Vector(self, (lambda b=base, df=desfase: b() + df), d, largo, f.get("rol", "dato"), f.get("tex"),
                       lado, grosor=5.5 if comp else 9.0, tam_etiqueta=40 if comp else 50,
                       opacidad=0.85 if comp else 1.0)
            if origen == "empuje":
                # fuerza que llega a una cara (una mano que empuja): la punta toca el cuerpo
                v.origen = (lambda c=cuerpo, dd=d, vv=v, df=desfase:
                            c.borde(-dd) - dd * float(vv.largo()) * vv.crec.get_value() + df)
            self.vectores[fid] = v
            if not comp:
                self.fuerzas.append(fid)

    def crear_ejes(self, cuerpo: Cuerpo, angulo: float = 0.0) -> VGroup:
        """Ejes punteados centrados en el cuerpo (x a lo largo de `angulo`)."""
        self.op_ejes = ValueTracker(0.0)
        ux = np.array([np.cos(angulo), np.sin(angulo), 0.0])
        uy = np.array([-np.sin(angulo), np.cos(angulo), 0.0])
        ex = cuerpo.ancho / 2 + 0.75
        ey = cuerpo.alto / 2 + 1.1

        def lineas():
            op = self.op_ejes.get_value()
            if op < 0.01:
                return VMobject()
            c = cuerpo.centro()
            g = VGroup(DashedLine(c - ux * (ex - 0.15), c + ux * ex, dash_length=0.1),
                       DashedLine(c - uy * (ey - 0.25), c + uy * ey, dash_length=0.1))
            return g.set_stroke(self.estilo.texto_suave, 2, opacity=0.65 * op)

        rotulos = VGroup(self.tex("x", font_size=34), self.tex("y", font_size=34))
        rotulos.set_color(self.estilo.texto_suave)

        def ubicar(g):
            c = cuerpo.centro()
            g[0].move_to(c + ux * ex - uy * 0.25)
            g[1].move_to(c + uy * (ey - 0.05) - ux * 0.28)
            g.set_opacity(self.op_ejes.get_value())
        rotulos.add_updater(ubicar)
        ubicar(rotulos)
        self._rotulos_ejes = rotulos
        return VGroup(always_redraw(lineas), rotulos)

    def crear_fantasma(self, pos_en, ancho: float, alto: float, angulo: float, etiqueta: str,
                       lado=UP, referencia=None, figura=None) -> VGroup:
        """Bloque translúcido que se mueve con otra aceleración (comparación).

        `lado`: dirección preferida, desde el centro del bloque, para su rótulo;
        si ahí choca con algo, el gestor de etiquetas prueba otros lados.
        `referencia`: centro del bloque real; el rótulo aparece recién cuando el
        fantasma se separó de él (antes están superpuestos y no aporta).
        `figura`: en vez del rectángulo, un mobject con ``ubicar(centro, op)`` (una figura
        propia, translúcida).
        """
        e = self.estilo
        self.op_fantasma = ValueTracker(0.0)
        caja = figura if figura is not None else \
            RoundedRectangle(corner_radius=0.08, width=ancho, height=alto).rotate(angulo)

        def seguir(g):
            op = self.op_fantasma.get_value()
            if figura is not None:
                figura.ubicar(pos_en(self.t), op)
                return
            g[0].move_to(pos_en(self.t)).set_stroke(e.texto_suave, 2.5, opacity=0.8 * op)
            g[0].set_fill(e.cuerpo, 0.25 * op)
        g = VGroup(caja)
        g.add_updater(seguir)
        seguir(g)
        if etiqueta:
            rotulo = self.tex(r"\text{" + etiqueta + "}", font_size=30).set_color(e.texto_suave)
            rotulo.set_opacity(0)
            base = direccion(lado)
            perp = np.array([-base[1], base[0], 0.0])

            def opacidad():
                op = self.op_fantasma.get_value()
                if referencia is not None:
                    sep = np.linalg.norm(np.asarray(pos_en(self.t)) - np.asarray(referencia()))
                    # aparece cuando se solapan menos de ~40 % (el gestor igual evita choques)
                    op *= min(1.0, max(0.0, (sep - 0.6 * ancho) / (0.3 * ancho)))
                return op
            direcciones = [("preferido", base), ("opuesto", -base), ("costado1", perp), ("costado2", -perp),
                           ("derecha", RIGHT.astype(float)), ("izquierda", LEFT.astype(float)),
                           ("arriba", UP.astype(float)), ("abajo", DOWN.astype(float))]
            self.rotulos_libres.append(RotuloLibre(
                "fantasma", rotulo, lambda: pos_en(self.t),
                lambda d: distancia_al_borde(ancho, alto, angulo, d), direcciones, opacidad))
            g.add(rotulo)
        self._fantasma = (pos_en, ancho, alto, angulo)
        return g

    # ---- utilidades ------------------------------------------------------------------
    def _metodos(self) -> dict:
        salida = {}
        for klass in reversed(type(self).__mro__):
            for nombre, f in vars(klass).items():
                if hasattr(f, "_accion"):
                    salida[f._accion] = getattr(self, nombre)
        return salida

    def color(self, rol: str) -> str:
        return self.estilo.color(rol)

    def tex(self, s: str, **kw) -> MathTex:
        kw.setdefault("color", self.estilo.texto)
        return MathTex(s, tex_template=self.tpl, **kw)

    def val(self, expr) -> float:
        return self.prob.evaluar(expr)

    def _ids(self, args) -> list[str]:
        if args is None:
            return list(self.fuerzas)
        ids = [args] if isinstance(args, str) else list(args)
        for i in ids:
            if i not in self.vectores:
                raise ErrorConfig(f"{self.prob.ruta.name}: no existe el vector '{i}'. "
                                  f"Definidos: {', '.join(k for k in self.vectores if not k.startswith('_'))}")
        return ids

    # ---- acciones comunes ------------------------------------------------------------
    @accion("fuerzas")
    def a_fuerzas(self, args, ctx):
        """Hace aparecer las flechas indicadas (todas si no se indica)."""
        return LaggedStart(*[self.vectores[i].crecer() for i in self._ids(args)], lag_ratio=0.35)

    @accion("dcl")
    def a_dcl(self, args, ctx):
        """Completa el diagrama de cuerpo libre con las fuerzas que falten."""
        faltan = [i for i in self.fuerzas if self.vectores[i].crec.get_value() < 0.5]
        return LaggedStart(*[self.vectores[i].crecer() for i in faltan], lag_ratio=0.3) if faltan else None

    @accion("resaltar")
    def a_resaltar(self, args, ctx):
        anims = []
        for i in self._ids(args):
            v = self.vectores[i]
            anims.append(v.enfatizar())
            if v.opac.get_value() < 1:
                anims.append(v.atenuar(1.0))
        return anims

    @accion("atenuar")
    def a_atenuar(self, args, ctx):
        return [self.vectores[i].atenuar() for i in self._ids(args)]

    @accion("restaurar")
    def a_restaurar(self, args, ctx):
        return [self.vectores[i].atenuar(1.0) for i in self._ids(args)]

    @accion("ocultar")
    def a_ocultar(self, args, ctx):
        return [self.vectores[i].crec.animate.set_value(0.0) for i in self._ids(args)]

    @accion("ejes")
    def a_ejes(self, args, ctx):
        if self.op_ejes is None:
            raise ErrorConfig(f"{self.prob.ruta.name}: el sistema '{self.tipo}' no dibuja ejes")
        return self.op_ejes.animate.set_value(1.0)

    @accion("mover")
    def a_mover(self, args, ctx):
        """Arranca el MRUA; dura hasta la mitad de la fase de resultado.

        La escala espacial se ajusta para que el cuerpo más rápido recorra todo
        el espacio disponible; el tiempo es real. Opción: {mover: {marcas: 7}}.

        Con ``{mover: {tiempo: fisico, recorrido: L}}`` el movimiento dura lo que dice
        la física (ver ``_mover_fisico``).
        """
        if isinstance(args, dict) and args.get("tiempo") is not None:
            if args["tiempo"] != "fisico":
                raise ErrorConfig(f"{self.prob.ruta.name}: mover: tiempo '{args['tiempo']}' desconocido "
                                  f"(el único modo es 'fisico')")
            return self._mover_fisico(args, ctx)
        recorrido, a_max = self.recorrido()
        T = ctx.t_hasta_resultado + 0.5 * ctx.duracion_resultado
        self.T_mov, self.t_max, self.corriendo = T, T, True
        self.escala = recorrido / (0.5 * a_max * T * T) if a_max > 0 else 0.0
        marcas = int(args.get("marcas", self.MARCAS)) if isinstance(args, dict) else self.MARCAS
        self.dt_marca = T / marcas
        self.prox_marca = self.dt_marca
        anims = [v.crecer() for k, v in self.vectores.items() if k.startswith("_")]
        if self.op_fantasma is not None:
            anims.append(self.op_fantasma.animate.set_value(1.0))
        return anims

    # ---- mover con el tiempo de la física (2026-09-30) ------------------------------------
    RALENTIS = (1.0, 0.75, 0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1)
    ACELERADOS = (1.5, 2.0, 3.0, 4.0, 5.0, 8.0, 10.0)
    PANTALLA_MIN, PANTALLA_MAX = 2.5, 4.0      # s que conviene que dure el movimiento en pantalla

    def _mover_fisico(self, args: dict, ctx):
        """``{mover: {tiempo: fisico, recorrido: L, ralenti: auto, llegada: [tB, tA]}}``.

        * ``recorrido``: metros que recorre cada cuerpo (el largo de la rampa). La escala
          es pantalla/metros, así que todos los cuerpos comparten metros **y segundos**:
          el más rápido llega antes y se detiene; el resto sigue hasta el final.
        * ``ralenti``: ``auto`` (defecto) elige un factor redondo para que el movimiento
          dure 2,5–4 s en pantalla, o un número (0,4 = cámara lenta al 40 %). Un solo
          factor para todos los cuerpos, rotulado en pantalla.
        * ``llegada``: claves de ``resultados`` con el tiempo de llegada de cada cuerpo
          (en el orden de ``aceleraciones()``: el real y luego el fantasma). Si alguno no
          calza con √(2L/a) en 1 %, el render se niega a partir.
        """
        nombre = self.prob.ruta.name
        if "recorrido" not in args:
            raise ErrorConfig(f"{nombre}: mover con tiempo físico necesita 'recorrido' (metros, p.ej. L)")
        L = abs(self.val(args["recorrido"]))
        acels = [abs(a) for a in self.aceleraciones() if a is not None]
        if L <= 0 or not acels or min(acels) <= 0:
            raise ErrorConfig(f"{nombre}: mover físico: recorrido y aceleraciones deben ser positivos "
                              f"(L = {L}, a = {acels})")
        recorrido, _ = self.recorrido()
        llegadas = [float(np.sqrt(2 * L / a)) for a in acels]
        T = max(llegadas)
        limite = ctx.t_restante - 0.6
        k = self._elegir_ritmo(args.get("ralenti", "auto"), T, limite, nombre)

        for clave, t_anim in zip(args.get("llegada") or [], llegadas):
            if clave not in self.prob.magnitudes:
                raise ErrorConfig(f"{nombre}: mover: llegada '{clave}' no está en datos ni resultados")
            t_yaml = self.prob.magnitudes[clave].valor
            if abs(t_anim - t_yaml) > 0.01 * t_yaml:
                raise ErrorConfig(f"{nombre}: mover: '{clave}' = {t_yaml:.3g} s en el YAML, pero con "
                                  f"L = {L:.3g} m el cuerpo tarda √(2L/a) = {t_anim:.3g} s")

        self.escala = recorrido / L
        self.s_tope = recorrido
        self.ritmo = k
        self.T_mov, self.t_max, self.corriendo = T, T, True
        marcas = int(args.get("marcas", self.MARCAS))
        self.dt_marca = T / marcas
        self.prox_marca = self.dt_marca
        print(f"REVISION {self.prob.id}: mover físico: L = {L:.3g} m, llegadas "
              + ", ".join(f"{t:.3g} s" for t in llegadas)
              + f"; ritmo {k:g}× → {T / k:.2f} s en pantalla")

        anims = [v.crecer() for k_, v in self.vectores.items() if k_.startswith("_")]
        if self.op_fantasma is not None:
            anims.append(self.op_fantasma.animate.set_value(1.0))
        if args.get("rotulo", True):
            anims.append(FadeIn(self._crear_rotulo_ritmo(k)))
        return anims

    def _elegir_ritmo(self, pedido, T: float, limite: float, nombre: str) -> float:
        if pedido not in (None, "auto"):
            k = float(self.val(pedido))
            if k <= 0:
                raise ErrorConfig(f"{nombre}: mover: ralenti debe ser positivo")
        elif T < self.PANTALLA_MIN:
            k = next((r for r in self.RALENTIS if T / r >= self.PANTALLA_MIN), self.RALENTIS[-1])
            # si no alcanza el tiempo que queda de video, menos cámara lenta
            mas_rapidos = [r for r in self.RALENTIS if r >= k and T / r <= limite]
            k = min(mas_rapidos) if mas_rapidos else 1.0
        elif T <= limite:
            k = 1.0
        else:
            k = next((r for r in self.ACELERADOS if T / r <= limite), self.ACELERADOS[-1])
        if T / k > limite:
            raise ErrorConfig(f"{nombre}: mover: el movimiento dura {T / k:.1f} s en pantalla y quedan "
                              f"{limite:.1f} s de video; adelanta 'mover' o sube 'ralenti'")
        return k

    def _crear_rotulo_ritmo(self, k: float):
        """"cámara lenta · 0,5×" arriba a la derecha de la escena (el gestor de rótulos lo evita)."""
        from manim import Text
        num = f"{k:g}".replace(".", ",")
        texto = "tiempo real" if k == 1 else (f"cámara lenta · {num}×" if k < 1 else f"acelerado · {num}×")
        t = Text(texto, font=self.estilo.fuente, font_size=26, color=self.estilo.texto_suave)
        z = self.zona
        t.move_to([z.der - t.width / 2 - 0.05, z.arriba - t.height / 2 - 0.08, 0])
        self._rotulo_ritmo = t
        self.capa.add(t)
        return t
