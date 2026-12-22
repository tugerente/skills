# Las seis preguntas y cómo se ordenan las causas

Este diagnóstico **no lee archivos**: son seis preguntas con opciones. Con solo respuestas no se puede afirmar la causa de
una baja de ventas: el skill dice cuáles son las **más probables**, en un orden que sale de las reglas de abajo (no de la IA),
y qué dato confirmaría cada una. Con código, lo hace `scripts/armar_pdf.py` (corre `--calcular` antes de escribir nada).
Sin código (ChatGPT sin Python), aplica las mismas reglas a mano. Los límites son una guía general, no una norma.

## Cómo se pregunta
Cada pregunta se hace **con sus opciones a la vista**, tal como están en la tabla (con su texto de pregunta). El dueño puede
responder de tres maneras, y tú nunca divides ni estimas:

1. **Elige una opción**, la dice en palabras o da su cifra («bajaron cerca de 30 %»). Tú pones el código de la opción que la
   contiene (justo en el borde vale la opción que dice «hasta»). Equivalencias en palabras: una décima parte es 10 %, una
   quinta parte 20 %, un cuarto 25 %, un tercio cerca de 33 %, la mitad 50 %.
2. **Da montos en bolivianos** de lo que vendía antes y de lo que vende ahora, del mismo período (por ejemplo, un mes). No
   dividas: guárdalos tal cual en `montos` (`ventas_antes_bs`, `ventas_ahora_bs`, cada uno con su `cifra` y su `texto` dicho: «18.000») y deja el
   código en `null`. El punto separa miles y la coma decimales («18.000» es 18000, «12,50» es 12,5); solo se repregunta lo ambiguo
   («12.50», «1.5», «12,500», «12 50», «12bs50»). El script hace la cuenta y elige la opción. Si da uno solo, pídele el otro una vez.
3. **Respuesta vaga** («no sé, unos 2 meses, quizás»): repregunta **una** vez con las opciones a la vista. Si sigue siendo una
   aproximación, úsala y anota su clave en `aproximadas` (el PDF dice «aproximado, lo que dijiste»). Si sigue en «no sé», esa
   pregunta queda `null` (revisar). No empujes una tercera vez. **«No cambié nada» es una respuesta; «no sé» no lo es.**

Las preguntas 4 y 5 se pueden marcar con más de una opción: va una lista de códigos. «No cambié nada» y «no cambió nada» van
solas, nunca con otras opciones.

## Las preguntas y sus opciones

| # | Cómo se pregunta (clave) | Opción (código): etiqueta |
|---|---|---|
| 1a | ¿Cuánto bajaron tus ventas, comparado con lo que vendías antes de que empezara la baja? (`caida`; montos: `ventas_antes_bs`, `ventas_ahora_bs`) | `no_bajaron`: No bajaron. `poco`: Bajaron hasta 10 %. `medio`: Bajaron más de 10 % y hasta 25 %. `mucho`: Bajaron más de 25 % |
| 1b | ¿Desde hace cuánto bajaron? (`desde`) | `menos_1`: Hace menos de 1 mes. `de_1_a_3`: Hace de 1 a 3 meses. `mas_3`: Hace más de 3 meses |
| 2 | ¿Bajó casi todo lo que vendes, o solo algunos productos? (`alcance`) | `todo`: Bajó casi todo. `algunos`: Bajaron solo algunos productos y el resto sigue igual |
| 3 | ¿Qué bajó: vienen menos clientes, o cada cliente compra menos? (`quien`) | `menos_clientes`: Vienen menos clientes. `menos_compra`: Vienen los mismos, pero cada uno compra menos. `ambos`: Las dos cosas |
| 4 | ¿Cambiaste algo en tu negocio poco antes de que bajaran las ventas? Puedes marcar más de una. (`propio`) | `precios`: Subí mis precios. `horario`: Cambié mi horario o los días que atiendo. `personal`: Cambió quien atiende. `stock`: Se me acaban productos o cambié de proveedor. `nada`: No cambié nada |
| 5 | ¿Cambió algo afuera de tu negocio? Puedes marcar más de una. (`afuera`) | `competencia`: Abrió un competidor, o uno bajó sus precios. `obra`: Hay una obra, un bloqueo o un cambio en mi calle o zona. `temporada`: Es una época baja para mi rubro. `economia`: Mis clientes tienen menos plata para gastar. `nada`: No cambió nada |
| 6 | ¿Pasó lo mismo en esta época el año pasado? (`anio_pasado`) | `si`: Sí, el año pasado también bajaron en esta época. `no`: No, el año pasado no bajaron |

