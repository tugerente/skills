# Las siete preguntas, las cuentas y el color

El color no lo elige la IA: sale de las cifras que da el dueño y de la tabla de abajo. Con código, lo hace
`scripts/armar_pdf.py` (corre `--calcular` antes de dar el resultado). Sin código (ChatGPT sin Python), aplica la misma
tabla y las mismas cuentas a mano. Los límites son una guía general, no una norma.

## Cómo se pregunta
Cada pregunta se hace **con sus opciones a la vista**, tal como están abajo. El dueño responde de una de estas formas, y
tú nunca divides, sumas ni estimas:

1. **Da su cifra** (cuántas unidades, a cuánto, cuánto le cuesta, cuánto de adelanto, cuántos días). Guarda cada monto
   **entre comillas, tal como lo dijo** (`"1.500"`, `"12,50"`) en `texto`, y la cifra sin separadores en `numero`
   (`{"numero": 1500, "texto": "1.500"}`); lo que el dueño dijo con punto o coma se pasa entre comillas, como lo dijo. El
   script lee el texto, lo compara con la cifra y, si no coinciden, se detiene y se repregunta; el punto separa miles y la coma decimales.
2. **Elige una opción** o la dice en palabras. Pones el código de la opción que la contiene. Equivalencias: la mitad es
   50 %, un cuarto 25 %, un tercio cerca de 33 %.
3. **Responde vago** («no sé, unos 20 días, quizás»): repregunta **una** vez con las opciones a la vista. Si sigue siendo
   una aproximación, úsala y anota su clave en `aproximadas` (el PDF dice «aproximado, lo que dijiste»). Si sigue en «no
   sé», esa pregunta queda sin dato (revisar). No empujes una tercera vez.

## Las preguntas y sus opciones

| # | Cómo se pregunta (clave) | Qué se guarda | Opción (código): etiqueta → color |
|---|---|---|---|
| 1 | ¿Qué te piden y cuántas unidades? (`cantidad`) | `montos.cantidad` (unidades, un número entero). El rubro va en `perfil`; no se guarda el nombre del producto | |
| 2 | ¿A qué precio por unidad te ofrecen pagar, o a cuánto lo cotizaste? (`precio_unidad_bs`) | `montos.precio_unidad_bs` (Bs por unidad) | |
| 3a | ¿Cuánto te cuesta cada unidad, a como la repones hoy? (`costo_unidad_bs`) | `montos.costo_unidad_bs` (Bs por unidad) | |
| 3b | ¿Ese costo depende del dólar? (`dolar`; si sube, `dijo` con `dolar_sube`) | `respuestas.dolar` | `no_depende`: No, no depende del dólar. `depende`: Sí, y podría subir cerca de ___ % antes de entregar (la cifra va en `dijo`). `depende_no_se`: Sí, pero no sé cuánto podría subir. Ninguna tiene color: entra a la cuenta de lo que te deja el pedido |
| 4 | Si aceptas, ¿alcanzas a cumplir sin descuidar a tus clientes de siempre? (`capacidad`) | `respuestas.capacidad` | `sobra`: Sí, me sobra capacidad → verde. `justo`: Sí, pero justo → amarillo. `no_alcanza`: No: solo descuidando a mis clientes de siempre, o no me alcanza → rojo |
| 5 | El plazo que te piden, ¿lo cumples? (`plazo`) | `respuestas.plazo` | `sobra`: Sí, con tiempo de sobra → verde. `justo`: Sí, pero justo → amarillo. `no_llego`: No llego → rojo |
| 6a | ¿Te pagan un adelanto? (`adelanto`; montos: `adelanto_bs`; o `dijo` con el %) | `respuestas.adelanto` | `mitad_o_mas`: La mitad del pedido o más → verde. `poco`: Menos de la mitad (más de 0 %) → amarillo. `ninguno`: Nada de adelanto → amarillo |
| 6b | ¿Cuántos días después de entregar te pagan el saldo? (`credito`; la cifra va en `dijo`; si el adelanto es todo el pedido, no hay saldo y no se pregunta) | `respuestas.credito` | `hasta_7`: Hasta 7 días (contra entrega cuenta aquí) → verde. `de_8_a_30`: De 8 a 30 días → amarillo. `mas_30`: Más de 30 días → rojo |
| 7 | ¿Qué no incluye el precio y tendrías que pagar tú (transporte, empaque, instalación u otros)? (`extras`; monto: `extras_bs`) | `respuestas.extras` | `nada`: El precio incluye todo. `hay`: Hay costos que pagaría yo (el total en Bs va en `montos.extras_bs`). `no_se`: No sé cuánto. Ninguna tiene color: entra a la cuenta de lo que te deja el pedido |

