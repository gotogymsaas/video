# C17 — Dirección de atención y carga cognitiva visual

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Trasladar la inteligencia de observación BIF a la comunicación visual: mostrar el conjunto de conceptos que el espectador necesita para interpretar una escena, manteniendo obligatoriamente información que cambia el significado, como unidades, incertidumbre, fuente y limitaciones.

## Modelo e hipótesis
Sea G=(V,E) un grafo de elementos informativos, con relaciones de prerrequisito. Cada nodo i tiene utilidad u_i, costo temporal c_i y costo visual v_i. Elegir S:
$$\max_S\sum_{i\in S}u_i-\lambda\sum_{i\in S}v_i,$$
sujeto a sum c_i<=B, M subseteq S (elementos obligatorios) y cierre de prerrequisitos. La utilidad se estima a partir de objetivos editoriales o experimentos, no de un supuesto modelo universal de atención. En grafos pequeños se resuelve enumeración exacta; en grandes, MILP o DP sobre separadores. No confundir presupuesto visual con memoria humana medida. La propuesta H1 es mejor comprensión por unidad de tiempo sin aumentar interpretaciones erróneas.

## Implementación
Crear un plan por escena con elementos, evidencia, dependencias, tiempo y orden. select_visual encuentra un subconjunto factible óptimo en el proxy aditivo hasta 18 elementos. El renderer solo debe ocultar adornos opcionales; las advertencias, fuentes y ejes necesarios se mantienen. Conectar con context_graph y diary de cinema.py después de validar el plan; el prototipo no cambia esas pantallas todavía. No asumir que el seguimiento de mirada equivale a comprensión.

## Código Python
~~~python
from qaf_video.communication_research import select_visual
nodes=[dict(id="fuente",utility=0,cost=1,requires=[]),
       dict(id="dato",utility=4,cost=2,requires=["fuente"]),
       dict(id="adorno",utility=.1,cost=2,requires=[])]
print(select_visual(nodes,3,mandatory=["fuente","dato"]))
~~~

## Validación
Diseño aleatorio contrabalanceado de presentaciones breves: completa, diseño experto, selección clásica y selección QAF. Igual información indispensable y duración. Medir respuestas correctas, tiempo de respuesta, recuerdo diferido y carga percibida; eye tracking voluntario es secundario. Graficar comprensión vs número de elementos, tiempo y distribución de errores. Controles: objetivos múltiples, gráficos engañosos y prerequisitos faltantes; abstenerse si presupuesto insuficiente. No inferir una mejora cognitiva de contar menos tarjetas.

## Referencias
BIF-02, BIF-04 y BIF-08; C02, C11; renderer cinema.py.

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