La pregunta 1 tiene dos partes (cuánto y desde cuándo), igual que la 4 de «¿Qué atiendo primero en mi negocio?»: son seis preguntas.
Si dice «no bajaron», no hace falta seguir: el diagnóstico es sobre una baja.

## El color y cuándo hay resultado
- **El color habla de cuánto bajaron, no de la causa:** `poco` es amarillo; `medio` y `mucho`, rojo; si no bajaron, verde. Es el
  mismo corte de 10 % que usa «¿Qué atiendo primero en mi negocio?» para las ventas. Una baja de 0 % (o menos) es «no bajaron», no «poco».
- **Hay resultado** si respondió `caida` con una baja (`poco`, `medio` o `mucho`) **y** al menos 3 de las otras 6 respuestas
  (`desde`, `alcance`, `quien`, `propio`, `afuera`, `anio_pasado`). Si no, es «no se puede evaluar»: sin causas, sin oferta
  y el primer paso es conseguir los datos que faltan (el script lo escribe).
- **«No bajaron»** no es un dato que falte: es un resultado sin baja que explicar (verde). Sin causas ni diagnóstico siguiente; la
  invitación de siempre sale con la frase general de la marca (nunca la etiqueta «no se puede evaluar»).
- Un dato que falta no es cero ni «no cambió nada».
- **El número manda sobre el código:** si el dueño da una cifra (o montos) que cae en otra opción que el código, vale la cifra y
  `--calcular` avisa. Un código que no existe deja esa pregunta en «revisar», con aviso.

## Cómo se ordenan las causas
1. Cada respuesta suma o resta puntos a las causas de la lista de abajo (las reglas). El script suma los puntos de todas las
   reglas que se cumplen; los puntos **nunca se muestran** (ni como cifra ni como porcentaje): solo el orden.
2. **Una causa solo entra si el dueño marcó el hecho que la define** (columna `requiere` del bloque de abajo: por ejemplo, el
   cambio de precios exige que haya marcado «subí mis precios»). Las reglas de apoyo solo suman: no crean una causa. Con
   `propio: nada` o sin ese dato, esa causa no sale aunque sume puntos.
3. Entran las causas con **4 puntos o más** que cumplen lo anterior, hasta **3**, de más a menos puntos. Con igual puntaje manda este orden:
   precios, faltantes, atencion, competencia, zona, economia, temporada, producto_puntual (primero lo que está en las manos del dueño).
4. Si ninguna entra: **no destaca una causa**. El PDF lo dice y el primer paso es el dato que las separa.
5. Cada causa muestra las razones de las reglas que sumaron (hasta 2, las de más puntos primero), con las palabras de esta
   tabla: «Suena probable porque me contaste que …». Un resultado nunca dice «la causa es»: siempre «más probable».

