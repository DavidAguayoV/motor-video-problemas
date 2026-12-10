# El guion YAML, campo por campo

Referencia corta para escribir un guion. Los modelos completos y comentados están en
`plantillas/plantilla_claro.yaml` y `ejemplos/` (raíz del repositorio); ante la duda,
copiar el ejemplo más parecido.

## Claves de la raíz

Solo valen estas (otra clave → error de `--validar`):

| Clave | Obligatoria | Qué es |
|---|---|---|
| `id` | sí | nombre del `.mp4`, sin espacios ni tildes (`ej04_interes_compuesto`) |
| `titulo` | sí | la pregunta-gancho, en una línea |
| `enunciado` | sí | texto con LaTeX en `$…$`; los datos como `[[clave]]` |
| `voz_enunciado` | recomendada | lo que dice la voz al inicio: abre con la pregunta del título |
| `datos` | sí | las magnitudes conocidas |
| `resultados` | sí | lo que se calcula; al menos la incógnita |
| `chips` | recomendada | claves de las fichas de arriba (hasta 8): datos + incógnita |
| `pasos` | sí | lista de pasos simbólicos (no puede estar vacía) |
| `sustitucion` | sí | el único paso con números |
| `resultado` | sí | el valor final y lo que significa |
| `sistema` | no | qué se dibuja al centro; sin ella, pizarra con una tarjeta por ficha |
| `nivel` | no | etiqueta de arriba a la izquierda (el curso) |
| `tema` | no | rótulo pequeño de arriba |
| `color` | no | `azul`, `rojo`, `ambar`, `verde`, `violeta`, `turquesa`, `gris`, `lila` o `{fondo: "#…", acento: "#…"}` |
| `firma` | no | marca de agua; vacía por defecto |
| `duracion` | no | fuerza la duración; mejor dejar que la fije la voz |
| `simbolos_voz` | no | cómo leer símbolos propios en la voz |
| `caption`, `hashtags`, `publicacion` | no | texto para publicar; el motor no los dibuja |

## Datos y resultados

```yaml
datos:
  m:  {valor: "2,50", unidad: kg}                       # 3 cifras significativas
  F:  {valor: "12,0", unidad: N, rol: aplicada, tex: 'F'}
resultados:
  a:  {expr: F/m, unidad: m/s^2, rol: acel}             # incógnita por defecto
  ad: {expr: F/m/2, incognita: false, cifras: 3}        # auxiliar, para la voz o la sustitución
```

- `valor` va entre comillas y con coma decimal; las cifras significativas salen de él.
- `expr` es aritmética de Python (`+ - * / **`, paréntesis) con las claves de `datos` y
  de otros `resultados`, más estas funciones: `sqrt` (o `raiz`), `sen`/`sin`, `cos`,
  `tan` (**en grados**), `asen`, `acos`, `atan` (devuelven grados), `ln`, `log10`,
  `exp`, `abs`, `min`, `max` y la constante `pi`.
- `unidad` en LaTeX simple (`m/s^2`, `g/mol`, `'%'`, `'\text{millones}'`).
- `tex` es el símbolo en las fórmulas y fichas (por defecto, la clave).
- En cualquier texto: `[[a]]` = valor con unidad; `[[a:n]]` = solo el número.

## Pasos, sustitución y resultado

```yaml
pasos:
  - titulo: Eje x: segunda ley          # rótulo corto, sin punto final
    eq: '\col{aplicada}{F} = m\,\col{acel}{a}'
    voz: >
      En el eje horizontal solo queda el empuje.
    sistema: [{atenuar: [peso, N], al_decir: horizontal}]
sustitucion:
  titulo: Reemplazamos los datos
  eq: '\col{acel}{a} = \dfrac{[[F:n]]}{[[m:n]]}'
  voz: Reemplazamos los datos.
resultado:
  eq: '\col{acel}{a} = [[a]]'
  voz: >
    La aceleración es [[a]]. Si la masa fuera el doble, sería la mitad.
```

- `eq` es una sola expresión LaTeX (modo matemático, sin `$`). Comillas simples.
- `voz`: sin LaTeX; números solo vía `[[…]]`. La tabla `pronunciacion.yaml` del motor
  lee las unidades; una unidad nueva se agrega ahí con una línea.

## Colores por rol

`\col{rol}{símbolo}` en las ecuaciones y `rol:` en datos, tarjetas, curvas y fuerzas.

- **Generales:** `entrada` (lo que entra: capital, reactivo, insumo), `salida` (lo que
  se obtiene), `perdida` (costos, mermas), `cambio` (tasas, variaciones), `incognita`,
  `dato`.
- **Física:** `peso`, `normal`, `friccion`, `tension`, `aplicada`, `acel`, `velocidad`,
  `cinetica`, `potencial`, `trabajo`, `calor`.

El mismo símbolo, el mismo rol en todo el guion.

## Acciones sincronizadas

En `sistema:` de un paso (o `enunciado:` dentro de la sección `sistema`), una lista de
acciones. Cada acción es `{nombre: [ids], al_decir: palabra}`: ocurre cuando la voz
pronuncia esa palabra (debe estar tal cual en la `voz` de ese paso). Sin `al_decir`,
ocurre al empezar el paso.

