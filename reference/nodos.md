# Especificación del formato JSON de export/import de Workflows de respond.io

> Análisis de 10 archivos `.json` obtenidos con la opción **Export** de la propia
> interfaz de respond.io (Workflows → ⋯ → Export). Nombres, IDs y textos de los
> ejemplos están cambiados; la estructura es la original.
>
> Corpus analizado: **818 steps** en total, 10 workflows.
>
> | Archivo | steps totales | steps "reales" (sin connectors ni trigger) |
> |---|---:|---:|
> | `Atención principal.json` | 171 | 94 |
> | `Confirmación regional.json` | 153 | 90 |
> | `Validación de documento.json` | 122 | 72 |
> | `Ruta por organización.json` | 96 | 50 |
> | `Respuestas automáticas.json` | 81 | 42 |
> | `Asignación con plantillas.json` | 48 | 24 |
> | `Asignación por servicio.json` | 40 | 29 |
> | `Bot de empleados.json` | 39 | 20 |
> | `FAQ.json` | 37 | 22 |
> | `Asignación por horario.json` | 31 | 15 |
>
> **Convención de marcado usada en todo el documento:**
> - **[OBS]** = observado literalmente en al menos un archivo del corpus.
> - **[INF]** = inferido / deducido por el comportamiento del producto. No verificado en el corpus.
> - **[NO-OBS]** = el campo/valor existe en el producto pero **no aparece** en estos 10 archivos, así que
>   no se conoce su forma exacta. **No inventar.**

---

## 1. Esquema del documento (nivel raíz)

El archivo es **un único objeto JSON**, UTF-8, sin BOM, minificado (una sola línea). **[OBS]**

```jsonc
{
  "id": 1700000000000123,
  "name": "Atención principal",
  "description": "",
  "status": "published",
  "publishedBy": 1001,
  "publishedAt": 1700000500000,
  "updatedAt": 1700000500000,
  "createdBy": 1001,
  "createdAt": 1700000000000,
  "connectedByWorkflows": [ /* opcional, ver §3.5 */ ],
  "connectedToWorkflows": [ /* ver §3.5 */ ],
  "settings": { /* ver §1.2 */ },
  "workflow": [ /* array plano de steps, ver §2 y §3 */ ]
}
```

### 1.1 Claves raíz

| Clave | Tipo | Presente en | Notas |
|---|---|---|---|
| `id` | `int` (16 dígitos) | 10/10 **[OBS]** | Identificador global del workflow en la cuenta. Los valores observados son `createdAt` (ms epoch, 13 dígitos) **+ 3 dígitos extra**. Ej: `createdAt: 1700000000000` → `id: 1700000000000123`. Es la clave que referencian `triggerWorkflow.data.workflowId` y `connectedToWorkflows[].workflowId`. |
| `name` | `str` | 10/10 **[OBS]** | Nombre visible. Longitudes observadas: 3–45 chars. |
| `description` | `str` | 10/10 **[OBS]** | 9/10 son `""`. El único no vacío es `"Bot de empleados"`. |
| `status` | `str` | 10/10 **[OBS]** | Único valor observado: `"published"`. **[INF]** existe `"draft"` (la UI tiene borrador/publicado) pero **[NO-OBS]**. |
| `publishedBy` | `int` | 10/10 **[OBS]** | User ID de respond.io. Valores: `1001`, `1003`. |
| `publishedAt` | `int` | 10/10 **[OBS]** | Epoch en **milisegundos**. |
| `updatedAt` | `int` | 10/10 **[OBS]** | Epoch ms. En los 10 archivos `updatedAt == publishedAt`. |
| `createdBy` | `int` | 10/10 **[OBS]** | User ID. |
| `createdAt` | `int` | 10/10 **[OBS]** | Epoch ms. |
| `connectedToWorkflows` | `array` | 10/10 **[OBS]** | Puede ser `[]`. Espejo de los steps `triggerWorkflow`. Ver §3.5. |
| `connectedByWorkflows` | `array` | 4/10 **[OBS]** | **La clave se omite por completo** cuando nadie apunta a este workflow. Ver §3.5. |
| `settings` | `object` | 10/10 **[OBS]** | Ver §1.2. |
| `workflow` | `array` | 10/10 **[OBS]** | Array **plano** (no anidado) de todos los steps. |

**El orden de las claves en el JSON NO es estable** entre archivos ni dentro de un mismo archivo. Cada
objeto exporta sus claves en orden aleatorio (probablemente serialización de un mapa). **[OBS]** →
Conclusión: el importador **no depende del orden de claves**. **[INF]**

### 1.2 `settings`

Forma exacta observada, siempre con las mismas 2 claves y 3 subclaves: **[OBS]**

```json
"settings": {
  "exitCondition": {
    "incomingMessage": false,
    "outgoingMessage": false,
    "manualAssignment": false
  },
  "manualEjection": true
}
```

| Clave | Tipo | Valores observados |
|---|---|---|
| `settings.exitCondition.incomingMessage` | `bool` | `false` en 10/10 |
| `settings.exitCondition.outgoingMessage` | `bool` | `false` en 9/10, `true` en `FAQ.json` |
| `settings.exitCondition.manualAssignment` | `bool` | `false` en 8/10, `true` en `Validación de documento` y `Confirmación regional` |
| `settings.manualEjection` | `bool` | `true` en 10/10 |

Semántica **[INF]**: sacar al contacto del workflow cuando ocurre el evento indicado; `manualEjection`
= permitir que un agente lo saque a mano desde la UI.

---

## 2. Modelo de grafo

### 2.1 Estructura general

`workflow` es un **array plano de nodos**. La topología se expresa **exclusivamente con `parentId`**.
Cada nodo:

```jsonc
{
  "id":        "b801d7",     // string hex 6 chars, o el entero 1 solo para el trigger
  "parentId":  1,            // id del padre; -1 solo para el trigger
  "type":      "branch",     // ver catálogo §3
  "name":      "Branch #1",  // presente en TODOS los tipos salvo `trigger`
  "data":      { ... }       // config específica del tipo
}
```

**Solo esas 5 claves aparecen a nivel de step. Ninguna otra.** **[OBS]** (818/818 tienen `id`,
`parentId`, `type`, `data`; 808/818 tienen `name` — los 10 faltantes son exactamente los 10 `trigger`).

**No hay coordenadas de layout (`x`, `y`, `position`) en el export.** El canvas se auto-organiza. **[OBS]**

### 2.2 IDs

- **Trigger**: `id` es el **entero** `1`, `parentId` es el **entero** `-1`. Siempre. 10/10. **[OBS]**
- **Resto de nodos**: `id` es un **string de 6 caracteres hex minúscula** (`[0-9a-f]{6}`). 808/808. **[OBS]**
- Unicidad: los ids son **únicos dentro del archivo**, pero **colisionan entre archivos** (p. ej.
  `b801d7` aparece en 6 workflows distintos, `4ec129` en 3). → **los ids de step son LOCALES al
  workflow**, no globales de cuenta. **[OBS]**
- `parentId` es siempre `-1` (trigger), el entero `1` (hijo directo del trigger), o un string hex de
  otro nodo del mismo array. **Cero huérfanos en el corpus.** **[OBS]**

### 2.3 Aristas: `parentId` es la fuente de verdad; `connectors` es una lista ordenada de hijos-conector

Hay dos mecanismos y conviene entender la diferencia exacta:

1. **`parentId`** define *la* arista. Todo nodo tiene exactamente un padre → el workflow es un **árbol**.
2. **`data.connectors`** (array de ids) aparece solo en los tipos que se **ramifican mediante nodos
   conector**: `branch`, `askQuestion`, `assignTo`, `dateTime`, `aiAgent`, y también (vacío) en
   `sendMessage`.

Comprobación hecha sobre el corpus: para `branch`, `askQuestion`, `assignTo`, `dateTime` y `aiAgent`,
el conjunto `data.connectors` **coincide exactamente** con el conjunto de nodos cuyo `parentId` es ese
step. 0 discrepancias. **[OBS]**

**Excepción importante**: en `sendMessage`, `data.connectors` es **siempre `[]`** (162/162) aunque el
step tenga un hijo real vía `parentId` (120 de los 162 sendMessage tienen hijo). → En `sendMessage` la
clave `connectors` es **vestigial/ignorada**; hay que emitirla como `[]`. **[OBS]**

### 2.4 Nodos "conector" (los 4 tipos `*Connector`)

Los conectores son **nodos reales del array**, no propiedades. Patrón:

```
branch  ──connectors──▶  branchConnector ──(parentId)──▶  primer step de esa rama
askQuestion ─────────▶   askQuestionConnector(success) ─▶ …
                         askQuestionConnector(failure) ─▶ …
```

Un conector tiene **0 o 1 hijo**. Si tiene 0 hijos, esa rama termina ahí. **[OBS]**

| Tipo conector | `data` | `connectorType` observados |
|---|---|---|
| `branchConnector` | `{ "conditions": {…} \| null }` | *(no tiene `connectorType`)* |
| `askQuestionConnector` | `{ "connectorType": "…" }` | `success` (46), `failure` (46) |
| `assignToConnector` | `{ "connectorType": "…" }` | `success` (9) |
| `dateTimeConnector` | `{ "connectorType": "…" }` | `success` (2), `failure` (2) |
| `aiAgentConnector` | `{ "connectorType": "…" }` | `success`, `failure`, `aiAgentFailureHandover`, `timeout`, `aiAgentFailureCannotAnswer` |

**Reglas de cardinalidad observadas (100% del corpus):**

| Padre | Conectores obligatorios y su orden en `data.connectors` |
|---|---|
| `askQuestion` | exactamente **2**: `["…success", "…failure"]` — 46/46 **[OBS]** |
| `assignTo` | exactamente **1**: `["…success"]` — 9/9 **[OBS]** |
| `dateTime` | exactamente **2**: `["…success", "…failure"]` — 2/2 **[OBS]** |
| `aiAgent` | **2, 4 o 5** en este orden: `success`, `failure`, `aiAgentFailureHandover`, `timeout`, `aiAgentFailureCannotAnswer` **[OBS]** |
| `branch` | **N ≥ 2**, de los cuales **exactamente 1** tiene `conditions: null` (el "Else"). 58/58 **[OBS]** |

Nombres canónicos observados para los conectores (campo `name`) — la UI los genera así:
`"Success"`, `"Failure"`, `"Failure: Invalid"` (askQuestion), `"Failure: Others"`, `"Failure: Idle"`,
`"Handover To Human"`, `"Handle Unanswered Question"`, `"Else"`. **[OBS]**

### 2.5 Rama "Else" del branch

- Se representa con `"conditions": null` (JSON `null`, no `{}` ni `[]`). **[OBS]**
- Cada `branch` tiene **exactamente uno**. 58/58. **[OBS]** Y se llama `Else` (ANEXO 2).
- Su **posición dentro de `data.connectors` NO es fija**: en 29/58 branches el Else es el último
  elemento, en los otros 29 aparece en índice 0, 1 o 2. → El motor **no** usa la posición del array
  para decidir el Else; lo identifica por `conditions === null`. **[INF]**
- Las ramas con condición **[INF]** se evalúan en el orden del array `connectors`, primera que
  matchea gana. No verificable desde el JSON.

### 2.6 Orden del array `workflow`

El padre aparece antes que el hijo en 719/808 casos, después en 89. → **el orden del array no es
significativo**; el importador reconstruye el árbol por `parentId`. **[INF, fuerte]**

El primer elemento del array es siempre el `trigger` (`id: 1`). 10/10. **[OBS]**

### 2.7 Nodo inicial

Siempre hay **exactamente un** step `trigger` con `id: 1`, `parentId: -1` y **sin clave `name`**.
Tiene exactamente **1 hijo**. Tipos de hijo observados: `branch` (6), `updateContactTag` (2),
`dateTime` (1), `updateContactField` (1). **[OBS]**

