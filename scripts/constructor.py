#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
constructor.py — genera JSON válido de Workflows de respond.io.

respond.io no tiene API de workflows: solo import/export de JSON desde la interfaz.
Este constructor produce ese JSON resolviendo por ti lo que más se rompe a mano:
los ids, los nodos conector y las cardinalidades de cada tipo de rama.

    from constructor import Workflow

    wf = Workflow("Bienvenida", created_by=1001)
    saludo = wf.mensaje("¡Hola! 👋")
    rama   = wf.branch(saludo)
    acme  = wf.condicion(rama, "Es ACME", valor="ACME")
    wf.etiqueta(acme, agregar=[50002])
    otros  = wf.otherwise(rama)
    wf.mensaje(otros, "Cuéntame en qué te ayudo 😊")
    wf.guardar("bienvenida.json")

Todo método que crea un paso devuelve su id, para poder colgarle hijos.
Si omites el padre, se cuelga del último paso creado.

Sin dependencias externas.
"""

from __future__ import annotations

import json
import random
import time
from typing import Any, Iterable

# Tipos que cierran la rama: no admiten hijo.
TERMINALES = {"jumpTo", "triggerWorkflow", "closeConversation"}

# Conectores obligatorios por tipo de padre, en su orden canónico.
CONECTORES = {
    "askQuestion": [("success", "Success"), ("failure", "Failure: Invalid")],
    "assignTo": [("success", "Success")],
    "dateTime": [("success", "Success"), ("failure", "Failure")],
}


class ErrorDeWorkflow(ValueError):
    pass


class Workflow:
    def __init__(
        self,
        nombre: str,
        created_by: int,
        descripcion: str = "",
        salir_con_mensaje_entrante: bool = False,
        salir_con_mensaje_saliente: bool = False,
        salir_al_asignar: bool = False,
    ):
        if not nombre:
            raise ErrorDeWorkflow("El workflow necesita nombre.")
        ahora_ms = int(time.time() * 1000)

        self.nombre = nombre
        self.descripcion = descripcion
        self.created_by = created_by
        self.created_at = ahora_ms
        # El id observado es createdAt (13 dígitos) + 3 dígitos extra.
        self.id = int(f"{ahora_ms}{random.randint(100, 999)}")

        self.settings = {
            "exitCondition": {
                "incomingMessage": salir_con_mensaje_entrante,
                "outgoingMessage": salir_con_mensaje_saliente,
                "manualAssignment": salir_al_asignar,
            },
            "manualEjection": True,
        }

        self._pasos: list[dict] = []
        self._ids: set[str] = set()
        self._ultimo: Any = 1
        self._contadores: dict[str, int] = {}

        # El trigger es el único nodo con id entero 1, parentId -1 y sin `name`.
        # Manual por defecto; se cambia con disparador(). Nunca se exporta vacío.
        self._pasos.append({"id": 1, "parentId": -1, "type": "trigger",
                            "data": {"type": "manualTrigger"}})

    # ── infraestructura ──────────────────────────────────────────────────────

    def _nuevo_id(self) -> str:
        while True:
            candidato = f"{random.randrange(16**6):06x}"
            if candidato not in self._ids:
                self._ids.add(candidato)
                return candidato

    def _nombre_auto(self, etiqueta: str) -> str:
        self._contadores[etiqueta] = self._contadores.get(etiqueta, 0) + 1
        return f"{etiqueta} #{self._contadores[etiqueta]}"

    def _paso(self, tipo: str, data: dict, padre: Any, nombre: str | None,
              etiqueta_auto: str) -> str:
        padre = self._ultimo if padre is None else padre
        self._validar_padre(padre)
        pid = self._nuevo_id()
        self._pasos.append({
            "id": pid,
            "parentId": padre,
            "type": tipo,
            "name": nombre or self._nombre_auto(etiqueta_auto),
            "data": data,
        })
        self._ultimo = pid
        return pid

    def _validar_padre(self, padre: Any) -> None:
        if padre == 1:
            if any(p["parentId"] == 1 for p in self._pasos):
                raise ErrorDeWorkflow(
                    "El trigger solo admite UN hijo. Cuelga el resto de ese primer paso."
                )
            return
        nodo = self._buscar(padre)
        if nodo is None:
            raise ErrorDeWorkflow(f"No existe el paso padre {padre!r}.")
        if nodo["type"] in TERMINALES:
            raise ErrorDeWorkflow(
                f"«{nodo['name']}» es de tipo {nodo['type']}, que cierra la rama y "
                "no admite hijos."
            )
        if nodo["type"] in ("branch", "askQuestion", "assignTo", "dateTime", "aiAgent"):
            raise ErrorDeWorkflow(
                f"«{nodo['name']}» ramifica mediante conectores: no le cuelgues un "
                f"paso directamente. Usa el id del conector que te devolvió "
                f"condicion()/otherwise()/exito()/fallo()."
            )

    def _buscar(self, pid: Any) -> dict | None:
        return next((p for p in self._pasos if p["id"] == pid), None)

    def _ordenar(self, texto: Any, padre: Any) -> tuple[Any, Any]:
        """
        Acepta indistintamente `mensaje("hola", padre)` y `mensaje(padre, "hola")`.

        Escribir el árbol se lee mejor con el padre delante, y equivocarse de orden
        producía un error críptico ("no existe el paso padre 'Hola 👋'"). La
        desambiguación es segura: solo se intercambian si el primer argumento es un
        id de paso que existe de verdad y el segundo no lo es.
        """
        if (
            isinstance(texto, str)
            and self._buscar(texto) is not None
            and isinstance(padre, str)
            and self._buscar(padre) is None
        ):
            return padre, texto
        return texto, padre

    def _conectores_de(self, padre: str, tipos: list[tuple[str, str]],
                       tipo_conector: str) -> list[str]:
        ids = []
        for connector_type, nombre in tipos:
            cid = self._nuevo_id()
            self._pasos.append({
                "id": cid,
                "parentId": padre,
                "type": tipo_conector,
                "name": nombre,
                "data": {"connectorType": connector_type},
            })
            ids.append(cid)
        return ids

    # ── mensajes ─────────────────────────────────────────────────────────────

    def mensaje(self, texto: str, padre: Any = None, *, nombre: str | None = None,
                channel_id: int | None = None) -> str:
        """Envía un mensaje de texto. Admite \\n, emoji, *negrita* y {{$contact.x}}."""
        texto, padre = self._ordenar(texto, padre)
        if not texto:
            raise ErrorDeWorkflow("Un mensaje no puede ir vacío.")
        return self._paso(
            "sendMessage",
            {
                # `connectors` va vacío SIEMPRE en sendMessage, aunque tenga hijo.
                # Es vestigial en el formato; ponerle algo confunde al importador.
                "connectors": [],
                "payload": [{"message": {"type": "text", "text": texto}}],
                "channelId": channel_id,
            },
            padre, nombre, "Send a Message",
        )

    def adjunto(self, url: str, padre: Any = None, *, tipo: str = "image",
                nombre: str | None = None, channel_id: int | None = None) -> str:
        """Envía una imagen o archivo. La URL debe ser pública."""
        url, padre = self._ordenar(url, padre)
        if tipo not in ("image", "video", "audio", "file"):
            raise ErrorDeWorkflow(f"Tipo de adjunto no válido: {tipo}")
        return self._paso(
            "sendMessage",
            {
                "connectors": [],
                "payload": [{
                    "message": {
                        "type": "attachment",
                        "attachment": {"type": tipo, "url": url},
                    }
                }],
                "channelId": channel_id,
            },
            padre, nombre, "Send a Message",
        )

    # ── preguntas ────────────────────────────────────────────────────────────

    def pregunta(self, texto: str, padre: Any = None, *,
                 guardar_en: str | None = None, variable: str | None = None,
                 tipo: str = "text", opciones: Iterable[str] | None = None,
                 espera: tuple[int, str] | None = None,
                 nombre: str | None = None) -> tuple[str, ...]:
        """
        Pregunta y guarda la respuesta.

        Devuelve `(id, exito, fallo)` — y `(id, exito, fallo, timeout)` si le pones
        `espera`, porque entonces aparece un tercer conector.

            # abierta, guardando en un campo de contacto
            q, ok, mal = wf.pregunta("¿Tu nombre completo?", guardar_en="firstName")

            # de opciones, con tiempo límite
            q, ok, mal, tarde = wf.pregunta(
                "¿Deseas la terapia?", tipo="multiple",
                opciones=["Sí", "No"], variable="Respuesta",
                espera=(1, "days"),
            )
        """
        if tipo not in ("text", "multiple", "number"):
            raise ErrorDeWorkflow(
                f"Tipo de respuesta no observado: {tipo!r}. "
                "Confirmados: text, multiple, number."
            )
        if tipo == "multiple" and not opciones:
            raise ErrorDeWorkflow("Una pregunta de opciones necesita `opciones`.")

        pid = self._nuevo_id()
        tipos = list(CONECTORES["askQuestion"])
        if espera:
            # La rama «no contestó a tiempo».
            tipos.append(("timeout", "Failure: Timeout"))
        conectores = self._conectores_de(pid, tipos, "askQuestionConnector")

        # `options` va siempre, aunque sea [] en las preguntas abiertas.
        pregunta: dict[str, Any] = {
            "type": tipo, "text": texto, "options": list(opciones or []),
        }

        data: dict[str, Any] = {
            "connectors": conectores,
            "question": pregunta,
            "saveResponse": {
                "field": guardar_en,
                "variable": variable,
                "tag": False,
            },
        }
        # `timeout` también va siempre: 7 días es lo que pone la interfaz.
        valor, unidad = espera or (7, "days")
        if unidad not in ("seconds", "minutes", "hours", "days"):
            raise ErrorDeWorkflow(f"Unidad de espera no válida: {unidad}")
        data["timeout"] = {"value": valor, "unit": unidad}

        padre = self._ultimo if padre is None else padre
        self._validar_padre(padre)
        self._pasos.append({
            "id": pid, "parentId": padre, "type": "askQuestion",
            "name": nombre or self._nombre_auto("Ask a Question"), "data": data,
        })
        self._ultimo = pid
        return (pid, *conectores)

    # ── ramas ────────────────────────────────────────────────────────────────

    def branch(self, padre: Any = None, nombre: str | None = None) -> str:
        """
        Crea una ramificación. Cuélgale ramas con condicion() y CIERRA siempre
        con otherwise(): todo branch necesita exactamente una rama Else.
        """
        pid = self._nuevo_id()
        padre = self._ultimo if padre is None else padre
        self._validar_padre(padre)
        self._pasos.append({
            "id": pid, "parentId": padre, "type": "branch",
            "name": nombre or self._nombre_auto("Branch"), "data": {"connectors": []},
        })
        self._ultimo = pid
        return pid

    def condicion(self, branch_id: str, nombre: str | None = None, *,
                  campo: str = "lastIncomingMessage", operador: str = "contains",
                  valor: Any = None, field: str | None = None,
                  cualquiera_de: Iterable[dict] | None = None,
                  todas: bool = True) -> str:
        """
        Añade una rama con condición y devuelve el id de su conector.

        Simple:   wf.condicion(rama, "Es ACME", valor="ACME")
        Múltiple: wf.condicion(rama, "Org conocida", todas=False, cualquiera_de=[
                      {"category":"lastIncomingMessage","operator":"contains","value":"ACME"},
                      {"category":"lastIncomingMessage","operator":"contains","value":"Globex"},
                  ])
        """
        nodo = self._buscar(branch_id)
        if nodo is None or nodo["type"] != "branch":
            raise ErrorDeWorkflow(f"{branch_id!r} no es un branch.")

        if cualquiera_de:
            condiciones = [
                {
                    "category": c.get("category", "lastIncomingMessage"),
                    "field": c.get("field"),
                    "operator": c.get("operator", "contains"),
                    "value": c.get("value"),
                }
                for c in cualquiera_de
            ]
        else:
            condiciones = [{
                "category": campo, "field": field,
                "operator": operador, "value": valor,
            }]

        clave = "$and" if todas else "$or"
        cid = self._nuevo_id()
        self._pasos.append({
            "id": cid, "parentId": branch_id, "type": "branchConnector",
            "name": nombre or f"Branch {len(nodo['data']['connectors']) + 1}",
            "data": {"conditions": {clave: condiciones}},
        })
        nodo["data"]["connectors"].append(cid)
        self._ultimo = cid
        return cid

    def otherwise(self, branch_id: str, nombre: str = "Else") -> str:
        """
        La rama por defecto. Obligatoria: todo branch necesita exactamente una,
        y se identifica por `conditions: null`, no por su posición.
        """
        nodo = self._buscar(branch_id)
        if nodo is None or nodo["type"] != "branch":
            raise ErrorDeWorkflow(f"{branch_id!r} no es un branch.")
        ya = [
            p for p in self._pasos
            if p["parentId"] == branch_id and p["data"].get("conditions") is None
        ]
        if ya:
            raise ErrorDeWorkflow(f"El branch «{nodo['name']}» ya tiene su rama Else.")

        cid = self._nuevo_id()
        self._pasos.append({
            "id": cid, "parentId": branch_id, "type": "branchConnector",
            "name": nombre, "data": {"conditions": None},
        })
        nodo["data"]["connectors"].append(cid)
        self._ultimo = cid
        return cid

    # ── contacto ─────────────────────────────────────────────────────────────

    def etiqueta(self, padre: Any = None, *, agregar: Iterable[int] | None = None,
                 nombre: str | None = None) -> str:
        """
        Añade etiquetas. ⚠️ Se referencian por ID numérico de la cuenta, no por
        nombre: resuélvelos antes con la API.
        """
        valores = list(agregar or [])
        if not valores:
            raise ErrorDeWorkflow("Indica al menos un ID de etiqueta.")
        if not all(isinstance(v, int) for v in valores):
            raise ErrorDeWorkflow(
                "Las etiquetas van por ID numérico, no por nombre. "
                "Búscalos en la interfaz o en un workflow exportado."
            )
        return self._paso("updateContactTag", {"action": "addTag", "value": valores},
                          padre, nombre, "Update Contact Tag")

    def campo(self, campo: str, valor: str, padre: Any = None,
              nombre: str | None = None) -> str:
        """Escribe un campo de contacto. El valor siempre va como string."""
        return self._paso(
            "updateContactField",
            {"contactField": campo, "contactFieldValue": str(valor)},
            padre, nombre, "Update Contact Field",
        )

    # Qué dato del contacto va en cada clave de Meta. El export lleva siempre las 10.
    _DATOS_META = {
        "email": "{{$contact.email}}", "phoneNumber": "{{$contact.phone}}",
        "firstName": "{{$contact.firstname}}", "lastName": "{{$contact.lastname}}",
        "country": "{{$contact.country}}", "gender": None, "dob": None,
        "state": None, "city": None, "zipCode": None,
    }

    def conversion_meta(self, evento: str = "LeadSubmitted", padre: Any = None, *,
                        integracion: int, negocio: str, datasets: dict,
                        datos: Iterable[str] = ("email", "phoneNumber"),
                        monto: str | None = None, moneda: str = "",
                        nombre: str | None = None) -> str:
        """
        Le avisa a Meta por la Conversions API.

        `evento`: `"LeadSubmitted"` («Lead generated») o `"Purchase"`, que exige
        `monto` y `moneda`. `datasets` lleva `whatsapp`, `facebook` o `instagram`
        tal como salen al exportar un flujo que ya tenga este paso. `datos` dice
        qué se manda del contacto; por defecto, solo correo y teléfono.
        """
        if evento not in ("LeadSubmitted", "Purchase"):
            raise ErrorDeWorkflow(
                f"Evento desconocido: {evento!r}. Son `LeadSubmitted` o `Purchase`.")
        if evento == "Purchase" and not (monto and moneda):
            raise ErrorDeWorkflow("`Purchase` necesita `monto` y `moneda`.")
        canales = ("whatsapp", "facebook", "instagram")
        if not any(datasets.get(c) for c in canales) or set(datasets) - set(canales):
            raise ErrorDeWorkflow(f"`datasets` necesita al menos uno de {canales}.")
        datos = list(datos)
        malos = [d for d in datos if not self._DATOS_META.get(d)]
        if malos or not datos:
            raise ErrorDeWorkflow(
                f"`datos` admite {[k for k, v in self._DATOS_META.items() if v]}; llegó {datos}.")
        return self._paso(
            "sendConversionsApiEvent",
            {
                "botIntegrationId": integracion, "businessId": str(negocio),
                "datasets": {c: datasets.get(c) for c in canales},
                "event": {"name": evento, "currency": moneda, "value": str(monto or "")},
                "payload": {k: v if k in datos else None for k, v in self._DATOS_META.items()},
                "connectors": [],
            },
            padre, nombre, "Send Conversions API Event",
        )

    def comentario(self, texto: str, padre: Any = None,
                   nombre: str | None = None) -> str:
        """Comentario interno. Menciona agentes con {{@user.1003}}."""
        texto, padre = self._ordenar(texto, padre)
        return self._paso("addComment", {"comment": texto}, padre, nombre, "Add Comment")

    # ── conversación ─────────────────────────────────────────────────────────

    def asignar(self, user_id: int, padre: Any = None,
                nombre: str | None = None) -> tuple[str, str]:
        """Asigna a un agente. Devuelve (id_paso, id_conector_exito)."""
        pid = self._nuevo_id()
        conectores = self._conectores_de(pid, CONECTORES["assignTo"], "assignToConnector")
        padre = self._ultimo if padre is None else padre
        self._validar_padre(padre)
        self._pasos.append({
            "id": pid, "parentId": padre, "type": "assignTo",
            "name": nombre or self._nombre_auto("Assign To"),
            "data": {
                # Las 8 claves aparecen siempre, aunque vayan en null.
                "assignTo": "specificUser",
                "userId": user_id,
                "teamId": None,
                "assignmentLogic": "RoundRobin",
                "onlyOnlineUsers": False,
                "onlyUsersContactsLess": None,
                "timeout": {"value": 7, "unit": "days"},
                "connectors": conectores,
            },
        })
        self._ultimo = pid
        return pid, conectores[0]

    # `conditions` cambia de TIPO según el disparador y equivocarse hace que
    # respond.io rechace el import con «Esquema JSON no válido» sin decir dónde.
    # Observado en exports reales: array vacío en `contactFieldUpdated`, objeto
    # `{"$and": [...]}` en `conversationOpened` y `conversationClosed`.
    _COND_OBJETO = ("conversationOpened", "conversationClosed")

    def disparador(self, tipo: str, *, campo: str | None = None,
                   condiciones: list[dict] | None = None,
                   etapas: Iterable[int] | None = None,
                   una_vez_por_contacto: bool = False) -> None:
        """
        Configura el disparador (el nodo id=1), con la forma correcta para su tipo.

        `condiciones` es una lista de dicts al estilo
        `{"category": "source", "field": None, "operator": "isEqualTo",
          "value": "contact"}`. Se envuelven en `{"$and": [...]}` solo en los
        tipos que lo llevan; en los demás se emite el array que esperan.

        `source` es la categoría más útil: `contact` (lo abrió la persona),
        `user` (un agente) y `ai_agent` (el agente de IA de respond.io).

        `ctcAds` sale con «All ads». `lifecycleUpdated` necesita `etapas`, los
        IDs numéricos de las etapas.
        """
        data: dict[str, Any] = {"type": tipo}
        if tipo == "ctcAds":
            self._pasos[0]["data"] = {
                "type": tipo, "adAccount": {}, "adsSelectionType": "all",
                "botIntegrationId": None,
            }
            return
        if tipo == "lifecycleUpdated":
            ids = list(etapas or [])
            if not ids or not all(type(e) is int for e in ids):
                raise ErrorDeWorkflow(
                    "`lifecycleUpdated` necesita `etapas` con los IDs numéricos. "
                    "La API solo da el nombre: exporta un flujo que ya la use."
                )
            self._pasos[0]["data"] = {
                "type": tipo, "selectionMode": "selected", "lifecycleIds": ids,
                "onStageRemoved": False, "oncePerContact": una_vez_por_contacto,
            }
            return
        if tipo in self._COND_OBJETO:
            data["conditions"] = {"$and": list(condiciones or [])} if condiciones else {"$and": []}
        else:
            data["conditions"] = list(condiciones or [])
        if campo is not None:
            data["contactField"] = campo
        if tipo != "manualTrigger":
            data["oncePerContact"] = una_vez_por_contacto
        if tipo == "manualTrigger":
            data = {"type": "manualTrigger"}
        self._pasos[0]["data"] = data

    def asignar_a_equipo(self, team_id: int, padre: Any = None, *,
                         logica: str = "RoundRobin",
                         solo_en_linea: bool = False,
                         nombre: str | None = None) -> tuple[str, str]:
        """
        Reparte el contacto entre los miembros de un equipo. Devuelve
        (id_paso, id_conector_exito).

        `logica`:
          · `"RoundRobin"`   — por turnos, uno a cada quien
          · `"LeastContacts"` — a quien menos conversaciones abiertas tenga

        `solo_en_linea=True` salta a quien no esté conectado. Útil para atención
        inmediata; peligroso si el equipo no vive dentro de la aplicación, porque
        el reparto puede no encontrar a nadie.
        """
        if logica not in ("RoundRobin", "LeastContacts"):
            raise ErrorDeWorkflow(
                f"Lógica de asignación desconocida: {logica!r}. "
                "Son `RoundRobin` o `LeastContacts`."
            )
        pid = self._nuevo_id()
        conectores = self._conectores_de(pid, CONECTORES["assignTo"], "assignToConnector")
        padre = self._ultimo if padre is None else padre
        self._validar_padre(padre)
        self._pasos.append({
            "id": pid, "parentId": padre, "type": "assignTo",
            "name": nombre or self._nombre_auto("Assign To"),
            "data": {
                "assignTo": "teamUser",
                "userId": None,
                "teamId": team_id,
                "assignmentLogic": logica,
                "onlyOnlineUsers": solo_en_linea,
                "onlyUsersContactsLess": None,
                "timeout": {"value": 7, "unit": "days"},
                "connectors": conectores,
            },
        })
        self._ultimo = pid
        return pid, conectores[0]

    def desasignar(self, padre: Any = None,
                   nombre: str | None = None) -> tuple[str, str]:
        """
        Quita el agente asignado. Devuelve (id_paso, id_conector_exito).

        Se usa al principio de los flujos que reparten casos: limpia la asignación
        anterior para que el reparto no se lo coma quien atendió la vez pasada.
        """
        pid = self._nuevo_id()
        conectores = self._conectores_de(pid, CONECTORES["assignTo"], "assignToConnector")
        padre = self._ultimo if padre is None else padre
        self._validar_padre(padre)
        self._pasos.append({
            "id": pid, "parentId": padre, "type": "assignTo",
            "name": nombre or self._nombre_auto("Assign To"),
            "data": {
                "assignTo": "unassign",
                "userId": None,
                "teamId": None,
                "assignmentLogic": "RoundRobin",
                "onlyOnlineUsers": False,
                "onlyUsersContactsLess": None,
                "timeout": {"value": 7, "unit": "days"},
                "connectors": conectores,
            },
        })
        self._ultimo = pid
        return pid, conectores[0]

    def cerrar(self, padre: Any = None, *, resumen: str = "",
               nombre: str | None = None) -> str:
        """Cierra la conversación. Es terminal: no admite hijos."""
        return self._paso("closeConversation", {"category": "", "summary": resumen},
                          padre, nombre, "Close Conversation")

    # ── horarios ─────────────────────────────────────────────────────────────

    DIAS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

    def horario(self, tramos: dict, padre: Any = None, *,
                dentro: bool = True, zona: str = "America/Guatemala",
                nombre: str | None = None) -> tuple[str, str, str]:
        """
        Ramifica según la hora y el día. Devuelve (id, id_dentro, id_fuera).

        `tramos` es un diccionario día → (inicio, fin) en formato "HH:MM". Los días
        que no menciones quedan **presentes pero desactivados**, que es como lo hace
        la interfaz: nunca borra un día, lo marca `disabled`.

            # Turno de tarde entre semana
            hor, si, no = wf.horario({
                "mon": ("12:00", "18:00"),
                "tue": ("12:00", "18:00"),
                "wed": ("12:00", "18:00"),
            })
            wf.asignar(1234, si)
            wf.mensaje(no, "Ahora mismo no hay nadie en turno.")

        Con `dentro=False` la rama de éxito es la de FUERA del horario. Sirve para
        el patrón «bloquear la madrugada»: se marca 00:00–05:59 todos los días y se
        pregunta por lo contrario.

        ⚠️ La zona horaria va en el nodo, no en la cuenta. Si el equipo está en
        Bogotá y la cuenta en Guatemala, aquí se pone `America/Bogota` o los turnos
        salen corridos una hora.
        """
        pid = self._nuevo_id()
        conectores = self._conectores_de(pid, CONECTORES["dateTime"], "dateTimeConnector")

        times = []
        for dia in self.DIAS:
            if dia in tramos:
                inicio, fin = tramos[dia]
                times.append({"day": dia, "startTime": inicio, "endTime": fin,
                              "disabled": False})
            else:
                # Presente pero apagado: así lo deja la interfaz al desmarcar un día.
                times.append({"day": dia, "startTime": "09:00", "endTime": "18:00",
                              "disabled": True})

        padre = self._ultimo if padre is None else padre
        self._validar_padre(padre)
        self._pasos.append({
            "id": pid, "parentId": padre, "type": "dateTime",
            "name": nombre or self._nombre_auto("Date & Time"),
            "data": {
                "action": "businessHours",
                "condition": "isWithin" if dentro else "isNotWithin",
                "times": times,
                "timezone": zona,
                "startDateTime": None,
                "endDateTime": None,
                "connectors": conectores,
            },
        })
        self._ultimo = pid
        return pid, conectores[0], conectores[1]

    # ── saltos ───────────────────────────────────────────────────────────────

    def saltar_a(self, destino: str, padre: Any = None,
                 nombre: str | None = None, *, max_saltos: int = 1) -> str:
        """
        Salta a otro paso del MISMO workflow. Terminal.

        `max_saltos` es el tope de repeticiones, para no caer en un bucle infinito.
        """
        return self._paso("jumpTo", {"stepId": destino, "maxJumps": max_saltos},
                          padre, nombre, "Jump To")

    def ir_a_workflow(self, workflow_id: int, step_id: str | None = None,
                      padre: Any = None, nombre: str | None = None) -> str:
        """Salta a otro workflow; sin `step_id`, entra por su disparador. Terminal."""
        data: dict[str, Any] = {"workflowId": workflow_id, "stepId": step_id}
        return self._paso("triggerWorkflow", data, padre, nombre, "Trigger Workflow")

    def esperar(self, valor: int, unidad: str = "minutes", padre: Any = None,
                nombre: str | None = None) -> str:
        if unidad not in ("seconds", "minutes", "hours", "days"):
            raise ErrorDeWorkflow(f"Unidad de espera no válida: {unidad}")
        return self._paso("wait", {"value": valor, "unit": unidad},
                          padre, nombre, "Wait")

    # ── salida ───────────────────────────────────────────────────────────────

    def validar(self) -> list[str]:
        """Devuelve la lista de problemas. Vacía = el workflow está bien formado."""
        problemas: list[str] = []
        ids = [p["id"] for p in self._pasos]

        if len(ids) != len(set(ids)):
            problemas.append("Hay ids repetidos.")

        triggers = [p for p in self._pasos if p["type"] == "trigger"]
        if len(triggers) != 1:
            problemas.append(f"Debe haber exactamente 1 trigger, hay {len(triggers)}.")

        hijos_trigger = [p for p in self._pasos if p["parentId"] == 1]
        if len(hijos_trigger) != 1:
            problemas.append(
                f"El trigger debe tener exactamente 1 hijo, tiene {len(hijos_trigger)}."
            )

        conocidos = set(ids)
        for p in self._pasos:
            if p["type"] == "trigger":
                continue
            if p["parentId"] not in conocidos:
                problemas.append(f"«{p.get('name')}» ({p['id']}) cuelga de un padre inexistente.")

        for p in self._pasos:
            if p["type"] in TERMINALES:
                if any(q["parentId"] == p["id"] for q in self._pasos):
                    problemas.append(
                        f"«{p['name']}» es {p['type']} (terminal) pero tiene hijos."
                    )

        for p in self._pasos:
            if p["type"] != "branch":
                continue
            conectores = [q for q in self._pasos if q["parentId"] == p["id"]]
            elses = [q for q in conectores if q["data"].get("conditions") is None]
            if len(conectores) < 2:
                problemas.append(
                    f"El branch «{p['name']}» tiene {len(conectores)} rama(s); "
                    "necesita al menos 2 (una con condición y el Else)."
                )
            if len(elses) != 1:
                problemas.append(
                    f"El branch «{p['name']}» tiene {len(elses)} ramas Else; "
                    "debe tener exactamente 1."
                )
            declarados = set(p["data"].get("connectors") or [])
            reales = {q["id"] for q in conectores}
            if declarados != reales:
                problemas.append(
                    f"En el branch «{p['name']}», data.connectors no cuadra con los "
                    "conectores reales."
                )

        for p in self._pasos:
            if p["type"] == "sendMessage" and p["data"].get("connectors"):
                problemas.append(
                    f"«{p['name']}»: en sendMessage, data.connectors debe ir vacío."
                )

        for p in self._pasos:
            if p["type"] == "jumpTo":
                destino = p["data"].get("stepId")
                if destino not in conocidos:
                    problemas.append(
                        f"«{p['name']}» salta a {destino!r}, que no existe en este workflow."
                    )
        return problemas

    def a_dict(self) -> dict:
        problemas = self.validar()
        if problemas:
            raise ErrorDeWorkflow(
                "El workflow no está bien formado:\n  - " + "\n  - ".join(problemas)
            )
        ahora_ms = int(time.time() * 1000)
        return {
            "id": self.id,
            "name": self.nombre,
            "description": self.descripcion,
            "status": "published",
            "publishedBy": self.created_by,
            "publishedAt": ahora_ms,
            "updatedAt": ahora_ms,
            "createdBy": self.created_by,
            "createdAt": self.created_at,
            # Espejo de los pasos `triggerWorkflow`; `toStepId` se omite si es null.
            "connectedToWorkflows": [
                {
                    "workflowId": p["data"]["workflowId"],
                    "fromStepId": p["id"],
                    **({"toStepId": p["data"]["stepId"]} if p["data"]["stepId"] else {}),
                }
                for p in self._pasos if p["type"] == "triggerWorkflow"
            ],
            "settings": self.settings,
            "workflow": self._pasos,
        }

    def guardar(self, ruta: str) -> str:
        """Valida y escribe el archivo listo para importar."""
        datos = self.a_dict()
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"))
        print(f"✓ {ruta} — {len(self._pasos)} pasos")
        print("  Impórtalo en respond.io: Workflows → ⋯ → Import")
        return ruta


if __name__ == "__main__":
    # Ejemplo mínimo ejecutable.
    wf = Workflow("Ejemplo de bienvenida", created_by=1001)
    saludo = wf.mensaje("¡Hola! 👋 Te damos la bienvenida.")
    rama = wf.branch(saludo, "¿De qué organización?")

    acme = wf.condicion(rama, "ACME", todas=False, cualquiera_de=[
        {"category": "lastIncomingMessage", "operator": "contains", "value": "ACME"},
        {"category": "lastIncomingMessage", "operator": "contains", "value": "Globex"},
    ])
    wf.etiqueta(acme, agregar=[50002])
    wf.campo("save_info", "ACME")
    wf.mensaje("Como parte del equipo de ACME tienes tarifas preferenciales 😊")

    otros = wf.otherwise(rama)
    wf.mensaje(otros, "Cuéntame en qué te puedo ayudar 😊")

    import tempfile, os
    destino = os.path.join(tempfile.gettempdir(), "ejemplo_workflow.json")
    wf.guardar(destino)
