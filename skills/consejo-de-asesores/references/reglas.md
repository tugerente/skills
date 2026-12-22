# Las cifras de cada tema y cómo se pasan al script

El color no lo elige la IA ni la mesa: sale de `scripts/calcular.py`, que lee las cifras que dijo el dueño, hace la
cuenta y devuelve cada cifra ya escrita. Aquí está qué cifras pide cada tema y cómo se le pasan.

## Qué cifras pide cada tema

Además de la plata en juego (`en_juego`, siempre), cada tema pide estas cifras. La clave va en `cifras`. Las marcadas
«opcional» no hacen falta para el color.

| Tema | Clave | Qué le preguntas | Qué mira la cuenta |
|---|---|---|---|
| `precios` | `subida_costo_pct` | ¿Cuánto te subió el costo? (en %) | Lo que te quedaría de cada venta después de subir, contra lo de hoy |
| | `margen_pct` | ¿Cuánto te queda hoy de cada venta, después de pagar lo que te costó? (en %) | |
| | `subida_precio_pct` | ¿Cuánto quieres subir tu precio? (en %) | |
| `sucursal` | `gasto_mensual_nuevo` | ¿Cuánto serían los gastos fijos de la nueva al mes? | Cuántas veces lo que te queda libre cubre ese gasto |
| | `libre_mes` | ¿Cuánto te queda libre al mes, después de pagar todo? | |
| `contratar` | `costo_mensual` | ¿Cuánto te costaría la persona al mes? | Cuántas veces lo que te queda libre cubre ese costo |
| | `libre_mes` | ¿Cuánto te queda libre al mes, después de pagar todo? | |
| `credito` | `monto_credito` | ¿De cuánto sería el crédito? | A cuántos meses de lo que te queda libre equivale |
| | `libre_mes` | ¿Cuánto te queda libre al mes, después de pagar todo? | |
| `compra` | `monto_compra` | ¿Cuánto costaría la compra? | Cuánto de la compra pagas con tu plata |
| | `plata_disponible` | ¿Cuánta plata tienes disponible para pagarla? | |
| `proveedor` | `ahorro_pct` | ¿Cuánto más barato es el nuevo? (en %) | El ahorro y si el nuevo te da los mismos días para pagar |
| | `dias_pago_actual` | ¿En cuántos días le pagas al de ahora? (al contado cuenta) | |
| | `dias_pago_nuevo` | ¿Y al nuevo? | |
| | `compra_mes` (opcional) | ¿Cuánto le compras al mes? | |
| `cerrar_producto` | `ventas_producto_mes` | ¿Cuánto vendes de ese producto al mes? | Cuánto pesa ese producto en lo que vendes |
| | `ventas_total_mes` | ¿Cuánto vendes en total al mes? | |
| `pedido` | `precio_pedido` | ¿A cuánto venderías cada unidad del pedido? | Cuánto te queda de cada venta del pedido |
| | `costo_unidad` | ¿Cuánto te cuesta cada unidad? | |
| | `cantidad` (opcional) | ¿Cuántas unidades son? | |
| `mudanza` | `alquiler_nuevo` | ¿Cuánto sería el alquiler del local nuevo al mes? | Cuánto pesa el alquiler nuevo en lo que vendes |
| | `ventas_mes` | ¿Cuánto vendes al mes hoy? | |
| `prestamo` | `cuota_mes` | ¿De cuánto sería la cuota al mes? | Cuánto de lo que te queda libre se lleva la cuota |
| | `libre_mes` | ¿Cuánto te queda libre al mes, después de pagar todo? | |
| `otro` | `monto` | La plata en juego, otra vez como cifra del cálculo | A cuántos meses de lo que te queda libre equivale |
| | `libre_mes` | ¿Cuánto te queda libre al mes, después de pagar todo? | |

Las cifras con «al mes» se entienden al mes si no dijo período; si dijo otro («al día», «por semana»), el script pide
repreguntar al mes. Los días son días: «dos semanas» no se convierte, se repregunta en días.

## La entrada del script

```json
{
  "tema": "mudanza",
  "ya_es_cliente": false,
  "en_juego": {"numero": 25000, "texto": "unos Bs 25.000"},
  "cifras": {
    "alquiler_nuevo": {"numero": 7000, "texto": "Bs 7.000 al mes"},
    "ventas_mes": {"numero": 40000, "texto": "unos Bs 40.000 al mes"}
  },
  "al_menos": []
}
```

- **`texto`:** el pedazo de lo que escribió el dueño que trae la cifra, copiado tal cual, con su unidad y sus palabras de
  cerca («unos», «más o menos», «al mes»): «Bs 4.500 al mes», «unos Bs 9.000», «15 días», «al contado», «como un 25 %».
  Solo ese pedazo: de «tengo Bs 70.000; el resto me lo dan a crédito», el texto es «Bs 70.000»; de «a Bs 4 cada uno»,
  «Bs 4»; de «2.000 panes», «2.000» (la cosa contada no va). Nunca una cifra que él no escribió, ni con otro formato.
- **`numero`:** la misma cifra sin separadores (`70000`, `3.2`). Si no sabes cuál es, no la adivines: repregunta.
- **Lo que no dijo** va como `null` (la cifra entera, no `0`). «No sé» no es cero.
- **`al_menos`:** las claves de las que el dueño dio solo una parte («el alquiler es Bs 4.500 y lo demás no lo sé»). Con
  una parte, el script solo da color si ya con esa parte sale rojo; si no, «no se puede evaluar».
- **`ya_es_cliente`:** `true` solo si el dueño dijo que usa tuGerente. Si no lo dijo, `false`.
- **Dos cifras en la plata en juego** («el alquiler sube de Bs 3.000 a Bs 7.000 y el arreglo son Bs 25.000»): en
  `en_juego` va la que pondría o arriesgaría de una vez (el arreglo); las otras van en su clave si el tema la pide.
- Solo existen estas claves. Una de más, un tema que no está o una cifra sin `texto` devuelven `"estado": "corregir"`.

## Lo que devuelve

- `"estado": "listo"`: `color` (`verde`, `amarillo`, `rojo` o `no_se_puede_evaluar`), `titulo`, `que_quiere_decir`,
  `por_que` (la explicación del color con sus cifras, ya escrita), `lo_que_dijiste` y `la_cuenta` (cada cifra en `dice`,
  ya escrita como se dice), `faltan` y `oferta` (`null` si no va).
- `"estado": "repreguntar"`: en `avisos`, qué cifra y por qué. Pregúntale esa cifra otra vez, en palabras simples y sin
  proponerle un número. No hay color hasta que esté.
- `"estado": "corregir"`: un error tuyo al armar el JSON (texto con palabras de más, número que no es el del texto, clave
  de más). Corrígelo con lo que el dueño dijo y corre otra vez; si no sabes qué dijo, repregunta.

Qué quiere decir cada color, en palabras:
- **Verde:** con sus propias cifras, la decisión se sostiene.
- **Amarillo:** se puede, pero con poco espacio: hay algo que vigilar.
- **Rojo:** así como está planteada, sus cifras dicen que no. La mesa puede decir qué tendría que cambiar.
- **No se puede evaluar:** falta una cifra. Sin color, sin veredicto y sin oferta.