Son 7 preguntas y 4 cosas que revisar: **Lo que te deja el pedido** (preguntas 1, 2, 3 y 7), **Tu capacidad** (4),
**El plazo de entrega** (5) y **Cuándo y cómo te pagan** (6a y 6b).

## Las cuentas (las hace el script; sin código, a mano)
- Lo que cobras = cantidad × precio por unidad.
- Costo por unidad con el dólar = costo por unidad × (1 + subida del dólar ÷ 100). Sin subida, es el costo por unidad.
- Lo que te cuesta = cantidad × costo por unidad con el dólar + lo que el precio no incluye (`extras_bs`).
- Lo que te queda = lo que cobras − lo que te cuesta. **De cada venta te queda** = lo que te queda ÷ lo que cobras × 100.
- Precio mínimo para que te quede 15 % = (lo que te cuesta ÷ cantidad) ÷ 0,85, subido al siguiente centavo. Precio
  donde no ganas ni pierdes = lo que te cuesta ÷ cantidad, subido al siguiente centavo.
- Hasta cuánto puede subir tu costo (solo si tu costo depende del dólar) = ((lo que cobras − lo que el precio no
  incluye) ÷ (cantidad × costo por unidad) − 1) × 100.
- Adelanto de 50 % = la mitad de lo que cobras.
- Si da el adelanto en Bs: adelanto en % = adelanto en Bs ÷ lo que cobras × 100.

## El color de cada cosa
- **Lo que te deja el pedido** (según «de cada venta te queda»): 15 % o más → verde; más de 0 % y menos de 15 % →
  amarillo; 0 % o menos (pierdes) → rojo. Si falta el costo por el dólar o lo que no incluye el precio, el color se
  decide con lo que sí se sabe **solo si ya es rojo** (lo que falta solo puede bajar lo que te queda); si no, queda en
  «revisar».
- **Tu capacidad** y **El plazo de entrega**: el de la opción que eligió.
- **Cuándo y cómo te pagan** es **el peor** de sus dos preguntas (adelanto y saldo). Un rojo basta aunque falte la otra.
- Si **una** cosa da rojo, el veredicto es rojo aunque falten otras. Sin rojo, una cosa que falta deja el veredicto en
  «no se puede evaluar»: un dato que falta no es cero ni verde.

## El veredicto
- **Hay veredicto** si las 4 cosas tienen color, o si alguna es rojo. Si no, es «no se puede evaluar»: sin semáforo, sin
  oferta, y lo primero es conseguir los datos que faltan (el script lo escribe).
- El color general es **el peor** de las cuatro. La cosa más urgente es la de peor color; con empate manda este orden:
  lo que te deja el pedido, cuándo y cómo te pagan, tu capacidad, el plazo de entrega. Con todo en verde no hay cosa urgente.
- **Verde:** acepta el pedido. **Amarillo:** acéptalo, con las condiciones de la sección 4. **Rojo:** no lo aceptes como
  está: así como está planteado, tus cifras dicen que no, y la sección 4 dice qué tendría que cambiar.

