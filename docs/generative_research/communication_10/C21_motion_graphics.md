# C21 — QAF Motion Graphics: programación temporal de animaciones explicativas

**GoToGym Research · 29 de noviembre de 2026 · Propuesta científica y prototipo de implementación.**

## Auditoría para evitar duplicación

Base inspeccionada: main, 3611dec49e6d9bb40b8fe29b1d245a1ad9eb332c. El manuscrito II de cinematografía computacional ya deriva mínimo jerk y SLERP, tiempos discretos, restricciones de lectura, continuidad y máscaras. No volver a proponerlos como invenciones. Se reutilizan:

| Activo | Capacidad existente | Límite para esta investigación |
|---|---|---|
| qaf_video/mathematics.py | mínimo jerk, SLERP, MPS/TDVP y QUBO | no planifica acentos semánticos |
| qaf_video/render/compositor.py | nodos, conexiones progresivas, texto y fades | reglas temporales fijas |
| qaf_video/cinema.py | tarjetas, diario, zoom y fades | revelado por intervalos predefinidos |
| generative_research/hybrid_vfx.py | pulse, link, trace, glow, máscaras | tiempos proporcionados manualmente |
| generative_research/editorial_timeline.py | keyframes de teléfono y claims con tiempo | no optimiza tiempos de eventos |
| generative_research/scientific_overlay.py | procedencia y unidades de claims | sin selección temporal |
| C17–C19 / communication_research.py | selección de información, error de interpolación, tipografía | no programa movimiento de gráficos |
| communication_pipeline.py | gráfica científica PNG estática, MP4 | no animaba acentos sobre curva |
| C11/C20 y benchmark | planificación, revisión y comparaciones | no aísla la contribución de animación |

El registro de 42 manuscritos y el índice foundation_24 incluyen movimiento, continuidad, comprensión visual y evaluación. No se plantea otro generador neuronal ni se modifica ese registro. El nuevo alcance es la coordinación temporal de gráficos y animaciones explicativas superpuestas al video.

## Hipótesis

La sincronización de un acento visual con el fragmento de narración que lo explica, respetando dependencias, puede reducir conflictos visuales y mejorar comprensión a igual duración. El primer resultado medible es la factibilidad y desviación temporal, no atención humana demostrada.

## Matemática

Sea un conjunto de eventos E, cada uno con duración d_i en cuadros, cue editorial c_i en cuadros, peso w_i >=0, conjunto finito A_i de comienzos admisibles, y aristas de precedencia i -> j. F es duración del plano en cuadros. Con g cuadros de descanso:

$$\min_{s_i\in A_i}\sum_i w_i(s_i-c_i)^2$$

sujeto a 0 <= s_i, s_i+d_i <= F, s_j >= s_i+d_i+g para precedencias y a intervalos [s_i,s_i+d_i) no solapados con separación g. El proxy de carga de movimiento es un solo acento en esta pista, no una medida cognitiva ni una garantía de que no existan movimientos de otras capas.

La DP usa estado (S,f), conjunto de eventos completados y fin del último. Para i no en S con padres en S y s>=f+g:

$$D(S\cup\{i\},s+d_i)=\min[D(S\cup\{i\},s+d_i), D(S,f)+w_i(s-c_i)^2].$$

Inicializar D(vacío,-g)=0. El principio de optimalidad vale porque factibilidad futura depende solo de S y f y costos son aditivos. Sin ruta completa, abstenerse. La complejidad es exponencial en eventos (hasta 8 aquí); con ventanas de hasta 32 opciones, es una referencia exacta acotada, no escalabilidad general.

BIF: la frontera relevante de un acento es su punto de evidencia, cue y predecesores. C17 selecciona contenidos; C21 programa tiempos, sin eliminar claims obligatorios. Para una extensión QUBO, usar variables x_{is} para comienzo s, costos unarios, penalización one-hot por evento, y conflictos entre pares de intervalos/precedencias. Los conflictos son restricciones duras; si se usan penalidades, probar su suficiencia y volver a validar factibilidad. Comparar con DP y MILP. TDVP/RDM es una futura ablación con costos aprendidos, no requisito artificial del planificador.

