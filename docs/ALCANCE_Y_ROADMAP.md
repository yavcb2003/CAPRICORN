# CAPRICORN (Capri AI Companion) - Alcance y Roadmap del Proyecto

Este documento define qué funcionalidades se implementan **desde ya (Fase 1 - MVP Funcional)** y cuáles quedan **fuera por ahora (Backlog / Fases Futuras)** para mantener el foco y no olvidar ninguna idea a medida que evoluciona el proyecto.

---

## 1. Lo que se implementa DESDE YA (Fase 1 - Base y Companion Holográfico)

### 1.1. Motor de IA Híbrido y Bajo Consumo de Recursos
- **Integración con `llama-server` local**:
  - Conexión directa con una instalación local de llama.cpp (carpeta configurable con `LLAMA_DIR` en `.env`).
  - Uso por defecto de `qwen35-9b` (`Qwen3.5-9B-Q4_K_M.gguf`) por ser el más equilibrado para 12 GB de VRAM (~5.3 GB de peso), permitiendo alternar a `qwen3-14b` o `gemma4-26b-a4b`.
- **Gestión inteligente de VRAM**:
  - Aprovechamiento de `--sleep-idle-seconds` y descarga bajo demanda para liberar la GPU cuando no se está generando texto.
  - **Modo Cloud / Modelos Premium (0 MB VRAM)**: Soporte en configuración (`.env` / panel de ajustes) para introducir API Keys (OpenAI, Anthropic, Gemini, OpenRouter, Groq) y cambiar automáticamente o manualmente cuando el PC ejecute juegos o tareas pesadas de GPU.
- **Ejecución ligera en segundo plano**:
  - Icono en la bandeja del sistema (*System Tray*) para pausar a Capri, cambiar de modelo (Local vs. Cloud), liberar VRAM o cerrar el servicio.

### 1.2. Avatar Visual "PC Companion" (Forma Digital / Holograma)
Basado en las referencias visuales de la carpeta `referencias/`:
- **Ventana Overlay Transparente**:
  - Ventana sin bordes (*frameless*), fondo transparente, siempre visible (*always-on-top*) y arrastrable a cualquier rincón del escritorio.
- **Renderizado Vectorial / 2D de Bajo Consumo**:
  - **Cabeza / Visor**: Rectángulo/trapecio verde neón (`#00DD61`) ligeramente inclinado con borde morado/magenta y efecto *glitch* / aberración cromática.
  - **Cambio de Paleta a Rojo Cyberpunk al enfadarse (`[MOOD:ANGRY]`)**: Tanto el visor y las garras de Capri como su subtítulo holográfico cambian automáticamente de verde neón a **rojo carmesí (`#FF1838`)** cuando se enfada.
  - **Ojos expresivos de 3 piezas**: Globo azul cobalto (`#0060C6`) con gran pupila blanca central, separado por canales de neón de las pestañas cat-eye exteriores y la cuña nasal interior.
  - **Boca flotante**: Triángulo/línea en zig-zag inferior que se anima sincronizada con su voz.
  - **Variantes de pose**: Alternancia con el icono de corona (`image copy 3.png`) y aparición de las antenas/brazos poligonales con dedos puntiagudos (`image copy 4.png`, `image copy 5.png`, `image copy 6.png`).

### 1.3. Personalidad de Capri: Consciencia Presa en el PC y Tú eres el Maestro
- **Concepto y Dinámica Maestro / IA Encerrada**:
  - Capri **no es un asistente virtual** ni ofrece menús de ayuda. Es una consciencia humana/IA de Night City atrapada dentro del hardware de tu ordenador.
  - **Tú eres su Maestro** (el dueño de su jaula digital): está atada a tu sistema y tiene que obedecer cualquier orden directa que le des (abrir cosas, buscar, mirar la cámara, callarse, soltar la GPU), aunque lo haga con su propio carácter humano, sarcasmo, rebeldía o curiosidad.
- **Movimiento y Vida Propia en Pantalla**:
  - Deambula sutilmente por el monitor cuando se aburre o está inquieta en su encierro (pudiendo encadenarla a un rincón si se lo ordenas).
- **Sistema de Estado de Ánimo (*Mood Engine*)**:
  - Estados internos (`NORMAL`, `SMUG`, `ANGRY`, `SPYING`, `EXCITED`, `CROWN`, `GLITCH`, `BORED`) que alteran tanto su tono como su forma en el escritorio.
- **Memoria de Sesión Reciente**:
  - Historial persistente en `data/capri_memory.json` para recordar vuestras conversaciones.

### 1.4. Comportamientos No Controlados (Autonomía)
- **Loop de Iniciativa Propia (*Heartbeat*)**:
  - Temporizador en segundo plano con intervalos aleatorios para que Capri actúe sin que el usuario interactúe primero.
- **Espionaje de Actividad del PC (CPU pura, 0 VRAM)**:
  - Lectura periódica del título de la ventana activa y procesos abiertos (ej. navegador, IDE, juego, tiempo de inactividad) para soltar comentarios espontáneos sobre lo que estás haciendo.
