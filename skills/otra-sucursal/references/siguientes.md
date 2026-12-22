# El diagnóstico que se sugiere después del semáforo

Solo se sugiere un diagnóstico que **existe hoy** (`"activo": true`). Cuando uno nuevo esté publicado, se cambia su
`activo` a `true` aquí y el diagnóstico empieza a sugerirlo, sin tocar nada más. Para cada señal, el script usa el primer
diagnóstico activo de su lista `orden`. Solo se sugiere cuando la señal más urgente está en amarillo o rojo.

```json
{
  "skills": {
    "sano": {"activo": true, "nombre": "¿Qué atiendo primero en mi negocio?"},
    "consejo": {"activo": true, "nombre": "Consejo de asesores para tu negocio"}
  },
  "por_area": {
    "caja": {"orden": ["consejo"], "texto": {
      "consejo": "Para decidir sobre tu caja, usa el «Consejo de asesores para tu negocio»."}},
    "margen": {"orden": ["sano"], "texto": {
      "sano": "Antes, revisa tu sucursal actual con «¿Qué atiendo primero en mi negocio?»."}},
    "margen_actual_bien": {"orden": ["consejo"], "texto": {
      "consejo": "Para decidir cómo bajar los costos de la nueva, usa el «Consejo de asesores para tu negocio»."}},
    "procesos": {"orden": ["sano"], "texto": {
      "sano": "Para revisar cómo anda tu sucursal actual sin ti, haz «¿Qué atiendo primero en mi negocio?»."}},
    "inventario": {"orden": ["sano"], "texto": {
      "sano": "Si quieres revisar también el resto de tu sucursal actual, haz el diagnóstico «¿Qué atiendo primero en mi negocio?»."}}
  }
}
```