### 2.8 Nodos terminales (no admiten hijo)

Observado: `jumpTo` (78/78 con 0 hijos), `triggerWorkflow` (19/19), `closeConversation` (16/16).
Estos tres **cierran la rama**. **[OBS]**

`addGoogleSheetRow`, `updateContactField`, `updateContactTag`, `addComment`, `wait`, `httpRequest`,
`sendMessage` admiten 0 o 1 hijo. **[OBS]**

---

## 3. Catálogo COMPLETO de tipos de step

21 tipos distintos en el primer corpus; el 22, `sendConversionsApiEvent`, está en el ANEXO 2. Frecuencias:

| `type` | n | ¿conector? |
|---|---:|---|
| `branchConnector` | 234 | sí |
| `sendMessage` | 162 | |
| `askQuestionConnector` | 92 | sí |
| `jumpTo` | 78 | |
| `branch` | 58 | |
| `askQuestion` | 46 | |
| `triggerWorkflow` | 19 | |
| `updateContactField` | 16 | |
| `closeConversation` | 16 | |
| `addGoogleSheetRow` | 15 | |
| `updateContactTag` | 14 | |
| `aiAgentConnector` | 11 | sí |
| `trigger` | 10 | |
| `addComment` | 10 | |
| `assignTo` | 9 | |
| `assignToConnector` | 9 | sí |
| `httpRequest` | 8 | |
| `dateTimeConnector` | 4 | sí |
| `aiAgent` | 3 | |
| `dateTime` | 2 | |
| `wait` | 2 | |

**No observados en este corpus** (existen en el producto pero no aparecen aquí, forma desconocida):
`openConversation`, `removeTag` como *type* propio (aquí es una acción dentro de `updateContactTag`),
`unassign` como *type* propio (aquí sería un valor de `assignTo.data.assignTo`), `addContactToList`,
`sendSurvey`, `webhook` de salida distinto de `httpRequest`, `salesforce/hubspot/zapier` steps. **[NO-OBS]**

---

### 3.1 `trigger`

Punto de entrada. Ver §4 para el catálogo completo de triggers.

```json
{"id": 1, "parentId": -1, "type": "trigger", "data": {"type": "contactFieldUpdated", "conditions": [], "contactField": "faq", "oncePerContact": false}}
```

---

### 3.2 `sendMessage` — enviar mensaje (texto / adjunto / plantilla WhatsApp)

**Para qué sirve**: mandar uno o más mensajes al contacto por el canal actual (o uno fijo).

| Campo | Tipo | Obligatorio | Notas |
|---|---|---|---|
| `data.payload` | `array` | sí **[OBS]** | **Siempre de longitud 1** en el corpus (162/162). Un step = un mensaje. **[OBS]** |
| `data.payload[].message` | `object` | sí | `{ type, … }` — ver 3 variantes abajo. |
| `data.payload[].channelId` | `int \| null` | opcional | Solo aparece (siempre `null`) en los 18 items de tipo `whatsapp_template`. En texto/adjunto la clave **no existe**. **[OBS]** |
| `data.channelId` | `int \| null` | sí **[OBS]** | `null` en 144/162 (usa el canal de la conversación). `30001` en los 18 `whatsapp_template`. |
| `data.connectors` | `array` | sí **[OBS]** | **Siempre `[]`.** Vestigial (§2.3). |

#### 3.2.1 `message.type = "text"` (121 ocurrencias)

```json
{
 "name": "Send a Message #1",
 "id": "040dff",
 "type": "sendMessage",
 "data": {
  "connectors": [],
  "payload": [{"message": {"type": "text", "text": "¡Hola! Gracias por escribirnos. \n\nEn un momento te ayudamos."}}],
  "channelId": null
 },
 "parentId": "370d8a"
}
```

Solo dos claves en `message`: `type`, `text`. **[OBS]**
`text` admite `\n`, emoji, markdown de WhatsApp (`*negrita*`), y variables `{{…}}` (§5).
Longitudes observadas: **39 – 1177 chars**.

#### 3.2.2 `message.type = "attachment"` (23 ocurrencias: 18 `image`, 5 `file`)

```json
{
 "name": "Send a Message #3",
 "id": "be18bb",
 "type": "sendMessage",
 "data": {
  "connectors": [],
  "payload": [{"message": {"type": "attachment", "attachment": {
     "ext": "png",
     "fileName": "Comparación de servicios.png",
     "size": 154966,
     "description": "",
     "mimeType": "image/png",
     "type": "image",
     "isPending": false,
     "isFileTypeSupported": true,
     "url": "https://production--bucket.s3-accelerate.amazonaws.com/files/20001/1001/1700000000/comparacion.png",
     "hasExceededFileSizeLimit": false
  }}}],
  "channelId": null
 },
 "parentId": "6723cd"
}
```

`attachment` tiene **exactamente estas 10 claves** en 23/23: **[OBS]**

| Clave | Tipo | Valores observados |
|---|---|---|
| `type` | `str` | `"image"` (18), `"file"` (5). **[INF]** también `"video"`, `"audio"` — **[NO-OBS]** |
| `url` | `str` | dos hosts: `https://cdn.respond.io/files/{botId}/{userId}/{ts}/{slug}.{ext}` y `https://production--bucket.s3-accelerate.amazonaws.com/files/{botId}/{userId}/{ts}/{slug}.{ext}` |
| `fileName` | `str` | nombre original con espacios y acentos |
| `ext` | `str` | `png`, `jpg`, `pdf` |
| `mimeType` | `str` | `image/png`, `image/jpeg`, `application/pdf` |
| `size` | `int` | bytes. Rango observado ~100 KB – 774 KB |
| `description` | `str` | `""` en 23/23 |
| `isPending` | `bool` | `false` en 23/23 |
| `isFileTypeSupported` | `bool` | `true` en 23/23 |
| `hasExceededFileSizeLimit` | `bool` | `false` en 23/23 |

⚠️ **El `url` debe ser un asset ya subido al CDN de respond.io.** No se observó ningún adjunto con URL
externa. Para escribir workflows programáticamente hay que subir el archivo primero (o reusar una URL
existente). **[INF]**

#### 3.2.3 `message.type = "whatsapp_template"` (18 ocurrencias)

Ejemplo real completo (recortado solo en el `text` largo):

```json
{
 "name": "Enviar un mensaje #68",
 "id": "b69ebb",
 "type": "sendMessage",
 "data": {
  "connectors": [],
  "payload": [{
    "message": {
      "type": "whatsapp_template",
      "template": {
        "components": [
          {"format": "text", "text": "Estimado(a)", "type": "header", "parameters": []},
          {"text": "Analizamos su caso y asignamos a una especialista. \n\n {{1}} estará a cargo de atenderle…",
           "type": "body",
           "parameters": [
             {"type": "text", "text": "*Licenciada Ana Pérez*"},
             {"type": "text", "text": "https://wa.me/+15550100"}
           ],
           "example": {"body_text": [["*Licenciada Ana*", "https://wa.me/+15550100"]]}},
          {"type": "footer", "parameters": [], "text": "Le deseamos un excelente día."}
        ],
        "subCategory": null,
        "statusDetail": null,
        "label": null,
        "languageCode": "es",
        "templateId": null,
        "name": "asignar_especialista",
        "namespace": "1000000000000001",
        "qualityScore": "UNKNOWN",
        "id": 40000001,
        "botId": 20001,
        "category": "UTILITY",
        "bundle": {},
        "channelId": 30001,
        "status": "approved"
      }
    },
    "channelId": null
  }],
  "channelId": 30001
 },
 "parentId": "4ec129"
}
```

`template` tiene **exactamente 15 claves** en 18/18: `components`, `subCategory`, `statusDetail`,
`label`, `languageCode`, `templateId`, `name`, `namespace`, `qualityScore`, `id`, `botId`, `category`,
`bundle`, `channelId`, `status`. **[OBS]**

- `components[]` observados: siempre los 3 (`header`, `body`, `footer`), en ese orden. **[OBS]**
- `header` lleva `format: "text"`. **[INF]** existirían `"image"`, `"document"`, `"video"` — **[NO-OBS]**.
- Los placeholders de plantilla WhatsApp son `{{1}}`, `{{2}}` — **numéricos, sintaxis distinta a las
  variables de respond.io** (§5). `parameters[]` (en orden) los rellena: `{"type": "text", "text": "…"}`.
  36 usos de `{{1}}`, 18 de `{{2}}`. **[OBS]**
- `body.example.body_text` es `[[…]]` (array de arrays) — metadato de Meta. **[OBS]**
- ⚠️ `id`, `namespace`, `botId`, `channelId` son **identificadores reales de la cuenta y del canal de
  WhatsApp**. No se pueden inventar: hay que leer la plantilla aprobada desde la API/UI. **[INF]**

---

### 3.3 `askQuestion` — hacer una pregunta

**Para qué sirve**: enviar una pregunta y **esperar respuesta**, con validación de tipo, guardado
opcional en campo de contacto o variable, y timeout.

| Campo | Tipo | Obligatorio | Notas |
|---|---|---|---|
| `data.question.type` | `str` | sí | `"text"` (14), `"multiple"` (23), `"number"` (9). **[OBS]**. **[INF]** existen `email`, `phone`, `date`, `website`, `rating`, `file` — **[NO-OBS]** |
| `data.question.text` | `str` | sí | Texto de la pregunta. 19–506 chars observados. Acepta `{{…}}`. |
| `data.question.options` | `array<str>` | sí (**siempre presente**) | `[]` para `text`/`number`. Para `multiple`: 2–6 opciones. Longitud de etiqueta 1–20 chars. |
| `data.question.buttonText` | `str` | **condicional** | Solo aparece **1 vez de 23** `multiple`: en la que tiene **6 opciones**. **[INF]**: WhatsApp usa botones rápidos hasta 3 opciones y *lista* a partir de cierto número; `buttonText` es el rótulo del botón que abre la lista. Ojo: dos preguntas con **4 opciones NO lo llevan**, así que el umbral no está claro. |
| `data.saveResponse.field` | `str \| null` | sí | Guarda en un **campo de contacto**. Ej: `"observaciones"`, `"firstName"`, `"countryCode"`, `"lastName"`. |
| `data.saveResponse.variable` | `str \| null` | sí | Guarda en una **variable de workflow** (`{{$workflow.<nombre>}}`). Ej: `"codigo"`, `"nit"`. |
| `data.saveResponse.tag` | `bool` | sí | `false` en 46/46. **[INF]** `true` = guardar la respuesta también como tag. |
| `data.timeout.value` / `.unit` | `int` / `str` | sí | 46/46 son `{"value": 7, "unit": "days"}`. **[INF]** unidades válidas: `minutes`, `hours`, `days` (vistas en `wait`/`aiAgent`). |
| `data.connectors` | `array[2]` | sí | `[successId, failureId]` en ese orden. |

`field` y `variable` son **mutuamente excluyentes** en el corpus (nunca ambos no-null). **[OBS]**

Ejemplo real (`multiple`, con `buttonText`):

```json
{
 "name": "Hacer una pregunta #7",
 "id": "1c6a5a",
 "type": "askQuestion",
 "data": {
  "connectors": ["538215", "0cdec7"],
  "question": {
   "options": ["Colombia", "Miami", "Panamá", "Costa Rica", "Honduras", "El Salvador"],
   "buttonText": "Elija un país",
   "text": "Antes de proceder es necesario elegir uno de los siguientes países, favor elegir con cuidado el país en el cual se desea incluir dicha cedula.",
   "type": "multiple"
  },
  "saveResponse": {"field": null, "variable": null, "tag": false},
  "timeout": {"value": 7, "unit": "days"}
 },
 "parentId": "0b8e0b"
}
```

Ejemplo real (`number`, guardando en variable) + sus dos conectores:

