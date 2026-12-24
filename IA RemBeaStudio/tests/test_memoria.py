import json
import tempfile
import unittest
import warnings
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import memoria
import personalidad


class MemoriaTests(unittest.TestCase):
    def test_cargar_memoria_omite_elementos_invalidos(self):
        datos = {
            "historial": [
                {"role": "assistant", "content": "respuesta huérfana"},
                {"role": "user", "content": "Hola"},
                {"role": "assistant", "content": "¡Hola!"},
                {"role": "system", "content": "no permitido"},
                "mensaje incorrecto",
            ],
            "recuerdos": ["  dato útil  ", None, ""],
        }

        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "memoria.json"
            ruta.write_text(json.dumps(datos), encoding="utf-8")
            with patch.object(memoria, "RUTA_MEMORIA", ruta):
                with warnings.catch_warnings(record=True) as avisos:
                    warnings.simplefilter("always")
                    resultado = memoria.cargar_memoria()

        self.assertEqual(
            resultado["historial"],
            [
                {"role": "user", "content": "Hola"},
                {"role": "assistant", "content": "¡Hola!"},
            ],
        )
        self.assertEqual(resultado["recuerdos"], ["dato útil"])
        self.assertIsNone(resultado["ultima_sesion"])
        self.assertTrue(avisos)

    def test_cargar_memoria_json_corrupto_inicia_limpio(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "memoria.json"
            ruta.write_text("{json roto", encoding="utf-8")
            with patch.object(memoria, "RUTA_MEMORIA", ruta):
                with warnings.catch_warnings(record=True) as avisos:
                    warnings.simplefilter("always")
                    resultado = memoria.cargar_memoria()

        self.assertEqual(resultado, {"historial": [], "recuerdos": [], "ultima_sesion": None})
        self.assertTrue(avisos)

    def test_cargar_memoria_raiz_no_es_dict(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "memoria.json"
            ruta.write_text(json.dumps(["no", "es", "dict"]), encoding="utf-8")
            with patch.object(memoria, "RUTA_MEMORIA", ruta):
                with warnings.catch_warnings(record=True) as avisos:
                    warnings.simplefilter("always")
                    resultado = memoria.cargar_memoria()

        self.assertEqual(resultado, {"historial": [], "recuerdos": [], "ultima_sesion": None})
        self.assertTrue(avisos)

    def test_guardar_memoria_es_legible_por_cargar_memoria(self):
        datos = {
            "historial": [{"role": "user", "content": "¿Qué tal?"}],
            "recuerdos": ["Prefiere español"],
            "ultima_sesion": "2026-12-24T08:00:00",
        }

        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "memoria.json"
            with patch.object(memoria, "RUTA_MEMORIA", ruta):
                memoria.guardar_memoria(datos)
                self.assertEqual(memoria.cargar_memoria(), datos)
            self.assertFalse(ruta.with_name("memoria.json.tmp").exists())

    def test_recortar_historial_limita_y_comienza_con_usuario(self):
        historial = [
            {"role": "user", "content": "1"},
            {"role": "assistant", "content": "2"},
            {"role": "user", "content": "3"},
            {"role": "assistant", "content": "4"},
        ]

        self.assertEqual(memoria.recortar_historial(historial, max_mensajes=2), historial[2:])
        self.assertEqual(memoria.recortar_historial(historial, max_mensajes=3), historial[2:])
        self.assertEqual(memoria.recortar_historial(historial, max_mensajes=0), [])

    def test_agregar_recuerdo_evita_duplicados_y_respeta_limite(self):
        datos = {"historial": [], "recuerdos": [], "ultima_sesion": None}
        self.assertEqual(memoria.agregar_recuerdo(datos, "   "), ("vacio", ""))
        self.assertEqual(memoria.agregar_recuerdo(datos, "Me llamo   Elmer"), ("agregado", "Me llamo Elmer"))
        self.assertEqual(memoria.agregar_recuerdo(datos, "me llamo elmer"), ("duplicado", "me llamo elmer"))
        self.assertEqual(memoria.agregar_recuerdo(datos, "Otro dato", max_recuerdos=1), ("lleno", "Otro dato"))

    def test_eliminar_recuerdo_por_numero(self):
        datos = {"recuerdos": ["uno", "dos", "tres"]}
        self.assertIsNone(memoria.eliminar_recuerdo(datos, 0))
        self.assertIsNone(memoria.eliminar_recuerdo(datos, 5))
        self.assertEqual(memoria.eliminar_recuerdo(datos, 2), "dos")
        self.assertEqual(datos["recuerdos"], ["uno", "tres"])

    def test_actualizar_ultima_sesion_guarda_iso(self):
        datos = {"historial": [], "recuerdos": [], "ultima_sesion": None}
        fijo = datetime(2026, 12, 24, 9, 15, 30)
        resultado = memoria.actualizar_ultima_sesion(datos, momento=fijo)
        self.assertEqual(resultado, "2026-12-24T09:15:30")
        self.assertEqual(datos["ultima_sesion"], "2026-12-24T09:15:30")


class PersonalidadTests(unittest.TestCase):
    def test_prompt_sin_conocimiento_no_expone_precios(self):
        with patch.object(personalidad, "USAR_CONOCIMIENTO", False):
            prompt = personalidad.construir_prompt_sistema(
                recuerdos=["Le gusta Python"],
                modo="pc",
                ultima_sesion="2026-12-22T09:00:00",
                ahora=datetime(2026, 12, 24, 9, 0, 0),
            )
        self.assertIn("SHAU", prompt)
        self.assertIn("Le gusta Python", prompt)
        self.assertIn("2 días sin hablar", prompt)
        self.assertIn("mañana", prompt)
        self.assertNotIn("POR DEFINIR", prompt)
        self.assertNotIn("Información oficial de RemBeaStudio", prompt)

    def test_describir_momento_y_reencuentro(self):
        ahora = datetime(2026, 12, 24, 21, 30, 0)
        momento = personalidad.describir_momento(ahora)
        self.assertIn("jueves 24 de diciembre de 2026", momento)
        self.assertIn("noche", momento)
        self.assertIn("ayer", personalidad.describir_reencuentro("2026-12-23T10:00:00", ahora))
        self.assertIn("unos minutos", personalidad.describir_reencuentro("2026-12-24T21:25:00", ahora))


if __name__ == "__main__":
    unittest.main()