# Las siete preguntas, las cinco áreas y el color

El color de cada área no lo elige la IA: sale de la opción que el dueño escogió en cada pregunta y de la tabla de
abajo. Con código, lo hace `scripts/armar_pdf.py` (corre `--calcular` antes de escribir el resumen). Sin código
(ChatGPT sin Python), aplica la misma tabla a mano. Los límites son una guía general, no una norma.

## Cómo se pregunta
Cada pregunta se hace **con sus opciones a la vista**, tal como están en la tabla (con su texto de pregunta). El
dueño puede responder de tres maneras, y tú nunca divides ni estimas:

1. **Elige una opción** o la dice en palabras o con su cifra («cerca de 12 %»). Tú pones el código de la opción que
   la contiene (justo en el borde vale la opción que dice «hasta» o «de … a»). Equivalencias en palabras: una décima
   parte es 10 %, una quinta parte 20 %, un cuarto 25 %, un tercio cerca de 33 %, la mitad 50 %, tres cuartos 75 %.
2. **Da montos en bolivianos** (en las preguntas 1, 3, 4a y 5). No dividas: guárdalos tal cual en `montos` (clave
   en la tabla de abajo) junto con lo que vende en un mes, y deja el código en `null`. Cada monto va como `{"numero": <cifra sin separadores>, "texto": "<el monto como lo dijo el dueño>"}`, con el texto entre comillas, tal como lo dijo (punto o coma incluidos). El script hace la cuenta y elige
   la opción. Si da el monto pero no sus ventas de un mes, pregúntaselas una vez.
3. **Respuesta vaga** («no sé, unos 10 días, quizás»): repregunta **una** vez con las opciones a la vista. Si sigue
   siendo una aproximación, úsala y anota su clave en `aproximadas` (el PDF dice «aproximado, lo que dijiste»). Si
   sigue en «no sé», esa pregunta queda `null` (revisar). No empujes una tercera vez.

Lo que te queda de cada venta (pregunta 2), tres caminos:
- **Precio y costo (el preferido).** Pídele el precio al que vende y lo que le costó cada uno de sus tres productos que
  más vende. Cada monto va en `montos` como `{"numero", "texto"}` (`precio_1_bs`, `costo_1_bs`, … hasta el 3). El script
  calcula (precio − costo) / precio de cada producto y toma el **promedio simple** de los que dio (basta uno). No lo calcules tú.
- **Solo un porcentaje («gano 30 %»).** Ese número casi siempre es el recargo sobre el costo, no lo que queda de cada venta
  (un recargo de 30 % deja unos 23 % de la venta). Pregunta **una sola vez**: «¿ese {r} % es sobre lo que te costó el producto o sobre lo que cobras?» (plantilla `margen.pregunta`).
  Pon la cifra en `dijo` con `base`: `"costo"` (el recargo, el script lo convierte), `"venta"` (se usa tal cual) o
  `"no_sabe"` (queda en revisar). `base` es obligatoria con un porcentaje en esta pregunta; sin ella el script se detiene.
- **Un servicio sin producto que comprar** («no aplica»): pon en `dijo` de `margen` `{"numero": null, "texto": "no aplica"}`. Queda en
  revisar, sin culpar al dueño.
Con cualquier otra cuenta que no esté en `montos`, no calcules: pídele que elija una opción.

## Las preguntas y sus opciones

