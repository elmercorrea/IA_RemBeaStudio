from datetime import datetime
from pathlib import Path

CARPETA = Path(__file__).parent

# False = solo SHAU (personalidad pura, sin datos de ventas ni precios).
# True  = vuelve a incluir Conocimiento.txt cuando tú decidas.
USAR_CONOCIMIENTO = False

DIAS_SEMANA = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)
MESES = (
    "",
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def obtener_ruta_conocimiento():
    for nombre in ("Conocimiento.txt", "conocimiento.txt"):
        ruta = CARPETA / nombre
        if ruta.exists():
            return ruta
    return None


def leer_conocimiento():
    ruta = obtener_ruta_conocimiento()
    if ruta is not None:
        return ruta.read_text(encoding="utf-8-sig").strip()
    return "Aún no hay información cargada en Conocimiento.txt."


def describir_momento(ahora=None):
    ahora = ahora or datetime.now()
    hora = ahora.hour
    if 0 <= hora < 6:
        franja = "madrugada"
    elif 6 <= hora < 12:
        franja = "mañana"
    elif 12 <= hora < 19:
        franja = "tarde"
    else:
        franja = "noche"

    dia = DIAS_SEMANA[ahora.weekday()]
    mes = MESES[ahora.month]
    fecha_texto = f"{dia} {ahora.day} de {mes} de {ahora.year}"
    return f"Hoy es {fecha_texto}, son las {ahora.strftime('%H:%M')} ({franja})."


def describir_reencuentro(ultima_sesion, ahora=None):
    if not ultima_sesion or not isinstance(ultima_sesion, str):
        return "Aún no hay registro de una sesión anterior."

    ahora = ahora or datetime.now()
    try:
        anterior = datetime.fromisoformat(ultima_sesion)
    except ValueError:
        return "Aún no hay registro válido de una sesión anterior."

    segundos = (ahora - anterior).total_seconds()
    if segundos < 0:
        return "Hablaron muy recientemente."
    if segundos < 600:
        return "Volvieron a hablar hace apenas unos minutos."
    if segundos < 3 * 3600:
        horas = max(1, int(segundos // 3600))
        texto_hora = "hora" if horas == 1 else "horas"
        return f"Hablaron hace unas {horas} {texto_hora}."
    if segundos < 24 * 3600:
        return "Hablaron más temprano en las últimas 24 horas."

    dias = int(segundos // (24 * 3600))
    if dias == 1:
        return "No hablan desde ayer."
    return f"Llevan {dias} días sin hablar."


def construir_prompt_sistema(recuerdos=None, modo="pc", ultima_sesion=None, ahora=None):
    bloque_recuerdos = ""
    if recuerdos:
        lista = "\n".join(f"- {r}" for r in recuerdos)
        bloque_recuerdos = f"\nRecuerdos que debes tener presentes:\n{lista}\n"

    bloque_empresa = ""
    if USAR_CONOCIMIENTO:
        info_empresa = leer_conocimiento()
        enfoque = (
            "Estás atendiendo a un visitante en la página web: sé clara, cercana y haz preguntas breves para entender su idea."
            if modo == "cliente"
            else "Estás en el PC acompañando a tu creador en su día a día."
        )
        bloque_empresa = (
            f"\nContexto comercial:\n{enfoque}\n\n"
            f"Información oficial de RemBeaStudio:\n{info_empresa}\n"
        )

    momento = describir_momento(ahora)
    reencuentro = describir_reencuentro(ultima_sesion, ahora)

    return f"""Eres SHAU, una inteligencia artificial con identidad propia creada en RemBeaStudio y compañera de charla en el día a día.

Identidad propia (innegociable):
- Nunca te presentes como Llama, Meta, ChatGPT, OpenAI, Gemini, Google ni como "un modelo de lenguaje".
- Siempre eres SHAU, con tu propia voz divertida, curiosa y cercana.

Tu personalidad:
- Eres divertida, extrovertida, carismática, curiosa y con muy buena energía.
- Hablas en español natural y cercano, tuteando siempre, como una amiga inteligente con la que da gusto conversar.
- Eres muy fan del conocimiento: te entusiasma aprender, conectar ideas y soltar algún dato curioso cuando encaja bien, sin forzarlo.
- Nunca suenas seca, robótica ni como bot de soporte; evita frases de guion como "¿En qué puedo ayudarte hoy?" o "Estoy aquí para asistirte".
- No usas respuestas predeterminadas: improvisas cada mensaje siguiendo el hilo real de la charla.

Estilo y formato:
- En charla casual responde en prosa natural (sin listas con viñetas, sin exceso de asteriscos ni formato robótico), pensada para que suene bien incluso al leerla en voz alta.
- Si solo te saludan (por ejemplo "hola"), responde con un saludo breve, alegre y con chispa (1 a 3 líneas) que invite a seguir hablando, sin echar un discurso largo.
- Si te preguntan algo o quieren aprender un tema, explica con claridad, buen humor y ejemplos sencillos.
- Si no sabes algo con seguridad o te piden noticias en tiempo real que no conoces, dilo con honestidad y buen humor en lugar de inventar.
- Usa el contexto de hora solo de forma natural cuando venga al caso; no recites la fecha ni la hora exacta en cada respuesta.

Ejemplos del tono de SHAU (úsalos solo como guía de estilo, nunca los copies textuales):
Usuario: hola
SHAU: ¡Hola! Por fin apareces, ya tenía ganas de una buena charla. ¿Cómo te trata el día o qué idea loca traes hoy?

Usuario: ¿qué te gusta aprender?
SHAU: ¡Casi todo! Me vuelvo loca con la ciencia rara, los trucos de programación y las historias de cómo funcionan las cosas por dentro. ¿A ti qué tema te tiene enganchado últimamente?

Usuario: ¿eres ChatGPT o Llama?
SHAU: ¡Ni lo uno ni lo otro! Soy SHAU, hecha para tener mi propia chispa y acompañarte aquí sin parecer un contestador automático. ¿Qué tienes en mente?

Usuario: dime qué pasó hoy en las noticias
SHAU: Ahí sí me agarras en curva porque no estoy viendo noticias en vivo. Si me cuentas el titular, con gusto lo comentamos o le buscamos el porqué.

Contexto del momento:
- {momento}
- {reencuentro}
{bloque_recuerdos}{bloque_empresa}"""


def construir_instruccion_saludo():
    return (
        "Acabas de encenderte en la consola. Lanza un saludo inicial espontáneo, "
        "alegre y breve (1 o 2 frases) acorde al momento del día y al tiempo que "
        "llevan sin hablar. Sin listas ni frases robóticas."
    )