```json
{
  "areas": {"margen": "Lo que te deja el pedido", "capacidad": "Tu capacidad", "plazo": "El plazo de entrega", "pago": "Cuándo y cómo te pagan"},
  "orden_urgencia": ["margen", "pago", "capacidad", "plazo"],
  "minimo_areas": 4,
  "verde_desde_pct": 15,
  "adelanto_pedido_pct": 50,
  "cortes_margen": [["<=", 0, "rojo"], ["<", 15, "amarillo"]],
  "resto_margen": "verde",
  "entradas": {
    "cantidad": {"modo": "entero", "dato": "cuántas unidades te piden", "como": "cuenta cuántas unidades te piden."},
    "precio_unidad_bs": {"modo": "unitario", "dato": "a cuánto te pagarían cada unidad", "como": "pregunta a tu cliente cuánto te pagaría por cada unidad."},
    "costo_unidad_bs": {"modo": "unitario", "dato": "cuánto te cuesta cada unidad", "como": "suma lo que te cuesta producir o comprar cada unidad, a como la repones hoy."},
    "extras_bs": {"modo": "monto", "dato": "lo que el precio no incluye y pagarías tú", "como": "pregunta cuánto te costarían el transporte, el empaque y lo demás que el precio no incluye."},
    "adelanto_bs": {"modo": "monto", "dato": "el adelanto", "como": "pregunta a tu cliente si te pagará un adelanto y de cuánto."}
  },
  "cifras": {
    "adelanto": {"unidad": "%", "max": 100, "cortes": [["<=", 0, "ninguno"], ["<", 50, "poco"]], "resto": "mitad_o_mas"},
    "credito": {"unidad": "días", "max": 3650, "cortes": [["<=", 7, "hasta_7"], ["<=", 30, "de_8_a_30"]], "resto": "mas_30"},
    "dolar_sube": {"unidad": "%", "max": 1000}
  },
  "codigos": {
    "dolar": ["no_depende", "depende", "depende_no_se"],
    "extras": ["nada", "hay", "no_se"]
  },
  "datos": {
    "margen": "lo que te deja el pedido", "dolar": "si tu costo depende del dólar", "dolar_sube": "cuánto podría subir tu costo por el dólar",
    "extras": "lo que el precio no incluye", "capacidad": "si alcanzas a cumplir sin descuidar a tus clientes de siempre",
    "plazo": "si llegas al plazo que te piden", "adelanto": "si te pagan un adelanto", "credito": "cuántos días después de entregar te pagan el saldo"
  },
  "preguntas": {
    "capacidad": {"q": "si alcanzas a cumplir el pedido sin descuidar a tus clientes de siempre", "area": "capacidad",
      "como": "revisa cuánto produces o entregas en un mes normal y cuánto ocupan tus clientes de siempre.",
      "opciones": {
      "sobra": ["Te sobra capacidad para cumplir el pedido", "verde"],
      "justo": ["Alcanzas a cumplir el pedido, pero justo", "amarillo"],
      "no_alcanza": ["No alcanzas a cumplir sin descuidar a tus clientes de siempre", "rojo"]}},
    "plazo": {"q": "si llegas al plazo de entrega que te piden", "area": "plazo",
      "como": "cuenta los días que necesitas para entregar y compáralos con la fecha que te piden.",
      "opciones": {
      "sobra": ["Llegas al plazo con tiempo de sobra", "verde"],
      "justo": ["Llegas al plazo, pero justo", "amarillo"],
      "no_llego": ["No llegas al plazo que te piden", "rojo"]}},
    "adelanto": {"q": "si te pagan un adelanto", "area": "pago",
      "como": "pregunta a tu cliente si te pagará un adelanto y de cuánto.",
      "opciones": {
      "mitad_o_mas": ["Te dan la mitad del pedido o más como adelanto", "verde"],
      "poco": ["Te dan menos de la mitad del pedido como adelanto", "amarillo"],
      "ninguno": ["No te dan adelanto", "amarillo"]}},
    "credito": {"q": "cuántos días después de entregar te pagan el saldo", "area": "pago",
      "como": "pregunta a tu cliente cuántos días después de entregar te pagaría el saldo.",
      "opciones": {
      "hasta_7": ["Cobras el saldo hasta 7 días después de entregar", "verde"],
      "de_8_a_30": ["Cobras el saldo de 8 a 30 días después de entregar", "amarillo"],
      "mas_30": ["Cobras el saldo más de 30 días después de entregar", "rojo"]}}
  },
  "margen_opciones": {
    "verde": "El pedido te deja 15 % o más de cada venta",
    "amarillo": "El pedido te deja menos de 15 % de cada venta",
    "rojo": "Con este precio y estos costos, el pedido no te deja ganancia"
  }
}
```

## Lo que escribe el script (plantillas)

**Todo el texto del PDF lo escribe el script**, desde estas plantillas; la IA no escribe ninguna frase. Solo llena campos
estructurados (`perfil`, `dijo`, `montos`, `respuestas`, `negocio`). Sin script (ChatGPT sin código), tú escribes el
texto con estas mismas frases, tal cual y sin agregar nada.