```json
{
  "orden_preguntas": ["caida", "desde", "alcance", "quien", "propio", "afuera", "anio_pasado"],
  "otras": ["desde", "alcance", "quien", "propio", "afuera", "anio_pasado"],
  "minimo_otras": 3,
  "umbral_causa": 4,
  "max_causas": 3,
  "orden_empate": ["precios", "faltantes", "atencion", "competencia", "zona", "economia", "temporada", "producto_puntual"],
  "color_caida": {"no_bajaron": "verde", "poco": "amarillo", "medio": "rojo", "mucho": "rojo"},
  "requiere": {
    "precios": [{"propio": "precios"}],
    "faltantes": [{"propio": "stock"}],
    "atencion": [{"propio": "horario"}, {"propio": "personal"}],
    "competencia": [{"afuera": "competencia"}],
    "zona": [{"afuera": "obra"}],
    "economia": [{"afuera": "economia"}],
    "temporada": [{"afuera": "temporada"}, {"anio_pasado": "si"}],
    "producto_puntual": [{"alcance": "algunos"}]},
  "preguntas": {
    "caida": {"q": "cuánto bajaron tus ventas, comparado con lo que vendías antes de que empezara la baja", "etiqueta": "Cuánto bajaron tus ventas",
      "dato": "cuánto bajaron tus ventas", "tipo": "una",
      "como": "compara lo que vendiste en las últimas semanas con lo que vendías antes de que bajaran, en tus registros.",
      "opciones": {
        "no_bajaron": "No bajaron",
        "poco": "Bajaron hasta 10 %",
        "medio": "Bajaron más de 10 % y hasta 25 %",
        "mucho": "Bajaron más de 25 %"},
      "cifra": {"unidad": "%", "max": 100, "max_sube": 1000, "direccion": true, "cero": "no_bajaron", "cortes": [["<=", 10, "poco"], ["<=", 25, "medio"]], "resto": "mucho"},
      "derivar": {"num": "ventas_ahora_bs", "den": "ventas_antes_bs"}},
    "desde": {"q": "desde hace cuánto bajaron tus ventas", "etiqueta": "Desde cuándo bajaron", "dato": "desde cuándo bajaron tus ventas", "tipo": "una",
      "como": "mira en tus registros desde qué semana empezaron a bajar tus ventas.",
      "opciones": {
        "menos_1": "Menos de 1 mes",
        "de_1_a_3": "De 1 a 3 meses",
        "mas_3": "Más de 3 meses"},
      "cifra": {"unidad": "meses", "max": 120, "cortes": [["<", 1, "menos_1"], ["<=", 3, "de_1_a_3"]], "resto": "mas_3"}},
    "alcance": {"q": "si bajó casi todo lo que vendes o solo algunos productos", "etiqueta": "Qué bajó", "dato": "si bajó todo o solo algunos productos", "tipo": "una",
      "como": "mira en tus registros si bajó casi todo o solo algunos productos.",
      "opciones": {
        "todo": "Bajó casi todo",
        "algunos": "Bajaron solo algunos productos"}},
    "quien": {"q": "si vienen menos clientes o cada cliente compra menos", "etiqueta": "Clientes", "dato": "si vienen menos clientes o cada uno compra menos", "tipo": "una",
      "como": "fíjate si vienen menos clientes o si los mismos clientes compran menos.",
      "opciones": {
        "menos_clientes": "Menos clientes",
        "menos_compra": "Compran menos",
        "ambos": "Las dos cosas"}},
    "propio": {"q": "si cambiaste algo en tu negocio poco antes de que bajaran las ventas", "etiqueta": "Lo que cambiaste", "dato": "si cambiaste algo en tu negocio", "tipo": "varias",
      "como": "haz una lista de lo que cambiaste en tu negocio poco antes de que bajaran las ventas.",
      "opciones": {
        "precios": "Subiste tus precios",
        "horario": "Cambiaste tu horario",
        "personal": "Cambió quien atiende",
        "stock": "Se te acaban productos o cambiaste de proveedor",
        "nada": "No cambiaste nada"}},
    "afuera": {"q": "si cambió algo afuera de tu negocio", "etiqueta": "Lo que cambió afuera", "dato": "si cambió algo afuera de tu negocio", "tipo": "varias",
      "como": "haz una lista de lo que cambió afuera de tu negocio en esos días: competencia, obras, época del año o la plata de tus clientes.",
      "opciones": {
        "competencia": "Un competidor",
        "obra": "Obra, bloqueo o un cambio en tu calle",
        "temporada": "Época baja",
        "economia": "Clientes con menos plata",
        "nada": "No cambió nada"}},
    "anio_pasado": {"q": "si pasó lo mismo en esta época el año pasado", "etiqueta": "El año pasado", "dato": "si pasó lo mismo el año pasado", "tipo": "una",
      "como": "mira tus registros de esta misma época del año pasado.",
      "opciones": {
        "si": "Sí, también bajaron",
        "no": "No bajaron"}}
  },
  "reglas": [
    {"si": {"alcance": "todo"}, "causa": "precios", "puntos": 1, "razon": "bajó casi todo"},
    {"si": {"alcance": "todo"}, "causa": "atencion", "puntos": 1, "razon": "bajó casi todo"},
    {"si": {"alcance": "todo"}, "causa": "competencia", "puntos": 1, "razon": "bajó casi todo"},
    {"si": {"alcance": "todo"}, "causa": "economia", "puntos": 1, "razon": "bajó casi todo"},
    {"si": {"alcance": "todo"}, "causa": "temporada", "puntos": 1, "razon": "bajó casi todo"},
    {"si": {"alcance": "algunos"}, "causa": "producto_puntual", "puntos": 3, "razon": "bajaron solo algunos productos, el resto sigue igual"},
    {"si": {"alcance": "algunos"}, "causa": "faltantes", "puntos": 2, "razon": "bajaron solo algunos productos, el resto sigue igual"},
    {"si": {"alcance": "algunos", "propio": "nada"}, "causa": "producto_puntual", "puntos": 1, "razon": "no cambiaste nada en tu negocio"},
    {"si": {"alcance": "algunos", "afuera": "nada"}, "causa": "producto_puntual", "puntos": 1, "razon": "no cambió nada afuera"},
    {"si": {"alcance": "algunos", "desde": "mas_3"}, "causa": "producto_puntual", "puntos": 1, "razon": "la baja lleva más de 3 meses"},
    {"si": {"quien": "menos_clientes"}, "causa": "competencia", "puntos": 2, "razon": "vienen menos clientes"},
    {"si": {"quien": "menos_clientes"}, "causa": "zona", "puntos": 2, "razon": "vienen menos clientes"},
    {"si": {"quien": "menos_clientes"}, "causa": "atencion", "puntos": 1, "razon": "vienen menos clientes"},
    {"si": {"quien": "menos_clientes"}, "causa": "precios", "puntos": 1, "razon": "vienen menos clientes"},
    {"si": {"quien": "menos_compra"}, "causa": "precios", "puntos": 2, "razon": "cada cliente compra menos"},
    {"si": {"quien": "menos_compra"}, "causa": "economia", "puntos": 2, "razon": "cada cliente compra menos"},
    {"si": {"quien": "menos_compra"}, "causa": "faltantes", "puntos": 1, "razon": "cada cliente compra menos"},
    {"si": {"quien": "ambos"}, "causa": "competencia", "puntos": 1, "razon": "vienen menos clientes, cada uno compra menos"},
    {"si": {"quien": "ambos"}, "causa": "zona", "puntos": 1, "razon": "vienen menos clientes, cada uno compra menos"},
    {"si": {"quien": "ambos"}, "causa": "economia", "puntos": 1, "razon": "vienen menos clientes, cada uno compra menos"},
    {"si": {"quien": "ambos"}, "causa": "temporada", "puntos": 1, "razon": "vienen menos clientes, cada uno compra menos"},
    {"si": {"propio": "precios"}, "causa": "precios", "puntos": 4, "razon": "subiste tus precios"},
    {"si": {"propio": "horario"}, "causa": "atencion", "puntos": 3, "razon": "cambiaste tu horario"},
    {"si": {"propio": "personal"}, "causa": "atencion", "puntos": 3, "razon": "cambió quien atiende"},
    {"si": {"propio": "stock"}, "causa": "faltantes", "puntos": 4, "razon": "se te acaban productos o cambiaste de proveedor"},
    {"si": {"afuera": "competencia"}, "causa": "competencia", "puntos": 4, "razon": "abrió un competidor o uno bajó sus precios"},
    {"si": {"afuera": "obra"}, "causa": "zona", "puntos": 4, "razon": "hay una obra, un bloqueo o un cambio en tu zona"},
    {"si": {"afuera": "temporada"}, "causa": "temporada", "puntos": 4, "razon": "es una época baja para tu rubro"},
    {"si": {"afuera": "economia"}, "causa": "economia", "puntos": 4, "razon": "tus clientes tienen menos plata para gastar"},
    {"si": {"anio_pasado": "si"}, "causa": "temporada", "puntos": 4, "razon": "el año pasado también bajaron en esta época"},
    {"si": {"anio_pasado": "no"}, "causa": "temporada", "puntos": -3, "razon": null},
    {"si": {"desde": "menos_1"}, "causa": "precios", "puntos": 1, "razon": "la baja empezó hace menos de 1 mes"},
    {"si": {"desde": "menos_1"}, "causa": "atencion", "puntos": 1, "razon": "la baja empezó hace menos de 1 mes"},
    {"si": {"desde": "menos_1"}, "causa": "zona", "puntos": 1, "razon": "la baja empezó hace menos de 1 mes"},
    {"si": {"desde": "menos_1"}, "causa": "faltantes", "puntos": 1, "razon": "la baja empezó hace menos de 1 mes"},
    {"si": {"desde": "mas_3"}, "causa": "competencia", "puntos": 1, "razon": "la baja lleva más de 3 meses"},
    {"si": {"desde": "mas_3"}, "causa": "economia", "puntos": 1, "razon": "la baja lleva más de 3 meses"}
  ]
}
```

