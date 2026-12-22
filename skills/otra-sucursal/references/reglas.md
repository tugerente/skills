# Las siete preguntas, las cuatro señales y el color

El color de cada señal no lo elige la IA: sale de las cifras que da el dueño y de los límites de abajo. Con código lo
hace `scripts/armar_pdf.py` (corre `--calcular` antes de escribir el resumen). Sin código (ChatGPT sin Python), aplica
las mismas cuentas a mano. Es el mismo cálculo del semáforo de la segunda sucursal que tuGerente publica en su blog.

## Cómo se pregunta
Las preguntas se hacen de a una, con la frase de la tabla. El dueño da **cifras** (montos en bolivianos, porcentajes,
un número de meses) o responde **Sí o No**. Tú nunca sumas, divides ni estimas:

1. **Cifra del dueño:** va tal cual en `cifras` (`pregunta`, `numero` sin separadores, `texto` como lo dijo —también en % y meses: «ocho por ciento», «4 de 6»—, `unidad`, `aproximado`). Si dice «unos» o «cerca de»,
   `aproximado` es true. En Bolivia el punto separa miles y la coma decimales: «18.000» es 18000 y «12,50» es 12,5, y eso no se repregunta. Si el `texto` no coincide con `numero`, el script se detiene. También se entienden «18 mil», «dieciocho mil», «dos mil quinientos», «mil», «2 millones» y «un millón», con o sin «Bs» o «bolivianos»; «unos», «como» o «más o menos» junto a la cifra la hacen aproximada y no se repregunta. Solo es ambiguo y queda en «revisar» lo que de verdad puede ser otra cosa: «12.50», «1.5», «0,500», «12,500», «12 50», «12bs50», «12. 500», «1,5 mil», «18 mil y algo». No se leen las cifras con más de 2 decimales, ni ventas o costos fijos menores a Bs 1, ni «lo que te queda de cada venta» menor a 0,01 %: quedan en «revisar».
2. **Sí o No:** va el código en `respuestas`.
3. **Respuesta vaga** («no sé, quizás»): repregunta **una** vez. Si sigue siendo una aproximación, úsala con
   `aproximado: true`. Si sigue en «no sé», ese dato queda sin poner (revisar). No empujes una tercera vez.
4. **Una cuenta que el dueño no dio** (por ejemplo, cuánto suman sus gastos de apertura) no se hace: cada partida se
   pregunta por separado y el script suma. «Nada» o «ninguno» en una partida es un 0 que el dueño dijo.

## Las preguntas y sus datos

| # | Cómo se pregunta | Datos que van al JSON |
|---|---|---|
| 1 | ¿Cuánto vende al mes tu sucursal actual, en promedio de los últimos 6 meses? Y de cada Bs 100 que vendes, ¿cuántos te quedan después de pagar lo que te costó el producto? (si la nueva vendiera lo mismo que la actual) | `ventas_mes_bs` (Bs), `margen_pct` (%) |
| 2 | De los últimos 6 meses, ¿en cuántos tu sucursal actual tuvo utilidad, después de pagarle un sueldo a quien la dirige? (de 0 a 6) | `meses_utilidad` (meses) |
| 3 | ¿Cuáles de estos 8 procesos funcionan sin ti? (Sí o No cada uno; ver lista abajo) | `proc_cierre`, `proc_pedidos`, `proc_precios`, `proc_conteo`, `proc_apertura`, `proc_reporte`, `proc_persona`, `proc_ausencia` (`si` o `no`) |
| 4 | ¿Cuánto costaría abrir la nueva, en cada partida (adecuación del local, equipos y muebles, inventario inicial, garantía de alquiler, licencias y apertura, otros)? ¿Cuáles de esas partidas te las cotizan en dólares? ¿Cuánto serían sus costos fijos al mes (alquiler, personal, servicios)? | `inv_adecuacion`, `inv_equipos`, `inv_inventario`, `inv_garantia`, `inv_licencias`, `inv_otros`, `fijos_mes_bs` (Bs); `usd_adecuacion`, `usd_equipos`, `usd_inventario`, `usd_garantia`, `usd_licencias`, `usd_otros` (`si` o `no`) |
| 5 | ¿Cuánta plata tienes libre hoy para invertir, después de apartar 2 meses de costos de tu sucursal actual? Si no la sabes, dame lo que tienes en caja y banco y lo que cuesta al mes tu sucursal actual. ¿Pedirías un crédito? | `caja_libre_bs` (Bs) o `caja_total_bs` y `costos_actual_mes_bs` (Bs); `credito` (`si`, `no`, `no_sabe`) |
| 6 | Si la nueva no te diera ganancia al inicio, ¿cuántos meses aguantarías? | `aguanta`: `menos_3`, `de_3_a_5`, `6_o_mas` |
| 7 | Hoy, ¿cuánta diferencia hay entre lo que dice tu registro de inventario y lo que cuentas en el local, en porcentaje del valor contado? ¿Contaste físicamente en los últimos 30 días? | `dif_inventario_pct` (%); `conteo_30` (`si` o `no`) |

