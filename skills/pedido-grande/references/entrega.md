# La entrega: el JSON del PDF y la versión en texto

## El JSON (lo llenas tú; el PDF, las cuentas y los colores los hace el script)

Guárdalo como `pedido.json` y corre `scripts/armar_pdf.py pedido.json pedido.pdf`. El script pone la marca, la fecha,
las cuentas, los colores, el texto, la oferta de la cosa más urgente (de `ofertas.md`), la invitación a agendar y el pie.

```json
{
  "canal": "claude",
  "ya_es_cliente": false,
  "negocio": null,
  "nombre_confirmado": false,
  "perfil": {"rubro": "imprenta", "rubro_confirmado": true, "ciudad": "La Paz", "quien": "tu socio"},
  "respuestas": {
    "dolar": "depende",
    "extras": "hay",
    "capacidad": "justo",
    "plazo": "sobra",
    "adelanto": null,
    "credito": null
  },
  "montos": {
    "cantidad": {"numero": 800, "texto": "800"},
    "precio_unidad_bs": {"numero": 13, "texto": "13"},
    "costo_unidad_bs": {"numero": 10, "texto": "10"},
    "extras_bs": {"numero": 1200, "texto": "1.200"},
    "adelanto_bs": {"numero": 3000, "texto": "3.000"}
  },
  "dijo": [
    {"pregunta": "dolar_sube", "numero": 15, "texto": "15", "unidad": "%", "aproximado": true},
    {"pregunta": "credito", "numero": 20, "texto": "20", "unidad": "días", "aproximado": false}
  ],
  "aproximadas": []
}
```

Reglas del JSON (todo estructurado; **no hay ningún campo de texto libre**; cualquier otro campo detiene el script):

- `canal`: `claude`, `chatgpt` o `whatsapp` (otro valor detiene el script). Lo usa el enlace para agendar.
- `ya_es_cliente`: `true` o `false` (un booleano de verdad). `true` solo si el dueño dijo que ya usa tuGerente; entonces no
  sale oferta ni invitación.
- `negocio` y `nombre_confirmado`: el nombre tal cual lo escribió el dueño (1 a 6 palabras, sin símbolos raros); si no lo dijo,
  `null`. **Sale en el PDF solo con `nombre_confirmado: true`**, y eso solo después de leérselo de vuelta y que diga «sí».
  Sin confirmar, el encabezado sale sin nombre.
- `perfil` (el rubro sale siempre en minúsculas, aunque el dueño lo diga con mayúscula): `rubro` (1 a 4 palabras, solo letras) con `rubro_confirmado: true` solo si se lo leíste de vuelta y dijo «sí» (sin
  confirmar no sale), `ciudad` (de la lista de ciudades de Bolivia del script) y `quien` (tu
  hermana, tu hermano, tu esposa, tu esposo, tu socio, tu socia, tu hijo, tu hija, tu mamá, tu papá o tu equipo). Lo que no
  pasa se omite. Sin nombres propios.
- `respuestas`: el **código** de la opción que eligió (los códigos están en `reglas.md`) o `null`.
  `dolar`: `no_depende`, `depende` o `depende_no_se`. `extras`: `nada`, `hay` o `no_se`. `capacidad`: `sobra`, `justo`,
  `no_alcanza`. `plazo`: `sobra`, `justo`, `no_llego`. `adelanto`: `mitad_o_mas`, `poco`, `ninguno`. `credito`: `hasta_7`,
  `de_8_a_30`, `mas_30`. Un código que no existe detiene el script. Nunca pongas una opción que el dueño no eligió.
- `montos`: solo los que el dueño dio; cada uno es `{"numero": <cifra sin separadores>, "texto": "<tal como lo dijo>"}`
  (`{"numero": 1500, "texto": "1.500"}`, `{"numero": 12.5, "texto": "12,50"}`). Los montos que el dueño dijo con punto o coma se
  pasan entre comillas, como los dijo. **El punto separa miles y la coma decimales** («18.000» es 18000, «12,50» es 12,5,
  «1.250,50» es 1250,5): eso no se repregunta. El script lee el `texto`, lo compara con `numero` y, si falta el `texto` o no
  coinciden (un 18.000 convertido en 18, un 12.500 en 12,5), **se detiene** y repreguntas. Solo es ambiguo, y se repregunta,
  un punto con 1 o 2 cifras («12.50», «1.5»), una coma con 3 cifras («0,500», «12,500»), la mezcla de punto y coma en orden
  raro, «12 50», «12bs50», «18 mil y algo» y «1,5 mil»; ahí `numero` va `null`. «18 mil», «dieciocho mil», «dos mil quinientos»,
  «2 millones», «un millón» (con o sin «Bs» o «bolivianos») se leen sin repreguntar, y «unos 18 mil» o «20 mil más o menos» son esa
  cifra, aproximada (el script la marca). Claves: `cantidad` (unidades, entero; «500 docenas», «20 cajas» o «40 kilos» no se convierten: quedan en «revisar» y se pregunta
  cuántas unidades son), `precio_unidad_bs`,
  `costo_unidad_bs`, `extras_bs` (el total que el precio no incluye) y `adelanto_bs` (estos dos aceptan centavos:
  «1.250,50»). Un monto en palabras («cinco mil»), negativo o con «k» no se lee: el script pide la cifra. Un número fuera de
  la opción que pusiste manda sobre el código.
