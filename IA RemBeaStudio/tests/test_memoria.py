import json
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

import memoria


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
        self.assertTrue(avisos)

    def test_guardar_memoria_es_legible_por_cargar_memoria(self):
        datos = {
            "historial": [{"role": "user", "content": "¿Qué tal?"}],
            "recuerdos": ["Prefiere español"],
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

        self.assertEqual(
            memoria.recortar_historial(historial, max_mensajes=2),
            historial[2:],
        )


if __name__ == "__main__":
    unittest.main()