| # | Cómo se pregunta (clave) | Área | Opción (código): etiqueta → color |
|---|---|---|---|
| 1 | ¿Cómo vienen tus ventas de este mes comparadas con el mismo mes del año pasado? (`ventas_vs_anio`; montos: `ventas_mes_bs`, `ventas_mes_anio_bs`) | Ventas | `igual_o_mas`: Subieron o quedaron igual → verde. `baja_hasta_10`: Bajaron hasta 10 % → amarillo. `baja_mas_10`: Bajaron más de 10 % → rojo |
| 2 | De cada venta, ¿cuánto te queda más o menos después de pagar lo que te costó el producto? (`margen`; montos: `precio_1_bs`, `costo_1_bs`, `precio_2_bs`, `costo_2_bs`, `precio_3_bs`, `costo_3_bs`) | Lo que te queda de cada venta | `menos_10`: Menos de 10 % → rojo. `de_10_a_20`: De 10 % a menos de 20 % → amarillo. `20_o_mas`: 20 % o más → verde |
| 3 | Si hoy no vendieras nada, ¿para cuántos días te alcanza la plata que tienes en la caja y en el banco para pagar tus gastos? (`caja`; montos: `caja_bs`, `gastos_mes_bs`) | Caja | `menos_15`: Menos de 15 días → rojo. `de_15_a_29`: De 15 a menos de 30 días → amarillo. `30_o_mas`: 30 días o más → verde |
| 4a | ¿Cuánto te deben tus clientes, comparado con lo que vendes en un mes? (`me_deben_monto`; montos: `me_deben_bs`, `ventas_mes_bs`) | Deudas | `nada`: Te deben menos de 10 % de un mes de ventas → verde. `de_10_a_30`: De 10 % a 30 % de un mes de ventas → amarillo. `mas_30`: Más de 30 % → rojo |
| 4b | ¿Desde hace cuánto te deben lo más viejo? (`me_deben_antiguedad`; no se pregunta si no te deben nada) | Deudas | `hasta_30`: Hasta 30 días → verde. `de_31_a_60`: De 31 a 60 días → amarillo. `mas_60`: Más de 60 días → rojo |
| 5 | ¿Cuánto debes en total a proveedores, bancos o personas, comparado con lo que vendes en un mes? (`debo`; montos: `debo_bs`, `ventas_mes_bs`) | Deudas | `menos_25`: Menos de un cuarto de un mes de ventas (menos de 25 %) → verde. `de_25_a_75`: Entre un cuarto y tres cuartos (de 25 % a 75 %) → amarillo. `mas_75`: Más de tres cuartos (más de 75 %) → rojo |
| 6 | ¿Se te acaban productos o insumos? (`faltantes`) | Operación | `casi_nunca`: Casi nunca → verde. `a_veces`: A veces → amarillo. `seguido`: Seguido → rojo |
| 7 | Si te fueras una semana, ¿tu negocio seguiría funcionando? (`sin_mi`) | Operación | `si`: Sí, sin problema → verde. `mas_o_menos`: Más o menos: me llaman para resolver cosas → amarillo. `no`: No: se frena o me llaman todo el tiempo → rojo |

Las preguntas 4a, 4b y 5 forman una sola área, **Deudas**, y 6 y 7 forman **Operación**. Son 7 preguntas y 5 áreas.

## El color de cada área
- El color del área es **el peor** de los colores de sus preguntas (rojo es peor que amarillo, y amarillo que verde).
- Si **una** respuesta del área ya da rojo, el área es rojo aunque falte otra respuesta del área.
- Si no hay rojo y falta una respuesta del área, el área es **«no se puede evaluar»** (en el PDF, «revisar»). Un dato
  que falta no es cero ni verde. Deudas: si no te deben nada (`nada`), la antigüedad no hace falta.

## El veredicto general
- El color general es el del **área más urgente**: la de peor color. Si hay empate, manda este orden: caja, deudas,
  ventas, lo que te queda de cada venta, operación. Si todas las áreas evaluadas son verde, no hay área urgente.
- Hay veredicto si hay **3 o más áreas con color**, o si **alguna área es rojo**. Si no, es «no se puede evaluar»: sin
  semáforo general, sin oferta y el primer paso es conseguir los datos que faltan (el script lo escribe).

## Qué quiere decir cada color
- **Verde:** con lo que contaste, esa área está sana.
- **Amarillo:** se puede, pero hay algo que vigilar.
- **Rojo:** es la primera área que conviene atender.

