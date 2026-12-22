# El diagnóstico que se sugiere después del chequeo

Solo se sugiere un diagnóstico que **existe hoy** (`"activo": true`). Cuando un diagnóstico nuevo esté publicado, se
cambia su `activo` a `true` aquí y el chequeo empieza a sugerirlo, sin tocar nada más. Para cada área, el script usa el
primer diagnóstico activo de su lista `orden`. Solo se sugiere cuando el área más urgente está en amarillo o rojo.

```json
{
  "skills": {
    "consejo": {"activo": true, "nombre": "Consejo de asesores para tu negocio"},
    "bajaron": {"activo": true, "nombre": "¿Por qué bajaron mis ventas?"},
    "precios": {"activo": true, "nombre": "¿Subo mis precios?"}
  },
  "por_area": {
    "ventas": {"orden": ["bajaron", "consejo"], "texto": {
      "bajaron": "Si quieres entender por qué bajaron tus ventas, haz el diagnóstico «¿Por qué bajaron mis ventas?».",
      "consejo": "Si tienes una decisión para recuperar tus ventas, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "margen": {"orden": ["precios", "consejo"], "texto": {
      "precios": "Si quieres ver si te conviene ajustar tus precios, haz el diagnóstico «¿Subo mis precios?».",
      "consejo": "Si tienes una decisión sobre tus precios o tus compras, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "caja": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión que mueve tu caja, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "deudas": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión sobre tus deudas, por ejemplo dar crédito o pedir un préstamo, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}},
    "operacion": {"orden": ["consejo"], "texto": {
      "consejo": "Si tienes una decisión sobre tu equipo o tu local, el «Consejo de asesores para tu negocio» te ayuda a pensarla."}}
  }
}
```