**Los 8 procesos de la pregunta 3** (cada uno, Sí o No): tu equipo cierra la caja por turno y otra persona la revisa;
los pedidos a proveedores y la recepción de mercadería se registran; los precios y descuentos tienen permisos por rol
(la caja no cambia precios); el conteo de inventario semanal lo hace alguien que no es el encargado de la bodega; la
apertura y el cierre del local siguen un protocolo escrito; un reporte semanal de ventas y gastos te llega sin que lo
pidas; hay una persona de confianza lista para dirigir la nueva sucursal; pasaste 10 días hábiles seguidos fuera y las
ventas no bajaron más de 10 %.

## Las cuentas (el script las hace; sin código, a mano)
- **Inversión total** = la suma de las 6 partidas.
- **Caja necesaria** = inversión total + 6 meses de costos fijos de la nueva.
- **Cobertura** = caja libre entre caja necesaria.
- **Caja libre**: la que dio el dueño; si dio caja y banco más el costo mensual de la actual, caja libre = caja y banco
  menos 2 meses de ese costo (si sale negativa, 0).
- **Venta mínima al mes de la nueva** (punto de equilibrio) = costos fijos al mes entre lo que le queda de cada venta
  (en decimal: 30 % es 0,30). **Venta mínima por día** = esa cifra entre 30 días, redondeada hacia arriba.
- **Peso de la nueva** = venta mínima al mes entre lo que vende al mes la sucursal actual.
- **Primer año** (supuesto de este diagnóstico, el del Excel del blog): las ventas de la nueva son 40 % de las de la actual en los
  meses 1 a 3, 55 % en los 4 a 6, 65 % en los 7 a 9 y 75 % en los 10 a 12. Cada mes: ventas de la nueva por lo que le queda
  de cada venta, menos los costos fijos. El acumulado empieza en menos la inversión total.
- **Meses para recuperar**: si el acumulado del mes 12 es 0 o más, los meses que tardó en llegar a 0 o más. Si no, y el
  resultado del mes 12 es 0 o menos, «no se recupera con estos supuestos». Si no, 12 más lo que falta entre el resultado
  del mes 12, redondeado hacia arriba.
- **Escenario flojo** (supuesto del Excel): las ventas de la nueva al 50 % de lo previsto. La caja libre debe cubrir lo
  más hondo que llega el acumulado.
- **Dólar** (cuenta de ejemplo, no un pronóstico): lo cotizado en dólares por 10 %.

## El color de cada señal (límites copiados del Excel del blog)

| Señal | Verde | Amarillo | Rojo |
|---|---|---|---|
| Caja | cobertura de 100 % o más | de 80 % a menos de 100 % | menos de 80 % |
| Utilidad de la actual | tuvo utilidad en los 6 meses y la venta mínima de la nueva es 60 % o menos de lo que vende la actual | lo demás | tuvo utilidad en 3 meses o menos, o la venta mínima de la nueva pasa de 80 % de lo que vende la actual |
| Procesos sin ti | 7 u 8 de 8 | 5 o 6 | 4 o menos |
| Inventario | diferencia de 2 % o menos y conteo en los últimos 30 días | diferencia de más de 2 % hasta 5 %, con conteo | diferencia de más de 5 %, o sin conteo en los últimos 30 días |

- **Un rojo basta**, aunque falte otra respuesta de esa señal o de otra (por ejemplo, 4 procesos en No ya es rojo).
- Sin rojo, si falta algo de una señal, esa señal queda en **«no se puede evaluar»** (en el PDF, «revisar»). Un dato que
  falta no es cero ni verde.

## El veredicto general (el mismo orden del Excel del blog)
- Hay veredicto si **alguna señal es roja**, o si **las 4 señales tienen color**. Si no, es «no se puede evaluar»: sin
  semáforo, sin oferta, y el primer paso es conseguir los datos.
