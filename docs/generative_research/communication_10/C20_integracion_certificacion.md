# C20 — Integración y certificación multimodal QAF Communication Intelligence

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Integrar los contratos C11–C19 en una arquitectura que evalúe qué información observar, qué alternativas son factibles y qué resultado puede justificar. Separar certificados matemáticos del modelo, controles técnicos de medios y evaluación humana. La integración completa en producción y la superioridad perceptual son objetivos de investigación.

## Matemática
Para decisiones factibles a y utilidad U, si |U(a)-U_hat(a)|<=epsilon de manera uniforme, el regret del maximizador estimado es <=2 epsilon. Si los intervalos [l_a,u_a] son válidos simultáneamente, certificar una decisión solo cuando l_a>max_{b!=a}u_b. Si las cotas son proxies no calibrados, no certificar. Con costos audiovisuales conocidos, usar DP exacta o MILP antes de TDVP. Para estudiar BIF–TDVP–RDM–QUBO, codificar una cadena de alternativas binarias mediante H estático y observables de C01, calibrados con train; comparar con el mismo costo relacional clásico. El prototipo no atribuye preferencia musical ni comprensión a fases cuánticas arbitrarias.
Objetivo multiobjetivo:
$$\min_a (L_{comprension},L_{voz},L_{musica},L_{visual},C_{total})$$
sujeto a derechos, fidelidad, accesibilidad y límites de riesgo. Estimar una frontera Pareto, no sumar escalas incompatibles sin normalización preregistrada.

## Implementación
communication_research.review_gate usa intervalos y puertas documentales para producir un estado dentro del modelo; nunca autoriza publicación. Ejecutar demo_research para comprobar las diez rutas con datos sintéticos. El C11 preview_presentation genera MP4 real de revisión utilizando activos autorizados y validación del estudio. Para C12–C19 faltan adaptadores de síntesis/render y evaluación humana, que deben implementarse con contratos versionados antes de habilitar producción. Registrar hash de todos los insumos, semilla, modelo y versión; almacenar informes privados fuera del repositorio.

## Código Python
~~~python
from qaf_video.communication_research import review_gate,demo_research
r=review_gate([.8,.4],[.9,.6],[True,True],
              {"rights":True,"fidelity":True,"accessibility":True},
              verified_bounds=True)
print(r)
print(demo_research()["status"])
~~~
Ejecutar python -m qaf_video.communication_research --out /ruta/privada/report.json; es un laboratorio numérico CPU, no produce video ni voz por sí mismo.

## Validación integrada
A: producción actual; B: optimización clásica modular; C: optimización conjunta clásica con los mismos observables; D: QAF-BIF con observación adaptativa; E: ablación sin coherencia/TDVP cuando esa ruta esté implementada. Mantener mismos modelos, guiones, activos, semilla, costo total y evaluación ciega. Congelar test por grupos de episodios/locutores; bootstrap por unidad independiente y diseño contrabalanceado de oyentes. Métricas primarias: comprensión y naturalidad; técnicas: WER, LUFS/dBTP, CPS, clipping, preservación de datos, latencia y memoria. Gráficas: riesgo–cobertura, Pareto costo/calidad, efectos por episodio, intervalos de confianza. Incluir casos de abstención. Criterio propuesto: no más fallos críticos y ventaja incremental reproducible a presupuesto igual; si C iguala D, conservar C. No se presume ventaja cuántica física.

## Referencias
C01, C08, C10, C11–C19; BIF-IV BIF-13–16 y síntesis; PR #13 y su validación técnica.

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
