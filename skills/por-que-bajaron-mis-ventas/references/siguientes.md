# El diagnóstico que se sugiere después de este

Solo se sugiere un diagnóstico que **existe hoy** (`"activo": true`). Cuando uno nuevo esté publicado, se cambia su `activo`
a `true` aquí y este diagnóstico empieza a sugerirlo, sin tocar nada más. Para cada causa (o `sin_causa`) el script usa el
primer diagnóstico activo de su lista `orden`, y lo pone al final de la sección 3. Solo se sugiere con resultado (amarillo o rojo).

```json
{
  "skills": {
    "consejo": {"activo": true, "nombre": "Consejo de asesores para tu negocio"},
    "sano": {"activo": true, "nombre": "¿Qué atiendo primero en mi negocio?"},
    "precios": {"activo": false, "nombre": "¿Subo mis precios?"}
  },
  "por_causa": {
    "precios": {"orden": ["precios", "consejo"], "texto": {
      "precios": "Si quieres ver si te conviene ajustar tus precios, haz el diagnóstico «¿Subo mis precios?».",
      "consejo": "Si tienes una decisión sobre tus precios, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "faltantes": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión sobre tus compras o tu proveedor, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "atencion": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión sobre tu equipo o tu horario, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "competencia": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión para responder a tu competencia, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "zona": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión sobre tu local o tu zona, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "economia": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión para mantener a tus clientes, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "temporada": {"orden": ["sano"], "texto": {
      "sano": "Si quieres ver cómo va el resto de tu negocio, haz el chequeo «¿Qué atiendo primero en mi negocio?»."}},
    "producto_puntual": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión sobre dejar de vender un producto, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "sin_causa": {"orden": ["sano"], "texto": {
      "sano": "Si quieres ver cómo va el resto de tu negocio, haz el chequeo «¿Qué atiendo primero en mi negocio?»."}}
  }
}
```