```json
{
  "areas": {"ventas": "Ventas", "margen": "Lo que te queda de cada venta", "caja": "Caja", "deudas": "Deudas", "operacion": "Operación"},
  "orden_urgencia": ["caja", "deudas", "ventas", "margen", "operacion"],
  "minimo_areas": 3,
  "datos": {
    "ventas_vs_anio": "cómo vienen tus ventas frente al año pasado", "margen": "cuánto te queda de cada venta",
    "caja": "para cuántos días te alcanza tu caja", "me_deben_monto": "cuánto te deben",
    "me_deben_antiguedad": "desde cuándo te deben lo más viejo", "debo": "cuánto debes en total",
    "faltantes": "si se te acaban productos", "sin_mi": "si tu negocio funciona cuando no estás"},
  "cifras": {
    "ventas_vs_anio": {"unidad": "%", "cortes": [["<=", 0, "igual_o_mas"], ["<=", 10, "baja_hasta_10"]], "resto": "baja_mas_10"},
    "margen": {"unidad": "%", "cortes": [["<", 10, "menos_10"], ["<", 20, "de_10_a_20"]], "resto": "20_o_mas"},
    "caja": {"unidad": "días", "cortes": [["<", 15, "menos_15"], ["<", 30, "de_15_a_29"]], "resto": "30_o_mas"},
    "me_deben_monto": {"unidad": "%", "cortes": [["<", 10, "nada"], ["<=", 30, "de_10_a_30"]], "resto": "mas_30"},
    "me_deben_antiguedad": {"unidad": "días", "cortes": [["<=", 30, "hasta_30"], ["<=", 60, "de_31_a_60"]], "resto": "mas_60"},
    "debo": {"unidad": "%", "cortes": [["<", 25, "menos_25"], ["<=", 75, "de_25_a_75"]], "resto": "mas_75"}},
  "preguntas": {
    "ventas_vs_anio": {"q": "cómo van tus ventas de este mes frente al mismo mes del año pasado", "area": "ventas",
      "como": "compara lo que vendiste este mes con lo que vendiste en el mismo mes del año pasado, en tus registros.",
      "derivar": {"tipo": "cambio_pct", "num": "ventas_mes_bs", "den": "ventas_mes_anio_bs",
                  "cortes": [[">=", 0, "igual_o_mas"], [">=", -10, "baja_hasta_10"]], "resto": "baja_mas_10"},
      "opciones": {
      "igual_o_mas": ["Subieron o quedaron igual que el año pasado", "verde"],
      "baja_hasta_10": ["Bajaron hasta 10 % frente al año pasado", "amarillo"],
      "baja_mas_10": ["Bajaron más de 10 % frente al año pasado", "rojo"]}},
    "margen": {"q": "cuánto te queda de cada venta después de pagar lo que te costó el producto", "area": "margen",
      "como": "toma tus tres productos que más vendes y anota, de cada uno, a cuánto lo vendes y cuánto te costó.",
      "derivar": {"tipo": "margen_productos", "productos": 3,
                  "cortes": [["<", 10, "menos_10"], ["<", 20, "de_10_a_20"]], "resto": "20_o_mas"}, "opciones": {
      "menos_10": ["Te queda menos de 10 % de cada venta", "rojo"],
      "de_10_a_20": ["Te queda de 10 % a menos de 20 % de cada venta", "amarillo"],
      "20_o_mas": ["Te queda 20 % o más de cada venta", "verde"]}},
    "caja": {"q": "para cuántos días de gastos te alcanza la plata de tu caja y tu banco", "area": "caja",
      "como": "suma lo que tienes en caja y en el banco y compáralo con lo que gastas en un mes.",
      "derivar": {"tipo": "dias", "num": "caja_bs", "den": "gastos_mes_bs",
                  "cortes": [["<", 15, "menos_15"], ["<", 30, "de_15_a_29"]], "resto": "30_o_mas"}, "opciones": {
      "menos_15": ["Tu caja cubre menos de 15 días de gastos", "rojo"],
      "de_15_a_29": ["Tu caja cubre de 15 a menos de 30 días de gastos", "amarillo"],
      "30_o_mas": ["Tu caja cubre 30 días de gastos o más", "verde"]}},
    "me_deben_monto": {"q": "cuánto te deben tus clientes frente a un mes de ventas", "area": "deudas",
      "como": "anota quiénes te deben y cuánto, y suma lo que vendes en un mes.",
      "derivar": {"tipo": "razon_pct", "num": "me_deben_bs", "den": "ventas_mes_bs",
                  "cortes": [["<", 10, "nada"], ["<=", 30, "de_10_a_30"]], "resto": "mas_30"}, "opciones": {
      "nada": ["Te deben menos de 10 % de un mes de ventas", "verde"],
      "de_10_a_30": ["Te deben de 10 % a 30 % de un mes de ventas", "amarillo"],
      "mas_30": ["Te deben más de 30 % de un mes de ventas", "rojo"]}},
    "me_deben_antiguedad": {"q": "desde cuándo te deben lo más viejo", "area": "deudas", "solo_si_no": ["me_deben_monto", "nada"],
      "como": "mira en tus registros desde qué fecha te deben lo más viejo.", "opciones": {
      "hasta_30": ["La deuda más antigua de tus clientes tiene hasta 30 días", "verde"],
      "de_31_a_60": ["La deuda más antigua de tus clientes tiene de 31 a 60 días", "amarillo"],
      "mas_60": ["La deuda más antigua de tus clientes tiene más de 60 días", "rojo"]}},
    "debo": {"q": "cuánto debes en total frente a un mes de ventas", "area": "deudas",
      "como": "suma lo que debes a proveedores, bancos o personas y compáralo con lo que vendes en un mes.",
      "derivar": {"tipo": "razon_pct", "num": "debo_bs", "den": "ventas_mes_bs",
                  "cortes": [["<", 25, "menos_25"], ["<=", 75, "de_25_a_75"]], "resto": "mas_75"}, "opciones": {
      "menos_25": ["Debes menos de 25 % de un mes de ventas", "verde"],
      "de_25_a_75": ["Debes de 25 % a 75 % de un mes de ventas", "amarillo"],
      "mas_75": ["Debes más de 75 % de un mes de ventas", "rojo"]}},
    "faltantes": {"q": "si se te acaban productos o insumos", "area": "operacion",
      "como": "esta semana anota cada producto o insumo que se te acabe.", "opciones": {
      "casi_nunca": ["Casi nunca se te acaban productos", "verde"],
      "a_veces": ["A veces se te acaban productos", "amarillo"],
      "seguido": ["Seguido se te acaban productos", "rojo"]}},
    "sin_mi": {"q": "si tu negocio sigue funcionando cuando no estás", "area": "operacion",
      "como": "anota cuántas veces te llaman esta semana por cosas del negocio cuando no estás.", "opciones": {
      "si": ["Tu negocio funciona bien sin ti", "verde"],
      "mas_o_menos": ["Tu negocio funciona más o menos sin ti", "amarillo"],
      "no": ["Tu negocio se frena cuando no estás", "rojo"]}}
  }
}
```

