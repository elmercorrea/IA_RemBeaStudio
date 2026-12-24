import json
import re
import os
import subprocess
import warnings
from pathlib import Path

RUTA_CONFIG_VOZ = Path(__file__).with_name("voz_config.json")
CONFIG_POR_DEFECTO = {
    "voz": "es-MX-DaliaNeural",
    "velocidad": "+0%",
    "tono": "+0Hz",
}


def _normalizar_ajuste(valor, unidad, limite):
    if isinstance(valor, bool) or not isinstance(valor, (str, int)):
        raise ValueError(f"El ajuste debe ser un entero con o sin unidad {unidad}.")

    texto = str(valor).strip()
    coincidencia = re.fullmatch(r"([+-]?\d+)\s*(%|hz)?", texto, flags=re.IGNORECASE)
    if coincidencia is None:
        raise ValueError(f"El ajuste debe ser un entero con o sin unidad {unidad}.")

    numero = int(coincidencia.group(1))
    unidad_recibida = coincidencia.group(2)
    if unidad_recibida and unidad_recibida.casefold() != unidad.casefold():
        raise ValueError(f"La unidad debe ser {unidad}.")
    if not -limite <= numero <= limite:
        raise ValueError(f"El ajuste debe estar entre {-limite} y {limite}{unidad}.")

    return f"{numero:+d}{unidad}"


def normalizar_porcentaje(valor):
    return _normalizar_ajuste(valor, "%", 100)


def normalizar_hz(valor):
    return _normalizar_ajuste(valor, "Hz", 50)


def limpiar_texto_para_voz(texto):
    if not isinstance(texto, str):
        raise TypeError("El texto para voz debe ser una cadena.")

    texto = re.sub(
        r"```.*?```",
        " Te dejé un bloque de código en pantalla. ",
        texto,
        flags=re.DOTALL,
    )
    texto = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", texto)
    texto = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)
    texto = re.sub(r"`+([^`]+)`+", r"\1", texto)
    texto = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", texto)
    texto = re.sub(r"(?m)^\s*(?:[-*+]|\d+[.)])\s+", "", texto)
    texto = re.sub(r"(?m)^\s*>\s?", "", texto)
    texto = re.sub(r"(\*\*|__)(.*?)\1", r"\2", texto, flags=re.DOTALL)
    texto = re.sub(r"(?<!\*)\*(?!\s)([^*\n]+?)(?<!\s)\*(?!\*)", r"\1", texto)
    texto = re.sub(r"(?<!\w)_(?!_)([^_\n]+)_(?!\w)", r"\1", texto)
    texto = texto.replace("~~", "")
    texto = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0E\uFE0F\u200D]", "", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _normalizar_config(config):
    if not isinstance(config, dict):
        raise ValueError("La configuración de voz debe ser un objeto JSON.")

    voz = config.get("voz", CONFIG_POR_DEFECTO["voz"])
    if not isinstance(voz, str) or not voz.strip():
        raise ValueError("El nombre de voz debe ser una cadena no vacía.")

    return {
        "voz": voz.strip(),
        "velocidad": normalizar_porcentaje(config.get("velocidad", "0")),
        "tono": normalizar_hz(config.get("tono", "0")),
    }


def cargar_config_voz():
    if not RUTA_CONFIG_VOZ.exists():
        return dict(CONFIG_POR_DEFECTO)

    try:
        contenido = RUTA_CONFIG_VOZ.read_text(encoding="utf-8")
        return _normalizar_config(json.loads(contenido))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        warnings.warn(
            f"No se pudo cargar la configuración de voz: {error}",
            RuntimeWarning,
        )
        return dict(CONFIG_POR_DEFECTO)


def guardar_config_voz(config):
    normalizada = _normalizar_config(config)
    ruta_temporal = RUTA_CONFIG_VOZ.with_name(RUTA_CONFIG_VOZ.name + ".tmp")
    ruta_temporal.write_text(
        json.dumps(normalizada, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ruta_temporal.replace(RUTA_CONFIG_VOZ)


def hablar(texto, config=None):
    """Reproduce texto con voz local de Windows."""
    limpio = limpiar_texto_para_voz(texto)
    if not limpio:
        return False, "No hay texto para hablar."

    config = _normalizar_config(config or cargar_config_voz())
    velocidad = int(config["velocidad"].rstrip("%").strip()) if "%" in config["velocidad"] else 0
    tono = int(config["tono"].lower().replace("hz", "").strip()) if "hz" in config["tono"].lower() else 0

    error_pyttsx3 = None
    try:
        import pyttsx3

        motor = pyttsx3.init()
        voces = motor.getProperty("voices")
        voz_encontrada = None
        nombre_buscado = config["voz"].lower()
        for voz in voces:
            voz_id = getattr(voz, "id", "")
            voz_nombre = getattr(voz, "name", "")
            if nombre_buscado in voz_id.lower() or nombre_buscado in voz_nombre.lower():
                voz_encontrada = voz_id
                break
        if voz_encontrada:
            motor.setProperty("voice", voz_encontrada)
        elif voces:
            for voz in voces:
                voz_id = getattr(voz, "id", "")
                voz_nombre = getattr(voz, "name", "")
                if "es-" in voz_id.lower() or "spanish" in voz_nombre.lower() or "espanol" in voz_nombre.lower():
                    motor.setProperty("voice", voz_id)
                    break

        motor.setProperty("rate", max(80, min(400, 200 + round(200 * velocidad / 100))))
        motor.say(limpio)
        motor.runAndWait()
        motor.stop()
        return True, None
    except Exception as error:
        error_pyttsx3 = error

    try:
        velocidad_sapi = max(-10, min(10, round(velocidad / 10)))
        entorno = os.environ.copy()
        entorno["SHAU_VOICE_TEXT"] = limpio
        entorno["SHAU_VOICE_RATE"] = str(velocidad_sapi)
        entorno["SHAU_VOICE_NAME"] = config["voz"]

        script = (
            "Add-Type -AssemblyName System.Speech;"
            "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            "$voiceName = $env:SHAU_VOICE_NAME;"
            "$voices = $synth.GetInstalledVoices() | Where-Object { $_.Enabled };"
            "$selected = $null;"
            "foreach ($item in $voices) {"
            "$info = $item.VoiceInfo;"
            "if ($info.Name -like '*es-*' -or $info.Culture.Name -like 'es-*') { $selected = $item; break }"
            "};"
            "if ($selected -ne $null) { $synth.SelectVoice($selected.VoiceInfo.Name) };"
            "$synth.Rate = [int]$env:SHAU_VOICE_RATE;"
            "$synth.Volume = 100;"
            "$synth.Speak($env:SHAU_VOICE_TEXT);"
        )
        resultado = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            env=entorno,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        if resultado.returncode == 0:
            return True, None
        return False, (resultado.stderr.strip() or "Windows Speech no pudo reproducir el audio.")
    except (OSError, subprocess.SubprocessError) as error_sapi:
        return False, f"No hay un reproductor de voz disponible: {error_pyttsx3}; {error_sapi}"