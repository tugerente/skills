# La entrega: el JSON, el PDF, el Excel y la versión en texto

## El JSON (lo llenas tú; el PDF, el Excel y los colores los hace el script)

Guárdalo como `precios.json` y corre `scripts/armar_pdf.py precios.json precios.pdf --excel lista-de-precios.xlsx`. El
script pone la marca, la fecha, las cuentas, los colores, la oferta (`ofertas.md`), la invitación a agendar y el pie.

```json
{
  "canal": "claude",
  "ya_es_cliente": false,
  "negocio": null,
  "nombre_confirmado": true,
  "rubro_confirmado": true,
  "productos_confirmados": true,
  "perfil": {"rubro": "ferretería", "ciudad": "Santa Cruz", "quien": "tu hermana"},
  "dolar": {"compra_bs": 6.96, "compra_bs_texto": "6,96", "repone_bs": 9.2, "repone_bs_texto": "9,20"},
  "otra_alza_pct": 0,
  "otra_alza_pct_texto": "0 %",
  "productos": [
    {"nombre": "Taladro", "precio_bs": 100, "precio_bs_texto": "100", "costo_bs": 69.6, "costo_bs_texto": "69,60", "parte_dolar_pct": 100, "parte_dolar_pct_texto": "todo importado"},
    {"nombre": "Cinta métrica", "precio_bs": 25, "precio_bs_texto": "25", "costo_usd": 2.2, "costo_usd_texto": "2,20"},
    {"nombre": "Tornillos", "precio_bs": 10, "precio_bs_texto": "10", "costo_bs": 6, "costo_bs_texto": "6", "parte_dolar_pct": 0, "parte_dolar_pct_texto": "nada"}
  ],
  "respuestas": {"competencia": "parecida", "fieles": "muy", "ultima_alza": "mas_12_meses"},
  "aproximadas": []
}
```

Reglas del JSON (todo estructurado; **no hay ningún campo de texto libre** salvo el nombre de cada producto: el script escribe
el resumen, las notas, el veredicto, el primer paso, el cierre y el mensaje para los clientes):

- `canal`: `claude` si corres en Claude; `chatgpt` en ChatGPT; `whatsapp` si el diagnóstico se entrega por WhatsApp (otro valor detiene el script). Lo usa el enlace para agendar.
- `ya_es_cliente`: `true` o `false` (un booleano de verdad). `true` solo si el dueño dijo que ya usa tuGerente; entonces
  no sale oferta ni invitación.
- `negocio`: el nombre solo si el dueño lo dijo; si no, `null`. Va en el encabezado tal cual, con solo límites de forma (hasta 8
  palabras, una línea, letras, números y puntuación común: «Ferretería El Clavo S.R.L.», «Don Pepe & Hijos», «24 horas»),
  **solo si `nombre_confirmado` es `true`**: el dueño dijo «sí» cuando le leíste de vuelta el nombre de su negocio. Sin eso,
  el encabezado va sin nombre. El rubro sale en el resumen («tu negocio de <rubro>») solo si `rubro_confirmado` es `true`
  (el «sí» cuando le leíste el rubro); si no, el resumen dice solo «tu negocio».
- `productos_confirmados`: `true` solo si el dueño dijo «sí» cuando le leíste de vuelta los nombres de sus productos. Sin
  eso, los productos salen como «Producto 1», «Producto 2» y no hay mensaje para clientes.
- `perfil`: `rubro` (1 a 4 palabras, solo letras, sin cifras ni números en palabras como «tres», «doscientas», «miles», «docena», «mitad»), `ciudad` (de la lista de ciudades de Bolivia del script) y `quien`
  (tu hermana, tu hermano, tu esposa, tu esposo, tu socio, tu socia, tu hijo, tu hija, tu mamá, tu papá o tu equipo). Lo
  que no pasa la validación se omite. Sin nombres propios.
