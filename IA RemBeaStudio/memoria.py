import json
import warnings
from pathlib import Path

RUTA_MEMORIA = Path(__file__).parent / "memoria_shau.json"
MAX_MENSAJES_HISTORIAL = 20


def cargar_memoria():
    base = {"historial": [], "recuerdos": []}
    if not RUTA_MEMORIA.exists():
        return base

    try:
        datos = json.loads(RUTA_MEMORIA.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        warnings.warn(f"No se pudo cargar {RUTA_MEMORIA.name}: {error}", RuntimeWarning)
        return base

    if not isinstance(datos, dict):
        warnings.warn("El archivo de memoria no tiene un objeto JSON válido.", RuntimeWarning)
        return base

    historial = datos.get("historial", [])
    recuerdos = datos.get("recuerdos", [])
    if not isinstance(historial, list):
        warnings.warn("El historial guardado no es una lista; se iniciará vacío.", RuntimeWarning)
        historial = []
    if not isinstance(recuerdos, list):
        warnings.warn("Los recuerdos guardados no son una lista; se iniciarán vacíos.", RuntimeWarning)
        recuerdos = []

    historial_valido = [
        mensaje for mensaje in historial
        if isinstance(mensaje, dict)
        and mensaje.get("role") in ("user", "assistant")
        and isinstance(mensaje.get("content"), str)
    ]
    recuerdos_validos = [
        recuerdo.strip()
        for recuerdo in recuerdos
        if isinstance(recuerdo, str) and recuerdo.strip()
    ]
    if len(historial_valido) != len(historial) or len(recuerdos_validos) != len(recuerdos):
        warnings.warn("Se omitieron elementos inválidos del archivo de memoria.", RuntimeWarning)

    return {
        "historial": recortar_historial(historial_valido),
        "recuerdos": recuerdos_validos,
    }


def guardar_memoria(datos):
    ruta_temporal = RUTA_MEMORIA.with_name(RUTA_MEMORIA.name + ".tmp")
    ruta_temporal.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    ruta_temporal.replace(RUTA_MEMORIA)


def recortar_historial(historial, max_mensajes=MAX_MENSAJES_HISTORIAL):
    if max_mensajes <= 0:
        return []
    mensajes_validos = [
        mensaje for mensaje in historial
        if isinstance(mensaje, dict)
        and mensaje.get("role") in ("user", "assistant")
        and isinstance(mensaje.get("content"), str)
    ]
    recortado = list(mensajes_validos[-max_mensajes:])
    while recortado and recortado[0].get("role") != "user":
        recortado.pop(0)
    return recortado
