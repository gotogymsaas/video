# C08 — Director QAF: cámara, render y sincronía audiovisual

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
El estudio actual tiene cámara minimum jerk, SLERP, planificador de dos alternativas por plano, un path tracer CPU acotado, asesor de muestras y mezcla medida. Integrar decisiones de cámara, iluminación, ritmo y voz mediante objetivos explícitos y restricciones duras; aprovechar métodos clásicos exactos cuando el grafo es pequeño.

## Modelo matemático
Para cada plano t, elegir alternativa a en A_t (encuadre, cámara, presupuesto de render, cue musical), con variables binarias x_ta:
$$E(x)=\sum_{t,a}c_{ta}x_{ta}+\sum_{t,a,b}J_{ta,t+1,b}x_{ta}x_{t+1,b}+\lambda\sum_t(\sum_a x_{ta}-1)^2.$$
Costos incluyen legibilidad, continuidad y gasto estimados con datos; no asignar probabilidad cuántica a preferencias editoriales. Restricciones: duración, cobertura de cuadros, derechos, texto verificado, subtítulos legibles y mezcla no saturada. Para una cadena con alternativas M, DP exacta O(TM²) sin presupuesto; agregar dimensión de presupuesto discreto si se necesita. Un QUBO es una representación alternativa; no implica aceleración.
Para asignar muestras de iluminación, minimizar sum_i w_i sigma_i²/n_i s.a. sum_i c_i n_i<=B. Sin mínimos/máximos, n_i proporcional a sqrt(w_i sigma_i²/c_i); usar piloto independiente y comprobar costo. En render, ruido temporal y correlación de estimadores pueden invalidar esta aproximación.

## Integración
Extender planning.py con alternativas calibradas y conservar solve_choices como control. research.allocate_samples es asesor no integrado; crear controlador por tiles del path tracer que acumule medias/varianzas con muestras independientes, no modificar renderer hasta verificar. Mantener music_research/arrangement.py como DP exacta para cues; no mover voz para cuadrar música. Mezcla con audio.py conserva medición posterior a AAC y revisión humana.

## Código Python sugerido
~~~python
import numpy as np

def plan_chain(unary, pair):
    # unary[t,a], pair[t,a,b] are minimization costs
    U,J=np.asarray(unary,float),np.asarray(pair,float)
    T,M=U.shape
    if T<1 or M<1 or J.shape!=(T-1,M,M):
        raise ValueError("invalid chain")
    d=U[0].copy(); parents=[]
    for t in range(1,T):
        candidates=d[:,None]+J[t-1]
        p=np.argmin(candidates,axis=0)
        d=U[t]+candidates[p,np.arange(M)]
        parents.append(p)
    k=int(np.argmin(d))
    if not np.isfinite(d[k]):
        raise ValueError("infeasible")
    value=float(d[k]); path=[k]
    for p in reversed(parents):
        k=int(p[k]); path.append(k)
    return path[::-1],value
~~~
El código presupone factibilidad codificada en costos infinitos y acoplamientos de vecinos únicamente; agregar restricciones globales con DP ampliada o MILP.

## Validación
Mismos clips y voz en versiones: heurística actual, DP/MILP con mismos costos, BIF que selecciona variables activas y (si aporta) TDVP/RDM. Para render comparar muestreo uniforme, adaptativo estándar y asignación dirigida a cantidad de interés. Medir error de render vs referencia de muchas muestras, tiempo/RSS, sincronía, cuadros, CPS, LUFS/true peak, continuidad y preferencia ciega a igual sonoridad. Figuras: error vs samples, costo vs calidad, distribución de cue error y Pareto editorial. Criterio: 100% restricciones duras, reducción de costo con calidad no inferior o ventaja a presupuesto igual. Si DP o renderer adaptativo iguala a QAF, mantenerlo; no atribuir a QAF efectos de minimum jerk ni de FFmpeg.

## Referencias específicas
BIF-10, BIF-02; [implementación audiovisual](../../IMPLEMENTACION.md), [producción musical](../../MUSIC_PRODUCTION.md); planning.py, research.py y music_research/arrangement.py.

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
