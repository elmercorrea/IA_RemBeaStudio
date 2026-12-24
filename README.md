# SHAU local

SHAU es un asistente local en español que usa Ollama y guarda su historial y
recuerdos en `memoria_shau.json`, dentro de esta carpeta.

## Requisitos

- Windows
- Python 3.10 o posterior
- [Ollama para Windows](https://ollama.com/download)
- El modelo `llama3.2:3b` descargado en Ollama

## Primera instalación

Abre PowerShell en esta carpeta y ejecuta:

```powershell
python -m pip install -r requirements.txt
ollama pull llama3.2:3b
```

Después, inicia el programa con:

```powershell
python .\shau_Local.py
```

También puedes abrir `iniciar_shau.bat` con doble clic. Ollama debe estar
ejecutándose para que SHAU pueda responder.

Si prefieres otro modelo, cambia `MODELO` al principio de `shau_Local.py` por
el nombre que muestre `ollama list`.

## Comandos

- `salir`: guarda y cierra SHAU.
- `limpiar`: borra el historial de conversación, pero conserva los recuerdos.
- `/recordar <dato>`: guarda un recuerdo permanente.
- `/recuerdos`: muestra los recuerdos.
- `/olvidar`: borra los recuerdos permanentes.
- `/modo pc` o `/modo cliente`: cambia el estilo de asistencia.
- `recargar`: comprueba el archivo `Conocimiento.txt`. Su contenido se vuelve
  a leer automáticamente en cada mensaje.
- `/estado` y `/ayuda`: muestran el estado y la ayuda.

Los precios y datos de contacto de RemBeaStudio siguen pendientes en
`Conocimiento.txt`; complétalos allí para que SHAU pueda informar esos datos.

## Voz

SHAU reproduce sus respuestas por el altavoz de Windows. Puedes usar:

- `/voz on`: activa la voz.
- `/voz off`: desactiva la voz.
- `/voz probar`: reproduce una frase de prueba.
- `/voz estado`: muestra si la voz está activa.

## Pruebas

Ejecuta las pruebas incluidas desde esta carpeta:

```powershell
python -m unittest discover -s tests -v
```

## Audio

`oido.py` incluye utilidades para analizar audio PCM de 16 bits y archivos
WAV sin dependencias adicionales. También ofrece `grabar_audio(...)` para
intentos de grabación con FFmpeg en Windows.
