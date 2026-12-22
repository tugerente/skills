# La entrega: el JSON del PDF y la versión en texto

## El JSON (lo llenas tú; el PDF, el orden de las causas y el color los hace el script)

Guárdalo como `ventas.json` y corre `scripts/armar_pdf.py ventas.json ventas.pdf`. El script pone la marca, la fecha, el
color, las causas en orden, la oferta (de `ofertas.md`), la invitación a agendar y el pie.

```json
{
  "canal": "claude",
  "ya_es_cliente": false,
  "negocio": "Ferretería El Tornillo",
  "nombre_confirmado": true,
  "perfil": {"rubro": "ferretería", "ciudad": "Santa Cruz", "quien": "tu hermana"},
  "respuestas": {
    "caida": "medio",
    "desde": "de_1_a_3",
    "alcance": "todo",
    "quien": "menos_clientes",
    "propio": ["precios"],
    "afuera": ["competencia", "economia"],
    "anio_pasado": null
  },
  "montos": {"ventas_antes_bs": {"cifra": 40000, "texto": "40.000"}, "ventas_ahora_bs": {"cifra": 32000, "texto": "32.000"}},
  "dijo": [{"pregunta": "desde", "numero": 2, "texto": "unos 2 meses", "unidad": "meses", "aproximado": true}],
  "aproximadas": []
}
```

Reglas del JSON (todo estructurado; **no hay ningún campo de texto libre**: el script escribe el resumen, las filas, el
veredicto, las causas, el primer paso y el cierre):

- `canal`: `claude` si corres en Claude; `chatgpt` en ChatGPT; `whatsapp` si lo conversa el servicio de WhatsApp (otro valor detiene el script). Lo usa el enlace para agendar.
- `ya_es_cliente`: `true` o `false` (un booleano de verdad). `true` solo si el dueño dijo que ya usa tuGerente; entonces no
  sale oferta ni invitación.
