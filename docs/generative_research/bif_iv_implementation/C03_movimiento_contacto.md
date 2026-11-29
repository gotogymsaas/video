# C03 — Movimiento humano relacional y contacto físicamente coherente

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
El movimiento deportivo requiere coherencia entre articulaciones y contactos a lo largo del tiempo. Se propone una capa de observación y corrección local que preserve la dinámica física explícita y use QAF solo si añade información respecto a controles clásicos. El motor no diagnostica lesiones ni genera movimiento fotorealista por sí mismo.

## Formulación
Estado z_t=(q_t,v_t,c_t), con q en metros (3D calibrado), v en m/s y c indicador de contacto. Si solo hay landmarks 2D, limitar la conclusión a coordenadas de imagen y no inferir fuerzas. Dinámica física de referencia:
$$M(q)\ddot q+C(q,\dot q)\dot q+g(q)=\tau+J_c^T f_c.$$
Para poses observadas y máscara m, pérdida de corrección:
$$L=\sum m\|q-y\|^2+\alpha\sum\|\Delta^3q/\Delta t^3\|^2+\beta\sum_e(\|q_i-q_j\|-\ell_e)^2+\gamma\sum_{t\in contacto}\|v_{pie,t}\|^2.$$
Normalizar cada término por unidades y escalas calibradas. El grafo de dependencias une articulaciones y ventanas temporales; expandir desde defecto hasta que validación de continuidad y contacto lo permita. La fase orientada puede construirse de vectores normalizados de segmentos (dot/wedge en un plano calibrado), no se presume coherencia cuántica física. QAF C01 podría modelar opciones discretas de corrección con interacciones entre ventanas, si se demuestra utilidad incremental.

## Implementación
Extender generative_research/m01_pose_motion.py, vision_evidence.py y scripts/qaf_cinema_pose_guide.py. Conservar joint_id, confianza, cámara, FPS, oclusión; sincronizar con raster de pose. No interpolar por defecto articulaciones ocultas como si fueran observadas. Salida: guía corregida, métricas por ventana y bandera de revisión. No modificar imagen original.

## Código Python sugerido
~~~python
import numpy as np

def motion_metrics(q, fps, edges, lengths, contact, foot):
    q = np.asarray(q, float)
    if q.ndim != 3 or len(q) < 4 or not np.isfinite(q).all():
        raise ValueError("need complete calibrated window")
    if fps <= 0:
        raise ValueError("invalid fps")
    v = np.diff(q, axis=0)*fps
    jerk = np.diff(q, n=3, axis=0)*fps**3
    i,j = np.asarray(edges, int).T
    bone = np.linalg.norm(q[:, i]-q[:, j], axis=-1)
    mask = np.asarray(contact, bool)[1:] & np.asarray(contact, bool)[:-1]
    return dict(jerk_rms=float(np.sqrt(np.mean(jerk**2))),
                bone_rmse=float(np.sqrt(np.mean((bone-lengths)**2))),
                stance_speed=float(np.mean(np.linalg.norm(v[mask,foot],axis=-1)))
                if mask.any() else None)
~~~
El ejemplo solo mide; una corrección se resolvería con scipy.optimize.least_squares o un optimizador físico con límites articulares. No suavizar impactos o cambios reales para optimizar jerk.

## Experimento
Primer piloto: movimientos autorizados con pose 3D o mocap, anotaciones independientes de contacto y holdout por actor/sesión/prenda. Inyectar pérdida de observación y ruido en train/val; test natural aparte. Comparadores: datos crudos, filtro Savitzky–Golay/Kalman, IK con restricciones, mismo optimizador global y versión BIF. Ablaciones: sin contacto, sin fase, sin contexto. Medir MPJPE en mm, error contacto, jerk frente a referencia (no mínimo absoluto), deslizamiento cm/s, tiempo y MOS de naturalidad ciega. Graficar error por articulación/tiempo, costo vs cobertura y trayectorias contacto. Éxito propuesto: mejora de MPJPE o costo con contacto no inferior y sin deterioro de velocidad real. Falsación: poses 2D ambiguas, movimientos extremos y oclusión. Abstenerse si no identificable.

## Referencias específicas
CSRA; BIF-03, BIF-04, BIF-12; [RunPhysics](../foundation_24/08A_RunPhysics.md); [informe de corpus/LTX](../QAF_CINEMA_REAL_CORPUS_AND_LTX_REPORT_2026_11_21.md).

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
