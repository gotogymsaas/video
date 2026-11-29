# C18 — Gráficos científicos adaptativos con preservación de evidencia

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Construir gráficos y secuencias de revelado que adapten resolución al dispositivo sin ocultar resultados desfavorables, discontinuidades, intervalos ni extremos relevantes. Separar gráficos cuantitativos de ilustraciones conceptuales.

## Formulación
Para una serie ordenada y_i=f(t_i), elegir segmentos entre muestras reales, con extremos y puntos obligatorios. En cada intervalo [i,j] la interpolación lineal da
$$e(i,j)=\max_{i<k<j}|y_k-[(1-\alpha_k)y_i+\alpha_k y_j]|,\quad \alpha_k=(t_k-t_i)/(t_j-t_i).$$
Subdividir cuando e supera epsilon, preservando puntos marcados y extremos locales. La cota garantiza error en las muestras originales respecto a esta interpolación, no entre muestras ni incertidumbre experimental. Para ejes logarítmicos validar en el espacio mostrado y declarar transformación. Las bandas de confianza no se interpolan como si fueran datos; mantener sus extremos y trazabilidad por separado. No aplicar a gráficos categóricos ni discontinuidades no marcadas.

## Implementación
simplify_series implementa subdivisión adaptativa con cota verificada en las muestras; devuelve índices originales y error máximo. Conservar datos completos en CSV y un manifiesto con hash, unidades, escala, tolerancia y puntos retenidos. Para render de presentaciones, generar gráfico vectorial o raster desde datos y superponerlo como asset con procedencia. No generar números a partir de una imagen ni reemplazar valores originales. Las animaciones deben fijar ejes, unidades, escala y leyenda antes de revelar.

## Código Python
~~~python
import numpy as np
from qaf_video.communication_research import simplify_series
t=np.linspace(0,10,201); y=np.sin(t)
r=simplify_series(t,y,.03,mandatory=[100])
print(len(r["indices"]),r["max_sample_error"])
# Graficar t,y completos y t[r["indices"]],y[r["indices"]] con mismos ejes.
~~~

## Validación
Series sintéticas suaves, escalones, picos, ruido y datos científicos reales autorizados. Comparar uniforme, min/max por píxel, Ramer–Douglas–Peucker en espacio visual y política BIF con mismos puntos obligatorios. Medir error máximo, retención de extremos y anomalías, costo de dibujo y comprensión. Figuras: curva original/reducida, error vs número de puntos, fallos con señal ruidosa. Test adversarial: pico único y cambio de signo. Si la reducción no ahorra, mostrar completo. Toda cifra de un gráfico científico debe poder rastrearse al conjunto original.

## Referencias
BIF-03 y BIF-07; C17; C11. El algoritmo de simplificación es clásico; no se reclama novedad en interpolación adaptativa.

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