## Lo que escribe el script (plantillas)

**Todo el texto del PDF lo escribe el script**, desde estas plantillas; la IA no escribe ninguna frase. Solo llena campos
estructurados (`perfil`, `dijo`, `montos`, `respuestas`, `negocio`). Sin script (ChatGPT sin código), tú escribes el texto con
estas mismas frases, tal cual y sin agregar nada. Las llaves `{ }` se llenan con lo de la tabla: nada más.

- **Resumen (sección 1):** «Gracias por contarme de <tu rubro> en <ciudad>.» (un rubro de la lista que es una sola cosa sale con su artículo: «tu ferretería»; los demás, y todo rubro confirmado, salen «tu negocio de <rubro>») (sin rubro: «de tu negocio en <ciudad>»; sin ciudad:
  sin «en…»; sin ninguno: «Gracias por contarme cómo va tu negocio.») y, si hay `quien`: «Me contaste que <quién> te ayuda en el negocio.»
- **Sección 2 (lo que me contaste):** una fila por pregunta, con la etiqueta de la opción elegida (varias, unidas con «; ») y,
  si el dueño dio su cifra, «Dijiste: cerca de 30 %» («unos 2 meses»); con montos, «Con tus montos: Bs 80 ahora contra Bs 100 antes: bajaron 20 %»
  (con un monto aproximado: «Bs 80 ahora contra cerca de Bs 100 antes: bajaron cerca de 20 %»).
  Los bolivianos llevan sus centavos cuando los hay, y los porcentajes los decimales que hagan falta para que lo que se ve caiga del
  mismo lado del límite que el valor real (10,004 % no se muestra como «10 %»). Las cifras que dijo el dueño se comparan y se muestran
  hasta con 9 decimales. Sin dato: «Falta: <dato>». Una cifra que no se puede leer o que puede leerse de dos formas (miles o decimales) nunca se
  completa por el dueño: se le pide la cifra completa. Con «no bajaron» no salen filas de «revisar».
