# C11 — Arquitectura de presentación audiovisual adaptativa

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Se propone una capa de decisión común sobre la línea temporal del proyecto canónico. C11 ya dispone de una implementación opt-in, publicada en PR #13: tres cues musicales, envolvente adaptativa, auditoría vocal y tipografía medida. El objetivo de este artículo ampliado es distinguir calidad técnica de eficacia comunicativa, y conectar las restantes nueve investigaciones mediante un contrato verificable.

## Pregunta e hipótesis
¿Una política que utiliza conjuntamente las fronteras de habla, cambios de plano y carga visual mejora la comprensión a presupuesto igual? H1: reduce defectos medibles y, en prueba humana independiente, mejora la comprensión sin perjudicar preferencia musical ni naturalidad. H0: un pipeline clásico con los mismos observables obtiene calidad equivalente.

## Formulación matemática
Sea t el índice de escena, a_t=(m_t,v_t,g_t,f_t) una combinación factible de música, voz, gráficos y tipografía, y D_t las observaciones disponibles. Definir
$$J(a)=\sum_t \ell_t(a_t;D_t)+\sum_t J_{t,t+1}(a_t,a_{t+1})+\lambda\sum_t c_t(a_t).$$
La pérdida contiene términos normalizados de error de lectura, enmascaramiento acústico, alineación y continuidad. Derechos, fidelidad de datos y límites de legibilidad son restricciones duras. La frontera S se elige por reducción esperada de pérdida menos costo de adquirir observaciones. Para una cadena con costos conocidos, DP exacta es el comparador y puede ser la ruta preferida. No confundir una función de costo editorial con un Hamiltoniano físico.

## Diseño técnico
Entradas: qaf_cinema_project_v1, narración autorizada, cues, datos con procedencia y perfil de salida. Salidas: MP4 privado, informe por etapa, máscaras de información y motivos de abstención. Reusar presentation_adaptive.preview_presentation; insertar los módulos C12–C19 antes de render, manteniendo las puertas humanas. El nuevo prototipo plan_joint implementa un contrato de planificación sobre costos finitos y restricciones explícitas.

## Código Python
~~~python
import numpy as np
from qaf_video.communication_research import plan_joint
U=np.array([[.2,.6],[.3,.1],[.1,.4]])
J=np.zeros((2,2,2))
J[:,0,1]=.05; J[:,1,0]=.05
print(plan_joint(U,J,[[True,True]]*3))
~~~
Ruta ya existente de previsualización: python -m qaf_video.bif_engine presentation-preview /ruta/privada/project.json --out /ruta/privada/revision --profile proxy. No sobrescribe la fuente.

## Validación
Diseño factorial A: sistema actual, B: audio adaptativo, C: visual adaptativo, D: conjunto. Igual guion, imágenes, duración, semilla, preset y sonoridad. Resultados primarios: comprensión de preguntas predefinidas, errores de lectura y transcripción. Secundarios: preferencia, continuidad y tiempo total. Gráficas: Pareto calidad/costo, diferencias pareadas e IC por episodio y oyente. Preregistrar margen de no inferioridad y potencia. Fallo: si solo mejora el proxy o si D no supera comparadores, no atribuir ventaja al QAF.

## Evidencia y referencias
PR #13, workflow 46227373109: cinco pruebas de presentación superadas en Python 3.11 y 3.12, incluyendo MP4 sintético; 235 aprobadas y 5 omitidas de 240 por versión. No son resultados perceptuales. Antecedentes C08, C10, BIF-08 y BIF-16; [C11 inicial](../bif_iv_implementation/C11_presentacion_adaptativa.md).

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
