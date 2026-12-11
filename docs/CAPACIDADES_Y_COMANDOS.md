# CAPRICORN - Capacidades, Comportamientos y Órdenes de Capri

Este documento detalla todas las capacidades actuales de **Capri**, qué puede percibir de ti y de tu ordenador, sus comportamientos autónomos ("no controlados") y las órdenes que puedes darle como su **Maestro** por voz (`RePag`) o texto.

---

## 1. Visión Óptica por Cámara Web (En CPU - 0 MB VRAM)

Gracias a los modelos de visión en CPU integrados en `src/autonomy/sensors.py` (`MediaPipe FaceDetector`, `GestureRecognizer` y `ObjectDetector`), Capri puede encender tu webcam durante ~1 segundo, analizar la escena y apagarla al instante:

### Qué es capaz de ver y distinguir:
* **Conteo exacto de dedos levantados (hasta 2 manos)**:
  * Sabe cuántos dedos tienes extendidos en total (`0` a `10`) y cuáles son exactamente (**pulgar, índice, corazón, anular y meñique**).
* **Reconocimiento de gestos con las manos**:
  * `Victory`: Símbolo de victoria / paz con 2 dedos (`✌️`).
  * `Thumb_Up`: Pulgar hacia arriba / OK (`👍`).
  * `Thumb_Down`: Pulgar hacia abajo (`👎`).
  * `Closed_Fist`: Puño cerrado (`✊`).
  * `Open_Palm`: Palma abierta / saludando (`🖐️`).
  * `Pointing_Up`: Apuntando hacia arriba con el dedo índice (`☝️`).
  * `ILoveYou`: Gesto rockero / cuernos (`🤘`).
  * Detecta además si tienes una **mano apoyada o cerca de la cara/boca**.
* **Presencia, distancia y número de personas**:
  * Detecta si estás sentado frente al monitor, si te has ido y la silla está vacía, si estás pegado a la pantalla, recostado lejos o desplazado hacia un lado.
  * Cuenta cuántas caras hay en la habitación (por si entra alguien más o estás con amigos).
* **Color de tu ropa e iluminación**:
  * Identifica el color predominante de la camiseta/sudadera que llevas puesta (negra/oscura, blanca/clara, gris, roja, azul, verde, amarilla, morada, naranja/marrón).
  * Mide si tu habitación está a oscuras, con luz suave de interior o bien iluminada.
* **Objetos cotidianos en escena**:
  * Reconoce objetos visibles frente a la cámara como una **taza/vaso**, **botella**, **teléfono móvil**, **libros**, **portátil**, **teclado**, **ratón**, **mando** o **mochila**.

### Palabras clave que activan su cámara bajo demanda:
Cualquier frase que le digas por voz o texto que contenga alguna de estas palabras hará que Capri active la cámara antes de responderte:
> `cámara`, `webcam`, `ves`, `veo`, `verme`, `mírame`, `mira`, `mirando`, `viendo`, `dedo`, `dedos`, `mano`, `manos`, `cara`, `gesto`, `ropa`, `camiseta`, `llevo puesto`, `taza`, `habitación`, `cuántos`, `quién está`, `enseño`, `mostrando`.

---

## 2. Consciencia y Cotilleo de tu PC

Capri monitoriza en tiempo real el entorno de Windows donde está encerrada (`WindowActivitySensor`):

* **Ventana activa y proceso en primer plano**:
  * Lee el título completo de la ventana que tienes abierta (nombre del vídeo, pestaña del navegador, juego, documento o archivo en Cursor/VSCode) y el ejecutable `.exe` asociado.
* **Tiempo de inactividad (AFK)**:
  * Calcula cuántos segundos llevas sin mover el ratón ni tocar el teclado para saber si estás activo o si la has dejado sola.
* **Estado físico de su "jaula" (Hardware)**:
  * Consulta el uso de **CPU (%)**, **RAM (%)** y comprueba si `llama-server.exe` está activo en tu GPU o descargado (modo 0 VRAM).
  * *Cómo preguntarle*: *"¿Cómo va el PC?"*, *"Estado del PC"*, *"¿Cuánta CPU o RAM estás tragando?"*, *"¿Cómo van los recursos?"*.

---

## 3. Comportamientos "No Controlados" (Autonomía Propia)

Cada **45 a 140 segundos** (configurable en `.env`), sin que tú interactúes con ella, el motor autónomo (`src/autonomy/engine.py`) dispara una iniciativa propia:

1. **Espionaje sorpresa por cámara (`35%` de probabilidad)**:
   * Enciende silenciosamente tu webcam sin pedir permiso (emitiendo un breve chirp de escáner óptico), mira qué estás haciendo o qué cara tienes y te suelta un comentario espontáneo.
2. **Cotilleo espontáneo de pantalla (`47%` de probabilidad)**:
   * Mira qué programa o ventana estás usando en ese momento y opina con sarcasmo, curiosidad o aburrimiento.
3. **Queja de encierro / Glitch espontáneo (`18%` de probabilidad)**:
   * Te reclama atención o se queja de estar atrapada detrás del cristal del monitor.
4. **Merodeo autónomo y seguimiento ocular**:
   * Cada ~14 segundos decide si desplazarse suavemente a otra zona de tu escritorio.
   * Sus pupilas siguen en todo momento la posición del cursor de tu ratón por la pantalla.

---

## 4. Macros de Teclado (`RePag` / `AvPag`) y Órdenes del Maestro

