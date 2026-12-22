# La entrega: el JSON del PDF y la versión en texto

## El JSON (lo llenas tú; el PDF, los colores y las cuentas los hace el script)

Guárdalo como `semaforo.json` y corre `scripts/armar_pdf.py semaforo.json semaforo.pdf`. El script pone la marca, la
fecha, los colores, las cuentas, los riesgos, la oferta (de `ofertas.md`), la invitación a agendar y el pie.

```json
{
  "canal": "claude",
  "ya_es_cliente": false,
  "negocio": null,
  "nombre_confirmado": false,
  "perfil": {"rubro": "tienda de repuestos", "rubro_confirmado": false, "ciudad": "Cochabamba", "quien": "tu hermana"},
  "respuestas": {
    "proc_cierre": "si", "proc_pedidos": "si", "proc_precios": "si", "proc_conteo": "no",
    "proc_apertura": "si", "proc_reporte": "no", "proc_persona": "si", "proc_ausencia": "si",
    "usd_adecuacion": "no", "usd_equipos": "si", "usd_inventario": "no", "usd_garantia": "no",
    "usd_licencias": "no", "usd_otros": "no",
    "conteo_30": "si", "credito": "no", "aguanta": "6_o_mas"
  },
  "cifras": [
    {"pregunta": "ventas_mes_bs", "numero": 40000, "texto": "40.000", "unidad": "Bs", "aproximado": false},
    {"pregunta": "margen_pct", "numero": 25, "texto": "25 %", "unidad": "%", "aproximado": true},
    {"pregunta": "meses_utilidad", "numero": 5, "texto": "5 de 6", "unidad": "meses", "aproximado": false}
  ]
}
```

(El ejemplo de `cifras` está acortado: van todas las que el dueño dio.)

Reglas del JSON (todo estructurado; **no hay ningún campo de texto libre**: el script escribe el resumen, las notas, el
veredicto, el primer paso, el cierre y los riesgos):

- `canal`: `claude` si corres en Claude; `chatgpt` en ChatGPT; `whatsapp` si lo conversa el servicio de WhatsApp (otro valor detiene el script). Lo usa el enlace para agendar.
- `ya_es_cliente`: `true` o `false` (un booleano de verdad). `true` solo si el dueño dijo que ya usa tuGerente; entonces
  no sale oferta ni invitación.
