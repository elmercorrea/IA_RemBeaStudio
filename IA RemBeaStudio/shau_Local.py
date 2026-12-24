import json
import sys
import time
import requests

from memoria import cargar_memoria, guardar_memoria, recortar_historial
from personalidad import construir_prompt_sistema, leer_conocimiento

# Ajusta este nombre exactamente por uno que te salga en 'ollama list'
MODELO = "llama3.2:3b"
URL_BASE = "http://localhost:11434"
URL_CHAT = f"{URL_BASE}/api/chat"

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
        modelo.get("name", "")
        for modelo in lista_modelos
        if isinstance(modelo, dict) and modelo.get("name")
    ]
    if not modelos:
        return False, [], f"Ollama está abierto, pero no tienes modelos descargados. Ejecuta: ollama pull {modelo}"

    existe = any(m == modelo or m == f"{modelo}:latest" for m in modelos)
    if not existe:
        lista = ", ".join(modelos)
        return False, modelos, f"El modelo '{modelo}' no está instalado. Modelos disponibles: {lista}"

    return True, modelos, None


def preguntar_a_shau(mensajes):
    payload = {
        "model": MODELO,
        "messages": mensajes,
        "stream": True,
        "keep_alive": "15m",
        "options": {
            "temperature": 0.85,
            "num_ctx": 2048,
            "num_predict": 320,
            "repeat_penalty": 1.1
        }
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
                if not ya_empezo:
                    print("\nSHAU: ", end="", flush=True)
                    ya_empezo = True
                print(parte, end="", flush=True)
                texto_completo += parte

            if trozo.get("done"):
                break

    if ya_empezo:
        print("\n")
    return texto_completo.strip(), time.time() - inicio


def mostrar_ayuda():
    print("Comandos disponibles:")
    print("  salir                 -> Guarda la memoria y cierra SHAU")
    print("  limpiar               -> Reinicia la charla (conserva recuerdos permanentes)")
    print("  recargar              -> Vuelve a leer Conocimiento.txt sin reiniciar")
    print("  /recordar <dato>      -> Guarda un recuerdo permanente (ej: /recordar Me llamo Elmer)")
    print("  /recuerdos            -> Muestra los recuerdos guardados")
    print("  /olvidar              -> Borra los recuerdos guardados")
    print("  /modo pc | cliente    -> Cambia entre asistente de PC y atención web")
    print("  /estado               -> Muestra modelo, memoria y último tiempo de respuesta\n")


def main():
    ok, modelos, error = verificar_ollama(MODELO)
    if not ok:
        print(f"\n[Error al iniciar SHAU] {error}\n")
        return

    datos_memoria = cargar_memoria()
    modo = "pc"
    ultimo_tiempo = None

    print("\n=== SHAU ESTÁ EN LÍNEA (MODO LOCAL) ===")
    print(f"Modelo activo: {MODELO} | Modo: {modo}")
    print(f"Memoria cargada: {len(datos_memoria['historial'])} mensajes, {len(datos_memoria['recuerdos'])} recuerdos.")
    print("Escribe '/ayuda' para ver los comandos.\n")

    try:
        while True:
            mensaje = input("Tú: ").strip()
            if not mensaje:
                continue

            lower = mensaje.lower()

            if lower == "salir":
                guardar_memoria(datos_memoria)
                print("\nSHAU: ¡Nos vemos luego! Sigue aprendiendo cosas geniales.")
                break

            if lower in ("/ayuda", "ayuda"):
                mostrar_ayuda()
                continue

            if lower == "limpiar":
                datos_memoria["historial"] = []
                guardar_memoria(datos_memoria)
                print("[Charla reiniciada; los recuerdos permanentes se conservan]\n")
                continue

            if lower == "recargar":
                try:
                    leer_conocimiento()
                    print("[Conocimiento.txt verificado; se vuelve a leer automáticamente en cada mensaje]\n")
                except OSError as error:
                    print(f"\n[Error al leer Conocimiento.txt] {error}\n")
                continue

            if lower == "/recuerdos":
                if not datos_memoria["recuerdos"]:
                    print("[Aún no hay recuerdos guardados]\n")
                else:
                    print("\nRecuerdos guardados:")
                    for i, r in enumerate(datos_memoria["recuerdos"], 1):
                        print(f"  {i}. {r}")
                    print()
                continue

            if lower == "/olvidar":
                datos_memoria["recuerdos"] = []
                guardar_memoria(datos_memoria)
                print("[Recuerdos permanentes borrados]\n")
                continue

            if lower == "/recordar":
                print("[Uso: /recordar seguido del dato que quieres que recuerde]\n")
                continue

            if lower.startswith("/recordar "):
                nota = mensaje[len("/recordar "):].strip()
                if nota:
                    datos_memoria["recuerdos"].append(nota)
                    guardar_memoria(datos_memoria)
                    print(f"[Guardado en memoria permanente]: {nota}\n")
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
                print(
                    f"[Estado] Modelo: {MODELO} | Modo: {modo} | "
                    f"Mensajes en memoria: {len(datos_memoria['historial'])} | "
                    f"Recuerdos: {len(datos_memoria['recuerdos'])} | "
                    f"Última respuesta: {tiempo_txt} | "
                    f"Modelos Ollama: {', '.join(modelos)}\n"
                )
                continue

            # Agregamos el mensaje del usuario y preparamos el envío con el prompt actualizado
            datos_memoria["historial"].append({"role": "user", "content": mensaje})
            datos_memoria["historial"] = recortar_historial(datos_memoria["historial"])

            mensajes_para_ollama = [
                {"role": "system", "content": construir_prompt_sistema(datos_memoria["recuerdos"], modo)}
            ] + datos_memoria["historial"]

            try:
                print("SHAU está pensando...")
                texto_shau, duracion = preguntar_a_shau(mensajes_para_ollama)
                ultimo_tiempo = duracion

                if texto_shau:
                    datos_memoria["historial"].append({"role": "assistant", "content": texto_shau})
                    datos_memoria["historial"] = recortar_historial(datos_memoria["historial"])
                    guardar_memoria(datos_memoria)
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

    except KeyboardInterrupt:
        guardar_memoria(datos_memoria)
        print("\n[Memoria guardada. SHAU cerrada correctamente.]")


if __name__ == "__main__":
    main()
