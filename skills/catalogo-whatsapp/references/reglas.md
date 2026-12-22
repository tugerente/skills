# Reglas del Catálogo para WhatsApp

El catálogo es **del dueño**: su nombre, sus productos, sus precios, su forma de recibir pedidos. tuGerente solo va en el pie. Este
archivo tiene los límites y las plantillas con todo el texto del catálogo que no es del dueño.


## Límites

```json
{
  "max_productos": 60,
  "max_categorias": 12,
  "max_palabras_nombre": 8,
  "max_largo_nombre": 60,
  "max_palabras_categoria": 4,
  "max_palabras_negocio": 6,
  "max_horarios": 3,
  "precio_min_bs": 0.1,
  "precio_max_bs": 100000,
  "decimales_max": 2,
  "max_dictado_caracteres": 20000,
  "dias": {"lunes": "lunes", "martes": "martes", "miercoles": "miércoles", "jueves": "jueves", "viernes": "viernes", "sabado": "sábado", "domingo": "domingo"},
  "unidades": {
    "unidad": "c/u", "kilo": "el kilo", "libra": "la libra", "litro": "el litro", "docena": "la docena", "caja": "la caja",
    "bolsa": "la bolsa", "paquete": "el paquete", "metro": "el metro", "par": "el par", "porcion": "la porción",
    "plato": "el plato", "vaso": "el vaso", "botella": "la botella", "lata": "la lata", "bandeja": "la bandeja",
    "quintal": "el quintal", "arroba": "la arroba", "saco": "el saco", "tira": "la tira", "maple": "la maple", "atado": "el atado",
    "rollo": "el rollo", "racion": "la ración", "galon": "el galón", "frasco": "el frasco", "balde": "el balde", "bulto": "el bulto",
    "barra": "la barra", "sobre": "el sobre", "tarro": "el tarro", "sachet": "el sachet", "cuartilla": "la cuartilla", "cuarto": "el cuarto",
    "cajon": "el cajón", "plancha": "la plancha", "hoja": "la hoja", "mazo": "el mazo", "ristra": "la ristra"
  },
  "prohibido_en_nombres": "%|\\bbs\\b|\\bbob\\b|\\d\\s*(bs|bob)\\b|\\b(bs|bob)\\s*\\.?\\s*\\d|bolivian|\\$|usd|d[oó]lar|descuent|rebaj|ofert|promo|[23]\\s*x\\s*[12]|gratis|regalo|liquidaci|remate|yapa|sin\\s+(costo|cargo)|precio\\s+especial|ahorr|\\b(dos|tres|2|3)\\s+por\\s+(uno|dos|1|2)\\b|mitad\\s+de\\s+precio|lleva\\s+\\S+\\s+paga|\\bpaga\\s+(uno|dos|tres|\\d)|http|www\\.|\\.com|tugerente|@"
}
```

Qué hacen los límites, en palabras:

- **Hasta 60 productos y 12 categorías** por catálogo. Con más no se arma: pídele al dueño que elija cuáles van
  (por ejemplo, una categoría ahora y otra después). **Tú no eliges por él.**
- **Nombre del producto:** hasta 8 palabras y 60 letras; sin «Bs», «%», «$», «oferta», «descuento», «2x1», «gratis», enlaces ni
  el nombre de tuGerente. **El precio nunca va dentro del nombre:** va en su campo. Una promoción se resuelve poniendo el
  precio final.
- **Precio:** un número en bolivianos, de 0,10 a 100.000, con hasta 2 decimales. Es el que el dueño dictó, tal cual.
- **Cada palabra de un nombre, de una categoría, de la zona de delivery, y cada cifra, tiene que estar en lo que dictó el
  dueño**; lo que no esté ahí no se pone.

## Cuándo se arma y cuándo no

