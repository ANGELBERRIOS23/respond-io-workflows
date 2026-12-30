# 🔀 respond-io-workflows

**Skill de [Claude Code](https://claude.com/claude-code) para construir, leer y validar los workflows de [respond.io](https://respond.io) en JSON.**

respond.io no permite crear workflows por API. Lo que sí tiene es **Export / Import** de JSON en su constructor visual. Con esta skill le pides el flujo a Claude en español y te entrega el archivo listo para importar. También sirve para entender un bot que ya existe.

Los scripts funcionan solos, sin Claude. Solo necesitan Python 3.9 o más reciente, sin instalar nada.

## Qué hace

- **Construye** el JSON desde Python: mensajes, preguntas, ramas, etiquetas, campos, horarios, asignación a una persona o a un equipo, esperas y saltos. Se encarga de los IDs y de los nodos conector, que es lo que más se rompe a mano.
- **Valida** un JSON antes de importarlo y dice qué está mal y en qué paso. El importador de respond.io suele contestar solo «Esquema JSON no válido».
- **Cubre los anuncios de Meta**: el disparador de clic a chat, las variables del anuncio y el paso de Conversions API.
- **Explica** un workflow exportado como un árbol legible, o saca solo sus mensajes o sus enlaces.
- **Documenta el formato**: 22 tipos de paso, disparadores, variables y condiciones.

## Instalación

```bash
git clone https://github.com/ANGELBERRIOS23/respond-io-workflows.git ~/.claude/skills/respond-io-workflows
```

Abre Claude Code y pídelo con tus palabras, o escribe `/respond-io-workflows`:

> Hazme un workflow de respond.io que salude, pregunte si quiere ventas o soporte, y fuera de horario avise que contestamos al día siguiente.

> Explícame qué hace este workflow: `~/Downloads/mi-bot.json`

> respond.io me rechaza este JSON al importarlo. ¿Qué tiene mal?

## Uso sin Claude

### Construir

```python
import sys; sys.path.insert(0, "scripts")
from constructor import Workflow

wf = Workflow("Bienvenida", created_by=1001)      # tu user ID de respond.io
wf.disparador("conversationOpened", condiciones=[
    {"category": "source", "field": None, "operator": "isEqualTo", "value": "contact"}])

saludo = wf.mensaje("¡Hola! 👋 ¿En qué te ayudamos?")
rama   = wf.branch(saludo, "¿Qué necesita?")

ventas = wf.condicion(rama, "Precios", valor="precio")
wf.etiqueta(ventas, agregar=[50002])              # ID numérico de la etiqueta
wf.asignar_a_equipo(500, logica="LeastContacts")  # ID del equipo

otro = wf.otherwise(rama)                         # el «Else», obligatorio
_, dentro, fuera = wf.horario(
    {d: ("09:00", "18:00") for d in ("mon", "tue", "wed", "thu", "fri")},
    otro, zona="America/Guatemala")
wf.mensaje("Un momento, ya te atendemos.", dentro)
wf.mensaje("Te respondemos en el próximo horario hábil.", fuera)

wf.guardar("bienvenida.json")                     # valida antes de escribir
```

Luego, en respond.io: **Workflows → ⋯ → Import**.

### Validar

```bash
python3 scripts/validar.py bienvenida.json
```

```
── bienvenida.json
  Bienvenida · 13 pasos
  ✓ Estructura válida.
```

### Explicar

```bash
python3 scripts/explicar.py bienvenida.json              # el árbol completo
python3 scripts/explicar.py bienvenida.json --mensajes   # solo los textos que envía
python3 scripts/explicar.py bienvenida.json --enlaces    # solo las URLs
```

```
▶ INICIO
└─ 💬 Enviar: "¡Hola! 👋 ¿En qué te ayudamos?"
   └─ 🔀 Ramificar (¿Qué necesita?)
      ├─ ↳ Si lastIncomingMessage contains 'precio'
      │  └─ 🏷 Añadir etiqueta(s) [50002]
      │     └─ 👥 Asignar al equipo 500
      │        └─ ↳ success
      └─ ↳ Else (si no cuadra ninguna)
         └─ 🕐 ¿dentro de LMXJV 09:00–18:00? [America/Guatemala · 2 día(s) apagado(s)]
            ├─ ↳ success
            │  └─ 💬 Enviar: "Un momento, ya te atendemos."
            └─ ↳ failure
               └─ 💬 Enviar: "Te respondemos en el próximo horario hábil."
```

## Antes de importar

- **Cambia los IDs.** Usuarios, equipos, etiquetas y canales se escriben con su ID numérico, y son distintos en cada cuenta. Los de este repo son inventados. Los tuyos aparecen si exportas un workflow que ya los use.
- **Prueba primero con un workflow aparte.** El validador revisa la estructura, no si esos IDs existen en tu cuenta.
- **El paso `httpRequest` no está en todos los planes** de respond.io.
- **No subas tus exportaciones a un repo público.** Suelen traer nombres de clientes, teléfonos y webhooks. La carpeta `exportados/` ya está en el `.gitignore`.

## Lo que todavía no se sabe

El formato no tiene documentación oficial. Lo que hay aquí sale de analizar 1.322 pasos de 17 workflows reales, exportados desde la interfaz, más otra revisión de 29 exports en diciembre de 2026. En las referencias, lo que se vio en un archivo va marcado **[OBS]**, lo deducido **[INF]** y lo que nunca apareció **[NO-OBS]**.

Falta confirmar, entre otras cosas:

- cómo se guardan las cabeceras y la respuesta de `httpRequest`;
- cómo se guarda el disparador de anuncios cuando se eligen anuncios concretos;
- qué pasa al importar un workflow cuyo ID ya existe (el constructor siempre genera uno nuevo).

Si tienes una exportación que lo aclare, abre un *issue* con el paso, sin datos reales.

## Contenido

```
SKILL.md                 Las instrucciones que lee Claude
reference/nodos.md       Los 22 tipos de paso, campo por campo
reference/triggers.md    Los disparadores
reference/variables.md   Variables y condiciones
reference/http.md        El paso httpRequest
plantillas/minima.json   Un workflow mínimo válido
scripts/constructor.py   Construye el JSON
scripts/validar.py       Lo valida
scripts/explicar.py      Lo explica
tests/                   python3 -m unittest discover -s tests
```

## Licencia

[MIT](LICENSE). Proyecto independiente, sin relación con respond.io.
