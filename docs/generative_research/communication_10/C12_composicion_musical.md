# C12 — Composición musical relacional y decisiones armónicas

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Ampliar el sintetizador DSP existente desde presets fijos hacia una partitura simbólica que seleccione acordes y motivos según contexto, registro, conducción de voces y coherencia. La generación de sonido permanece en DSP o en un futuro sintetizador licenciado.

## Hipótesis
El contexto relacional puede mejorar la continuidad de la composición y su adecuación a la narración frente a selección independiente. La DP clásica con iguales costos es referencia exacta; una mejora de conducción de voces no implica música artísticamente superior.

## Modelo
Sea V_t una lista de voicings MIDI factibles ordenados por voz. Para v,w en R^d,
$$J(v,w)=\alpha\|v-w\|_1+\beta\sum_i\max(0,|v_i-w_i|-s)^2.$$
Un costo unario d_t(v) mide distancia a armonía o registro deseados, especificados por un compositor. Minimizar sum d_t(v_t)+sum J(v_t,v_{t+1}). Restringir cruces, rango de instrumento y acordes permitidos. QUBO one-hot alternativo: x_{ti} indica voicing, penalizar (sum_i x_{ti}-1)^2 con peso mayor que el máximo beneficio de violar restricciones. Para cadenas pequeñas no reemplazar DP por enumeración cuántica. Para polifonía con dependencias largas medir ancho de frontera y expandir cuando sea necesario.

## Implementación
Crear salida partitura JSON con notas MIDI, onset, duración y velocity. El prototipo voice_leading resuelve una cadena de voicings y devuelve notas y costo; no genera audio por sí solo. Siguiente puente: music_research/synthesis.py debe aceptar secuencias versionadas y producir stems, manteniendo fades, hash, clipping y derechos. No introducir melodías de terceros en GitHub.

## Código Python
~~~python
from qaf_video.communication_research import voice_leading
v=[[[48,60,64],[48,64,67]],
   [[50,62,65],[53,65,69]],
   [[48,60,64],[48,64,67]]]
r=voice_leading(v,[[0,.2],[.1,0],[0,.2]],max_leap=7)
print(r["voicings"])
~~~

## Validación
Generar partituras originales de 8–32 compases, mismo tempo y timbres. Comparadores: selección independiente, reglas tonales, DP clásica y QAF con observables equivalentes; incluir música intencionalmente disonante. Medir saltos, cruces de voces, diversidad de motivos, duración, costo; escuchar a ciegas con músicos y oyentes. Gráficas: matriz de transición, distribución de saltos, diversidad vs preferencia. No seleccionar el modelo por minimizar saltos únicamente: una melodía monótona puede lograr costo cero. Preregistrar preferencia musical como métrica humana.

## Referencias
C08; BIF-10 separadores QUBO; [síntesis DSP](../../../qaf_video/music_research/synthesis.py), [arreglo](../../../qaf_video/music_research/arrangement.py).

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
