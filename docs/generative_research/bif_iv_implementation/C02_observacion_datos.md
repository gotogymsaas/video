# C02 — Observación activa, selección temporal y corpus informacional

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
Seleccionar fotogramas y clips por contribución a consultas específicas, en vez de alimentar todo el video indiscriminadamente. La técnica se aplica antes de extraer pose o entrenar. La investigación previa BIF-02 y BIF-08 estudió adquisición adaptativa sintética; aquí se propone transferirla a medios autorizados.

## Modelo matemático
Sea Y el objetivo (fase de movimiento, contacto o defecto), y_s una lectura de un segmento/joint y D el conocimiento actual. El valor de información es
$$V(s|D)=\min_a\mathbb E[L(Y,a)|D]-\mathbb E_{y_s|D}\min_a\mathbb E[L(Y,a)|D,y_s]-\lambda c_s.$$
Observar si V>0 y se respeta presupuesto. En el caso gaussiano lineal, P' = P - P h h^T P/(h^T P h+r); para predecir g^T z, la reducción de varianza es (g^T P h)^2/(h^T P h+r). La covarianza P debe estimarse solo en train y el modelo de ruido en validación. No equiparar una reducción de varianza con incremento de exactitud bajo distribución desconocida.
Para corpus, agregar diversidad por grupos conectados actor/sesión/prenda/duplicados y minimizar redundancia. Derechos y consentimiento son condiciones duras, nunca costos compensables. No usar etiquetas test para seleccionar.

## Integración
Ampliar scripts/qaf_cinema_data_intelligence.py y vision_evidence.py con un plan de adquisición; temporal_buckets conserva la misma ventana en target/control (121 frames en el piloto documentado), y training_governance determina split congelado antes de selección. Guardar por clip timestamps, joint_id, máscara, ruido estimado, costo, motivo y hash; no persistir datos privados en GitHub.

## Código Python sugerido
~~~python
import numpy as np

def select(P, H, noise, g, costs, budget, penalty=0.0):
    P = np.array(P, float, copy=True)
    remaining = set(range(len(H)))
    picked = []
    while remaining:
        candidates = []
        for i in sorted(remaining):
            if costs[i] <= 0 or noise[i] <= 0:
                raise ValueError("invalid observation")
            if costs[i] > budget:
                continue
            ph = P @ H[i]
            den = float(H[i] @ ph + noise[i])
            gain = float(g @ ph)**2 / den
            candidates.append((gain - penalty*costs[i], i, ph, den))
        if not candidates:
            break
        value, i, ph, den = max(candidates, key=lambda x:x[0])
        if value <= 0:
            break
        P -= np.outer(ph, ph)/den
        P = (P + P.T)/2
        budget -= costs[i]
        remaining.remove(i)
        picked.append(i)
    return picked, P
~~~
P debe ser PSD; H y g son vectores compatibles; usar filtros robustos si hay oclusiones. En video el costo real incluye decodificación, no solo fotogramas seleccionados.

## Experimento y falsación
Comparar muestreo uniforme, detección de cambios, entropía/muestreo activo clásico y BIF con idéntico presupuesto de lecturas. Separar pose real observada de imputación; conservar clips de test completos para evaluación, no selección. Medir error articular, contacto F1, recall eventos raros, calibración, tiempo de decodificación y bytes. Graficar error vs número de frames, cobertura de eventos y costo total; bootstrap por grupo conectado. Criterio previo propuesto: error no inferior (margen 2% relativo) con 20% menos costo, o error menor a costo igual. Fallo en movimiento rápido/oclusiones obliga ampliar ventana o abandonar BIF. Corpus documentado: 106 entradas; la existencia de 96 decodificables en auditoría previa no acredita autorización.

## Referencias específicas
BIF-02, BIF-08; [informe del corpus](../QAF_CINEMA_REAL_CORPUS_AND_LTX_REPORT_2026_11_21.md), [gobernanza](../QAF_CINEMA_RIGHTS_SPLITS_AND_MATCHED_EXPERIMENTS.md), [ventanas temporales](../QAF_CINEMA_VERIFIED_TEMPORAL_BUCKETS_2026_11_21.md).

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
