# C11–C20 · Integración audiovisual CPU y revisión privada

Este puente conecta las referencias matemáticas a la síntesis DSP, selección de tomas WAV y renderizador cinematográfico existente. No sustituye Qwen3-TTS ni entrena música/voz neuronal. No publica automáticamente. Los costos son proxies editoriales; no se afirma ventaja perceptual, física cuántica o comercial.

## Ejecutar
Instalar el repositorio y FFmpeg/FFprobe. Usar un proyecto canónico qaf_cinema_project_v1 con narración autorizada, fuentes y activos registrados mediante hashes. Duración 3–120 segundos. Crear un JSON de especificación privado:

```json
{
  "schema": "qaf_communication_media_v1",
  "project_sha256": "<sha256 exacto de project.json>",
  "voice_candidates": [],
  "graphs": []
}
```

```bash
python -m qaf_video.bif_engine communication-preview /ruta/privada/project.json \
  --spec /ruta/privada/communication.json \
  --out /ruta/privada/revision --preset coastal_pulse --profile proxy
```

El destino debe ser nuevo y externo a cualquier worktree Git. El proyecto original y sus archivos permanecen intactos. Se generan project.json de revisión, preview.mp4, communication-report.json, partitura/plan, stems, mezcla normalizada e informes. Las aprobaciones humanas se invalidan para la copia. El gate C20 se abstiene de autorizar publicación.

## Contratos opcionales
- voice_candidates: lista de tomas WAV completas, ya registradas como activos. Cada registro requiere asset, sha256, subtitles (texto idéntico al original, tiempos alineados a esa toma), metrics=[WER normalizado, pérdida prosódica, pérdida de identidad], reviewed=true, text_verified=true, reviewer y consent_record. Son declaraciones de revisión externa, no prueba legal ni ASR ejecutado aquí. Se selecciona una toma completa para evitar uniones artificiales; sin candidatos se retiene la voz original. C15 mide RMS y F0 aproximado por autocorrelación, conserva huecos y produce guía suavizada; no cambia la frecuencia de la voz.
- graphs: lista de objetos shot_index, data_asset, epsilon (error máximo en unidades de y, por defecto 0), visual_budget, optional_nodes. Cada plano debe ser headline dedicado, título idéntico al gráfico, body vacío o idéntico a scope, eyebrow vacío, y todos sus claim_ids deben referenciar el mismo evidence_asset. El JSON registrado de datos tiene exactamente x, y, x_label (con unidades), y_label (con unidades), source, title, scope, mandatory (índices). Solo series continuas; no admite bandas o datos categóricos. Preserva extremos, muestras obligatorias y datos completos. Los elementos obligatorios son título, ejes, fuente, alcance y serie; opcionales grid/minmax. El texto debe caber sin truncar; se muestra el estatus de evidencia. El perfil de render se fija al generar el activo.

## Integración y límites
C11 planifica energía y densidad conjuntamente sobre secciones de música; C12 elige voicings; C13 usa catálogo simbólico original y PCA (no memoria MPS entrenada); C14 ajusta niveles y se aplica al DSP y a la mezcla C11. C15/C16 procesan voz real suministrada y seleccionan tomas autorizadas, sin generación automática ni adaptación prosódica neuronal. C17/C18/C19 seleccionan componentes de gráficos, generan activo de serie con cota numérica y verifican tipografía; sin gráficos declarados se usa tipografía adaptativa existente. C20 ejecuta una ruta única hasta MP4 con auditoría y abstención de aprobación. No todos los módulos están activos cuando sus entradas opcionales no existen.
La ruta no implementa la futura comparación BIF–TDVP–RDM–QUBO de costos aprendidos descrita en C20. Se utiliza DP clásica donde es exacta. Todavía hacen falta corpus autorizados, pruebas humanas ciegas, entrenamiento neuronal y benchmarking A/B/C/D/E de costo igual.

## Pruebas
```bash
python -m unittest discover -s tests -p 'test_communication_media.py' -v
```
Verifica cambios de PCM, F0 sintético con huecos, selección de toma, preservación de datos, gráfica con pico, render H264/AAC, protección del original y abstención. Los datos del fixture son tonos y señal sintéticos, no voces humanas ni resultados científicos de producto.