- `dolar`: `compra_bs` (el dólar al que compró) y `repone_bs` (al que repone hoy), en bolivianos por dólar, como cifras
  (6.96) con su `_texto` («6,96»). `null` si nada de lo que vende depende del dólar. Si algo depende y falta, es «revisar».
- **Montos** (`precio_bs`, `costo_bs`, `costo_usd`, `compra_bs`, `repone_bs`): la cifra sin separadores (18000, 12.5) y, junto a
  ella, `<campo>_texto` con el monto como lo dijo el dueño. Convención boliviana: el punto separa miles y la coma decimales
  («18.000» es 18000, «12,50» es 12,5, «1.250,50» es 1250,5), y también «18 mil», «dieciocho mil», «dos mil quinientos»,
  «2 millones», con o sin «Bs»: «18 mil» es 18000. La moneda del texto es la del campo: en los campos en Bs vale «Bs», «bolivianos» o ninguna; en `costo_usd` el texto lleva «dólares», «USD» o «$» (sin moneda o con «Bs» el script se detiene y repreguntas); si el dueño dijo otra moneda que la del campo, repregunta, no cambies tú el campo. Los porcentajes no llevan moneda. Con «unos», «como», «más o menos» o «aprox.» la cifra es la misma y su clave va en
  `aproximadas` (`dolar_compra`, `dolar_repone`, `<producto>|precio`, `<producto>|costo`); toda cifra que sale de ella se imprime «cerca de …» (tabla, veredicto, mensaje a los clientes y Excel). El script lee el texto, lo compara con la cifra y se detiene si
  no coinciden o si falta. Lo ambiguo («12.50», «0,500», «18 mil y algo», «1,5 mil», «12 50», «12bs50») se repregunta; mientras tanto la cifra va `null`
  y el texto lleva lo que dijo el dueño: el dato queda en «revisar».
- **Porcentajes** (`otra_alza_pct`, `parte_dolar_pct`): la cifra y, junto a ella, `otra_alza_pct_texto` / `parte_dolar_pct_texto` con lo
  que dijo el dueño, tal cual. El script los lee («50 %», «cincuenta por ciento», «la mitad» 50, «un cuarto» 25, «tres cuartos» 75,
  «todo» 100 solo en `parte_dolar_pct`, «nada» 0, «bajó 5 %» −5; «un tercio» es 33,33 y va marcado aproximado) y se detiene si la cifra no coincide con el texto
  o si falta: ninguna conversión de la IA pasa como dicha. Ambiguo («casi todo», «12.5 %», «0,15» sin «%», y «todo» en `otra_alza_pct`) ⇒ cifra `null` y se repregunta.
- `otra_alza_pct`: cuánto subió lo que no es dólar, en %. `0` si dijo que no subió; `null` si no lo sabe.
- `productos`: de 1 a 8. `nombre` simple del producto o grupo; `precio_bs` lo que cobra hoy; `costo_bs` lo que le costó la
  última vez, en bolivianos, **o** `costo_usd` si lo conoce en dólares (el script lo convierte; no pongas los dos);
  `parte_dolar_pct` de 0 a 100 si das `costo_bs` (con `costo_usd` no va). Una cifra que falta va `null`; una que no es un
  número (texto como «5k») el script la deja en «revisar».
- `respuestas`: `competencia` (`mas_barata`, `parecida`, `mas_cara`, `no_hay`), `fieles` (`muy`, `algo`, `poco`) y
  `ultima_alza` (`menos_3_meses`, `de_3_a_12_meses`, `mas_12_meses`), o `null`.
- `aproximadas`: las claves (cualquier otra cosa detiene el script) que el dueño dio como aproximación después de repreguntar: `dolar_compra`, `dolar_repone`,
  `otra_alza` o `<nombre del producto>|precio`, `<nombre>|costo`, `<nombre>|parte`. Si no hay, `[]`.