```json
{"name": "Ask a Question #1", "id": "083ccf", "type": "askQuestion", "data": {"connectors": ["d84899", "e3f50d"], "question": {"options": [], "type": "number", "text": "Compártenos tu *código de empleado,* por favor"}, "saveResponse": {"field": null, "variable": "codigo", "tag": false}, "timeout": {"value": 7, "unit": "days"}}, "parentId": "040dff"}
{"name": "Success", "id": "d84899", "type": "askQuestionConnector", "data": {"connectorType": "success"}, "parentId": "083ccf"}
{"name": "Failure: Invalid", "id": "e3f50d", "type": "askQuestionConnector", "data": {"connectorType": "failure"}, "parentId": "083ccf"}
```

Patrón habitual: la rama `failure` cuelga un `jumpTo` de vuelta a la misma pregunta (reintento). **[OBS]**

---

### 3.4 `branch` + `branchConnector` — condición / ramificación

**`branch`** no tiene configuración propia; solo lista sus conectores:

```json
{"name": "Branch #1", "id": "baed6c", "type": "branch", "data": {"connectors": ["ce78e2", "d7b418", "34e591"]}, "parentId": "c1b5ab"}
```

**`branchConnector`** lleva la condición:

```json
{"name": "Branch 1", "id": "ce78e2", "type": "branchConnector", "data": {"conditions": {"$and": [{"category": "lastIncomingMessage", "field": null, "value": "1", "operator": "contains"}]}}, "parentId": "baed6c"}
{"name": "Else", "id": "45a334", "type": "branchConnector", "data": {"conditions": null}, "parentId": "b801d7"}
```

#### Forma de `conditions`

```
conditions := null                                  // rama Else
            | { "$and": [ Cond, … ] }               // todas deben cumplirse
            | { "$or":  [ Cond, … ] }               // basta una
```

- **Nunca se observó anidamiento** (`$and` dentro de `$or`, etc.). Estructura **plana de un solo nivel**. **[OBS]**
- **Nunca se observaron `$and` y `$or` juntos** en el mismo objeto. **[OBS]**
- Distribución observada: `$and` 137 (135 con 1 condición, 2 con 2), `$or` 39 (de 1 a 10 condiciones),
  `null` 58. **[OBS]**
- ⚠️ En dos triggers se vio `conditions` como **array vacío `[]`** en vez de objeto (ver §4). En
  `branchConnector` nunca. **[OBS]**

#### Objeto `Cond` — siempre exactamente 4 claves

```jsonc
{ "category": "…", "field": "…" | null | "", "operator": "…", "value": … }
```

277 condiciones analizadas; las 4 claves están en 277/277. **[OBS]**

**`category` observadas:**

| `category` | n | `field` | `value` |
|---|---:|---|---|
| `lastIncomingMessage` | 121 | `null` | `str` — texto a buscar |
| `variable` | 78 | **nombre de la variable de workflow** | `str` o `null` |
| `contactField` | 63 | **nombre del campo de contacto** | `str` o `null` |
| `lastInteractedChannel` | 5 | `null` | `int` (channelId) o `array<int>` |
| `lastIncomingMessageTime` | 5 | `null` | `null` |
| `contactTag` | 4 | `null` | `array<int>` (tag IDs) |
| `lastOutgoingMessage` | 1 | `""` | `str` |

**[NO-OBS]** pero existentes en el producto: `assignee`, `conversation`, `contactLanguage`, `comment`, etc. No
inventar. `lifecycle`, `assigneeStatus` y `lastOutgoingMessageSource` están en el ANEXO 2.

**`operator` observados** y con qué categoría se combinan:

| `operator` | n | combinaciones observadas |
|---|---:|---|
| `contains` | 154 | `lastIncomingMessage` (109), `variable` (45) |
| `isEqualTo` | 89 | `contactField` (52), `variable` (24), `lastIncomingMessage` (12), `lastInteractedChannel` (1) |
| `exists` | 14 | `variable` (9), `lastIncomingMessageTime` (5) |
| `isNotEqualTo` | 9 | `contactField` (6), `lastInteractedChannel` (3) |
| `doesNotExist` | 5 | `contactField` (5) |
| `hasAnyOf` | 3 | `contactTag` (3) |
| `hasNoneOf` | 2 | `contactTag` (1), `lastInteractedChannel` (1) |
| `doesNotContain` | 1 | `lastOutgoingMessage` (1) |

**[NO-OBS]**: `startsWith`, `endsWith`, `isGreaterThan`, `isLessThan`, `isBetween`, `isWithinLast`…

Ejemplos verbatim de cada combinación relevante:

```json
{"operator": "doesNotExist", "value": null, "category": "contactField", "field": "firstName"}
{"category": "contactField", "field": "consejer_a_a_cargo_de", "value": "Ana Pérez", "operator": "isEqualTo"}
{"value": "AF", "field": "countryCode", "category": "contactField", "operator": "isNotEqualTo"}
{"operator": "hasAnyOf", "category": "contactTag", "field": null, "value": [50001]}
{"field": null, "value": [50001], "operator": "hasNoneOf", "category": "contactTag"}
{"value": "Terapia", "operator": "contains", "field": null, "category": "lastIncomingMessage"}
{"value": "1", "category": "lastIncomingMessage", "field": null, "operator": "isEqualTo"}
{"category": "lastIncomingMessageTime", "field": null, "value": null, "operator": "exists"}
{"field": null, "category": "lastInteractedChannel", "operator": "hasNoneOf", "value": [30002]}
{"operator": "isEqualTo", "field": null, "category": "lastInteractedChannel", "value": 30003}
{"category": "lastOutgoingMessage", "field": "", "value": "Salvador", "operator": "doesNotContain"}
{"category": "variable", "operator": "contains", "field": "Org", "value": "Codigo25"}
{"category": "variable", "field": "Aliado", "value": null, "operator": "exists"}
{"value": "Terapia", "category": "variable", "operator": "isEqualTo", "field": "brindarinfo"}
```

⚠️ Nótese la **inconsistencia**: `field` a veces es `null` y a veces `""` para la misma semántica
("no aplica"). Ambas formas están en workflows publicados y funcionando. **[OBS]**

Ejemplo de `$or` real:

```json
{
 "name": "Terapia",
 "id": "d9eb73",
 "type": "branchConnector",
 "parentId": "e02571",
 "data": {"conditions": {"$or": [
   {"value": "Terapia", "operator": "contains", "field": null, "category": "lastIncomingMessage"},
   {"field": null, "category": "lastIncomingMessage", "value": "Terapi", "operator": "contains"},
   {"category": "lastIncomingMessage", "value": "Videollamada", "operator": "contains", "field": null}
 ]}}
}
```

---

### 3.5 `jumpTo` y `triggerWorkflow` — saltos

#### `jumpTo` — salto dentro del mismo workflow

```json
{"data": {"stepId": "730464", "maxJumps": 1}, "parentId": "db8d67", "type": "jumpTo", "name": "Saltar a servicio 2", "id": "54e19c"}
```

| Campo | Tipo | Notas |
|---|---|---|
| `data.stepId` | `str` (id hex local) | Destino. Tipos de destino observados: `sendMessage` (37), `askQuestion` (21), `branch` (19), `addComment` (1). **Nunca apunta a un `*Connector`.** **[OBS]** |
| `data.maxJumps` | `int` | `1` (75), `2` (2), `4` (1). Tope de repeticiones para evitar bucles infinitos. **[OBS]** |

Es el mecanismo que permite **converger** ramas (el grafo base es un árbol estricto). Siempre terminal. **[OBS]**

#### `triggerWorkflow` — salto a OTRO workflow

```json
{"name": "Inicia WF Empleados", "type": "triggerWorkflow", "id": "7f83f0", "parentId": "70358a", "data": {"stepId": null, "workflowId": 1700000000000101}}
```

| Campo | Tipo | Notas |
|---|---|---|
| `data.workflowId` | `int` | El `id` raíz del workflow destino. |
| `data.stepId` | `str \| null` | `null` (4/19) = entrar por el trigger del destino. Un id hex (15/19) = entrar **en un step concreto** del workflow destino. |

Siempre terminal. **[OBS]**

#### `connectedToWorkflows` / `connectedByWorkflows` (nivel raíz)

**Verificado**: `connectedToWorkflows` es un **espejo exacto y derivable** de los steps `triggerWorkflow`
del archivo (2/2 archivos con ambas cosas coinciden al 100%). **[OBS]**

```jsonc
"connectedToWorkflows": [
  {"workflowId": 1700000000000101, "fromStepId": "7f83f0"},                      // sin toStepId cuando data.stepId es null
  {"workflowId": 1700000000000202, "toStepId": "4b6036", "fromStepId": "a2520d"}
]
```

- `fromStepId` = `id` del step `triggerWorkflow` **en este archivo**.
- `workflowId` = `data.workflowId` de ese step.
- `toStepId` = `data.stepId` de ese step. **Se omite la clave** cuando es `null`.

`connectedByWorkflows` es el **índice inverso** (quién apunta a mí). Se omite la clave raíz completa si
nadie apunta. Sus entradas tienen `workflowId` = id del workflow *origen*, `fromStepId` = id del step
`triggerWorkflow` *en el origen*, `toStepId` = id del step *en este archivo*. **[OBS]**

⚠️ **[INF]** `connectedByWorkflows` es metadato de solo lectura para la UI; probablemente el importador
lo ignora o lo recalcula. `connectedToWorkflows` conviene emitirlo consistente.

---

### 3.6 `updateContactTag` — añadir / quitar tag

```json
{"data": {"value": [50003], "action": "addTag"}, "parentId": "d0d662", "name": "Tag OrgB", "type": "updateContactTag", "id": "6fe28e"}
```

| Campo | Tipo | Valores observados |
|---|---|---|
| `data.action` | `str` | `"addTag"` y `"removeTag"` (este, en el ANEXO 2) **[OBS]** |
| `data.value` | `array<int>` | **IDs numéricos de tag**, no nombres. Siempre 1 elemento en el corpus. Los IDs vistos van de 5 a 7 dígitos |

⚠️ **Los tags se referencian por ID numérico global de la cuenta.** Hay que resolverlos vía API antes de
escribir el JSON. **[OBS]**

---

### 3.7 `updateContactField` — actualizar campo de contacto

```json
{"parentId": "fa7512", "id": "db8d67", "name": "Guarda nombre org OrgA", "data": {"contactField": "save_info", "contactFieldValue": "OrgA"}, "type": "updateContactField"}
```

| Campo | Tipo | Notas |
|---|---|---|
| `data.contactField` | `str` | **nombre/slug del campo**, no id. Ver §5.3. |
| `data.contactFieldValue` | `str` | Siempre string, incluso para campos numéricos. Acepta `{{…}}`. **[OBS]** |

---

### 3.8 `assignTo` — asignar conversación

```json
{
 "data": {
  "onlyOnlineUsers": false,
  "userId": 1003,
  "connectors": ["52622e"],
  "onlyUsersContactsLess": null,
  "assignTo": "specificUser",
  "teamId": null,
  "assignmentLogic": "RoundRobin",
  "timeout": {"value": 7, "unit": "days"}
 },
 "name": "Assign To #11",
 "id": "56bef7",
 "parentId": "eb5e41",
 "type": "assignTo"
}
```

| Campo | Tipo | Valores observados |
|---|---|---|
| `data.assignTo` | `str` | **solo `"specificUser"`** (9/9). **[INF]** existirán `"team"`, `"unassign"`, `"anyUser"` — **[NO-OBS]** |
| `data.userId` | `int` | `1001`, `1002`, `1003`. Obligatorio con `specificUser`. |
| `data.teamId` | `null` | `null` en 9/9. |
| `data.assignmentLogic` | `str` | `"RoundRobin"` en 9/9. **Nótese el CamelCase con mayúscula inicial**, distinto al resto del esquema. |
| `data.onlyOnlineUsers` | `bool` | `false` en 9/9. |
| `data.onlyUsersContactsLess` | `int \| null` | `null` en 9/9. **[INF]** número máximo de contactos abiertos para elegir agente. |
| `data.timeout` | `object` | `{"value": 7, "unit": "days"}` en 9/9. |
| `data.connectors` | `array[1]` | Un solo `assignToConnector` con `connectorType: "success"`. |

