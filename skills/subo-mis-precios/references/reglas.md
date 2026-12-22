# Las preguntas, la cuenta y el color de «¿Subo mis precios?»

El aumento, las ventas que puedes perder, el peso del dólar y el color **no los elige la IA**: salen de las cifras del
dueño y de esta página. Con código, lo hace `scripts/armar_pdf.py` (corre `--calcular` antes de entregar). Sin código
(ChatGPT sin Python), aplica la misma cuenta a mano, con el costo de reponer sin redondear y los precios a dos decimales. Los límites son una guía general, no
una norma.

## Cómo se pregunta
El dueño puede dar un producto o un grupo de productos (por ejemplo, «los tornillos»). De cada uno hace falta lo que
**él dice**; tú no estimas ni calculas nada.

1. **Cifras en bolivianos o en dólares:** van tal cual las dijo, como número (6,96 se escribe 6.96). Si dice «unos»,
   «como», «más o menos», «cerca de» o «aprox.» junto a **su cifra** («unos 18 mil»), es esa cifra y va marcada como
   aproximada, sin repreguntar. Si dice que no la sabe bien («no sé, quizás 50») y lo confirma como
   aproximación, también va marcada como aproximada y el resultado lo dice. Si sigue en «no sé», ese dato queda `null` («revisar»); no
   empujes una tercera vez.
2. **Qué parte del costo se mueve con el dólar:** un número de 0 a 100. «Todo importado» es 100, «nada» es 0, «la mitad»
   es 50, «un cuarto» 25, «tres cuartos» 75, «un tercio» 33,33 (aproximado, no lo redondees a 33). Si el dueño conoce lo que le cuesta en dólares,
   da `costo_usd` y no hace falta la parte (es 100).
3. **Cómo se leen los montos** (Bolivia: punto de miles, coma decimal): «18.000» es 18000, «12,50» es 12.5, «1.250,50» es
   1250.5, y no se repregunta. También «18 mil», «18mil», «dieciocho mil», «dos mil quinientos», «mil», «2 millones», «un
   millón», con o sin «Bs», «Bs.» o «bolivianos». Ambiguo (repregunta una vez, sin proponer cifra): punto con 1 o 2 cifras
   («12.50», «1.5»), coma con 3 («0,500», «12,500»), «18 mil y algo», «1,5 mil», «12 50», «12bs50». Nunca conviertas ni
   redondees tú.
4. **Competencia, clientes y última alza:** se hacen con sus opciones a la vista (tabla de abajo). Si responde con otra
   cifra («cobra 110»), pídele que elija una opción: tú no comparas.

## Lo que se pregunta (6 preguntas más la del dólar)

| # | Pregunta | Dónde va en el JSON |
|---|---|---|
| 1 | ¿Qué productos o grupos quieres subir y a cuánto los vendes hoy? | `productos[].nombre`, `productos[].precio_bs` |
| 2 | ¿Cuánto te costó cada uno la última vez que lo compraste? (o cuánto cuesta en dólares) | `productos[].costo_bs` o `productos[].costo_usd` |
| 3 | De ese costo, ¿qué parte se mueve con el dólar? (importado, insumos que suben con el tipo de cambio) | `productos[].parte_dolar_pct` |
| 4 | ¿A qué dólar compraste y a cuál repones hoy? (Bs por USD) | `dolar.compra_bs`, `dolar.repone_bs` |
| 5 | Lo que no depende del dólar (transporte, proveedor nacional), ¿subió? ¿cuánto? | `otra_alza_pct` (0 si no subió) |
| 6 | ¿Cuánto cobra tu competencia, comparado contigo? | `respuestas.competencia` |
| 7 | ¿Qué tan fieles son tus clientes? | `respuestas.fieles` |
| 8 | ¿Cuándo subiste tus precios por última vez? | `respuestas.ultima_alza` |

Hasta 8 productos o grupos por diagnóstico. Si no depende del dólar nada de lo que vende (parte 0 en todos), no se
pregunta el dólar.

## Las tres respuestas con opciones
Cada pregunta se hace con sus opciones a la vista. El número es el peso en el riesgo.

