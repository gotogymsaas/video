# QAF Cinema · Presentación adaptativa (C08/C10)
Propuesta e implementación CPU opt-in, no entrenamiento ni mejora perceptual demostrada.

## Objetivo
Coordinar música, voz, gráficos y tipografía de un episodio canónico sin alterar afirmaciones, locución autorizada ni captura de pantalla. La frontera de observación se aplica a ventanas de energía vocal y cajas de texto; la elección usa métodos clásicos exactos o heurísticas explícitas. No se afirma ventaja física cuántica ni ventaja incremental frente a la misma información clásica.

## Música
Para tres transiciones de sección sobre una cuadrícula de beats G, minimizar por DP:
J(t)=sum_k [((t_k-target_k)/T)^2 + .015 A(t_k) + .02 min(d(t_k,cuts)/beat,3)]
con t_(k+1)-t_k>=.25 s. A es energía vocal RMS local normalizada; los pesos son ilustrativos. El preset conserva selección explícita o brief existente. Los stems DSP originales se preservan.

En cada ventana de 100 ms con voz activa, g<=min(g0, RMS(voz)*10^(-m/20)/RMS(música)). La implementación usa g0=.24 y m=14 dB como proxy, ataque anticipado y liberación suavizada; conserva la mezcla sidechain y el control de sonoridad/true peak medidos. No se interpreta RMS como inteligibilidad real. No se entrena un modelo musical.

## Voz
Informe por ventanas de silencio y velocidad de subtítulos (CPS), sin alterar voz ni subtítulos. Con --script se ofrece una toma de audición aparte usando voice_rhythm (atempo acotado, normalización). Nunca se incorpora automáticamente a la mezcla: re-ASR, hashes, pronunciación, consentimiento y audición son requeridos. No se declara haber entrenado una voz propia.

## Gráficos y tipografía
El renderer opt-in conserva texto, marca, contenido y activos. Selecciona la mayor fuente factible de una búsqueda discreta bajo ancho, máximo de líneas y mínimo de legibilidad de diseño. Comprueba cajas con contorno en todos los frames procesados; el contorno oscuro ayuda al contraste sin certificarlo. Tarjetas se revelan dentro de la duración disponible; títulos y subtítulos pueden ajustar línea y tamaño. Si no cabe, falla con diagnóstico, no recorta palabras. No es un generador de gráficos nuevos ni un estudio de comprensión.

## Ejecutar
Desde el repo instalado, con proyecto canónico qaf_cinema_project_v1 y narración WAV autorizada:
```bash
python -m qaf_video.bif_engine presentation-preview /ruta/privada/project.json \
  --out /ruta/privada/revision-adaptativa --preset coastal_pulse --profile proxy
```
El destino nuevo debe quedar fuera del árbol Git. Se copia el manifiesto y los activos registrados comprobando hashes; se genera música/mix nuevos y se renderiza preview.mp4. El original no se modifica. presentation-report.json contiene mediciones, plan y controles de entrega. project.json de revisión invalida aprobaciones de marca, imagen, accesibilidad y audio. Opcional --script genera voice-audition.wav aparte (no se usa en preview). Mantener la carpeta privada.

## Validación científica propuesta
Comparar A: pipeline actual, B: cues y ducking adaptativo, C: ajuste tipográfico y revelado, D: ambos. Mismos guion, imágenes, preset, semilla y sonoridad; usar pruebas ciegas pareadas por episodio/oyente. Métricas técnicas: error de sincronía, RMS por ventana, LUFS/dBTP pos-AAC, clipping tipográfico, CPS, tiempo; métricas humanas: transcripción, naturalidad/acento, preferencia musical, comprensión y retención. Informar fallos y efectos negativos; no confundir mejoras de proxy con calidad. Los tests sintéticos y el MP4 fixture no sustituyen estas pruebas. LTX/LoRA y corpus real siguen condicionados a derechos y cuota GPU. 
