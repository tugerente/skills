---
name: catalogo-whatsapp
description: Catálogo para WhatsApp. Con 4 preguntas y los productos que tú dictas, arma un PDF con tu nombre, tus productos agrupados, tus precios (si quieres mostrarlos) y cómo hacerte un pedido, listo para mandar a tus clientes. Úsalo con «quiero un catálogo para WhatsApp», «arma mi lista de productos para mis clientes» o «catálogo de mi negocio». Hecho por tuGerente para dueñas y dueños de negocios en Bolivia.
---

# Catálogo para WhatsApp

Un regalo de tuGerente para quien tiene un negocio en Bolivia. Dicta sus productos y recibe un PDF que es
**suyo**: su nombre, sus productos y precios, y cómo pedirle. Listo para mandar a sus clientes por WhatsApp.

Lee también, en esta carpeta: `references/reglas.md` (límites y plantillas de todo el texto que escribe el script),
`references/entrega.md` (el JSON), `references/ofertas.md` (la oferta, que va aparte en el chat) y `references/fuentes.md`.

## Las reglas que no se rompen

1. **Ningún producto, precio, horario ni número que el dueño no dio.** Todo lo que va en el catálogo sale de lo que el
   dueño dictó, con sus palabras. Tú no completas, no mejoras nombres, no agregas productos «típicos», no redondeas ni
   «arreglas» un precio. Los títulos, los precios con formato, «Cómo hacer tu pedido», los avisos y el pie los escribe el
   script desde las plantillas: **tú no escribes texto del catálogo.** Cada dato del JSON
   lleva la `frase` exacta del dictado que lo respalda (references/entrega.md); si no hay frase, no hay dato.
2. **Si no dio el precio, o dijo que no los muestra, no sale ninguno.** Un precio vago («como 15», «depende», «unos 20»)
   no es un precio: el producto sale con «Consulta el precio». Si el dueño no quiere mostrar precios, el catálogo sale sin
   ninguno. Las promociones y descuentos no van: si quiere una, que dé el precio final.
3. **El dueño confirma la lista antes del PDF.** Le lees la lista tal como saldrá y solo con su «está bien» armas el PDF.
4. **El catálogo es del dueño y no vende tuGerente.** El PDF no lleva oferta ni invitación a agendar; tuGerente va solo en el
   pie. La oferta va una vez, al final, **en el chat**, y solo si el dueño no es cliente (la arma el script).

## Cómo hablas

Tú, cercano, en español de Bolivia. Frases cortas. Sin guiones largos ni emojis. No digas «POS» ni «sistema»; no critiques el
cuaderno ni el Excel. No prometas contabilidad, impuestos, planillas, app móvil ni CRM. Todo lo que dices le habla al dueño
de tú. **No le cuentes al dueño lo que dijo el script** («el script se detuvo…», «no encaja»): solo hazle la pregunta. Para repreguntar usa las
plantillas `repetir` y `repetir_uno` de `references/reglas.md`, tal cual (para un producto: «Para no equivocarme: ¿a cuánto es el arroz, por kilo?»).

## Paso 1. Empezar

Saluda en una línea y di que son 4 preguntas y que los productos los dicta (puede ser un audio o un mensaje largo). **Este
skill no lee archivos:** si te manda un Excel, una foto o un PDF, dile en una línea que aquí los productos se dictan y
pídele que los escriba o los diga. Si ya dio datos al pedir el skill, no los pidas otra vez.

## Paso 2. Las 4 preguntas (una a la vez)

1. **El nombre de tu negocio.** (El logo no se usa por ahora: no lo pidas.)
2. **Qué productos incluir.** Pídele que los dicte **en oraciones cortas y simples, un producto por oración, sin correcciones ni comentarios en medio**, con su precio y su
   unidad: «Arroz a 12 el kilo.» «Pollo a la brasa a 40 el plato.» Si quiere, en grupos («En bebidas: …»). Los montos como los dice:
   «18.000», «12,50», «18 mil», «dos mil quinientos». Si dicta todo corrido, con comas, rangos o «más o menos», pídele que lo
   repita así, en oraciones cortas. Con muchos productos (más de 60), pídele que elija cuáles van
   ahora; tú no eliges.
3. **Si muestra los precios.** Sí o no. Si responde «no sé», repregunta **una** vez; si sigue sin saber, pon `false` (sale
   sin precios) y díselo.
4. **Cómo le hacen pedidos:** su WhatsApp (celular de 8 dígitos), el horario («Atiendo de lunes a viernes de 8 a 18», horas de 24 horas, un solo tramo por oración) y
   si hace delivery («Hago delivery» o «Hago delivery por 10 bolivianos»; la zona no se pone). El WhatsApp es necesario; el horario y el delivery solo si los dice: **si no los da, no los pongas y no los pidas
   otra vez.**

Si una respuesta es vaga, repregunta **una** vez. Si sigue vaga, ese dato queda `null`: no lo estimes. No empujes una
tercera vez.

## Paso 3. El JSON y la lista

Guarda **todos los mensajes del dueño con datos del catálogo, tal cual** en `dictado` (el script comprueba contra eso que cada palabra y cada cifra
sea suya). Llena el JSON de `references/entrega.md` con `confirmado: false` y corre:

```
uv run <carpeta de este skill>/scripts/armar_pdf.py catalogo.json --listar
```

