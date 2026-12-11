# CAPRICORN · Capri, compañera de escritorio con IA

Capri es una mascota digital para Windows que vive en el escritorio. Habla contigo por voz o texto, mira por la webcam, cotillea qué ventana tienes abierta y, de vez en cuando, hace cosas por su cuenta.

![Ventana de Capri](data/capri_ui_preview.png)

## Qué hace

- **Avatar animado** (PySide6) con varias expresiones que cambian según su estado de ánimo. Sus pupilas siguen al ratón y de vez en cuando se mueve a otra zona del escritorio.
- **Conversación** con un LLM, local o en la nube:
  - **Local**: arranca y para `llama-server` (llama.cpp) bajo demanda, y lo duerme cuando no se usa para liberar VRAM.
  - **Cloud**: cualquier API compatible con OpenAI (OpenAI, OpenRouter, Groq, Gemini…).
- **Voz**: te escucha con `SpeechRecognition` (Google) y responde con `edge-tts`.
- **Visión por webcam en CPU** (MediaPipe): cuenta dedos, reconoce gestos, detecta caras, objetos, el color de tu ropa y la luz de la habitación.
- **Consciencia del PC**: ventana activa, tiempo sin tocar el teclado, uso de CPU y RAM.
- **Autonomía**: cada 45–140 s puede encender la cámara por sorpresa, comentar lo que estás haciendo o quejarse de estar encerrada. Todo se puede ajustar o desactivar en `.env`.

![Expresiones de Capri](data/capri_expressions_sheet.png)

La lista completa de capacidades y órdenes está en [docs/CAPACIDADES_Y_COMANDOS.md](docs/CAPACIDADES_Y_COMANDOS.md), y el plan del proyecto en [docs/ALCANCE_Y_ROADMAP.md](docs/ALCANCE_Y_ROADMAP.md).

## Requisitos

- Windows 10/11
- Python 3.11 o posterior
- Webcam y micrófono (opcionales)
- Para el modo local: [llama.cpp](https://github.com/ggml-org/llama.cpp) con `llama-server.exe` y un `models.ini` con tus modelos `.gguf`. Si no, una clave de API para el modo cloud.

## Instalación

```powershell
copy .env.example .env
```

Edita `.env`:

- `LLM_PROVIDER_MODE=local` y `LLAMA_DIR` con la carpeta de llama.cpp, **o**
- `LLM_PROVIDER_MODE=cloud` con `CLOUD_API_BASE_URL`, `CLOUD_API_KEY` y `CLOUD_MODEL_NAME`.

Después, doble clic en `run_capri.bat`. La primera vez crea el entorno `.venv` e instala `requirements.txt`.

## Uso

| Tecla | Acción |
|---|---|
| `RePag` | Enciende a Capri. Con Capri abierta: 1ª pulsación empieza a escucharte, 2ª termina y envía la orden |
| `AvPag` | Cierra a Capri y apaga `llama-server` para liberar la GPU |

`instalar_macro_windows.bat` deja esas teclas activas al iniciar Windows.

## Privacidad

Las imágenes de la webcam se analizan en tu equipo y no se envían a ningún sitio. Sí salen de tu PC: el texto de la conversación si usas el modo cloud, el audio del micrófono (se transcribe con el reconocimiento de voz de Google) y las respuestas que se convierten en voz (Microsoft Edge TTS). Capri guarda la conversación en `data/capri_memory.json` y la última foto de la webcam en `data/last_webcam_peek.jpg`; ambos están en `.gitignore`. Si no quieres que use la cámara por su cuenta, pon `WEBCAM_SPY_PROBABILITY=0` o `AUTONOMY_ENABLED=false`.

## Estructura

```
main.py                  ventana de Capri
capri_macro_daemon.py    escucha RePag / AvPag en segundo plano
src/config.py            configuración (lee .env)
src/llm/                 cliente LLM y gestión de llama-server
src/audio/               voz (STT / TTS)
src/autonomy/            sensores (webcam, ventanas, PC) y motor autónomo
src/personality/         personalidad y prompts de Capri
src/ui/                  avatar, ventana y panel HUD
data/vision_models/      modelos de MediaPipe (Apache 2.0)
```

## Licencia

[MIT](LICENSE). Los modelos de `data/vision_models/` son de Google MediaPipe y tienen licencia Apache 2.0.
