---
name: respond-io-workflows
description: >-
  Construye, lee y valida los JSON de export/import de los Workflows de respond.io
  (el constructor visual de automatizaciones: triggers, ramas, preguntas, enviar
  mensaje o multimedia, etiquetas, campos de contacto, asignar, comentar, HTTP
  request, Google Sheets, saltos y esperas). Úsala cuando el usuario pida crear o
  modificar un workflow o chatbot de respond.io, generar el JSON para importarlo,
  entender un workflow exportado, migrar un flujo entre espacios, documentar qué
  hace un bot existente, o depurar un import que respond.io rechaza. También
  cuando diga "flujo de respond", "automatización de respond.io", "bot de
  WhatsApp con workflows" o pase un .json exportado del Workflow Builder.
---

# Workflows de respond.io — construir el JSON

respond.io **no tiene API de workflows**: no se pueden crear ni modificar por
programa. Lo único que existe es **exportar e importar JSON** desde la interfaz
(Workflows → ⋯ → Export / Import). Esta skill sirve para producir ese JSON.

Todo lo de aquí sale de analizar **1.322 pasos reales** repartidos en 17 workflows
de producción, más 29 exports revisados en diciembre de 2026, sacados desde la propia interfaz en dos espacios distintos. Lo marcado **[INF]** es
deducción, no observación.

## Anatomía en 30 segundos

```jsonc
{
  "id": 1700000000000123,        // 16 dígitos: createdAt (ms) + 3 dígitos
  "name": "Mi flujo",
  "description": "",
  "status": "published",
  "publishedBy": 1001, "publishedAt": 1700000500000,
  "createdBy":   1001, "createdAt":   1700000000000,
  "updatedAt": 1700000500000,
  "connectedToWorkflows": [],
  "settings": {
    "exitCondition": {"incomingMessage": false, "outgoingMessage": false,
                      "manualAssignment": false},
    "manualEjection": true
  },
  "workflow": [ /* array PLANO de nodos */ ]
}
```

**El grafo es un árbol y la única fuente de verdad es `parentId`.** No hay
coordenadas: el lienzo se autoorganiza al importar.

Cada nodo tiene exactamente **cinco** claves, ni una más:
```jsonc
{"id": "b801d7", "parentId": 1, "type": "branch", "name": "Branch #1", "data": {…}}
```
- El **trigger** es el único con `id` entero `1` y `parentId` `-1`, y el único **sin
  `name`**.
- Los demás `id` son **hex de 6 caracteres en minúscula**, únicos dentro del
  archivo. Son locales al workflow: pueden repetirse entre archivos sin problema.
- El orden del array no importa; el importador reconstruye por `parentId`.

## Los nodos conector: el concepto que más confunde

Las ramas **no** son propiedades: son **nodos de verdad** en el array. Un `branch`
apunta a varios `branchConnector`, y cada conector apunta al primer paso de su rama.

```
branch ──data.connectors──▶ branchConnector (conditions) ──parentId──▶ paso de la rama
                        └─▶ branchConnector (conditions: null)  ← el "Else"
```

Reglas de cardinalidad, cumplidas al 100% en el corpus:

| Padre | Conectores |
|---|---|
| `branch` | N ≥ 2, y **exactamente uno** con `conditions: null` (el Else) |
| `askQuestion` | 2 (`success`, `failure`) — o **3**, con `timeout` de tercero |
| `assignTo` | exactamente 1: `success` |
| `dateTime` | exactamente 2: `success`, `failure` |
| `aiAgent` | 2, 4 o 5: `success`, `failure`, `aiAgentFailureHandover`, `timeout`, `aiAgentFailureCannotAnswer` |

El Else se identifica por `conditions === null`, **no por su posición** en el array.
**Déjale el nombre `Else`**: rebautizado, la interfaz lo abrió como una rama sin condición, en rojo.

⚠️ La regla de `askQuestion` se corrigió: la primera versión de esta skill decía
«exactamente 2» y marcaba como roto un workflow que estaba bien. El tercer conector
(`timeout`, llamado «Failure: Timeout») es la rama por la que se sale si la persona
no contesta a tiempo. Ojo: `data.timeout` va **siempre**, también con 2 conectores
(la interfaz pone 7 días), así que no sirve para saber cuántos hay.

⚠️ **Trampa:** en `sendMessage`, `data.connectors` es **siempre `[]`** aunque el
paso tenga un hijo real por `parentId`. Es vestigial. Emítelo vacío.