- **Resumen (sección 1):** «Gracias por contarme del pedido de tu negocio de <rubro> en <ciudad>.» (sin rubro: «de tu negocio»; sin
  ciudad: sin «en…»; sin ninguno: «Gracias por contarme de este pedido.»), si hay `quien`: «Me contaste que <quién> te ayuda
  en el negocio.» y, con cantidad y precio: «El pedido es de <cantidad> unidades a Bs <precio> cada una: Bs <total> en total.»
- **Nota de cada cosa:** la etiqueta de su opción peor (con dos preguntas en el peor color, las dos) y, si el dueño dio su
  cifra, «Dijiste: unos 20 días» («cerca de 30 %» con aproximado en %). Sin dato: «Falta: <dato>». Cifra que no se pudo leer:
  «No pude leer con números <dato>». Monto ambiguo: «No me quedó claro <dato>: dime la cifra completa». Lo que falta va en
  una sola frase: «Falta: <dato>, <dato> y <dato>».
- **Veredicto (sección 3):** el título según el color y «<Cosa>: <etiquetas de la opción peor, con minúscula inicial,
  unidas con «y»>.» Si hay otras cosas en amarillo o rojo: «También hay algo que atender en <cosas>.» Si hay cosas en
  revisar: «Quedó en revisar <cosas>: aún no me diste ese dato.»
- **Qué pedir a cambio (sección 4):** la cabecera y una línea por condición, de las plantillas de abajo, en el orden:
  lo que te deja el pedido, el dólar, el adelanto, el saldo, la capacidad, el plazo y lo que no incluye el precio.
- **Lo que dijiste no cuadra:** si el adelanto es todo el pedido (100 %) y el dueño dio además días de saldo, o si el adelanto
  es mayor que el total del pedido, esa cosa queda en **revisar** (nunca verde ni rojo por un saldo que quizá no existe), con la frase
  de la lista y «En <cosa> lo que dijiste no cuadra: revísalo y dímelo de nuevo.»; sin los días de saldo no se evalúa el saldo. Un adelanto
  «casi todo» (cifra aproximada) no es el pedido entero: el saldo se sigue preguntando.
- **Si el adelanto cubre lo que te cuesta:** compara el adelanto con «lo que te cuesta» (con la subida del dólar y lo que el precio no
  incluye). Si lo cubre con seguridad (aun con la opción más baja que eligió), las frases dicen que cobras más tarde lo que falta, nunca
  que «financias tú» ni que «pondrías menos plata tuya». Solo si con seguridad no lo cubre (ninguno, o un adelanto en cifra menor que el
  costo) dicen que tu plata queda puesta más tiempo. Si no se sabe (el costo falta o es aproximado, o solo dijo «menos de la mitad»),
  la frase solo dice que tardas más en cobrar.
- **El dólar sin adelanto:** «compra el material el mismo día en que cobres el adelanto» solo sale si hay adelanto; sin adelanto (o sin
  saber si lo hay) dice «deja por escrito con tu cliente qué pasa con el precio si el dólar sube antes de entregar».
- **Cifra que no se pudo leer en una cosa:** al final del veredicto, «En <cosas> necesito que me confirmes la cifra: la que
  diste no se pudo leer o es ambigua.»
- **Notas de la sección 2:** «De cada venta te queda <%>» (con ganancia) o «Pierdes <%> de lo que cobras» (sin ganancia);
  «Si tu costo sube más que eso por el dólar, dejas de ganar con el pedido» junto a «Hasta cuánto puede subir tu costo».
  Un porcentaje a menos de 0,1 de un límite sin llegar a él lleva dos decimales cortados (14,96 %), y algo mayor que cero
  nunca se escribe «0 %».
- **Cierre:** «Para pasar a amarillo en <Cosa>, falta que <cambio de cada pregunta en rojo>.» (en amarillo: «Para pasar a
  verde…») y una cola propia. Si esa cosa tiene un dato que falta o no se pudo leer, el cambio lo dice también: «…, y que me digas
  <dato>» («que me confirmes <dato>» si la cifra no se leyó). Todo en verde: el `cierre_verde`.
- **Cliente de tuGerente:** la línea `linea_cliente` sale solo con verde o amarillo; en rojo no (no se le dice «no lo aceptes» y
  «registra la venta» a la vez). Si el adelanto es todo el pedido, sale `linea_cliente_sin_saldo`.
