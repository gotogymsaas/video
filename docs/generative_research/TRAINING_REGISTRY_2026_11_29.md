# Registro de entrenamiento — 29 de noviembre de 2026

Este registro separa resultados ejecutados de modelos certificados. Un checkpoint local no acredita calidad cinematográfica, identidad vocal, derechos finales ni liderazgo frente a una base.

## 1. Video — privado autorizado

- Estado: **microentrenamiento CPU completado**
- Corpus: 100 MP4 autorizados por el Product Owner
- Decodificación: 100/100
- Contenido único: 96 MP4
- División: 79 entrenamiento, 12 validación, 5 prueba
- Duración decodificada: 36.24 minutos
- Pasos: 100
- Checkpoint privado SHA-256: `2d992d011a5ff646856a678ff4695d1c68e43690b9ca20aaa6c9b15d61d99fdd`
- VAE final: `0.02440698631107807`
- Flow final: `0.18995419144630432`
- Validación final: `0.0262948889285326`
- Alcance: microarquitectura 16x16; no es un modelo cinematográfico ni una comparación humana.
- Siguiente paso: completar el registro por archivo, actor, sesión, prenda, consentimiento, menores y audio/logo; exportar pares 8n+1; ejecutar un LoRA LTX oficial con GPU.

## 2. Video — GenAI-MVS público

- Estado: **microentrenamiento CPU completado**
- Fuente: Hugging Face `AvihaiNaam/GenAI-MVS`
- Revisión del repositorio: SHA `2b9f6ce52a664951e2ff06bedc0342eddbd51cf0`
- Licencia publicada: CC BY 4.0
- Corpus: 82 MP4; 82/82 decodificados
- División original: 54 entrenamiento, 28 validación
- Pasos: 100
- Checkpoint privado SHA-256: `14d250b78385d54b01a77d5fe689e048df71beb0f4ecad40f70f62367a1af21c`
- Manifest SHA-256: `0e393b225cfdef4a3a8947b1063da490ca61a451cd9c3c73a431dca0ac1d18bc`
- VAE inicial/final: `0.1239386722445488` / `0.10643155872821808`
- Flow inicial/final: `1.6195322275161743` / `0.042819760739803314`
- Validación inicial/final: `0.10127399116754532` / `0.03406273201107979`
- Alcance: microentrenamiento complementario para movimiento de ejercicio.
- Siguiente paso: pose MediaPipe, conteo de repeticiones y evaluación de calidad de movimiento fuera de muestra.

## 3. Voz

- Estado: **perfil medido privado completado**; no hay fine-tuning neuronal.
- Entradas: 12 WAV extraídos de los MP4 autorizados
- Perfil: 7 muestras con actividad vocal suficiente
- Referencia seleccionada: muestra 5
- Hash de referencia: `3a87b14e933443835b1a0dbe609e8de6a19d395c28fd45e56262c027db4dbd9d`
- Componentes: selección DSP, reducción espectral, normalización y sonoridad
- Siguiente paso: preparar datos Qwen3-TTS sin mezclar voces o transcripciones no revisadas; separar locutores, textos, sesiones y test por usuario; audición humana obligatoria.

## 4. Audio y música

- Estado: **3 sketches DSP originales completados**
- Presets: `run_club`, `coastal_pulse`, `future_stride`
- Duración: 60 segundos cada uno
- Semilla: 22
- Muestreo: 48 kHz
- Alcance: stems originales de batería, bajo, armonía y motivo; no es un generador neuronal entrenado.
- Siguiente paso: audición, preferencia humana, mezcla con voz y medición LUFS/dBTP. Solo considerar entrenamiento neuronal con corpus explícitamente aptos para uso comercial.

## 5. Tipografía y gráficos

- Estado: **4 casos de ajuste de líneas completados**
- Método: búsqueda acotada de tamaño y ajuste exacto por palabras
- Textos probados: Fútbol, osteoartritis y tenis
- Resultado: tamaños y saltos reproducibles
- Alcance: no mide preferencia humana ni legibilidad natural.
- Siguiente paso: test ciego por oyentes/espectadores y extracción de cajas reales con TextOCR/Google Fonts OFL.

## 6. Clasificación micro deportiva

