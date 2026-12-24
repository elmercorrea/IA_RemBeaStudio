import json
import warnings
from datetime import datetime
from pathlib import Path

RUTA_MEMORIA = Path(__file__).parent / "memoria_shau.json"
MAX_MENSAJES_HISTORIAL = 20
MAX_RECUERDOS = 30


def _validar_historial(historial):
    return [
        mensaje for mensaje in historial
        if isinstance(mensaje, dict)
        and mensaje.get("role") in ("user", "assistant")
        and isinstance(mensaje.get("content"), str)
    ]


def _validar_recuerdos(recuerdos):
    return [
        recuerdo.strip()
        for recuerdo in recuerdos
        if isinstance(recuerdo, str) and recuerdo.strip()
    ]


def _validar_ultima_sesion(valor):
    if valor is None:
        return None
    if not isinstance(valor, str):
        warnings.warn("El campo ultima_sesion no es una cadena válida; se omitirá.", RuntimeWarning)
        return None
    try:
        datetime.fromisoformat(valor)
    except ValueError:
        warnings.warn("El campo ultima_sesion no tiene una fecha ISO válida; se omitirá.", RuntimeWarning)
        return None
    return valor


def _crear_base():
    return {"historial": [], "recuerdos": [], "ultima_sesion": None}


def cargar_memoria():
    if not RUTA_MEMORIA.exists():
        return _crear_base()

    try:
        datos = json.loads(RUTA_MEMORIA.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        warnings.warn(f"No se pudo cargar {RUTA_MEMORIA.name}: {error}", RuntimeWarning)
        return _crear_base()

    if not isinstance(datos, dict):
        warnings.warn("El archivo de memoria no tiene un objeto JSON válido.", RuntimeWarning)
        return _crear_base()

    historial = datos.get("historial", [])
    recuerdos = datos.get("recuerdos", [])
    if not isinstance(historial, list):
        warnings.warn("El historial guardado no es una lista; se iniciará vacío.", RuntimeWarning)
        historial = []
    if not isinstance(recuerdos, list):
        warnings.warn("Los recuerdos guardados no son una lista; se iniciarán vacíos.", RuntimeWarning)
        recuerdos = []

    historial_valido = _validar_historial(historial)
    recuerdos_validos = _validar_recuerdos(recuerdos)
    ultima_sesion = _validar_ultima_sesion(datos.get("ultima_sesion"))

    if len(historial_valido) != len(historial) or len(recuerdos_validos) != len(recuerdos):
        warnings.warn("Se omitieron elementos inválidos del archivo de memoria.", RuntimeWarning)

    return {
        "historial": recortar_historial(historial_valido),
        "recuerdos": recuerdos_validos[:MAX_RECUERDOS],
        "ultima_sesion": ultima_sesion,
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
    mensajes_validos = _validar_historial(historial)
    recortado = list(mensajes_validos[-max_mensajes:])
    while recortado and recortado[0].get("role") != "user":
        recortado.pop(0)
    return recortado


def agregar_recuerdo(datos, texto, max_recuerdos=MAX_RECUERDOS):
    limpio = " ".join(texto.split()).strip()
    if not limpio:
        return "vacio", ""

    recuerdos = datos.setdefault("recuerdos", [])
    clave_nueva = limpio.casefold()
    if any(r.casefold() == clave_nueva for r in recuerdos):
        return "duplicado", limpio

    if len(recuerdos) >= max_recuerdos:
        return "lleno", limpio

    recuerdos.append(limpio)
    return "agregado", limpio


def eliminar_recuerdo(datos, numero_1_based):
    recuerdos = datos.get("recuerdos", [])
    if not isinstance(numero_1_based, int):
        return None
    if numero_1_based < 1 or numero_1_based > len(recuerdos):
        return None
    return recuerdos.pop(numero_1_based - 1)


def actualizar_ultima_sesion(datos, momento=None):
    momento = momento or datetime.now()
    datos["ultima_sesion"] = momento.isoformat(timespec="seconds")
    return datos["ultima_sesion"]