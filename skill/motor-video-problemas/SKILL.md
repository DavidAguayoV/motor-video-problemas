---
name: motor-video-problemas
description: >
  Convierte un problema resuelto de cualquier asignatura (física, química, economía,
  matemática, estadística, contabilidad…) en un video corto vertical (9:16, ~50 s) con
  animación, narración y subtítulos, usando el motor abierto «motor-video-problemas»
  (Manim). Usar cuando un docente entregue un enunciado, con o sin desarrollo, y pida
  un video, un corto, un reel, «anima este problema» o «hazme el video de este
  ejercicio»; y cuando entregue un guion .yaml del motor o un video ya hecho y pida
  corregirlo. El skill revisa el contenido, escribe el guion YAML con el método CLARO,
  lo valida, renderiza un borrador, lo revisa y entrega el .mp4. No escribe código de
  Manim: un video es un archivo de texto.
---

# Videos de problemas resueltos con motor-video-problemas

**Un video es un archivo YAML.** La IA escribe el guion; el computador calcula los
resultados, anima, narra y sincroniza. No se escribe código de Manim ni se modifica el
motor para un video: si algo no cabe en el guion, se avisa (ver *Cuando el motor no
alcanza*).

Antes de escribir un guion, leer:

| Para | Leer |
|---|---|
| todos los campos del guion, sistemas, acciones y colores | `referencias/guion.md` |
| revisar el borrador antes de entregar | `referencias/revision.md` |
| un modelo que funciona | `plantillas/plantilla_claro.yaml` y el ejemplo más parecido de `ejemplos/` (en la raíz del repositorio) |

Las rutas `plantillas/` y `ejemplos/` son relativas a la raíz del repositorio
`motor-video-problemas`. Si el skill está instalado en otra carpeta, buscar la raíz con
el comando `motor-video-problemas --help` o preguntar dónde está el repositorio.

## Requisitos (comprobar una vez)

```bash
motor-video-problemas plantillas/plantilla_claro.yaml --validar
```

Si el comando no existe, el motor no está instalado: seguir la sección *Instalación* del
README del repositorio (Python ≥ 3.10, una distribución de LaTeX y `pip install -e .`) y
avisar al docente. No instalar LaTeX ni Python sin preguntar.

---

## El flujo

Seis etapas. Las únicas paradas para preguntar son las de la Etapa 1; fuera de ellas el
flujo corre entero. En un lote de problemas, se hacen uno por uno y las preguntas se
juntan en una sola al inicio.

### Etapa 1 — El contenido, antes que la animación

- **Con desarrollo del docente:** se anima **su** desarrollo, sin rehacerlo. Se revisa
  igual: signos, unidades, cifras significativas, orden de magnitud, que cada paso se
  siga del anterior.
- **Sin desarrollo:** se resuelve con el procedimiento que el docente usa en clase (si
  no se sabe cuál, con CLARO: Comprender, Listar, Analizar, Resolver, Observar) y en la
  entrega se dice que **la solución la escribió la IA** y debe revisarse.
- **Un error, un dato que falta o un enunciado ambiguo → decirlo y detenerse.** No se
  anima un error, ni se inventa un dato. Si el docente quiere animar el error a
  propósito (por ejemplo, para mostrarlo), lo decide él.
- Si la asignatura usa una constante con un valor de curso (g = 9,8 o 10 m/s², una tasa,
  una masa molar redondeada), usar la que diga el enunciado y **decir en la entrega cuál
  se usó**.

### Etapa 2 — El guion

Copiar la plantilla o el ejemplo más parecido a `<id>.yaml` y cambiarlo. Reglas, cada una
aprendida de un video que salió mal:

1. **El título es una pregunta** que el espectador pueda apostar («¿Cuánto crece un
   millón?»), nunca la respuesta. La voz abre con esa pregunta: el gancho está en los
   **primeros 4 segundos**.
2. **Comprender → Listar → Analizar → Resolver → Observar**, en ese orden, sin nombrar
   las letras. Enunciado y fichas; pasos; sustitución; resultado.
3. **Pasos solo en símbolos.** Los números aparecen **una sola vez**, en `sustitucion`.
4. **Los resultados se calculan** con `expr:`; nunca se escribe un número a mano. En los
   textos se usa `[[clave]]` (valor con unidad) o `[[clave:n]]` (solo el número).
5. **Las cifras significativas** salen de cómo se escribe el dato: `"2,50"` tiene tres.
6. **Una idea por pantalla.** Cada paso es una ecuación y lo que la voz dice de ella. Si
   un paso necesita dos ecuaciones, son dos pasos.
