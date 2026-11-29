# C19 — Optimización matemática de tipografía y legibilidad

**GoToGym Quantum Research · 29 de noviembre de 2026 · v0.1 · manuscrito técnico de investigación, no revisado por pares**

## Resumen
Extender el ajuste tipográfico de C11 con selección explícita de tamaños, interlineado, márgenes, contraste y tiempo de exposición. El objetivo no es hacer más pequeño todo el texto sino conservar jerarquía y significado dentro de límites medibles.

## Modelo
Sea una alternativa a=(f,s,l,w,h,c), con familia autorizada f, tamaño s, interlineado l, caja w,h y color c. Restricciones: todas las palabras intactas, cajas dentro de región segura, tamaño mínimo editorial, contraste objetivo y tiempo >= N_caracteres / CPS_max. Para colores sRGB, luminancia relativa Y=0.2126R_lin+0.7152G_lin+0.0722B_lin y contraste
$$C=(\max(Y_1,Y_2)+.05)/(\min(Y_1,Y_2)+.05).$$
Proponer C>=4.5 para texto normal como objetivo de diseño basado en WCAG; una muestra de fondo no certifica un video dinámico. Resolver búsqueda discreta: maximizar tamaño factible y luego minimizar líneas, manteniendo significado. Si no cabe, solicitar revisión editorial, no truncar. H1: disminución de desbordamientos y mejora de lectura; C11 ya prueba ajuste básico, no eficacia perceptual.

## Implementación
typography_choice recibe texto, función de medida real y región, duración, colores y límites. Reutiliza fit_lines de presentation_adaptive, evalúa alto aproximado y contraste. Para producción usar bounding boxes exactas con Pillow por fotograma incluyendo contorno y medir contraste local posterior a composición; considerar accesibilidad y pantallas móviles. El prototipo no cambia fuentes de marca ni distribuye archivos tipográficos. Render de subtítulos permanece sincronizado con audio original.

## Código Python
~~~python
from qaf_video.communication_research import typography_choice
r=typography_choice("Comprende tu movimiento",lambda s,n:len(s)*n*.55,
                   width=320,height=100,duration=3,preferred=36,min_size=24,
                   foreground="#FFFFFF",background="#101012")
print(r)
~~~

## Validación
Comparar tamaños fijos, diseño manual experto, ajuste clásico y política multimodal. Probar formatos vertical, horizontal y móvil, fondos variados, textos largos y español con tildes. Medir cajas fuera de región, contraste real por fotograma, CPS, lectura correcta, tiempo y preferencia. Graficar tamaño vs tasa de fallos, distribuciones CPS y mapa de contraste. No tratar WCAG como certificación automática de video. Criterio técnico: cero recortes; si no cabe, abstenerse. Validación humana de comprensión y accesibilidad separada.

## Referencias
C11 y C17; cinema.py; W3C WCAG 2.2, criterio 1.4.3 (https://www.w3.org/TR/WCAG22/#contrast-minimum).

## Reproducibilidad y límites
Código de referencia en qaf_video/communication_research.py. Registrar SHA, semillas, unidades, máscaras, costos completos y particiones independientes. Los experimentos propuestos no se presentan como resultados. Distinguir técnica matemática estándar, integración QAF e hipótesis de ventaja. Atribución: investigaciones QAF de Juan Manuel Goenaga Castro y formalismo tensorial de Antoni Bancells. No constituye dictamen de patentabilidad.
