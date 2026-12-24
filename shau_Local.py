import json
import sys
import time
import requests

import voz

from memoria import (
    MAX_RECUERDOS,
    actualizar_ultima_sesion,
    agregar_recuerdo,
    cargar_memoria,
    eliminar_recuerdo,
    guardar_memoria,
    recortar_historial,
)
from personalidad import (
    USAR_CONOCIMIENTO,
    construir_instruccion_saludo,
    construir_prompt_sistema,
    leer_conocimiento,
    obtener_ruta_conocimiento,
)

# Ajusta este nombre exactamente por uno que te salga en 'ollama list'
MODELO = "llama3.2:3b"
URL_BASE = "http://localhost:11434"
URL_CHAT = f"{URL_BASE}/api/chat"
SALUDO_INICIAL = True
VOZ_ACTIVA = True
AVISO_VOZ_MOSTRADO = False

OPCIONES_OLLAMA = {
    "temperature": 0.85,
    "num_ctx": 2048,
    "num_predict": 320,
    "repeat_penalty": 1.1,
}

# Evita errores con tildes, 'ñ' o emojis en la terminal de Windows
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except AttributeError:
    pass


def verificar_ollama(modelo):
    try:
        respuesta = requests.get(f"{URL_BASE}/api/tags", timeout=5)
        respuesta.raise_for_status()
    except requests.exceptions.RequestException:
        return False, [], "No pude conectar con Ollama. Ábrelo en Windows (ícono junto al reloj) y vuelve a intentar."

    try:
        datos = respuesta.json()
    except ValueError:
        return False, [], "Ollama respondió con datos inválidos al consultar sus modelos."

    lista_modelos = datos.get("models", []) if isinstance(datos, dict) else []
    if not isinstance(lista_modelos, list):
        return False, [], "Ollama respondió con una lista de modelos inválida."

    modelos = [
        item.get("name", "")
        for item in lista_modelos
        if isinstance(item, dict) and item.get("name")
    ]
    if not modelos:
        return False, [], f"Ollama está abierto, pero no tienes modelos descargados. Ejecuta: ollama pull {modelo}"

    existe = any(m == modelo or m == f"{modelo}:latest" for m in modelos)
    if not existe:
        lista = ", ".join(modelos)
        return False, modelos, f"El modelo '{modelo}' no está instalado. Modelos disponibles: {lista}"

    return True, modelos, None


def preguntar_a_shau(mensajes, mostrar_en_vivo=True, opciones=None):
    payload = {
        "model": MODELO,
        "messages": mensajes,
        "stream": True,
        "keep_alive": "15m",
        "options": dict(OPCIONES_OLLAMA if opciones is None else opciones),
    }

    texto_completo = ""
    ya_empezo = False
    inicio = time.time()

    with requests.post(URL_CHAT, json=payload, stream=True, timeout=(10, 300)) as respuesta:
        respuesta.raise_for_status()
        for linea in respuesta.iter_lines(decode_unicode=False):
            if not linea:
                continue
            trozo = json.loads(linea.decode("utf-8"))
            if "error" in trozo:
                raise RuntimeError(trozo["error"])

            parte = trozo.get("message", {}).get("content", "")
            if parte:
                if mostrar_en_vivo:
                    if not ya_empezo:
                        print("\nSHAU: ", end="", flush=True)
                        ya_empezo = True
                    print(parte, end="", flush=True)
                texto_completo += parte

            if trozo.get("done"):
                break

    if mostrar_en_vivo and ya_empezo:
        print("\n")
    return texto_completo.strip(), time.time() - inicio


def hablar_respuesta(texto):
    global AVISO_VOZ_MOSTRADO
    if not VOZ_ACTIVA or not texto:
        return
    reproducida, error = voz.hablar(texto)
    if not reproducida and not AVISO_VOZ_MOSTRADO:
        print(f"\n[Aviso de voz] {error}\n")
        AVISO_VOZ_MOSTRADO = True


def saludar_al_iniciar(recuerdos, modo, sesion_anterior):
    mensajes = [
        {
            "role": "system",
            "content": construir_prompt_sistema(
                recuerdos=recuerdos,
                modo=modo,
                ultima_sesion=sesion_anterior,
            ),
        },
        {"role": "user", "content": construir_instruccion_saludo()},
    ]
    opciones_saludo = dict(OPCIONES_OLLAMA, num_predict=100)
    try:
        texto, duracion = preguntar_a_shau(mensajes, mostrar_en_vivo=True, opciones=opciones_saludo)
        hablar_respuesta(texto)
        return duracion
    except requests.exceptions.RequestException:
        texto = "¡Hola! Qué bueno verte por aquí. ¿Con qué arrancamos hoy?"
        print(f"\nSHAU: {texto}\n")
        hablar_respuesta(texto)
        return None
    except Exception:
        texto = "¡Hola! Ya estoy despierta y lista para charlar. ¿Qué cuentas?"
        print(f"\nSHAU: {texto}\n")
        hablar_respuesta(texto)
        return None


