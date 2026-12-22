# La entrega: el JSON del PDF y la versión en texto

## El JSON (lo llenas tú; la cuenta, el texto y el PDF los hace el script)

Guárdalo como `cuenta.json` y corre `scripts/armar_pdf.py cuenta.json cuenta.pdf`.

```json
{
  "canal": "claude",
  "ya_es_cliente": false,
  "negocio": "Tienda Ejemplo",
  "nombre_confirmado": true,
  "perfil": {"rubro": "tienda de abarrotes", "ciudad": "Santa Cruz", "quien": "tu hermana"},
  "como_llevas": "cuaderno",
  "merma_no_sabe": true,
  "cifras": {
    "ventas_mes_bs": {"numero": 80000, "texto": "80.000"},
    "merma_mes_bs": null,
    "faltantes_semana": {"numero": 5, "texto": "5"},
    "venta_promedio_bs": {"numero": 150, "texto": "150"},
    "ganancia": {"numero": 30, "texto": "30 %", "base": "venta"},
    "horas_semana": {"numero": 6, "texto": "6 horas"},
    "sueldo_encargado_mes_bs": {"numero": 4800, "texto": "4.800 al mes"},
    "sucursales": {"numero": 1, "texto": "1"}
  }
}
```

**El único texto con palabras del dueño es `perfil.rubro`**, y solo sale si todas sus palabras están en la lista de rubros del script
(si no, sale «tu negocio» y el armado avisa); el nombre del negocio sale solo confirmado y con su forma. El script escribe el resumen, las notas, el veredicto, el primer paso y el cierre. Un campo que no
está en este esquema, un campo viejo (`veredicto`, `primer_paso`, `cierre`, `resumen`, `oferta`, `numeros`) o un valor fuera de su
lista detiene el script.

- `canal`: `claude` o `chatgpt` (otro valor detiene). Va en el enlace para agendar.
- `ya_es_cliente`: `true` o `false`. `true` solo si el dueño dijo que ya usa tuGerente: entonces no hay oferta ni invitación.
- `como_llevas`: `cuaderno`, `excel`, `cuaderno_y_excel` u `otra_plataforma`. Solo cambia dos frases del PDF; la cuenta es la misma.
- `negocio` y `nombre_confirmado`: el nombre sale en el encabezado, y el rubro en el resumen, **solo si `nombre_confirmado` es `true`**
  (le leíste el nombre y el rubro de vuelta y dijo «sí»). Forma del nombre: 1 a 6 palabras, hasta 60 caracteres, una sola línea, letras
  latinas, números y `. ' - &`. Con mala forma, el script se detiene.
- `perfil`: `rubro` (1 a 4 palabras, solo letras, sin cifras ni números en palabras), `ciudad` (de la lista de Bolivia del script) y `quien`
  (tu hermana, tu hermano, tu esposa, tu esposo, tu socio, tu socia, tu hijo, tu hija, tu mamá, tu papá o tu equipo). Lo que no está en
  la lista se quita del PDF y el armado lo avisa.
- `merma_no_sabe`: `true` si dijo que no sabe cuánto se pierde o se vence; entonces `merma_mes_bs` va `null`. Con `ventas_mes_bs`, el PDF
  muestra aparte una referencia (1,6 % de las ventas) que no se suma ni decide el resultado; la fila queda en «revisar».
- `cifras`: cada cifra es `{"numero": <cifra sin separadores>, "texto": "<lo que dijo el dueño, tal cual>"}` (y `"aproximado": true` si lo dijo
  como aproximado; el lector también lo detecta de «unos» o «más o menos»). Falta o `null` si no la dijo; **un dato que falta no es cero**.
  Las claves y su lector: `ventas_mes_bs`, `merma_mes_bs`, `venta_promedio_bs`, `sueldo_encargado_mes_bs` (Bs; los dos «al mes» se leen
  «al mes» y se repreguntan si vienen por día), `faltantes_semana` y `sucursales` (cantidad), `horas_semana` (horas) y `ganancia`
  (porcentaje, con `base`: `costo`, `venta` o `no_sabe`; el lector también toma la base si el dueño la dijo: «30 % sobre el costo»).
  **Lo que el lector devuelve:** una cifra clara se usa. La unidad o el período **del propio campo** se lee: «1 sucursal», «dos
  sucursales», «una sola», «4 horas por semana», «5 veces a la semana»; y en todas las cifras, la frase entera del dueño («Vendo en
  promedio 150 Bs cada vez.», «Me queda 30 % de ganancia, sobre lo que cobro.»): el script quita las palabras propias de la pregunta,
  nunca una cifra (`texto` va tal cual, sin recortar). Una ambigua o ilegible
  («12.50», «treinta y tantos», «4 u 8 horas», «3 tiendas») **no detiene**: queda en «revisar», `--calcular` la lista en
  `repreguntar_por_ambiguo` y, si nadie la repregunta, el PDF sale con esa fila en «revisar» (y «todavía no se puede evaluar» si hacía
  falta). Con **otro** período o moneda («4 horas al día», «2 veces al mes», «200 al día», «40 dólares»), o una cifra que no coincide con
  `numero`, el script se detiene: repregunta y escribe en `texto` lo que conteste.

## La cuenta en una línea

`scripts/costo_seguir_igual.py` es la única que la hace (el diagnóstico de ventas la llama sin copiarla). Ver `references/reglas.md`.

## La versión en texto (cuando no puedes generar el PDF)

`armar_pdf.py cuenta.json --solo-texto` imprime este mismo contenido. Sin poder ejecutar código, las secciones y las frases son las
de `references/reglas.md` («Lo que escribe el script»), con las cifras del dueño; **no hagas la cuenta de memoria**: si no puedes
ejecutar el script, di al dueño que no puedes dar el resultado aquí y que lo repita donde sí se pueda correr código. El enlace para agendar
(solo si hay veredicto y no es cliente): `https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web?utm_source=<claude|chatgpt>&utm_medium=skill-texto&utm_campaign=skills-me-queda-chico`.