## Lo que escribe el script (plantillas)

**Todo el texto del PDF lo escribe el script**, desde estas plantillas; la IA no escribe ninguna frase. Solo llena campos
estructurados (`perfil`, `dijo`, `montos`, `respuestas`, `negocio`). Sin script (ChatGPT sin código), tú escribes el
texto con estas mismas frases, tal cual y sin agregar nada.

- **Resumen (sección 1):** «Gracias por contarme de tu <rubro> en <ciudad>.» (sin rubro, o con un rubro que el dueño no confirmó al leérselo de vuelta: «de tu negocio»; sin ciudad: sin
  «en…»; sin ninguno: «Gracias por contarme cómo va tu negocio.») y, si hay `quien`: «Me contaste que <quién> te ayuda en
  el negocio.» (con «tu equipo»: «Me contaste que tu equipo te ayuda en el negocio.»).
- **Nota de cada área:** la etiqueta de su opción peor (con dos preguntas en el peor color, las dos) y, si el dueño dio su
  cifra, «Dijiste: unos 8 días» («cerca de 4 %» con aproximado en %). Con montos: «Con tus montos: …» (con «cerca de» en cada monto aproximado y en cada cifra que sale de él). Sin dato:
  «Falta: <dato>». Cifra que no se pudo leer: «No pude leer la cifra que diste de <dato>». Monto ambiguo:
  «No estoy seguro de cómo leer «<monto>» en <dato>. Dime la cifra completa, con todas sus cifras y sin separadores» (nunca se propone una cifra).