| Clave | Código: etiqueta → peso |
|---|---|
| `competencia` (¿cuánto cobra tu competencia comparado contigo?) | `mas_barata`: Cobra menos que tú → 2. `parecida`: Cobra parecido → 1. `mas_cara`: Cobra más que tú → 0. `no_hay`: No tienes competencia cerca → 0 |
| `fieles` (¿qué tan fieles son tus clientes? Si subes, ¿se quedan?) | `muy`: Muy fieles: casi todos se quedan → 0. `algo`: Algo fieles: unos se van → 1. `poco`: Poco fieles: se van por precio → 2 |
| `ultima_alza` (¿cuándo subiste tus precios por última vez?) | `menos_3_meses`: Hace menos de 3 meses → 1. `de_3_a_12_meses`: Hace entre 3 y 12 meses → 0. `mas_12_meses`: Hace más de un año, o nunca → 0 |

## La cuenta (de cada producto o grupo)
Con `P` precio de hoy, `c0` lo que te costó la última vez, `p` la parte atada al dólar (0 a 1), `dc` el dólar al que
compraste, `dr` el dólar al que repones hoy y `o` lo que subió lo que no es dólar (0 a 1):

1. **Costo de reponer** `c1 = c0 × ((1 − p) × (1 + o) + p × dr / dc)`, **sin redondear** (cifra exacta; con productos de centavos,
   0,1955 no es 0,20). Si pone `costo_usd`: `c0 = costo_usd × dc` y `c1 = costo_usd × dr`, también exactos. Solo se redondean
   al imprimir, y con los decimales que hagan falta para que la cifra impresa no contradiga el precio, el aumento ni el color
   (2 casi siempre; 3 o 4 con precios de centavos).
2. **Si `P` no pasa de `c0`** (menor o igual: con precio igual al costo tampoco hay ganancia): hoy no te deja ganancia; no hay aumento que calcular («sin ganancia»).
3. **Aumento que mantiene lo que te queda de cada venta** `a = c1 / c0 − 1`. Si `a` es menor que el límite de abajo
   (3 %) **y `P` es mayor que `c1`** (el precio de hoy ya cubre lo que cuesta reponer), «no hace falta subir»: el precio nuevo es el de
   hoy (nunca se baja un precio). Lo mismo si `P` ya cubre `c1` y el precio nuevo, redondeado a centavos, no pasa de `P` (precios de
   centavos: el aumento no llega a un centavo; frase aparte, «sin_alza_centavo»). Si `a` es menor que el límite pero `P` no pasa de `c1`, el producto sube (aunque el alza sea chica):
   nunca sale verde «no necesitas subir» con un precio que no cubre reponer.
4. **Precio nuevo** `P1 = P × c1 / c0`, redondeado a 2 decimales (si `P` no cubre `c1` y el redondeo lo deja en `P` o menos, `P1 = P + 0,01`).
   Si el precio, en centavos enteros, sube más de un punto porcentual distinto del aumento, la nota lo dice («sube_centavos»).
5. **Ventas que puedes perder** `x = (P1 − P) / (P1 − c1)`: lo que puedes dejar de vender de ese producto antes de que
   subir deje de convenir, frente a no subir y reponer a `c1`. Si `P − c1` no es positivo (sin subir pierdes plata en
   cada venta), no hay tope y se dice con palabras.
   Con tramos, el tope del precio **de esta semana** `Pt` es menor: `xt = (Pt − P) / (Pt − c1)`; el resultado dice los dos.
   El color usa `x` (el precio nuevo completo, adonde llegas al final); `xt` solo se informa.
   **El primer tramo no cambia de tamaño:** si `Pt` queda por debajo de `c1`, la
   nota del producto dice «Con el precio de esta semana todavía no cubres lo que cuesta reponer: el precio nuevo sí lo cubre.» Hoy en rojo
   el primer paso del segundo tramo es «sube otro tramo igual y vuelve a mirar tus ventas», no «sube al precio nuevo».
   Si `Pt` queda igual a `P` (el tramo redondea a cero), no se anuncia ajuste a los clientes.
