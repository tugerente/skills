# La entrega: el JSON del PDF y la versión en texto

## El JSON (lo llenas tú; el PDF y los colores los hace el script)

Guárdalo como `chequeo.json` y corre `scripts/armar_pdf.py chequeo.json chequeo.pdf`. El script pone la marca, la
fecha, los colores, la oferta del área más urgente (de `ofertas.md`), la invitación a agendar y el pie.

```json
{
  "canal": "claude",
  "ya_es_cliente": false,
  "negocio": "Ferretería El Tornillo",
  "nombre_confirmado": true,
  "perfil": {"rubro": "ferretería", "ciudad": "Santa Cruz", "quien": "tu hermana"},
  "respuestas": {
    "ventas_vs_anio": "baja_hasta_10",
    "margen": "de_10_a_20",
    "caja": null,
    "me_deben_monto": "de_10_a_30",
    "me_deben_antiguedad": "de_31_a_60",
    "debo": "menos_25",
    "faltantes": "a_veces",
    "sin_mi": "mas_o_menos"
  },
  "montos": {"ventas_mes_bs": {"numero": 36000, "texto": "36.000"}, "caja_bs": {"numero": 9000, "texto": "9.000"}, "gastos_mes_bs": {"numero": 18000, "texto": "18.000"}},
  "dijo": [{"pregunta": "ventas_vs_anio", "numero": 4, "texto": "cerca de 4 %", "unidad": "%", "aproximado": true}],
  "aproximadas": []
}
```

Reglas del JSON (todo estructurado; **no hay ningún campo de texto libre**: el script escribe el resumen, las notas, el
veredicto, el primer paso y el cierre):

- `canal`: `claude` si corres en Claude; `chatgpt` en ChatGPT; `whatsapp` si el dueño te escribe por WhatsApp (otro valor detiene el script). Lo usa el enlace para agendar (`utm_source`).
- `ya_es_cliente`: `true` o `false` (un booleano de verdad). `true` solo si el dueño dijo que ya usa tuGerente; entonces
  no sale oferta ni invitación.
- `negocio` y `nombre_confirmado`: el nombre sale en el encabezado, y el rubro en el resumen, **solo si
  `nombre_confirmado` es `true`**. Eso es `true` únicamente si le leíste de vuelta al dueño su nombre y su rubro y él dijo
  «sí» (sin nombre: le lees el rubro y la ciudad). Sin él (falta, `false` o el dueño no confirmó), el encabezado va sin
  nombre y el resumen dice «de tu negocio». `negocio` va tal cual lo escribió el dueño, o `null`. Límites de forma: 1 a 6
  palabras, hasta 60 caracteres, una sola línea, letras latinas, números y `. ' - &`. No hay lista de palabras prohibidas:
  lo confirmó él. Si la forma no pasa (7 palabras, salto de línea, una letra de otro alfabeto, un carácter de control) o
  `nombre_confirmado` no es true/false, el script se detiene.
- `perfil`: `rubro` (1 a 4 palabras, solo letras latinas; sale solo con `nombre_confirmado: true`; con mala forma el
  script se detiene), `ciudad` (de la lista de ciudades de Bolivia del script) y `quien` (tu hermana, tu hermano, tu
  esposa, tu esposo, tu socio, tu socia, tu hijo, tu hija, tu mamá, tu papá o tu equipo). La ciudad y quién que no están
  en su lista se omiten. Sin nombres propios.
- `respuestas`: una clave por pregunta con el **código** de la opción que eligió (los códigos están en `reglas.md`), o
  `null` si no lo dijo. `me_deben_antiguedad` va `null` si `me_deben_monto` es `nada`: no hace falta. Nunca pongas una
  opción que el dueño no eligió ni una cifra.