7. **Colores por rol, no por nombre de color:** el mismo símbolo tiene el mismo color en
   la ficha, en la tarjeta o flecha y en la ecuación (`\col{entrada}{C_0}`).
8. **Cada cosa aparece cuando la voz la nombra** (`al_decir:`). Si la voz dice «la
   curva», la curva se traza en ese momento; si nombra una fuerza, la fuerza crece.
9. **La voz se escribe como se pronuncia,** sin LaTeX ni símbolos («eme por ge», «ka sub
   cero», «por ciento»). Frases cortas, en el registro del curso.
10. **~150 palabras de voz** en total (≈50 s). Si no cabe: una idea, 3 a 5 pasos y
    números redondos; lo que se recorta se dice en la entrega. Más de 55 s no se entrega
    salvo que el docente pida otra duración.
11. **`chips:`** lleva todos los datos del enunciado y la incógnita (hasta 8). La
    incógnita aparece con «?» hasta el resultado.
12. **El resultado dice qué significa**, no solo el número: una comparación, un caso
    límite o qué pasaría si un dato cambia.

Sistema: si no es física, sin sección `sistema:` (pizarra con una tarjeta por dato),
`tipo: pizarra` (tarjetas y flechas) o `tipo: grafico` (curvas y puntos). Los sistemas
de física (`bloque_horizontal`, `plano_inclinado`, `atwood`, `mesa_polea`) muestran
fuerzas y movimiento. En matemática: `matrices` (operaciones, determinante, inversa),
`polares` (curvas y áreas en coordenadas polares) y `volumen_revolucion` (sólidos de
revolución). Detalles en `referencias/guion.md`.

### Etapa 3 — Revisión del guion. Nunca renderizar sin esto

```bash
python skill/motor-video-problemas/scripts/revisar_guion.py <id>.yaml
motor-video-problemas <id>.yaml --validar
```

El primero revisa las reglas de la Etapa 2 que se pueden medir (palabras, números en los
pasos, título-pregunta, LaTeX en la voz, fichas). El segundo lee el guion con el motor,
calcula los resultados e imprime el plan de fases. **Comprobar los resultados calculados
contra el desarrollo** antes de seguir. Un error → corregir el YAML y repetir.

### Etapa 4 — Borrador

```bash
motor-video-problemas <id>.yaml --calidad borrador --salida videos
```

Deja `videos/borrador/<id>.mp4` (540×960) y `<id>.resumen.json`. Con voz, la primera
vez hace falta internet (la narración queda en caché). Sin internet: `--sin-voz`.

### Etapa 5 — Revisión del borrador

Seguir `referencias/revision.md`: leer `resumen.json` (duración, rótulos superpuestos,
acciones atrasadas) y mirar fotogramas de cada fase. Lo que se encuentre se corrige **en
el guion** y se vuelve a la Etapa 3. Hasta dos vueltas; si sigue fallando, entregar el
borrador con la lista de lo que falta.

### Etapa 6 — Video final y entrega

```bash
motor-video-problemas <id>.yaml --salida videos
```

Opcionales que pide el docente, nunca por defecto: `--color` (o `color:` en el guion)
para la identidad del curso, `--firma "@cuenta"`, `--voz` y `--velocidad`.

**La entrega dice:** la ruta del `.mp4` y del `.yaml`, la duración, qué constante o
redondeo se usó, si la solución la escribió la IA, qué se recortó y lo que la revisión
no pudo comprobar. **El contenido lo aprueba el docente** antes de publicarlo.

---

## Corregir un video o un guion

1. Encontrar el `.yaml` (el `id` es el nombre del `.mp4`). Mostrar al docente el
   fragmento que se va a cambiar.
2. **No sobrescribir:** copiar a `<id>_v2.yaml` con `id: <id>_v2` y cambiar solo lo
   pedido.
3. Etapas 3 a 6.

## Cuando el motor no alcanza

Si el problema necesita algo que ningún sistema dibuja (un circuito, una molécula, un
balance), **no se fuerza**: se ofrece al docente (a) contarlo con la pizarra o el
gráfico, o (b) agregar un sistema nuevo como extensión (`--extension archivo.py`, ver el
README). Escribir un sistema nuevo es programar con Manim: se hace solo si el docente lo
pide, en un archivo aparte, sin tocar los sistemas existentes.

## Hacerlo propio

Este skill es el general. Cada docente lo vuelve suyo agregando, en su copia, sus reglas:
el color de cada curso, la constante del curso, cómo nombra las cosas en clase, qué
palabras evita, la duración que prefiere. La regla de oro es la misma con que se armó el
original: **cada vez que un video sale mal, la corrección se escribe aquí como regla**,
para que el siguiente salga bien.
