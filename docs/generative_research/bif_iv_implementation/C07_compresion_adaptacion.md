# C07 — CinemaVAE, rango adaptativo y Relational-LoRA

**GoToGym · QAF Cinema Research | 28 de noviembre de 2026 | Propuesta técnica v0.1 — no revisada por pares**

## Resumen
El prototipo de VAE 3D y DiT requiere entrenamiento real para convertirse en tecnología cinematográfica. Se propone evaluar si la estructura de rango bajo permite conservar información relevante en latentes y adaptadores con menos costo, sin confundir rango de Schmidt MPS con rango matricial LoRA.

## Matemática
Para un autoencoder espaciotemporal:
$$L_{VAE}=\|x-D(E(x))\|^2+\beta D_{KL}(q(z|x)\|N(0,I))+\gamma\|\Delta_t x-\Delta_t\hat x\|_1.$$
Con una aproximación matricial W_r obtenida por SVD, la identidad de Eckart–Young da ||W-W_r||_F^2=sum_{j>r} sigma_j^2. No certifica error de video ni garantiza que truncar pesos sea equivalente a entrenar LoRA. Para LoRA W'=W+BA, costo paramétrico r(d_in+d_out). Asignar rangos por capa con presupuesto P:
$$\min_{r_l}\sum_l d_l(r_l)\quad s.a.\quad\sum_l r_l(d_{in,l}+d_{out,l})\le P.$$
d_l(r) se estima en piloto train/val a partir de sensibilidad y error local; no usar singular values del test. La separación aditiva es una hipótesis: interacciones entre capas se evalúan factorialmente. QAF-BIF puede seleccionar capas según cantidad de interés, no asumir que todas requieren igual rango.

## Integración
Crear bif_engine/rank_policy.py para manifest de rangos y budgets. Para CinemaVAE, primero medir espectros de latentes y calidad de reconstrucción por ventana; para LTX, comprobar que el trainer soporta rank_pattern o implementar un adaptador compatible y documentado antes de ejecutar. No modificar pesos base ni modelos de producción. Preservar hashes, congelar test y separar optimizer states de parámetros.

## Código Python sugerido
~~~python
import numpy as np

def allocate(options, budget):
    # options[layer] = [(rank, integer_params, validation_loss), ...]
    dp = {0:(0.0, [])}
    for layer in options:
        nxt = {}
        for used,(loss,ranks) in dp.items():
            for rank,cost,err in layer:
                if cost < 0 or rank < 0 or not np.isfinite(err):
                    raise ValueError("invalid rank candidate")
                k=used+cost; v=loss+err
                if k<=budget and (k not in nxt or v<nxt[k][0]):
                    nxt[k]=(v,ranks+[rank])
        if not nxt:
            raise ValueError("budget infeasible")
        dp=nxt
    k=min(dp,key=lambda k:(dp[k][0],k))
    return {"params":k,"proxy_loss":dp[k][0],"ranks":dp[k][1]}
~~~
DP exacta para el proxy aditivo discreto, pseudo-polinómica en presupuesto; para presupuestos grandes usar MILP o frontera Pareto podada. No equivale al óptimo de entrenamiento.

## Validación
Piloto CPU sobre latentes de clips autorizados con descriptores congelados; posteriormente entrenamiento GPU aprobado. Comparar VAE sin compresión extra, PCA/TT-SVD, asignación uniforme de rank, sensibilidad clásica y BIF, mismo total de parámetros, GPU-horas y dataset. Medir reconstrucción temporal, LPIPS si se dispone de implementación y derechos, métricas de movimiento, identidad, peak VRAM y costo incluyendo selección. Graficar espectro y energía retenida, curvas parámetros/error y VRAM/calidad. Umbral propuesto: no inferioridad de calidad en validación y test agrupado con 15% menos costo, o mejora estadísticamente positiva a presupuesto fijo. Control OOD: movimiento intenso, tela compleja y escenas con correlaciones de largo alcance. Si rank requerido crece, conservar modelo original. El rango y pasos de los benchmarks BIF IV no son evidencia de rendimiento de LoRA.

## Referencias específicas
BIF-05, BIF-09, BIF-13; [programa foundation_24](../QAF_FOUNDATION_24_CINEMATIC_RESEARCH.md); Hu et al., LoRA (ICLR 2022), citado en el repositorio.

## Alcance y reproducibilidad
Documento de implementación futura; los fragmentos Python son sugerencias no ejecutadas en esta entrega. Registrar versión de código, dataset autorizado, semillas, entorno, presupuestos, CSV por unidad independiente y figuras reproducibles. Los umbrales son propuestas para preregistro, no resultados. Preservar atribución al formalismo tensorial de Antoni Bancells y a los manuscritos QAF de Juan Manuel Goenaga Castro; las técnicas matemáticas estándar conservan su antecedente. No se reclama ventaja cuántica física ni patentabilidad.