- **Con «no bajaron» (sección «3. Tu resultado»):** el título «Tus ventas no bajaron» y, en la línea siguiente, la comparación de la plantilla
  (`comparacion_subieron`, `comparacion_igual` o `comparacion_dijo`; con solo la opción marcada no hay esa línea), y después `texto`.
- **Veredicto (sección 3):** la plantilla `veredicto_una` o `veredicto_varias`; sin causa, `veredicto_sin_causa`. Debajo, una
  línea por causa: «Primera: <causa>. Suena probable porque me contaste que <razones>. Lo confirmaría este dato: <dato>.»
- **Primer paso:** el de la causa más probable. Si ya es cliente, el de `paso_cliente`.
- **Leyenda** (bajo el veredicto): la de `leyendas` que toca: `ok` con resultado, `no_bajaron` o `sin_veredicto`. Con resultado no
  nombra «no se puede evaluar»; con «no bajaron» el color es verde y no nombra ningún dato faltante.
- **Cierre:** `cierre_varias` (dos causas o más), `cierre_una`, o `cierre_sin_causa`.

```json
{
  "titulos": {"amarillo": "Hay causas que revisar", "rojo": "Hay causas que revisar primero",
              "amarillo_una": "Hay una causa que revisar", "rojo_una": "Hay una causa que revisar primero", "sin_causa": "Aún no destaca una causa"},
  "secciones": {"decision": "1. Tu negocio", "numeros": "2. Lo que me contaste", "veredicto": "3. Las causas más probables",
                "primer_paso": "4. Tu primer paso", "oferta": "5. Para llevarlo más lejos"},
  "sin_veredicto": {"titulo": "Faltan datos para ordenar las causas",
    "texto": "Con lo que me contaste todavía no alcanza para ordenar las causas más probables. Abajo está cómo conseguir cada dato.",
    "seccion": "4. Tus primeros pasos", "intro": "Aún no me diste estos datos; con ellos te doy las causas más probables:",
    "cierre": "Cuando los tengas, vuelve a hacer este diagnóstico.",
    "titulo_uno": "Falta un dato para ordenar las causas",
    "texto_uno": "Con lo que me contaste todavía no alcanza para ordenar las causas más probables. Abajo está cómo conseguir ese dato.",
    "seccion_uno": "4. Tu primer paso", "intro_uno": "Aún no me diste este dato; con él te doy las causas más probables:",
    "cierre_uno": "Cuando lo tengas, vuelve a hacer este diagnóstico."},
  "no_bajaron": {"titulo": "Tus ventas no bajaron",
    "seccion": "3. Tu resultado",
    "comparacion_subieron": "Con tus montos, tus ventas subieron {pct}.",
    "comparacion_igual": "Con tus montos, tus ventas se mantuvieron.",
    "comparacion_subieron_aprox": "Con tus montos, tus ventas subieron cerca de {pct}.",
    "comparacion_igual_aprox": "Con tus montos, tus ventas se mantuvieron más o menos igual.",
    "comparacion_dijo": "Me dijiste {cifra}: tus ventas se mantuvieron.", "comparacion_dijo_subieron": "Me dijiste que {cifra}: tus ventas no bajaron.",
    "texto": "Si más adelante bajan, vuelve a hacer este diagnóstico.",
    "paso": "Esta semana, anota lo que vendes cada semana, para ver rápido si empieza una baja.",
    "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas y elige un día fijo para repetirlo, para ver rápido si empieza una baja.",
    "oferta": {"texto": "Si quieres saber cada día qué vendes, qué te falta y cuánto ganas, en tuGerente lo vemos contigo."}},
  "leyendas": {
    "ok": "Amarillo: tus ventas bajaron hasta 10 %. Rojo: bajaron más de 10 %. El color habla de cuánto bajaron, no de la causa.",
    "no_bajaron": "Verde: tus ventas no bajaron.",
    "sin_veredicto": "No se puede evaluar: faltan datos necesarios para ordenar las causas.",
    "sin_veredicto_uno": "No se puede evaluar: falta un dato necesario para ordenar las causas."},
  "frases": {
    "veredicto_una": "La causa más probable es {lista}. Todavía es una sospecha: el dato de abajo la pone a prueba.",
    "veredicto_varias": "Las causas más probables, en este orden, son {lista}. Son sospechas: cada una se pone a prueba con su dato.",
    "veredicto_sin_causa": "Con lo que me contaste no destaca ninguna causa como la más probable. Prefiero no adivinar: el dato de abajo te ayuda a encontrarla.",
    "causa": "{orden}: {nombre}. Suena probable porque {razones}. Este dato la pondría a prueba: {confirma}.",
    "orden": ["Primera", "Segunda", "Tercera"],
    "paso_sin_causa": "Esta semana, compara lo que vendes de cada producto, semana por semana, con antes de la baja.",
    "paso_sin_causa_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas y compáralo con lo que vendías antes de la baja.",
    "cierre_varias": "Con el dato de la primera causa, vuelve a hacer este diagnóstico.",
    "cierre_una": "Con ese dato, vuelve a hacer este diagnóstico.",
    "cierre_sin_causa": "Con ese dato, vuelve a hacer este diagnóstico: las causas se separan."
  },
  "mensajes": {
    "resumen": "Gracias por contarme de {rubro} en {ciudad}.", "rubro_propio": "tu {rubro}", "rubro_de": "tu negocio de {rubro}",
    "resumen_sin_ciudad": "Gracias por contarme de {rubro}.",
    "resumen_sin_rubro": "Gracias por contarme de tu negocio en {ciudad}.",
    "resumen_vacio": "Gracias por contarme cómo va tu negocio.",
    "resumen_quien": "Me contaste que {quien} te ayuda en el negocio.",
    "con_montos": "Con tus montos: {cuenta}",
    "dijiste": "Dijiste: {cifra}",
    "aproximado": "Aproximado, lo que dijiste",
    "falta": "Falta: {dato}",
    "cuenta_baja": "{ahora} ahora contra {antes} antes: bajaron {pct}",
    "cuenta_subieron": "{ahora} ahora contra {antes} antes: subieron {pct}",
    "cuenta_igual": "{ahora} ahora contra {antes} antes: se mantuvieron",
    "monto_aprox": "cerca de {monto}",
    "cuenta_baja_aprox": "{ahora} ahora contra {antes} antes: bajaron cerca de {pct}",
    "cuenta_subieron_aprox": "{ahora} ahora contra {antes} antes: subieron cerca de {pct}",
    "cuenta_igual_aprox": "{ahora} ahora contra {antes} antes: se mantuvieron más o menos igual",
    "cuenta_poco_aprox": "{ahora} ahora contra {antes} antes: bajaron muy poco",
    "montos": {"ventas_antes_bs": "lo que vendías antes de la baja", "ventas_ahora_bs": "lo que vendes ahora"},
    "no_pude_leer": "No pude leer la cifra que diste de {monto}",
    "no_pude_leer_como": "escribe en bolivianos, con números, {monto}.",
    "ambiguo": "La cifra de {monto} se puede leer de más de una forma: dime la cifra completa",
    "ambiguo_como": "dime la cifra completa de {monto}, con todos sus números.",
    "cero": "Con 0 en {monto} no puedo calcular cuánto bajaron",
    "cero_como": "escribe en bolivianos {monto}, del mismo período: con 0 no se puede calcular.",
    "falta_monto_como": "escribe en bolivianos {montos}, del mismo período.",
    "cifra_ilegible_como": "dime con un número, en {unidad}, {dato}.",
    "caida_nada": "No me quedó claro si tus ventas bajaron o no",
    "caida_nada_como": "dime si no bajaron nada (y lo anoto como «no bajaron»); si bajaron algo, dime cuánto, en porcentaje (por ejemplo, 30).",
    "unidad_nombre": {"%": "porcentaje (por ejemplo, 30)", "meses": "meses (por ejemplo, 2)", "días": "días"},
    "cifra": {"%": "{n} %", "meses": "{n} meses", "mes_uno": "{n} mes", "días": "{n} días"},
    "cifra_sube": "subieron {n} %", "aprox_sube": "subieron cerca de {n} %", "menos_de": "menos de 0,000001 %", "aprox": {"mes_uno": "cerca de {x}", "%": "cerca de {x}", "meses": "unos {x}", "días": "unos {x}"}
  },
  "causas": {
    "precios": {"nombre": "el cambio de tus precios", "confirma": "cuántos clientes vinieron y cuánto compró cada uno en las semanas antes y después de subir los precios",
      "paso": "Esta semana, anota la fecha en que subiste los precios y compara tus ventas de las semanas antes y después, producto por producto.",
      "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas antes y después de subir los precios."},
    "faltantes": {"nombre": "productos que se te acaban o que cambiaron", "confirma": "qué productos te faltaron o cambiaron en estas semanas y si son los mismos que más bajaron",
      "paso": "Esta semana, anota qué productos te faltaron o cambiaron y compáralos con los productos que más bajaron.",
      "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas y compáralo con los productos que te faltaron o cambiaron."},
    "atencion": {"nombre": "el cambio de horario o de quien atiende", "confirma": "cuánto vendías por día y por turno antes del cambio y cuánto ahora",
      "paso": "Esta semana, anota desde qué día cambió y compara lo que vendías por día y por turno antes con lo que vendes ahora.",
      "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas por día, antes y después del cambio."},
    "competencia": {"nombre": "un competidor que te quita ventas", "confirma": "dónde compran ahora algunos de tus clientes, y a qué precio",
      "paso": "Esta semana, pregunta a algunos de tus clientes dónde más compran ahora y qué les ofrecen allí.",
      "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas y, con eso a la mano, pregunta a algunos de tus clientes dónde más compran ahora y qué les ofrecen allí."},
    "zona": {"nombre": "una obra, un bloqueo o un cambio en tu zona", "confirma": "cuánto vendiste los días en que cambió algo en tu calle o tu zona, contra los días normales",
      "paso": "Esta semana, anota desde cuándo cambió algo en tu calle o tu zona y compara lo que vendiste esos días con los demás.",
      "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas de los días en que cambió algo en tu calle o tu zona y compáralo con los demás días."},
    "economia": {"nombre": "clientes con menos plata para gastar", "confirma": "qué productos dejaron de comprar tus clientes y si se pasaron a los más baratos",
      "paso": "Esta semana, fíjate qué productos compran ahora tus clientes y cuáles dejaron de comprar, para ver si se pasaron a los más baratos.",
      "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas y fíjate qué productos dejaron de comprar tus clientes, para ver si se pasaron a los más baratos."},
    "temporada": {"nombre": "una baja de temporada", "confirma": "lo que vendiste en esta misma época del año pasado y en los meses que siguieron",
      "paso": "Esta semana, busca en tus registros lo que vendiste en esta misma época del año pasado y en los meses que siguieron.",
      "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas de esta misma época del año pasado y de los meses que siguieron."},
    "producto_puntual": {"nombre": "pocos productos que se venden menos", "confirma": "cuánto vendías de esos productos antes y cuánto ahora, y si alguien más los ofrece más barato",
      "paso": "Esta semana, haz una lista de los productos que más bajaron y anota cuánto vendías de cada uno antes y ahora.",
      "paso_cliente": "Esta semana, mira en tus reportes de tuGerente el detalle de tus ventas de los productos que más bajaron y compáralo con lo que vendías antes."}
  }
}
```
