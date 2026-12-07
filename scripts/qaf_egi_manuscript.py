#!/usr/bin/env python3
"""Render manuscript from the actual run reports. No external assets or invented metrics."""
import argparse,json,math
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor,white
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--report",required=True,type=Path);ap.add_argument("--elt",required=True,type=Path);ap.add_argument("--out",required=True,type=Path);a=ap.parse_args()
    d=json.loads(a.report.read_text());r=d["results"];e=json.loads(a.elt.read_text())
    assert d["data_sha256"]==e["data_sha256"]=="b0f768203fc54de4e2269cf0f32a00a139cd5eb3f1966f3a615647a3d28da838"
    a.out.parent.mkdir(parents=True,exist_ok=True)
    W,H=A4; M=49; CW=W-2*M
    ink=HexColor("#182B32"); muted=HexColor("#52646C"); teal=HexColor("#087B79"); pale=HexColor("#E9F4F2"); line=HexColor("#D6E1E3"); amber=HexColor("#A65F18")
    c=canvas.Canvas(str(a.out),pagesize=A4,pageCompression=1,invariant=1)
    c.setTitle("QAF Efficient Generative Intelligence - evidencia experimental CPU")
    c.setAuthor("GoToGym | QAF Cinema Research Lab")
    normal=ParagraphStyle("body",fontName="Helvetica",fontSize=10.4,leading=14.8,textColor=ink,spaceAfter=0)
    small=ParagraphStyle("small",parent=normal,fontSize=8.7,leading=12,textColor=muted)
    cell=ParagraphStyle("cell",parent=normal,fontSize=9.1,leading=12)
    whitecell=ParagraphStyle("head",parent=cell,fontName="Helvetica-Bold",textColor=white)
    y=0;page=0
    def start(section):
        nonlocal y,page
        page+=1;c.setFillColor(teal);c.rect(0,H-7,W,7,fill=1,stroke=0)
        c.setFont("Helvetica-Bold",9);c.setFillColor(teal);c.drawString(M,H-37,"GOTOGYM  /  QAF CINEMA  /  EGI-01")
        c.setFont("Helvetica",8.5);c.setFillColor(muted);c.drawRightString(W-M,H-37,"7 DIC 2026  |  PREPRINT")
        c.setStrokeColor(line);c.line(M,H-48,W-M,H-48)
        y=H-68
        if section: title(section,20)
    def title(t,size=17):
        nonlocal y
        p=Paragraph(escape(t),ParagraphStyle("title",fontName="Helvetica-Bold",fontSize=size,leading=size*1.18,textColor=ink))
        _,h=p.wrap(CW,H);p.drawOn(c,M,y-h);y-=h+12
    def para(t,style=normal,after=9):
        nonlocal y
        p=Paragraph(t,style);_,h=p.wrap(CW,H);p.drawOn(c,M,y-h);y-=h+after
    def head(t):
        nonlocal y
        y-=5;c.setFillColor(teal);c.setFont("Helvetica-Bold",11);c.drawString(M,y-11,t);y-=23
    def table(headers,rows,widths):
        nonlocal y
        vals=[[Paragraph(escape(str(v)),whitecell) for v in headers]]+[[Paragraph(escape(str(v)),cell) for v in row] for row in rows]
        t=Table(vals,colWidths=widths,hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),teal),("VALIGN",(0,0),(-1,-1),"TOP"),("ROWBACKGROUNDS",(0,1),(-1,-1),[white,pale]),("LINEBELOW",(0,-1),(-1,-1),.7,line),("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7),("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8)]))
        _,h=t.wrap(CW,H);t.drawOn(c,M,y-h);y-=h+13
    def bar(labels,values,note):
        nonlocal y
        mx=max(values)
        for label,v in zip(labels,values):
            c.setFont("Helvetica",9);c.setFillColor(ink);c.drawString(M,y-10,label)
            c.drawRightString(W-M,y-10,f"{v:.6g}")
            y-=15;c.setFillColor(line);c.rect(M,y-8,CW,8,fill=1,stroke=0)
            c.setFillColor(teal if v==min(values) else muted);c.rect(M,y-8,CW*v/mx,8,fill=1,stroke=0);y-=21
        para(note,small,9)
    def end():
        assert y>55,f"page {page} overflow {y}"
        c.setStrokeColor(line);c.line(M,44,W-M,44);c.setFillColor(muted);c.setFont("Helvetica",8)
        c.drawString(M,29,"Investigación interna no revisada por pares  |  Evidencia y límites explícitos")
        c.drawRightString(W-M,29,str(page));c.showPage()
    pct=lambda a,b:100*(1-b/a)
    E=r["E03"];E4=r["E04"];E7=r["E07"];E9=r["E09"];S=e["summary"]
    start("")
    title("QAF Efficient Generative Intelligence",29)
    para("Eficiencia computacional y aprendizaje estructurado para generación audiovisual en CPU",ParagraphStyle("sub",parent=normal,fontSize=16,leading=21,textColor=teal),14)
    para("GoToGym | Quantum Analysis Framework | Programa de investigación Cinema Lab<br/>Manuscrito técnico experimental EGI-01. Versión 1.0. 7 de diciembre de 2026.",small,15)
    head("Resumen")
    para(f"Se examina si el conocimiento físico, relacional y temporal puede reducir el esfuerzo de aprendizaje audiovisual sin sacrificar calidad. Se consolidan resultados internos G1-G6, CSRA, Cinema M01-M12 y los pilotos visuales de diciembre. Se ejecutan diez bloques de evaluación sobre el corpus anterior de 192 escenas de entrenamiento y 64 de prueba, con textura textil CC0, y un ensayo adicional del ELT original. En el caso de reconstrucción RGB, el modelo residual condicionado por una aproximación física reduce el MSE un <b>{pct(E['direct_mse'],E['residual_mse']):.1f}%</b> respecto a regresión directa con el mismo número de parámetros. El costo de construir el prior hace que el procedimiento sea más lento en esta ejecución. La compresión espacio-temporal mejora el error a igual número de coeficientes, pero no el tiempo de inversión. En ELT, la frontera cuadrática se verifica numéricamente, aunque la regresión cerrada es superior en este problema. No hubo GPU disponible ni evaluación de películas fotorrealistas.")
    para("<b>Conclusión:</b> se confirma evidencia de eficiencia representacional y mejora de error en tareas delimitadas; <b>no se demuestra equivalencia cinematográfica ni igualdad de tiempo de entrenamiento con grandes modelos en GPU.</b> Este es un resultado científico condicionado, no una certificación comercial.")
    head("Resultados principales de esta corrida")
    table(["Indicador","Resultado","Interpretación"],[["E03: MSE RGB",f"-{pct(E['direct_mse'],E['residual_mse']):.1f}%","Mejora de error; no velocidad"],["E04: MSE temporal",f"-{pct(E4['spatial_mse'],E4['spatiotemporal_mse']):.1f}%","567 coeficientes por clip"],["E07: MSE con selección",f"-{pct(E7['full_mse'],E7['selected_mse']):.1f}%","13 de 143 características"],["E09: MSE residual",f"-{pct(E9['bilinear_mse'],E9['learned_residual_mse']):.1f}%","Escala 2x, no Full HD"],["GPU / cine real","No medidos","Hipótesis abierta"]],[145,99,CW-244])
    para("Palabras clave: QAF, ELT, aprendizaje residual, reducción dimensional, sesgo inductivo, CPU, no inferioridad, reproducibilidad.",small)
    end()
    start("1. Evidencia acumulada y formulación")
    para("La ventaja QAF se define con respecto a un conjunto explícito de comparadores. La representación derivada Phi_Q(X,C,T,O) usa relaciones, contexto, tiempo y orientación; no crea información física nueva. Los resultados G1-G6 de septiembre de 2026 respaldan investigar QAF en dominios estructurados, pero incluyen falsificaciones y crecimiento del rango tensorial. [1-3]")
    table(["Estudio interno","Resultado documentado","Restricción"],[["G1","+0,215 exactitud media","Comparador restringido"],["G3","Utilidad 0,111 a 1,864","Mundo sintético alineado"],["G4","2,087 vs 1,875 utilidad","Proxy controlado"],["G5","-0,033 en XOR-shift","Contraejemplo"],["CSRA","96,96% vs 27,26%","Control clásico con el mismo estadístico iguala QAF"],["M04","576 a 64 modos; 0,48% error observado","Membrana lineal; no tela real"],["M17","MSE 0,076539 vs 0,179783","Un material, geometría sintética"]],[84,153,CW-237])
    head("1.1 Hipótesis matemática")
    para("<b>Representación:</b> V = F(Phi_Q) + R_theta(Phi_Q). El prior F aproxima la estructura conocida; el residual R aprende discrepancias. Para una pérdida cuadrática, el objetivo es minimizar E||V - F - R_theta||² con restricciones de memoria, datos y cómputo. No existe garantía de que el residual sea simple, que el prior sea correcto o que la factorización sea única.")
    para("<b>Criterio temporal:</b> T_total = T_datos + T_prior + T_fit + T_validación + T_entrega. Con el mismo umbral de calidad, la razón de trabajo C_base/C_QAF debe compensar la ventaja efectiva P_GPU/P_CPU; este modelo idealizado omite comunicación y diferencias de precisión. Medimos fases por separado, no inferimos FLOP ni energía a partir de coeficientes.")
    para("La literatura sobre difusión latente, LoRA y aprendizaje informado por física [6-8] sustenta la pertinencia de esta estrategia, pero no atribuye novedad exclusiva a QAF. Una ventaja cuántica física no se deduce de operaciones clásicas.")
    end()
    start("2. Datos, diseño y experimentos E01-E03")
    para("La corrida reutiliza training_pairs.npz de Actions 47753724653, con hash de datos verificado. Son renders Lambertianos de esferas sobre una textura ambientCG Fabric081A (CC0), no fotografías humanas. Hay 192 escenas train y 64 test, semillas separadas y regiones de textura disjuntas, pero una sola familia de material. Se trabaja a 48 x 48 RGB. El test permanece fuera del ajuste; E05 utiliza datos de trayectoria sintéticos separados.")
    para(f"Entorno de la corrida principal: {escape(d['cpu'])}, Linux, NumPy {escape(d['numpy'])}, PyTorch {escape(d['torch'])}, {d['threads']} hilo de PyTorch y BLAS limitado a un hilo. Medidas de reloj de pared por fases, una corrida salvo indicación. No se estiman intervalos de confianza para las pruebas sin réplicas.",small)
    head("E01. Reproducibilidad y hardware")
    x=r["E01"]
    para(f"Red pequeña 6-32-3, {x['cpu']['parameters']} parámetros, 80 pasos SGD, FP32. CPU: {x['cpu']['train_s']:.4f} s y MSE de color medio {x['cpu']['test_mse']:.6g}; repetición CPU con semilla idéntica: diferencia máxima {x['cpu_repeat_max_abs']:.1f}. GPU disponible: {x['gpu_available']}. Comparación CPU/GPU bloqueada. No se extrapola a un DiT.")
    head("E02. Representación RGB comprimida")
    x=r["E02"]
    table(["Método","Coeficientes","MSE test","Tiempo"],[["PCA ajustado",str(x["pca_coeff"]),f"{x['pca_mse']:.6g}",f"Fit {x['pca_fit_s']:.4f} s"],["DCT fija",str(x["dct_coeff"]),f"{x['dct_mse']:.6g}",f"Inversa {x['dct_inverse_s']:.4f} s"]],[124,90,116,CW-330])
    para(f"Original: {x['full_coeff']} valores RGB. PCA usa además {x['pca_basis_values']:,} valores de base y media compartidas; no implica ahorro neto de almacenamiento para pocos cuadros. DCT no requiere ajuste. La base fija y la aprendida son comparadores clásicos; el conteo por muestra no es una medida de FLOP.")
    head("E03. Aprendizaje residual con prior físico")
    bar(["Regresión directa","Prior físico solo","Prior + residual"],[E["direct_mse"],E["analytic_mse"],E["residual_mse"]],"MSE de píxel, menor es mejor; ambas regresiones ven los mismos parámetros físicos. El prior usa color medio de train y geometría conocida, no inferida.")
    para(f"Mismos {E['same_trainable_params']:,} parámetros de regresión. Fit directo {E['direct_fit_s']:.5f} s; fit residual {E['residual_fit_s']:.5f} s; construir el prior de train y test {E['prior_train_test_s']:.5f} s. Mejor error, pero no menor tiempo en esta prueba.",small)
    end()
    start("3. Experimentos E04-E07")
    head("E04. Compresión espacio-temporal")
    para(f"{E4['clips']} clips de nueve cuadros construidos por desplazamiento circular de imágenes test; mismo presupuesto de {E4['coeff_each']} escalares sobre {E4['full_coeff']} valores por clip. Se comparan DCT 3D y DCT 2D cuadro a cuadro. No son secuencias de movimiento humano.")
    bar(["DCT espacial por cuadro","DCT espacio-temporal"],[E4["spatial_mse"],E4["spatiotemporal_mse"]],"MSE test. La inversión espacio-temporal tarda %.5f s frente a %.5f s; el error baja, pero la inversión es más lenta. No incluye transformación directa."%(E4["spatiotemporal_inverse_s"],E4["spatial_inverse_s"]))
    head("E05. Dinámica física y residuos")
    x=r["E05"]["means"]
    para(f"Cinco semillas, 384 estados train y 128 test por semilla, estado inicial, velocidad y aceleración observables. MSE medio directo {x['direct']:.8f}; residual {x['residual']:.8f}; velocidad constante {x['constant_velocity']:.5f}; cinemática con aceleración {x['known_acceleration']:.7f}. La diferencia residual/directo es {pct(x['direct'],x['residual']):.3f}%, demasiado pequeña para una afirmación robusta de superioridad.")
    head("E06. Reutilización de conocimiento")
    x=r["E06"]
    para(f"80 transformadas solicitadas sobre 16 entradas únicas. Caché por SHA-256 de los bytes: tiempo {x['cached_s']:.6f} s frente a {x['uncached_s']:.6f} s sin caché; diferencia máxima {x['max_abs_difference']:.1f}. Es reutilización exacta, no memoria semántica, y el resultado depende de la tasa de repetición.")
    head("E07. Selección adaptativa de características")
    table(["Método","Dimensión","MSE test","Fit (s)"],[["Ridge completo",str(E7["full_features"]),f"{E7['full_mse']:.8f}",f"{E7['full_fit_s']:.6f}"],["Ridge seleccionado",str(E7["selected_features"]),f"{E7['selected_mse']:.8f}",f"{E7['selected_fit_s']:.6f}"]],[145,78,125,CW-348])
    para("Se añaden 128 distractores sintéticos y se selecciona por correlación exclusivamente en train. El ajuste reducido es más rápido y mejora MSE en este caso; la selección y construcción de características no están incluidas en los tiempos de fit. Es un mecanismo clásico, compatible con el principio QAF de relevancia contextual; no prueba una ventaja exclusiva.")
    end()
    start("4. Experimentos E08-E10 y ELT")
    head("E08. Reducción de iteraciones")
    x=r["E08"]
    table(["Método","Iteraciones","Residual relativo","Tiempo (s)"],[["GD sin precondición",x["plain"]["steps"],f"{x['plain']['relative_residual']:.4g}",f"{x['plain']['seconds']:.6f}"],["GD Jacobi",x["preconditioned"]["steps"],f"{x['preconditioned']['relative_residual']:.4g}",f"{x['preconditioned']['seconds']:.6f}"],["Solución exacta SPD","Directa","Referencia",f"{x['exact_s']:.6f}"]],[143,88,139,CW-370])
    para("Mismo sistema ridge positivo definido, tolerancia 1e-5. GD sin precondición no converge dentro de 2.000 pasos; Jacobi converge en 52. El solver directo es más rápido en este tamaño. No presentar 2.000/52 como speedup a igual calidad.")
    head("E09. Reconstrucción espacial")
    bar(["Vecino más cercano","Bilineal","Bilineal + residual"],[E9["nearest_mse"],E9["bilinear_mse"],E9["learned_residual_mse"]],f"24 a 48 píxeles, regresión residual de {E9['trainable_params']} parámetros; fit {E9['fit_s']:.5f} s. No demuestra recuperación de detalles reales en 1080p.")
    head("Ensayo adicional: ELT 2.0 original")
    para(f"Frontera cuadrática sobre medias RGB, 10 semillas, 128 train / 64 probe / 64 test, 60 pasos, máximo dos de tres actualizaciones por paso. Error máximo de identidad algebraica: {e['max_boundary_error']:.3e}. La tabla usa pérdida ponderada, no MSE de píxel.")
    table(["Método","Pérdida test media","Mediana de tiempo (s)"],[[m,f"{S[k]['mean_test_weighted_mse']:.8f}",f"{S[k]['median_seconds']:.6f}"] for m,k in [("Calendario fijo","fixed"),("Selección independiente","independent"),("ELT relacional","boundary"),("Ridge cerrado","closed_form_ridge")]],[171,160,CW-331])
    para("ELT supera al calendario fijo, pero no a la selección independiente ni al ridge cerrado. E10: sin no inferioridad cinematográfica, energía ni comparación de entrenamiento GPU. No se promueve este controlador como acelerador general.",small)
    end()
    start("5. Protocolo de equivalencia cinematográfica")
    para("La hipótesis central permanece abierta. La velocidad de una GPU no determina por sí misma la calidad de un modelo; tampoco los resultados de pequeños modelos establecen igualdad frente a un generador grande. PyTorch advierte sobre diferencias numéricas CPU/GPU [10]. LTX-Video reporta generación de cinco segundos a 768 x 512 y 24 fps en dos segundos en H100 [9]: es <b>inferencia</b>, no entrenamiento, y no se compara directamente con nuestras medidas.")
    head("5.1 Ensayo prospectivo, no ejecutado")
    table(["Brazo","Intervención"],[["A","Modelo base licenciado; inferencia congelada"],["B","Adaptación clásica LoRA, mismo modelo base"],["C","LoRA + controles físicos clásicos"],["D","LoRA + controles y selección QAF/ELT"],["E","QAF CPU vs mismo D en GPU; hardware y precisión registrados"]],[80,CW-80])
    para("Predefinir 100 propósitos independientes y tres semillas por propósito, con atletas y escenarios autorizados y grupos disjuntos por actor/sesión/prenda. Empezar con 5 s; ampliar a 15/30/60 s sólo tras pasar aceptación. Mismo modelo base, tamaño, presupuesto de entrenamiento, datos, duración, FPS y resolución; medir preparación, ajuste, validación e inferencia por separado. Para comparar entrenamiento desde cero, contabilizar también el preentrenamiento; una LoRA no equivale a entrenar una base completa.")
    para("Evaluar adherencia al prompt, identidad, anatomía, contacto, continuidad, realismo, cámara, audio y sincronía; VBench [11] y al menos tres evaluadores ciegos por video. Proponer antes de observar resultados un margen de no inferioridad de 0,2 puntos MOS (1-5), sujeto a calibración y potencia estadística. Estimar IC95% por bootstrap agrupado por propósito. Exigir límite inferior de diferencia QAF-base mayor a -0,2 y límite superior de razón de tiempo QAF CPU/base GPU no mayor a 1, además de umbrales físicos de seguridad y calidad. Ajustar multiplicidad para métricas coprimarias.")
    para("Registrar RAM/VRAM, precisión, consumo eléctrico medido si es posible, semillas, hashes, fallos, costo y tiempo hasta el mismo objetivo. Si no hay GPU, reportar ausencia de comparación, no usar una estimación publicitaria. Rechazar hipótesis si la calidad, el tiempo o la validez externa no cumplen el umbral.")
    head("5.2 Decisión de ingeniería")
    para("Conservar los métodos físicos o analíticos donde ganen, incorporar residuales sólo cuando mejoren la frontera calidad-costo. Los doce especialistas aún no condicionan un generador fotorrealista. Mantener el modo de investigación privado; no certificar una película real hasta evaluación independiente.")
    end()
    start("6. Reproducibilidad, limitaciones y referencias")
    para("<b>Reproducción:</b> repositorio gotogymsaas/video, rama integration/cinema-lab-pwa. scripts/qaf_egi_benchmark.py; scripts/qaf_egi_elt_test.py; workflow qaf-egi-benchmark.yml. Los datos de entrada fueron recuperados del artefacto 16030433522 (run 47753724653), con hash coincidente. Run EGI 47755606851, artefacto 16031074077. Los pesos nuevos corresponden a regresión y PCA; no son un checkpoint de generación cinematográfica.")
    para("SHA-256 datos:<br/>"+d["data_sha256"]+"<br/>SHA-256 pesos EGI:<br/>"+d["weights_sha256"]+"<br/>SHA-256 fuente ELT:<br/>"+e["elt_source_sha256"],small)
    para("<b>Limitaciones:</b> único material, geometría conocida y movimientos sintéticos; no se verifica generalización a humanos, piel, cabello, prendas reales ni lenguaje arbitrario. Tiempos cortos sensibles a hardware y caché, no medidas completas de entrenamiento. El registro previo GenAI-MVS indica VAE/flow a 16 x 16, validación 0,101274 a 0,034063; no se reejecutaron esos pesos aquí. La demostración MP4 adjunta de 60 s (1920 x 1080 codificado desde 1280 x 720) es un explicador local con eSpeak, no una prueba de inferencia de checkpoints originales. [4-5]")
    head("Referencias")
    refs=[
      "[1] Goenaga, J. M. (2026). Consolidated Experimental Evidence for the Quantum Analysis Framework: When QAF Should and Should Not Be Used. G1-G6, septiembre. Manuscrito interno.",
      "[2] Goenaga, J. M. (2026). Ventaja estructural del Quantum Analysis Framework: CSRA. Manuscrito interno, septiembre.",
      "[3] Goenaga, J. M. (2026). Validación Científica de la Afirmación Central del QAF. Manuscrito interno, septiembre.",
      "[4] GoToGym. TRAINING_REGISTRY_2026_11_29.md; EXECUTED_PILOTS_2026_12_07.json; runs 47753310657 y 47753724653. github.com/gotogymsaas/video.",
      "[5] GoToGym. QAF_Cinema_informe_verificacion.json y QAF_Cinema_demostracion_60s.mp4; archivos internos aportados. Captura M04 de aceptación del 6 de diciembre.",
      "[6] Rombach et al. (2022). High-Resolution Image Synthesis with Latent Diffusion Models. CVPR. doi:10.1109/CVPR52688.2022.01042.",
      "[7] Hu et al. (2022). LoRA: Low-Rank Adaptation of Large Language Models. ICLR. arXiv:2106.09685.",
      "[8] Raissi, Perdikaris & Karniadakis (2019). Physics-informed neural networks. J. Comput. Phys. 378:686-707. doi:10.1016/j.jcp.2018.10.045.",
      "[9] HaCohen et al. (2025). LTX-Video: Realtime Video Latent Diffusion. arXiv:2501.00103.",
      "[10] PyTorch. Numerical accuracy; Reproducibility. docs.pytorch.org/docs/stable/notes/numerical_accuracy.html.",
      "[11] Huang et al. (2024). VBench: Comprehensive Benchmark Suite for Video Generative Models. CVPR. doi:10.1109/CVPR52733.2024.02060.",
      "[12] ambientCG. Fabric081A, CC0. ambientcg.com/view?id=Fabric081A."
    ]
    for t in refs:para(escape(t),small,4)
    end();c.save()
if __name__=="__main__":main()
