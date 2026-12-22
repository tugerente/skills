# La entrega: el JSON y la versión en texto

## El JSON (lo llenas tú; el PDF y todo el texto los hace el script)

Guárdalo como `catalogo.json` y corre `scripts/armar_pdf.py catalogo.json --listar` y después `catalogo.json catalogo.pdf`.

```json
{
  "canal": "claude",
  "ya_es_cliente": false,
  "negocio": "Ferretería El Tornillo",
  "nombre_confirmado": false,
  "lista_huella": null,
  "dictado": ["Mi ferretería se llama Ferretería El Tornillo. Vendo cemento de 50 kilos a 78 bolivianos la bolsa..."],
  "confirmado": false,
  "muestra_precios": true,
  "productos": [
    {"nombre": "Cemento 50 kilos", "categoria": "Construcción", "precio": 78, "texto": "78", "unidad": "bolsa",
     "frase": "Cemento 50 kilos a 78 bolivianos la bolsa"},
    {"nombre": "Camión", "categoria": null, "precio": 18000, "texto": "18.000", "unidad": "unidad",
     "frase": "Camión a 18.000 cada uno"},
    {"nombre": "Pintura blanca", "categoria": null, "precio": null, "texto": null, "unidad": null,
     "frase": "Pintura blanca"}
  ],
  "pedidos": {
    "whatsapp": "70012345",
    "horario": [{"desde": "lunes", "hasta": "sabado", "abre": "08:00", "cierra": "18:00",
                 "frase": "Atiendo de lunes a sábado de 8 a 18"}],
    "delivery": {"hace": true, "zona": null, "costo_bs": 10, "texto": "10", "frase": "Hago delivery por 10 bolivianos"}
  }
}
```

Reglas del JSON (no hay ningún campo de texto libre del catálogo; si mandas otro campo, el script se detiene):

- `canal`: `claude`, `chatgpt` o `whatsapp` (el que corre el skill dentro de WhatsApp; cualquier otro se detiene). `ya_es_cliente`: `true` solo si el dueño dijo que ya usa tuGerente; si no, `false`.
- `dictado`: los mensajes del dueño con datos del catálogo, **tal cual los escribió** (también sus respuestas a las repreguntas y su cambio de idea). Solo sirve para comprobar; no se
  imprime. Cada palabra de un producto, categoría o zona, el WhatsApp, las horas y cada cifra tienen que estar ahí.
- `negocio`: el nombre que dio, de 1 a 6 palabras, en una línea, sin caracteres de control ni de otro alfabeto, sin enlaces ni la
  marca. El script solo revisa esa forma: el nombre es del dueño.
- `nombre_confirmado`: `true` solo cuando le leíste el nombre al dueño (la lista de `--listar` empieza con él) y dijo que sí.
  Con `false` el script no arma el catálogo: se lo lees y esperas su «sí».
- `lista_huella`: la «HUELLA DE ESTA LISTA» que imprime `--listar`. Se copia solo después del «sí» del dueño a la lista completa. Entran en la huella la lista, las frases y el `dictado`: si cambia algo después (un precio, un producto, el horario, una frase, un mensaje agregado al dictado), la huella ya no coincide y el script no arma; corre `--listar` otra vez.
- `confirmado`: `true` solo cuando el dueño dijo que la lista leída con `--listar` está bien.
- `muestra_precios`: `true`, `false` o `null` (no se sabe: el script no arma hasta que lo sepas o pongas `false`).
- `frase` (en **cada producto**, con o sin precio, en cada horario y en el delivery): **la oración completa del dictado, copiada
  letra por letra** (con o sin punto final; sin el encabezado de grupo «En bebidas:», que es otra oración). Un producto **sin precio**
  lleva solo su nombre como frase («polera»). `unidad` es `null` si el dueño no dijo ninguna. Ni más corta ni más larga: si no es exactamente una oración del dictado, el script se detiene.
  **Lista blanca:** un dato solo se acepta si su oración tiene exactamente esta forma y nada más; todo lo demás (otra cifra, una coma,
  una palabra de más como «aprox», «mayoreo», «mentira», «según zona», «y media») deja el producto sin precio o detiene el script, y se
  repregunta con una frase limpia:
  - precio: `[Vendo|Tengo|Hay] <producto> [a|cuesta|vale|por] <UNA cifra> [Bs|bolivianos] [el|la|los|las|c/u|cada uno <unidad>]`
    («Arroz a 12 el kilo.»). La unidad es de la lista de `reglas.md`; si no está, ese producto sale sin precio.
  - horario: `Atiendo|Abro de <día> a <día> de H a H` (o `todos los días`, o `los/el <día>`), H en cifras de 24 horas o `H:MM`, un solo
    tramo. «y media», «de la mañana», dos tramos, excepciones y condiciones se repreguntan.
  - delivery: `Hago|Hacemos delivery`, `No hago delivery` o `Hago delivery por <una cifra> [Bs|bolivianos]`. Sin zona. «Gratis»,
    «depende», «según», rangos y condiciones se repreguntan.
  - Si el mismo producto (o uno que trae todas sus palabras) aparece en otra oración con otra cifra, ese producto sale sin precio.
  - Montos con moneda: «1 boliviano», «50 centavos» (= 0,50, `texto` «50 centavos»), «Bs. dieciocho mil», «Bs. mil». «12 con 5» no se lee
    (12,50 o 12,05); «12 con 50» sí.
  - **Todas las oraciones del dictado** (no solo las de tus frases) tienen que ser una de estas: el precio de un producto, una lista de
    productos («Gaseosa, agua y jugo.»), el nombre de un grupo, el horario, el delivery, el WhatsApp
    («Mi WhatsApp es 70012345.»), el nombre del negocio («Mi negocio se llama X.»), «Sí, con precios» / «No muestro los precios», una
    introducción sin datos («Mis productos son:») o un saludo. Una corrección («No, perdón, a 15»), una negación («Ya no vendo X», «No
    tengo X», «Se me acabó X»), una excepción, una zona o una condición detiene el armado: se repregunta y, en el `dictado`, ese mensaje
    se reemplaza por la respuesta limpia del dueño. Un mensaje que solo dice que algo no va («no sé, ponlo sin precio») no entra al dictado.
  El script comprueba que el precio, las horas, los días, la unidad y el costo sean los de esa frase.