- **Rojo:** alguna señal en rojo. «No abras todavía».
- **Amarillo, caja primero:** sin rojos y la caja en amarillo. «Aún no: completa la caja antes».
- **Verde:** las 4 en verde. «Puedes abrir».
- **Verde con riesgo de «replantea la apertura»:** si las 4 están en verde pero la inversión no se recupera o tarda más de 48 meses, el color general baja a **amarillo**: el título dice «Las cuatro señales están en verde, pero hay un riesgo importante: replantea la apertura» y el primer paso es mirar si hay un local más barato o más chico. Un verde nunca va con «replantea la apertura».
  
  
- **Amarillo con plan:** la caja en verde y 3 señales en verde. «Abre con un plan de 60 días para lo pendiente»: el plan es avanzar en esa señal en esos 60 días, con el primer paso de la sección 4, y repetir este diagnóstico al terminar. Si la señal pendiente es la utilidad por los meses, el plan es cuidar que la actual tenga utilidad cada mes (60 días no alcanzan para cambiar 6 meses). Si además la inversión no se recupera o tarda más de 48 meses, no hay plan de 60 días: el título es «Hay una señal pendiente y un riesgo importante: replantea la apertura antes de abrir» y se pide repetir el diagnóstico al ajustar la inversión o los costos fijos.
- **Amarillo, varias:** la caja en verde y dos o más señales en amarillo. «Aún no: hay dos o más señales en amarillo».
- La señal más urgente es la de peor color; con empate manda este orden: caja, utilidad de la actual, procesos, inventario.

