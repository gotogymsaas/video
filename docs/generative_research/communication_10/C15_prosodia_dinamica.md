# C15 — Modelado dinámico de prosodia y ritmo de narración

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Investigar la dinámica de la locución autorizada con observables medibles: F0 en regiones sonoras, intensidad, duración de sílabas o frases y pausas anotadas. No inferir salud, género o emoción del hablante; las etiquetas expresivas son instrucciones editoriales.

## Matemática
Sea y_t=(log F0_t, log RMS_t, duración_t) con máscara de disponibilidad M_t. Una estimación regularizada local resuelve
$$\min_z\sum_t M_t\|z_t-y_t\|^2+\lambda\|D_2 z\|^2.$$
No asignar F0 a segmentos no sonoros; separar componentes por tramos continuos y no suavizar cruces de pausas. Para duraciones, elegir factores de tempo r_i en [0.9,1.08] que minimicen error de ritmo y cambios entre frases, con presupuesto de tiempo total. Cambiar duración requiere realinear subtítulos y revisar prosodia. TDVP se propone solo para representar estados relacionales latentes aprendidos y comparados contra HMM/Kalman, no para reemplazar directamente TTS.

## Implementación
El prototipo smooth_prosody ajusta trayectorias observadas por segmentos contiguos con máscara y preserva puntos ausentes. Entrada: rasgos extraídos por modelo o medición autorizada con tiempo y confianza. El resultado es guía para un futuro adaptador TTS, no audio generado. Actualmente voice_rhythm.natural_voice produce una audición aparte, nunca auto-adjunta. Conservar el archivo original.

## Código Python
~~~python
import numpy as np
from qaf_video.communication_research import smooth_prosody
f0=np.array([120.,124.,121.,np.nan,130.,145.,133.])
z=smooth_prosody(f0,np.isfinite(f0),strength=2.)
print(z)
~~~

## Validación
Locuciones autorizadas con anotación de frase, pausa y énfasis; separar sesiones y textos. Comparar voz original, ajuste global de tempo, Savitzky-Golay, suavizado por tramos, y adaptación TTS con mismo modelo. Métricas: WER/CER, error F0 solo donde sonoro, duración, ritmo, naturalidad MOS y preservación de significado. Figuras: curvas F0/energía con huecos, error de duración, preferencia pareada. Control: énfasis deliberado y palabras técnicas; si se pierde énfasis no aplicar. No usar una mejora de suavidad como prueba de naturalidad.

## Referencias
C11; [voz rítmica](../../../qaf_video/voice_rhythm.py), [laboratorio de voz](../../../qaf_video/voice_lab.py); BIF-07, BIF-13.

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
