#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
explicar.py — lee un workflow exportado y lo cuenta en lenguaje llano.

Sirve para auditar qué dice un bot que ya está en producción, o para volcar su
contenido y dárselo a un agente de IA que lo vaya a reemplazar.

    python3 explicar.py flujo.json              # el árbol completo
    python3 explicar.py flujo.json --mensajes   # solo los textos que se envían
    python3 explicar.py flujo.json --enlaces    # solo URLs, formularios y pagos
"""

from __future__ import annotations

import json
import re
import sys

RAMA = "├─ "
ULTIMA = "└─ "
BARRA = "│  "
HUECO = "   "


def recorta(texto: str, n: int = 90) -> str:
    limpio = " ".join(str(texto).split())
    return limpio if len(limpio) <= n else limpio[: n - 1] + "…"


def describir(paso: dict) -> str:
    tipo = paso.get("type", "?")
    data = paso.get("data") or {}
    nombre = paso.get("name", "")

    if tipo == "trigger":
        detalle = {
            "contactFieldUpdated": f"cambia el campo «{data.get('contactField')}»",
            "lifecycleUpdated": f"cambia a la etapa {data.get('lifecycleIds')}",
            "ctcAds": ("entra por cualquier anuncio" if data.get("adsSelectionType") == "all"
                       else "entra por anuncios elegidos"),
            "incomingWebhook": "llega un webhook",
        }.get(data.get("type"))
        return f"▶ INICIO ({detalle})" if detalle else "▶ INICIO"

    if tipo == "sendMessage":
        payload = (data.get("payload") or [{}])[0]
        msg = payload.get("message") or {}
        if msg.get("type") == "text":
            return f'💬 Enviar: "{recorta(msg.get("text", ""))}"'
        if msg.get("type") == "attachment":
            adj = msg.get("attachment") or {}
            return f"🖼 Enviar {adj.get('type','archivo')}: {adj.get('url','')}"
        if msg.get("type") == "whatsapp_template":
            plantilla = (msg.get("template") or {}).get("name", "?")
            return f"📨 Plantilla de WhatsApp: {plantilla}"
        return f"💬 Enviar ({msg.get('type','?')})"

    if tipo == "askQuestion":
        pregunta = (data.get("question") or {}).get("text", "")
        guardar = data.get("saveResponse") or {}
        destino = guardar.get("field") or guardar.get("variable")
        extra = f" → guarda en «{destino}»" if destino else ""
        return f'❓ Preguntar: "{recorta(pregunta)}"{extra}'

    if tipo == "branch":
        return f"🔀 Ramificar ({nombre})"

    if tipo == "branchConnector":
        cond = data.get("conditions")
        if cond is None:
            return "↳ Else (si no cuadra ninguna)"
        clave = "$and" if "$and" in cond else "$or"
        union = " Y " if clave == "$and" else " O "
        partes = []
        for c in cond.get(clave, []):
            campo = c.get("field") or c.get("category")
            partes.append(f"{campo} {c.get('operator')} {c.get('value')!r}")
        return f"↳ Si {union.join(partes)}"

    if tipo.endswith("Connector"):
        return f"↳ {data.get('connectorType', nombre)}"

    if tipo == "updateContactTag":
        accion = "Añadir" if data.get("action") == "addTag" else "Quitar"
        return f"🏷 {accion} etiqueta(s) {data.get('value')}"

    if tipo == "updateContactField":
        return f"✏️ {data.get('contactField')} = {data.get('contactFieldValue')!r}"

    if tipo == "assignTo":
        if data.get("assignTo") == "unassign":
            return "👤 Quitar la asignación"
        if data.get("assignTo") == "teamUser":
            return f"👥 Asignar al equipo {data.get('teamId')}"
        return f"👤 Asignar al usuario {data.get('userId')}"

    if tipo == "addComment":
        return f'📝 Comentario interno: "{recorta(data.get("comment", ""), 70)}"'

    if tipo == "closeConversation":
        return "🔚 Cerrar conversación"

    if tipo == "jumpTo":
        return f"⤴ Saltar al paso {data.get('stepId')}"

    if tipo == "triggerWorkflow":
        return f"⤴ Ir al workflow {data.get('workflowId')} (paso {data.get('stepId','inicio')})"

    if tipo == "httpRequest":
        return f"🌐 HTTP {data.get('method','?')} {data.get('url','?')}"

    if tipo == "sendConversionsApiEvent":
        evento = data.get("event") or {}
        compra = (f" de {evento.get('value')} {evento.get('currency')}"
                  if evento.get("name") == "Purchase" else "")
        canales = [c for c, v in (data.get("datasets") or {}).items() if v]
        manda = [k for k, v in (data.get("payload") or {}).items() if v]
        return (f"📈 Avisar a Meta: {evento.get('name')}{compra} "
                f"[{', '.join(canales)}] con {', '.join(manda)}")

    if tipo == "addGoogleSheetRow":
        return "📊 Añadir fila a Google Sheets"

    if tipo == "wait":
        return f"⏳ Esperar {data.get('value')} {data.get('unit')}"

    if tipo == "dateTime":
        # Los horarios son lo que reparte los turnos: merece verse entero.
        dias = [d for d in (data.get("times") or []) if not d.get("disabled")]
        if not dias:
            return "🕐 Horario (¡todos los días desactivados!)"
        ES = {"mon": "L", "tue": "M", "wed": "X", "thu": "J",
              "fri": "V", "sat": "S", "sun": "D"}
        # Se agrupan los días que comparten tramo, que es como se lee de verdad.
        por_tramo: dict[tuple[str, str], list[str]] = {}
        for d in dias:
            por_tramo.setdefault((d.get("startTime"), d.get("endTime")), []).append(
                ES.get(d.get("day"), d.get("day", "?"))
            )
        partes = [f"{''.join(ds)} {ini}–{fin}" for (ini, fin), ds in por_tramo.items()]
        sentido = "dentro de" if data.get("condition") == "isWithin" else "FUERA de"
        apagados = 7 - len(dias)
        extra = f" · {apagados} día(s) apagado(s)" if apagados else ""
        return (f"🕐 ¿{sentido} {' | '.join(partes)}? "
                f"[{data.get('timezone')}{extra}]")

    if tipo == "aiAgent":
        return f"🤖 Agente de IA ({nombre})"

    return f"{tipo} — {nombre}"


def arbol(pasos: list[dict], pid, prefijo: str = "", visto: set | None = None) -> None:
    visto = visto if visto is not None else set()
    hijos = [p for p in pasos if p.get("parentId") == pid]
    for i, h in enumerate(hijos):
        ultimo = i == len(hijos) - 1
        print(prefijo + (ULTIMA if ultimo else RAMA) + describir(h))
        if h["id"] in visto:
            print(prefijo + (HUECO if ultimo else BARRA) + "  (ciclo)")
            continue
        visto.add(h["id"])
        arbol(pasos, h["id"], prefijo + (HUECO if ultimo else BARRA), visto)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ruta = sys.argv[1]
    modo = sys.argv[2] if len(sys.argv) > 2 else ""

    with open(ruta, encoding="utf-8") as fh:
        datos = json.load(fh)
    pasos = datos.get("workflow", [])

    print(f"# {datos.get('name')}  ({len(pasos)} pasos · {datos.get('status')})")
    if datos.get("description"):
        print(f"  {datos['description']}")
    print()

    if modo == "--mensajes":
        for p in pasos:
            if p.get("type") != "sendMessage":
                continue
            msg = ((p.get("data") or {}).get("payload") or [{}])[0].get("message") or {}
            if msg.get("type") == "text":
                print(f"── {p.get('name')} ({p.get('id')})")
                print(msg.get("text", ""))
                print()
        return

    if modo == "--enlaces":
        crudo = json.dumps(datos, ensure_ascii=False)
        urls = sorted(set(re.findall(r"https?://[^\s\"'<>)\\]+", crudo)))
        for u in urls:
            print(f"  {u}")
        print(f"\n{len(urls)} enlaces.")
        return

    trigger = next((p for p in pasos if p.get("type") == "trigger"), None)
    if trigger:
        print(describir(trigger))
        arbol(pasos, trigger["id"])


if __name__ == "__main__":
    main()