```json
{
  "senales": {"caja": "Caja", "margen": "Utilidad de la actual", "procesos": "Procesos sin ti", "inventario": "Inventario"},
  "orden_urgencia": ["caja", "margen", "procesos", "inventario"],
  "supuestos": {"meses_fijos": 6, "meses_apartados": 2, "meses_revisados": 6, "rampa": [40, 55, 65, 75], "flojo_pct": 50,
                "alza_dolar_pct": 10, "dias_mes": 30, "procesos_total": 8, "dias_conteo": 30, "plan_dias": 60,
                "recuperar_largo": 36, "recuperar_replantear": 48, "recuperar_tope": 120},
  "cortes": {"caja_rojo_pct": 80, "caja_amarillo_pct": 100,
             "margen_rojo_meses": 3, "margen_rojo_peso_pct": 80, "margen_verde_meses": 6, "margen_verde_peso_pct": 60,
             "procesos_rojo": 4, "procesos_verde": 7,
             "inventario_rojo_pct": 5, "inventario_verde_pct": 2},
  "cifras": {
    "ventas_mes_bs": {"unidad": "Bs", "min": 0, "min_excl": true, "piso": 1, "dato": "cuánto vende al mes tu sucursal actual",
      "como": "suma lo que vendió cada mes en los últimos 6 meses y divídelo entre 6, o anota el promedio que ya conoces."},
    "margen_pct": {"unidad": "%", "min": 0, "min_excl": true, "piso": 0.01, "max": 100, "dato": "cuánto te queda de cada venta",
      "como": "toma tus productos que más vendes y fíjate, de cada Bs 100 que vendes, cuántos te quedan después de pagar el producto."},
    "meses_utilidad": {"unidad": "meses", "min": 0, "max": 6, "entero": true, "dato": "en cuántos de los últimos 6 meses tuvo utilidad tu sucursal actual",
      "como": "mira mes por mes si, después de pagar todo y un sueldo a quien dirige la sucursal, quedó algo."},
    "inv_adecuacion": {"unidad": "Bs", "min": 0, "dato": "cuánto costaría adecuar el local", "como": "pide una cotización de la adecuación del local."},
    "inv_equipos": {"unidad": "Bs", "min": 0, "dato": "cuánto costarían los equipos y muebles", "como": "pide cotización de los equipos y muebles."},
    "inv_inventario": {"unidad": "Bs", "min": 0, "dato": "cuánto costaría el inventario inicial", "como": "calcula cuánta mercadería necesitas para abrir y a cuánto la compras."},
    "inv_garantia": {"unidad": "Bs", "min": 0, "dato": "cuánto sería la garantía de alquiler", "como": "pregunta al dueño del local cuánto pide de garantía."},
    "inv_licencias": {"unidad": "Bs", "min": 0, "dato": "cuánto costarían las licencias y la apertura", "como": "pregunta cuánto cuestan las licencias y trámites de apertura."},
    "inv_otros": {"unidad": "Bs", "min": 0, "dato": "cuánto serían otros gastos de apertura (si no hay, anota 0)", "como": "anota otros gastos de apertura, y si no hay, anota 0."},
    "fijos_mes_bs": {"unidad": "Bs", "min": 0, "min_excl": true, "piso": 1, "dato": "cuánto serían los costos fijos al mes de la nueva",
      "como": "suma el alquiler, el personal y los servicios que pagarías cada mes en la nueva."},
    "caja_libre_bs": {"unidad": "Bs", "min": 0, "dato": "cuánta plata tienes libre para invertir",
      "como": "suma lo que tienes en caja y en el banco y resta 2 meses de costos de tu sucursal actual, o anota esos dos montos."},
    "caja_total_bs": {"unidad": "Bs", "min": 0, "dato": "cuánto tienes en caja y en el banco", "como": "suma lo que tienes en caja y en el banco."},
    "costos_actual_mes_bs": {"unidad": "Bs", "min": 0, "dato": "cuánto cuesta al mes tu sucursal actual", "como": "suma lo que pagas cada mes para que tu sucursal actual funcione."},
    "dif_inventario_pct": {"unidad": "%", "min": 0, "max": 100, "dato": "cuánta diferencia hay entre tu registro de inventario y tu conteo",
      "como": "cuenta lo que hay en el local, compáralo con lo que dice tu registro y fíjate qué porcentaje del valor contado es la diferencia."}
  },
  "nombres_monto": {"ventas_mes_bs": "lo que vende al mes tu sucursal actual", "inv_adecuacion": "el costo de adecuar el local",
    "inv_equipos": "el costo de los equipos y muebles", "inv_inventario": "el costo del inventario inicial",
    "inv_garantia": "la garantía de alquiler", "inv_licencias": "el costo de las licencias y la apertura",
    "inv_otros": "otros gastos de apertura", "fijos_mes_bs": "los costos fijos al mes de la nueva",
    "caja_libre_bs": "la plata que tienes libre", "caja_total_bs": "lo que tienes en caja y en el banco",
    "costos_actual_mes_bs": "lo que cuesta al mes tu sucursal actual", "margen_pct": "lo que te queda de cada venta",
    "meses_utilidad": "los meses con utilidad", "dif_inventario_pct": "la diferencia de inventario"},
  "partidas": {"inv_adecuacion": "usd_adecuacion", "inv_equipos": "usd_equipos", "inv_inventario": "usd_inventario",
               "inv_garantia": "usd_garantia", "inv_licencias": "usd_licencias", "inv_otros": "usd_otros"},
  "procesos": {
    "proc_cierre": "tu equipo cierra la caja por turno y otra persona la revisa",
    "proc_pedidos": "los pedidos a proveedores y la recepción de mercadería se registran",
    "proc_precios": "los precios y descuentos tienen permisos por rol",
    "proc_conteo": "el conteo de inventario semanal lo hace alguien que no es el encargado de la bodega",
    "proc_apertura": "la apertura y el cierre del local siguen un protocolo escrito",
    "proc_reporte": "un reporte semanal de ventas y gastos te llega sin que lo pidas",
    "proc_persona": "hay una persona de confianza lista para dirigir la nueva sucursal",
    "proc_ausencia": "pasaste 10 días hábiles seguidos fuera y las ventas no bajaron más de 10 %"},
  "respuestas": {"si_no": ["si", "no"], "credito": ["si", "no", "no_sabe"], "aguanta": ["menos_3", "de_3_a_5", "6_o_mas"]}
}
```

## Lo que escribe el script (plantillas)

**Todo el texto del PDF lo escribe el script**, desde estas plantillas; la IA no escribe ninguna frase. Solo llena campos
estructurados (`perfil`, `cifras`, `respuestas`, `negocio`). Sin script (ChatGPT sin código), tú escribes el texto con
estas mismas frases, tal cual y sin agregar nada. Lo que va entre llaves lo llena la cuenta o el límite de arriba.

- **Resumen (sección 1):** «Gracias por contarme de tu negocio de <rubro> en <ciudad>.» (sin rubro confirmado: «de tu negocio en <ciudad>»; sin
  ciudad: sin «en…»; sin ninguno: «Gracias por contarme cómo va tu negocio.») y, si hay `quien`: «Me contaste que <quién> te ayuda en
  el negocio.»
- **Nota de cada señal:** las frases de `notas` de abajo, solo con lo que el dueño dio; si algo falta: una sola frase «Falta: <dato>, <dato> y <dato>.» con todo lo que falta de esa señal.
  Si alguna cifra fue aproximada: «Alguna cifra es aproximada, lo que dijiste.» Además, toda cifra impresa que sale de algo aproximado va precedida de «cerca de» (la caja libre, lo que necesita la nueva, lo que cubre, lo que debe vender, los meses para recuperar, los riesgos con dólares o con ventas flojas, los meses con utilidad y la diferencia de inventario): la cuenta de esa cifra usa un dato aproximado.