- `montos`: solo si el dueño dio montos en bolivianos; van tal cual, sin dividir (claves en `reglas.md`: `ventas_mes_bs`,
  `ventas_mes_anio_bs`, `caja_bs`, `gastos_mes_bs`, `me_deben_bs`, `debo_bs`, y para lo que te queda de cada venta `precio_1_bs`, `costo_1_bs`, `precio_2_bs`, `costo_2_bs`, `precio_3_bs`, `costo_3_bs`: el precio al que vende y lo que le costó cada uno de sus tres productos que más vende; del producto que dé, los dos). El script hace la cuenta y elige la
  opción; si pones también el código y no coincide, manda el script y `--calcular` te avisa. Cada monto es
  `{"numero": <cifra sin separadores>, "texto": "<el monto como lo dijo el dueño>"}`, y `"aproximado": true` si dijo «unos»,
  «más o menos» o «cerca de» (el PDF dice «Aproximado, lo que dijiste» y pone «cerca de» delante de ese monto y de toda cifra que el script saca de él). Los montos que el dueño dijo con
  punto o coma se pasan entre comillas, como los dijo, en `texto`, palabra por palabra: «unos 12 mil» va como «unos 12 mil»,
  no como «12 mil». El PDF muestra el monto como lo dijo (con sus centavos), nunca redondeado a bolivianos enteros. El script lee `texto` con la convención de Bolivia (el
  punto separa miles, la coma decimales: «18.000» es 18000, «12,50» es 12,5, «1.250,50» es 1250,5; eso se lee sin duda) y
  lo compara con `numero`: si falta `texto` o no coinciden (un «18.000» que el JSON leyó como 18), el script se detiene y
  vuelves a preguntar ese monto. Solo es ambiguo, y la pregunta queda en «revisar» con el PDF pidiendo la cifra completa
  (sin proponer ninguna), un punto con 1 o 2 cifras detrás («12.50», «1.5»), una coma con 3 («0,500», «12,500»), el orden
  raro de punto y coma («1,250.50»), «12 50» o «12bs50». Un monto que no se lee (palabras, negativo, «5k», enorme, NaN)
  también queda en «revisar». El `texto` puede decir «18 mil», «18mil», «dieciocho mil», «dos mil quinientos», «mil»,
  «2 millones», «un millón», con o sin «Bs», «Bs.» o «bolivianos»: «18 mil» es 18000 y no se repregunta (`{"numero": 18000,
  "texto": "18 mil"}`). «Unos 18 mil» o «veinte mil más o menos» se leen como esa cifra. Solo «18 mil y algo» y «1,5 mil» son
  ambiguos y se repregunta. `perfil.rubro` no puede traer cifras ni números en palabras («tres ferreterías»), y un campo
  que no esté en este esquema (en el JSON, en `respuestas`, en `montos` o en `perfil`), un código de opción que no existe, un
  `perfil` que no sea un objeto o unas `aproximadas` que no sean una lista de claves también detienen el script. «Mil mil» no es una cifra. Sin montos en bolivianos (solo porcentajes o días, que van en `dijo`), `montos` es `{}`.
- `dijo`: una lista; cada cifra que el dueño dijo va como `{"pregunta": <clave>, "numero": <número>, "texto": "<lo que dijo, tal cual>",
  "unidad": "%" o "días", "aproximado": true o false}` (claves con cifra: `ventas_vs_anio`, `margen`, `caja`, `me_deben_monto`,
  `me_deben_antiguedad`, `debo`). El script escribe la frase («unos 8 días», «cerca de 4 %») y elige la opción por el
  número. El `texto` sigue la misma convención que los montos (punto de miles, coma decimal; «treinta», «30 por ciento» y «unos 8 días» se leen; la unidad y «unos» o «cerca de» no cuentan): el script lo compara con `numero` y, si falta el `texto` o no coinciden, se detiene y vuelves a preguntar esa cifra. Si la unidad del `texto` no es la de la pregunta (30 % donde se mide en días, «8 días» donde se mide en %), o trae un monto («Bs 18.000», «18 mil bolivianos», «12 mil», dólares), también se detiene: un monto en bolivianos va en `montos`, no en `dijo`. Una cifra de `dijo` fuera de rango (más de 1000 %, más de 3650 días) queda en «revisar». Una cifra con texto y número vacíos no se pone en `dijo`. Frases como «crecimos 5 %», «mejoraron 5 %», «5 % menos», «no bajaron» o «se mantuvieron» no se leen: esa pregunta queda en «revisar» (sin inventar un dato); para ventas usa «subieron 5 %» o «0 %». Una ciudad o un «quién te ayuda» fuera de la lista se quita del PDF y el armado lo avisa en pantalla. **Ventas contra el año pasado:** la cifra manda sobre la opción; `numero` es cuánto bajaron (positivo); si dijo que subieron («subieron 5 %»), `numero` va negativo (-5) y el PDF dice «Tus ventas no bajaron: subieron 5 %»; si quedaron igual, 0 y «Tus ventas se mantuvieron». Un texto ambiguo («0,500», «12.50») o un número que no se lee (NaN, infinito, negativo) deja la pregunta en «revisar». Solo las que dijo con números; si respondió en palabras («un tercio»), no va en `dijo`: usa el código de la opción. **Lo que te queda de cada venta (`margen`):** la cifra lleva además `"base"`: `"costo"` (el dueño habla del recargo sobre lo que le costó: «gano 30 %»; el script lo convierte a lo que le queda de cada venta, r / (100 + r), y el PDF lo dice), `"venta"` (es sobre lo que cobra, se usa tal cual) o `"no_sabe"` (queda en «revisar»). Pregúntale una sola vez: «¿ese 30 % es sobre lo que te costó el producto o sobre lo que cobras?». Sin `base` el script se detiene; `base` en otra pregunta, también. Si el negocio no compra productos para vender, `{"pregunta": "margen", "numero": null, "texto": "no aplica", "unidad": "%", "aproximado": false}`: queda en «revisar», sin culpar. Si da precios y costos en `montos`, mandan ellos sobre cualquier porcentaje. Sin cifras, `[]`.
