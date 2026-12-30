# Variables e interpolación

⚠️ En el JSON la sintaxis es `{{$contact.campo}}` — con `$`.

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




---

# ANEXO — Variables y condiciones del segundo corpus

## Variables nuevas

| Variable | Qué trae |
|---|---|
| `{{$assignee.name}}` | Nombre de quien tiene asignada la conversación |
| `{{@user.assignee}}` | **Mención** a quien la tiene asignada, sin saber quién es |
| `{{$system.current_date}}` | Fecha del sistema |
| `{{$contact.name}}` | Nombre completo (distinto de `firstName`) |
| `{{$contact.id}}` | Id del contacto |
| `{{$workflow.<Nombre>}}` | Variable del workflow, incluidas las del formulario de un `shortcut` |

`{{@user.assignee}}` es el más útil de los tres primeros: permite dejar un
comentario que mencione a la profesional asignada **sin tener que saber su
userId**, así que el mismo nodo sirve para todas.

## Categorías de condición nuevas

### `assigneeStatus`

```json
{"category": "assigneeStatus", "field": null, "value": "online", "operator": "isEqualTo"}
```

Permite preguntar si quien tiene el caso **está conectado**. Es la pieza que
faltaba para entender el patrón de reasignación:

```
assignTo(profesional) → comentario → avisar por HTTP → wait 3 minutes
   → branch: ¿assigneeStatus == "online"?
        · sí  → se queda con ella
        · no  → pasar a la siguiente
```

Valor observado: `"online"`. Habrá otros (`offline`, `away`) pero **[NO-OBS]**.

### `source`

```json
{"category": "source", "field": null, "value": "contact", "operator": "isEqualTo"}
```

En un trigger `conversationOpened`, distingue **quién abrió la conversación**.
Con `value: "contact"` el flujo solo arranca si la abrió la persona, no si la abrió
un agente del equipo para revisarla. Sin esto, el bot saluda cada vez que alguien
del equipo abre un chat.

## Patrón completo: reasignar si no contesta

Del workflow de reparto por turnos, que está en uso:

1. `assignTo` a la profesional de turno.
2. `addComment` con `{{@user.assignee}}` — la menciona sin saber quién es.
3. `httpRequest` a un webhook que le avisa por otro canal.
4. `wait` de **3 minutos**.
5. `branch` sobre `assigneeStatus`: si no está `online`, se pasa a la siguiente.

Es la misma idea que «insistir y escalar», pero resuelta dentro del workflow. Vale
la pena conocerlo antes de reimplementarlo por fuera.

## `$clicktochat.*` — datos del anuncio

Solo existen en flujos con el disparador `ctcAds`. **La API pública de contactos y mensajes no los
entrega**, así que si los quieres conservar hay que copiarlos a un campo del contacto en ese momento:

```json
{"id": "b7c8d9", "parentId": 1, "type": "updateContactField", "name": "Guardar el anuncio",
 "data": {"contactField": "origen_anuncio",
          "contactFieldValue": "ad:{{$clicktochat.ad_id}} fecha:{{$clicktochat.ad_timestamp}} nombre:{{$clicktochat.ad_name}}"}}
```

| Observadas en un flujo publicado **[OBS]** | Otras que lista la ayuda oficial |
|---|---|
| `ad_id`, `ad_name`, `ad_timestamp` | `ad_first_incoming_message`, `ad_ad_url`, `ad_reference` |
| `ad_channel_type`, `ad_contact_type` | `ad_channel_id`, `ad_status`, `ad_objective` |
| `ad_adset_id`, `ad_campaign_id`, `ad_campaign_name` | `ad_adset_name`, `ad_optimization_goal`, `ad_destination_type` |

Pueden venir vacías. Usa el ID como clave; el nombre cambia y sirve solo para leerlo.