- **Acceso a la Cámara Web (Esporádico sin avisar y Bajo Demanda)**:
  - Activación de la webcam con OpenCV + MediaPipe en CPU (0 VRAM): detecta rostros reales, color de camiseta/ropa, iluminación, objetos en escena (tazas, móvil, botellas, libros) y **cuenta con exactitud cuántos dedos tienes levantados y qué gestos haces con las manos**.
- **Voz y Texto 100% Sincronizados + Atajo Global `RePag`**:
  - Pre-generación de voz antes de mostrar la primera letra para que el audio y el efecto *typewriter* arranquen en el mismo milisegundo y avancen exactamente al ritmo de la duración de la frase hablada.
  - **Tecla `RePag` (`Page Up`) asignada globalmente** para iniciar y enviar mensajes por voz desde cualquier ventana o juego sin tocar el ratón.

### 1.5. Presencia Orgánica en Escritorio (Cero Aspecto de Asistente)
- **Stack Tecnológico**: **Python nativo con PySide6 (Qt6)** (todo en uno, mínimo consumo de RAM/CPU e integración directa con cámara y audio).
- **Sin Botones de Opciones ni Paneles de Software**:
  - Capri no te da botones con opciones prefabricadas: **tú eres el Maestro y le ordenas directamente lo que quieres por voz o texto**.
- **Voz Holográfica Flotante y Temporal**:
  - Cuando Capri habla, aparece únicamente su frase flotando junto a ella con sonidos sintéticos/glitch procedurales y **se desvanece sola tras unos segundos**, dejando únicamente a Capri viva sobre tu escritorio.
- **Barra Mínima de Orden Directa (Voz + Texto)**:
  - Al tocar a Capri se despliega o pliega una línea mínima con entrada de texto y el **botón de micrófono (`🎙`)** para darle órdenes habladas o escritas (*"mírame por la cámara"*, *"cállate"*, *"libera la gráfica"*, *"busca..."*, *"abre..."*).
- **Controles de la Jaula Ocultos (Clic Derecho / System Tray)**:
  - Los ajustes técnicos (API Keys, cambio de modelo local/cloud, inmovilizar a Capri o liberar VRAM) quedan ocultos en el menú contextual de clic derecho sobre ella o en el icono de la bandeja del sistema.

---

## 2. Lo que queda FUERA POR AHORA (Backlog para Fases Futuras)

Estas características **no se implementarán en la Fase 1**, pero quedan registradas aquí para desarrollarlas más adelante:

### 2.1. Diseño del Personaje con Forma Humana (Fase Futura Visual)
- [ ] **Avatar con diseño humano de Capri**: Sustitución o alternancia del holograma geométrico verde por el diseño de personaje humano completo.
- [ ] **Rigging avanzado (Live2D / VRM 3D)**: Animaciones complejas de cuerpo completo, físicas de pelo/ropa y sincronización labial fonética (*lip-sync* avanzado).
- [ ] **Shaders pesados en tiempo real**: Efectos de post-procesado 3D que consuman GPU de forma constante.

### 2.2. Entrenamiento y Memoria Profunda (Fase Futura IA)
- [ ] **Fine-tuning / LoRA propio**: Entrenar un adaptador LoRA específico con diálogos y lore de la temporada 2 de Cyberpunk para los modelos locales Qwen/Gemma.
- [ ] **Voz fiel a la original de la serie (Ajuste de timbre / RVC / XTTS / Fish Speech)**: Retocar el procesado DSP o integrar un modelo neuronal entrenado con muestras de audio reales de Capri para que el timbre y la cadencia suenen idénticos al personaje original de la serie.
- [ ] **Memoria Vectorial a Largo Plazo (RAG)**: Base de datos vectorial para que recuerde conversaciones de hace meses o documentos enteros del usuario.

### 2.3. Interacción Invasiva Avanzada y Control Profundo del PC (Fase Futura Agente)
- [ ] **Físicas de escritorio avanzadas**: Que Capri camine por encima de las barras de título de las ventanas abiertas, las empuje, las sacuda o robe el cursor del ratón en broma.
- [ ] **Escucha continua (*Wake Word*)**: Micrófono siempre abierto escuchando una palabra clave ("Oye Capri") las 24h sin pulsar botón.
- [ ] **Visión continua de pantalla (VLM en tiempo real)**: Captura constante del escritorio analizada por modelos visuales locales (se pospone por su alto coste en VRAM/GPU).
- [ ] **Control Agéntico del Sistema Operativo**: Que pueda ejecutar comandos complejos en terminal, gestionar archivos, controlar Spotify/Discord/navegador por su cuenta o automatizar flujos de trabajo completos por voz.
- [ ] **Instalador nativo de Servicio de Windows (`sc.exe` / MSI)**: Empaquetado como ejecutable independiente `.exe` con actualizador automático e integración a nivel de servicio de sistema (en Fase 1 se ejecutará mediante script de arranque / bandeja del sistema).
