# C16 — Voz contextual, identidad regional y control de síntesis

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Proponer una capa que selecciona candidatos de síntesis de voz autorizada según la intención de cada frase, conservando pronunciación, identidad vocal y acento colombiano solicitados por el director. Qwen3-TTS sigue siendo el generador; QAF no sintetiza por sí mismo. La identidad y el acento requieren evaluación auditiva consentida, no se deducen de la nacionalidad ni de rasgos biométricos.

## Hipótesis y modelo
Un selector contextual puede reducir errores y repeticiones frente a una toma única a igual presupuesto de generación. Sea a_i una toma de la frase i, con WER/CER medido contra texto exacto, desviación de duración d_i, puntuación de prosodia p_i y distancia a referencia autorizada r_i. Definir
$$L_i(a)=w_e e_i+w_d d_i+w_p p_i+w_r r_i,$$
con términos calibrados en validación, y
$$J=\sum_i L_i(a_i)+\lambda\sum_i\|f(a_i)-f(a_{i+1})\|_2^2.$$
Las características f representan continuidad de energía, velocidad y tono en límites compatibles, no una métrica infalible de identidad. Excluir tomas sin consentimiento, con texto incorrecto grave o derechos no revisados. Si no hay candidatas válidas, abstenerse. La selección exacta por cadena es control fuerte; para dependencia de largo alcance incorporar restricciones explícitas. No optimizar contra evaluadores del test.

## Arquitectura e implementación
Usar voice_local para generar candidatos de frases únicamente con referencia y modelo local autorizados; voice_lab para medir rasgos y ASR para verificar términos de marca. voice_candidates recibe métricas normalizadas, máscara de elegibilidad y características de continuidad; entrega IDs, no audio ni aprobaciones. El paso posterior concatena o vuelve a sintetizar con contexto, audición, re-ASR y realineación. El C11 conserva la voz original; las nuevas tomas son archivos privados independientes.

## Código Python
~~~python
import numpy as np
from qaf_video.communication_research import voice_candidates
metrics=np.array([[[.1,.2,.1],[.3,.1,.2]],
                  [[.2,.1,.2],[.1,.2,.1]]])
features=np.array([[[.4,.5],[.8,.4]],[[.45,.55],[.75,.4]]])
print(voice_candidates(metrics,features,[[True,False],[True,True]],[2,1,1]))
~~~

## Validación
Textos de prueba no usados en calibración, referencias autorizadas, sesiones separadas. Comparar Qwen3-TTS toma única, best-of-N por WER, selector clásico relacional y QAF a igual N, semillas y costo. Métricas: WER/CER, errores en vocabulario técnico, naturalidad MOS, consistencia de identidad y adecuación regional por oyentes familiarizados, tiempo y costo. Graficar Pareto de calidad y número de tomas, errores por palabra, preferencia pareada. Control: cambio de intención legítimo y palabras nuevas; no imponer prosodia uniforme. No publicar voces ni embeddings personales.

## Referencias
C15, C11; voice_local.py, voice_lab.py, BIF-08 y BIF-12. El uso de selección contextual no constituye entrenamiento de una nueva voz.

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