6. **Peso del dólar** en el aumento de tu costo: `D = c0 × p × (dr / dc − 1)` y `T = c1 − c0`; peso = `D / T`. Si `D` no es
   positivo, el dólar no empuja el aumento. En la lista entera se suma una unidad de cada producto.
   Las frases «con el dólar…» y «por el aumento del dólar» (veredicto y mensaje a los clientes) solo salen si el dólar explica
   al menos 20 % del aumento de ese producto (`dolar_material_pct`); por debajo, el dólar no es la razón y no se nombra.

## El color
Del riesgo de subir (peso de `competencia` + `fieles` + `ultima_alza`) y de dos modificadores del producto:

- Riesgo 0 a 1: **verde**. Riesgo 2 a 3: **amarillo**. Riesgo 4 a 5: **rojo**.
- Si el aumento `a` es de 20 % o más, el color es **al menos amarillo** (un salto grande se hace por tramos).
- Si lo que puedes perder `x` es menos de 15 %, el color **baja un nivel** (verde a amarillo, amarillo a rojo).
- Si falta una de las tres respuestas, el color **no pasa de amarillo** y se dice qué falta.
- «No hace falta subir» es verde. «Sin ganancia» es rojo.
- El color general es el peor de los productos con color. Si todos son «no hace falta subir», el título es el de «verde
  sin alza».
- **Tramos:** el precio de esta semana sube una parte del aumento: verde 100 %, amarillo 50 %, rojo 25 %. El resto, después
  de siete días de ventas que aguanten. Precio de esta semana `Pt = P + (P1 − P) × tramo`, redondeado a 2 decimales.
- Hay veredicto si hay al menos un producto con todos sus datos (y, si depende del dólar, el dólar de compra y de
  reponer; si no es todo en dólares, lo que subió fuera del dólar). Si no, «no se puede evaluar»: sin veredicto, sin
  oferta y el primer paso es conseguir los datos.

```json
{
  "umbrales": {"sin_alza_pct": 3, "alza_grande_pct": 20, "colchon_chico_pct": 15, "riesgo_verde_max": 1,
               "riesgo_amarillo_max": 3, "dias_prueba": 7, "max_productos": 8, "dolar_material_pct": 20},
  "tramos": {"verde": 100, "amarillo": 50, "rojo": 25},
  "rangos": {"precio_bs": [0.01, 1000000000], "costo_bs": [0.01, 1000000000], "costo_usd": [0.01, 1000000],
             "parte_dolar_pct": [0, 100], "dolar": [0.01, 1000], "otra_alza_pct": [-90, 300]},
  "opciones": {
    "competencia": {"etiqueta": "Tu competencia", "dato": "cuánto cobra tu competencia comparado contigo",
      "como": "mira el precio de dos o tres competidores cercanos para tus productos y fíjate si cobran menos, parecido o más que tú.",
      "opciones": {"mas_barata": ["Cobra menos que tú", 2, "tu competencia cobra menos"],
                   "parecida": ["Cobra parecido", 1, "tu competencia cobra parecido"],
                   "mas_cara": ["Cobra más que tú", 0, ""],
                   "no_hay": ["No tienes competencia cerca", 0, ""]}},
    "fieles": {"etiqueta": "Tus clientes", "dato": "qué tan fieles son tus clientes",
      "como": "piensa en la última vez que subiste un precio y anota cuántos de tus clientes de siempre siguieron comprando.",
      "opciones": {"muy": ["Muy fieles: casi todos se quedan", 0, ""],
                   "algo": ["Algo fieles: unos se van", 1, "tus clientes son algo fieles"],
                   "poco": ["Poco fieles: se van por precio", 2, "tus clientes son poco fieles"]}},
    "ultima_alza": {"etiqueta": "Tu última alza de precios", "dato": "cuándo subiste tus precios por última vez",
      "como": "busca en tus registros o en tu lista de precios la fecha del último cambio.",
      "opciones": {"menos_3_meses": ["Hace menos de 3 meses", 1, "subiste tus precios hace menos de 3 meses"],
                   "de_3_a_12_meses": ["Hace entre 3 y 12 meses", 0, ""],
                   "mas_12_meses": ["Hace más de un año, o nunca", 0, ""]}}
  },
  "datos": {
    "precio_bs": ["a cuánto vendes hoy", "mira tu lista de precios o tu última venta y anota a cuánto vendes hoy ese producto."],
    "costo": ["lo que te costó la última vez", "mira tu última factura o nota de compra y anota cuánto pagaste por unidad."],
    "costo_usd": ["lo que te costó la última vez, en dólares", "mira tu última factura de importación y anota cuántos dólares pagaste por unidad."],
    "parte_dolar_pct": ["qué parte de su costo se mueve con el dólar", "pregúntale a tu proveedor si te sube el precio cuando sube el dólar, y anota qué parte, de 0 a 100."],
    "dolar_compra": ["a qué dólar compraste", "mira en tu factura o nota de compra a cuánto estaba el dólar, en bolivianos por dólar, cuando compraste."],
    "dolar_repone": ["a qué dólar repones hoy", "pregúntale a tu proveedor a qué dólar te vende hoy, en bolivianos por dólar."],
    "otra_alza": ["cuánto subió lo que no depende del dólar", "pregunta a tus proveedores nacionales y a quien te transporta cuánto subieron sus precios, o anota que no subió."]
  }
}
```

