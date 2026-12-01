"""Escena base: lee un ``Problema`` y genera el reel completo.

Es la única escena de Manim del proyecto: el guion viene del YAML y la
animación física del sistema registrado en ``motor_video_problemas/sistemas``.

Con narración (``motor.voz.Narracion``) el video sigue al audio continuo:
cada fase empieza cuando la voz empieza su frase, las acciones con
``al_decir`` se disparan en el instante de esa palabra y los subtítulos salen
del .srt. Sin narración, los tiempos vienen del plan fijo de ``motor.tiempos``.
"""
from __future__ import annotations

import os

from manim import UP, Create, FadeIn, FadeOut, Scene, VMobject, Write

from . import componentes as C
from .config import ErrorConfig
from .estilos import LAYOUT
from .sistemas import crear_sistema
from .sistemas.base import Contexto
from .tiempos import planificar, planificar_con_voz
from .timestamps import instante_de


class EscenaProblema(Scene):
    T_ENTRADA = 0.5      # cambio de título, puntos, pila de ecuaciones
    T_PRINCIPAL = 1.2    # escritura de la ecuación + acciones inmediatas
    T_EVENTO = 0.8       # acciones disparadas por una palabra

    def __init__(self, problema, estilo, narracion=None, subtitulos=True, **kwargs):
        self.problema = problema
        self.estilo = estilo
        self.narracion = narracion
        self.con_subtitulos = subtitulos and narracion is not None
        self.atrasos = []
        self.revision: list[str] = []
        self.conflictos: list = []
        super().__init__(**kwargs)

    def construct(self):
        P, E, L, N = self.problema, self.estilo, LAYOUT, self.narracion
        tpl = C.crear_tex_template(E)
        if N is not None:
            self.plan = planificar_con_voz([m.inicio for m in N.marcas], N.fin)
        else:
            self.plan = planificar([p.peso for p in P.pasos], P.duracion)
        plan = self.plan
        ultima = len(plan.fases) - 1
        acciones = [P.acciones_enunciado, *[p.acciones for p in P.pasos],
                    P.sustitucion.acciones, P.resultado.acciones]
        self.instantes = self._instantes_al_decir(acciones)   # valida todo antes de renderizar

        self.sistema = sistema = crear_sistema(P, E, L.zona_sistema, tpl)
        aparicion = sistema.construir()
        puntos = C.IndicadorProgreso(len(plan.fases), E, L)
        chips = C.Chips(P, E, L, tpl)
        pila = C.PilaEcuaciones(E, L, tpl)

        # El gestor de rótulos va después de la capa: corre cuando cuerpos y flechas ya se movieron.
        self.add(sistema.reloj(), C.grilla(E, L), C.cabecera(P, E, L), puntos,
                 sistema.capa, sistema.gestor.mob, C.firma(E, L))
        if N is not None:
            self.add_sound(str(N.mp3))                 # la narración completa parte en t = 0
            if self.con_subtitulos:
                self.add(C.Subtitulos(N.palabras, E, L, P.simbolos_voz, reloj=lambda: self.renderer.time))

        # ---- Enunciado --------------------------------------------------------
        enun = C.enunciado(P, E, L, tpl)
        self._fase(0, [puntos.activar(0), FadeIn(enun, shift=UP * 0.2), chips.aparecer(), *aparicion],
                   [], acciones[0], t_entrada=0.8)

        # ---- Pasos simbólicos ------------------------------------------------------
        titulo = VMobject()
        for i, paso in enumerate(P.pasos, start=1):
            nuevo = C.titulo_paso(str(i), paso.titulo, E, L)
            ec = pila.crear(paso.eq)
            entrada = [puntos.activar(i), *self._cambiar(titulo, nuevo), *pila.empujar(ec)]
            if i == 1:
                entrada.append(FadeOut(enun, shift=UP * 0.2))
            titulo = nuevo
            self._fase(i, entrada, [Write(ec)], paso.acciones)

        # ---- Sustitución numérica ----------------------------------------------------
        S = P.sustitucion
        nuevo = C.titulo_paso(None, S.titulo, E, L)
        ec = pila.crear(S.eq)
        entrada = [puntos.activar(ultima - 1), *self._cambiar(titulo, nuevo), *pila.empujar(ec)]
        titulo = nuevo
        self._fase(ultima - 1, entrada, [Write(ec)], S.acciones)

        # ---- Resultado -------------------------------------------------------------
        R = P.resultado
        nuevo = C.titulo_paso(None, R.titulo, E, L, color=E.acento)
        caja = C.caja_resultado(R.eq, E, L, tpl)
        principal = [Create(caja[0]), FadeIn(caja[1], scale=1.2), chips.resolver(), *sistema.al_resultado()]
        if R.nota and not self.con_subtitulos:   # con subtítulos, la voz ya dice la nota
            principal.append(FadeIn(C.nota(R.nota, E, tpl, caja, y_min=self._y_min_inferior(L),
                                           ancho_max=L.segura.ancho), shift=UP * 0.15))
        self._fase(ultima, [puntos.activar(ultima), *self._cambiar(titulo, nuevo), *pila.limpiar()],
                   principal, R.acciones)

        self._informe()

    @staticmethod
    def _y_min_inferior(L):
        """Borde inferior utilizable: el piso de la zona segura (420 px en el
        corto 9:16). Debajo de eso la app pone el caption y los comentarios, y
        lo único que puede vivir ahí es la firma."""
        return L.segura.y_min + 0.05

    # ---- fases y sincronía -----------------------------------------------------------
    def _fase(self, i, entrada, principal, acciones, t_entrada=None):
        """Fase i: termina exactamente en el instante que marca el plan."""
        t_fin = self.plan.inicio(i) + self.plan.fases[i]
        inmediatas = [a for a in acciones if not a.al_decir]
        diferidas = sorted((a for a in acciones if a.al_decir), key=lambda a: self.instantes[id(a)])

        entrada = [a for a in entrada if a is not None]
        if entrada:
            self.play(*entrada, run_time=t_entrada or self.T_ENTRADA)
        # Palabras con acción que se dicen mientras se escribe la ecuación: la acción
        # va junto con la escritura (esperar a que termine la atrasaría).
        pronto = self.renderer.time + 0.5
        tempranas = [a for a in diferidas if self.instantes[id(a)] <= pronto]
        diferidas = [a for a in diferidas if self.instantes[id(a)] > pronto]
        principal = [*principal, *self.sistema.ejecutar(inmediatas + tempranas, self._contexto(i))]
        if principal:
            limite = t_fin - self.renderer.time - 0.3
            if diferidas:   # la escritura termina antes de la primera palabra con acción
                limite = min(limite, self.instantes[id(diferidas[0])] - self.renderer.time - 0.02)
            self.play(*principal, run_time=min(self.T_PRINCIPAL, max(limite, 0.5)))

        k = 0
        while k < len(diferidas):                      # acciones al decir una palabra
            t = self.instantes[id(diferidas[k])]
            grupo = [a for a in diferidas[k:] if self.instantes[id(a)] - t < 0.05]
            k += len(grupo)
            # cada evento dura a lo más hasta la palabra siguiente: así ninguno se atrasa
            siguiente = self.instantes[id(diferidas[k])] if k < len(diferidas) else t_fin
            self._esperar_hasta(t)
            if self.renderer.time - t > 0.25:
                self.atrasos.append((grupo[0].al_decir, t, self.renderer.time))
            anims = self.sistema.ejecutar(grupo, self._contexto(i))
            if anims:
                ahora = self.renderer.time
                self.play(*anims, run_time=max(0.25, min(self.T_EVENTO, siguiente - ahora - 0.02,
                                                         t_fin - ahora - 0.05)))
        self._esperar_hasta(t_fin)

    def _instantes_al_decir(self, acciones_por_fase) -> dict:
        """Instante de cada acción con 'al_decir' (error claro si la palabra no está)."""
        instantes, N = {}, self.narracion
        for i, acciones in enumerate(acciones_por_fase):
            for a in acciones:
                if not a.al_decir:
                    continue
                if N is None:                            # sin voz: a mitad de la fase
                    instantes[id(a)] = self.plan.inicio(i) + 0.5 * self.plan.fases[i]
                    continue
                desde = N.marcas[i].inicio
                hasta = N.marcas[i + 1].inicio if i + 1 < len(N.marcas) else float("inf")
                try:
                    instantes[id(a)] = instante_de(N.palabras, a.al_decir, desde, hasta)
                except ValueError:
                    raise ErrorConfig(f"{self.problema.ruta.name}: 'al_decir: {a.al_decir}' (acción "
                                      f"'{a.nombre}', fase {i}) no aparece en la narración de esa fase") from None
        return instantes

    def _esperar_hasta(self, t: float):
        dt = t - self.renderer.time
        if dt > 0.5 / self.camera.frame_rate:
            self.wait(dt)

    @staticmethod
    def _cambiar(viejo, nuevo):
        return [FadeOut(viejo, shift=UP * 0.25), FadeIn(nuevo, shift=UP * 0.25)]

    def _contexto(self, i: int) -> Contexto:
        p, t = self.plan, self.renderer.time
        return Contexto(duracion_fase=p.fases[i], t_restante=p.total - t,
                        t_hasta_resultado=max(p.inicio_resultado - t, 0.0),
                        duracion_resultado=p.resultado)

    def _informe(self):
        """Informe de revisión: se imprime y además queda en ``self.revision``.

        Antes había que rescatarlo del log del render (cientos de KB de barras
        de progreso). Ahora la línea de comandos lo escribe en ``<id>.resumen.json`` y
        el QA lo lee de ahí sin abrir el log.
        """
        P, N = self.problema, self.narracion
        self.revision = []

        def anotar(linea):
            self.revision.append(linea)
            print(linea)

        conflictos = self.sistema.gestor.informe()
        anotar(f"REVISION {P.id}: " + ("rótulos sin superposiciones" if not conflictos
                                       else f"{len(conflictos)} superposiciones de rótulos"))
        for c in conflictos:
            anotar(f"REVISION   - {c}")
        if N is not None:
            anotar(f"REVISION {P.id}: narración continua de {N.fin:.1f} s en un video de {self.plan.total:.1f} s")
        for palabra, t, real in self.atrasos:
            anotar(f"REVISION   - acción al decir '{palabra}' salió {real - t:.2f} s tarde")
        self.conflictos = conflictos
