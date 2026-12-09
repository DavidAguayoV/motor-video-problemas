# Revisión del borrador

El motor ya cuida la zona segura (nada queda bajo los botones de TikTok, Reels o
Shorts) y escala los textos que no caben. Lo que queda por revisar es lo que solo se ve
mirando. Se revisa el **borrador**, no el video final: corregir cuesta un minuto de
render y no cuatro.

## 1. Leer `<id>.resumen.json`

Está junto al `.mp4`.

| Campo | Qué mirar | Si falla |
|---|---|---|
| `duracion_plan_s` | entre 40 y 55 s | sobra: recortar voz o pasos. Falta: el resultado puede decir qué significa |
| `palabras` | 130–160 | ajustar la voz |
| `conflictos_rotulos` | 0 | dos rótulos se superponen: ver `revision` y mover o acortar uno |
| `acciones_tarde` | 0 | una acción llegó más de 0,25 s después de su palabra: la palabra de `al_decir` está muy al comienzo de la voz del paso o muy pegada a otra acción. Moverla más adentro de la frase |
| `revision` | «rótulos sin superposiciones» | si no, cada línea dice qué objeto choca con cuál |

## 2. Mirar un fotograma por fase

`fases_inicio_s` da el inicio de cada fase (enunciado, cada paso, sustitución,
resultado) y `fases_dur_s` su duración. Sacar un fotograma **a la mitad de cada fase**
(al inicio las ecuaciones todavía se están escribiendo). Con ffmpeg:

```bash
ffmpeg -ss <t> -i videos/borrador/<id>.mp4 -frames:v 1 revision/<id>_<fase>.png
```

Sin ffmpeg, con PyAV (viene con Manim):

```python
import av
c = av.open("videos/borrador/<id>.mp4")
for t in [6.0, 16.0, 23.0]:                     # inicio + duración/2 de cada fase
    c.seek(int(t * 1_000_000))
    next(c.decode(video=0)).to_image().save(f"revision/f_{t:.0f}.png")
```

En cada fotograma:

- [ ] **Nada tapa nada:** ecuaciones, tarjetas, flechas, fuerzas y subtítulos no se
      encima. Un objeto escondido detrás de otro es el error más común.
- [ ] **Una idea por pantalla:** una ecuación principal; lo anterior atenuado o fuera.
- [ ] **El color de cada símbolo** coincide entre ficha, dibujo y ecuación.
- [ ] **La incógnita** sigue con «?» hasta el resultado.
- [ ] **El primer fotograma** (t ≈ 1 s, el único que se saca al inicio) ya muestra la pregunta: es la miniatura y el
      gancho.
- [ ] **El último fotograma** muestra el resultado con unidad.
- [ ] **Ningún número en notación científica sin querer** (`1,00 × 10³ mL`): pasa
      cuando un valor redondo tiene más cifras enteras que significativas. Cambiar la
      unidad (`1,00 L`) o escribir el dato con más cifras.

## 3. Escuchar una vez

- [ ] La voz lee bien números, unidades y símbolos (si una unidad suena mal, agregarla
      a `pronunciacion.yaml` del motor o escribirla como se pronuncia).
- [ ] Cada cosa aparece cuando se nombra, no antes ni después.
- [ ] El subtítulo no tapa la ecuación que se está explicando.

## 4. Corregir en el guion, nunca en el video

Cada problema se corrige en el `.yaml` y se vuelve a validar y renderizar. Si el mismo
problema aparece en dos videos, **es una regla nueva**: agregarla al SKILL.md del
docente para que no vuelva a pasar.