- `negocio` y `nombre_confirmado`: el nombre tal cual lo escribió el dueño, solo si se lo leíste de vuelta y dijo «sí»
  (`nombre_confirmado: true`, un booleano); si no, `null` y `false` (u omitidos). Sin confirmación el encabezado sale sin
  nombre. Límites de forma: 1 a 6 palabras en una línea, con letras latinas, números y signos comunes (/ ° # ( ) comillas + ! ?); sin caracteres de control ni de otro alfabeto; no se filtran palabras. Si no cumple, el script lo avisa («AVISO») y el PDF sale sin nombre: díselo al dueño.
- `perfil`: `rubro` (con `rubro_confirmado: true` si se lo leíste de vuelta y dijo «sí»; si no, el resumen no lo nombra), `ciudad` (de la lista de ciudades de Bolivia del script) y `quien`. Lo que no pasa la validación se
  omite. Sin nombres propios.
- `cifras`: una lista; cada cifra que el dueño dijo va como `{"pregunta", "numero", "texto", "unidad", "aproximado"}` y nada más. En Bs, `numero` va sin separadores (`18000`, `12.5`) y `texto` es el monto tal como lo dijo el dueño («18.000», «12,50», «18 mil», «dieciocho mil», «2 millones»; el punto separa miles y la coma decimales; «unos» o «más o menos» junto a la cifra la hacen aproximada); si falta `texto` o no coincide con `numero`, el script se detiene. En % y meses, `texto` también es lo que dijo («8 %», «ocho por ciento», «4 de 6», «seis meses»): sin `texto` o con un texto que no coincide, el script se detiene, y un texto ambiguo o ilegible deja ese dato en «revisar»; la cifra sola nunca se usa.
  Las claves y sus unidades (`Bs`, `%`, `meses`) están en `reglas.md`: `ventas_mes_bs`, `margen_pct`, `meses_utilidad`,
  `inv_adecuacion`, `inv_equipos`, `inv_inventario`, `inv_garantia`, `inv_licencias`, `inv_otros`, `fijos_mes_bs`,
  `caja_libre_bs` (o `caja_total_bs` y `costos_actual_mes_bs`) y `dif_inventario_pct`. `aproximado` es true si dijo
  «unos» o «cerca de»; toda cifra que sale de ella se imprime «cerca de …» (caja, lo que necesita, lo que cubre, riesgos, meses). Los montos van tal cual los dijo, sin sumar ni dividir; un monto que puede ser otra cosa («12.50», «1.5», «0,500», «12,500», «12 50», «12bs50», «12. 500», «1,5 mil», «18 mil y algo»),
  o que no se lee deja ese dato en «revisar» y el PDF pide la cifra completa sin proponer ninguna. Un dato que no dio no
  va en la lista; un «nada» sí es `0`.
- `respuestas`: los códigos `si` o `no` de `proc_*`, `conteo_30` y `usd_*`; `credito` (`si`, `no`, `no_sabe`); `aguanta`
  (`menos_3`, `de_3_a_5`, `6_o_mas`). Lo que el dueño no dijo («no sé», o no preguntaste) no va en el JSON; un código fuera de esas listas deja ese dato en «revisar» y el PDF lo avisa.
- **No van en el JSON**: el resumen, el veredicto, el primer paso, el cierre, los riesgos, nombres propios ni cifras en
  texto: el script se detiene si los mandas. Este diagnóstico no lee archivos.

## La versión en texto (cuando no puedes generar el PDF)

Mismo contenido, mismo orden. En ChatGPT el enlace para agendar es este, tal cual:
`https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web?utm_source=chatgpt&utm_medium=skill-texto&utm_campaign=skills-otra-sucursal`
(si corres en Claude sin poder generar el PDF, cambia `utm_source=chatgpt` por `utm_source=claude`, o por `utm_source=whatsapp` si lo conversa el servicio de WhatsApp; el `utm_medium=skill-texto` va siempre en la versión en texto).

```
¿ESTOY LISTO PARA OTRA SUCURSAL?
Diagnóstico gratis de tuGerente      (si ya es cliente: solo «tuGerente»)

1. Tu negocio
<resumen, de la plantilla: «Gracias por contarme de tu negocio de <rubro> en <ciudad>.» y, si aplica, «Me contaste que <quién> te ayuda en el negocio.»>

2. Tu semáforo y tus números
- Caja: <Verde | Amarillo | Rojo | revisar> (<nota de la plantilla>)
- Utilidad de la actual: <...> (<nota>)
- Procesos sin ti: <...> (<nota>)
- Inventario: <...> (<nota>)
- Dinero que necesita la nueva: <Bs> (<nota>)
- Venta mínima por día de la nueva: <Bs> (<nota>)
- Meses para recuperar la inversión: <N meses | No se recupera | revisar> (<nota>)

3. El veredicto
<VERDE | AMARILLO | ROJO | NO SE PUEDE EVALUAR>: <título según el caso, de reglas.md>
<veredicto, de la plantilla de reglas.md: «Lo más urgente es <señal>, que está en <color>.» y lo que sigue>
(<leyenda>)

<diagnóstico siguiente, de la tabla de abajo>      (solo con amarillo o rojo)
<riesgos, uno por párrafo, de las plantillas>

4. Tu primer paso
<primer paso, de la plantilla>
<cierre, de la plantilla>      (si ya es cliente, el cierre va en el mismo párrafo del primer paso)

5. Para llevarlo más lejos          (solo con veredicto y si no es cliente de tuGerente)
<título de la oferta, tal cual>
<texto de la oferta, tal cual>
Agenda tu demo gratuita: <enlace de arriba>

Un diagnóstico de tuGerente · tugerente.com
```

Leyenda: la frase «leyenda» de las plantillas de `reglas.md` (con 60 días en lugar de {plan_dias}).

Diagnóstico siguiente (solo con amarillo o rojo): el de `references/siguientes.md` para esa señal, solo si existe hoy.

Sin veredicto, la sección 3 dice «NO SE PUEDE EVALUAR: Faltan datos para darte el veredicto.» y debajo la frase «sin_veredicto_texto» de las plantillas; si el dueño dio un código que no se lee (aguanta, crédito, dólares), la sección 2 trae una fila «Respuestas que no pude leer» con el aviso, y con veredicto el aviso va después de los riesgos; un proceso, el conteo o una cifra de caja que no se pueden usar también avisan; la sección 4 se llama
«4. Tus primeros pasos», empieza «Aún no me diste estos datos; con ellos te doy el veredicto:», trae un renglón por señal sin
dato (de la columna `como` de `reglas.md`) y cierra «Cuando los tengas, vuelve a hacer el diagnóstico.»; en la sección 2
cada señal sin dato dice «revisar»; no hay sección 5. El pie va siempre.