## Nodos que cierran la rama

`jumpTo`, `triggerWorkflow` y `closeConversation` **no admiten hijo**. Si les
cuelgas algo, el flujo queda mal formado.

## Los 22 tipos de nodo

| Tipo | Para qué |
|---|---|
| `trigger` | Arranque. Un solo hijo. |
| `sendMessage` | Texto, adjunto o plantilla de WhatsApp |
| `askQuestion` + `askQuestionConnector` | Preguntar y guardar la respuesta |
| `branch` + `branchConnector` | Condiciones |
| `jumpTo` | Saltar a otro paso del mismo workflow |
| `triggerWorkflow` | Saltar a otro workflow |
| `updateContactTag` | Añadir o quitar etiquetas |
| `updateContactField` | Escribir un campo de contacto |
| `assignTo` + `assignToConnector` | Asignar la conversación |
| `addComment` | Comentario interno (notifica por @mención) |
| `closeConversation` | Cerrar |
| `httpRequest` | Llamar a un servidor externo |
| `addGoogleSheetRow` | Añadir fila a Google Sheets |
| `dateTime` + `dateTimeConnector` | Horario comercial / fecha ([ver abajo](#horarios)) |
| `wait` | Esperar |
| `aiAgent` + `aiAgentConnector` | Agente de IA nativo |
| `sendConversionsApiEvent` | Avisarle a Meta de un lead o una compra ([ver abajo](#anuncios-de-meta)) |

Configuración campo a campo y ejemplos literales: `reference/nodos.md`.

## Horarios

El nodo `dateTime` es lo que reparte por turnos, y tiene dos cosas que sorprenden:

**Los 7 días van siempre.** Un día no se borra, se marca `disabled: true`. La
interfaz conserva el horario apagado para poder reactivarlo sin volver a teclearlo.

**La zona horaria va en el nodo, no en la cuenta.** Un mismo flujo puede tener unos
nodos en `America/Guatemala` y otros en `America/Bogota`. Ponerla mal corre los
turnos una hora sin que nada falle.

```python
hor, dentro, fuera = wf.horario(
    {"mon": ("12:00", "18:00"), "fri": ("06:00", "12:00")},
    zona="America/Bogota",
)
wf.asignar(1234, dentro)
wf.mensaje(fuera, "Ahora mismo no hay nadie en turno.")
```

Para bloquear la madrugada, marca esas horas y pregunta por lo contrario — sale más
legible que marcar 06:00–23:59:

```python
hor, abierto, cerrado = wf.horario(
    {d: ("00:00", "05:59") for d in ("mon","tue","wed","thu","fri","sat","sun")},
    dentro=False,
)
```

El patrón completo de **reparto por turnos en cascada** (un `dateTime` por
profesional, encadenados por la rama de fallo) está en `reference/nodos.md`.

## Variables

La sintaxis en el JSON es **`{{$contact.campo}}`** — con `$` y con dobles llaves.
En la interfaz se escribe `$contact.campo`. Escribirlo como `{{contact.x}}` no
interpola.

```
{{$contact.firstName}}   {{$contact.save_info}}   {{$contact.phone}}
{{$workflow.miVariable}}   {{$system.current_date}}
{{@user.1003}}      ← mención a un usuario concreto
{{@user.assignee}}    ← mención a quien tenga el caso, sin saber quién es
{{$assignee.name}}    ← su nombre
```
Catálogo completo en `reference/variables.md`.

## Anuncios de Meta

```python
# 1. Guardar de qué anuncio vino. La API no entrega este dato después.
wf.disparador("ctcAds")                              # «All ads»
wf.campo("origen_anuncio", "ad:{{$clicktochat.ad_id}} nombre:{{$clicktochat.ad_name}}")

# 2. Avisarle a Meta. Los IDs salen de exportar un flujo que ya tenga el paso.
wf.conversion_meta("LeadSubmitted", integracion=40001, negocio="100000000000001",
                   datasets={"whatsapp": {"id": "…", "datasetId": "…", "name": "…"}})
```

- Por WhatsApp solo se acepta **un evento por clic, dentro de 7 días**. Dos flujos que avisen de la
  misma persona se pueden estorbar.
- `Purchase` con un monto fijo falsea el retorno: usa el monto real o `LeadSubmitted`.
- Manda datos personales a un tercero: confirma con el dueño de la cuenta antes de publicarlo.

Si no tienes los IDs, deja el paso para agregarlo en la interfaz en vez de inventarlos.

## Después de importar

1. El flujo entra como **borrador**, aunque el JSON diga `published`.
2. Los campos de contacto y las etapas que use tienen que existir **antes**.
3. Para saber si algo está activo, **exporta y mira `status`**: `draft` (nunca publicado), `published` o
   `stopped`. Revisa también si ya hay otro flujo haciendo lo mismo.

## Límites de plan

El nodo **`httpRequest` solo existe en los planes caros**. Si el workflow es para
otra empresa, pregunta su plan antes de usarlo: al importar en un plan sin ese
nodo, el flujo se rompe. `addGoogleSheetRow` sí está en todos.

Otros límites del `httpRequest`: **timeout de 10 segundos**, máximo 10 cabeceras,
sin OAuth 2.0, y el dominio de respond.io está en lista negra. Si tu servidor
filtra por IP, autoriza estas tres: `52.74.35.155`, `18.138.31.163`, `54.169.155.20`.

## Cómo construir uno

Usa el constructor en vez de escribir JSON a mano — resuelve los ids, los
conectores y las cardinalidades solo:

```python
import sys; sys.path.insert(0, "scripts")
from constructor import Workflow

wf = Workflow("Bienvenida", created_by=1001)

saludo = wf.mensaje("¡Hola! 👋 Te damos la bienvenida.")
rama   = wf.branch(saludo, "¿Es de organización?")

# Rama con condición
si = wf.condicion(rama, "Es de ACME",
                  campo="lastIncomingMessage", operador="contains", valor="ACME")
wf.etiqueta(si, agregar=[50002])   # el ID numérico de la etiqueta, no su nombre

# Rama Else (obligatoria, una por branch)
otro = wf.otherwise(rama)
wf.mensaje(otro, "Cuéntame en qué te puedo ayudar 😊")

wf.guardar("bienvenida.json")     # valida antes de escribir
```

### Disparadores y reparto por equipo

```python
# El formato de `conditions` depende del TIPO de disparador. `disparador()` lo
# resuelve solo: si lo emites mal, respond.io dice «Esquema JSON no válido» y no
# te dice dónde.
wf.disparador("conversationOpened", condiciones=[
    {"category": "source", "field": None, "operator": "isEqualTo", "value": "contact"}])

# Reparto dentro de un equipo, en vez de a alguien concreto
paso, exito = wf.asignar_a_equipo(500, logica="LeastContacts")   # o "RoundRobin"
wf.mensaje("Ya estás con {{$assignee.firstname}}.", padre=exito)
```

El constructor **valida al guardar** y falla con un mensaje claro si el árbol está
mal (Else duplicado o ausente, hijo colgando de un nodo terminal, conector huérfano,
id repetido…).

## Validar un JSON que ya existe

```bash
python3 scripts/validar.py flujo.json
```
Comprueba los 17 invariantes del formato. Úsalo **siempre** antes de importar: el
importador de respond.io da errores poco informativos.

## Leer y documentar un workflow existente

```bash
python3 scripts/explicar.py flujo.json            # árbol legible
python3 scripts/explicar.py flujo.json --mensajes # solo los textos que se envían
```
Muy útil para auditar qué dice un bot en producción, o para pasarle el contenido a
un agente de IA que lo vaya a reemplazar.

## Huecos conocidos del formato

Sé honesto con estos límites en vez de inventar:

- **`httpRequest`**: en el corpus las 8 ocurrencias tienen `headers: []`,
  `responseMap: []` y `saveResponse.variable: null`. **No se sabe** cómo se
  serializan las cabeceras ni el mapeo de la respuesta a variables. Si lo
  necesitas: configúralo a mano en la interfaz, exporta y mira el resultado.
- No observados: abrir conversación, los triggers `messageReceived` / `contactCreated`, y
  `ctcAds` con anuncios elegidos en vez de «All ads».
- Se desconoce qué hace el importador si el `id` raíz ya existe en el espacio. Por
  precaución, el constructor genera siempre un `id` nuevo.

## Referencias

| Archivo | Contenido |
|---|---|
| `reference/nodos.md` | Los 22 tipos con su `data` y ejemplos reales |
| `reference/triggers.md` | Tipos de trigger y su configuración |
| `reference/variables.md` | Sintaxis e inventario de variables |
| `reference/http.md` | `httpRequest` a fondo y sus límites |
| `plantillas/` | Workflows mínimos listos para partir de ellos |
