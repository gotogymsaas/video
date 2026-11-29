# QAF Cinema · Programa BIF IV de implementación

**28 de noviembre de 2026 · 10 manuscritos técnicos, v0.1**

Base inspeccionada: main en f7ef2fa35feaa4e4e14db40bf886492a39919d2a. Continuidad con QAF-BIF IV (BIF-13–16, E13–E18), QAF CSRA y los programas cinematográficos anteriores. Esta colección propone contratos implementables y protocolos de falsación. No contiene entrenamiento GPU ni resultados experimentales cinematográficos nuevos.

| ID | Manuscrito | Dependencias | Primer entregable |
|---|---|---|---|
| C01 | [Motor integrado](C01_motor_integrado.md) | Referencia IV autorizada | Adaptador CPU y tests exactos |
| C02 | [Observación y datos](C02_observacion_datos.md) | Gobernanza y C01 | Selector por valor informacional |
| C03 | [Movimiento y contacto](C03_movimiento_contacto.md) | C02, poses calibradas | Métricas y corrección local |
| C04 | [Dinámica textil](C04_textil.md) | C01, C03, material medido | Fixture Schur y simulación |
| C05 | [Identidad y continuidad](C05_identidad_continuidad.md) | C02, activos autorizados | Memoria reducida y anclas |
| C06 | [Condicionamiento neuronal](C06_condicionamiento_neuronal.md) | C02, C03, C05, GPU para validación generativa | Plan de control compatible LTX |
| C07 | [Compresión y adaptación](C07_compresion_adaptacion.md) | C06, trainer y GPU | Presupuesto de rango y benchmark |
| C08 | [Dirección audiovisual](C08_direccion_render_sonido.md) | C01, C05 | Planificador y muestreo adaptativo |
| C09 | [Reparación localizada](C09_reparacion_local.md) | C03, C05, C06 | Reparación con rollback |
| C10 | [Certificación y orquestación](C10_certificacion_orquestacion.md) | C01–C09 | Controlador, informes y benchmark integrado |

## Ruta de implementación
1. CPU: C01, C02, C03 y C10 (contrato temprano), fixtures y comparación clásica.
2. CPU/híbrida: C04, C05, C08 y C09 en medios autorizados.
3. GPU: C06/C07 y validación neuronal de C09, únicamente después de derechos, particiones, cuota y presupuesto aprobados.
4. C10: evaluación integrada y decisión de promoción a producción.

## Contratos comunes
- Datos: identificadores de activos, máscaras, tiempo, unidades, incertidumbre, permisos, hash y versión. No publicar perfiles privados ni grabaciones.
- Reportes: study_id, git_sha, seed, split_group, method, status, wall_seconds, peak_rss, peak_vram (cuando aplique), métricas y motivos de exclusión/abstención.
- Comparadores: exacto local o clásico fuerte con datos, presupuesto y objetivo iguales; separar contribución representacional de solver y backbone. Incluir control negativo, OOD, ablaciones y resultados desfavorables.
- Gráficas: cada estudio especifica figuras a generar desde CSV de experimentos reales. No producir gráficas de resultados inventados.
- Aceptación: congelar umbrales antes de test; medir intervalos por unidades independientes; revisión humana de calidad y derechos; no atribuir ventajas de métodos estándar exclusivamente a QAF.
- Estado de los diez estudios: PROPOSED. Los ejemplos Python son sugerencias sin ejecución en esta entrega. No alterar los estados del registro de 42 manuscritos ni del software productivo.

## Antecedentes
QAF original (Goenaga, 2025); formalismo tensorial QAF (Bancells, 2026); CSRA, BIF II/III y BIF IV (documentos aportados); [NOTICE](../../../NOTICE.md); [arquitectura cinematográfica](../QAF_FOUNDATION_24_CINEMATIC_RESEARCH.md). La inspiración del trabajo de Chandrasekaran sobre conos nulos es conceptual; las cotas de BIF IV corresponden al modelo computacional de cadenas locales, no a gravedad física. Esta colección no determina titularidad legal ni patentabilidad.