| Situación | Qué pasa |
|---|---|
| Falta el nombre del negocio, el WhatsApp o la lista de productos | No se arma. Se lo pides al dueño. |
| El dueño no confirmó la lista que le leíste | No se arma. |
| No se sabe si muestra precios (`muestra_precios` es `null`) | No se arma: pregunta una vez; si sigue en «no sé», pon `false` (sale sin precios) y díselo. |
| `muestra_precios` es `false` | El catálogo sale **sin ningún precio**, aunque el dueño los haya dicho. |
| `muestra_precios` es `true` y a un producto le falta el precio, o lo dijo vago («como 15», «depende») | Ese producto sale con «Consulta el precio». Nunca un precio aproximado. |
| `muestra_precios` es `true` y ningún producto tiene precio | Sale sin precios, y se lo avisas al dueño. |
| Un producto sin categoría | Si ninguno tiene categoría, la lista va corrida, sin títulos. Si algunos sí, los demás van en «Otros productos». |
| Horario o delivery sin dato | No se pone nada de eso: no se supone un horario ni «sin delivery». |
| Más de 60 productos, un precio fuera de rango, un producto repetido | No se arma: se corrige con el dueño. |
| Ya es cliente de tuGerente | El catálogo sale igual (el pie se queda). No hay oferta en el chat. |

## Plantillas (todo el texto del catálogo que no es del dueño)

Todo texto del catálogo que no sea un nombre, una categoría, un precio o un dato de pedido del dueño sale de aquí. Tú no lo
reescribes ni agregas frases.

```json
{
  "titulo": "Catálogo",
  "pedidos_titulo": "Cómo hacer tu pedido",
  "whatsapp": "Escríbenos por WhatsApp al {numero}.",
  "whatsapp_toca": "Toca aquí para escribirnos",
  "horario": "Atendemos {horario}.",
  "horario_tramo": "{dias}, de {abre} a {cierra}",
  "horario_union": "; ",
  "dias_uno": "el {dia}",
  "dias_rango": "de {desde} a {hasta}",
  "delivery_si": "Hacemos delivery.",
  "delivery_zona": "Hacemos delivery en {zona}.",
  "delivery_costo": "El delivery cuesta {costo}.",
  "delivery_no": "No hacemos delivery.",
  "sin_precio": "Consulta el precio",
  "sin_precios_nota": "Pregunta los precios por WhatsApp.",
  "otros": "Otros productos",
  "pie": "Catálogo hecho con {marca} · ¿Quieres hacer el tuyo? Toca aquí",
  "pagina": "Página {n} de {total}",
  "listo": "Tu catálogo está listo: es tuyo, mándalo a tus clientes por WhatsApp cuando quieras.",
  "sin_precios_aviso": "Salió sin precios. Si quieres mostrarlos, dímelo y lo armo de nuevo.",
  "consulta_aviso": "Estos productos salieron con «Consulta el precio» porque no tengo un precio claro de cada uno: {lista}. Si me dices su precio, lo agrego.",
  "consulta_uno_aviso": "Este producto salió con «Consulta el precio» porque no tengo un precio claro de él: {lista}. Si me dices su precio, lo agrego.",
  "consulta_varios_aviso": "Estos productos salieron con «Consulta el precio» porque tienen más de un precio en lo que me dictaste: {lista}. Si me dices uno por cada uno, los agrego.",
  "consulta_varios_uno_aviso": "Este producto salió con «Consulta el precio» porque tiene más de un precio en lo que me dictaste: {lista}. Si me dices cuál es, lo agrego.",
  "ningun_precio_aviso": "No tengo ningún precio claro, así que el catálogo salió sin precios. Si me los dices, lo armo con precios.",
  "precios_no_claros_aviso": "Hay precios que no me quedaron claros, así que el catálogo salió sin precios. Dímelos de nuevo, un producto por oración, y lo armo con precios.",
  "repetir": "Gracias. Para que tus precios salgan exactos, dímelos de nuevo así, un producto por oración: «Arroz a 12 el kilo.» Lo demás ya lo tengo.",
  "repetir_uno": "Para no equivocarme: ¿a cuánto es {producto}, por {unidad}?",
  "agenda": "Agenda tu demo gratuita: {url}",
  "invitacion_oferta": "Si te sirve, así te ayuda tuGerente a tener tus productos al día:"
}
```

## El enlace del pie

El pie dice «Catálogo hecho con tuGerente · ¿Quieres hacer el tuyo? Toca aquí» y el texto es un enlace. No invita a agendar
ni lleva cal.com. Lleva solo el código del canal por donde se generó el catálogo (`claude`, `chatgpt` o `whatsapp`), nunca datos del dueño.

```json
{
  "url_base": "https://tugerente.com/herramientas/",
  "utm_medium": "catalogo-pie",
  "utm_campaign": "skills-catalogo-whatsapp",
  "canales": ["claude", "chatgpt", "whatsapp"]
}
```