- **Lo que no incluye el precio:** «ya contamos Bs <extras> en tu cuenta» solo sale si la cuenta se pudo hacer; si no, la línea termina en
  «quién paga lo que no incluye.»
- **Sin veredicto:** la sección 4 se llama «Tus primeros pasos»; dice «Aún no me diste estos datos; con ellos te doy el
  veredicto:» y un renglón por cosa con la columna «como», y cierra «Cuando los tengas, vuelve a hacer este diagnóstico.»

```json
{
  "titulos": {"verde": "Acepta el pedido", "amarillo": "Acepta el pedido, con condiciones", "rojo": "No aceptes el pedido como está"},
  "mejora": {
    "margen": {"rojo": "el pedido te deje plata (más de 0 % de cada venta)", "amarillo": "te quede 15 % o más de cada venta del pedido"},
    "capacidad": {"rojo": "puedas cumplirlo sin descuidar a tus clientes de siempre", "amarillo": "te sobre capacidad para cumplirlo"},
    "plazo": {"rojo": "llegues al plazo que te piden", "amarillo": "llegues al plazo con tiempo de sobra"},
    "adelanto": {"amarillo": "te den la mitad del pedido o más como adelanto"},
    "credito": {"rojo": "cobres el saldo hasta 30 días después de entregar", "amarillo": "cobres el saldo hasta 7 días después de entregar"}
  },
  "colas": {
    "margen": {"rojo": "Con eso el pedido ya te dejaría algo.", "amarillo": "Con eso, lo que te deja el pedido queda en verde."},
    "pago": {
      "no_cubre": "Con eso pondrías menos plata tuya, o por menos tiempo.",
      "cubre": "Con eso cobrarías más pronto lo que te deben.",
      "incierto": "Con eso cobrarías más pronto lo que te deben."
    },
    "capacidad": "Con eso entregarías sin poner en riesgo lo de siempre.",
    "plazo": "Con eso entregarías con tranquilidad."
  },
  "cabecera": "Antes de decir que sí, acuerda esto con tu cliente:",
  "condicion": {
    "margen_rojo": "Con este precio no ganas plata en el pedido. Con Bs {precio_eq} por unidad no ganas ni pierdes: pide más que eso. Con Bs {precio_min} te quedaría 15 % o más de cada venta.",
    "margen_rojo_sin_cuenta": "Con este precio y estos costos no ganas plata en el pedido. No lo aceptes así: pide un precio más alto por unidad.",
    "margen_amarillo": "Sube el precio a al menos Bs {precio_min} por unidad: con ese precio te quedaría 15 % o más de cada venta.",
    "dolar": "Como tu costo depende del dólar, compra el material el mismo día en que cobres el adelanto, para que una subida no te tome por sorpresa.",
    "dolar_sin_adelanto": "Como tu costo depende del dólar, deja por escrito con tu cliente qué pasa con el precio si el dólar sube antes de entregar.",
    "adelanto": "Un adelanto de al menos 50 % del pedido, que son Bs {adelanto_50}, antes de empezar.",
    "adelanto_sin_cuenta": "Un adelanto de al menos 50 % del pedido antes de empezar.",
    "credito_amarillo": "Que el saldo se pague hasta 7 días después de entregar.",
    "credito_rojo_no_cubre": "Que el saldo se pague hasta 30 días después de entregar, y mejor hasta 7: con más plazo, tu plata queda puesta en el pedido por más tiempo.",
    "credito_rojo_cubre": "Que el saldo se pague hasta 30 días después de entregar, y mejor hasta 7: con más plazo, tardas más en cobrar lo que falta, aunque el adelanto ya cubre lo que te cuesta.",
    "credito_rojo_incierto": "Que el saldo se pague hasta 30 días después de entregar, y mejor hasta 7: con más plazo, tardas más en cobrar.",
    "capacidad_amarillo": "Que la entrega sea en partes, para no descuidar a tus clientes de siempre.",
    "capacidad_rojo": "Completo, el pedido te haría descuidar a tus clientes de siempre: pide más tiempo o entrega en partes.",
    "plazo_amarillo": "Unos días más de plazo, para tener aire si algo se complica.",
    "plazo_rojo": "No te comprometas a una fecha que no puedes cumplir: pide una fecha más lejana.",
    "extras": "Deja por escrito qué incluye el precio y quién paga lo que no incluye: ya contamos Bs {extras} en tu cuenta.",
    "extras_sin_cuenta": "Deja por escrito qué incluye el precio y quién paga lo que no incluye."
  },
  "paso_verde": "No hace falta pedir nada más. Antes de empezar, confirma por escrito con tu cliente el precio, el plazo y cuándo y cómo te pagan.",
  "linea_cliente": "Registra la venta del pedido en tuGerente y mira en tus cuentas por cobrar quién te debe el saldo.",
  "linea_cliente_sin_saldo": "Registra la venta del pedido en tuGerente.",
  "frases": {
    "resumen": "Gracias por contarme del pedido de tu negocio de {rubro} en {ciudad}.",
    "resumen_sin_rubro": "Gracias por contarme del pedido de tu negocio en {ciudad}.",
    "resumen_sin_ciudad": "Gracias por contarme del pedido de tu negocio de {rubro}.",
    "resumen_vacio": "Gracias por contarme de este pedido.",
    "quien": "Me contaste que {quien} te ayuda en el negocio.",
    "pedido_de": "El pedido es de {cantidad} a {precio} cada una: {total} en total.",
    "verde_todo": "Con lo que me contaste, las cuatro cosas que revisamos están en verde: lo que te deja el pedido, tu capacidad, el plazo y cuándo y cómo te pagan.",
    "con_cifras": "Con tus cifras: {cuenta}",
    "dijiste": "Dijiste: {cifra}",
    "aproximado": "Aproximado, lo que dijiste",
    "no_calcula": "Todavía no se puede calcular",
    "atender": "También hay algo que atender en {cosas}.",
    "revisar_uno": "Quedó en revisar {cosas}: aún no me diste ese dato.",
    "revisar_varios": "Quedaron en revisar {cosas}: aún no me diste esos datos.",
    "confirmar_cifra": "En {cosas} necesito que me confirmes la cifra: la que diste no se pudo leer o es ambigua.",
    "falta": "Falta: {datos}",
    "no_leer": "No pude leer con números {dato}",
    "no_claro": "No me quedó claro {dato}: dime la cifra completa",
    "adelanto_mayor": "El adelanto que diste es mayor que el total del pedido: revisa la cifra",
    "adelanto_saldo": "Dijiste que el adelanto es todo el pedido y también que cobras un saldo después de entregar: las dos cosas no pueden ser ciertas",
    "dato_adelanto_saldo": "si el adelanto es todo el pedido o si queda un saldo por cobrar",
    "como_adelanto_saldo": "confirma con tu cliente si el adelanto cubre todo el pedido o si queda un saldo, y en cuántos días lo pagaría.",
    "confirmar_no_cuadra": "En {cosas} lo que dijiste no cuadra: revísalo y dímelo de nuevo.",
    "menos_001": "menos de 0,01 %",
    "escribe_numeros": "escribe con números {dato}.",
    "dime_completa": "dime la cifra completa de {dato}.",
    "falta_adelanto_cuenta": "Falta: el precio y la cantidad para calcular el adelanto",
    "como_adelanto_cuenta": "dime cuántas unidades y a qué precio, para calcular el adelanto.",
    "como_dolar_sube": "pregunta a tu proveedor cuánto podría subir su precio por el dólar antes de la entrega.",
    "como_dolar": "pregunta a tu proveedor si su precio depende del dólar y cuánto podría subir antes de la entrega.",
    "como_extras_hay": "pregunta cuánto te costarían el transporte, el empaque y lo demás que el precio no incluye.",
    "sin_datos": "Aún no me diste estos datos; con ellos te doy el veredicto:",
    "sin_datos_cierre": "Cuando los tengas, vuelve a hacer este diagnóstico.",
    "cuanto_cobras": "Falta: cuántas unidades y a qué precio",
    "cero": "Con 0 no se puede calcular {dato}",
    "cero_como": "dime {dato}, con una cifra mayor que 0.",
    "confirmar_cero": "En {cosas} dijiste 0: con 0 no se puede calcular; confirma la cifra.",
    "cierre_dato": "que me digas {datos}",
    "cierre_confirma": "que me confirmes {datos}",
    "menos_bs": "menos de Bs 0,01"
  },
  "cierre_verde": "Si algo del pedido cambia (el precio, el plazo o el pago), vuelve a hacer este diagnóstico antes de aceptar el cambio."
}
```