- `negocio` y `nombre_confirmado`: el nombre sale en el encabezado tal cual lo escribió el dueño, **solo si le leíste el nombre de
  vuelta y dijo «sí»** (`nombre_confirmado: true`). Si no lo dijo o no lo confirmó: `negocio: null` y `nombre_confirmado: false`. El
  script solo revisa la forma (1 a 6 palabras, una línea, letras latinas, dígitos y . & ' -); no juzga lo que dice, porque es suyo.
- `perfil`: `rubro` (uno de esta lista; si el suyo no está, léele de vuelta el rubro en 1 a 4 palabras, solo letras («¿Escribo "taller de
  bicicletas"?»), y si dice que sí pon además `rubro_confirmado: true`; un rubro fuera de la lista sin confirmar, o con texto
  libre («ferretería que bajó 30 %»), detiene el script: ferretería, panadería, restaurante, cafetería, tienda,
  tienda de abarrotes, abarrotes, minimarket, farmacia, librería, papelería, zapatería, ropa, tienda de ropa, boutique, carnicería,
  pollería, pastelería, heladería, verdulería, frutería, lavandería, peluquería, salón de belleza, repuestos, autopartes, electrónica,
  celulares, juguetería, distribuidora, distribuidora de bebidas, distribuidora de alimentos, bodega, venta de comida, comida, pensión,
  bar, licorería, bazar, mercería, óptica, veterinaria, tienda de barrio, puesto de mercado), `ciudad` (de la lista de ciudades de Bolivia del script) y `quien`
  (tu hermana, tu hermano, tu esposa, tu esposo, tu socio, tu socia, tu hijo, tu hija, tu mamá, tu papá o tu equipo). Lo que
  no está en la lista se omite (`--calcular` lo dice). El rubro nunca lleva una cifra ni un número en palabras («veinte», «doscientas», «miles de», «media docena»…): detiene el script. En el resumen, un rubro de la lista que es una sola cosa sale con su artículo («tu ferretería»); abarrotes, ropa, repuestos, autopartes, electrónica, celulares, comida y todo rubro confirmado salen «tu negocio de …». Sin nombres propios ni otros campos: uno de más detiene el script.
- `respuestas`: una clave por pregunta (`caida`, `desde`, `alcance`, `quien`, `propio`, `afuera`, `anio_pasado`) con el **código**
  de la opción que eligió (códigos en `reglas.md`), o `null` si no lo dijo. `propio` y `afuera` son **listas** de códigos
  (`["precios", "horario"]`); `["nada"]` va solo. **`["nada"]` es una respuesta («no cambié nada»); `null` es «no sé».**
  Nunca pongas una opción que el dueño no eligió ni una cifra. Otra clave, o un texto libre en vez de un
  código, detiene el script; un código con forma de código que no existe deja esa pregunta en «revisar», con aviso.
- `montos`: solo si el dueño dio montos en bolivianos de lo que vendía antes (`ventas_antes_bs`) y de lo que vende ahora
  (`ventas_ahora_bs`), del mismo período. **Cada monto lleva dos campos:** `cifra` (el número sin separadores: `18000`, `12.5`) y
  `texto` (el monto tal como lo dijo el dueño: «18.000», «12,50»). El script lee el `texto` con la convención de Bolivia (**el punto
  separa miles y la coma decimales**: «18.000» es 18000, «12,50» es 12,5, «1.250,50» es 1250,5; eso no se repregunta) y lo compara
  con la `cifra`: si falta el `texto`, o no coinciden (un «18.000» que se volvió 18), el script se detiene y debes preguntar el monto
  de nuevo. El `texto` también puede ser «18 mil», «dieciocho mil», «dos mil quinientos», «mil», «2 millones», con o sin «Bs»: se lee sin repreguntar; con
  «unos», «como», «más o menos» o «aprox.» es esa cifra, marcada «aproximada». Con un monto aproximado, el monto, el porcentaje que sale de él y «se mantuvieron» llevan «cerca de» (o «más o menos igual») en el PDF: lo escribe el script, tú no. Solo es ambiguo («18 mil y algo», «1,5 mil», dos cifras seguidas como «dos tres mil» o «veinte, treinta mil»: es un rango, no una suma), y queda en «revisar»
  pidiendo la cifra completa, un punto con 1 o 2 cifras detrás («12.50», «1.5»), una
  coma con 3 cifras («0,500», «12,500»), la mezcla de punto y coma en orden raro, «12 50» o «12bs50»; en esos casos pon `cifra: null`
  y el `texto` tal cual. El script hace la cuenta y elige la opción de `caida`; si pones también el código y no coincide, manda el
  script y `--calcular` te avisa. Los bolivianos salen con sus centavos cuando los hay. Con 0 en lo que vendía antes no hay cuenta.
  Sin montos, `{}`.
- `dijo`: una lista; cada cifra que el dueño dijo va como `{"pregunta": <clave>, "numero": <número>, "texto": <lo que dijo>, "unidad": "%" o
  "meses", "aproximado": true o false}` (claves con cifra: `caida` con «%», de 0 a 100, y `desde` con «meses», de 0 a 120; fuera de ese
  rango no se lee). El `texto` es la cifra **tal como la dijo** («30 %», «treinta por ciento», «unos 2 meses», «12,5 %»); el script lo lee con la
  misma convención de los montos (punto = miles, coma = decimales; «0,500» o «12.5» son ambiguos) y lo compara con `numero`: si falta
  el `texto`, no coincide o trae otra unidad (un «30 días» o «3 semanas» en `desde`, un «2 meses» en `caida`), el script se detiene y
  debes repreguntar. Si solo sabe cuánto fue en semanas o días, no uses `dijo`: pon el código de `desde` (menos de 1 mes si fue menos de
  un mes). Si lo que dijo es ambiguo («0,500», «dos, tres», un rango), pon `numero: null` y el `texto` tal cual: queda en «revisar».
  Si dijo que **subieron** («subieron 5 %»), en `caida` el `numero` va **negativo** (`-5`) y el `texto` lleva la palabra: sale «no bajaron» con «Dijiste:
  subieron 5 %». «Cerca de 0 %» no es una cifra: queda en «revisar». Si la cifra cae en otra opción que el código, manda la cifra y
  `--calcular` avisa; 0 % es «no bajaron». El script escribe la frase («cerca de 30 %», «unos 2 meses») y elige la opción por el número. Solo las
  que dijo con números o palabras de número; en palabras vagas («un tercio»), no va en `dijo`: usa el código. Sin cifras, `[]`.
  **Lo que no es una cifra queda en «revisar» y se repregunta (ronda final 2026-12-22):** un «N de M» («4 de 6», «cuatro de seis») no es
  un plazo ni un porcentaje; «nada» o «ninguno» no se lee como 0 (en «cuánto bajaron» puede ser «no bajaron» o «no sé nada»: pregunta
  «¿no bajaron nada?»; si el dueño lo dice claro, no va en `dijo`: pon `caida: "no_bajaron"`). Un 0 escrito con cifra («0 %», «cero») sí vale.
- `aproximadas`: una lista con las claves de `respuestas` que el dueño dio como aproximación después de repreguntar. Si no hay, `[]`.
  Una cifra que sale de los montos no es aproximada.
- **No van en el JSON**: el resumen, las causas, el veredicto, el primer paso, el cierre, nombres propios ni cifras en texto: el
  script se detiene si los mandas. Este diagnóstico no lee archivos: un `archivo_ventas` hace que el script se detenga.

## La versión en texto (cuando no puedes generar el PDF)

Mismo contenido, mismo orden. En ChatGPT el enlace para agendar es este, tal cual:
`https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web?utm_source=chatgpt&utm_medium=skill-texto&utm_campaign=skills-por-que-bajaron-mis-ventas`
(si corres en Claude sin poder generar el PDF, cambia `utm_source=chatgpt` por `utm_source=claude`; el `utm_medium=skill-texto` va siempre).

```
¿POR QUÉ BAJARON MIS VENTAS?
Diagnóstico gratis de tuGerente

1. Tu negocio
<resumen, de la plantilla: «Gracias por contarme de tu <rubro> en <ciudad>.» y, si aplica, «Me contaste que <quién> te ayuda en el negocio.»>

2. Lo que me contaste
- <Etiqueta de la pregunta>: <la opción que eligió, o revisar> (<Dijiste: … / Falta: …>)
  (una línea por pregunta, en este orden: Cuánto bajaron tus ventas, Desde cuándo bajaron, Qué bajó, Clientes, Lo que cambiaste,
  Lo que cambió afuera, El año pasado)

3. Las causas más probables
<AMARILLO | ROJO | VERDE | NO SE PUEDE EVALUAR>: <título de la plantilla>
<veredicto, de la plantilla de reglas.md>
(<leyenda de reglas.md>)

<una línea por causa: «Primera: <causa>. Suena probable porque me contaste que <razones>. Lo confirmaría este dato: <dato>.»>
<diagnóstico siguiente, de siguientes.md, si existe>

4. Tu primer paso
<primer paso de la causa más probable, de reglas.md>
<cierre, de reglas.md>

5. Para llevarlo más lejos          (con resultado o con «no bajaron», y si no es cliente de tuGerente)
<título de la oferta, tal cual>
<texto de la oferta, tal cual>
Agenda tu demo gratuita: <enlace de arriba>

Un diagnóstico de tuGerente · tugerente.com
```

Sin resultado (falta un dato necesario), la sección 3 dice «NO SE PUEDE EVALUAR: Faltan datos para ordenar las causas.» (con un solo
dato: «Falta un dato para ordenar las causas.»); la sección 4 se llama «4. Tus primeros pasos» («4. Tu primer paso» con uno) y trae un
renglón por dato que falta; no hay sección 5. Con «no bajaron», la sección 3 se llama «3. Tu resultado» y dice «VERDE: Tus ventas no bajaron.» y, en la línea siguiente, la comparación de la plantilla, sin causas ni
filas de «revisar», con la leyenda «Verde: con lo que me contaste, tus ventas no bajaron.» y la sección 5 con la frase general de
la marca, sin título. El pie va siempre.