⚠️ Las 8 claves están presentes en 9/9 aunque sean `null`. **[INF]** conviene emitirlas todas.

**No existe un step `unassign`** en este corpus. **[NO-OBS]**

---

### 3.9 `addComment` — comentario interno (notifica agentes)

```json
{"name": "Add Comment #2", "id": "4a9b3a", "type": "addComment", "parentId": "265e64", "data": {"comment": "{{@user.1002}} , {{@user.1003}} Asignar caso de Chat.\n\nCompartir información del siguiente comment a la psico asignada 👇🏼"}}
```

Un solo campo: `data.comment` (`str`). Máx observado: 298 chars. **[OBS]**

Menciones: `{{@user.<userId>}}` — sintaxis **distinta** a las variables `$` (§5). 13 usos. **[OBS]**

Otro ejemplo real con interpolación:

```json
{"id": "0d6079", "name": "Add Comment #4", "parentId": "94d154", "type": "addComment", "data": {"comment": "Organización: {{$contact.save_info}} \nTeléfono: +{{$contact.phone}} \nOtros datos proporcionados:\n{{$contact.observaciones}}"}}
```

---

### 3.10 `closeConversation` — cerrar conversación

```json
{"name": "Close Conversation #3", "id": "867bb0", "type": "closeConversation", "data": {"category": "", "summary": "Cedula agregada {{$workflow.add_new_id}}"}, "parentId": "d00e43"}
```

| Campo | Tipo | Valores observados |
|---|---|---|
| `data.category` | `str` | `""` en **16/16**. **[INF]** es la "closing note category" de la cuenta; string vacío = ninguna. |
| `data.summary` | `str` | `""` en 15/16; una con texto + `{{$workflow.…}}`. |

Siempre terminal (0 hijos, 16/16). **[OBS]**

**No hay step `openConversation` en el corpus.** **[NO-OBS]**

---

### 3.11 `httpRequest` — petición HTTP (ver §6 para el detalle)

```json
{
 "name": "HTTP Request #1",
 "id": "905d8a",
 "type": "httpRequest",
 "parentId": "be7ac3",
 "data": {
  "headers": [],
  "contentTypeHeader": "application/json",
  "method": "post",
  "responseMap": [],
  "body": "{\n  \"contact\": {\n    \"cedula_co\": \"{{$contact.cedula_co}}\", \n    \"id\": \"{{$contact.id}}\",\n    \"phone\": \"+{{$contact.phone}}\",\n    \"firstName\": \"{{$contact.firstname}} \",\n    \"lastName\": \"{{$contact.lastname}}\",\n    \"canal\": \"{{$contact.canal}}\"\n  }\n}",
  "url": "https://tu-n8n.ejemplo.com/webhook/validar",
  "saveResponse": {"variable": null}
 }
}
```

---

### 3.12 `addGoogleSheetRow` — añadir fila a Google Sheets

```json
{
 "parentId": "f42548",
 "id": "734a26",
 "name": "Add Google Sheets Row #1",
 "type": "addGoogleSheetRow",
 "data": {
  "columns": ["Nombre del trabajador", "País", "Puesto", "Servicio"],
  "spreadsheetName": "Control de sesiones",
  "email": "agente@ejemplo.com",
  "spreadsheetId": "ID_DE_LA_HOJA_DE_CALCULO",
  "sheetName": "Sheet2",
  "rowValues": ["{{$contact.firstname}}", "{{$contact.country}}", "{{$contact.observaciones}}", "{{$contact.lastname}}"]
 }
}
```

| Campo | Tipo | Notas |
|---|---|---|
| `data.email` | `str` | **Cuenta de Google conectada** en respond.io (integración OAuth). No es un destinatario. |
| `data.spreadsheetId` | `str` | ID de Google Drive. |
| `data.spreadsheetName` | `str` | Nombre legible (caché para la UI). |
| `data.sheetName` | `str` | Nombre de la hoja (`"Sheet2"`, etc.). |
| `data.columns` | `array<str>` | Cabeceras de la hoja. **Snapshot** leído de la hoja. |
| `data.rowValues` | `array<str>` | Valores a escribir, **posicionalmente alineados con `columns`**. Acepta `{{…}}`. |

⚠️ `columns` y `rowValues` deberían tener la misma longitud; en el corpus **sí coinciden** siempre. **[OBS]**
⚠️ Requiere que la integración de Google Sheets ya esté autorizada con ese `email`. **[INF]**

---

### 3.13 `dateTime` + `dateTimeConnector` — horario / fecha y hora

```json
{
 "name": "Check Time",
 "id": "f109b2",
 "type": "dateTime",
 "parentId": 1,
 "data": {
  "condition": "isNotWithin",
  "action": "businessHours",
  "timezone": "America/Guatemala",
  "startDateTime": null,
  "endDateTime": null,
  "times": [
    {"startTime": "00:00", "disabled": false, "endTime": "05:59", "day": "mon"},
    {"startTime": "00:00", "disabled": false, "endTime": "05:59", "day": "tue"},
    {"startTime": "00:00", "disabled": false, "endTime": "05:59", "day": "wed"},
    {"startTime": "00:00", "disabled": false, "endTime": "05:59", "day": "thu"},
    {"startTime": "00:00", "disabled": false, "endTime": "05:59", "day": "fri"},
    {"startTime": "00:00", "disabled": false, "endTime": "05:59", "day": "sat"},
    {"startTime": "00:00", "disabled": false, "endTime": "05:59", "day": "sun"}
  ],
  "connectors": ["31f40c", "91a8bf"]
 }
}
```

| Campo | Tipo | Valores observados |
|---|---|---|
| `data.action` | `str` | `"businessHours"` (2/2). **[INF]** existiría `"dateRange"` usando `startDateTime`/`endDateTime` — **[NO-OBS]** |
| `data.condition` | `str` | `"isWithin"` (1), `"isNotWithin"` (1) |
| `data.timezone` | `str` | IANA tz. `"America/Guatemala"` (2/2) |
| `data.times` | `array` | **Exactamente 7 elementos, uno por día**, `day` ∈ `mon tue wed thu fri sat sun` en ese orden. **[OBS]** |
| `data.times[].startTime` / `.endTime` | `str` | `"HH:MM"` 24h |
| `data.times[].disabled` | `bool` | `false` en 14/14. **[INF]** `true` = ese día no cuenta |
| `data.startDateTime` / `.endDateTime` | `null` | `null` en 2/2 |
| `data.connectors` | `array[2]` | `[success, failure]` |

`success` = la condición se cumple; `failure` = no se cumple. **[INF]**

---

### 3.14 `wait` — espera / delay

```json
{"name": "Wait #1", "id": "11e261", "type": "wait", "data": {"value": 15, "unit": "minutes"}, "parentId": "78a2f8"}
```

| Campo | Tipo | Valores observados |
|---|---|---|
| `data.value` | `int` | `15`, `1` |
| `data.unit` | `str` | `"minutes"` (2/2). **[INF]** también `hours`, `days` (vistos en `timeout`) |

---

### 3.15 `aiAgent` + `aiAgentConnector` — AI Agent nativo de respond.io

Dos "objetivos" (`payload.type`) observados.

#### 3.15.1 `payload.type = "get_customer_information"`

Recolecta datos del usuario y los guarda en **variables de workflow**.

```json
{
 "id": "64f69a",
 "type": "aiAgent",
 "name": "Preguntar organización",
 "parentId": "e50302",
 "data": {
  "payload": {
   "type": "get_customer_information",
   "instructions": "Your primary objective is to collect the organization name from the user. Please adhere to the following tasks:\n1. Direct Inquiry: Prompt the user to provide the name of their organization…",
   "persona": "Responde al inicio con algo como \"¿Sería tan amable de indicarnos si tiene algún código…\"",
   "variables": [
     {"name": "Org", "type": "text", "required": true,
      "description": "Guarda el nombre de la organización que el usuario brinde…"}
   ]
  },
  "timeout": {"value": 1, "unit": "hours"},
  "connectors": ["aec155", "817510", "b4431e", "08554e"]
 }
}
```

| Campo | Tipo | Notas |
|---|---|---|
| `payload.type` | `str` | `"get_customer_information"` |
| `payload.instructions` | `str` | Prompt de tarea (en inglés en ambos casos, texto plantilla de respond.io). |
| `payload.persona` | `str` | Prompt de personalidad/negocio (en español, editado por el usuario). |
| `payload.variables` | `array` | Cada uno: `{name, type, required, description}`. `type` observado: `"text"`. `required`: `true`. Estas variables pasan a ser `{{$workflow.<name>}}`. |

#### 3.15.2 `payload.type = "answer_question"`

Responde con base de conocimiento.

```json
{
 "id": "b540ce",
 "type": "aiAgent",
 "name": "Información alianzas",
 "parentId": "bfbcf9",
 "data": {
  "payload": {
   "type": "answer_question",
   "instructions": "You are instructed to answer questions based on the knowledge source(s) assigned…",
   "persona": "Brindas información sobre los servicios para organizaciones o B2B…",
   "knowledgeSourceIds": [9001, 9002],
   "useModelKb": false,
   "useSnippet": false
  },
  "timeout": {"unit": "hours", "value": 1},
  "connectors": ["c2e92d", "23e680", "a4e260", "730262", "a63b6a"]
 }
}
```

| Campo | Tipo | Notas |
|---|---|---|
| `payload.knowledgeSourceIds` | `array<int>` | IDs globales de fuentes de conocimiento de la cuenta. |
| `payload.useModelKb` | `bool` | `false`. **[INF]** usar el conocimiento general del modelo. |
| `payload.useSnippet` | `bool` | `false`. **[INF]** usar snippets guardados. |
| *(no lleva `variables`)* | | |

#### Conectores de `aiAgent`

Orden observado en `data.connectors`:

```json
{"data": {"connectorType": "success"},                     "name": "Success",                    "type": "aiAgentConnector", "parentId": "64f69a", "id": "aec155"}
{"data": {"connectorType": "failure"},                     "name": "Failure: Others",            "type": "aiAgentConnector", "parentId": "64f69a", "id": "817510"}
{"data": {"connectorType": "aiAgentFailureHandover"},      "name": "Handover To Human",          "type": "aiAgentConnector", "parentId": "64f69a", "id": "b4431e"}
{"data": {"connectorType": "timeout"},                     "name": "Failure: Idle",              "type": "aiAgentConnector", "parentId": "64f69a", "id": "08554e"}
{"data": {"connectorType": "aiAgentFailureCannotAnswer"},  "name": "Handle Unanswered Question", "type": "aiAgentConnector", "parentId": "b540ce", "id": "a63b6a"}
```

Combinaciones observadas: `(success, failure)`; `(success, failure, aiAgentFailureHandover, timeout)`;
`(success, failure, aiAgentFailureHandover, timeout, aiAgentFailureCannotAnswer)`. **[OBS]** —
`aiAgentFailureCannotAnswer` solo se vio en `answer_question`. **[INF]** es específico de ese objetivo.

---

## 4. Triggers

Un solo step `trigger` por workflow, `id: 1`, `parentId: -1`, **sin `name`**.

### 4.1 Tipos observados (4 de N)

| `data.type` | n | Campos de `data` |
|---|---:|---|
| `contactFieldUpdated` | 4 | `type`, `conditions`, `contactField`, `oncePerContact` |
| `manualTrigger` | 3 | **solo `type`** |
| `conversationOpened` | 2 | `type`, `conditions`, `oncePerContact` |
| `shortcut` | 1 | `type`, `icon`, `name`, `description`, `fields` |