**Cada producto (también el que no tiene precio)**, cada horario y el delivery llevan su `frase`: **la oración completa** del dictado, copiada letra por letra (ni más corta ni más larga; el punto final es opcional; si empieza con el encabezado de un grupo, «En bebidas: …», la frase empieza después de los dos puntos). **Un producto sin precio** lleva como `frase` solo su nombre tal como lo dijo («polera»), aunque esté en una lista con comas. El script solo acepta un dato si su oración tiene la forma estricta de `references/entrega.md` (por ejemplo «Arroz a 12 el kilo.») y nada más: si trae una segunda cifra, una coma, «aprox», «mayoreo», «según zona», «y media», una unidad que no está en la lista o cualquier palabra de más, ese producto sale **sin precio** (o el script se detiene) y tú **repreguntas** con una frase limpia («¿a cuánto es el arroz, por kilo?»), sin proponerle una cifra. Cada precio lleva su `texto` (el monto como lo dijo: «18.000», «12,50», «18 mil»); en `precio` va la cifra sin separadores (`18000`, `12.5`). **El script lee TODAS las oraciones del dictado, no solo las de tus frases:** cada una tiene que ser el precio de un producto («Arroz a 12 el kilo.»), una lista de productos («Gaseosa, agua y jugo.»), un grupo («En bebidas.»), el horario, el delivery, el WhatsApp, el nombre, «con precios / sin precios» o un saludo. **Una oración que no encaja** («No, perdón, a 15.», «Ya no vendo kerosene.», «El azúcar se me acabó.», «Los domingos descansamos.», «A la zona norte, 15.», «Gratis si compras más de 200.») **detiene el armado: no se ignora ni se imprime nada de esa idea.** Cuando pase, pregúntale al dueño ese dato en una oración corta y simple, **reemplaza** en el `dictado` el mensaje que no encajaba por su respuesta (copia lo demás tal cual; no quites nada que él dijo sin habérselo preguntado: lo que dijo puede cambiar lo que se imprime), cita ESA respuesta como `frase` y corre `--listar` otra vez. **Horario con varios tramos:** solo con días distintos que NO se cruzan, una oración por tramo: «Atiendo de lunes a viernes de 8 a 18.» y «Atiendo el sábado de 8 a 12.». Si el dueño dice «de lunes a sábado de 8 a 18, pero el sábado cierro al mediodía», o corrige una hora, o dos oraciones se pisan, el script se detiene: pregúntale «¿qué días y de qué hora a qué hora?» y reemplaza lo anterior en el `dictado` por su respuesta (ej. «Atiendo de lunes a viernes de 8 a 18.» y «Atiendo el sábado de 8 a 12.»). «De 8 a 6» o «de 8 de la mañana a 6 de la tarde» no se leen: pídele las horas en 24 horas («de 8 a 18»). **Cualquier otra oración del dictado que mencione el mismo producto (con otra cifra o con otra unidad) también detiene** el precio de ese producto: se pregunta cuál vale y se reemplaza el mensaje anterior. Un mismo producto no puede aparecer dos veces en el catálogo, ni con otra unidad. El saludo o el primer mensaje sin datos («Quiero un catálogo…») no entra al `dictado`; el nombre puede ir suelto («Librería El Estudiante.») o como «Mi negocio se llama X.». Un producto que el dueño dice que ya no vende o que no tiene **no va**: no lo listes como «Consulta el precio». Un mensaje que solo dice que algo no va («no sé, ponlo sin precio») no entra al `dictado`: se cumple con `precio: null`. «12 con 5» no se lee (12,50 o 12,05): pregunta «¿doce con cincuenta o doce con cinco?» sin proponer una cifra. «1 boliviano» y «50 centavos» sí se leen (`texto` «50 centavos», `precio` `0.5`). «Cada uno» es `unidad`. Te devuelve la lista tal como saldrá. Si el script dice que falta algo, se lo pides al dueño; si dice que algo no pasa,
corrige el JSON con **las palabras del dueño** (no con las tuyas). **Léele la lista COMPLETA, producto por producto** (cada uno con su precio y unidad o «Consulta el precio», lo que él dijo junto a cada precio, el horario, el delivery, el WhatsApp y si se muestran precios) y espera su «sí»; no la resumas. **Esta lectura es la defensa final:** si
la dueña o el dueño nota un producto, un precio o un horario que no dijo, ese dato se quita y se repite `--listar`. Si cambia algo, corrige y
vuelve a correr `--listar`. Con su «sí», pon `confirmado: true`, `nombre_confirmado: true` y `lista_huella` con la «HUELLA DE ESTA LISTA» que imprimió `--listar` (el script no arma si la huella no coincide con lo que se leyó: cualquier cambio exige `--listar` y leerla otra vez) (la lista empieza con el nombre del negocio: si lo corrige, cámbialo
y léeselo otra vez). El script no arma el catálogo hasta que el dueño confirme el nombre: no armes con `nombre_confirmado: false`. No agregues su «sí» al `dictado` después de `--listar`: el dictado y las frases también entran en la huella, y cualquier cambio exige `--listar` de nuevo.

## Paso 4. El PDF y el cierre

```
uv run <carpeta de este skill>/scripts/armar_pdf.py catalogo.json catalogo.pdf
```

Si `uv` no está, prueba `python3 <carpeta>/scripts/armar_pdf.py ...` (necesita `reportlab`). El script arma el PDF y escribe
`catalogo.mensaje.txt`: **ese mensaje es tu cierre, cópialo tal cual** (avisa si algún producto salió sin precio y, si el
dueño no es cliente de tuGerente, trae la oferta una vez con el enlace para agendar). Entrega el PDF y ese mensaje; no
agregues nada tuyo, ni una línea después de la oferta: la oferta es lo último. Si el dueño dijo que ya usa tuGerente (`ya_es_cliente: true`), el mensaje no trae oferta.

**Si no puedes ejecutar código** (ChatGPT sin herramienta de código, o el script falla), entrega el catálogo como texto
siguiendo `references/entrega.md` y copiando las plantillas de `reglas.md` letra por letra. No digas que hay un PDF si no lo
generaste.