- `aproximadas`: las claves de `respuestas` que el dueño dio como aproximación después de repreguntar («no sé, quizás…»).
  Si no hay, `[]`.
- **No van en el JSON**: el resumen, el veredicto, el primer paso, el cierre, nombres propios ni cifras en texto: el script
  se detiene si los mandas. Este chequeo no lee archivos: un `archivo_ventas` en el JSON hace que el script se detenga.

## La versión en texto (cuando no puedes generar el PDF)

Mismo contenido, mismo orden. En ChatGPT el enlace para agendar es este, tal cual:
`https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web?utm_source=chatgpt&utm_medium=skill-texto&utm_campaign=skills-mi-negocio-sano`
(si corres en Claude sin poder generar el PDF, cambia `utm_source=chatgpt` por `utm_source=claude`, o por `utm_source=whatsapp` si el canal es WhatsApp; el `utm_medium=skill-texto` va siempre en la versión en texto).

```
¿MI NEGOCIO ESTÁ SANO?
Diagnóstico gratis de tuGerente

1. Tu negocio
<resumen, de la plantilla: «Gracias por contarme de tu <rubro> en <ciudad>.» (el rubro solo si el dueño dijo «sí» cuando se lo leíste de vuelta; si no, «de tu negocio») y, si aplica, «Me contaste que <quién> te ayuda en el negocio.»>

2. Tu semáforo por área
- <Área>: <Verde | Amarillo | Rojo | Revisar> (<lo que dijiste>)   (aquí sí van los colores: son de la tabla, no tuyos)
  (una línea por área, en este orden: Ventas, Lo que te queda de cada venta, Caja, Deudas, Operación; la más urgente
  lleva «Área más urgente.» al empezar la nota)

3. El veredicto
<VERDE | AMARILLO | ROJO | NO SE PUEDE EVALUAR>: <título según el color, de abajo>
<veredicto, de la plantilla de reglas.md>
(Verde: esa área está sana. Amarillo: se puede, con algo que vigilar. Rojo: es la primera área que conviene atender. No se puede
evaluar: falta un dato necesario. Los límites son una guía general, no una norma.)

Tu área más urgente: <área>.
<diagnóstico siguiente, de la tabla de abajo>

4. Tu primer paso
<primer paso, de la plantilla de reglas.md>
<cierre, de la plantilla de reglas.md>

5. Para llevarlo más lejos          (solo con veredicto y si no es cliente de tuGerente)
<título de la oferta del área más urgente, tal cual>
<texto de la oferta, tal cual>
Agenda una reunión corta para verlo con tu negocio: <enlace de arriba>

Un diagnóstico de tuGerente · tugerente.com
```

Títulos según el color: verde «Todo en verde en lo que revisamos», amarillo «Hay áreas que vigilar» (con una sola área en amarillo, «Hay un área que vigilar»), rojo «Hay un área
para atender primero». Con todo en verde no hay área urgente: en lugar de las dos líneas «Tu área más urgente…» va
«Con lo que me contaste, ninguna de las áreas que revisamos necesita atención ahora.» y la oferta es la de `general`.

Diagnóstico siguiente (solo con amarillo o rojo en el área más urgente): el texto es el de `references/siguientes.md`
para ese área, solo si ese diagnóstico existe hoy; si no existe, no se sugiere nada.

Sin veredicto, la sección 3 dice «NO SE PUEDE EVALUAR: Faltan datos para darte el veredicto.»; la sección 4 se llama
«4. Tus primeros pasos», empieza «Aún no me diste estos datos; con ellos te doy el veredicto:», trae un renglón por área
sin dato (de la columna `como` de `reglas.md`) y cierra «Cuando los tengas, vuelve a hacer el chequeo.»; en la sección 2
cada área sin dato dice «Falta: <dato>»; no hay sección 5. El pie va siempre.
