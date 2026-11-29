# C06 — Condicionamiento neuronal mediante QAF-BIF y LTX

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
Integrar un planificador QAF a un generador de video existente sin confundir selección matemática con síntesis neuronal. El repositorio dispone de un prototipo CinemaVAE/VideoDiT sobre cuadrados sintéticos y un adaptador de pares LTX. El vector Phi_Q de ocho dimensiones es metadato de investigación, no una entrada nativa de LTX. La propuesta utiliza inicialmente controles de pose/depth/Canny verificados y deja un adaptador neuronal aprendido como experimento separado.

## Propuesta matemática
En flow matching, z_0 es ruido y z_1=E_phi(video), con z_t=(1-t)z_0+t z_1:
$$L_{FM}=\mathbb E\|v_\theta(z_t,t,c_{text},c_{img},c_{raster},c_Q)-(z_1-z_0)\|^2.$$
La primera ruta mantiene v_theta y pesos idénticos: c_Q elige ventanas, guías, regiones y parámetros válidos; solo se entrega al backbone el raster compatible. La segunda ruta, futura, aprende c_Q=W f_BIF(X,C,T,O) como token adicional con arquitectura explícita, en cuyo caso es preciso entrenar ese adaptador y comparar contra un token clásico de igual dimensión y parámetros. No asumir que una máscara local elimina dependencias globales de atención.
$$S^*=\arg\min_S\mathbb E[L_{motion}+\alpha L_{identity}|S]+\lambda C(S),$$
sujeto a compatibilidad, permisos, presupuesto y continuidad. Los observables se calibran fuera de test; el control no garantiza que el generador los respete.

## Arquitectura
Agregar bif_engine/conditioning.py, llamado después de vision_evidence y antes de qaf_cinema_ltx_control_adapter.py. Entrada: metadatos verificados de target/reference, observables por ventana, presupuesto, modelo exacto y permiso. Salida: plan de controles y evidencia, con hashes, costo, abstención y semilla; exportador conserva campos oficiales video, reference_video y caption del adaptador existente. Si se requiere una nueva guía, regenerarla por el pipeline aprobado y verificar de nuevo hash, geometría, FPS, número de frames y actividad. No lanzar entrenamiento automáticamente.

## Código Python sugerido
~~~python
def select_control(candidates, budget, max_risk):
    feasible = [c for c in candidates
                if c["rights_ok"] and c["verified_pair"]
                and c["cost"] <= budget and c["risk"] <= max_risk
                and c["kind"] in {"pose","depth","canny"}]
    if not feasible:
        return {"status":"abstain","reason":"no verified control"}
    c = min(feasible, key=lambda x:(x["predicted_loss"]+
                                    x["cost_weight"]*x["cost"], x["id"]))
    return {"status":"planned","control_id":c["id"],
            "reference_sha256":c["reference_sha256"],
            "expected_loss":c["predicted_loss"]}
~~~
Los indicadores son entradas auditadas, no un verificador de permisos. No usar el score para escoger por resultado test.

## Validación
A: LTX base; B: adaptación visual LoRA; C: B + control clásico; D: B + mismo conjunto de controles y presupuesto con selección QAF. Para aislar planificación comparar C/D con pesos y escenas idénticos, semillas emparejadas, mismos pasos de inferencia y recursos. Para token aprendido añadir E: token clásico con igual capacidad y F: token QAF. Evaluar MPJPE cuando exista referencia calibrada, alineación temporal, identidad, preferencia ciega, fallos críticos y GPU-horas totales (incluyendo extracción). Figuras: C/D diferencias pareadas, costo/calidad Pareto, métricas por tipo de control. Criterio propuesto: intervalo de confianza del delta de utilidad por clip independiente positivo y costo igual o menor, sin más fallos críticos. Si el efecto no supera C o E, usar clásico. Ningún resultado se declara hasta ejecutar.

## Referencias específicas
BIF IV, BIF-03/08; [Cinema Neural Foundation](../CINEMA_NEURAL_FOUNDATION.md), [protocolo A/B/C/D](../QAF_CINEMA_RIGHTS_SPLITS_AND_MATCHED_EXPERIMENTS.md); Lipman et al., Flow Matching (ICLR 2023), citado en el programa foundation_24.

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