- **Veredicto (sección 3):** «Lo más urgente es <señal>, que está en <color>.» y, si hay otras señales en amarillo o rojo,
  «También hay algo que atender en <señales>.» Con señales sin dato: «Quedó en revisar <señales>: aún no me diste ese dato.»
  La nota completa de cada señal va solo en la sección 2.
- **Cierre:** «Para pasar a amarillo en <Señal>, falta <cambio>. <cola>» (en amarillo, «a verde»), con «Además, anota <dato>.» si falta un dato
  de esa señal. Con «amarillo con plan» se agrega: «Tu plan de 60 días: abre y, en ese tiempo, deja la señal pendiente en verde con el primer paso de arriba. Al terminar, repite este diagnóstico.» (si la pendiente es la utilidad por los meses: «…abre y, en ese tiempo, cuida que tu sucursal actual tenga utilidad cada mes. Al terminar, repite este diagnóstico.»; si además hay que replantear la apertura, no hay plan: «Cuando ajustes la inversión o los costos fijos, repite este diagnóstico.»)
- **Sin veredicto:** la sección 4 se llama «Tus primeros pasos»; dice «Aún no me diste estos datos; con ellos te doy el
  veredicto:» (o, si hay una cifra que no se pudo leer o que dio en 0, «Para darte el veredicto necesito estos datos:») y un renglón por señal con su «como»
  (sin repetir un dato que ya salió arriba), y cierra «Cuando los tengas, vuelve a hacer el diagnóstico.»

