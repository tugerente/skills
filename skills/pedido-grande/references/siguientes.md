# El diagnóstico que se sugiere después

Solo se sugiere un diagnóstico que **existe hoy** (`"activo": true`) y solo cuando el veredicto es amarillo o rojo. El
script usa el primero activo de la lista `orden`. Cuando un diagnóstico nuevo esté publicado, se cambia su `activo`.

```json
{
  "skills": {
    "consejo": {"activo": true, "nombre": "Consejo de asesores para tu negocio"},
    "precios": {"activo": false, "nombre": "¿Subo mis precios?"}
  },
  "orden": ["consejo"],
  "texto": {
    "consejo": "Si quieres que una mesa de asesores opine sobre este pedido, el «Consejo de asesores para tu negocio» te ayuda a pensarlo.",
    "precios": "Si el precio que te ofrecen no te deja lo que necesitas, el diagnóstico «¿Subo mis precios?» te ayuda a revisar los tuyos."
  }
}
```
