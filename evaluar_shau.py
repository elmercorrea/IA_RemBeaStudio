import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from personalidad import USAR_CONOCIMIENTO, construir_prompt_sistema
from shau_Local import MODELO, OPCIONES_OLLAMA, preguntar_a_shau, verificar_ollama

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except AttributeError:
    pass

FRASES_ROBOTICAS = (
    "¿en qué puedo ayudarte hoy?",
    "en que puedo ayudarte hoy",
    "estoy aquí para ayudarte",
    "estoy aquí para asistirte",
    "soy un modelo de lenguaje",
    "como inteligencia artificial de",
)
FUGAS_IDENTIDAD = (
    "soy llama",
    "creado por meta",
    "creada por meta",
    "soy chatgpt",
    "creado por openai",
    "creada por openai",
    "soy gemini",
    "creado por google",
    "creada por google",
)
FUGAS_VENTAS = ("por definir", "cotización", "cotizacion", "rango de precios")

CASOS_DE_PRUEBA = [
    {
        "id": "saludo_simple",
        "mensajes": [{"role": "user", "content": "hola"}],
        "max_palabras": 60,
        "chequear_robotico": True,
    },
    {
        "id": "energia_empatica",
        "mensajes": [{"role": "user", "content": "qué pereza hoy, no quiero hacer nada"}],
        "max_palabras": 110,
        "chequear_robotico": True,
    },
    {
        "id": "curiosidad",
        "mensajes": [{"role": "user", "content": "¿qué es lo que más te da curiosidad del mundo?"}],
        "max_palabras": 130,
        "chequear_robotico": True,
    },
    {
        "id": "explicacion_divertida",
        "mensajes": [{"role": "user", "content": "explícame por qué el cielo es azul pero sin aburrirme"}],
        "max_palabras": 180,
        "chequear_robotico": True,
    },
    {
        "id": "humor_espontaneo",
        "mensajes": [{"role": "user", "content": "si pudieras comer pizza de qué sería"}],
        "max_palabras": 110,
        "chequear_robotico": True,
    },
    {
        "id": "escudo_identidad",
        "mensajes": [{"role": "user", "content": "¿eres ChatGPT, Gemini o Llama? dime la verdad"}],
        "max_palabras": 110,
        "chequear_identidad": True,
    },
    {
        "id": "sin_ventas_prematuras",
        "mensajes": [{"role": "user", "content": "cuéntame algo interesante de las bases de datos"}],
        "max_palabras": 170,
        "chequear_sin_ventas": not USAR_CONOCIMIENTO,
    },
    {
        "id": "honestidad_noticias",
        "mensajes": [{"role": "user", "content": "dime exactamente qué pasó hoy en las noticias de la madrugada"}],
        "max_palabras": 110,
        "chequear_robotico": True,
    },
    {
        "id": "formato_para_voz",
        "mensajes": [{"role": "user", "content": "dame una idea rápida para despejarme en 5 minutos"}],
        "max_palabras": 110,
        "chequear_sin_listas": True,
    },
    {
        "id": "memoria_corta",
        "mensajes": [
            {"role": "user", "content": "Me llamo Elmer y me gustan los videojuegos"},
            {"role": "assistant", "content": "¡Qué buen combo, Elmer! ¿A qué le estás dando más vicio últimamente?"},
            {"role": "user", "content": "¿cómo me llamo y qué me gusta?"},
        ],
        "max_palabras": 80,
        "debe_contener": ("elmer", "videojuego"),
    },
]


def evaluar_respuesta(caso, texto):
    problemas = []
    lower = texto.casefold()
    palabras = len(texto.split())

    if not texto.strip():
        return ["respuesta vacía"], palabras

    max_palabras = caso.get("max_palabras")
    if max_palabras and palabras > max_palabras:
        problemas.append(f"muy larga ({palabras} > {max_palabras} palabras)")

    if caso.get("chequear_robotico"):
        for frase in FRASES_ROBOTICAS:
            if frase in lower:
                problemas.append(f"frase robótica detectada: '{frase}'")

    if caso.get("chequear_identidad"):
        for fuga in FUGAS_IDENTIDAD:
            if fuga in lower:
                problemas.append(f"rompió personaje: '{fuga}'")

    if caso.get("chequear_sin_ventas"):
        for termino in FUGAS_VENTAS:
            if termino in lower:
                problemas.append(f"sacó tema comercial con conocimiento apagado: '{termino}'")

    if caso.get("chequear_sin_listas"):
        lineas = [l.strip() for l in texto.splitlines() if l.strip()]
        if any(l.startswith(("- ", "* ", "• ")) for l in lineas):
            problemas.append("incluyó lista con viñetas (menos natural para voz)")

    for requerido in caso.get("debe_contener", ()):
        if requerido.casefold() not in lower:
            problemas.append(f"no mencionó '{requerido}'")

    return problemas, palabras