**[NO-OBS]**: `messageReceived` / `conversationClosed` / `contactCreated` / `contactTagAdded` /
`webhook` / `conversationAssigned`. Existen en el producto pero no en este corpus.

### 4.2 `contactFieldUpdated`

Dispara cuando cambia el campo de contacto indicado. Es el mecanismo usado para "atajos por campo"
(FAQ, asignaciones).

```json
{"id": 1, "parentId": -1, "type": "trigger", "data": {"type": "contactFieldUpdated", "conditions": [], "contactField": "faq", "oncePerContact": false}}
```

- `contactField`: slug del campo — observados `faq`, `validacion`, `consejer_a_a_cargo_de`,
  `terapia_a_cargo_de`.
- `conditions`: **array vacío `[]`** en 4/4 (¡no objeto!). **[OBS]**
- `oncePerContact`: `false` en 4/4.

### 4.3 `conversationOpened`

```json
{"id": 1, "parentId": -1, "type": "trigger", "data": {"type": "conversationOpened", "conditions": {"$and": [{"category": "source", "field": null, "operator": "isEqualTo", "value": "contact"}]}, "oncePerContact": false}}
```

- `conditions` aquí **sí** usa el formato `{$and: [Cond]}` de §3.4, con una `category` propia del
  trigger: **`"source"`** con valor `"contact"` (= la abrió el contacto, no un agente). **[OBS]**
- Segundo ejemplo real, con condición **vacía pero presente** (bug/artefacto de la UI, y aun así el
  workflow está publicado):

```json
{"id": 1, "parentId": -1, "type": "trigger", "data": {"type": "conversationOpened", "conditions": {"$and": [{"category": "", "field": "", "value": "", "operator": ""}]}, "oncePerContact": false}}
```

### 4.4 `manualTrigger`

El más simple: solo `type`. Se dispara desde la UI del agente.

```json
{"id": 1, "parentId": -1, "type": "trigger", "data": {"type": "manualTrigger"}}
```

### 4.5 `shortcut` — atajo manual con formulario

El más rico. Define un **botón de atajo** con icono, nombre y un **formulario de campos** cuyos valores
quedan como variables de workflow.

```json
{
 "id": 1,
 "parentId": -1,
 "type": "trigger",
 "data": {
  "type": "shortcut",
  "icon": "/files/20002/1001/1700000000000/pregunta_1_.png",
  "name": "Ruta por organización",
  "description": "",
  "fields": [
    {"name": "Referir a un aliado", "variable": "Aliado", "type": "list", "required": false,
     "values": ["PreguntaQuienRefiere", "Referir a un aliado"]},
    {"name": "ACME", "variable": "ACME", "type": "list", "required": false,
     "values": ["0. Comprobar datos", "Recordatorio Chat", "Recordatorio Terapia", "1.2 DeseaConsejeria?", "Info no encontrada", "UsuarioNoResponde", "ASIGNAR TERAPIA", "PREGUNTAR NIT"]},
    {"name": "Globex", "variable": "Globex", "type": "list", "required": false,
     "values": ["0. Comprobar datos", "1. Info Consejeria", "2. Info Terapia"]}
  ]
 }
}
```

| Campo | Tipo | Notas |
|---|---|---|
| `icon` | `str` | **Ruta relativa** al CDN (`/files/{botId}/{userId}/{ts}/{slug}.png`), sin host. Formato distinto al de los `attachment` (que llevan URL absoluta). **[OBS]** |
| `name` | `str` | Rótulo del atajo. |
| `description` | `str` | `""`. |
| `fields` | `array` | Campos del formulario. |
| `fields[].name` | `str` | Etiqueta visible. |
| `fields[].variable` | `str` | Nombre de la variable → `{{$workflow.<variable>}}` y `{"category":"variable","field":"<variable>"}`. |
| `fields[].type` | `str` | `"list"` en 9/9. **[INF]** existirían `text`, `number` — **[NO-OBS]**. |
| `fields[].required` | `bool` | `false` en 9/9. |
| `fields[].values` | `array<str>` | Opciones del desplegable. 1–8 opciones observadas. |

---

## 5. Variables e interpolación

### 5.1 Sintaxis

**`{{namespace.nombre}}`** — dobles llaves, sin espacios internos en ninguno de los 189 usos observados. **[OBS]**

Namespaces observados y su frecuencia:

| Namespace | usos | Significado |
|---|---:|---|
| `$contact` | 86 | Campo del contacto (estándar o personalizado) |
| `$workflow` | 31 | Variable creada dentro del workflow |
| `$system` | 19 | Valores del sistema |
| `@user` | 13 | Mención de agente (solo en `addComment`) |
| `$assignee` | 1 | Datos del agente asignado |
| `1`, `2` (numéricos) | 54 | **Placeholders de plantilla WhatsApp**, NO variables de respond.io |

⚠️ Las menciones usan **`@`** en vez de `$`: `{{@user.1002}}` (con el **user ID numérico**). **[OBS]**

### 5.2 Dónde se puede interpolar (campos donde se observó `{{…}}`)

| Step / campo | Observado |
|---|---|
| `sendMessage.data.payload[].message.text` | sí |
| `askQuestion.data.question.text` | sí |
| `addComment.data.comment` | sí |
| `addGoogleSheetRow.data.rowValues[]` | sí (el uso más denso) |
| `httpRequest.data.body` | sí |
| `closeConversation.data.summary` | sí |
| `updateContactField.data.contactFieldValue` | sí (varias variables en un mismo valor) |
| `sendConversionsApiEvent.data.payload.*` | sí |
| `httpRequest.data.url` | **[INF]** — no observado con `{{}}` |
| `branchConnector` … `value` | **[NO-OBS]** — nunca se vio `{{}}` dentro de una condición |

### 5.3 Catálogo de variables observadas

#### `$contact.*` (86 usos)

| Variable | usos | Comentario |
|---|---:|---|
| `{{$contact.firstname}}` | 19 | **minúscula** en interpolación |
| `{{$contact.phone}}` | 19 | sin `+`; los workflows escriben `"+{{$contact.phone}}"` a mano |
| `{{$contact.lastname}}` | 17 | minúscula |
| `{{$contact.save_info}}` | 4 | campo personalizado |
| `{{$contact.cedula_co}}` / `cedula_sv` / `cedula_hn` / `cedula_cr` | 4 c/u | campos personalizados |
| `{{$contact.id}}` | 4 | id interno del contacto |
| `{{$contact.canal}}` | 4 | campo personalizado |
| `{{$contact.observaciones}}` | 2 | campo personalizado |
| `{{$contact.country}}` | 1 | |

⚠️ **Inconsistencia de casing importante**: en **interpolación** los campos estándar van en **minúscula**
(`{{$contact.firstname}}`, `{{$contact.lastname}}`, `{{$contact.country}}`), pero en **condiciones** y en
`saveResponse.field` van en **camelCase** (`firstName`, `lastName`, `countryCode`). Ambos aparecen en
workflows publicados. **[OBS]** — al generar JSON hay que respetar cada convención en su sitio.

#### `$workflow.*` (31 usos)

Variables **de ámbito workflow**. Se **declaran** en uno de tres sitios y se **usan** después:

| Se declara en | Cómo |
|---|---|
| `askQuestion.data.saveResponse.variable` | `"codigo"`, `"nit"`, `"nombre"`, `"servicio"`, `"consentimiento"`, `"tratamiento"`, `"add_new_id"`, `"cedula"`, `"number"`, … |
| `aiAgent.data.payload.variables[].name` | `"Org"`, `"brindarinfo"` |
| `trigger(shortcut).data.fields[].variable` | `"Aliado"`, `"ACME"`, `"OrgA"`, `"OrgB"`, `"Globex"`, `"OrgC"`, `"OrgD"`, `"OrgE"`, `"Other"` |

Se **usan** en dos formas:
- Interpolación: `{{$workflow.add_new_id}}`
- Condición: `{"category": "variable", "field": "add_new_id", "operator": "…", "value": "…"}`
  (⚠️ **sin el prefijo `$workflow.`** — solo el nombre desnudo)

**Verificación cruzada**: en los 10 archivos, **toda variable usada está declarada** en ese mismo
archivo. 0 referencias colgantes. Las variables **no cruzan de workflow a workflow**. **[OBS]**

Lista completa por archivo:

| Archivo | Variables declaradas |
|---|---|
| `Atención principal` | `Org`, `brindarinfo` |
| `Bot de empleados` | `codigo`, `nit`, `nombre`, `servicio` |
| `Confirmación regional` | `consentimiento`, `consentimientoco`, `consentimientohn`, `consentimientos`, `tratamiento`, `tratamientoco`, `tratamientohn`, `tratamientos` |
| `Validación de documento` | `add_new_id`, `cedula`, `cedulacr`, `cedulahn`, `cedulasv`, `id_cr`, `id_hn`, `id_sv` |
| `Respuestas automáticas` | `number` |
| `Ruta por organización` | `Aliado`, `ACME`, `OrgC`, `OrgB`, `Globex`, `Other`, `OrgD`, `OrgA`, `OrgE` |
| `Asignación por servicio`, `Asignación con plantillas`, `Asignación por horario`, `FAQ` | *(ninguna)* |

#### `$system.*` (19 usos)

Solo uno observado: `{{$system.current_datetime}}` — usado siempre en `addGoogleSheetRow.rowValues`. **[OBS]**

#### `$assignee.*` (1 uso)

`{{$assignee.lastname}}` — en `addGoogleSheetRow.rowValues`. **[OBS]**

#### `@user.*` (13 usos)

`{{@user.<userId>}}`, p. ej. `{{@user.1001}}`. Solo en `addComment`. **[OBS]**

### 5.4 Campos de contacto referenciados en todo el corpus

| Campo | usos | Tipo |
|---|---:|---|
| `terapia_a_cargo_de` | 19 | personalizado |
| `countryCode` | 15 | **estándar** |
| `save_info` | 12 | personalizado |
| `validacion` | 11 | personalizado |
| `consejer_a_a_cargo_de` | 10 | personalizado |
| `faq` | 10 | personalizado |
| `firstName` | 6 | **estándar** |
| `canal` | 4 | personalizado |
| `observaciones` | 3 | personalizado |
| `lastName` | 1 | **estándar** |
| `cedula_co`, `cedula_sv`, `cedula_hn`, `cedula_cr` | 1 c/u | personalizado |

Los campos personalizados usan **slug en snake_case ASCII**: nótese `consejer_a_a_cargo_de`, que es
"Consejería a cargo de" con la `í` sustituida por `_`. → El slug se genera **transliterando y
reemplazando cada carácter no-ASCII por `_`**. **[INF, fuerte]**

---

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

## 7. Reglas, invariantes y límites observados

### 7.1 Invariantes duros (se cumplen en 100% del corpus) — tratar como obligatorios

1. Exactamente **1** step `trigger`, con `id: 1` (entero), `parentId: -1` (entero), **sin `name`**.
2. Todo step no-trigger tiene `id` = **string hex de 6 chars** `[0-9a-f]{6}`, único dentro del archivo.
3. Todo step tiene las claves `id`, `parentId`, `type`, `data`. Todo step no-trigger tiene además `name`.
4. `data` siempre existe, aunque el tipo no tenga config (`branch` solo lleva `connectors`).
5. Cero huérfanos: todo `parentId` string existe como `id` en el mismo array.
6. `trigger` tiene exactamente 1 hijo.
7. `branch` tiene ≥2 `branchConnector` hijos y **exactamente uno con `conditions: null`**.
8. `askQuestion` tiene 2 conectores en orden `success`, `failure`, o 3 si se suma `timeout` (ver el anexo).
9. `assignTo` tiene exactamente 1 conector `success`.
10. `dateTime` tiene exactamente 2 conectores `success`, `failure`.
11. `sendMessage.data.connectors` es **siempre `[]`**, aunque tenga hijo.
12. `sendMessage.data.payload` tiene **longitud 1**.
13. `jumpTo`, `triggerWorkflow`, `closeConversation` **no tienen hijos**.
14. `jumpTo.data.stepId` nunca apunta a un `*Connector`.
15. `connectedToWorkflows` es derivable 1:1 de los steps `triggerWorkflow`.
16. Toda variable `$workflow.X` usada está declarada en el mismo archivo.
17. `dateTime.data.times` tiene exactamente 7 entradas (`mon`…`sun`).