- `dijo`: una lista; cada cifra dicha con números va como `{"pregunta": <clave>, "numero": <número>, "texto": "<tal como lo
  dijo, solo el número>", "unidad": "%" o "días", "aproximado": true o false}`; el `texto` sigue la misma convención (coma
  decimal) y debe coincidir con `numero`. Claves: `adelanto` (%), `credito` (días) y `dolar_sube` (%, cuánto podría subir el
  costo; 0 si no sube). Sin cifras, `[]`.
- `aproximadas`: las claves (de `respuestas`, de `montos` o `dolar_sube`) que el dueño dio como aproximación después de
  repreguntar. Si no hay, `[]`.
- **No van en el JSON**: el resumen, el veredicto, lo que pedir a cambio, el cierre, la oferta, nombres propios, cifras en
  texto ni archivos: el script se detiene si los mandas. Este skill no lee archivos.

## La versión en texto (cuando no puedes generar el PDF)

Mismo contenido, mismo orden. En ChatGPT el enlace para agendar es este, tal cual:
`https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web?utm_source=chatgpt&utm_medium=skill-texto&utm_campaign=skills-pedido-grande`
(si corres en Claude sin poder generar el PDF, cambia `utm_source=chatgpt` por `utm_source=claude`, y por WhatsApp por `utm_source=whatsapp`: es el valor de `canal`; el `utm_medium=skill-texto` va siempre en la versión en texto).

```
¿ACEPTO ESTE PEDIDO GRANDE?
Diagnóstico gratis de tuGerente

1. Tu pedido
<resumen, de la plantilla de reglas.md>

2. Lo que revisamos
- Lo que cobrarías: <Bs>  (<unidades> unidades a <precio> cada una)
  (Toda cifra que sale de un monto aproximado lleva «cerca de» delante, en el resumen, la tabla y lo que se pide a cambio.)
- Lo que te costaría: <Bs>  (<costo por unidad>, más <subida> por el dólar, más <Bs> de lo que el precio no incluye)
- Lo que te quedaría: <Bs o «Pierdes Bs …»>  (De cada venta te queda <%>)
- Hasta cuánto puede subir tu costo: <%>  (solo si el costo depende del dólar y hay cifra)
- Lo que te deja el pedido: <Verde | Amarillo | Rojo | revisar>  (<etiqueta de la opción>)
- Tu capacidad: <color>  (<etiqueta>)
- El plazo de entrega: <color>  (<etiqueta>)
- Cuándo y cómo te pagan: <color>  (<etiquetas del adelanto y del saldo>)
  (la cosa más urgente lleva «Lo primero a resolver.» al empezar la nota; un dato sin color dice «revisar» y «Falta: <datos>», todos en una sola frase)

3. El veredicto
<VERDE | AMARILLO | ROJO | NO SE PUEDE EVALUAR>: <título según el color, de abajo>
<veredicto, de la plantilla de reglas.md>
(Verde: con lo que me contaste, aceptarlo se sostiene. Amarillo: se puede, con las condiciones de abajo. Rojo: así como está planteado, no lo aceptes. No se puede evaluar: falta un dato necesario. Los límites son una guía general, no una norma.)

<diagnóstico siguiente, de siguientes.md; solo con amarillo o rojo y si no es cliente; si ya es cliente y el color no es rojo, la línea «linea_cliente» de reglas.md>

4. Qué pedir a cambio
<cabecera y una línea por condición, de las plantillas de reglas.md; con verde, «paso_verde»>
<cierre, de la plantilla de reglas.md>

5. Para llevarlo más lejos          (solo con veredicto y si no es cliente de tuGerente)
<título de la oferta de la cosa más urgente, tal cual>
<texto de la oferta, tal cual>
Agenda tu demo gratuita: <enlace de arriba>

Un diagnóstico de tuGerente · tugerente.com
```

Títulos según el color: verde «Acepta el pedido», amarillo «Acepta el pedido, con condiciones», rojo «No aceptes el pedido
como está». Con todo en verde no hay cosa urgente: no va «Lo primero a resolver», y la oferta es la de `general`.

Sin veredicto, la sección 3 dice «NO SE PUEDE EVALUAR: Faltan datos para darte el veredicto.» y su texto «Con lo que me
contaste todavía no alcanza para decirte si aceptar o no el pedido. Abajo está cómo conseguir cada dato.»; la sección 4 se
llama «4. Tus primeros pasos», empieza «Aún no me diste estos datos; con ellos te doy el veredicto:», trae un renglón por cosa
sin dato (de la columna `como` de `reglas.md`) y cierra «Cuando los tengas, vuelve a hacer este diagnóstico.»; no hay
sección 5. El pie va siempre.