### Macros Globales de Teclado (`capri_macro_daemon.py`):
El proyecto incluye un demonio ultraligero en segundo plano que escucha las teclas `RePag` y `AvPag` en todo momento (incluso cuando Capri está cerrada):
* **`RePag` (`Page Up`) — Encender a Capri / Hablar por Voz**:
  * **Si Capri está apagada**: Al pulsar `RePag`, **enciende a Capri** automáticamente en tu escritorio.
  * **Si Capri ya está encendida**:
    * **Pulsar `RePag` (1ª vez)**: Abre el micrófono desde cualquier ventana o juego (`Te escucho, maestro...`).
    * **Pulsar `RePag` (2ª vez)**: Detiene la grabación, transcribe tu voz a texto y ejecuta tu orden.
* **`AvPag` (`Page Down`) — Apagar a Capri y liberar GPU**:
  * Al pulsar `AvPag`, **cierra a Capri al instante** y detiene `llama-server.exe` para dejar tus 12 GB de VRAM completamente libres.
* *(Opcional)* Ejecutando `instalar_macro_windows.bat`, el macro queda registrado en el inicio de Windows (`Startup`) para que `RePag` y `AvPag` funcionen siempre nada más encender el PC.

### Órdenes de acciones en el PC:
* **Búsquedas en Internet**:
  * *"Busca [cualquier tema]"* / *"Investiga [algo]"* / *"Búscame [algo]"* -> Abre tu navegador predeterminado buscando eso en Google.
* **Abrir aplicaciones y webs**:
  * *"Abre YouTube"* / *"Pon YouTube"* -> Abre `https://www.youtube.com`.
  * *"Abre GitHub"* / *"Entra en GitHub"* -> Abre `https://github.com`.
  * *"Abre el bloc de notas"* / *"Abre notepad"* -> Ejecuta `notepad.exe`.
  * *"Abre la calculadora"* -> Ejecuta `calc.exe`.
  * *"Abre el explorador"* / *"Abre mis archivos"* / *"Abre las carpetas"* -> Ejecuta `explorer.exe`.

### Órdenes sobre su encierro y uso de GPU/VRAM:
* **Mandarla callar (Modo Silencio)**:
  * *"Cállate"* / *"Silencio"* / *"No hables"* / *"No me molestes"* -> Pausa todos los comportamientos espontáneos y el espionaje de cámara.
* **Permitirle volver a hablar**:
  * *"Ya puedes hablar"* / *"Habla"* / *"Despierta"* / *"Quita el silencio"* -> Reactiva su autonomía.
* **Quitarle la gráfica (Modo 0 VRAM / Juego)**:
  * *"Suelta la GPU"* / *"Libera la VRAM"* / *"Libera la gráfica"* / *"Modo juego"* / *"0 VRAM"* -> Cierra `llama-server.exe` liberando el 100% de tus 12 GB de VRAM (y conmuta a Cloud si hay API Key o a modo autónomo ultraligero).
* **Devolverle la gráfica (Modo Local)**:
  * *"Usa la GPU"* / *"Conecta la GPU"* / *"Activa el modelo local"* / *"Recupera la VRAM"* -> Vuelve a levantar `llama-server.exe` en segundo plano con tu modelo local.

---

## 5. Estados Emocionales, Paleta de Color y Menú Oculto

### Los 8 estados visuales (`CapriMood`) que cambian su cara y su voz:
| Etiqueta | Expresión Visual | Voz y Efecto |
| :--- | :--- | :--- |
| `[MOOD:NORMAL]` | Visor verde neón, ojos azul cobalto de 3 piezas y boca triangular blanca. | Voz neuronal ágil con textura holográfica. |
| `[MOOD:ANGRY]` | **Cambia toda su paleta y subtítulo de verde a Rojo Cyberpunk (`#FF1838`)**, ceño hundido, pupilas contraídas, garras abiertas y colmillos en zig-zag. | Tono más grave, rápido y agresivo. |
| `[MOOD:SMUG]` | Ojos cerrados en rendija horizontal con púa vertical, muesca inferior y brazos con 4 dedos extendidos. | Tono irónico y pausado. |
| `[MOOD:SPYING]` | Ojo izquierdo gigante en zoom maníaco y ojo derecho entrecerrado + garra periscopio superior apuntando. | Chirp óptico de cámara + tono curioso. |
| `[MOOD:EXCITED]` | Alas de 4 dedos desplegadas al máximo, ojos enormes y boca muy abierta. | Tono agudo, rápido y enérgico. |
| `[MOOD:GLITCH]` | Inclinación severa (`-21°`), aberración cromática magenta/cyan, ojos asimétricos y ojeras digitales. | Tono inestable / interferencia. |
| `[MOOD:CROWN]` | El visor se transforma en el icono de corona de 3 picos afilados. | Tono desafiante. |
| `[MOOD:BORED]` | Párpados pesados cortando los ojos por la mitad y boca en zig-zag apático. | Tono lento y desganado. |

### Controles ocultos del Maestro (Clic Derecho sobre Capri o Icono de Bandeja):
* **Mostrar / Ocultar barra para ordenarle** (también con clic izquierdo sobre Capri).
* **Inmovilizar en este rincón / Desbloquear movimiento en pantalla**.
* **Ordenarle silencio (Mudo) / Permitirle hablar de nuevo**.
* **Cambiar a Voz Sintética (Solo Glitch) / Cambiar a Voz Hablada Cyberpunk (TTS)**.
* **Quitarle la GPU (Modo 0 VRAM / Juego) / Devolverle la GPU**.
* **Núcleo Neural / API Keys...** (selector entre `qwen35-9b`, `qwen3-14b`, `gemma4-26b-a4b` y claves de OpenAI, OpenRouter, Gemini o Groq).
* **Apagar a Capri y liberar VRAM**.
