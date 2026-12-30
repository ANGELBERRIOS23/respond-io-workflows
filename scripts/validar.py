#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validar.py — comprueba un JSON de workflow antes de importarlo.

El importador de respond.io da errores poco informativos, así que conviene pasar
esto primero. Verifica los invariantes observados en 818 pasos reales.

    python3 validar.py flujo.json
    python3 validar.py *.json
"""

from __future__ import annotations

import json
import sys

TERMINALES = {"jumpTo", "triggerWorkflow", "closeConversation"}
RAMIFICAN = {"branch", "askQuestion", "assignTo", "dateTime", "aiAgent"}
CLAVES_RAIZ = {
    "id", "name", "description", "status", "publishedBy", "publishedAt",
    "updatedAt", "createdBy", "createdAt", "connectedToWorkflows", "settings",
    "workflow",
}
# Conectores admitidos por tipo de padre: (mínimo, máximo).
#
# `askQuestion` admite un TERCERO, `timeout` («Failure: Timeout»), que aparece
# cuando la pregunta lleva tiempo límite. La primera versión de este validador
# exigía exactamente 2 y marcaba como roto un workflow que estaba bien.
CARDINALIDAD = {"askQuestion": (2, 3), "assignTo": (1, 1), "dateTime": (2, 2)}


def validar(datos: dict) -> tuple[list[str], list[str]]:
    """Devuelve (errores, avisos)."""
    errores: list[str] = []
    avisos: list[str] = []

    faltan = CLAVES_RAIZ - set(datos)
    if faltan:
        errores.append(f"Faltan claves raíz: {', '.join(sorted(faltan))}")

    pasos = datos.get("workflow")
    if not isinstance(pasos, list) or not pasos:
        return errores + ["`workflow` debe ser un array no vacío."], avisos

    ids = [p.get("id") for p in pasos]
    if len(ids) != len(set(ids)):
        repetidos = {i for i in ids if ids.count(i) > 1}
        errores.append(f"IDs repetidos: {repetidos}")
    conocidos = set(ids)

    for p in pasos:
        sobran = set(p) - {"id", "parentId", "type", "name", "data"}
        if sobran:
            errores.append(f"«{p.get('name', p.get('id'))}» tiene claves de más: {sobran}")
        if p.get("type") != "trigger" and "name" not in p:
            errores.append(f"El paso {p.get('id')} no tiene `name`.")

    # `conditions` cambia de TIPO según el trigger, y equivocarse hace que
    # respond.io rechace el import con «Esquema JSON no válido» sin decir dónde.
    #   contactFieldUpdated → array vacío  []
    #   conversationOpened  → objeto       {"$and": [...]}
    # Ver reference/triggers.md §4.2 y §4.3.
    FORMA_CONDITIONS = {
        "contactFieldUpdated": (list, "array `[]`"),
        "conversationOpened": (dict, 'objeto `{"$and": [...]}`'),
        "conversationClosed": (dict, 'objeto `{"$and": [...]}`'),
    }
    for p in pasos:
        if p.get("type") != "trigger":
            continue
        data = p.get("data") or {}
        esperado = FORMA_CONDITIONS.get(data.get("type"))
        if esperado and "conditions" in data:
            tipo, descripcion = esperado
            if not isinstance(data["conditions"], tipo):
                errores.append(
                    f"El trigger `{data['type']}` necesita `conditions` como "
                    f"{descripcion}, y viene como "
                    f"{type(data['conditions']).__name__}. respond.io lo rechaza "
                    "con «Esquema JSON no válido» sin decir dónde."
                )

    triggers = [p for p in pasos if p.get("type") == "trigger"]
    if len(triggers) != 1:
        errores.append(f"Debe haber 1 trigger, hay {len(triggers)}.")
    else:
        t = triggers[0]
        if t.get("id") != 1:
            errores.append(f"El trigger debe tener id entero 1, tiene {t.get('id')!r}.")
        if t.get("parentId") != -1:
            errores.append(f"El trigger debe tener parentId -1, tiene {t.get('parentId')!r}.")
        if not (t.get("data") or {}).get("type"):
            errores.append("El trigger no dice de qué tipo es (`data.type`).")
        if "name" in t:
            avisos.append("El trigger no suele llevar `name`.")
        hijos = [p for p in pasos if p.get("parentId") == 1]
        if len(hijos) != 1:
            errores.append(f"El trigger debe tener 1 hijo, tiene {len(hijos)}.")

        if (t.get("data") or {}).get("type") == "lifecycleUpdated" \
                and not (t.get("data") or {}).get("lifecycleIds"):
            avisos.append("El trigger `lifecycleUpdated` no trae `lifecycleIds`.")

    for p in pasos:
        if p.get("type") == "trigger":
            continue
        pid = p.get("id")
        if not (isinstance(pid, str) and len(pid) == 6):
            avisos.append(f"El id {pid!r} no es hex de 6 caracteres como los reales.")
        if p.get("parentId") not in conocidos:
            errores.append(f"«{p.get('name')}» cuelga de un padre inexistente: {p.get('parentId')!r}")

    hijos_de = {}
    for p in pasos:
        hijos_de.setdefault(p.get("parentId"), []).append(p)

    for p in pasos:
        tipo, pid, nombre = p.get("type"), p.get("id"), p.get("name")
        hijos = hijos_de.get(pid, [])
        data = p.get("data") or {}

        if tipo in TERMINALES and hijos:
            errores.append(f"«{nombre}» es {tipo} (terminal) y no puede tener hijos.")

        if tipo == "sendMessage":
            if data.get("connectors"):
                errores.append(f"«{nombre}»: en sendMessage, data.connectors va SIEMPRE vacío.")
            if not data.get("payload"):
                errores.append(f"«{nombre}» no tiene payload.")

        if tipo == "branch":
            conectores = [h for h in hijos if h.get("type") == "branchConnector"]
            elses = [c for c in conectores if (c.get("data") or {}).get("conditions") is None]
            if len(conectores) < 2:
                errores.append(f"El branch «{nombre}» tiene {len(conectores)} rama(s); mínimo 2.")
            if len(elses) > 1:
                errores.append(
                    f"El branch «{nombre}» tiene {len(elses)} ramas Else "
                    "(conditions: null); debe tener exactamente 1."
                )
            elif not elses:
                # respond.io deja publicarlo, pero quien no cuadre no sigue.
                avisos.append(
                    f"El branch «{nombre}» no tiene Else: si ninguna rama cuadra, "
                    "el contacto se queda ahí."
                )
            elif elses[0].get("name") != "Else":
                avisos.append(
                    f"El Else de «{nombre}» se llama «{elses[0].get('name')}». Déjalo como "
                    "«Else» o la interfaz puede abrirlo como una rama sin condición."
                )
            declarados = set(data.get("connectors") or [])
            reales = {c.get("id") for c in conectores}
            if declarados != reales:
                errores.append(
                    f"En «{nombre}», data.connectors {sorted(declarados)} no coincide "
                    f"con los conectores reales {sorted(reales)}."
                )

        if tipo in CARDINALIDAD:
            minimo, maximo = CARDINALIDAD[tipo]
            conectores = [h for h in hijos if h.get("type", "").endswith("Connector")]
            n = len(conectores)
            if not (minimo <= n <= maximo):
                rango = str(minimo) if minimo == maximo else f"{minimo} o {maximo}"
                errores.append(
                    f"«{nombre}» ({tipo}) debe tener {rango} conector(es), tiene {n}."
                )
            if tipo == "askQuestion" and n == 3:
                tipos_c = {(h.get("data") or {}).get("connectorType") for h in conectores}
                if tipos_c != {"success", "failure", "timeout"}:
                    errores.append(
                        f"«{nombre}»: con 3 conectores deben ser success, failure y "
                        f"timeout; hay {sorted(t for t in tipos_c if t)}."
                    )
                if not (data.get("timeout") or {}).get("value"):
                    avisos.append(
                        f"«{nombre}» tiene conector de timeout pero no tiene "
                        "`data.timeout` configurado."
                    )

        if tipo in RAMIFICAN:
            directos = [h for h in hijos if not h.get("type", "").endswith("Connector")]
            if directos:
                errores.append(
                    f"«{nombre}» ramifica por conectores, pero le cuelgan pasos "
                    f"directos: {[h.get('name') for h in directos]}"
                )

        if tipo == "jumpTo":
            destino = data.get("stepId")
            if destino not in conocidos:
                errores.append(f"«{nombre}» salta a {destino!r}, que no existe aquí.")

        if tipo == "updateContactTag":
            valores = data.get("value") or []
            if not all(isinstance(v, int) for v in valores):
                errores.append(
                    f"«{nombre}»: las etiquetas van por ID numérico, no por nombre "
                    f"({valores})."
                )

        if tipo == "sendConversionsApiEvent":
            evento = data.get("event") or {}
            if not any((data.get("datasets") or {}).values()):
                errores.append(f"«{nombre}» no tiene WhatsApp, página ni Instagram elegido.")
            if not any((data.get("payload") or {}).values()):
                errores.append(f"«{nombre}» no manda ningún dato del contacto; Meta pide al menos uno.")
            if evento.get("name") == "Purchase":
                valor = str(evento.get("value") or "")
                if not valor or not evento.get("currency"):
                    errores.append(f"«{nombre}»: Purchase necesita monto y moneda.")
                elif "{{" not in valor:
                    avisos.append(
                        f"«{nombre}» manda siempre la misma compra de {valor} "
                        f"{evento['currency']}: el retorno que muestre Meta no será real."
                    )

        if tipo == "httpRequest":
            avisos.append(
                f"«{nombre}» usa httpRequest: solo existe en los planes caros de "
                "respond.io. Confirma el plan del espacio destino."
            )

    return errores, avisos


def main() -> None:
    rutas = sys.argv[1:]
    if not rutas:
        sys.exit(__doc__)

    fallo = False
    for ruta in rutas:
        print(f"\n── {ruta}")
        try:
            with open(ruta, encoding="utf-8") as fh:
                datos = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"  ✗ No se pudo leer: {exc}")
            fallo = True
            continue

        errores, avisos = validar(datos)
        print(f"  {datos.get('name','(sin nombre)')} · {len(datos.get('workflow',[]))} pasos")
        for a in avisos:
            print(f"  ⚠ {a}")
        if errores:
            fallo = True
            for e in errores:
                print(f"  ✗ {e}")
        else:
            print("  ✓ Estructura válida.")

    sys.exit(1 if fallo else 0)


if __name__ == "__main__":
    main()
