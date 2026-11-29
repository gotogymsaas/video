# C01 — Motor cinematográfico BIF–TDVP–RDM–QUBO

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
El motor vigente de video utiliza MPS de hasta ocho sitios y TDVP de tangente explícita hasta seis. Se propone un adaptador de la referencia BIF IV que opere sobre un grafo temporal de eventos cinematográficos, con selección de frontera, ruta clásica o tensorial, observables y decisión verificable. No se propone codificar cada píxel como qubit.

## Hipótesis y fundamento
H1: en consultas con interacciones locales y margen suficiente, BIF reduce costo de decisión sin degradar utilidad frente al cálculo global. BIF IV, E13–E18, aporta evidencia únicamente en cadenas sintéticas; E18 certificó 17/27 consultas. El resultado no autoriza extrapolar a video ni a grafos arbitrarios.

Para una consulta q, definir nodos i=(entidad, intervalo, atributo) y una región R. El primer caso soportado es una cadena de eventos con dos alternativas por sitio. Usar unidades normalizadas y un Hamiltoniano estático calibrado:
$$H=\sum_i h_i Z_i+\sum_i(a_i X_iX_{i+1}+b_i X_iY_{i+1}).$$
$$i\partial_t|\psi\rangle=P_{T_\psi\mathcal M_\chi}H|\psi\rangle,\quad p_i=(\rho_i)_{11},\quad c_i=2\operatorname{Im}(\rho_{i,i+1})_{00,11}.$$
Los coeficientes h,a,b y el estado inicial deben estimarse a partir de datos de entrenamiento o especificarse como fixture; una fase arbitraria no es evidencia de movimiento. Para minimizar costos:
$$E(x)=\sum_i u_i(p_i)x_i+\sum_i j_i(c_i)x_ix_{i+1}+P_{\rm factibilidad}(x).$$
No usar acoplamientos artificiales sin ablación. Mantener separada la interpretación probabilística del costo.

## Arquitectura y contrato
Crear qaf_video/bif_engine/ con backend clásico, exacto local y adapter_1tdvp. Importar la referencia IV desde una copia autorizada y revisada (engine.py, residual.py, qaf.py); preservar atribuciones. No sustituir la clase MPS existente sin tests de regresión. Request: query_id, model_version, h/a/b, T, región, costos, restricciones, tolerancia y presupuesto. Response: estado, acciones factibles, backend, cota, margen, evidencia, costo y motivos de abstención. No ejecutar acciones externas desde el motor.

## Código Python sugerido
~~~python
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class Policy:
    max_sites: int = 12
    max_chi: int = 16
    tol: float = 0.01

def certify(margin, cut, residual, op_norm, solver_gap=0.0):
    vals = np.array([margin, cut, residual, op_norm, solver_gap])
    if not np.isfinite(vals).all() or (vals < 0).any():
        raise ValueError("invalid bound")
    eps = 2 * op_norm * (cut + residual)
    return bool(margin > 2 * eps + solver_gap)

def route(region_size, exact_bytes, budget_bytes, chi, policy):
    if region_size > policy.max_sites:
        return "abstain_or_expand_budget"
    if exact_bytes <= budget_bytes and region_size <= 10:
        return "exact_local"
    if chi <= policy.max_chi:
        return "tdvp_local"
    return "classical_or_abstain"
~~~
La ruta es un ejemplo heurístico, no un perfilador de rendimiento. El solver debe aportar una cota del mejor competidor distinto de la acción elegida, no solamente un gap primal-dual.

## Protocolo de validación
Fixtures de 4–10 sitios: traza parcial y evolución exacta; luego cadenas de 16–128 sitios, acoplamientos débiles/fuertes y presupuesto fijo. Comparar mismo objetivo con DP/MILP/exacto local y TDVP global; ablación sin fase y sin frontera. Medir fidelidad, error RDM, regret, cobertura, error de certificado, latencia y RSS incluyendo el residual. Graficar error vs chi, tiempo vs K y riesgo–cobertura. Umbrales propuestos: cero certificados incorrectos en fixtures exactos; error RDM <1e-3 en régimen elegido; reducción de costo con IC pareado y no inferioridad de utilidad. Si falla, preferir clásico. En producción añadir incertidumbre del modelo y de medición (C10).

## Referencias específicas
BIF IV BIF-13–16; Haegeman et al., Phys. Rev. B 94, 165116 (2016); código actual [mathematics.py](../../../..//qaf_video/mathematics.py) y [planning.py](../../../..//qaf_video/planning.py).

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