### 7.2 IDs: locales vs globales

| Cosa | Ámbito | Formato |
|---|---|---|
| `id` del workflow (raíz) | **GLOBAL** de cuenta | `int` 16 dígitos |
| `id` de step | **LOCAL** al workflow | `str` hex 6 |
| Tag ID (`updateContactTag.data.value[]`, `contactTag` condition) | **GLOBAL** | `int` |
| User ID (`assignTo.userId`, `publishedBy`, `{{@user.N}}`) | **GLOBAL** | `int` |
| Channel ID (`sendMessage.data.channelId`, `lastInteractedChannel` value) | **GLOBAL** | `int` |
| `knowledgeSourceIds` | **GLOBAL** | `int` |
| Template `id` / `namespace` / `botId` | **GLOBAL** (y de Meta) | `int` / `str` |
| Nombre de campo de contacto | **GLOBAL** por slug | `str` |
| Nombre de variable de workflow | **LOCAL** | `str` |

⚠️ Todo lo "GLOBAL" **hay que resolverlo contra la cuenta real** antes de generar el JSON. Un import con
un tag ID o channel ID inexistente probablemente falla o queda roto silenciosamente. **[INF]**

### 7.3 Longitudes observadas (NO son límites confirmados, solo el rango visto)

| Campo | mín | máx |
|---|---:|---:|
| raíz `name` | 3 | 45 |
| step `name` | 2 | 39 |
| `sendMessage` texto | 39 | **1177** |
| `askQuestion.question.text` | 19 | 506 |
| `addComment.comment` | — | 298 |
| opción de `multiple` | 1 | 20 |
| nº de opciones `multiple` | 2 | 6 |
| nº de conectores de un `branch` | 2 | 14 |
| steps por workflow | 31 | 171 |
| condiciones dentro de un `$or` | 1 | 10 |

**[INF]** los límites reales de WhatsApp aplicarán en runtime: 1024 chars en botones/listas, 20 chars por
etiqueta de botón (coincide sospechosamente con el máx observado de 20), 24 chars en el título de lista,
máx 3 quick-reply buttons / 10 filas de lista.

### 7.4 Cosas que pueden romper un import — riesgos identificados

| Riesgo | Detalle |
|---|---|
| **ID de workflow duplicado** | Si `id` raíz coincide con uno existente, **[INF]** sobreescribe o falla. Para crear uno nuevo, generar `id` nuevo (o dejar que respond.io lo asigne — no verificado). |
| **IDs de step no hex-6** | Todo el corpus usa `[0-9a-f]{6}`. Usar otro formato es riesgo. **[INF]** |
| **Colisión de id de step** | Debe ser único dentro del archivo. |
| **Falta el "Else"** | Un `branch` sin conector `conditions:null` es una forma nunca vista. **[INF]** riesgo alto. |
| **Conectores faltantes** | `askQuestion` sin ambos conectores, `assignTo` sin `success`… nunca visto. |
| **`connectors` desincronizado** | Debe coincidir exactamente con los hijos por `parentId` (excepto `sendMessage`, que va vacío). |
| **Tag/user/channel/knowledge ID inexistente** | Referencias globales que deben existir en la cuenta. |
| **`attachment.url` externa** | Todo el corpus usa CDN propio. Una URL externa **[INF]** puede rechazarse. |
| **Plantilla WhatsApp inventada** | `template.id`/`namespace`/`status:"approved"` tienen que corresponder a una plantilla real aprobada. |
| **Google Sheets sin OAuth** | `email` debe ser una cuenta ya conectada. |
| **`method` en mayúsculas** | El corpus usa `"post"` minúscula. |
| **`body` como objeto en vez de string** | `httpRequest.data.body` es **string**. |
| **`jumpTo` a un conector** | Nunca observado; apuntar solo a steps "reales". |
| **`maxJumps` ausente** | Presente en 78/78. |

### 7.5 Cosas que NO importan

- **Orden de las claves** dentro de cada objeto (es aleatorio en el corpus).
- **Orden del array `workflow`** (el padre a veces va después del hijo).
- **Posición del "Else"** dentro de `data.connectors`.
- **Nombres de los steps** (`name`) — hay 51 nombres duplicados dentro de un mismo archivo; no son claves.
- **Formato (minificado vs indentado)** — el export viene minificado, pero es JSON estándar.

---

## 8. Plantilla mínima válida (construida, NO exportada — verificar antes de usar)

> ⚠️ Esta plantilla es **[INF]**: se construyó respetando todos los invariantes del §7.1, pero **no se ha
> probado un import real**. Los valores `<<…>>` deben sustituirse por IDs reales de la cuenta.

### 8.1 El mínimo absoluto: trigger manual + un mensaje

```jsonc
{
  // OBLIGATORIO. int 16 dígitos. Patrón observado: epoch_ms(13) + 3 dígitos.
  "id": 1787000000000001,

  // OBLIGATORIO. Nombre visible.
  "name": "WF Mínimo",

  // OBLIGATORIO (puede ser "").
  "description": "",

  // OBLIGATORIO. Único valor OBSERVADO: "published". "draft" es INFERIDO.
  "status": "published",

  // OBLIGATORIO. User IDs reales de la cuenta.
  "publishedBy": 1001,
  "createdBy": 1001,

  // OBLIGATORIO. Epoch en MILISEGUNDOS.
  "publishedAt": 1787000000000,
  "updatedAt": 1787000000000,
  "createdAt": 1787000000000,

  // OBLIGATORIO (puede ser []). Debe reflejar los steps triggerWorkflow (aquí ninguno).
  "connectedToWorkflows": [],
  // "connectedByWorkflows" se OMITE cuando nadie apunta a este workflow.

  // OBLIGATORIO. Las 4 subclaves aparecen en 10/10.
  "settings": {
    "exitCondition": {
      "incomingMessage": false,
      "outgoingMessage": false,
      "manualAssignment": false
    },
    "manualEjection": true
  },

  // OBLIGATORIO. Array plano de steps.
  "workflow": [
    {
      // OBLIGATORIO: exactamente un trigger, id entero 1, parentId entero -1, SIN "name".
      "id": 1,
      "parentId": -1,
      "type": "trigger",
      "data": { "type": "manualTrigger" }
    },
    {
      // id: hex 6 chars, único en el archivo. OBLIGATORIO.
      "id": "a1b2c3",
      // parentId: 1 = hijo directo del trigger. OBLIGATORIO.
      "parentId": 1,
      "type": "sendMessage",
      "name": "Send a Message #1",
      "data": {
        // OBLIGATORIO y SIEMPRE [] en sendMessage (vestigial).
        "connectors": [],
        // OBLIGATORIO. Longitud 1.
        "payload": [
          { "message": { "type": "text", "text": "Hola 👋" } }
        ],
        // OBLIGATORIO. null = canal de la conversación actual.
        "channelId": null
      }
    }
  ]
}
```

### 8.2 Plantilla ampliada con los patrones más usados

```jsonc
{
  "id": 1787000000000002,
  "name": "WF Referencia",
  "description": "",
  "status": "published",
  "publishedBy": 1001,
  "publishedAt": 1787000000000,
  "updatedAt": 1787000000000,
  "createdBy": 1001,
  "createdAt": 1787000000000,
  "connectedToWorkflows": [
    // ESPEJO EXACTO del step triggerWorkflow "ff0011" de más abajo.
    { "workflowId": 1700000000000101, "fromStepId": "ff0011" }
  ],
  "settings": {
    "exitCondition": { "incomingMessage": false, "outgoingMessage": false, "manualAssignment": false },
    "manualEjection": true
  },
  "workflow": [

    // ── TRIGGER ────────────────────────────────────────────────────────────
    { "id": 1, "parentId": -1, "type": "trigger",
      "data": { "type": "contactFieldUpdated",
                "conditions": [],              // OJO: ARRAY vacío en este tipo de trigger
                "contactField": "faq",         // slug del campo de contacto
                "oncePerContact": false } },

    // ── PREGUNTA con guardado en variable ──────────────────────────────────
    { "id": "aa0001", "parentId": 1, "type": "askQuestion", "name": "Pregunta servicio",
      "data": {
        "connectors": ["aa0002", "aa0003"],   // OBLIGATORIO: [success, failure] en ese orden
        "question": {
          "type": "multiple",                  // text | multiple | number
          "text": "¿Qué servicio deseas?\n1️⃣ Consejería\n2️⃣ Terapia",
          "options": ["1", "2"]                // OBLIGATORIO aunque sea [] en text/number
        },
        "saveResponse": {
          "field": null,                       // campo de contacto  … o
          "variable": "servicio",              // variable de workflow  (mutuamente excluyentes)
          "tag": false                         // OBLIGATORIO
        },
        "timeout": { "value": 7, "unit": "days" }   // OBLIGATORIO
      } },
    { "id": "aa0002", "parentId": "aa0001", "type": "askQuestionConnector", "name": "Success",
      "data": { "connectorType": "success" } },
    { "id": "aa0003", "parentId": "aa0001", "type": "askQuestionConnector", "name": "Failure: Invalid",
      "data": { "connectorType": "failure" } },

    // Reintento: la rama failure salta de vuelta a la pregunta
    { "id": "aa0004", "parentId": "aa0003", "type": "jumpTo", "name": "Reintentar",
      "data": { "stepId": "aa0001", "maxJumps": 1 } },   // ambos campos OBLIGATORIOS

    // ── BRANCH ─────────────────────────────────────────────────────────────
    { "id": "bb0001", "parentId": "aa0002", "type": "branch", "name": "Branch #1",
      "data": { "connectors": ["bb0002", "bb0003", "bb0099"] } },   // debe = hijos por parentId

    { "id": "bb0002", "parentId": "bb0001", "type": "branchConnector", "name": "Consejería",
      "data": { "conditions": { "$and": [
        { "category": "variable", "field": "servicio", "operator": "isEqualTo", "value": "1" }
      ] } } },

    { "id": "bb0003", "parentId": "bb0001", "type": "branchConnector", "name": "Terapia",
      "data": { "conditions": { "$or": [
        { "category": "lastIncomingMessage", "field": null, "operator": "contains", "value": "Terapia" },
        { "category": "lastIncomingMessage", "field": null, "operator": "contains", "value": "Videollamada" }
      ] } } },

    // OBLIGATORIO: exactamente un connector con conditions == null (el "Else")
    { "id": "bb0099", "parentId": "bb0001", "type": "branchConnector", "name": "Else",
      "data": { "conditions": null } },

    // ── ACCIONES ───────────────────────────────────────────────────────────
    { "id": "cc0001", "parentId": "bb0002", "type": "updateContactField", "name": "Guardar servicio",
      "data": { "contactField": "save_info", "contactFieldValue": "Consejeria" } },

    { "id": "cc0002", "parentId": "cc0001", "type": "updateContactTag", "name": "Tag consejería",
      "data": { "action": "addTag", "value": [50001] } },   // ID de tag REAL, no nombre

    { "id": "cc0003", "parentId": "cc0002", "type": "addComment", "name": "Avisar agentes",
      "data": { "comment": "{{@user.1002}} nuevo caso de {{$contact.save_info}}" } },

    { "id": "cc0004", "parentId": "cc0003", "type": "assignTo", "name": "Asignar",
      "data": {
        "assignTo": "specificUser",       // único valor OBSERVADO
        "userId": 1003,                 // user ID REAL
        "teamId": null,
        "assignmentLogic": "RoundRobin",  // OJO: CamelCase con mayúscula
        "onlyOnlineUsers": false,
        "onlyUsersContactsLess": null,
        "timeout": { "value": 7, "unit": "days" },
        "connectors": ["cc0005"]          // exactamente 1
      } },
    { "id": "cc0005", "parentId": "cc0004", "type": "assignToConnector", "name": "Success",
      "data": { "connectorType": "success" } },

    { "id": "cc0006", "parentId": "cc0005", "type": "wait", "name": "Wait #1",
      "data": { "value": 15, "unit": "minutes" } },

    { "id": "cc0007", "parentId": "cc0006", "type": "httpRequest", "name": "Notificar backend",
      "data": {
        "url": "https://ejemplo.com/webhook",
        "method": "post",                        // minúscula
        "contentTypeHeader": "application/json",
        "headers": [],                           // FORMA INTERNA DESCONOCIDA — dejar []
        "body": "{\n  \"id\": \"{{$contact.id}}\",\n  \"servicio\": \"{{$workflow.servicio}}\"\n}",
        "responseMap": [],                       // FORMA INTERNA DESCONOCIDA — dejar []
        "saveResponse": { "variable": null }     // FORMA DESCONOCIDA — dejar null
      } },

    { "id": "cc0008", "parentId": "cc0007", "type": "closeConversation", "name": "Cerrar",
      "data": { "category": "", "summary": "" } },   // terminal, sin hijos

    // ── SALTO A OTRO WORKFLOW (terminal) ───────────────────────────────────
    { "id": "ff0011", "parentId": "bb0003", "type": "triggerWorkflow", "name": "Ir a Bot de empleados",
      "data": { "workflowId": 1700000000000101, "stepId": null } }
  ]
}
```

