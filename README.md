# motor-video-problemas

Videos cortos verticales (9:16, ~50 s) de **problemas resueltos paso a paso**, para
**cualquier asignatura con problemas tipo**: física, química, economía, matemática,
estadística, contabilidad… Con animación, narración y subtítulos sincronizados, a partir de
un **guion YAML**.

Un video no se programa: se escribe. El guion trae el enunciado, los datos, los pasos en
símbolos, la sustitución numérica y el resultado. El motor calcula los resultados, narra el
guion, sincroniza cada ecuación, tarjeta, curva o flecha con la palabra que la nombra, y
entrega un `.mp4` listo para el teléfono o para proyectar en clase.

```bash
motor-video-problemas ejemplos/06_nota_examen.yaml        # cualquier ramo: ¿qué nota necesito?
motor-video-problemas ejemplos/04_interes_compuesto.yaml  # economía, con un gráfico
motor-video-problemas ejemplos/01_bloque_friccion.yaml    # física, con un sistema animado
motor-video-problemas ejemplos/09_polares_cardioide.yaml  # cálculo: área en coordenadas polares
```

El guion se escribe a mano o con **cualquier IA** (ver [Con cualquier IA, o sin IA](#con-cualquier-ia-o-sin-ia));
el render es local y no necesita claves ni cuentas.

Está pensado para **programas de bachillerato y cursos de primer año de cualquier carrera**:
que el estudiante vea en el teléfono el **mismo procedimiento** que usa en la sala, en
cualquier ramo. Nació en el curso FIS093 «Introducción a la Física» del Bachillerato en
Ingeniería de la Universidad Adolfo Ibáñez (Chile); por eso trae también sistemas animados de
física, y además de matemática: matrices, coordenadas polares y sólidos de revolución.

> Antes se llamaba `motor-video-fisica`. El enlace antiguo redirige aquí y el comando
> `motor-video-fisica` sigue funcionando.

---

## La estructura fija de cada video

Todos los videos siguen el mismo orden, que es el del método **CLARO** (Comprender, Listar,
Analizar, Resolver, Observar). El video no nombra las letras: las recorre.

| Etapa | En el guion | En el video |
|---|---|---|
| **C**omprender | `titulo`, `enunciado`, `voz_enunciado` | La pregunta-gancho y la pizarra, el gráfico o el sistema animado |
| **L**istar | `datos`, `resultados`, `chips` | Las fichas de arriba, con la incógnita en «?» |
| **A**nalizar | `pasos` | La relación que vale (ley, fórmula, definición) y por qué, **solo en símbolos** |
| **R**esolver | último paso (despeje) + `sustitucion` | El despeje con letras; los números aparecen **una sola vez**, en el penúltimo paso |
| **O**bservar | `resultado` | El número y lo que significa (en la voz) |

La plantilla comentada está en [`plantillas/plantilla_claro.yaml`](plantillas/plantilla_claro.yaml).

---

## Instalación

Hacen falta **Python 3.10 o más nuevo** y una **distribución de LaTeX** con `latex` y
`dvisvgm` (Manim compila cada fórmula con ellos). **ffmpeg no hace falta**: Manim ≥ 0.19
codifica el video con PyAV.

### Windows

1. Python desde [python.org](https://www.python.org/downloads/) (marca «Add python.exe to PATH»).
2. [MiKTeX](https://miktex.org/download). En la consola de MiKTeX, activa «Install missing
   packages on-the-fly: Yes» (la primera fórmula descarga los paquetes que falten).
3. En una carpeta **fuera de Dropbox/OneDrive** (la sincronización bloquea los archivos
   temporales):
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -e .
   ```

### macOS

```bash
brew install python cairo pkg-config
brew install --cask mactex-no-gui      # o BasicTeX + tlmgr install standalone preview newtxsf dvisvgm
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

### Linux (Debian/Ubuntu)

```bash
sudo apt install python3-venv python3-dev build-essential libcairo2-dev libpango1.0-dev pkg-config \
                 texlive texlive-latex-extra texlive-fonts-extra dvisvgm
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

### Comprobar

```bash
motor-video-problemas plantillas/plantilla_claro.yaml --validar                # lee el guion, no renderiza
motor-video-problemas plantillas/plantilla_claro.yaml --calidad borrador --sin-voz
```

El primero imprime el plan de fases y los resultados calculados; el segundo deja
`videos/borrador/mi_problema.mp4` (unos 40 s de render).

---

## Uso

```bash
motor-video-problemas guion.yaml                      # alta calidad (1080×1920), con voz
motor-video-problemas guion.yaml --calidad borrador   # 540×960, para revisar rápido
motor-video-problemas ejemplos/                       # todos los .yaml de la carpeta
motor-video-problemas guion.yaml --sin-voz            # mudo; no necesita internet
motor-video-problemas guion.yaml --color rojo --firma "@micuenta"
motor-video-problemas guion.yaml --voz es-MX-DaliaNeural --velocidad +5%
```

| Opción | Qué hace |
|---|---|
| `--calidad` | `borrador` (540×960), `alta` (1080×1920, por defecto) o `fluida` (60 fps) |
| `--salida` | carpeta de los `.mp4` (por defecto `./videos`) |
| `--color` | tema: `azul`, `rojo`, `ambar`, `verde`, `violeta`, `turquesa`, `gris`, `lila` |
| `--firma` | marca de agua abajo a la izquierda. **Por defecto no hay firma** |
| `--voz`, `--velocidad` | voz de [edge-tts](https://github.com/rany2/edge-tts) y su velocidad |
| `--sin-voz`, `--sin-subtitulos` | video mudo, o con voz y sin subtítulos |
| `--extension archivo.py` | carga figuras o sistemas propios (ver abajo) |
| `--cache` | carpeta de trabajo de Manim, LaTeX y la voz |

Junto a cada video queda `<id>.resumen.json` con la duración de cada fase y el aviso si dos
rótulos se superponen.

**La narración** usa el servicio en línea de voces de Microsoft Edge (edge-tts): no pide clave
ni cuenta. La primera vez que se narra un guion hace falta internet; después queda en caché.

---

## El guion

Los ejemplos de [`ejemplos/`](ejemplos) están comentados:

| Ejemplo | Asignatura | Sistema | Qué muestra |
|---|---|---|---|
| `06_nota_examen.yaml` | Cualquier ramo | *(ninguno: pizarra)* | El guion más simple: sin sección `sistema`, una tarjeta por dato y la incógnita con «?» |
| `05_estequiometria.yaml` | Química | `pizarra` | Tarjetas y flechas: de gramos a moles, de moles a moles, de moles a gramos |
| `04_interes_compuesto.yaml` | Economía | `grafico` | Interés compuesto contra simple; las curvas se trazan cuando la voz las nombra |
| `01_bloque_friccion.yaml` | Física | `bloque_horizontal` | Segunda ley con fricción; bloque translúcido sin fricción para comparar |
| `02_plano_inclinado.yaml` | Física | `plano_inclinado` | Ejes inclinados, componentes del peso, la masa se cancela |
| `03_mesa_polea.yaml` | Física | `mesa_polea` | Dos cuerpos, una cuerda; la tensión se cancela al sumar |
| `07_matrices_panaderia.yaml` | Matemática | `matrices` | Producto de matrices, fila por columna, con rótulos |
| `08_volumen_revolucion.yaml` | Cálculo | `volumen_revolucion` | La región gira, se forma el sólido y los discos se suman |
| `09_polares_cardioide.yaml` | Cálculo | `polares` | Área entre una cardioide y una circunferencia, sector por sector |
| `10_matrices_inversa.yaml` | Matemática | `matrices` | Determinante e inversa de una matriz con parámetro |

Lo esencial:

- **Los resultados se calculan** (`expr:`), nunca se escriben a mano. En los textos,
  `[[a]]` se reemplaza por el valor con unidad y cifras significativas; `[[a:n]]`, solo el número.
- **Las cifras significativas** salen de cómo se escribe el dato: `"2,50"` tiene tres.
- **Números solo en `sustitucion`.** En los pasos, todo en símbolos.
- **`voz`** se escribe como se pronuncia («mu ka», «eme por ge»). La tabla
  `pronunciacion.yaml` lee unidades y símbolos en los `[[...]]`; para una unidad nueva
  (`g/mol`, `\text{millones}`) basta una línea en esa tabla.
- **Colores por rol**, nunca por nombre de color: el mismo símbolo tiene el mismo color en la
  ficha, en la tarjeta o flecha y en la ecuación.
  - Generales, para cualquier asignatura: `\col{entrada}{C_0}` (lo que entra: capital,
    reactivo, insumo), `\col{salida}{C_n}` (lo que se obtiene), `\col{perdida}{c}` (costos,
    mermas), `\col{cambio}{r}` (tasas, variaciones), `\col{incognita}{x}` y `\col{dato}{d}`.
  - De física: `peso`, `normal`, `friccion`, `tension`, `aplicada`, `acel`, `velocidad`,
    `cinetica`, `potencial`, `trabajo`, `calor`…
- **Acciones sincronizadas** con la voz: `{mostrar: [nH2], al_decir: moles}` hace aparecer
  la tarjeta justo cuando la voz dice «moles»; `{fuerzas: [N], al_decir: normal}` hace crecer
  la normal cuando dice «normal».
- **~150 palabras** de voz dan ~50 s de video.

### Sistemas incluidos

**Generales** (cualquier asignatura):

| `tipo` | Parámetros principales | Acciones |
|---|---|---|
| `pizarra` (por defecto) | `tarjetas: [{id, titulo, tex, revela, rol, oculta}]`, `filas`, `flechas: [{de, a, tex, rol}]` | `mostrar`, `revelar`, `resaltar`, `atenuar`, `restaurar`, `ocultar` |
| `grafico` | `x`/`y: {desde, hasta, marcas, tex}`, `curvas: [{id, expr, rol, tex}]` (la variable es `x`), `puntos: [{id, x, curva, tex}]` | `trazar`, `punto`, `mostrar`, `resaltar`, `atenuar`, `ocultar` |

Si el guion **no tiene** sección `sistema:`, el motor usa la pizarra con una tarjeta por ficha.
En el resultado, la pizarra revela sola las tarjetas con «?» y el gráfico marca sus puntos.

**De física** (sistemas animados con fuerzas y movimiento):

| `tipo` | Parámetros principales |
|---|---|
| `bloque_horizontal` | `masa`, `aceleracion`, `superficie` (`lisa`/`rugosa`), `fantasma`, `fuerzas` |
| `plano_inclinado` | `angulo`, `masa`, `aceleracion`, `superficie`, `fantasma`, `fuerzas` (direcciones `baja_plano`, `sube_plano`, `normal_plano`, `contra_plano`) |
| `atwood` | `masas: [m1, m2]`, `aceleracion`, `fuerzas` |
| `mesa_polea` | `masas: [m1, m2]`, `aceleracion`, `superficie`, `fuerzas` |

Acciones de los sistemas de física: `fuerzas`, `dcl`, `resaltar`, `atenuar`, `restaurar`,
`ocultar`, `ejes`, `mover`.

**De matemática** (matrices, cálculo integral y coordenadas polares):

| `tipo` | Parámetros principales | Acciones |
|---|---|---|
| `matrices` | `matrices` (`filas` o un cálculo: `producto`, `suma`, `resta`, `escalar`, `transpuesta`, `potencia`, `identidad`, `inversa`, `intercambiada`, `evaluar`), `rot_filas`, `rot_cols` | `mostrar`, `llenar`, `producto`, `transponer`, `determinante`, `inversa`, `marcar`, `nota`, `resaltar`, `limpiar` |
| `volumen_revolucion` | `eje` (`horizontal`/`vertical`), `eje_en`, `metodo` (`discos`/`cascarones`), `curva`, `piso`, `desde`, `hasta`, `volumen` | `region`, `girar_solido`, `elemento`, `recorrer`, `laminas`, `mirar`, `pulsar`, `ocultar` |
| `polares` | `curvas`, `region`, `sector`, `sectores`, `r_negativo`, `area` | `ejes`, `trazar`, `sombrear`, `sector`, `sectores`, `arco`, `rayo`, `pulsar`, `ocultar` |

Al generar el video, el motor comprueba la matemática: `volumen:` y `area:` se comparan con lo
que él calcula, y en `determinante`, `vale:` se compara con el determinante. Si no coinciden,
avisa y no genera el video. Las matrices definidas con un cálculo se calculan solas, con
números o con letras (usando SymPy).

A tener en cuenta:

- En las curvas de `polares` y `volumen_revolucion`, seno y coseno van en **radianes** (en
  `resultados` van en grados).
- Si una letra de una matriz es también el nombre de un dato, el motor usa el valor del dato.
- La animación `determinante` llega hasta 3×3 y la de `inversa` es para 2×2; las matrices
  mayores se calculan y se muestran con `llenar`.

Los parámetros y acciones de cada uno están explicados al inicio de su archivo, en
[`motor_video_problemas/sistemas/`](motor_video_problemas/sistemas).

### Agregar sistemas o figuras propias

**Un sistema nuevo** es una clase que hereda de `Sistema` y se registra con
`@registrar("nombre")`. Guárdala en un `.py` y cárgala con `--extension`; o agrégala a
`motor_video_problemas/sistemas/`, que se importa solo. `sistemas/pizarra.py` (pizarra y
gráfico) es el modelo más simple; los de física muestran movimiento y fuerzas. Así se puede
agregar, por ejemplo, un circuito, una molécula, un balance contable o un diagrama de flujo.

**Una figura propia** para un cuerpo (un carrito, una pelota, un personaje):

```python
# mis_figuras.py
from manim import Circle, VGroup
from motor_video_problemas.extensiones import registrar_figura

@registrar_figura("pelota")
def pelota(cuerpo, rotulo, tam_rotulo):
    g = VGroup(Circle(radius=min(cuerpo.ancho, cuerpo.alto) / 2).set_fill("#FFB000", 1))
    g.add_updater(lambda m: m.move_to(cuerpo.centro()))
    return g
```

```yaml
sistema:
  tipo: bloque_horizontal
  figura: pelota
```

```bash
motor-video-problemas guion.yaml --extension mis_figuras.py
```

---

## Con cualquier IA, o sin IA

El motor **no depende de ninguna IA**. Lo que hace es leer un guion YAML y renderizarlo en tu
computador. Ese guion se puede escribir de tres maneras, y el resultado es el mismo:

| Cómo | Qué necesitas |
|---|---|
| **A mano** | Copiar [`plantillas/plantilla_claro.yaml`](plantillas/plantilla_claro.yaml) o un ejemplo y cambiar los datos |
| **Con cualquier chat de IA** (ChatGPT, Gemini, Claude, Copilot, DeepSeek, un modelo local…) | Copiar y pegar; no hay que conectar nada |
| **Con un asistente que trabaja en tu carpeta** (Claude Code, Codex, Gemini CLI, Copilot en VS Code…) | Pedirle que escriba el `.yaml` y que corra el comando |

**Ninguna IA está instalada ni conectada al motor**: no hay claves de API ni cuentas. La IA solo
escribe texto; todo lo pesado (fórmulas, animación, voz, subtítulos, video) lo hace el
computador, en local, sin gastar tokens. Corregir un detalle es cambiar una línea del guion y
volver a renderizar.

### Paso a paso con un chat de IA

1. Abre el chat que prefieras y pega este mensaje, seguido del contenido de
   `plantillas/plantilla_claro.yaml` y del ejemplo más parecido a tu problema (por ejemplo
   `ejemplos/05_estequiometria.yaml` para química o `ejemplos/04_interes_compuesto.yaml` si
   hay un gráfico):

   ```text
   Escribe un guion YAML para el motor «motor-video-problemas», con exactamente la misma
   estructura que la plantilla y el ejemplo que pego abajo. El problema es:
   <enunciado del problema y, si lo tienes, su desarrollo>
   Reglas: si no es un problema de física, usa el sistema pizarra o grafico (o ninguno);
   los resultados se calculan con expr:, nunca a mano; los pasos van solo en símbolos y los
   números aparecen una sola vez, en sustitucion; la voz suma unas 150 palabras y se
   escribe como se pronuncia. Responde solo con el YAML.
   ```

2. Guarda la respuesta como `mi_problema.yaml`.
3. Revisa el guion antes de gastar tiempo de render (lee el guion y calcula los resultados):

   ```bash
   motor-video-problemas mi_problema.yaml --validar
   ```

   Si aparece un error, cópialo al chat y pide que corrija el YAML.
4. Mira un borrador rápido y, si está bien, el video final:

   ```bash
   motor-video-problemas mi_problema.yaml --calidad borrador
   motor-video-problemas mi_problema.yaml
   ```

**El contenido lo revisa el docente.** La IA puede equivocarse en un signo o en una ley; el
paso `--validar` muestra los resultados calculados para comprobarlos antes de publicar.

### Como skill: el flujo completo, escrito una vez

La carpeta [`skill/motor-video-problemas/`](skill/motor-video-problemas) es un **skill**: el
criterio del docente escrito una sola vez, para que la IA lo siga en cada video. Revisa el
contenido, escribe el guion con el método CLARO, lo revisa, renderiza un borrador, lo
revisa de nuevo y entrega el `.mp4`.

| Archivo | Qué tiene |
|---|---|
| [`SKILL.md`](skill/motor-video-problemas/SKILL.md) | las etapas y las reglas (cada una salió de un video que salió mal) |
| [`referencias/guion.md`](skill/motor-video-problemas/referencias/guion.md) | el guion campo por campo: datos, pasos, colores, sistemas, acciones |
| [`referencias/revision.md`](skill/motor-video-problemas/referencias/revision.md) | cómo revisar el borrador antes de entregarlo |
| [`scripts/revisar_guion.py`](skill/motor-video-problemas/scripts/revisar_guion.py) | revisa el guion sin renderizar: palabras, números fuera de lugar, título-pregunta, LaTeX en la voz |

Cómo usarlo:

- **Claude Code:** copiar la carpeta a `~/.claude/skills/motor-video-problemas/` (o a
  `.claude/skills/` del proyecto) y pedir «hazme el video de este problema».
- **Claude (web o escritorio):** comprimir la carpeta en un `.zip` y subirla en
  *Configuración → Capacidades → Skills*.
- **Otros asistentes que trabajan en tu carpeta** (Codex, Gemini CLI, Copilot en VS
  Code…): el formato `SKILL.md` es abierto; si tu asistente no lo lee solo, pídele que
  lea `skill/motor-video-problemas/SKILL.md` antes de empezar.
- **Un chat sin acceso a tu carpeta** (ChatGPT, Gemini, Copilot): pega el contenido de
  `SKILL.md` y de `referencias/guion.md` como instrucciones (un GPT personalizado, un Gem
  o un agente de Copilot sirven para dejarlo guardado) y corre tú los comandos.

```bash
python skill/motor-video-problemas/scripts/revisar_guion.py mi_problema.yaml
```

Es el skill **general**. Hazlo tuyo: agrega en tu copia los colores de tus cursos, las
constantes que usas, cómo nombras las cosas en clase. Cada vez que un video salga mal,
escribe la corrección como regla nueva.

---

## Créditos

- **[Manim](https://github.com/3b1b/manim)**, la biblioteca de animación matemática creada por
  **Grant Sanderson** para los videos de **[3Blue1Brown](https://www.3blue1brown.com/)**, y
  **[Manim Community](https://www.manim.community/)**, la versión mantenida por la comunidad
  sobre la que corre este motor.
- **Método CLARO** (Comprender, Listar, Analizar, Resolver, Observar), de **Leonardo J. Parada**,
  del apunte de dinámica de FIS101 de la Universidad Adolfo Ibáñez.
- **[edge-tts](https://github.com/rany2/edge-tts)** para la narración y
  **[num2words](https://github.com/savoirfairelinux/num2words)** para leer los números.
- **[SymPy](https://www.sympy.org/)** para el cálculo simbólico de las matrices.
- Desarrollado en la **Universidad Adolfo Ibáñez**, Bachillerato en Ingeniería, por
  **David Aguayo Vera** y **Gladys Farias**.

## Licencia

[MIT](LICENSE): puedes usar, modificar y redistribuir el motor, también en material
institucional, manteniendo el aviso de autoría.
