import tempfile
import unittest
import sys
from pathlib import Path
from unittest.mock import patch, Mock

import voz


class VozTests(unittest.TestCase):
    def test_normalizar_porcentaje(self):
        self.assertEqual(voz.normalizar_porcentaje("6"), "+6%")
        self.assertEqual(voz.normalizar_porcentaje("+8%"), "+8%")
        self.assertEqual(voz.normalizar_porcentaje("-5%"), "-5%")
        self.assertEqual(voz.normalizar_porcentaje("0"), "+0%")
        with self.assertRaises(ValueError):
            voz.normalizar_porcentaje("rapido")
        with self.assertRaises(ValueError):
            voz.normalizar_porcentaje("+200%")

    def test_normalizar_hz(self):
        self.assertEqual(voz.normalizar_hz("4"), "+4Hz")
        self.assertEqual(voz.normalizar_hz("+6hz"), "+6Hz")
        self.assertEqual(voz.normalizar_hz("-3Hz"), "-3Hz")
        self.assertEqual(voz.normalizar_hz("0"), "+0Hz")
        with self.assertRaises(ValueError):
            voz.normalizar_hz("agudo")
        with self.assertRaises(ValueError):
            voz.normalizar_hz("+90Hz")

    def test_limpiar_texto_para_voz(self):
        crudo = "¡Hola **Elmer**! Mira [mi web](https://ejemplo.com) 😀 `print(1)`\n```python\nx=1\n```"
        limpio = voz.limpiar_texto_para_voz(crudo)
        self.assertIn("¡Hola Elmer!", limpio)
        self.assertIn("mi web", limpio)
        self.assertNotIn("https://", limpio)
        self.assertNotIn("**", limpio)
        self.assertNotIn("`", limpio)
        self.assertNotIn("😀", limpio)
        self.assertIn("Te dejé un bloque de código en pantalla.", limpio)

    def test_guardar_y_cargar_config_voz(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "voz_config.json"
            with patch.object(voz, "RUTA_CONFIG_VOZ", ruta):
                self.assertEqual(voz.cargar_config_voz(), voz.CONFIG_POR_DEFECTO)
                voz.guardar_config_voz({"voz": "es-MX-DaliaNeural", "velocidad": "10", "tono": "5"})
                cargada = voz.cargar_config_voz()
                self.assertEqual(
                    cargada,
                    {"voz": "es-MX-DaliaNeural", "velocidad": "+10%", "tono": "+5Hz"},
                )
                self.assertFalse(ruta.with_name("voz_config.json.tmp").exists())

                ruta.write_text("{corrupto", encoding="utf-8")
                with self.assertWarns(RuntimeWarning):
                    self.assertEqual(voz.cargar_config_voz(), voz.CONFIG_POR_DEFECTO)

    def test_limpiar_conserva_espanol_y_puntuacion(self):
        texto = "¿Año nuevo? ¡Sí, 100% seguro; niño y canción!"
        self.assertEqual(voz.limpiar_texto_para_voz(texto), texto)

    def test_limpiar_quita_vinetas_y_encabezados(self):
        texto = "## Hola\n- primer punto\n* segundo punto"
        limpio = voz.limpiar_texto_para_voz(texto)
        self.assertEqual(limpio, "Hola primer punto segundo punto")

    def test_limpiar_conserva_guion_bajo_en_palabras_y_quita_cursiva(self):
        self.assertEqual(
            voz.limpiar_texto_para_voz("revisa mi_variable y _esto_ *lindo*"),
            "revisa mi_variable y esto lindo",
        )

    def test_hablar_usa_windows_speech_si_pyttsx3_no_esta_disponible(self):
        resultado = Mock(returncode=0, stderr="")
        with patch("voz.subprocess.run", return_value=resultado) as ejecutar:
            with patch.dict(sys.modules, {"pyttsx3": None}):
                reproducida, error = voz.hablar("Hola desde SHAU")

        self.assertTrue(reproducida)
        self.assertIsNone(error)
        ejecutar.assert_called_once()


if __name__ == "__main__":
    unittest.main()
