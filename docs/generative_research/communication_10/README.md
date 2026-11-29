# QAF Communication Intelligence · C11–C20

**29 de noviembre de 2026 · colección de diez manuscritos de implementación**

Base: main en a56b14b33a063d741f11a00a89710118d0900616, PR #13 fusionado. QAF-BIF IV y C01–C10 están incorporados a la rama principal. C11 inicial está implementado y superó 5 pruebas nuevas en Python 3.11 y 3.12 (235 aprobadas, 5 omitidas, 240 descubiertas por versión). C11 ampliado y C12–C20 son propuestas con código numérico de referencia, sin validación perceptual ni integración productiva completa.

| ID | Artículo | Función Python | Próximo puente |
|---|---|---|---|
| C11 | [Presentación multimodal](C11_presentacion_multimodal.md) | plan_joint | C11 existente / planificación |
| C12 | [Composición musical](C12_composicion_musical.md) | voice_leading | Partitura → stems DSP |
| C13 | [Memoria sonora](C13_memoria_sonora.md) | motif_signature, motif_memory | Catálogo de motivos originales |
| C14 | [Música narrativa](C14_musica_narrativa.md) | energy_plan | Energía por sección del DSP |
| C15 | [Prosodia dinámica](C15_prosodia_dinamica.md) | smooth_prosody | Rasgos de voz → guía TTS |
| C16 | [Voz contextual](C16_voz_contextual.md) | voice_candidates | Qwen3-TTS + ASR autorizado |
| C17 | [Atención visual](C17_atencion_visual.md) | select_visual | Tarjetas y dependencias |
| C18 | [Gráficos científicos](C18_graficos_cientificos.md) | simplify_series | Activos gráficos trazables |
| C19 | [Tipografía](C19_tipografia.md) | typography_choice | Cajas reales y contraste |
| C20 | [Integración y certificación](C20_integracion_certificacion.md) | review_gate, demo_research | Orquestación y evaluación humana |

## Código y reproducción

```bash
python -m pip install .
python -m unittest discover -s tests -p 'test_communication_research.py' -v
python -m qaf_video.communication_research --seed 22 --out /ruta/privada/communication-report.json
```

El laboratorio ejecuta diez referencias numéricas con fixtures sintéticos independientes; no es un único generador audiovisual. Para render real de revisión, utilizar la ruta ya incorporada de C11:
```bash
python -m qaf_video.bif_engine presentation-preview /ruta/privada/project.json --out /ruta/privada/revision --profile proxy
```
Requiere proyecto canónico, voz autorizada WAV, activos con hashes y FFmpeg. No modifica originales.

## Secuencia de implementación
1. Música (C12–C14): representación simbólica, conexión a síntesis y mezcla medida, evaluación ciega.
2. Voz (C15–C16): medición de prosodia, candidatos, ASR y audición. No modificar voz original automáticamente.
3. Visual (C17–C19): dependencias, datos originales, límites de lectura y contraste.
4. Integración (C11/C20): plan conjunto, costos comparables, abstención y puertas humanas.

## Convenciones de evidencia
- Código de referencia no equivale a módulo de producción. DP, PCA, interpolación, métricas y búsqueda discreta son métodos clásicos; la posible innovación está en su coordinación adaptativa y deberá demostrarse frente a baselines con iguales observaciones.
- Los costos unarios y las utilidades visuales suministrados al código son proxies netos calibrables, no medidas humanas ni resultados de entrenamiento.
- No se afirma ventaja física cuántica. La ruta BIF–TDVP–RDM–QUBO de C01 es un comparador experimental futuro para decisiones audiovisuales aprendidas, no se fuerza en problemas que DP resuelve exactamente.
- No usar datos privados ni publicar grabaciones, voces, pesos, fuentes tipográficas ni materiales sin permisos. No autoaprobar una entrega.
- Cada artículo incluye gráficas previstas y criterios de falsación. No se inventan resultados experimentales.
