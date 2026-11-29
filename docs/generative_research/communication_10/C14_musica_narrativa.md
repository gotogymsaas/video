# C14 — Dirección musical por intención narrativa y voz

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
La música debe acompañar la intención de cada segmento, no inferir emociones privadas del espectador. Se define una política explícita con etiquetas editoriales (introducción, explicación, clímax y cierre), niveles de energía y cortes de escena.

## Matemática
Para t de la cuadrícula G de beats, actividad vocal A(t) y distancia al corte d(t), C11 minimiza tres transiciones:
$$J(\tau)=\sum_k[(\tau_k/T-r_k)^2+.015 A(\tau_k)+.02\min(d(\tau_k)/b,3)]$$
con separación mínima .25 s y r=(.22,.48,.83). Extender con un objetivo por escena u_t de energía y densidad musical, estados discretos e_t, penalización |e_t-e_{t-1}| y costo de enmascaramiento. Minimizar exactamente en cadena. La política de frontera analiza solo ventanas de habla y cortes necesarios; si hay transición musical global o cambio de compás, ampliar contexto. Mantener la voz y los cortes inmutables.
Para enmascaramiento, g_t<=min(g0,RMS_v*10^(-m/20)/RMS_m); m=14 dB es proxy inicial, no umbral universal de inteligibilidad.

## Implementación
Reusar choose_cues y bed_envelope del C11 y generar energy_plan sobre las secciones. El nuevo energy_plan devuelve estados y costos; conectar sus niveles a energy_at en synthesis.py como opción, conservando preset base y stems. Mezclar mediante audio.mix_audio y volver a medir AAC. La selección de cue no cambia los cortes de video.

## Código Python
~~~python
import numpy as np
from qaf_video.communication_research import energy_plan
print(energy_plan([.3,.8,.5],[.9,.1,.8],
                  levels=[.25,.5,.75,1.]))
from qaf_video.presentation_adaptive import choose_cues
print(choose_cues(6,120,[2,4],np.ones(96000)*.05))
~~~

## Validación
Comparar cues fijos, nearest beat, DP voz/corte, energía adaptativa y versión conjunta. Iguales partituras, mezcla a igual sonoridad y escenas. Medir desviación temporal, RMS, cambios bruscos, errores de comprensión y preferencia ciega. Gráficas: timeline voz/energía/beat, costo y preferencia por escena. Probar ausencia de voz, cortes densos y clímax con narración intensa. Si no existe voz confiable, no asumir silencio. No certificar emoción.

## Referencias
C11; [arreglo actual](../../../qaf_video/music_research/arrangement.py), [mezcla](../../../qaf_video/audio.py), BIF-08.

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
