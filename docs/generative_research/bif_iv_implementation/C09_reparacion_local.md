# C09 — Reparación localizada y dependencias espaciotemporales

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
Evitar regeneración completa cuando un defecto se localiza en una región y sus dependencias pueden delimitarse. BIF-03 demostró suficiencia de conos causales en circuitos locales, no en Transformers de video. El objetivo es construir una aproximación medible para inpainting o composición selectiva con rollback.

## Matemática
Sea F el generador/compositor y R una máscara de tokens, píxeles y ventanas. Para una edición e, evaluar pérdida de defecto, discontinuidad en halo y cambio fuera de R:
$$R^*=\arg\min_R L_{defecto}(F_R)+\alpha L_{halo}(F_R)+\beta L_{fuera}(F_R)+\lambda C(R).$$
Si un grafo computacional tiene dependencias estrictamente locales conocidas, el cierre ancestral de una salida contiene todos sus insumos necesarios. Con atención global, esa condición puede fallar; las dependencias de atención no son una cota causal. Una aproximación de sensibilidad por perturbación y gradiente sirve para proponer R, seguida de medición fuera de región. Si el operador tiene una cota Lipschitz demostrada, puede acotarse error por perturbaciones omitidas; sin ella la validación es empírica, no certificado matemático.

## Integración
Crear bif_engine/repair.py y extender generative_research/production_bridge.py. Entrada: defecto por frame, máscara autorizada, dependencias declaradas, video original inmutable, modelo y semilla, costo. Salida: regiones expandidas, candidatos, medidas dentro/fuera, trazabilidad y status. El compositor puede conservar fuera de máscara exactamente en píxeles antes de compresión, pero reencode modifica bytes; evaluar ambas etapas. No reparar identidad ni marca sin permisos y revisión.

## Código Python sugerido
~~~python
from collections import deque

def ancestors(targets, parents, limit):
    seen=set(targets); todo=deque(sorted(seen))
    if len(seen)>limit:
        return None
    while todo:
        n=todo.popleft()
        for p in parents.get(n,()):
            if p not in seen:
                seen.add(p)
                if len(seen)>limit:
                    return None
                todo.append(p)
    return seen

def compose_roi(original, candidate, alpha):
    import numpy as np
    x,y,a=map(np.asarray,(original,candidate,alpha))
    if x.shape!=y.shape or a.shape!=x.shape[:-1]+(1,):
        raise ValueError("shape mismatch")
    if not np.isfinite(a).all() or (a<0).any() or (a>1).any():
        raise ValueError("invalid alpha")
    return x*(1-a)+y*a
~~~
El cierre es exacto solo si parents enumera TODAS las dependencias del DAG para el cálculo. Para compositing usar espacio lineal, no mezclar directamente RGB codificado; validar halo y temporalidad.

## Validación
Defectos controlados en escenas consentidas: mano-objeto, pliegue, pantalla, texto. Comparar regeneración completa, caja fija con halo, inpainting estándar y BIF adaptativo, todos con mismo backbone y semillas. En fixtures DAG local comparar píxeles exactos pre-encode; en modelos globales medir error exterior, calidad de borde, identidad, LPIPS temporal o flujo, preferencia ciega y segundos/GPU-horas. Graficar costo vs área-tiempo y tasa de reparación vs fuga, distribución de halo. Criterio propuesto: reducir costo >=20% manteniendo no inferioridad (2 pp) de éxito y sin más errores críticos; reportar fallos y tasa de expansión. Control: defecto con cambio global de iluminación o cámara debe disparar reparación global o abstención. Mantener original y no publicar resultado automáticamente.

## Referencias específicas
BIF-03, BIF-11, BIF-16; [registro 42](../cinema_42/README.md), código production_bridge.py y graph.py. La composición local no demuestra que el generador neuronal sea local.

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
