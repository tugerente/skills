# Las preguntas, la cuenta y los textos del PDF

Todo el texto del PDF sale de aquí, escrito por el script. La IA no escribe ninguna frase del PDF: solo llena los campos de
`entrega.md`. Si cambia una palabra, se cambia en este archivo y se vuelve a armar el PDF con el mismo JSON.

## La cuenta (una sola, en `scripts/costo_seguir_igual.py`)

Es la misma cuenta de la lámina «¿Cuánto te cuesta hoy?» de la presentación de venta de tuGerente. No se calcula a
mano ni se copia: la hace esa función, y quien conversa con el dueño en tuGerente la usa sin copiarla.

| Fila | Qué se pregunta | Cuenta |
|---|---|---|
| Lo que se pierde o vence | Lo que se pierde o vence en un mes, en Bs. Si no lo sabe: lo que vende en un mes | lo que dijo. Si no sabe, la fila queda en «revisar» y, aparte, se muestra una referencia (1,6 % de lo que vende en un mes, comercios de EE. UU., NRF 2022) que **no se suma ni decide el veredicto** |
| Ventas que no haces | Cuántas veces por semana le piden algo que no tiene; cuánto vende en promedio cada vez; qué % de ganancia le queda | veces × 4,3 × venta promedio × % de ganancia sobre la venta. Solo la ganancia |
| Horas en pasar datos | Horas por semana en cerrar caja, contar y pasar datos; cuánto gana al mes quien lo hace (si lo hace el dueño, lo que le pagaría a alguien) | horas × 4,3 × (sueldo al mes ÷ 192) |
| Costo de seguir igual | | suma exacta de las filas dichas por el dueño, con sus centavos, redondeada hacia abajo al boliviano (cada fila se imprime hacia abajo: pueden sumar 1 o 2 Bs menos) |
| Plataforma | Cuántas sucursales tiene | Bs 649 la primera + Bs 239 cada una más, al mes (tugerente.com/bo/pricing, plan mensual, leído el 2026-12-21) |

Veredicto: costo menor que el precio → «Quédate como estás». Costo igual o mayor → «Vale la pena mirar una plataforma».
Un dato que el dueño no dijo no se adivina: esa fila queda «revisar» y el costo solo cuenta lo que sí dijo. La referencia de la
merma tampoco es suya: se muestra aparte, rotulada, y no entra en el costo ni en el color. Si sin ella lo que dijo no llega al
precio, el resultado es «no se puede evaluar» y pide su merma.


## Cómo llevas hoy tu negocio (primera pregunta)

«¿Cómo llevas hoy tu negocio: en cuaderno, en Excel o en otra plataforma?» Códigos de `como_llevas`:
`cuaderno`, `excel`, `cuaderno_y_excel`, `otra_plataforma`. Solo cambia las palabras del PDF («tu cuaderno», «tu Excel»); la cuenta
es la misma. Nunca se critica: son etapas válidas del negocio.

## Las preguntas (una a la vez, en palabras simples; pide «solo el número»)

| Clave | Pregunta | Lector de `comun/cifras.py` |
|---|---|---|
| `como_llevas` | ¿Cómo llevas hoy tu negocio: en cuaderno, en Excel o en otra plataforma? | opción cerrada |
| `ventas_mes_bs` | ¿Cuánto vendes en un mes, más o menos? (solo hace falta si no sabes tu merma) | monto, Bs, al mes |
| `merma_mes_bs` | ¿Cuánto se pierde o se vence en tu negocio en un mes, en bolivianos? | monto, Bs, al mes |
| `faltantes_semana` | ¿Cuántas veces por semana te piden algo que no tienes? Dime solo el número | cantidad |
| `venta_promedio_bs` | ¿Cuánto vendes en promedio cada vez, en bolivianos? | monto, Bs |
| `ganancia` | ¿Qué porcentaje te queda de ganancia en esas ventas? Y ese porcentaje, ¿es sobre lo que te costó o sobre lo que cobras? | porcentaje + base |
| `horas_semana` | ¿Cuántas horas por semana se van en cerrar caja, contar y pasar datos? Dime solo el número | plazo en horas |
| `sueldo_encargado_mes_bs` | ¿Cuánto gana al mes quien hace ese trabajo? Si lo haces tú, ¿cuánto le pagarías a alguien por hacerlo? | monto, Bs, al mes |
| `sucursales` | ¿Cuántas sucursales tienes? | cantidad |

