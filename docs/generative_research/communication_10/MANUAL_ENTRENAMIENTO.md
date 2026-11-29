# QAF Cinema | Manual de entrenamiento y validación

29 de noviembre de 2026 — GoToGym Research — v1.0

## 01 / Estado y orden de ejecución

Objetivo: completar QAF Cinema y Communication Intelligence C01-C20 con evidencia real de calidad, naturalidad y eficiencia. Este manual no es una certificación de entrenamiento.

Base verificada: PR #15 fusionado, SHA 4b398cc557f13dc4443d3687e89866893284c52f. CI: 248 pruebas aprobadas, 5 omitidas, cero fallos por Python 3.11 y 3.12. La prueba MP4 usa tonos y series sintéticas.

Orden: 1) congelar datos y derechos; 2) comparación CPU de dos MP4; 3) entrenar/calibrar el controlador con datos revisados; 4) piloto neuronal de video, voz y música; 5) evaluación ciega y promoción.

Bloqueos: no hay acceso operativo a Azure ni a las grabaciones privadas desde esta sesión. La última cuota A100/H100 documentada era cero. No se ha comprobado el saldo ni el precio actual. No crear recursos antes de verificarlo.

El Mac M1 Pro y Codespace sirven para revisión, metadatos, pruebas CPU y render ligero. No son equivalentes a una GPU CUDA para los entrenadores oficiales. Mantener activos, perfiles vocales, pesos y métricas personales fuera del repositorio público.

El objetivo no es forzar TDVP donde la DP exacta resuelve el problema. La ventaja de BIF-TDVP-RDM-QUBO se medirá frente a la mejor alternativa con iguales datos, modelos y costos.

## 02 / Datos, privacidad y preflight

Inventario documentado: 106 videos; auditoría de 21/11: 96 coincidencias decodificables, 10 ausentes, 4 copias adicionales, 0 aprobados para entrenamiento. Otro registro menciona 106 reconciliados; verificar bytes actuales, no combinar conteos.

Desde el repositorio: python scripts/qaf_cinema_training_governance.py draft --inventory docs/generative_research/gym_corpus/candidate_inventory.json --media-root /private/appdesplegada-source --out /private/qaf-governance/review-106.json

Completar cada fila APPROVED/EXCLUDED por revisor humano: SHA, evidencia, actor, sesión, prenda, duplicados, consentimiento de imagen/síntesis, derechos de entrenamiento, audio/logos y ausencia de menores según el gate. No inventar registros. Los clips motion-only no son targets visuales.

Ejecutar plan del mismo script con --inventory, --review, --media-root, --seed 42, --out /private/qaf-governance/grouped-split.json y --experiments-out /private/qaf-governance/experiment-plan.json. Grupos conectados actor/sesión/prenda/duplicado; objetivo 80/10/10 por clip; congelar test.

Extraer pose, manos y profundidad con modelos aprobados; revisar oclusiones. Crear pares target/reference con FPS y frames iguales, dimensiones múltiplos de 32 y buckets 8n+1. La representación Phi_Q 8D es metadato, no entrada LTX.

python -m qaf_video.bif_engine prepare-pairs --spec /private/pairs.json --private-root /private --review /private/pair-review.json --out /private/preflight.json

Este gate comprueba registros y archivos, no validez legal. Preparar dataset oficial desde manifest.ltx_dataset solo después de verificar su correspondencia con el split congelado.

## 03 / Video y modelo neuronal

Primero smoke CPU: python -m pip install -r requirements-neural.txt; python -m qaf_video.generative_research.cinema_neural --out /private/smoke --steps 12 --device cpu. Produce checkpoint y report.json sobre cuadrados 16x16; no prueba realismo.

CinemaVAE: L = MSE + lambda_temporal L1(delta temporal) + beta KL. VideoDiT: flow matching, L = E||v_theta(z_t,t,c)-(z_1-z_0)||^2. Entrenar VAE y medir reconstrucción temporal antes de entrenar DiT; congelar encoder durante el piloto de flujo. Modelo grande propio: etapa posterior, no prioritaria.

Ruta recomendada de menor costo: LTX 2.5, checkpoint y encoder Gemma 4 compatibles; fijar SHA del trainer, licencias, CUDA y dependencias. Documentación del proyecto: 80 GB VRAM recomendados, ruta optimizada 32 GB posible; verificar en hardware real.

Con trainer oficial: preparar latentes y embeddings siguiendo su Quick Start y dataset oficial; copiar configs/v2v_ic_lora.yaml a un YAML privado, configurar checkpoint, dataset y límites. Ejecutar uv run python scripts/train.py /private/pilot.yaml SOLO tras preflight y autorización de GPU.

Piloto propuesto: 20-50 pasos de smoke, rank 8, microbatch 1, acumulación según memoria; evaluar checkpoint y NaN/OOM. Después 100-500 pasos si hay señal de aprendizaje y presupuesto, sin prometer convergencia. Son valores iniciales, no configuraciones verificadas del trainer.

A: LTX base; B: LoRA visual; C: misma LoRA + pose clásica; D: misma LoRA y raster + planificación QAF. Mismas escenas, prompts, seeds, pasos y referencias. D requiere adaptador real de planificación; no simularlo con un vector no soportado.

## 04 / Voz y música

Voz: primero inferencia local Qwen3-TTS y ASR existentes; revisar referencia consentida, perfil, WAV y guion. Usar synthesize_local de qaf_video.voice_local y transcribe_local. Seleccionar tomas completas mediante C16; conservar texto y subtítulos realineados. No publicar voces.