```json
{
  "titulos": {"rojo": "No abras todavía", "amarillo_caja": "Aún no: completa la caja antes",
              "amarillo_plan": "Abre con un plan de {plan_dias} días para lo pendiente",
              "amarillo_varias": "Aún no: hay dos o más señales en amarillo", "verde": "Puedes abrir",
              "verde_replantear": "Las cuatro señales están en verde, pero hay un riesgo importante: replantea la apertura antes de abrir",
              "amarillo_plan_replantear": "Hay una señal pendiente y un riesgo importante: replantea la apertura antes de abrir"},
  "notas": {
    "caja_libre": "Tu caja libre es {libre}.",
    "caja_libre_derivada": "Con tus montos: {total} en caja y en el banco, menos {meses_apartados} meses de lo que cuesta tu sucursal actual, a {costos} al mes, te dejan {libre} libres.",
    "caja_libre_derivada_falta": "Con tus montos: {total} en caja y en el banco, menos {meses_apartados} meses de lo que cuesta tu sucursal actual, a {costos} al mes, te faltan {falta}.",
    "caja_nec": "La nueva necesita {nec} para abrir y sostener {meses_fijos} meses.",
    "caja_nec_parcial": "Con lo que me diste, la nueva necesita al menos {nec}.",
    "caja_cob": "Tu caja libre cubre {cob} de eso.",
    "caja_cob_parcial": "Con lo que me diste, tu caja libre cubriría como mucho {cob} de eso.",
    "margen_meses": "Tuviste utilidad en {meses} de los últimos {meses_revisados} meses.",
    "margen_rojo_por_nueva": "Está en rojo por la nueva, no por tu sucursal actual: necesita vender más de {margen_rojo_peso_pct} % de lo que vendes hoy.",
    "margen_pe": "La nueva necesita vender {pe} al mes para no perder: {peso} de lo que vende tu sucursal actual.",
    "procesos": "{si} de {procesos_total} procesos funcionan sin ti.",
    "procesos_si_uno": "1 de {procesos_total} procesos funciona sin ti.",
    "procesos_parcial": "{no} de {procesos_total} procesos no funcionan sin ti.",
    "procesos_parcial_uno": "1 de {procesos_total} procesos no funciona sin ti.",
    "inventario_dif": "La diferencia entre tu registro y tu conteo es de {dif}.",
    "inventario_conteo_si": "Contaste en los últimos {dias_conteo} días.",
    "inventario_conteo_no": "No contaste en los últimos {dias_conteo} días.",
    "aprox": "Alguna cifra es aproximada, lo que dijiste."
  },
  "filas": {
    "nec": "Dinero que necesita la nueva",
    "nec_nota": "Inversión de {inv} más {meses_fijos} meses de costos fijos de {fijos}.",
    "dia": "Venta mínima por día de la nueva",
    "dia_nota": "{pe} al mes (costos fijos de {fijos} entre {mb} de cada venta), entre {dias_mes} días.",
    "rec": "Meses para recuperar la inversión",
    "rec_cero": "Con una inversión de Bs 0 no hay nada que recuperar.",
    "rec_sin_veredicto": "Dato de la cuenta, no es un veredicto. ",
    "rec_valor": "{n} meses",
    "rec_valor_uno": "1 mes",
    "rec_valor_tope": "más de {recuperar_tope} meses",
    "rec_nunca": "No se recupera",
    "rec_nota": "{r1}, {r2}, {r3} y {r4} % de las ventas de tu sucursal actual por trimestre: un supuesto de este diagnóstico.",
    "rec_nota_nunca": "No llega a pagar la inversión."
  },
  "riesgos": {
    "dolar": "Riesgo: {usd} de tu inversión están en dólares; si el dólar sube {alza_dolar_pct} %, tu inversión sube {efecto}.",
    "flojo": "Riesgo: si la nueva vende al {flojo_pct} % de lo previsto, en su peor momento habrías puesto {necesidad} en total, y tu caja libre es {libre}.",
    "credito": "Riesgo: dijiste que pedirías un crédito; sus cuotas se pagan cada mes aunque la nueva no venda lo previsto.",
    "aguanta": "Riesgo: aguantarías menos meses sin ganancia que los {meses_fijos} de costos fijos que esta cuenta aparta.",
    "rec_largo": "Riesgo: recuperar la inversión toma más de {recuperar_largo} meses con estos supuestos. Antes de firmar, mira si consigues un local más barato o más chico.",
    "rec_replantear": "Riesgo: recuperar la inversión toma más de {recuperar_replantear} meses con estos supuestos. Replantea la apertura.",
    "rec_nunca": "Riesgo: con estos supuestos la nueva no se recupera. Replantea la apertura.",
    "revisar_aguanta": "Revisar: no pude leer cuántos meses aguantarías sin ganancia. Anota si serían menos de 3, de 3 a 5, o 6 o más.",
    "revisar_credito": "Revisar: no pude leer si pedirías un crédito. Anota sí o no.",
    "revisar_dolar": "Revisar: no pude leer si alguna partida de la inversión va en dólares. Anota sí o no por cada una.",
    "revisar_procesos": "Revisar: no pude leer la respuesta de {n} de los {procesos_total} procesos. Anota Sí o No para cada uno.",
    "revisar_conteo": "Revisar: no pude leer si contaste el inventario en los últimos {dias_conteo} días. Anota sí o no.",
    "revisar_caja_sobra": "Revisar: usé la caja libre que diste; la cifra de {nombre} sola no se usa. Para calcularla con tus montos necesito las dos: lo que tienes en caja y en el banco, y lo que cuesta al mes tu sucursal actual."
  },
  "mejora": {
    "caja": {"rojo": "que tu caja libre cubra {caja_rojo_pct} % o más de lo que necesita la nueva",
             "amarillo": "que tu caja libre cubra {caja_amarillo_pct} % de lo que necesita la nueva"},
    "margen_meses": {"rojo": "que tengas utilidad en {margen_rojo_mas1} meses o más de los últimos {meses_revisados}",
                     "amarillo": "que tengas utilidad en los {meses_revisados} meses"},
    "margen_peso": {"rojo": "que la venta mínima de la nueva sea {margen_rojo_peso_pct} % o menos de lo que vende tu sucursal actual",
                    "amarillo": "que la venta mínima de la nueva sea {margen_verde_peso_pct} % o menos de lo que vende tu sucursal actual"},
    "procesos": {"rojo": "que {procesos_rojo_mas1} o más de los {procesos_total} procesos funcionen sin ti",
                 "amarillo": "que {procesos_verde} o más de los {procesos_total} procesos funcionen sin ti"},
    "inventario_conteo": {"rojo": "que cuentes el inventario del local una vez en los últimos {dias_conteo} días"},
    "inventario_dif": {"rojo": "que la diferencia de inventario baje a {inventario_rojo_pct} % o menos",
                       "amarillo": "que la diferencia de inventario baje a {inventario_verde_pct} % o menos"}
  },
  "paso": {
    "caja": "Antes de firmar el alquiler, anota cuánto te falta de caja, de dónde lo vas a sacar y en cuántos meses. Con la caja en amarillo o en rojo, conviene completarla antes de abrir.",
    "margen": "Esta semana, revisa mes por mes los últimos {meses_revisados} meses de tu sucursal actual y anota en cuáles no hubo utilidad y por qué. Piensa también cómo bajar los costos fijos de la nueva (un local más chico o menos personal al inicio) o cómo mejorar lo que te queda de cada venta.",
    "margen_meses": "Esta semana, revisa mes por mes los últimos {meses_revisados} meses de tu sucursal actual y anota en cuáles no hubo utilidad y por qué.",
    "margen_meses_despues": "Después, revisa mes por mes los últimos {meses_revisados} meses de tu sucursal actual y anota en cuáles no hubo utilidad y por qué.",
    "margen_peso": "Esta semana, piensa cómo bajar los costos fijos de la nueva (un local más chico o menos personal al inicio) o cómo mejorar lo que te queda de cada venta.",
    "margen_peso_despues": "Después, piensa cómo bajar los costos fijos de la nueva (un local más chico o menos personal al inicio) o cómo mejorar lo que te queda de cada venta.",
    "procesos": "Esta semana, escribe y delega uno de los procesos que están en No, y sigue con uno por semana. Después, prueba una ausencia tuya de 10 días hábiles.",
    "inventario": "Esta semana, haz un conteo completo del local, corrige las diferencias y repítelo cada semana hasta bajar la diferencia.",
    "inventario_solo_conteo": "Esta semana, haz un conteo completo del local y compáralo con tu registro."
  },
  "paso_cliente": {
    "caja": "Antes de firmar el alquiler, mira tus gastos y tu cierre de caja en tuGerente, para ver cuánto te cuesta operar hoy.",
    "margen": "Esta semana, mira tus reportes de ventas y tus gastos en tuGerente, para ver cuánto ganas en tu sucursal actual.",
    "margen_meses": "Esta semana, mira tus reportes de ventas y tus gastos en tuGerente, para ver cuánto ganas en tu sucursal actual.",
    "margen_meses_despues": "Después, mira tus reportes de ventas y tus gastos en tuGerente, para ver cuánto ganas en tu sucursal actual.",
    "margen_peso": "Esta semana, piensa cómo bajar los costos fijos de la nueva (un local más chico o menos personal al inicio) o cómo mejorar lo que te queda de cada venta, y mira tus gastos en tuGerente para ver cuánto te cuesta operar hoy.",
    "margen_peso_despues": "Después, piensa cómo bajar los costos fijos de la nueva (un local más chico o menos personal al inicio) o cómo mejorar lo que te queda de cada venta, y mira tus gastos en tuGerente para ver cuánto te cuesta operar hoy.",
    "procesos": "Esta semana, mira en el cierre de caja por turno de tuGerente si tu equipo ya cierra sin ti, y delega los procesos que están en No.",
    "inventario": "Esta semana, compara el stock de cada almacén en tuGerente con un conteo del local y corrige las diferencias."
  },
  "paso_verde": "Antes de firmar el alquiler, vuelve a poner en este diagnóstico las cifras reales del alquiler y del personal.",
  "paso_verde_cliente": "Antes de firmar el alquiler, mira tus reportes y tus gastos en tuGerente, y vuelve a poner en este diagnóstico las cifras reales del alquiler y del personal.",
  "paso_replantear": "Antes de firmar el alquiler, mira si consigues un local más barato o más chico, o con menos costos fijos.",
  "cierre_verde": "Repite este diagnóstico cada mes hasta el día de abrir, y anota qué cambió.",
  "cierre_replantear": "Cuando ajustes la inversión o los costos fijos, repite este diagnóstico.",
  "frases_fijas": {
    "aprox_marca": "cerca de {x}",
    "leyenda": "Verde: puedes abrir. Amarillo: falta algo. Si la caja ya está bien y solo queda una señal pendiente, abre con un plan de {plan_dias} días. Rojo: no abras todavía. Es un criterio, no una norma.",
    "leyenda_replantear": "Verde: puedes abrir. Amarillo: falta algo; si además la inversión no se recupera a tiempo, replantea la apertura antes de abrir, sin plan de {plan_dias} días. Rojo: no abras todavía. Es un criterio, no una norma.",
    "resumen_base": "Gracias por contarme cómo va tu negocio.",
    "resumen_con": "Gracias por contarme de tu negocio{de_rubro}{en_ciudad}.",
    "resumen_de_rubro": " de {rubro}",
    "resumen_en_ciudad": " en {ciudad}",
    "resumen_quien": "Me contaste que {quien} te ayuda en el negocio.",
    "veredicto_urgente": "Lo más urgente es {senal}, que está en {color}.",
    "veredicto_otras": "También hay algo que atender en {senales}.",
    "veredicto_replantear_nunca": "Antes de abrir, atiende el riesgo de recuperar la inversión: con estos supuestos la nueva no se recupera.",
    "veredicto_replantear_largo": "Antes de abrir, atiende el riesgo de recuperar la inversión: toma más de {recuperar_replantear} meses.",
    "menos_de": "menos de {n}",
    "mas_de": "más de {n}",
    "veredicto_verde": "Con lo que me contaste, las cuatro señales están en verde.",
    "cierre": "Para pasar a {color} en {senal}, falta {cambios}. {cola}",
    "cierre_datos": "Además, anota {datos}.",
    "cierre_plan": "Tu plan de {plan_dias} días: abre y, en ese tiempo, deja la señal pendiente en verde con el primer paso de arriba. Al terminar, repite este diagnóstico.",
    "cierre_plan_peso": "Tu plan de {plan_dias} días: baja los costos de la nueva con el primer paso de arriba, abre con ellos y, en ese tiempo, cuida que la venta mínima de la nueva se quede en ese nivel. Al terminar, repite este diagnóstico.",
    "cierre_plan_meses": "Tu plan de {plan_dias} días: abre y, en ese tiempo, cuida que tu sucursal actual tenga utilidad cada mes. Al terminar, repite este diagnóstico.",
    "sin_veredicto_titulo": "Faltan datos para darte el veredicto",
    "sin_veredicto_texto": "Todavía no alcanza para darte un semáforo general. Abajo está qué anotar para cada dato.",
    "leyenda_sin_veredicto": "Verde: puedes abrir. Amarillo: falta algo. Rojo: no abras todavía. Sin semáforo general: faltan datos. Es un criterio, no una norma.",
    "sin_datos_intro": "Aún no me diste estos datos; con ellos te doy el veredicto:",
    "sin_datos_intro_mixto": "Para darte el veredicto necesito estos datos:",
    "cierre_sin_veredicto": "Cuando los tengas, vuelve a hacer el diagnóstico.",
    "nec_falta": "Depende de la inversión y de los costos fijos",
    "dia_falta": "Depende de los costos fijos y de lo que te queda de cada venta",
    "rec_falta": "Depende de la inversión, de las ventas y de los costos fijos",
    "falta": "Falta: {datos}.",
    "falta_conteo_dato": "si contaste el inventario en los últimos {dias_conteo} días",
    "falta_conteo_como": "anota si hiciste un conteo físico en los últimos {dias_conteo} días.",
    "falta_procesos_como": "anota Sí o No para cada uno de los {procesos_total} procesos.",
    "ambiguo_msg": "No estoy seguro de cómo leer esta cifra: {nombre}. Anota la cifra completa",
    "ambiguo_como": "anota completa esta cifra: {nombre}, con todos sus ceros.",
    "cero_msg": "Con {nombre} en 0 no se puede calcular: anota el valor real",
    "cero_como": "anota un valor mayor que 0 para {nombre}.",
    "ilegible_msg": "No pude leer esta cifra: {nombre}",
    "ilegible_como": "escribe con números {nombre}.",
    "margen_ilegible_como": "dime, de cada Bs 100 que vendes, cuántos Bs te quedan después de pagar lo que te costó el producto (un recargo sobre el costo es otra cuenta).",
    "cajas_msg": "Me diste dos cifras de caja que no coinciden: {libre} libres, y con tus montos salen {derivada}. Anota cuál es tu caja libre",
    "cajas_dato": "cuál es tu caja libre",
    "cajas_como": "anota cuál es tu caja libre: la que diste, o la que sale de tu caja y banco menos {meses_apartados} meses de lo que cuesta tu sucursal actual.",
    "revisar_uno": "Quedó en revisar {senales}: aún no me diste ese dato.",
    "revisar_varios": "Quedaron en revisar {senales}: aún no me diste esos datos.",
    "confirma_cifra": "En {senales} necesito que me confirmes la cifra: la que diste no se pudo leer, es ambigua o es 0.",
    "otros_uno": "si funciona sin ti el otro proceso",
    "otros_varios": "si funcionan sin ti los otros {n} procesos",
    "avisos_etiqueta": "Respuestas que no pude leer"
  },
  "colas": {
    "caja": "Con eso abrirías con más aire.",
    "margen": "Con eso la nueva tendría una base más firme.",
    "procesos": "Con eso podrías ausentarte con más tranquilidad.",
    "inventario": "Con eso sabrías qué tienes en cada local."
  }
}
```
