# motor-video-fisica

Videos cortos verticales (9:16, ~50 s) de **problemas de física resueltos paso a paso**,
con animación, narración y subtítulos sincronizados, a partir de un **guion YAML**.

Un video no se programa: se escribe. El guion trae el enunciado, los datos, los pasos en
símbolos, la sustitución numérica y el resultado. El motor calcula los resultados, narra el
guion, sincroniza cada ecuación y cada flecha con la palabra que la nombra, y entrega un `.mp4`
listo para el teléfono o para proyectar en clase.

```bash
motor-video-fisica ejemplos/01_bloque_friccion.yaml
```

El guion se escribe a mano o con **cualquier IA** (ver [Con cualquier IA, o sin IA](#con-cualquier-ia-o-sin-ia));
el render es local y no necesita claves ni cuentas.

Nació en el curso FIS093 «Introducción a la Física» del Bachillerato en Ingeniería de la
Universidad Adolfo Ibáñez (Chile), para que el estudiante vea en el teléfono el **mismo
procedimiento** que usa en la sala.

---

## La estructura fija de cada video

Todos los videos siguen el mismo orden, que es el del método **CLARO** (Comprender, Listar,
Analizar, Resolver, Observar). El video no nombra las letras: las recorre.

| Etapa | En el guion | En el video |
|---|---|---|
| **C**omprender | `titulo`, `enunciado`, `voz_enunciado` | La pregunta-gancho y el sistema animado |
| **L**istar | `datos`, `resultados`, `chips` | Las fichas de arriba, con la incógnita en «?» |
| **A**nalizar | `pasos` | La ley que vale y por qué, **solo en símbolos** |
| **R**esolver | último paso (despeje) + `sustitucion` | El despeje con letras; los números aparecen **una sola vez**, en el penúltimo paso |
| **O**bservar | `resultado` | El número y lo que dice del sistema (en la voz) |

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
motor-video-fisica plantillas/plantilla_claro.yaml --validar                # lee el guion, no renderiza
motor-video-fisica plantillas/plantilla_claro.yaml --calidad borrador --sin-voz
```

El primero imprime el plan de fases y los resultados calculados; el segundo deja
`videos/borrador/mi_problema.mp4` (unos 40 s de render).

---

## Uso

```bash
motor-video-fisica guion.yaml                      # alta calidad (1080×1920), con voz
motor-video-fisica guion.yaml --calidad borrador   # 540×960, para revisar rápido
motor-video-fisica ejemplos/                       # todos los .yaml de la carpeta
motor-video-fisica guion.yaml --sin-voz            # mudo; no necesita internet
motor-video-fisica guion.yaml --color rojo --firma "@micuenta"
motor-video-fisica guion.yaml --voz es-MX-DaliaNeural --velocidad +5%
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

Los tres ejemplos de [`ejemplos/`](ejemplos) están comentados:

| Ejemplo | Sistema | Qué muestra |
|---|---|---|
| `01_bloque_friccion.yaml` | `bloque_horizontal` | Segunda ley con fricción; bloque translúcido sin fricción para comparar |
| `02_plano_inclinado.yaml` | `plano_inclinado` | Ejes inclinados, componentes del peso, la masa se cancela |
| `03_mesa_polea.yaml` | `mesa_polea` | Dos cuerpos, una cuerda; la tensión se cancela al sumar |

Lo esencial:

- **Los resultados se calculan** (`expr:`), nunca se escriben a mano. En los textos,
  `[[a]]` se reemplaza por el valor con unidad y cifras significativas; `[[a:n]]`, solo el número.
- **Las cifras significativas** salen de cómo se escribe el dato: `"2,50"` tiene tres.
- **Números solo en `sustitucion`.** En los pasos, todo en símbolos.
- **`voz`** se escribe como se pronuncia («mu ka», «eme por ge»). La tabla
  `pronunciacion.yaml` lee unidades y símbolos en los `[[...]]`.
- **Colores por rol** en las ecuaciones: `\col{peso}{m g}`, `\col{normal}{N}`,
  `\col{friccion}{f_k}`, `\col{tension}{T}`, `\col{aplicada}{F}`, `\col{acel}{a}`,
  `\col{velocidad}{v}`, `\col{cinetica}{K}`. La flecha y su ecuación comparten color.
- **Acciones sincronizadas** con la voz: `{fuerzas: [N], al_decir: normal}` hace crecer la
  normal justo cuando la voz dice «normal».
- **~150 palabras** de voz dan ~50 s de video.

### Sistemas incluidos

| `tipo` | Parámetros principales |
|---|---|
| `bloque_horizontal` | `masa`, `aceleracion`, `superficie` (`lisa`/`rugosa`), `fantasma`, `fuerzas` |
| `plano_inclinado` | `angulo`, `masa`, `aceleracion`, `superficie`, `fantasma`, `fuerzas` (direcciones `baja_plano`, `sube_plano`, `normal_plano`, `contra_plano`) |
| `atwood` | `masas: [m1, m2]`, `aceleracion`, `fuerzas` |
| `mesa_polea` | `masas: [m1, m2]`, `aceleracion`, `superficie`, `fuerzas` |

Acciones disponibles en `sistema:` de cada paso: `fuerzas`, `dcl`, `resaltar`, `atenuar`,
`restaurar`, `ocultar`, `ejes`, `mover`.

### Agregar sistemas o figuras propias

**Un sistema nuevo** es una clase que hereda de `Sistema` y se registra con
`@registrar("nombre")`. Guárdala en un `.py` y cárgala con `--extension`; o agrégala a
`motor_video_fisica/sistemas/`, que se importa solo. Los tres sistemas incluidos sirven de modelo.

**Una figura propia** para un cuerpo (un carrito, una pelota, un personaje):

```python
# mis_figuras.py
from manim import Circle, VGroup
from motor_video_fisica.extensiones import registrar_figura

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
motor-video-fisica guion.yaml --extension mis_figuras.py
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
   `plantillas/plantilla_claro.yaml` y de un ejemplo (por ejemplo `ejemplos/01_bloque_friccion.yaml`):

   ```text
   Escribe un guion YAML para el motor «motor-video-fisica», con exactamente la misma
   estructura que la plantilla y el ejemplo que pego abajo. El problema es:
   <enunciado del problema y, si lo tienes, su desarrollo>
   Reglas: usa solo uno de los sistemas del ejemplo (bloque_horizontal, plano_inclinado,
   atwood o mesa_polea); los resultados se calculan con expr:, nunca a mano; los pasos van
   solo en símbolos y los números aparecen una sola vez, en sustitucion; la voz suma unas
   150 palabras y se escribe como se pronuncia. Responde solo con el YAML.
   ```

2. Guarda la respuesta como `mi_problema.yaml`.
3. Revisa el guion antes de gastar tiempo de render (lee el guion y calcula los resultados):

   ```bash
   motor-video-fisica mi_problema.yaml --validar
   ```

   Si aparece un error, cópialo al chat y pide que corrija el YAML.
4. Mira un borrador rápido y, si está bien, el video final:

   ```bash
   motor-video-fisica mi_problema.yaml --calidad borrador
   motor-video-fisica mi_problema.yaml
   ```

**La física la revisa el docente.** La IA puede equivocarse en un signo o en una ley; el
paso `--validar` muestra los resultados calculados para comprobarlos antes de publicar.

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
- Desarrollado en la **Universidad Adolfo Ibáñez**, Bachillerato en Ingeniería, por
  **David Aguayo Vera** y **Gladys Farias**.

## Licencia

[MIT](LICENSE): puedes usar, modificar y redistribuir el motor, también en material
institucional, manteniendo el aviso de autoría.