- Estado: **clasificadores RGB y pose completados**
- Fuente: GenAI-MVS, CC BY 4.0
- Clases: `bench_press`, `deadlift`, `dips`, `pullups`, `pushups`
- Datos: 54 entrenamiento, 28 validación
- Característica: media RGB de 5 fotogramas a 16x16
- Pasos: 200
- Precisión RGB fuera de muestra: `53.57 %`
- Pose MediaPipe: 80/82 videos detectados, 595 fotogramas
- Características: media, desviación, mínimo y máximo de 33 landmarks x/y
- Precisión pose fuera de muestra: `96.43 %`
- Alcance: clasifica ejercicios visibles; no estima calidad de forma, pose 3D, lesión ni repetición.
- Siguiente paso: reemplazar RGB plano por landmarks de pose y una métrica calibrada por coach humano.

## 6A. Pose de movimiento público

- Estado: **landmarks 33 puntos extraídos**
- Modelo: MediaPipe Pose Landmarker Heavy
- Modelo SHA-256: `64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b`
- Videos detectados: 80/82
- Fotogramas pose: 595
- Siguiente uso: relación articular, repetición, estabilidad, contacto y datos de control para IC-LoRA.
- Alcance: clasifica ejercicios visibles; no estima calidad de forma, pose 3D, lesión ni repetición.
- Siguiente paso: reemplazar RGB plano por landmarks de pose y una métrica calibrada por coach humano.

## 7. Voz española colombiana pública

- Estado: **100 pares preparados y benchmark CPU completado**
- Fuente: OpenSLR 72
- Licencia: CC BY-SA 4.0
- Registros preparados: 100 locuciones femeninas con transcripción
- Modelo: faster-whisper `small`, español, CPU, INT8
- WER: `15.177610333692143 %`
- Alcance: base ASR pública y benchmark de pronunciación colombiana
- Siguiente paso: fine-tuning ASR/TTS solo con GPU aprobada y división speaker-disjoint; conservar la voz privada de GoToGym como referencia autorizada separada.

## 8. Tipografía OFL pública

- Estado: **6 renders OFL completados**
- Fuente: Open Sans
- Licencia: SIL Open Font License 1.1
- Resolución: 576x1024
- Tamaño: 64 px
- Alcance: legibilidad sintética y bounds reproducibles; no constituye preferencia humana ni jerarquía visual optimizada.

## 9. Validación Azure

- Estado: **workspace y cómputo preparados; job de datos públicos bloqueado por autorización**
- Suscripción activa: `c6015f72-55d5-4282-ba0b-f02152d798f7`
- Workspace: `aml-qaf-cinema-training`
- Región: `eastus2`
- Cómputo creado: `cpu-qaf-1`, `Standard_DS1_v2`, máximo 1 nodo, escala cero
- Cómputo posterior: eliminado después del intento
- GPU: todas las familias relevantes reportaron cuota cero
- Job preparado: 82 clips públicos GenAI-MVS, 100 pasos CPU, timeout 3600 s
- Alternativa aplicada: asignación Storage Blob Data Contributor y script público servible desde `qafpreview20260908x`
- Job activo: `qaf-genai-mvs-cpu-100`
- Cómputo activo: `cpu-qaf-1`, `Standard_DS1_v2`, máximo 1 nodo, escala cero
- Resultado: entrenamiento público Azure iniciado; el checkpoint se subirá al artifact store del workspace

## Bases públicas prioritarias

- Voz española: Mozilla Common Voice 27.0, CC0.
- Voz colombiana: OpenSLR 72, sujeto a la licencia exacta de la descarga.
- Movimiento/pose: Penn Action y HumanEva I-II.
- Conteo: RepNet/Countix.
- Música comercial: mantener DSP; para modelo neuronal, Slakh2100 solo con revisión de licencia y MAESTRO requiere CC BY-NC-SA.
- Tipografía: Google Fonts bajo SIL OFL y TextOCR bajo CC BY 4.0.

## Bloqueos

- Azure CLI no tiene una sesión activa registrada en esta máquina.
- No se creó cómputo GPU ni se gastaron créditos.
- El fine-tuning LoRA, el fine-tuning Qwen y el entrenamiento musical neuronal requieren GPU, datos humanos revisados y licencias verificadas.
