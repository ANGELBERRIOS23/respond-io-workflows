"""
Lo que emite el constructor tiene la misma forma que lo que exporta respond.io.

    python3 -m unittest discover -s tests
"""

import copy
import json
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

from constructor import ErrorDeWorkflow, Workflow  # noqa: E402
from explicar import describir  # noqa: E402
from validar import validar  # noqa: E402


def paso(datos, tipo):
    return next(p for p in datos["workflow"] if p["type"] == tipo)


class Forma(unittest.TestCase):
    def test_flujo_completo_pasa_el_validador(self):
        wf = Workflow("Prueba", created_by=1001)
        q, ok, mal = wf.pregunta("¿Cómo te llamas?", guardar_en="firstName")
        wf.saltar_a(q, mal)
        rama = wf.branch(ok)
        wf.mensaje("Hola", wf.condicion(rama, "Info", valor="info"))
        _, exito = wf.asignar_a_equipo(500, wf.otherwise(rama), logica="LeastContacts")
        wf.cerrar(exito)
        errores, _ = validar(wf.a_dict())
        self.assertEqual(errores, [])

    def test_el_disparador_nunca_sale_vacio(self):
        wf = Workflow("Prueba", created_by=1001)
        wf.mensaje("Hola")
        self.assertEqual(paso(wf.a_dict(), "trigger")["data"], {"type": "manualTrigger"})

    def test_la_pregunta_lleva_siempre_opciones_y_tiempo(self):
        wf = Workflow("Prueba", created_by=1001)
        self.assertEqual(len(wf.pregunta("¿Edad?", tipo="number", variable="edad")), 3)
        data = paso(wf.a_dict(), "askQuestion")["data"]
        self.assertEqual(data["question"]["options"], [])
        self.assertEqual(data["timeout"], {"value": 7, "unit": "days"})

    def test_con_espera_hay_tercer_conector(self):
        wf = Workflow("Prueba", created_by=1001)
        self.assertEqual(len(wf.pregunta("¿Sigues ahí?", espera=(1, "hours"))), 4)
        self.assertEqual(validar(wf.a_dict())[0], [])

    def test_saltos_entre_workflows(self):
        wf = Workflow("Prueba", created_by=1001)
        rama = wf.branch()
        a = wf.ir_a_workflow(1700000000000101, padre=wf.condicion(rama, valor="1"))
        b = wf.ir_a_workflow(1700000000000202, "abc123", padre=wf.otherwise(rama))
        self.assertEqual(wf.a_dict()["connectedToWorkflows"], [
            {"workflowId": 1700000000000101, "fromStepId": a},
            {"workflowId": 1700000000000202, "fromStepId": b, "toStepId": "abc123"},
        ])

    def test_errores_claros(self):
        wf = Workflow("Prueba", created_by=1001)
        rama = wf.branch()
        with self.assertRaises(ErrorDeWorkflow):
            wf.etiqueta(wf.condicion(rama, valor="x"), agregar=["por nombre"])
        with self.assertRaises(ErrorDeWorkflow):      # falta el Else
            wf.a_dict()


class Archivos(unittest.TestCase):
    def test_la_plantilla_es_valida_y_el_validador_detecta_lo_roto(self):
        datos = json.loads((RAIZ / "plantillas/minima.json").read_text(encoding="utf-8"))
        self.assertEqual(validar(datos), ([], []))
        rota = copy.deepcopy(datos)
        rota["workflow"] = [p for p in rota["workflow"] if p.get("name") != "Else"]
        self.assertTrue(validar(rota)[0])

    def test_el_ejemplo_de_la_documentacion_corre(self):
        texto = (RAIZ / "SKILL.md").read_text(encoding="utf-8")
        ejemplo = next(b for b in re.findall(r"```python\n(.*?)```", texto, re.S) if "Workflow(" in b)
        ambito = {}
        exec(ejemplo.replace('wf.guardar("bienvenida.json")', "datos = wf.a_dict()"), ambito)
        self.assertEqual(validar(ambito["datos"])[0], [])

    def test_explicar_dice_donde_se_guarda_la_respuesta(self):
        wf = Workflow("Prueba", created_by=1001)
        wf.pregunta("¿Código?", variable="codigo")
        self.assertIn("«codigo»", describir(paso(wf.a_dict(), "askQuestion")))


if __name__ == "__main__":
    unittest.main()