## Lo que escribe el script (plantillas)

**Todo el texto del PDF lo escribe el script**, desde estas plantillas; la IA no escribe ninguna frase. Solo llena campos
estructurados (`perfil`, `productos`, `dolar`, `respuestas`, `negocio`). Sin script (ChatGPT sin código), tú escribes el
texto con estas mismas frases, tal cual y sin agregar nada.

- **Resumen (sección 1):** las plantillas de «resumen» del bloque de abajo (con rubro y ciudad: «Gracias por contarme de tu negocio de <rubro> en <ciudad>.»), «Me contaste que <quién> te ayuda en el negocio.» si hay `quien`, y «Revisé <n> producto(s) o grupo(s).» El rubro sale solo si el dueño lo confirmó.
- **Tabla (sección 2):** una fila por cada dato global (dólar de compra, dólar de reponer, lo que subió fuera del dólar,
  competencia, clientes, última alza) y una por producto: su color y, en la nota, el aumento, el costo de reponer, las
  ventas que puedes perder, el peso del dólar y el precio de esta semana.
- **Veredicto (sección 3):** título según el color; texto con cuántos productos necesitan subir, cuáles por color y con
  qué motivo, y lo que quedó en revisar. Debajo, el peso del dólar y lo que pesa en el riesgo.
- **Primer paso (sección 4):** poner el precio de esta semana, siete días de ventas, el siguiente tramo; y el mensaje
  para los clientes, escrito con las cifras de la tabla.
- **Sin veredicto:** la sección 4 se llama «Tus primeros pasos»: «Aún no me diste estos datos; con ellos te doy el
  veredicto:», un renglón por dato con la columna «como» de arriba, y «Cuando los tengas, vuelve a hacer el diagnóstico.»

- **Cifras aproximadas («cerca de»):** toda cifra impresa que viene de algo que el dueño dio como aproximado sale precedida de
  «cerca de»: el precio o lo que le costó, si ese dato es el aproximado; el aumento, el precio nuevo, el de esta semana, las ventas que
  puede perder y el peso del dólar, si cualquier dato de esa cuenta lo es (el dólar y lo que subió también cuentan). Va igual en el
  mensaje a los clientes («cerca de Bs 116,10 (antes cerca de Bs 100)»).