La unidad y el período de la propia pregunta se leen («1 sucursal», «dos sucursales», «4 horas por semana», «5 veces a la semana»): el
script los quita solo para leer y `texto` va tal cual. Si el dueño da **otro** período o moneda («4 horas al día», «200 al día»), el
script se detiene: no la conviertas tú; repregunta y escribe en `texto` lo que responda. Una respuesta vaga («no sé», «depende») se repregunta **una** vez; si sigue igual, ese dato va `null` y queda en «revisar».

## Lo que escribe el script

Los textos viven en este bloque (`PLANTILLAS`); `{…}` lo llena el script con cifras del dueño o de la cuenta, nunca la IA.

```json
{
  "titulo_skill": "¿Me queda chico cómo llevo mi negocio?",
  "secciones": {"decision": "1. Tu negocio hoy", "numeros": "2. Lo que te cuesta seguir igual",
                "veredicto": "3. Lo que dice la cuenta", "primer_paso": "4. Tu primer paso", "oferta": "5. Para llevarlo más lejos"},
  "como_llevas": {"cuaderno": "en tu cuaderno", "excel": "en tu Excel", "cuaderno_y_excel": "en tu cuaderno y en tu Excel",
                  "otra_plataforma": "con la plataforma que usas"},
  "como_llevas_sigue": {"cuaderno": "con tu cuaderno", "excel": "con tu Excel", "cuaderno_y_excel": "con tu cuaderno y tu Excel",
                        "otra_plataforma": "con lo que usas hoy"},
  "resumen": {"con_perfil": "Gracias por contarme de tu {rubro}{en_ciudad}.", "sin_perfil": "Gracias por contarme cómo va tu negocio.",
              "quien": " Nos contaste que {quien} te ayuda en el negocio.",
              "como": " Hoy llevas tu negocio {como}.",
              "regla": " Esta cuenta usa solo lo que me contaste.",
              "regla_referencia": " Esta cuenta usa solo lo que me contaste: la referencia de lo que se pierde o vence va aparte y no se suma."},
  "filas": {
    "merma": {"etiqueta": "Lo que se pierde o vence", "dicho": "Dijiste: {merma}.",
              "referencia": "No sabías cuánto es, así que esta fila no entra en la cuenta. Solo como referencia, aparte: en comercios de EE. UU. (2022) se pierde cerca del 1,6 % de lo que se vende; con tus {ventas} serían {ref}. No es una cifra tuya y no se suma.",
              "falta": "Falta: lo que se pierde o vence en un mes."},
    "ventas_que_no_haces": {"etiqueta": "Ventas que no haces", "dicho": "Solo cuenta lo que ganas, no la venta entera: {faltantes} por semana × 4,3 semanas × {venta} de venta × {ganancia} de ganancia.{base}",
                            "falta": "Falta: {lista}."},
    "horas": {"etiqueta": "Horas en pasar datos", "dicho": "{horas} por semana × 4,3 semanas × {hora} la hora, que sale de {sueldo} al mes ÷ 192 horas.",
              "falta": "Falta: {lista}."},
    "costo": {"etiqueta": "Lo que te cuesta seguir igual", "completo": "Suma de las tres filas, con sus centavos.",
              "incompleto": "Suma solo de lo que me contaste, con sus centavos; lo que falta solo la sube.",
              "incompleto_referencia": "Suma solo de lo que me contaste, con sus centavos: no suma la referencia de lo que se pierde o vence. Lo que falta solo la sube.",
              "ninguna": "Todavía no hay ninguna fila con tus cifras para sumar."},
    "precio": {"etiqueta": "Una plataforma de tuGerente", "nota": "Plan mensual con {sucursales}, desde la página de precios de tuGerente.",
               "falta": "Falta: cuántas sucursales tienes."}
  },
  "base_costo": " Dijiste {dicho} sobre el costo; sobre lo que cobras son {conv}.",
  "falta_nombres": {"merma_mes_bs": "lo que se pierde o vence en un mes", "ventas_mes_bs": "lo que vendes en un mes",
                    "faltantes_semana": "cuántas veces por semana te piden algo que no tienes", "venta_promedio_bs": "cuánto vendes en promedio cada vez",
                    "ganancia_pct": "tu porcentaje de ganancia",
                    "ganancia_base": "sobre qué es tu porcentaje de ganancia ({pct}): sobre lo que te costó o sobre lo que cobras", "horas_semana": "las horas por semana en pasar datos",
                    "sueldo_encargado_mes_bs": "cuánto gana al mes quien hace ese trabajo", "sucursales": "cuántas sucursales tienes"},
  "como_conseguirlo": {"merma_mes_bs": "Anota una semana lo que se pierde o se vence y multiplícalo por cuatro.",
                       "ventas_mes_bs": "Suma lo que vendiste el mes pasado.",
                       "faltantes_semana": "Anota una semana cada vez que te piden algo que no tienes.",
                       "venta_promedio_bs": "Mira tus últimas ventas y calcula cuánto vendes en promedio cada vez.",
                       "ganancia_pct": "Revisa cuánto le sumas a lo que te cuesta cada producto.",
                       "ganancia_base": "Revisa si ese porcentaje se lo sumas a lo que te cuesta cada producto o si es lo que te queda de lo que cobras.",
                       "horas_semana": "Cronometra una semana cuánto tiempo se va en cerrar caja, contar y pasar datos.",
                       "sueldo_encargado_mes_bs": "Piensa cuánto le pagarías a alguien por hacer ese trabajo.",
                       "sucursales": "Cuenta tus sucursales."},
  "etiqueta_mayor": {"merma": "lo que se pierde o vence", "ventas_que_no_haces": "las ventas que no haces", "horas": "las horas en pasar datos"},
  "veredicto": {
    "quedate_como_estas": {"titulo": "Quédate como estás",
        "texto": "Seguir como estás te cuesta {costo} al mes, menos que los {precio} al mes de una plataforma. Con lo que me contaste, tu forma de llevar el negocio hoy te alcanza.{aprox}"},
    "vale_la_pena_mirar": {"titulo": "Vale la pena mirar una plataforma",
        "titulo_otra_plataforma": "Vale la pena comparar con otras opciones",
        "texto": "Seguir como estás te cuesta {costo} al mes, {comparacion} los {precio} al mes de una plataforma.{pesa}{aprox}",
        "texto_incompleto": "Con lo que me contaste, y sin contar {faltan}, seguir como estás ya te cuesta {costo} al mes, {comparacion} los {precio} al mes de una plataforma.{pesa}{aprox}"},
    "cliente": {"titulo": "Lo que te cuesta cada parte de tu negocio", "chip": "Tu cuenta",
        "texto": "Con lo que me contaste, estas partes de tu negocio te cuestan {costo} al mes.{pesa}{aprox}",
        "texto_incompleto": "Con lo que me contaste, y sin contar {faltan}, estas partes de tu negocio te cuestan {costo} al mes.{pesa}{aprox}",
        "texto_sin_costo": "Con lo que me contaste, estas partes de tu negocio no te cuestan nada al mes."},
    "no_se_puede_evaluar": {"titulo": "Todavía no se puede evaluar",
        "texto": "Faltan datos para comparar lo que te cuesta seguir igual con el precio de una plataforma.",
        "texto_cliente": "Faltan datos para hacer tu cuenta."},
    "pesa_uno": " La parte que más pesa: {mayor}.", "pesa_varios": " Las partes que más pesan, por igual: {mayor}.",
    "mas_que": "más que", "igual_que": "lo mismo que",
    "aprox": " Algunas cifras son aproximadas, lo que dijiste."
  },
  "leyenda_cliente": "Es una cuenta con lo que me contaste, no una norma.",
  "leyenda": "Verde: quédate como estás, seguir igual te cuesta menos que una plataforma. Amarillo: vale la pena mirar, seguir igual te cuesta lo mismo o más. No se puede evaluar: falta un dato necesario. Es una cuenta con lo que me contaste, no una norma.",
  "primer_paso": {
    "quedate_como_estas": "Sigue {sigue}: con lo que me contaste, no necesitas cambiar nada. Repite esta cuenta cuando abras otra sucursal, cuando vendas bastante más o cuando se te vayan más horas en pasar datos.",
    "mirar": {"merma": "Anota durante una semana lo que se pierde o se vence, para confirmar tu cifra",
              "ventas_que_no_haces": "Anota durante una semana cada vez que te piden algo que no tienes, para confirmar tu cifra",
              "horas": "Cronometra durante una semana las horas que se van en cerrar caja, contar y pasar datos, para confirmar tu cifra"},
    "mirar_pesa_uno": ": es la parte que más pesa en tu cuenta.", "mirar_pesa_varios": ": es una de las partes que más pesan en tu cuenta.",
    "mirar_cliente": "Cuéntale a quien te acompaña en tuGerente cuál de estas partes pesa más en tu negocio, para ver cómo llevarla desde la plataforma.",
    "falta_dato": " Y consigue lo que falta: {lista}.",
    "sin_veredicto_encabezado": "Aún faltan estos datos; con ellos te damos el veredicto:",
    "sin_veredicto_cierre": "Cuando los tengas, vuelve a hacer esta cuenta."
  },
  "cierre": "Esta cuenta se puede repetir cuando quieras: cambia si cambian tus ventas, tus faltantes, tus horas o tus sucursales."
}
```