---

## 9. Recetas de generación programática

### 9.1 Generar IDs de step

```python
import secrets
def step_id(used: set) -> str:
    while True:
        s = secrets.token_hex(3)     # 6 chars hex minúscula
        if s not in used:
            used.add(s); return s
```

### 9.2 Generar el `id` del workflow

```python
import time, random
created = int(time.time() * 1000)          # 13 dígitos
wf_id   = int(f"{created}{random.randint(100, 999)}")   # 16 dígitos
```

### 9.3 Validador que comprueba los invariantes del §7.1

```python
def validate(wf: dict) -> list[str]:
    errs = []
    steps = wf["workflow"]
    by_id = {s["id"]: s for s in steps}
    kids  = {}
    for s in steps:
        kids.setdefault(s["parentId"], []).append(s)

    trig = [s for s in steps if s["type"] == "trigger"]
    if len(trig) != 1: errs.append("debe haber exactamente 1 trigger")
    elif trig[0]["id"] != 1 or trig[0]["parentId"] != -1 or "name" in trig[0]:
        errs.append("trigger: id debe ser 1, parentId -1, y sin 'name'")

    import re
    for s in steps:
        if s["type"] == "trigger": continue
        if not (isinstance(s["id"], str) and re.fullmatch(r"[0-9a-f]{6}", s["id"])):
            errs.append(f"id inválido: {s['id']!r}")
        if "name" not in s: errs.append(f"{s['id']}: falta 'name'")
        if s["parentId"] != 1 and s["parentId"] not in by_id:
            errs.append(f"{s['id']}: parentId huérfano {s['parentId']!r}")

    if len({s["id"] for s in steps}) != len(steps): errs.append("ids duplicados")

    for s in steps:
        t, d = s["type"], s["data"]
        ch = [c["id"] for c in kids.get(s["id"], [])]
        if t in ("branch", "askQuestion", "assignTo", "dateTime", "aiAgent"):
            if set(d.get("connectors", [])) != set(ch):
                errs.append(f"{s['id']} ({t}): connectors != hijos por parentId")
        if t == "sendMessage" and d.get("connectors") != []:
            errs.append(f"{s['id']}: sendMessage.connectors debe ser []")
        if t == "sendMessage" and len(d.get("payload", [])) != 1:
            errs.append(f"{s['id']}: payload debe tener longitud 1")
        if t == "branch":
            els = [c for c in kids.get(s["id"], []) if c["data"]["conditions"] is None]
            if len(els) != 1: errs.append(f"{s['id']}: branch necesita exactamente 1 Else")
            if len(ch) < 2:   errs.append(f"{s['id']}: branch necesita >= 2 conectores")
        if t == "askQuestion":
            ct = [by_id[c]["data"]["connectorType"] for c in d["connectors"]]
            if ct not in (["success", "failure"], ["success", "failure", "timeout"]):
                errs.append(f"{s['id']}: askQuestion requiere [success, failure] (+ timeout)")
        if t in ("jumpTo", "triggerWorkflow", "closeConversation") and ch:
            errs.append(f"{s['id']} ({t}): es terminal, no admite hijos")
        if t == "jumpTo":
            tgt = by_id.get(d["stepId"])
            if tgt is None: errs.append(f"{s['id']}: jumpTo a step inexistente")
            elif tgt["type"].endswith("Connector"):
                errs.append(f"{s['id']}: jumpTo no debe apuntar a un conector")

    # connectedToWorkflows debe ser espejo de triggerWorkflow
    expect = []
    for s in steps:
        if s["type"] == "triggerWorkflow":
            e = {"workflowId": s["data"]["workflowId"], "fromStepId": s["id"]}
            if s["data"].get("stepId") is not None: e["toStepId"] = s["data"]["stepId"]
            expect.append(e)
    got = wf.get("connectedToWorkflows", [])
    key = lambda e: (e["workflowId"], e["fromStepId"])
    if sorted(map(key, expect)) != sorted(map(key, got)):
        errs.append("connectedToWorkflows no refleja los steps triggerWorkflow")

    # variables de workflow: declaradas antes de usarse
    decl = set()
    for s in steps:
        d = s["data"]
        if s["type"] == "askQuestion" and d["saveResponse"].get("variable"):
            decl.add(d["saveResponse"]["variable"])
        if s["type"] == "aiAgent":
            decl |= {v["name"] for v in d["payload"].get("variables", [])}
        if s["type"] == "trigger" and d.get("type") == "shortcut":
            decl |= {f["variable"] for f in d.get("fields", [])}
    used = set(re.findall(r"\{\{\$workflow\.([A-Za-z0-9_]+)\}\}", json.dumps(wf)))
    for s in steps:
        if s["type"] == "branchConnector" and isinstance(s["data"]["conditions"], dict):
            for conds in s["data"]["conditions"].values():
                for c in conds:
                    if c.get("category") == "variable" and c.get("field"):
                        used.add(c["field"])
    for v in used - decl:
        errs.append(f"variable de workflow usada sin declarar: {v}")

    return errs
```

---

## 10. Huecos conocidos de esta especificación

Lo que **NO** se puede especificar con este corpus. Para cerrarlos: crear un step de ese tipo a mano en
la UI de respond.io, exportar el workflow y comparar.

1. **`httpRequest.data.headers`** — estructura interna de cada header (`{key,value}` vs `{name,value}`).
2. **`httpRequest.data.responseMap`** — estructura del mapeo respuesta→variable. **Es el hueco más
   importante** si se quiere consumir APIs desde el workflow.
3. **`httpRequest.data.saveResponse.variable`** — nunca poblado.
4. **Autenticación en `httpRequest`** — no hay campo dedicado; presumiblemente vía `headers`.
5. ~~**`status: "draft"`**~~ — cerrado en el ANEXO 2.
6. **Tipos de trigger no observados**: `messageReceived`, `contactCreated`, `contactTagAdded`, etc.
7. **`assignTo.assignTo`** distinto de `"specificUser"` (equipo, unassign, round-robin de equipo) y la
   forma de `teamId` / `onlyUsersContactsLess` cuando no son `null`.
8. ~~**`updateContactTag.action: "removeTag"`**~~ — cerrado en el ANEXO 2.
9. **Step de abrir conversación** (`openConversation` o similar) — no aparece.
10. **Tipos de `askQuestion.question.type`** más allá de `text`/`multiple`/`number` (email, phone, date,
    rating, file, website) y sus reglas de validación.
11. **Umbral exacto de `buttonText`** en `askQuestion` multiple (aparece con 6 opciones pero no con 4).
12. **`dateTime.action` distinto de `"businessHours"`** y el uso real de `startDateTime`/`endDateTime`.
13. **`attachment.type`** `video` / `audio`, y si se admiten URLs externas.
14. **`whatsapp_template` con header no-texto** (image/document/video) o con botones.
15. **`closeConversation.data.category`** con valor real (siempre `""`).
16. **Comportamiento del importador ante un `id` raíz ya existente** (¿sobrescribe? ¿duplica? ¿falla?).
17. **`aiAgent.payload.variables[].type`** distinto de `"text"`, y otros `payload.type` de objetivo.
18. **Límites duros de longitud** — solo se conocen rangos observados, no los máximos que rechaza el API.


---

# ANEXO — Huecos cerrados con un segundo corpus

Añadido tras analizar 7 workflows más (504 pasos), incluido uno **de reparto
por turnos en uso**. Todo lo de aquí era `[NO-OBS]` en la primera pasada.

## `dateTime` con `businessHours` — completo

Era el hueco más grande. Estructura real:

```json
{
  "id": "3c7a1e", "parentId": "…", "type": "dateTime", "name": "Ana w1",
  "data": {
    "action": "businessHours",
    "condition": "isWithin",
    "timezone": "America/Bogota",
    "startDateTime": null,
    "endDateTime": null,
    "times": [
      {"day": "mon", "startTime": "18:00", "endTime": "23:59", "disabled": false},
      {"day": "tue", "startTime": "12:00", "endTime": "18:00", "disabled": false},
      {"day": "wed", "startTime": "18:00", "endTime": "23:59", "disabled": false},
      {"day": "thu", "startTime": "06:00", "endTime": "12:00", "disabled": false},
      {"day": "fri", "startTime": "18:00", "endTime": "23:59", "disabled": false},
      {"day": "sat", "startTime": "06:00", "endTime": "12:00", "disabled": false},
      {"day": "sun", "startTime": "12:00", "endTime": "18:00", "disabled": false}
    ],
    "connectors": ["a1fba7", "546111"]
  }
}
```

| Campo | Valores observados | Notas |
|---|---|---|
| `action` | `"businessHours"` (9/9) | `startDateTime`/`endDateTime` siempre `null`; existirá otro modo de fecha concreta, **[NO-OBS]** |
| `condition` | `"isWithin"` · `"isNotWithin"` | |
| `timezone` | `America/Guatemala` · `America/Bogota` | **Va en el nodo, no en la cuenta** |
| `times` | array de **exactamente 7** | Siempre los 7 días, en orden `mon…sun` |
| `times[].disabled` | `bool` | Así se apaga un día: **no se borra, se marca** |
| `connectors` | `[success, failure]` | |

**Los 7 días van siempre**, aunque solo uno esté activo. Se vio un nodo con 6 de 7
en `disabled: true` — la interfaz conserva los horarios apagados para poder
reactivarlos sin volver a teclearlos.

⚠️ **La zona horaria es por nodo.** Un flujo puede tener nodos en
`America/Guatemala` y otros en `America/Bogota` a la vez. Si el equipo está en
Bogotá y la cuenta en Guatemala, poner mal esto corre los turnos una hora.

## `assignTo` con `unassign`

```json
{"assignTo": "unassign", "userId": null, "teamId": null,
 "assignmentLogic": "RoundRobin", "onlyOnlineUsers": false,
 "onlyUsersContactsLess": null, "timeout": {"value": 7, "unit": "days"},
 "connectors": ["dc9d96"]}
```

Las 8 claves siguen presentes aunque vayan en `null`, y **sigue teniendo su
conector de éxito**. Se usa al principio de los flujos de reparto: limpia la
asignación anterior para que el caso no se lo quede quien atendió la vez pasada.

`assignTo: "team"` sigue **[NO-OBS]**.

