# El nodo httpRequest

⚠️ Solo disponible en los planes caros de respond.io.

## 6. `httpRequest` a fondo

### 6.1 Estructura

8 ocurrencias, **todas en `Validación de documento.json`**.

| Campo | Tipo | Obligatorio | Valores observados |
|---|---|---|---|
| `data.url` | `str` | sí | 2 URLs, ambas webhooks de n8n. Sin `{{}}` en ninguna. |
| `data.method` | `str` | sí | **`"post"` en 8/8 — minúscula**. **[INF]** `get`, `put`, `patch`, `delete` |
| `data.contentTypeHeader` | `str` | sí | `"application/json"` en 8/8. **[INF]** `application/x-www-form-urlencoded`, `text/plain` |
| `data.headers` | `array` | sí | **`[]` en 8/8** ⚠️ estructura interna **[NO-OBS]** |
| `data.body` | `str` | sí | **String, no objeto.** JSON serializado a mano con `\n` de indentación. |
| `data.responseMap` | `array` | sí | **`[]` en 8/8** ⚠️ estructura interna **[NO-OBS]** |
| `data.saveResponse.variable` | `str \| null` | sí | **`null` en 8/8** ⚠️ |

**No hay campo de auth dedicado.** **[INF]** la autenticación se haría con `headers` (p. ej. un header
`Authorization`), pero como `headers` está vacío en todo el corpus **no se conoce su forma**. Lo más
probable **[INF]** es `[{"key": "...", "value": "..."}]` o `[{"name": "...", "value": "..."}]` —
**hay que verificarlo creando un step a mano en la UI y re-exportando**.

### 6.2 Mapeo de la respuesta a variables

⚠️ **NO SE PUEDE ESPECIFICAR CON LOS DATOS DISPONIBLES.** Los dos mecanismos existen en el esquema
(`responseMap` y `saveResponse.variable`) pero están **vacíos/`null` en las 8 ocurrencias**. Se buscó
también en una exportación anterior del mismo workflow — igual de vacíos.

**[INF]** basado en el nombre y en el patrón de `askQuestion.saveResponse`:
- `saveResponse.variable`: nombre de una variable de workflow donde volcar el **cuerpo completo** de la
  respuesta.
- `responseMap`: lista de pares "ruta JSONPath del response" → "variable de workflow", algo como
  `[{"path": "$.data.id", "variable": "add_new_id"}]`.

**No emitir estos campos con contenido inventado.** Emitir `[]` y `null` como en el corpus, o crear un
step de prueba en la UI y exportar para descubrir la forma.

Dato circunstancial que apoya la inferencia: el workflow `Validación de documento` **usa**
`{{$workflow.add_new_id}}`, `{{$workflow.id_cr}}`, `{{$workflow.id_hn}}`, `{{$workflow.id_sv}}` en
`sendMessage` y en el `body` de otros `httpRequest`, y esas variables **están declaradas vía
`askQuestion.saveResponse.variable`**, no vía HTTP. O sea: en este corpus **nadie consume la respuesta
HTTP**; las peticiones son fire-and-forget hacia n8n. **[OBS]**

### 6.3 Ejemplo real completo (verbatim, sin recortar)

```json
{
 "name": "Petición HTTP #2",
 "id": "4532ab",
 "type": "httpRequest",
 "parentId": "4a3058",
 "data": {
  "headers": [],
  "contentTypeHeader": "application/json",
  "method": "post",
  "responseMap": [],
  "body": "{\n  \"contact\": {\n    \"country\": \"CO\", \n    \"id\": \"{{$workflow.add_new_id}}\"\n  }\n}",
  "url": "https://tu-n8n.ejemplo.com/webhook/validar",
  "saveResponse": {
   "variable": null
  }
 }
}
```

El `body` desescapado:

```json
{
  "contact": {
    "country": "CO",
    "id": "{{$workflow.add_new_id}}"
  }
}
```

Y el más completo (todos los campos de contacto):

```json
{
 "name": "Petición HTTP #6",
 "id": "8ef228",
 "type": "httpRequest",
 "parentId": "9fce57",
 "data": {
  "headers": [],
  "contentTypeHeader": "application/json",
  "method": "post",
  "responseMap": [],
  "body": "{\n  \"contact\": {\n    \"cedula_sv\": \"{{$contact.cedula_sv}}\",\n    \"id\": \"{{$contact.id}}\",\n    \"phone\": \"+{{$contact.phone}}\",\n    \"firstName\": \"{{$contact.firstname}} \",\n    \"lastName\": \"{{$contact.lastname}} \",\n    \"canal\": \"{{$contact.canal}} \"\n  }\n}",
  "url": "https://tu-n8n.ejemplo.com/webhook/validar",
  "saveResponse": {"variable": null}
 }
}
```

---