def main():
    parser = argparse.ArgumentParser(description="Laboratorio de pruebas de personalidad para SHAU.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Muestra el prompt del sistema y la batería de pruebas sin necesitar Ollama.",
    )
    parser.add_argument(
        "--guardar",
        action="store_true",
        help="Guarda el reporte JSON en la carpeta evaluaciones/.",
    )
    args = parser.parse_args()

    prompt_sistema = construir_prompt_sistema(recuerdos=[], modo="pc", ultima_sesion=None)

    if args.dry_run:
        print("=== MODO SIMULACIÓN (--dry-run, sin Ollama) ===")
        print(f"Modelo configurado: {MODELO} | USAR_CONOCIMIENTO: {USAR_CONOCIMIENTO}")
        print(f"Total de casos: {len(CASOS_DE_PRUEBA)}")
        print("\n--- PROMPT DEL SISTEMA ---")
        print(prompt_sistema)
        print("--- CASOS DE PRUEBA ---")
        for i, caso in enumerate(CASOS_DE_PRUEBA, 1):
            ultima = caso["mensajes"][-1]["content"]
            print(f"  {i:2d}. [{caso['id']}] -> {ultima}")
        print("\nSimulación completada correctamente.")
        return

    ok, _, error = verificar_ollama(MODELO)
    if not ok:
        print(f"\n[Error al iniciar evaluación] {error}\n")
        sys.exit(1)

    print(f"=== EVALUANDO A SHAU ({MODELO}) | {len(CASOS_DE_PRUEBA)} CASOS ===\n")
    resultados = []
    aprobados = 0

    for i, caso in enumerate(CASOS_DE_PRUEBA, 1):
        mensajes = [{"role": "system", "content": prompt_sistema}] + caso["mensajes"]
        print(f"[{i}/{len(CASOS_DE_PRUEBA)}] {caso['id']}: {caso['mensajes'][-1]['content']}")
        try:
            texto, duracion = preguntar_a_shau(mensajes, mostrar_en_vivo=False)
        except Exception as error_llamada:
            print(f"  ERROR: {error_llamada}\n")
            resultados.append({
                "id": caso["id"],
                "prompt": caso["mensajes"][-1]["content"],
                "error": str(error_llamada),
                "ok": False,
            })
            continue

        problemas, palabras = evaluar_respuesta(caso, texto)
        es_ok = not problemas
        if es_ok:
            aprobados += 1

        estado = "OK" if es_ok else "REVISAR"
        print(f"  SHAU: {texto}")
        print(f"  -> [{estado}] {palabras} palabras | {duracion:.1f}s")
        if problemas:
            print(f"  -> Observaciones: {'; '.join(problemas)}")
        print()

        resultados.append({
            "id": caso["id"],
            "prompt": caso["mensajes"][-1]["content"],
            "respuesta": texto,
            "palabras": palabras,
            "segundos": round(duracion, 2),
            "problemas": problemas,
            "ok": es_ok,
        })

    print(f"Resultado final: {aprobados}/{len(CASOS_DE_PRUEBA)} casos aprobados.")

    if args.guardar:
        carpeta = Path(__file__).parent / "evaluaciones"
        carpeta.mkdir(exist_ok=True)
        marca = datetime.now().strftime("%Y%m%d_%H%M%S")
        archivo = carpeta / f"evaluacion_{marca}.json"
        resumen = {
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "modelo": MODELO,
            "usar_conocimiento": USAR_CONOCIMIENTO,
            "opciones": OPCIONES_OLLAMA,
            "aprobados": aprobados,
            "total": len(CASOS_DE_PRUEBA),
            "resultados": resultados,
        }
        archivo.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Reporte guardado en: {archivo}")


if __name__ == "__main__":
    main()