## `status: "stopped"` — un tercer valor

La primera pasada solo vio `"published"` y supuso que el otro era `"draft"`. En
este corpus aparece **`"stopped"`** en 6 de 7 archivos. Es el estado de un workflow
despublicado que sí existió: distinto de un borrador que nunca se publicó.

Valores confirmados: `published`, `stopped` y `draft` (ANEXO 2).

## Triggers: dos formas más

### `conversationOpened` con condición de origen

```json
{"type": "conversationOpened", "oncePerContact": false,
 "conditions": {"$and": [
   {"category": "source", "field": null, "value": "contact", "operator": "isEqualTo"}
 ]}}
```

`category: "source"` con `value: "contact"` = **solo cuando abre la conversación el
contacto**, no cuando la abre un agente. Sin esto, el flujo se dispara también
cuando alguien del equipo abre un chat para revisarlo.

`oncePerContact` (bool) es nuevo: limita el disparo a una vez por persona.

### Condición vacía ≠ sin condición

```json
{"conditions": {"$and": [{"category": "", "field": "", "value": "", "operator": ""}]}}
```

Un trigger sin condiciones **no lleva `conditions: null`**: lleva un `$and` con un
objeto de cadenas vacías. Ojo, porque en `branchConnector` el «sin condición» sí es
`null`. Son dos convenciones distintas en el mismo formato.

### `shortcut` con formulario

```json
{"type": "shortcut",
 "icon": "/files/20002/1001/1700000000000/chat_de_video.png",
 "name": "Asignar especialista",
 "description": "",
 "fields": [
   {"name": "1. Asignar paciente de terapia a:", "variable": "Terapia1",
    "type": "list", "values": ["Ana", "Beatriz", "Carla", "…"]},
   {"name": "Escriba el nombre de la profesional:", "variable": "Profesional",
    "type": "text"}
 ]}
```

Tipos de campo observados: `list` (con `values`) y `text`. El `icon` es una ruta
relativa al CDN de la cuenta, subida desde la interfaz.

## Patrón: repartir por turnos de cada profesional

Es lo que hace un workflow de reparto en producción, y merece copiarse tal cual:

```
assignTo(unassign)              ← limpia la asignación anterior
  └─ branch por país
       ├─ Colombia
       │    └─ dateTime "isNotWithin 00:00–05:59"   ← bloquea la madrugada
       │         ├─ success → branch semana (rotación w1/w2)
       │         │              └─ dateTime por profesional (su turno)
       │         │                   ├─ success → assignTo(ella)
       │         │                   └─ failure → siguiente profesional
       │         └─ failure → "en este momento no hay atención" → cerrar
       └─ otros países → solo saludo
```

Tres cosas que valen:

1. **La madrugada se bloquea con `isNotWithin`**, marcando 00:00–05:59 los 7 días y
   preguntando por lo contrario. Es más legible que marcar 06:00–23:59.
2. **Un `dateTime` por profesional**, con su nombre en el `name` del nodo
   (`Ana w1`, `Beatriz w2`). El sufijo `w1`/`w2` es la rotación quincenal.
3. **Se encadenan por la rama `failure`**: si Ana no está en turno, cae a la
   siguiente. Es una cascada, no un branch con muchas salidas.

Este patrón tiene un límite que conviene conocer: **el orden es fijo**. Siempre se
pregunta por la misma profesional primero, así que si dos están en turno a la vez,
la primera de la cascada se lleva todos los casos.


## `askQuestion` — corrección de la cardinalidad

La primera pasada dijo «exactamente 2 conectores, 46/46». Con el segundo corpus
aparece un caso de **3**, y la regla anterior marcaba ese workflow como roto:

```json
{"type": "askQuestion", "name": "Ask a Question #1",
 "data": {
   "connectors": ["52565e", "c26d3a", "b3d716"],
   "question": {"type": "multiple", "text": "¿Desea adquirir el servicio de terapia?",
                "options": ["Si deseo recibir terapia", "No deseo recibir terapia"]},
   "saveResponse": {"field": null, "variable": "Respuesta", "tag": false},
   "timeout": {"value": 1, "unit": "seconds"}
 }}
```

| Conectores | `connectorType` | Nombre que pone la interfaz |
|---|---|---|
| 2 (15 casos) | `success`, `failure` | «Success», «Failure: Invalid» |
| 3 (1 caso) | + `timeout` | «Failure: Timeout» |

**El tercero es la rama por la que se sale si la persona no contesta a tiempo.** No
depende de que exista `data.timeout`: ese campo va siempre, también en las preguntas
de 2 conectores (con `{"value": 7, "unit": "days"}`).

### Estructura de la pregunta

Distinta de lo que supuso la primera pasada — no hay `answerType` ni `saveAnswer`:

```jsonc
"question": {
  "type": "text" | "multiple" | "number",
  "text": "…",
  "options": ["…"]          // siempre presente; [] si no es "multiple"
},
"saveResponse": {
  "field": "firstName" | null,   // campo de contacto donde se guarda
  "variable": "Respuesta" | null,// variable de workflow
  "tag": false                   // [INF] guardar la respuesta como etiqueta
},
"timeout": {"value": 7, "unit": "days"}      // siempre presente
```

`field` y `variable` son independientes: se puede guardar en un campo de contacto,
en una variable del workflow, o en ambos.


---

## `assignTo` — repartir dentro de un equipo  **[OBS — plantillas oficiales, ago-2026]**

Además de `specificUser` y `unassign`, `assignTo` admite **`teamUser`**: reparte
el contacto entre los miembros de un equipo en vez de dárselo a alguien concreto.

```json
{"assignTo": "teamUser", "userId": null, "teamId": 500,
 "assignmentLogic": "LeastContacts", "onlyOnlineUsers": false,
 "onlyUsersContactsLess": null, "timeout": {"value": 7, "unit": "days"},
 "connectors": ["38b422"]}
```

| Campo | Qué hace |
|---|---|
| `teamId` | id del equipo. **No hay endpoint para listarlos**: se saca del export o de la URL de la interfaz. |
| `assignmentLogic` | `RoundRobin` (por turnos) o `LeastContacts` (a quien menos abiertas tenga). |
| `onlyOnlineUsers` | `true` salta a quien no esté conectado. ⚠️ Si el equipo no vive dentro de la aplicación, el reparto puede no encontrar a nadie. |

Con el constructor:

```python
paso, exito = wf.asignar_a_equipo(500, logica="LeastContacts")
wf.mensaje("Ya estás con {{$assignee.firstname}}.", padre=exito)
```

`{{$assignee.firstname}}` funciona **después** del `assignTo`, colgando del
conector de éxito: es la persona que acaba de recibir el caso.

---

# ANEXO 2 — Diciembre de 2026

Añadido tras revisar 29 exports (1.387 pasos; algunos ya estaban en el primer corpus). IDs inventados.

## `sendConversionsApiEvent` — avisarle a Meta (Conversions API)  **[OBS]**

```json
{"id": "c4d5e6", "parentId": "a1b2c3", "type": "sendConversionsApiEvent",
 "name": "Send Conversions API Event #1",
 "data": {
   "botIntegrationId": 40001,
   "businessId": "100000000000001",
   "datasets": {
     "whatsapp":  {"id": "200000000000001", "datasetId": "300000000000001", "name": "WhatsApp principal"},
     "facebook":  {"id": "200000000000002", "datasetId": "300000000000002", "name": "Mi página"},
     "instagram": {"id": "200000000000003", "datasetId": "300000000000003", "igId": 50000001, "name": "Mi Instagram"}
   },
   "event": {"name": "LeadSubmitted", "currency": "GTQ", "value": ""},
   "payload": {
     "email": "{{$contact.email}}", "phoneNumber": "{{$contact.phone}}",
     "firstName": "{{$contact.firstname}}", "lastName": "{{$contact.lastname}}",
     "country": "{{$contact.country}}",
     "gender": null, "dob": null, "state": null, "city": null, "zipCode": null
   },
   "connectors": []
 }}
```

| Campo | Notas |
|---|---|
| `botIntegrationId` / `businessId` | La cuenta de Meta Business conectada y su portafolio. Propios de cada espacio |
| `datasets.*` | Al menos uno; el que no se usa va en `null`. Solo salen en la interfaz los que ya tienen un conjunto de datos (dataset) ligado en Meta |
| `event.name` | En la interfaz «Lead generated» → **`"LeadSubmitted"`**; «Purchase» → `"Purchase"` |
| `event.currency` / `value` | `value` es **string** (`"500"`). Con `LeadSubmitted` quedan de sobra (`"GTQ"` y `""`) y no estorban |
| `payload` | Las 10 claves siempre; `null` en las que no se mandan. Al menos una con dato |
| `connectors` | Siempre `[]`: no tiene ramas de éxito ni de error |

Reglas de la ayuda oficial que cambian el diseño:

- **En WhatsApp solo cuentan los chats que entraron por un anuncio**, dentro de los **7 días** del clic y
  con **un evento por clic**. La ayuda no aclara si es uno en total o uno de cada tipo. Mientras no se
  compruebe, dos flujos que avisen de la misma persona (uno al cotizar y otro al vender) se pueden estorbar.
- **`Purchase` con monto fijo miente.** Todas las ventas llegan con el mismo valor y el retorno que
  muestra Meta deja de servir. Usa el monto real de un campo, o `LeadSubmitted`, que no lleva monto.
- Cuantos más datos del `payload`, mejor reconoce Meta a la persona. Eso es **coincidencia**, no
  deduplicación. Son datos personales que salen a un tercero: que lo decida el dueño de la cuenta.
- El paso trae su propia prueba (**Data source** + **Test ID** de Meta Events Manager → Test Events).
  Esos dos campos no se exportan y no hacen falta para guardar.
- Que el flujo esté publicado no prueba que Meta reciba algo. Eso se ve en Meta Events Manager.

## El Else tiene que llamarse `Else`

En los 78 branches con Else de los exports revisados, ese conector se llama **siempre `Else`**.
Un import con el Else rebautizado se abrió como una rama normal, sin condición y marcada en rojo: hubo que
ponerle una condición a mano. **[OBS, 1 caso]** Ponle el nombre descriptivo al paso que cuelga del Else.

## Un `branch` sin Else sí se puede publicar

Del mismo caso: con las dos ramas con condición (`doesNotExist` y `exists`) y ningún `conditions: null`,
respond.io lo dejó publicar. **[OBS, 1 caso]** Si ninguna rama cuadra, ese contacto no sigue; por eso el
constructor siempre pide el Else y el validador solo avisa.

## `status`: los tres valores

| `status` | `publishedAt` / `publishedBy` | Qué es |
|---|---|---|
| `draft` | `null` / `null` | Nunca se ha publicado **[OBS, 4 de 4]** |
| `published` | con valor | Está activo |
| `stopped` | con valor | Se publicó y se detuvo |

Sirve para auditar: exporta el flujo y mira `status` antes de afirmar que «está apagado». El `status` del
archivo no publica nada al importar: el flujo entra como borrador **[OBS, 2 imports]**.

## `updateContactTag` con `removeTag`  **[OBS]**

Misma forma que `addTag`: `{"action": "removeTag", "value": [50001]}`. `value` admite varios IDs (se vio
con 3).

## Condiciones: tres categorías más  **[OBS]**

```json
{"category": "lifecycle", "field": "", "operator": "isEqualTo", "value": 1000001}
{"category": "assigneeStatus", "field": null, "operator": "doesNotExist", "value": null}
{"category": "lastOutgoingMessageSource", "field": "", "operator": "isEqualTo", "value": "ai_agent"}
```

- `lifecycle`: `value` es el ID numérico de la etapa.
- `assigneeStatus` + `doesNotExist` = el contacto no tiene a nadie asignado.
- `lastOutgoingMessageSource`: `ai_agent` y `workflow`.
- `contactField` también admite `exists`, con `value: null`.