Suavidad: reutilizar p(u)=10u^3-15u^4+6u^5. En un acento, alpha(k)=p(min((k-s)/r,(s+d-1-k)/r)), con r<= (d-1)/2, fuera del intervalo alpha=0. Los límites son C2 en el interpolante continuo; muestreo y cuantización son discretos. Evitar parpadeo y mantener opción estática. No confundir opacidad con dato numérico.

Gráfica: C18 mantiene índices obligatorios, extremos y error en muestras <= epsilon. El acento se ubica en la coordenada transformada de una muestra original; todos los datos, ejes y fuente permanecen visibles en la tarjeta, sujeto al fade editorial preexistente. No animar valores falsos ni reescalar ejes durante el movimiento. La representación completa de datos se conserva privada.

## Implementación

qaf_video/motion_graphics.py: schedule, chart_plan, accent_alpha, paint_accent, retime_vfx. La ruta communication-preview acepta opciones nuevas. No cambia proyectos sin opciones explícitas. El gráfico mantiene un PNG estático; el renderizador compone un anillo local. Los efectos VFX existentes se reprograman sin alterar geometría, color o tipo.

Ejemplo de campo motion dentro de una entrada graphs del spec (tiempos locales al plano, en cuadros; 24 fps: cue 48 = 2 s):

```json
{"events":[{"id":"peak","sample_index":150,"duration":24,"cue":48,
"starts":[42,48,54],"requires":[]}],"gap":6,"reduced_motion":false}
```

sample_index es índice en JSON fuente registrado, no posición de curva simplificada. Se incorpora a puntos obligatorios. Cada evento exige duración >=3 cuadros. Para vfx_motion, lista de entradas con shot_index, events (event_index en lista VFX original, id, cue, duration, starts, requires), gap y reduced_motion. Cada efecto de ese plano debe programarse explícitamente. No aplica a nuevos hologramas generados neuronalmente. El flag estático elimina solo los acentos/efectos opt-in, no todo el movimiento del video.

```python
from qaf_video.motion_graphics import schedule
events=[dict(id="contexto",cue=24,duration=18,starts=[18,24,30]),
        dict(id="resultado",cue=48,duration=20,starts=[42,48,54],
             requires=["contexto"])]
print(schedule(events,96,gap=6))
```

## Validación y falsación

Tests: comparar DP con búsqueda exhaustiva en 24 fixtures de tres eventos; ciclos/ventanas imposibles, envolvente, conservación de píxeles fuera del acento, puntos originales, retiming de VFX y alternativa estática. Ampliar la prueba existente de MP4 para incluir acento en pico y verificar cambio de píxeles frente a tarjeta estática, integridad de fuente y delivery.

Experimento humano propuesto: A estático, B animación fija, C planificación temporal con iguales animaciones, D C con frontera adaptativa C17, todos con igual voz, fuentes, música, datos, duración y resolución. Preregistrar comprensión de preguntas, tiempo, recuerdo y preferencia; comparar por episodio/oyente, orden aleatorio, no ocultar fallos. Métricas técnicas: error respecto al cue, conflictos, duración de lectura, continuidad, área alterada y tiempo total. No afirmar que disminuir el costo cuadrático aumenta comprensión. Si C no mejora frente a B o fatiga a espectadores, conservar la opción estática o clásica.

## Extensiones sin duplicación

C22: restricciones espaciotemporales de cajas, máscaras y subtítulos (usar las máscaras del manuscrito II y layout audit). C23: animación de diagramas con dependencias, rutas y posiciones estables (reusar m03_scene_graph y compositor). C24: barras, comparativas, incertidumbre y series múltiples (extender C18 preservando escalas, bandas, fuentes y datos). C25: coordinación voz/beat/corte y presupuesto de movimiento global, incluyendo entrenamiento de costos con evaluación ciega. Estos son pendientes, no capacidades implementadas en C21.

No se atribuye novedad de DP o mínimo jerk a QAF ni se reclama ventaja cuántica física. La posible propiedad intelectual está en la integración específica y deberá estudiarse frente al estado del arte y auditarse legalmente antes de divulgar nuevos detalles.