- `texto` (en cada producto con `precio` y en `delivery` con `costo_bs`): el monto **tal como lo dijo el dueño**, copiado de su frase
  («18.000», «12,50», «dos mil quinientos», «18 mil»). El script lo lee con la convención boliviana (el punto separa miles y la coma
  decimales: «18.000» es 18000, «12,50» es 12,5; «18 mil» es 18000) y lo compara con `precio`/`costo_bs`: sin `texto`, o si no
  coinciden, se detiene. En el JSON el monto va en cifras sin separadores (`18000`, `12.5`). Ambiguo y sin precio: «12.50»,
  «12,500», «12 50», «12bs50», «1,5 mil», «18 mil y algo».
- `productos`: cada uno `{nombre, categoria, precio, texto, unidad, frase}`. `nombre` con las palabras del dueño (hasta 8 palabras);
  sin cifras sueltas ni números en palabras al final (se leerían como precio): sí «Cemento 50 kilos», «Torta tres leches», «Combo 2»,
  «Cerveza pack 6», «Pack de seis», «Caja de 12»; no «Pan 5» ni «Tornillo 3».
  `categoria` o `null` (no inventes categorías; **sin cifras ni números en palabras**); `precio` un **número** en bolivianos, o `null`
  si no lo dio o fue vago; `unidad` la que dijo junto al precio (el script la pone si la callas y se detiene si pones otra) o `null`.
  Nunca pongas un precio dentro del nombre ni una promoción.
- `pedidos.whatsapp`: el celular de 8 dígitos (con o sin 591). `pedidos.horario`: lista de tramos con días
  (`lunes` a `domingo`) y horas `HH:MM` en 24 horas, o `null` si no lo dijo. `pedidos.delivery`: `{hace, zona (siempre null), costo_bs, texto, frase}` o
  `null` si no dijo nada (no supongas «no hay delivery»).

## La versión en texto (cuando no puedes generar el PDF)

Mismo contenido, mismo orden. El nombre del negocio va en mayúsculas arriba, luego «Catálogo» y la fecha de hoy. Después
«Cómo hacer tu pedido» con las frases de `reglas.md` (WhatsApp, horario, delivery, solo lo que el dueño dijo) y el enlace
`https://wa.me/591<celular>`. Luego cada categoría en mayúsculas y sus productos, una línea por producto: `- <nombre>: <precio>`
(el precio como `Bs 12,50 el kilo`, o «Consulta el precio»; sin precios no se escribe el signo «:»). Cierra con la
línea del pie de `reglas.md` y, después de `:`, el enlace del pie con el canal que corres.

La oferta no va en el catálogo: va aparte, en el chat, después de entregarlo, **tal cual** de `references/ofertas.md` con
`https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web?utm_source=<canal>&utm_medium=skill-texto&utm_campaign=skills-catalogo-whatsapp`
(solo si no es cliente de tuGerente).