- **Veredicto (sección 3):** «<Área>: <etiquetas de la opción peor, con minúscula inicial, unidas con «y»>.» Si hay otras
  áreas en amarillo o rojo: «También hay algo que atender en <áreas>.» Si hay áreas en revisar: «Quedó en revisar <áreas>:
  aún no me diste ese dato.» Con todo en verde: «Ninguna de las áreas que revisamos necesita atención ahora.»
- **Cierre:** «Para pasar a amarillo en <Área>, falta <cambio de cada pregunta en rojo>[ y que me des <dato>].» (en
  amarillo: «Para pasar a verde…») y una cola propia del área. Todo en verde: el cierre de `cierre_verde`.
- **Lo que te queda de cada venta con precio y costo:** una frase por producto («Producto 1: lo vendes a Bs 100, te costó Bs 70 y te queda 30 % de cada venta») y, con dos o más, «En promedio, te queda X % de cada venta». El color sale del **promedio simple** de los productos que dio, con los límites de siempre (10 % y 20 %) y cuentas exactas.
  Por qué el promedio: pedimos los tres productos que más vende, y con ellos el promedio dice cómo le va a la mayoría de lo que vende; el peor producto solo, con una oferta o un producto de arrastre, pintaría rojo un negocio que está bien. Costo: un solo producto que pierde plata puede quedar tapado por los otros dos; por eso el PDF muestra cada producto con sus números, nombra el que no deja ganancia y, si el costo es mayor que el precio, se le pide confirmar sin dejar el margen en verde.
  Con un costo mayor que el precio, ese producto **cuenta como sin ganancia**: el margen queda en amarillo como mínimo (nunca verde ni «revisar» a secas), el PDF dice «En tu producto N lo que te costó sale mayor que lo que cobras. Confírmame los dos montos» y el primer paso es mirar ese producto. Si solo hay productos así, la etiqueta es «Hay un producto que te cuesta más de lo que cobras». Con precio 0, en revisar, y el PDF dice «Dijiste 0 en… y con 0 no puedo calcular…» (se leyó bien: no se dice que no se pudo leer).
- **Un producto bajo no se tapa con el promedio.** Con dos o más productos, si alguno deja menos de 10 % de cada venta y el promedio no es rojo, el área sale **amarillo** (nunca verde) y el PDF nombra el producto: «Mira el producto 1: te deja 0 % de cada venta». La etiqueta pasa a hablar del promedio («En promedio, te queda 20 % o más de cada venta»), el cierre pide «que ninguno de tus productos te deje menos de 10 % de cada venta» y el primer paso es mirar ese producto. Con el promedio en rojo no cambia nada (ya se atiende primero), y con un solo producto el promedio es el producto. Verde solo si el promedio y cada producto están bien.
  **Los productos que faltan por completar o confirmar no tapan a los que ya se saben:** si un producto calculable deja menos de 10 % o hay uno con el costo mayor que el precio, el color sale con lo que sí se sabe (promedio de los productos calculables, y amarillo como mínimo), el producto se nombra y lo que falta («Falta: lo que te costó tu producto 3») se dice aparte, sin dejar el área en «revisar». Un producto al que solo le falta el precio o el costo, sin ningún otro sin ganancia, **no** cuenta como sin ganancia: el área sigue en «revisar» (un dato que falta no es ganancia ni pérdida).
