# C05 — Memoria relacional de identidad, prendas y continuidad entre planos

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
Proponer un estado de continuidad auditable que preserve identidad autorizada, color, forma de prendas, cámara y accesorios sin retener todo el historial visual. Inspiración BIF-06 (marcos de referencia) y BIF-07 (predicción reducida). No usar identificación facial no consentida; emplear identificadores de activos y descriptores consentidos.

## Modelo
Cada plano k tiene estado latente z_k y observaciones y_k=H_k z_k+eta. Mantener máscara y covarianza. En una base ortonormal U_r, z≈U_r a:
$$a_{k+1}=U_r^T F_k U_r a_k+w_k,\quad y_k=H_k U_r a_k+\eta_k.$$
Comparar filtro completo y reducido, estimando Q y R en train; si se descartan modos dinámicos, incluir error de proyección y cierre. Para dos perspectivas con anclas geométricas correspondientes, resolver
$$R^*=\arg\min_{R^TR=I,\det R=1}\|AR-B\|_F^2.$$
La solución Procrustes se obtiene por SVD; no garantiza identidad bajo oclusión o cambios no rígidos. Guardar anclas de prenda/escena, no inferir atributos sensibles. Para elegir continuidad, usar grafo de planos con términos unarios y penalizaciones de salto. Acoplamientos de largo alcance deben conservarse cuando sean importantes.

## Integración
Extender generative_research/m07_identity_update.py y m08_continuity_plan.py; usar cinema_project.py para versionar activos. Contrato: asset_id, consent_scope, timestamp, camera_id, descriptor, uncertainty, source_hash, mask. Salida: estado comprimido, alertas y alternativas; jamás reemplazar persona sin autorización. Actualización de estado con evento de evidencia nuevo; invalidar revisiones de imagen cuando se modifica el activo.

## Código Python sugerido
~~~python
import numpy as np

def align_anchors(A, B):
    A,B = np.asarray(A,float),np.asarray(B,float)
    if A.shape != B.shape or A.ndim != 2:
        raise ValueError("incompatible anchors")
    ac,bc=A.mean(0),B.mean(0)
    a,b=A-ac,B-bc
    if np.linalg.matrix_rank(a)<A.shape[1]-1:
        raise ValueError("unidentifiable reference")
    u,s,vt=np.linalg.svd(a.T@b)
    sign=np.ones(len(s)); sign[-1]=np.sign(np.linalg.det(u@vt))
    R=(u*sign)@vt
    t=bc-ac@R
    return R,t,float(np.sqrt(np.mean((A@R+t-B)**2)))

def retained_rank(s, tol):
    s=np.asarray(s,float)
    energy=np.cumsum(s**2)
    if not len(s) or energy[-1]<=0 or not 0<tol<1:
        raise ValueError("invalid spectrum")
    return int(np.searchsorted(energy,(1-tol)*energy[-1])+1)
~~~
La energía retenida es un proxy de reconstrucción, no un certificado de identidad; C10 añade evaluación de salida.

## Validación
Secuencias de una prenda y actor consentidos en distintas cámaras y luces; test separado por identidad y prenda; comparación contra referencia de activos, filtro completo, PCA/Kalman reducido, memoria de embeddings y BIF. Medir error de anclas, DeltaE bajo color calibrado, tasa de cambios de accesorio, consistencia de silueta, memoria total, fallos de continuidad por plano y evaluación humana. Graficar curva rango–error–memoria, error de alineación vs ruido y mapa de continuidad. Objetivo propuesto: no inferioridad de continuidad (2 pp) con menor almacenamiento/cómputo, sin pérdida de identidad crítica. Control: anclas degeneradas, cambios de ropa intencionales, discontinuidad de escena; declarar incertidumbre y no imponer continuidad incorrecta.

## Referencias específicas
BIF-06, BIF-07; [IdentityTensorMemory y StoryStateGraph](../QAF_FOUNDATION_24_CINEMATIC_RESEARCH.md), [auditoría de continuidad](../../robustness/AUDITORIA.md).

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
