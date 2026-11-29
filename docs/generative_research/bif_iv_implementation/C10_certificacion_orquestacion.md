# C10 — Certificación de decisiones, evaluación y orquestación QAF Cinema

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
Integrar las nueve propuestas anteriores con un controlador que distinga garantía matemática interna, incertidumbre de datos y aprobación perceptual. La suite existente controla archivos, codec, duración, hashes y revisiones; la extensión no confunde esos checks con verdad científica o calidad estética.

## Matemática
Para utilidades estimadas de todas las alternativas factibles, si |U(a)-U_tilde(a)|<=epsilon, el regret del maximizador estimado es <=2 epsilon. Si el margen sobre el mejor competidor distinto es >2 epsilon, el ganador es óptimo dentro del modelo. BIF IV usa epsilon=2 L (B_cut+B_dyn) para un operador de norma acotada L. En Hamiltoniano estático de cadena y producto inicial, B_cut<=T sum_{cortes} sqrt(a_j²+b_j²); B_dyn deriva del residual Hermite en aritmética exacta. Para estados iniciales correlacionados, H dependiente del tiempo, ruido o topología distinta, derivar nuevas cotas; no reciclar fórmula. Añadir error de modelo, observación y solver solo si sus cotas son uniformes y justificadas:
$$\epsilon_{total}=\epsilon_{modelo}+\epsilon_{obs}+2L(B_{cut}+B_{dyn})+\epsilon_{redondeo}.$$
Si no existen cotas, etiquetar resultado EMPIRICO, nunca certificado. Con intervalos simultáneos [l_a,u_a], una acción se certifica si l_a>max_{b!=a}u_b. Para predicción estadística, explicitar cobertura y supuestos, no garantía determinista.
La política minimiza costo total esperado (lecturas+preparación+simulación+residual+solver+render+revisión) sujeto a cobertura y riesgo.

## Arquitectura
Crear bif_engine/controller.py y bif_engine/evidence.py; integrar con graph.py mediante nuevas operaciones permitidas explícitamente y schema versionado, no ejecución shell. Reusar caché por hashes (versionar código, backend, modelo, insumos y parámetros), invalidar revisiones al cambiar activos. Jobs: PLAN, SIMULATE, CHECK, REFINE, FALLBACK, ABSTAIN, REVIEW. El controlador jamás aprueba por sí solo derechos, identidad, evidencia editorial o calidad; --final mantiene puertas humanas. Guardar informes agregados en repo, registros privados fuera.

## Código Python sugerido
~~~python
import numpy as np

def decide(lower, upper, feasible):
    lo,hi=np.asarray(lower,float),np.asarray(upper,float)
    ids=np.flatnonzero(np.asarray(feasible,bool))
    if not len(ids):
        return {"status":"abstain","reason":"infeasible"}
    if not (np.isfinite(lo[ids]).all() and np.isfinite(hi[ids]).all()
            and np.all(lo[ids]<=hi[ids])):
        return {"status":"abstain","reason":"missing valid bounds"}
    a=int(ids[np.argmax(lo[ids])])
    other=ids[ids!=a]
    margin=float(lo[a]-np.max(hi[other])) if len(other) else None
    if margin is None or margin>0:
        return {"status":"certified_within_model","action":a,
                "margin":margin}
    return {"status":"refine_or_abstain","margin":margin}
~~~
Los intervalos requieren procedencia comprobable; usar este código con predicciones heurísticas no crea una certificación. Refinamiento limitado por presupuesto, sin bucles infinitos ni cambios de umbral después de test.

## Validación integrada
Escenario piloto: seleccionar ventanas de movimiento, conservar pose y continuidad, planear un control de generación y evaluar la salida. Comparar ruta clásica exacta/local, clásica adaptativa, QAF sin BIF, QAF-BIF sin fase y motor completo; separar generación A/B/C/D de C06. Pruebas: oráculo en casos pequeños; casos no identificables; fallo de datos; límites de memoria; cache invalidado; entradas no autorizadas; rollback. Medir tasa de certificados incorrectos contra oráculo, riesgo selectivo, cobertura, utilidad, tiempo total, GPU-horas, RSS/VRAM, tasa de revisión y percepción ciega. Figuras: riesgo–cobertura, calibración, Pareto calidad–costo y desglose latencia. Proponer cero certificados falsos en fixtures y evaluación OOD no inferior, sin ocultar abstenciones. Bootstrap por actor/sesión/prenda conectado, no por frame; preregistrar métrica primaria, umbral, tamaño de muestra y multiplicidad. Si falla comparación fuerte o presupuesto, desactivar ruta QAF.

## Referencias específicas
BIF IV BIF-16, E17/E18 y síntesis; [validación del estudio](../../VALIDACION.md), [protocolo de derechos y splits](../QAF_CINEMA_RIGHTS_SPLITS_AND_MATCHED_EXPERIMENTS.md), [auditoría 0.4](../../robustness/AUDITORIA.md).

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