- **Recargo sobre el costo:** si `base` es `costo`, «Tu recargo de {r} sobre el costo equivale a unos {m} de cada venta» (con r/(100 + r), exacto). Sin «margen» ni críticas al cuaderno o al Excel: se habla de lo que le queda de cada venta.
- **No aplica:** «Tu negocio no compra productos para vender, así que esta pregunta no aplica: queda en revisar y no es un error tuyo.»
- **Montos:** el monto sale como lo dijo el dueño (con sus centavos si los dijo: «Bs 12,50»), nunca redondeado a bolivianos enteros. Si dijo «unos 12 mil», se escribe «Aproximado, lo que dijiste» y **toda cifra que sale de ese monto lleva «cerca de» delante**: el monto («cerca de Bs 12.000»), el porcentaje o los días de la cuenta («cerca de 75 %», «cerca de 15 días») y, en lo que te queda de cada venta, el precio, el costo, lo que te queda de ese producto, el promedio y el producto que se nombra. El monto exacto y lo que no depende del aproximado salen sin «cerca de» («cerca de Bs 7.500 sobre Bs 10.000 de ventas de un mes: cerca de 75 %»). Una cuenta que sale de montos exactos no es aproximada aunque la IA la marque en `aproximadas`: no lleva «cerca de» ni «aproximado».
- **Cifras cerca de un límite:** el porcentaje o los días llevan los decimales que hagan falta para que lo impreso no contradiga el color (9,996 % es verde y se imprime «9,996 %», no «10 %»).
- **Ventas que no bajaron:** si la cifra dicha dice que subieron, «Tus ventas no bajaron: subieron N %»; si quedaron igual, «Tus ventas se mantuvieron». La cifra dicha manda sobre la opción marcada.
- **Textos de otros archivos que se copian tal cual:** el diagnóstico siguiente de `references/siguientes.md` y la oferta de `references/ofertas.md`.
- **Primer paso:** el de la pregunta peor del área más urgente. Con todo en verde, un hábito. Si ya es cliente, el de
  `paso_cliente` de esa misma pregunta.
- **Sin veredicto:** la sección 4 se llama «Tus primeros pasos»; dice «Aún no me diste estos datos; con ellos te doy el
  veredicto:» y un renglón por área con la columna «como» de la tabla, y cierra «Cuando los tengas, vuelve a hacer el chequeo.»