def mostrar_ayuda():
    print("Comandos disponibles:")
    print("  salir                 -> Guarda la memoria y cierra SHAU")
    print("  limpiar               -> Reinicia la charla (conserva recuerdos permanentes)")
    print("  recargar              -> Verifica Conocimiento.txt y el estado de USAR_CONOCIMIENTO")
    print("  /recordar <dato>      -> Guarda un recuerdo permanente (evita duplicados)")
    print("  /recuerdos            -> Muestra los recuerdos numerados")
    print("  /olvidar <número>     -> Borra un recuerdo puntual (ej: /olvidar 2)")
    print("  /olvidar todo         -> Borra todos los recuerdos permanentes")
    print("  /modo pc | cliente    -> Cambia entre asistente de PC y atención web")
    print("  /voz on | off        -> Activa o desactiva que SHAU hable")
    print("  /voz probar          -> Reproduce una frase de prueba")
    print("  /estado               -> Muestra modelo, memoria, conocimiento y último tiempo\n")


def guardar_estado(datos_memoria):
    actualizar_ultima_sesion(datos_memoria)
    guardar_memoria(datos_memoria)


def main():
    global VOZ_ACTIVA
    ok, modelos, error = verificar_ollama(MODELO)
    if not ok:
        print(f"\n[Error al iniciar SHAU] {error}\n")
        sys.exit(1)

    datos_memoria = cargar_memoria()
    sesion_anterior = datos_memoria.get("ultima_sesion")
    modo = "pc"
    ultimo_tiempo = None

    estado_conocimiento = "activo" if USAR_CONOCIMIENTO else "apagado (solo personalidad)"
    print("\n=== SHAU ESTÁ EN LÍNEA (MODO LOCAL) ===")
    print(f"Modelo activo: {MODELO} | Modo: {modo} | Conocimiento empresa: {estado_conocimiento}")
    print(
        f"Memoria cargada: {len(datos_memoria['historial'])} mensajes, "
        f"{len(datos_memoria['recuerdos'])}/{MAX_RECUERDOS} recuerdos."
    )
    print("Escribe '/ayuda' para ver los comandos.")

    if SALUDO_INICIAL:
        ultimo_tiempo = saludar_al_iniciar(datos_memoria["recuerdos"], modo, sesion_anterior)
    else:
        print()

    try:
        while True:
            mensaje = input("Tú: ").strip()
            if not mensaje:
                continue

            lower = mensaje.lower()

            if lower == "salir":
                guardar_estado(datos_memoria)
                despedida = "¡Nos vemos luego! Sigue aprendiendo cosas geniales."
                print(f"\nSHAU: {despedida}")
                hablar_respuesta(despedida)
                break

            if lower in ("/ayuda", "ayuda"):
                mostrar_ayuda()
                continue

            if lower == "limpiar":
                datos_memoria["historial"] = []
                guardar_estado(datos_memoria)
                print("[Charla reiniciada; los recuerdos permanentes se conservan]\n")
                continue

            if lower == "recargar":
                ruta = obtener_ruta_conocimiento()
                if ruta is None:
                    print("\n[Aviso] No se encontró Conocimiento.txt en la carpeta del proyecto.\n")
                else:
                    try:
                        contenido = leer_conocimiento()
                    except OSError as error:
                        print(f"\n[Error al leer {ruta.name}] {error}\n")
                    else:
                        if USAR_CONOCIMIENTO:
                            print(f"[{ruta.name} verificado ({len(contenido)} caracteres); activo en cada mensaje]\n")
                        else:
                            print(
                                f"[{ruta.name} verificado ({len(contenido)} caracteres), "
                                "pero USAR_CONOCIMIENTO está en False en personalidad.py]\n"
                            )
                continue

            if lower == "/recuerdos":
                if not datos_memoria["recuerdos"]:
                    print("[Aún no hay recuerdos guardados]\n")
                else:
                    print(f"\nRecuerdos guardados ({len(datos_memoria['recuerdos'])}/{MAX_RECUERDOS}):")
                    for i, r in enumerate(datos_memoria["recuerdos"], 1):
                        print(f"  {i}. {r}")
                    print()
                continue

            if lower == "/olvidar":
                print("[Uso: /olvidar <número> para borrar uno, o '/olvidar todo' para borrar todos]\n")
                continue

            if lower.startswith("/olvidar "):
                argumento = mensaje[len("/olvidar "):].strip()
                if argumento.lower() == "todo":
                    cantidad = len(datos_memoria["recuerdos"])
                    datos_memoria["recuerdos"] = []
                    guardar_estado(datos_memoria)
                    print(f"[Se borraron {cantidad} recuerdos permanentes]\n")
                elif argumento.isdigit():
                    borrado = eliminar_recuerdo(datos_memoria, int(argumento))
                    if borrado is None:
                        print("[Ese número no existe. Revisa la lista con '/recuerdos']\n")
                    else:
                        guardar_estado(datos_memoria)
                        print(f"[Recuerdo #{argumento} borrado]: {borrado}\n")
                else:
                    print("[Uso: /olvidar <número> o '/olvidar todo']\n")
                continue

            if lower == "/recordar":
                print("[Uso: /recordar seguido del dato que quieres que recuerde]\n")
                continue

            if lower.startswith("/recordar "):
                nota = mensaje[len("/recordar "):].strip()
                estado, limpio = agregar_recuerdo(datos_memoria, nota)
                if estado == "agregado":
                    guardar_estado(datos_memoria)
                    print(f"[Guardado en memoria permanente]: {limpio}\n")
                elif estado == "duplicado":
                    print(f"[Ese recuerdo ya estaba guardado]: {limpio}\n")
                elif estado == "lleno":
                    print(f"[Límite alcanzado ({MAX_RECUERDOS}). Borra uno con '/olvidar <número>']\n")
                else:
                    print("[No se guardó un recuerdo vacío]\n")
                continue

            if lower == "/modo":
                print(f"[Modo actual: {modo}. Usa '/modo pc' o '/modo cliente']\n")
                continue

            if lower.startswith("/modo "):
                nuevo_modo = lower.split(" ", 1)[1].strip()
                if nuevo_modo in ("pc", "cliente"):
                    modo = nuevo_modo
                    print(f"[Modo cambiado a: {modo}]\n")
                else:
                    print("[Modo no válido. Usa '/modo pc' o '/modo cliente']\n")
                continue

            if lower == "/estado":
                tiempo_txt = f"{ultimo_tiempo:.1f}s" if ultimo_tiempo is not None else "sin respuestas aún"
                sesion_txt = datos_memoria.get("ultima_sesion") or "sin registros"
                print(
                    f"[Estado] Modelo: {MODELO} | Modo: {modo} | "
                    f"Voz: {'activa' if VOZ_ACTIVA else 'apagada'} | "
                    f"Conocimiento empresa: {'activo' if USAR_CONOCIMIENTO else 'apagado'} | "
                    f"Temp: {OPCIONES_OLLAMA['temperature']} | ctx: {OPCIONES_OLLAMA['num_ctx']} | "
                    f"Mensajes en memoria: {len(datos_memoria['historial'])} | "
                    f"Recuerdos: {len(datos_memoria['recuerdos'])}/{MAX_RECUERDOS} | "
                    f"Última sesión guardada: {sesion_txt} | "
                    f"Última respuesta: {tiempo_txt} | "
                    f"Modelos Ollama: {', '.join(modelos)}\n"
                )
                continue

            if lower in ("/voz", "/voz estado"):
                print(f"[Voz] {'Activa' if VOZ_ACTIVA else 'Apagada'}\n")
                continue

            if lower == "/voz on":
                VOZ_ACTIVA = True
                print("[Voz activada]\n")
                hablar_respuesta("Hola, ya puedo hablar.")
                continue

            if lower == "/voz off":
                VOZ_ACTIVA = False
                print("[Voz desactivada]\n")
                continue

            if lower == "/voz probar":
                if not VOZ_ACTIVA:
                    print("[La voz está apagada. Escribe '/voz on' para activarla]\n")
                else:
                    reproducida, error_voz = voz.hablar("Hola, soy SHAU. Si escuchas esta frase, la voz está funcionando.")
                    if reproducida:
                        print("[Prueba de voz reproducida]\n")
                    else:
                        print(f"[No pude reproducir la prueba de voz] {error_voz}\n")
                continue

            # Agregamos el mensaje del usuario y preparamos el envío con el prompt actualizado
            datos_memoria["historial"].append({"role": "user", "content": mensaje})
            datos_memoria["historial"] = recortar_historial(datos_memoria["historial"])

            mensajes_para_ollama = [
                {
                    "role": "system",
                    "content": construir_prompt_sistema(
                        recuerdos=datos_memoria["recuerdos"],
                        modo=modo,
                        ultima_sesion=sesion_anterior,
                    ),
                }
            ] + datos_memoria["historial"]

            try:
                print("SHAU está pensando...")
                texto_shau, duracion = preguntar_a_shau(mensajes_para_ollama)
                ultimo_tiempo = duracion

                if texto_shau:
                    datos_memoria["historial"].append({"role": "assistant", "content": texto_shau})
                    datos_memoria["historial"] = recortar_historial(datos_memoria["historial"])
                    guardar_estado(datos_memoria)
                    hablar_respuesta(texto_shau)
                else:
                    datos_memoria["historial"].pop()
                    print("\n[Aviso] SHAU no devolvió respuesta. Intenta otra vez.\n")

            except requests.exceptions.ConnectionError:
                datos_memoria["historial"].pop()
                print("\n[Error] Se perdió la conexión con Ollama. Verifica que siga abierto.\n")
            except requests.exceptions.ReadTimeout:
                datos_memoria["historial"].pop()
                print("\n[Error] SHAU tardó demasiado. Tu PC puede necesitar un modelo más ligero.\n")
            except requests.exceptions.HTTPError as e:
                datos_memoria["historial"].pop()
                print(f"\n[Error de Ollama] {e}\n")
            except Exception as e:
                datos_memoria["historial"].pop()
                print(f"\n[Error inesperado] {e}\n")

    except (KeyboardInterrupt, EOFError):
        guardar_estado(datos_memoria)
        print("\n[Memoria guardada. SHAU cerrada correctamente.]")


if __name__ == "__main__":
    main()