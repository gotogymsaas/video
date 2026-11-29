# C13 — Identidad sonora y memoria tensorial de motivos

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Conservar una firma musical original de GoToGym mediante una representación compacta de relaciones temporales y espectrales, separando identidad de marca de imitación de una canción o artista.

## Modelo e hipótesis
Para una matriz X de descriptores por ventana (intervalos, ritmo, energía, timbre calibrado), centrar en media de entrenamiento y descomponer X=U Sigma V^T. Seleccionar r mínimo tal que
$$\sum_{j>r}\sigma_j^2/\sum_j\sigma_j^2\le\delta.$$
Esta es una garantía de reconstrucción Frobenius en entrenamiento, no de identidad perceptual. Para futuros tensores tiempo x instrumento x atributo, comparar TT-SVD/MPS con PCA y autoencoder del mismo presupuesto; el rango de enlace debe medirse, no presuponerse. Representar motivo transposición-invariante por diferencias de notas y duraciones normalizadas; conservar por separado tonalidad y tempo. H1: menor memoria con reconocimiento no inferior.

## Implementación
El prototipo motif_signature devuelve intervalos, ritmos relativos y patrón de acentos si están disponibles; motif_memory usa PCA train-only y permite proyectar descriptores de test. Conectar a music_research/preference.py como metadatos de activos aprobados, no como prueba de derechos o reconocimiento de artistas. Guardar versión, split, normalización, orden de columnas y tolerancia. Nunca aprender desde test. Los pesos futuros o muestras requieren licencias.

## Código Python
~~~python
import numpy as np
from qaf_video.communication_research import motif_signature,motif_memory
print(motif_signature([60,64,67,64],[.5,.5,1,.5]))
rng=np.random.default_rng(22)
X=rng.normal(size=(50,2))@rng.normal(size=(2,8))
m=motif_memory(X,.01)
print(m["rank"],m["discarded_fraction"])
~~~

## Validación
Dataset original por compositor/sesión y motivo conectado; test transpuesto, tempo alterado y timbres nuevos. Comparar huella clásica, PCA, TT-SVD y memoria relacional con mismos inputs. Medir recall de motivo, falsos positivos entre motivos distintos, memoria real incluyendo base y latentes, tiempo y reconocimiento ciego de marca. Graficar rango/error, ROC y costo vs identificación. Control negativo: dos canciones con intervalos y ritmo iguales pero timbre distinto; no afirmar identificación inequívoca.

## Referencias
BIF-05, BIF-07, BIF-09; C05; [preferencia musical](../../../qaf_video/music_research/preference.py).

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