Entrenamiento vocal: grabaciones originales de un locutor adulto autorizado, transcripción exacta, sesiones independientes, permisos para síntesis y ajuste. Piloto inicial con modelo 0.6B Base si licencia y memoria permiten; 1.7B solo tras comparación. Congelar test por sesión y textos.

En Qwen3-TTS/finetuning: prepare_data.py convierte JSONL con audio, text, ref_audio a audio_codes; fijar tokenizer 12Hz. sft_12hz.py admite init_model_path, output_model_path, train_jsonl, batch_size, lr, num_epochs, speaker_name. Usar rutas privadas y un smoke de una época o límite real de pasos. Verificar bf16/FlashAttention, checkpoint y ASR antes de ampliar.

Propuesta vocal: L = L_codec + lambda_p L_prosodia + lambda_d L_duracion, si el trainer permite esos términos; el SFT oficial no implementa automáticamente pérdidas QAF. Medir WER/CER, errores de marca, MOS, identidad y acento por oyentes autorizados. Comparar best-of-N clásico con C16 a igual N.

Música: mantener DSP original C12-C14 para producción de revisión. Entrenar primero un predictor de utilidad sobre motivos MIDI originales y ratings; usar validación por compositor/motivo. Luego explorar generador simbólico propio y síntesis. Corpus WAV multitrack autorizado para modelo neuronal posterior.

AudioCraft/MusicGen: código MIT pero pesos publicados CC BY-NC 4.0; no usarlos para explotación comercial sin autorización adicional. Evaluar licencias de todos los checkpoints. No se ha implementado ni entrenado un nuevo modelo musical neuronal.

## 05 / Comunicación, benchmark y promoción

Comparación CPU disponible en la rama de entrenamiento: python -m qaf_video.communication_benchmark /private/project.json --spec /private/communication.json --out /private/compare --preset coastal_pulse --profile proxy --seed 22.

Genera A/preview.mp4, B/preview.mp4 y comparison.json. Mismos datos, toma vocal, preset, perfil, duración, semilla y tipografía. A usa DSP clásico y gráfica con tolerancia cero; B DSP adaptativo y tolerancia declarada. No es una comparación de toda la arquitectura ni una evaluación ciega.

Para gráficos: medir preservación de extremos, error máximo en muestras, unidades, procedencia, cajas y lectura. Para voz: WER y MOS; para música: preferencia, sincronía y enmascaramiento; para video: MPJPE con referencia calibrada, contacto y continuidad. Medir tiempo, RSS/VRAM, GPU-horas y LUFS/dBTP después de AAC.

Aprendizaje del controlador: recopilar ratings ciegos por episodio/oyente, aprender costos con train, seleccionar hiperparámetros en validación. Comparar regresión regularizada, modelos de interacción clásicos, DP/MILP y BIF con iguales observables; añadir TDVP/RDM solo si se calibra el estado y aporta valor.

Diseño experimental: episodios independientes y semillas emparejadas, orden aleatorio, evaluador ciego, hipótesis y potencia preregistradas, IC por grupo y corrección de multiplicidad. Criterio: no aumentar errores críticos y mejora reproducible a presupuesto igual. Reportar abstenciones y resultados negativos.

Promoción: solo tras reproducibilidad, derechos, revisión humana, métricas fuera de muestra y rollback. C20 no aprueba publicación. Las métricas sintéticas no sustituyen evaluación artística.

## 06 / Azure, costos y entregables

En terminal autorizada: az account show; az ml workspace show -g rg-qaf-cinema-training -n aml-qaf-cinema-training; az vm list-usage --location eastus2 -o table. Verificar extensión ml, identidad, cuotas AML y VM por familia, red privada, región, disponibilidad y condiciones de patrocinio.

Antes de entrenar: aprobar por escrito SKU, precio efectivo, horas máximas, almacenamiento, egreso y costo de evaluación. Presupuesto GPU = cantidad GPU x horas x tarifa; sumar almacenamiento/CPU/red. Un aviso de presupuesto no detiene cómputo.

Usar job aislado con timeout real, límite de pasos, checkpoint periódico y parada por NaN/OOM; configurar escalado a cero y verificar deallocation/eliminación de cómputo al terminar. Si no existe hard stop comprobado, NO lanzar. No crear máquinas desde este manual.

Entregables por corrida: SHA del repo/trainer/modelo, hash del split, licencias, configuración, semillas, entorno, losses, checkpoint, muestras, métricas por unidad independiente, gráficas, costos y decisión. Mantener resultados privados; publicar solo agregados autorizados.

Fuentes del proyecto: docs/generative_research/QAF_CINEMA_RIGHTS_SPLITS_AND_MATCHED_EXPERIMENTS.md; QAF_CINEMA_REAL_CORPUS_AND_LTX_REPORT_2026_11_21.md; CINEMA_NEURAL_FOUNDATION.md; communication_10/IMPLEMENTACION_E2E.md.

Referencias externas verificadas 29/11/2026: docs.ltx.io/open-source-model/ltx-trainer/quick-start; github.com/QwenLM/Qwen3-TTS/tree/main/finetuning; github.com/facebookresearch/audiocraft (LICENSE_weights). Fijar versiones antes de ejecutar.

Estado final del manual: ruta CPU disponible, entrenamiento real y evaluación humana bloqueados por datos, pesos, cuota y presupuesto. No se ha gastado crédito Azure ni se han aprobado permisos.