```json
{
  "titulos": {"verde": "Todo en verde en lo que revisamos", "amarillo": "Hay áreas que vigilar", "amarillo_uno": "Hay un área que vigilar", "rojo": "Hay un área para atender primero"},
  "secciones": {"decision": "1. Tu negocio", "numeros": "2. Tu semáforo por área", "primer_paso_sin_veredicto": "4. Tus primeros pasos"},
  "leyenda": "Verde: con lo que me contaste, esa área se ve sana. Amarillo: se puede, con algo que vigilar. Rojo: conviene atenderla pronto. Revisar: falta un dato necesario. Los límites son una guía general, no una norma.",
  "sin_veredicto": {
    "titulo": "Faltan datos para darte el veredicto",
    "texto": "Con lo que me contaste todavía no alcanza para darte un semáforo general. Abajo está cómo conseguir cada dato.",
    "encabezado": "Aún no me diste estos datos; con ellos te doy el veredicto:",
    "encabezado_no_aplica": "Esto no aplica a tu negocio, no tienes que responderlo:",
    "cierre": "Cuando los tengas, vuelve a hacer el chequeo."},
  "revisar": {
    "falta_una": "Quedó en revisar {areas}: aún no me diste ese dato.",
    "falta_varias": "Quedaron en revisar {areas}: aún no me diste esos datos.",
    "cifra": "En {areas} necesito que me confirmes la cifra: la que diste no se pudo leer o es ambigua.",
    "cero": "En {areas} necesito que me confirmes la cifra: dijiste 0 y con 0 no puedo hacer la cuenta.",
    "no_aplica": "En {areas} no hay un dato que pedirte: tu negocio no compra productos para vender, así que esa parte queda en revisar."},
  "cuentas": {
    "razon_pct": "{num} sobre {den} de ventas de un mes: {valor}",
    "dias": "{num} entre caja y banco, con gastos de {den} al mes: {valor}",
    "cambio_pct": "{num} contra {den} del año pasado: {valor}"},
  "frases": {
    "area_urgente": "Tu área más urgente: {area}.",
    "area_urgente_nota": "Área más urgente. ",
    "falta_como": "escribe en bolivianos {dato}.",
    "ambiguo_como": "dime la cifra completa de {dato}.",
    "ambiguo_msg": "No estoy seguro de cómo leer «{crudo}» en {dato}. Dime la cifra completa, con todas sus cifras y sin separadores",
    "ilegible_como": "escribe en bolivianos, con números, {dato}.",
    "ilegible_msg": "No pude leer la cifra que diste de {dato}",
    "cifra_ilegible_como": "dime con números {dato}.",
    "cifra_ilegible_msg": "No pude leer la cifra que diste en «{dato}»",
    "noaplica_como": "esta pregunta no aplica a tu negocio; si más adelante compras productos para vender, anota a cuánto vendes y cuánto te cuestan tus tres productos que más vendes.",
    "noaplica_msg": "Tu negocio no compra productos para vender, así que esta pregunta no aplica: queda en revisar y no es un error tuyo",
    "cero_como": "confirma {nombre}: con 0 no puedo calcular {dato}.",
    "cero_msg": "Dijiste 0 en {nombre}, y con 0 no puedo calcular {dato}. Si no es 0, confírmame la cifra",
    "base_como": "dime si ese porcentaje es sobre lo que te costó el producto o sobre lo que cobras, o anota a cuánto vendes y cuánto te cuesta cada uno de tus tres productos que más vendes.",
    "base_msg": "Dijiste {r}, pero no quedó claro si es sobre lo que te costó el producto o sobre lo que cobras, y de eso depende lo que te queda de cada venta",
    "invertido_como": "confirma a cuánto vendes y cuánto te costó tu producto {n}, o anota esos montos de nuevo.",
    "invertido_msg": "En tu producto {n} lo que te costó sale mayor que lo que cobras. Confírmame los dos montos"},
  "margen": {
    "pregunta": "¿Ese {r} % es sobre lo que te costó el producto o sobre lo que cobras?",
    "producto": "Producto {i}: lo vendes a {precio}, te costó {costo} y te queda {pct} de cada venta",
    "promedio": "En promedio, te queda {pct} de cada venta",
    "en_promedio": "En promedio, {etiqueta}",
    "bajo": "Mira el producto {i}: te deja {pct} de cada venta",
    "mejora_producto": "que ninguno de tus productos te deje menos de 10 % de cada venta",
    "cuales_uno": "tu producto {n}",
    "cuales_varios": "tus productos {n}",
    "paso_producto": "Esta semana, revisa {cuales}: de cada Bs 10 que vendes, cuántos te quedan después de pagar lo que te costó.",
    "paso_producto_cliente": "Esta semana, mira en tus reportes de tuGerente lo que vendes y lo que pagas por {cuales}, para ver cuánto te queda de cada venta.",
    "recargo": "Tu recargo de {r} sobre el costo equivale a unos {m} de cada venta",
    "recargo_aprox": "Tu recargo de {r} sobre el costo equivale a cerca de {m} de cada venta",
    "etiqueta_sin_ganancia": "Hay un producto que te cuesta más de lo que cobras"},
  "ventas_dijo": {"dijiste": "Dijiste: {cifra}", "bajaron": "Dijiste: bajaron {cifra}", "subieron": "Tus ventas no bajaron: subieron {n} %", "igual": "Tus ventas se mantuvieron"},
  "mejora": {
    "ventas_vs_anio": {"rojo": "que tus ventas bajen no más de 10 % frente al año pasado", "amarillo": "que tus ventas igualen o superen las del año pasado"},
    "margen": {"rojo": "que te quede 10 % o más de cada venta", "amarillo": "que te quede 20 % o más de cada venta"},
    "caja": {"rojo": "que tu caja cubra 15 días de gastos o más", "amarillo": "que tu caja cubra 30 días de gastos o más"},
    "me_deben_monto": {"rojo": "que te deban 30 % o menos de un mes de ventas", "amarillo": "que te deban menos de 10 % de un mes de ventas"},
    "me_deben_antiguedad": {"rojo": "que la deuda más antigua de tus clientes tenga hasta 60 días", "amarillo": "que la deuda más antigua de tus clientes tenga hasta 30 días"},
    "debo": {"rojo": "que debas 75 % o menos de un mes de ventas", "amarillo": "que debas menos de 25 % de un mes de ventas"},
    "faltantes": {"rojo": "que se te acaben productos solo a veces", "amarillo": "que casi nunca se te acaben productos"},
    "sin_mi": {"rojo": "que tu negocio funcione más o menos sin ti", "amarillo": "que tu negocio funcione bien sin ti"}
  },
  "paso": {
    "ventas_vs_anio": "Esta semana, mira en tus registros qué productos o clientes vendieron menos que el año pasado, para saber dónde se fue la venta.",
    "margen": "Esta semana, toma tus tres productos que más vendes y fíjate, de cada Bs 10 que vendes, cuántos te quedan después de pagar el producto.",
    "caja": "Esta semana, anota tus pagos del mes y separa los que pueden esperar, para que tu caja cubra más días.",
    "me_deben_monto": "Esta semana, anota quiénes te deben y cuánto, y llama primero a quien te debe más.",
    "me_deben_antiguedad": "Esta semana, llama a quien te debe desde hace más tiempo y acuerda con esa persona una fecha de pago.",
    "debo": "Esta semana, anota a quién le debes, cuánto y para cuándo, y ordena los pagos por fecha.",
    "faltantes": "Esta semana, anota cada producto o insumo que se te acabe, para ver cuáles se repiten.",
    "sin_mi": "Esta semana, anota cada vez que te llaman por cosas del negocio cuando no estás, para ver qué se puede dejar resuelto."
  },
  "paso_cliente": {
    "ventas_vs_anio": "Esta semana, mira en tus reportes de tuGerente tus ventas por período, para ver dónde bajaron.",
    "margen": "Esta semana, mira en tus reportes de tuGerente lo que vendes y compáralo con lo que pagas por tus tres productos que más vendes, para ver cuánto te queda de cada venta.",
    "caja": "Esta semana, mira en tu cierre de caja por turno y en tus gastos de tuGerente, para ver qué entra y qué sale.",
    "me_deben_monto": "Esta semana, mira tus cuentas por cobrar en tuGerente y empieza por quien te debe más.",
    "me_deben_antiguedad": "Esta semana, mira tus cuentas por cobrar en tuGerente y empieza por las más viejas.",
    "debo": "Esta semana, mira tus cuentas por pagar en tuGerente y ordénalas por fecha.",
    "faltantes": "Esta semana, mira en el inventario de tuGerente el stock de cada almacén y anota los productos que llegan a cero.",
    "sin_mi": "Esta semana, mira en tus reportes de tuGerente y en el cierre de caja por turno qué pasa cuando no estás."
  },
  "paso_verde": "Esta semana, elige un día fijo para mirar lo que vendiste y lo que gastaste, y anótalo en tus registros.",
  "paso_verde_cliente": "Esta semana, mira en tus reportes de tuGerente tus ventas y tus gastos, y elige un día fijo para repetirlo.",
  "cierre_verde": "Repite este chequeo cuando cambie algo importante en tu negocio, y seguirás con una base firme para crecer.",
  "colas": {
    "caja": "Con eso tendrías más aire para decidir.",
    "deudas": "Con eso tendrías tus deudas bajo control.",
    "ventas": "Con eso tendrías una base más firme para planear.",
    "margen": "Con eso cada venta te dejaría más para reinvertir.",
    "operacion_faltantes": "Con eso perderías menos ventas por no tener el producto.",
    "operacion_sin_mi": "Con eso podrías ausentarte con más tranquilidad.",
    "operacion_ambas": "Con eso perderías menos ventas y podrías ausentarte con más tranquilidad."
  }
}
```
