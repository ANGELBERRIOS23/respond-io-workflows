# Triggers de los workflows

Cómo arranca un workflow.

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




---

## 4.6 `conversationClosed`  **[OBS — plantillas oficiales, ago-2026]**

```json
{"id": 1, "parentId": -1, "type": "trigger",
 "data": {"type": "conversationClosed",
          "conditions": {"$and": [
             {"category": "source", "field": null, "operator": "isEqualTo", "value": "ai_agent"},
             {"category": "category", "field": "", "operator": "isNotEqualTo", "value": "Order Issue"}]},
          "oncePerContact": false}}
```

- `conditions` es **objeto** `{"$and": [...]}`, igual que `conversationOpened`.
- Confirma que el formato depende del TIPO de disparador, no es libre. Emitir el
  array vacío aquí hace que respond.io conteste «Esquema JSON no válido» **sin
  decir dónde**. Es el error más caro de depurar del formato.

## 4.7 Valores de `category: "source"`

Observados en exports reales:

| Valor | Quién abrió o cerró |
|---|---|
| `contact` | la persona atendida |
| `user` | un agente humano desde la bandeja |
| `ai_agent` | el **agente de IA de respond.io** (el suyo, no uno propio) |

Los tres se combinan con `isEqualTo` / `isNotEqualTo`. Una plantilla oficial usa
las dos a la vez para decir «la abrió un agente y no fue la persona»:

```json
{"$and": [{"category": "source", "field": null, "operator": "isEqualTo", "value": "user"},
          {"category": "source", "field": "", "operator": "isNotEqualTo", "value": "contact"}]}
```

⚠️ Fíjate en `field`: **`null` en la primera condición y `""` en la segunda**, en
el mismo objeto. Está así en el export oficial, así que ambos valen y no hay que
normalizarlos.