| Sistema | Acciones |
|---|---|
| `pizarra` | `mostrar`, `revelar`, `resaltar`, `atenuar`, `restaurar`, `ocultar` |
| `grafico` | `trazar`, `punto`, `mostrar`, `resaltar`, `atenuar`, `ocultar` |
| física | `fuerzas`, `dcl`, `resaltar`, `atenuar`, `restaurar`, `ocultar`, `ejes`, `mover` |
| `matrices` | `mostrar`, `llenar`, `producto`, `transponer`, `determinante`, `inversa`, `marcar`, `nota`, `resaltar`, `limpiar` |
| `volumen_revolucion` | `region`, `girar_solido`, `elemento`, `recorrer`, `laminas`, `mirar`, `pulsar`, `ocultar` |
| `polares` | `ejes`, `trazar`, `sombrear`, `sector`, `sectores`, `arco`, `rayo`, `pulsar`, `ocultar` |

## Sistemas

**Ninguno (sin `sistema:`)** — pizarra automática: una tarjeta por ficha; la incógnita
con «?», que se revela en el resultado. El guion más simple (`ejemplos/06_nota_examen.yaml`).

**`pizarra`** — tarjetas y flechas (`ejemplos/05_estequiometria.yaml`):

```yaml
sistema:
  tipo: pizarra
  tarjetas:
    - {id: H2,  titulo: Hidrógeno, tex: '[[mH2]]', rol: entrada}
    - {id: H2O, titulo: Agua, tex: 'm = \mathord{?}', revela: '[[mH2O]]', rol: salida}
    - {id: nH2, titulo: Moles, tex: 'n = \mathord{?}', revela: '[[nH2]]', rol: cambio, oculta: true}
  filas: [[H2, H2O], [nH2]]
  flechas:
    - {id: f1, de: H2, a: nH2, tex: '\div M', oculta: true}
```

**`grafico`** — curvas y puntos (`ejemplos/04_interes_compuesto.yaml`):

```yaml
sistema:
  tipo: grafico
  x: {desde: 0, hasta: n, marcas: [0, 5, 10], tex: '\text{años}'}
  y: {desde: 0, hasta: 2, marcas: [0, 1, 2], tex: '\text{millones}'}
  curvas:
    - {id: comp, expr: 'C0*(1 + r/100)**x', rol: salida, tex: '\text{compuesto}'}
  puntos:
    - {id: final, x: n, curva: comp, rol: incognita, tex: '[[Cn]]'}
```

La variable de las curvas es `x`; los límites pueden ser claves de datos.

**Física** — `bloque_horizontal`, `plano_inclinado`, `atwood`, `mesa_polea`
(`ejemplos/01`–`03` y la plantilla). Parámetros principales: `masa` o `masas`,
`aceleracion`, `superficie` (`lisa`/`rugosa`), `angulo`, `fantasma` y `fuerzas`:

```yaml
  fuerzas:
    - {id: F, rol: aplicada, dir: derecha, mag: F, tex: '\vec F'}
    - {id: peso, rol: peso, dir: abajo, mag: m*g, tex: 'm\vec g', origen: borde}
```

En el plano inclinado, las direcciones son `baja_plano`, `sube_plano`, `normal_plano`,
`contra_plano`.

**`matrices`** — producto, transpuesta, determinante e inversa, con números o letras
(`ejemplos/07` y `10`). Cada casilla nombra un dato o es LaTeX:

```yaml
sistema:
  tipo: matrices
  matrices:
    B:  {filas: [[b1, b2]]}
    A:  {filas: [[a11, a12], [a21, a22]]}
    BA: {producto: [B, A], generico: c}
  enunciado:
    - {mostrar: [['B =', 'B'], ['A =', 'A']]}
```

En un paso: `{mostrar: {lineas: [['B', 'A'], ['=', 'BA']], vacias: [BA]}}` y después
`{producto: {a: B, b: A, c: BA}, al_decir: primera}`.

**`volumen_revolucion`** — discos, arandelas o cascarones (`ejemplos/08`). La curva va en
`x` o en `y` según el eje y el método (ver el inicio de `sistemas/volumen_revolucion.py`):

```yaml
sistema:
  tipo: volumen_revolucion
  eje: horizontal          # o vertical
  metodo: discos           # o cascarones
  curva: 'sqrt(x)'
  desde: a
  hasta: b
  volumen: V               # el motor comprueba que V sea el volumen
  enunciado:
    - {region: ~, al_decir: región}
```

**`polares`** — curvas `r = f(t)` y áreas (`ejemplos/09`):

```yaml
sistema:
  tipo: polares
  curvas:
    - {id: k, expr: '1 + cos(t)', rol: normal, tex: 'r=1+\cos\theta'}
  region:
    - {desde: t0, hasta: t1, ext: k}     # t0 y t1 son claves de datos o resultados
  area: A                                # el motor comprueba que A sea el área
  enunciado:
    - {trazar: [k], al_decir: cardioide}
```

En estos dos sistemas los ángulos de las curvas van en **radianes** (en `resultados`,
`sen` y `cos` van en grados). La explicación completa de cada parámetro está al inicio de
su archivo en `motor_video_problemas/sistemas/`.

## Errores frecuentes de `--validar`

| Mensaje | Arreglo |
|---|---|
| `claves desconocidas` | una clave de raíz mal escrita (ver la tabla de arriba) |
| `[[x]] no está en 'datos' ni en 'resultados'` | falta definir `x` o está mal escrita |
| `no pude evaluar '…'` | la `expr` usa una clave que no existe o una función no permitida |
| `chip 'x' no está…` | la ficha nombra una clave inexistente |
| `acción inválida` | una acción que ese sistema no tiene (ver la tabla de acciones) |
| `falta 'eq'` | un paso sin ecuación |
