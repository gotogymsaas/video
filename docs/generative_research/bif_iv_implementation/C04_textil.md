# C04 — Dinámica textil adaptativa y fronteras de deformación

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
Para representación de prendas deportivas y sastrería digital se propone simulación local de alta resolución alrededor de contacto, pliegues y tensión. QAF-BIF dirige el refinamiento; el simulador físico sigue siendo la autoridad de deformación. No inferir ajuste real de una persona a partir de una sola imagen.

## Formulación
Malla G=(V,E), posiciones x, masas M, fuerzas elásticas, flexión, gravedad, contacto y amortiguamiento:
$$M\ddot x=-\nabla U(x)+f_{ext}-D\dot x+J_c^T\lambda.$$
Un paso implícito linealizado con Hessiana regularizada A SPD y RHS b satisface A delta=b. Partición interior I y frontera B:
$$S=A_{BB}-A_{BI}A_{II}^{-1}A_{IB},\quad \hat b=b_B-A_{BI}A_{II}^{-1}b_I.$$
Resolver S delta_B=hat b y recuperar delta_I. Es álgebra clásica exacta para la linealización; el Schur puede ser denso. Para malla no lineal recalcular contactos/Hessiana al iterar. Si residual r=b-A delta y lambda_min(A)>=m>0, ||error||<=||r||/m. No aplicar esa cota a A indefinida o error total físico. Seleccionar región por residual, contacto y cantidad de interés (costura, silueta).

## Implementación
Crear módulo bif_engine/cloth.py acoplado a generative_research/hybrid_motion.py y adaptador Blender. Usar material medido: rigidez, densidad, anisotropía, unidades y condiciones de contacto. Separar malla real, render y material estimado. Exportar trayectoria o cache de vértices y diagnóstico a render; no prometer simulación de MXenes o grafeno sin medición.

## Código Python sugerido
~~~python
import numpy as np
from scipy.linalg import solve

def boundary_step(A, b, interior, boundary):
    A = np.asarray(A, float)
    b = np.asarray(b, float)
    I,B = np.asarray(interior),np.asarray(boundary)
    if sorted(np.r_[I,B].tolist()) != list(range(len(b))):
        raise ValueError("invalid partition")
    if not np.allclose(A,A.T):
        raise ValueError("non-symmetric tangent")
    np.linalg.cholesky(A)  # fixture only; sparse solver in production
    Aii = A[np.ix_(I,I)]
    Aib = A[np.ix_(I,B)]
    X = solve(Aii,Aib,assume_a="pos")
    y = solve(Aii,b[I],assume_a="pos")
    S = A[np.ix_(B,B)]-Aib.T@X
    db = solve(S,b[B]-Aib.T@y,assume_a="pos")
    d = np.zeros_like(b); d[B]=db; d[I]=y-X@db
    return d, float(np.linalg.norm(A@d-b))
~~~
Ejemplo denso para verificar identidad; producción requiere factor disperso, partición, contacto y medición de costo del Schur.

## Validación
Mallas sintéticas con deformación conocida y luego prendas autorizadas en video multicámara/medidas de laboratorio. Comparadores: integración global dispersa, simulador adaptativo clásico, BIF por separadores. Mismos pasos, materiales y contactos. Medir error vértice, distancia silueta, strain, penetraciones, energía y latencia/memoria. Graficar costo vs área refinada, residual vs error, penetraciones por frame. Umbral propuesto: no inferioridad de error de silueta (1% de diagonal) sin más penetraciones y ahorro end-to-end >=15% en régimen localizado. Control adversarial: tensión propagada a toda la prenda; debe expandir o usar global. La calidad estética requiere evaluación adicional.

## Referencias específicas
BIF-01 composición Schur, BIF-05 geometría; [NeuralCloth](../foundation_24/08B_NeuralCloth.md), render/blender_adapter.py. Antecedente: simulación clásica de masas, resortes y elementos finitos; no se reclama invención de Schur.

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