```json
{
  "aprox_marca": "cerca de {x}",
  "titulos": {
    "verde": "Subir te conviene y el riesgo es bajo",
    "amarillo": "Conviene subir, por tramos y vigilando tus ventas",
    "rojo": "No subas todo de golpe",
    "verde_sin_alza": "Por ahora no necesitas subir",
    "sin_ganancia": "Primero deja ganancia sobre lo que te costó",
    "con_sin_ganancia": "Conviene subir, pero antes deja ganancia sobre lo que te costó en algún producto"
  },
  "leyenda": "Verde: subir te conviene y el riesgo es bajo, o no hace falta subir. Amarillo: conviene subir, por tramos y vigilando tus ventas. Rojo: no subas todo de golpe, o primero deja ganancia sobre lo que te costó. No se puede evaluar: falta un dato necesario. Los límites son una guía general, no una norma.",
  "sin_veredicto": {"titulo": "Faltan datos para darte el veredicto",
                    "texto": "Con lo que me contaste todavía no alcanza para decirte si subir tus precios. Abajo está cómo conseguir cada dato.",
                    "intro": "Aún no me diste estos datos; con ellos te doy el veredicto:",
                    "cierre": "Cuando los tengas, vuelve a hacer el diagnóstico."},
  "resumen": {
    "completo": "Gracias por contarme de tu negocio de {rubro} en {ciudad}.",
    "solo_rubro": "Gracias por contarme de tu negocio de {rubro}.",
    "solo_ciudad": "Gracias por contarme de tu negocio en {ciudad}.",
    "ninguno": "Gracias por contarme cómo va tu negocio.",
    "quien": "Me contaste que {quien} te ayuda en el negocio."
  },
  "resumen_n_uno": "Revisé 1 producto o grupo.",
  "resumen_n": "Revisé {n} productos o grupos.",
  "faltas": {
    "falta": "Falta: {dato}",
    "no_numero": "No pude leer la cifra de {dato}: escríbela con números",
    "ambiguo": "La cifra de {dato} no quedó clara: escríbela con punto para los miles y coma para los decimales",
    "cero": "Con 0 en {dato} no se puede calcular: escribe la cifra real",
    "negativo": "La cifra de {dato} no puede ser negativa: escríbela sin signo",
    "grande": "La cifra de {dato} es demasiado grande para calcular: revísala",
    "rango": "La cifra de {dato} no es válida: va de {lo} a {hi}",
    "sin_productos": "Tus productos: anota qué productos o grupos quieres subir, a cuánto los vendes y cuánto te costaron.",
    "renglon": "{etiqueta}, {dato}: {como}",
    "producto_generico": "Producto {n}"
  },
  "fila": {
    "dolar_compra": ["El dólar al que compraste", "Dijiste: {v} por dólar"],
    "dolar_repone": ["El dólar al que repones hoy", "Dijiste: {v} por dólar"],
    "otra_alza": ["Lo que subió y no es el dólar", "Dijiste: subió {v}"],
    "otra_alza_cero": ["Lo que subió y no es el dólar", "Dijiste: no subió"],
    "otra_alza_baja": ["Lo que subió y no es el dólar", "Dijiste: bajó {v}"],
    "dijiste": "Lo que dijiste",
    "aprox": ". Aproximado, lo que dijiste",
    "falta": "Falta: {dato}"
  },
  "item": {
    "sube": "Sube {a}: de {P} a {P1}.",
    "sube_centavos": "Sube {a}: de {P} a {P1} (en el precio se ve como {r}, porque el precio va en centavos enteros).",
    "costo": "Costo de reponer: {c1} (lo que te costó la última vez: {c0}).",
    "perder": "Puedes perder hasta {x} de tus ventas de este producto y aun así te conviene subir.",
    "perder_tramo": "Con el precio de esta semana puedes perder hasta {xt} de tus ventas de este producto y aun así te conviene; con el precio nuevo completo, hasta {x}.",
    "perder_tramo_igual": "Con el precio de esta semana el precio no cambia (el primer tramo es muy chico); con el precio nuevo completo puedes perder hasta {x} de tus ventas de este producto y aun así te conviene subir.",
    "sin_tope": "Si no subes, cada venta te deja pérdida o nada: subir te conviene aunque vendas menos.",
    "peso": "Del aumento de tu costo, {peso} viene del dólar.",
    "peso_todo": "Todo el aumento de tu costo viene del dólar.",
    "peso_no": "El dólar no empuja el aumento de este producto.",
    "peso_compensa": "El dólar sube el costo de este producto, pero lo demás que bajó lo compensa: no hay un peso del dólar que calcular.",
    "semana": "Precio para esta semana: {Pt}.",
    "semana_tramo": "Precio para esta semana: {Pt} (primer tramo: {f} del aumento).",
    "semana_tramo_centavos": "Precio para esta semana: {Pt} (primer tramo: {f} del aumento; en centavos enteros, {r}).",
    "semana_igual": "Precio para esta semana: {Pt}. El precio no cambia: el primer tramo ({f} del aumento) no llega a un centavo.",
    "tramo_no_cubre": "Con el precio de esta semana todavía no cubres lo que cuesta reponer: el precio nuevo sí lo cubre.",
    "sin_alza": "Costo de reponer: {c1} (lo que te costó la última vez: {c0}). Casi no cambió: por ahora no necesitas subir este precio.",
    "sin_alza_centavo": "Costo de reponer: {c1} (lo que te costó la última vez: {c0}): subió {a}. Tu precio ya lo cubre y subirlo no llega ni a un centavo: por ahora no necesitas subir este precio.",
    "sin_alza_igual": "Costo de reponer: {c1} (lo que te costó la última vez: {c0}). No cambió: por ahora no necesitas subir este precio.",
    "sin_alza_baja": "Costo de reponer: {c1} (lo que te costó la última vez: {c0}). Tu costo bajó: por ahora no necesitas subir este precio.",
    "sin_ganancia": "Hoy tu precio ({P}) no te deja ganancia sobre lo que te costó ({c0}).",
    "aprox": "Aproximado, lo que dijiste: {campos}.",
    "campos": {"precio": "el precio", "costo": "lo que te costó", "parte": "la parte del dólar"},
    "falta": "Falta: {datos}."
  },
  "veredicto": {
    "necesitan": "Con {con_dolar}lo que cuesta reponer, {n} de tus {t} productos necesitan un aumento para que te siga quedando lo mismo de cada venta.",
    "necesitan_todos": "Con {con_dolar}lo que cuesta reponer, tus {t} productos necesitan un aumento para que te siga quedando lo mismo de cada venta.",
    "necesita_n": "Con {con_dolar}lo que cuesta reponer, 1 de tus {t} productos necesita un aumento para que te siga quedando lo mismo de cada venta.",
    "necesita_uno": "Con {con_dolar}lo que cuesta reponer, tu producto necesita un aumento para que te siga quedando lo mismo de cada venta.",
    "ninguno": "Con lo que cuesta reponer hoy, ninguno de los productos que pude evaluar necesita un aumento ahora.",
    "solo_perdida": "Hoy tu precio no te deja ganancia sobre lo que te costó en {lista}: sube primero ese precio por encima de lo que te costó.",
    "ninguno_uno": "Con lo que cuesta reponer hoy, tu producto no necesita un aumento ahora.",
    "con_dolar": "el dólar y ",
    "verdes": "Para {lista}: sube ya, el riesgo es bajo.",
    "amarillos": "Para {lista}: sube por tramos y mira tus ventas entre un tramo y otro.",
    "rojos": "No subas de golpe el precio de {lista}: empieza con un tramo chico y mira tus ventas.",
    "sin_ganancia": "Hoy tu precio no te deja ganancia sobre lo que te costó en {lista}.",
    "sin_alza": "En {lista} no hace falta subir por ahora.",
    "revisar": "Quedó en revisar {lista}: aún no me diste todos sus datos.",
    "revisar_cifra": "Quedó en revisar {lista}: una de sus cifras no se pudo usar (la razón está en la tabla).",
    "riesgo_falta": "Me falta saber {lista}.",
    "riesgo_falta_tope": "Me falta saber {lista}: mientras tanto, el color no pasa de amarillo."
  },
  "detalle": {
    "peso": "El dólar en tu aumento: contando una unidad de cada producto, {peso} del aumento de tu costo viene del dólar y el resto, de lo demás que subió.",
    "peso_todo": "El dólar en tu aumento: contando una unidad de cada producto, todo el aumento de tu costo viene del dólar.",
    "peso_no": "El dólar no está empujando tu costo de reponer: el dólar al que repones no es más alto que el de tu compra.",
    "peso_compensa": "El dólar sí sube tu costo de reponer, pero lo demás bajó y lo compensa: no puedo darte un peso del dólar.",
    "riesgo": "Lo que pesa en el riesgo de subir: {lista}.",
    "riesgo_bajo": "Con lo que me contaste de tu competencia y tus clientes, subir tiene poco riesgo.",
    "riesgo_bajo_aumento": "Tu competencia y tus clientes no suman riesgo: el color sale del tamaño del aumento y de cuántas ventas puedes perder.",
    "tramos": "Los tramos: en verde subes todo el aumento de una vez; en amarillo, {t_amarillo} del aumento primero; en rojo, {t_rojo} primero. Entre un tramo y otro, mira {dias} días cuánto vendes."
  },
  "motivos": {
    "sin_ganancia": "hoy tu precio no te deja ganancia sobre lo que te costó",
    "alza_grande": "el aumento necesario es de {alza_grande} o más",
    "colchon_chico": "puedes perder pocas ventas antes de que deje de convenir"
  },
  "primer_paso": {
    "base": "Esta semana, pon en cada producto el «Precio para esta semana» de la tabla{avisa}. Durante {dias} días, mira cuánto vendes de cada producto{regla}.",
    "base_cliente": "Esta semana, pon en cada producto el «Precio para esta semana» de la tabla{avisa}. Durante {dias} días, mira en tus reportes de tuGerente cuánto vendes de cada producto{regla}.",
    "regla_perder": ": mientras no pierdas más que lo que dice «Puedes perder hasta» para el precio que tengas puesto, subir te conviene",
    "avisa": " y avísales a tus clientes con el mensaje de abajo",
    "tramos": "En los productos con tramos, cuando pasen los {dias} días y tus ventas aguanten, sube al precio nuevo de la tabla.",
    "tramos_otros": "En los demás productos con tramos, cuando pasen los {dias} días y tus ventas aguanten, sube al precio nuevo de la tabla.",
    "tramos_rojo": "En los productos en rojo, cuando pasen los {dias} días y tus ventas aguanten, sube otro tramo igual y vuelve a mirar tus ventas.",
    "solo_perdida": "Esta semana, sube el precio de {lista} por encima de lo que te costó y define cuánto quieres que te quede de cada venta. Cuando lo hagas, vuelve a hacer este diagnóstico.",
    "sin_alza": "Esta semana, no cambies tus precios. Cuando repongas, anota a qué precio compras{y_dolar}, para volver a hacer este cálculo si cambian.",
    "y_dolar": " y a qué dólar",
    "tramo_cero": "Esta semana el precio de {lista} se queda igual: el primer tramo no llega a un centavo.",
    "sin_ganancia": "Antes de subir el precio de {lista}: hoy esos precios no te dejan ganancia, así que define cuánto quieres que te quede de cada venta.",
    "sin_ganancia_uno": "Antes de subir el precio de {lista}: hoy ese precio no te deja ganancia, así que define cuánto quieres que te quede de cada venta."
  },
  "mensaje": {
    "titulo": "Mensaje para tus clientes (cópialo y mándalo por WhatsApp):",
    "intro_uno_dolar": "Hola, les avisamos que ajustamos el precio de un producto por el aumento del dólar y de lo que nos cuesta reponerlo. Desde esta semana el precio es:",
    "intro_uno": "Hola, les avisamos que ajustamos el precio de un producto por lo que nos cuesta reponerlo. Desde esta semana el precio es:",
    "intro_dolar": "Hola, les avisamos que ajustamos los precios de algunos productos por el aumento del dólar y de lo que nos cuesta reponerlos. Desde esta semana los precios son:",
    "intro": "Hola, les avisamos que ajustamos los precios de algunos productos por lo que nos cuesta reponerlos. Desde esta semana los precios son:",
    "linea": "- {nombre}: {Pt} (antes {P})",
    "cierre": "Gracias por seguir con nosotros.",
    "sin_nombres": "Para escribir el mensaje a tus clientes con los nombres de tus productos, vuelve a hacer el diagnóstico y confirma cómo se llaman."
  },
  "cierre": {
    "verde": "Repite este diagnóstico cuando cambie el dólar o lo que te cuesta reponer, y tus precios seguirán a la par de tu costo.",
    "verde_sin_alza": "Repite este diagnóstico cuando suba el dólar o lo que te cuesta reponer.",
    "amarillo": "Cuando termines los tramos, repite este diagnóstico con tus precios nuevos y verás cuánto te queda de cada venta.",
    "rojo": "Empieza por el primer tramo, mira tus ventas durante {dias} días y repite este diagnóstico.",
    "rojo_falta": "Repite este diagnóstico cuando tengas claro {lista}.",
    "sin_ganancia": "Repite este diagnóstico cuando tu precio ya te deje ganancia sobre lo que te costó."
  }
}
```