- **No van en el JSON**: el resumen, el veredicto, el primer paso, el cierre, el mensaje, notas, ni ningún otro campo: el
  script se detiene si los mandas.

## El PDF y el Excel
El PDF lleva, en este orden: lo que me contaste, tus precios (el dólar, lo que subió fuera del dólar, un renglón por producto
con su color, el aumento, el costo de reponer, lo que puede perder, el peso del dólar y el precio de esta semana, y las
tres respuestas de clientela), el veredicto, el primer paso con el mensaje para los clientes, el cierre y la oferta.

El Excel («Lista de precios») trae las celdas amarillas con lo que dijo el dueño y las grises con fórmulas: costo de reponer,
aumento, precio nuevo, precio para esta semana y ventas que puedes perder; y los totales de una unidad de cada producto. Lo
que falta dice «revisar». La oferta va solo en el PDF; el Excel lleva el mismo pie de marca y nada más. Si un producto no deja ganancia, dice «sin ganancia» y sus totales no se suman.

## La versión en texto (cuando no puedes generar el PDF)

Mismo contenido, mismo orden. En ChatGPT el enlace para agendar es este, tal cual:
`https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web?utm_source=chatgpt&utm_medium=skill-texto&utm_campaign=skills-subo-mis-precios`
(si corres en Claude sin poder generar el PDF, cambia `utm_source=chatgpt` por `utm_source=claude`, o por `utm_source=whatsapp` si lo conversa el servicio de WhatsApp; el `utm_medium=skill-texto` va siempre en la versión en texto).

```
¿SUBO MIS PRECIOS?
Diagnóstico gratis de tuGerente

1. Lo que me contaste
<resumen, de la plantilla: «Gracias por contarme de tu negocio de <rubro> en <ciudad>.», «Me contaste que <quién> te ayuda en el negocio.» y «Revisé <n> productos o grupos.»>

2. Tus precios
- <El dólar al que compraste | El dólar al que repones hoy | Lo que subió y no es el dólar>: <valor> (<Dijiste: ...>)   (solo si algo depende del dólar o de lo demás)
- <Producto>: <Verde | Amarillo | Rojo | revisar> (<nota del producto, de las plantillas>)   (una línea por producto; los colores son de la cuenta, no tuyos)
- Tu competencia / Tus clientes / Tu última alza de precios: <opción que dijo | revisar> (Lo que dijiste)

3. El veredicto
<VERDE | AMARILLO | ROJO | NO SE PUEDE EVALUAR>: <título según el color, de «titulos»>
<veredicto, de la plantilla de reglas.md>
(<leyenda de reglas.md>)

<peso del dólar y lo que pesa en el riesgo, de «detalle»>

4. Tu primer paso          (sin veredicto: «4. Tus primeros pasos»)
<primer paso, de la plantilla>
Mensaje para tus clientes (cópialo y mándalo por WhatsApp):
<mensaje, de la plantilla «mensaje», con las líneas de los productos que suben>

<cierre, de la plantilla>

5. Para llevarlo más lejos          (solo con veredicto y si no es cliente de tuGerente)
<título de la oferta, tal cual>
<texto de la oferta, tal cual>
Agenda tu demo gratuita: <enlace de arriba>

Un diagnóstico de tuGerente · tugerente.com
```

Títulos según el color y la leyenda están en `reglas.md` (bloque de plantillas). Sin veredicto, la sección 3 dice
«NO SE PUEDE EVALUAR: Faltan datos para darte el veredicto.»; la sección 4 se llama «4. Tus primeros pasos», empieza
«Aún no me diste estos datos; con ellos te doy el veredicto:», trae un renglón por dato (columna «como» de `reglas.md`) y
cierra «Cuando los tengas, vuelve a hacer el diagnóstico.»; no hay sección 5. El pie va siempre. En la versión en texto
no hay Excel: dile al dueño que la lista de precios nueva está en la sección 2.
