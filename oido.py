"""Herramientas de audio para SHAU.

Este modulo trabaja con PCM de 16 bits sin requerir paquetes externos.
Ademas puede leer archivos WAV y grabar audio desde Windows con una opcion
de PowerShell cuando esta disponible.
"""

import array
import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path


def calcular_rms(datos):
    """Calcula el RMS de bytes PCM de 16 bits en little-endian."""
    if isinstance(datos, array.array):
        muestras = datos
    elif isinstance(datos, bytes):
        if len(datos) % 2:
            raise ValueError("Los datos PCM deben contener muestras de 16 bits completas.")
        muestras = array.array("h")
        muestras.frombytes(datos)
        if sys.byteorder != "little":
            muestras.byteswap()
    elif isinstance(datos, (list, tuple)):
        muestras = array.array("h", datos)
    else:
        raise TypeError("El audio debe ser bytes, una lista o un array de enteros.")

    if not muestras:
        return 0.0
    suma = sum(int(muestra) * int(muestra) for muestra in muestras)
    return math.sqrt(suma / len(muestras))


def calcular_rms_pcm(datos):
    """Alias descriptivo de calcular_rms."""
    return calcular_rms(datos)


def obtener_rms_wav(ruta):
    """Lee un WAV PCM de 16 bits y devuelve su valor RMS."""
    with wave.open(str(ruta), "rb") as archivo:
        if archivo.getsampwidth() != 2:
            raise ValueError("Solo se admiten archivos WAV PCM de 16 bits.")
        if archivo.getnchannels() not in (1, 2):
            raise ValueError("Solo se admiten audio mono o estereo.")

        datos = archivo.readframes(archivo.getnframes())

    if archivo.getnchannels() == 1:
        return calcular_rms(datos)

    muestras = array.array("h")
    muestras.frombytes(datos)
    if sys.byteorder != "little":
        muestras.byteswap()
    canales = [muestras[i] for i in range(0, len(muestras), 2)]
    derechos = [muestras[i] for i in range(1, len(muestras), 2)]
    promedio = [int((izq + der) / 2) for izq, der in zip(canales, derechos)]
    return calcular_rms(promedio)


def _crear_pcm_tono(amplitud=5000, muestras=1600):
    arr = array.array("h", [amplitud if i % 2 == 0 else -amplitud for i in range(muestras)])
    return arr.tobytes()


def crear_wav(ruta, datos_pcm, tasa_muestreo=16000, canales=1):
    """Crea un WAV PCM de 16 bits; devuelve la ruta usada."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setnchannels(canales)
        archivo.setsampwidth(2)
        archivo.setframerate(tasa_muestreo)
        archivo.writeframes(datos_pcm)
    return ruta


def grabar_audio(ruta="grabacion_shau.wav", segundos=5, tasa_muestreo=16000):
    """Graba audio con Windows SAPI/FFmpeg si estan disponibles.

    Devuelve (True, ruta, None) o (False, None, mensaje).
    """
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    script = (
        "$ErrorActionPreference = 'Stop'; "
        "if (Get-Command ffmpeg -ErrorAction SilentlyContinue) { "
        f"& ffmpeg -y -f dshow -i audio='Stereo Mix' -t {float(segundos):g} "
        f"-ar {int(tasa_muestreo)} -ac 1 '{ruta}' 2>$null "
        "} else { throw 'FFmpeg no esta instalado.' } "
        "if (-not (Test-Path -LiteralPath '{ruta}')) { throw 'No se creo el archivo de audio.' }"
    )
    try:
        resultado = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=max(10, float(segundos) + 30),
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return False, None, f"No se pudo iniciar la grabacion: {error}"

    if resultado.returncode == 0 and ruta.exists():
        return True, ruta, None
    detalle = resultado.stderr.strip() or "No se pudo grabar audio en Windows."
    return False, None, detalle