## Textos del Excel

Los usa el script al armar la hoja «Lista de precios»; sin código no hay Excel. Una celda con una cifra aproximada, o calculada con una, muestra «cerca de …» en su formato (el valor sigue siendo un número) y el ancho de su columna crece lo que ocupa.

```json
{
  "excel": {
    "hoja": {
      "nombre": "Lista de precios",
      "titulo": "¿Subo mis precios? Tu lista de precios nueva",
      "enc": {"producto": "Producto o grupo", "precio": "Precio actual (Bs)", "costo": "Costo de tu última compra (Bs)",
              "parte": "Parte del costo atada al dólar", "reponer": "Costo de reponer (Bs)", "aumento": "Aumento sugerido",
              "nuevo": "Precio nuevo (Bs)", "semana": "Precio para esta semana (Bs)", "perder": "Ventas que puedes perder con el precio nuevo", "perder_semana": "Ventas que puedes perder con el precio de esta semana", "aviso": "Aviso"},
      "entradas": {"dolar_compra": "Dólar al que compraste (Bs por USD)", "dolar_repone": "Dólar al que repones hoy (Bs por USD)",
                   "otra_alza": "Lo que subió y no es el dólar",
                   "otra_alza_nota": "Lo que no depende del dólar (transporte, proveedor nacional). 0 % si no subió."},
      "valores": {"sin_ganancia": "sin ganancia", "no_sube": "no sube", "sin_tope": "sin tope"}
    },
    "pasos": [
      "Revisa las celdas amarillas: son lo que me contaste. Cambia lo que haya cambiado.",
      "Mira las celdas grises: se calculan solas. «Precio nuevo» es el que mantiene lo que te queda de cada venta, y «Precio para esta semana» es el primer tramo.",
      "Si algo dice «revisar», falta ese dato: escríbelo, y lo que depende de él se calcula solo.",
      "El tramo de «Precio para esta semana» (todo, la mitad o un cuarto del aumento) lo fijó el diagnóstico con tus respuestas sobre competencia y clientes; si cambias las celdas amarillas, el aumento se recalcula pero ese tramo no. Para otro tramo, vuelve a hacer el diagnóstico."
    ],
    "hasta_donde": [
      "Este Excel te ayuda a decidir con tus propios números: el aumento, el precio nuevo y cuántas ventas puedes perder antes de que deje de convenir.",
      "Los totales, que salen solo cuando todos los productos se pudieron calcular, suman una unidad de cada producto. Si el costo de reponer sube menos de 3 % y tu precio ya lo cubre, el precio se queda igual: nunca se baja un precio. Si tu precio no lo cubre, sube aunque el aumento sea chico.",
      "El costo en dólares de un producto va dentro de la celda gris «Costo de tu última compra»: para cambiarlo, vuelve a hacer el diagnóstico.",
      "Estos cálculos no incluyen impuestos."
    ],
    "nota_hoja": "Cifras de tu diagnóstico. El costo de reponer usa el dólar al que repones hoy, no el de tu última compra.",
    "nota_hoja_sin_dolar": "Cifras de tu diagnóstico. El costo de reponer sale de lo que te costó la última compra y de lo que subió."
  }
}
```
