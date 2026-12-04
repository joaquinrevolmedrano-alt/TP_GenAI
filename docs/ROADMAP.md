# Hoja de ruta del TP Hornero

Fuente única del estado actual. Última revisión: 03/12/2026. Mati D asume las tareas de Marketing y los avances generales realizados hasta ahora; las tareas futuras quedan sin asignar. `Implementado` no significa validado editorialmente.

| ID | Tarea / criterio de cierre | Estado | Responsable | Evidencia o dependencia |
| --- | --- | --- | --- | --- |
| G-01 | Ignorar secretos, entornos y cachés | Hecho | Mati D | `.gitignore`; `.env` no estaba versionado |
| G-02 | Documentar instalación, arquitectura y trabajo con IA | Hecho | Mati D | README, AGENTS, arquitectura y bitácoras |
| G-03 | Instalar y verificar entorno Windows | Hecho | Mati D | Python 3.12.10, 121 paquetes fijados, `pip check` sin conflictos; ver bitácora |
| G-04 | Acordar responsables, ramas, PR y protección de main | Pendiente | Sin asignar | Flujo propuesto en README; configuración remota no verificada |
| G-05 | Separar y renombrar ejemplos para evitar ejecutar el agente básico por error | Hecho | Mati D | `ejemplos/`; títulos distintos; seis tests y script funcional OK; ver bitácora |
| E1-01 | Tres roles con StateGraph y una ronda de corrección | Hecho | Mati D | Grafo y una corrección verificados en pruebas; Instagram real aprobó tras una corrección |
| E1-02 | RAG persistente y herramientas de historial | Hecho | Mati D | Verificación funcional: PDF, 26 chunks, FAISS, historial temporal y CSV original intacto |
| E1-03 | Pruebas técnicas reproducibles, UI y Groq | Hecho | Mati D | 44 tests OK; verificación funcional posterior a los cambios, con ambas interfaces y RAG |
| E1-04 | Evaluar cuatro consultas oficiales contra guía y pedido | Hecho | Mati D | Las cuatro recibieron aprobación: Instagram, Email, WhatsApp y Push; duraciones y evidencia en bitácora del 03/12 |
| E1-05 | Guardar y revisar piezas de entrega | Hecho | Mati D | Se aprobó y guardó el WhatsApp solicitado, con enlace legal pendiente según la decisión de diseño; CSV pasó de 8 a 9 filas |
| E1-06 | Validar largos, hashtags y máximos de emojis con Python | Hecho | Mati D | `etapa1/validaciones.py`; límites y Unicode verificados; 16 tests totales OK |
| E1-07 | Consolidar los ajustes del revisor antes de corregir | Hecho | Mati D | Revisión contra guía/pedido; controles de formato en Python; las categorías obligatorias se retiraron en E1-09 |
| E1-08 | Unificar las fuentes con prioridad de la guía de marca | Hecho | Mati D | Decisión del usuario: prima la guía; política compartida por los tres roles; acceso anticipado aceptado y descuento inventado rechazado en pruebas reales |
| E1-09 | Retirar restricciones adicionales y mostrar siempre el borrador | Hecho | Mati D | Sin corte previo ni seis categorías; brief sin lista de faltantes; borradores completos y enlace único de WhatsApp; revisión final registrada en bitácora del 03/12 |
| E2-01 | Acordar orquestador, contratos y reutilización de Marketing | Propuesto | Sin asignar | `docs/ARQUITECTURA.md`; resolver imports sin duplicar código |
| E2-02 | RAG de políticas RRHH | Pendiente | Sin asignar | Manual provisto |
| E2-03 | Entrenar/validar attrition y tools de predicción, interpretación y simulación | Pendiente | Sin asignar | `empleados.csv`; definir partición y métrica |
| E2-04 | Entrenar/validar ventas y tools generales | Pendiente | Sin asignar | `ventas.csv`; separar temporalmente entrenamiento y validación |
| E2-05 | Agentes SQL empleados/ventas con BD solo lectura | Pendiente | Sin asignar | SQLDatabaseToolkit; verificar rechazo de escritura |
| E2-06 | MCP clima y agregación para pronóstico de ventas | Pendiente | Sin asignar | CSV alternativo solo con explicación del intento MCP |
| E2-07 | App única, mínimo privilegio, rechazo fuera de alcance y tiempos | Pendiente | Sin asignar | Depende de especialistas y orquestador |
| E2-08 | Ocho consultas oficiales y dos propias con tiempos | Pendiente | Sin asignar | Medición real de punta a punta |
| D-01 | Informe PDF de ambas etapas con diagramas y evidencia | Pendiente | Sin asignar | Máximo 10 páginas sin carátula; anexo opcional hasta 5. Explicar que el placeholder fue una decisión revisada y aprobada, no una omisión: texto listo en bitácora E1-04 · D-01 |
| D-02 | Empaquetar ambas apps, CSV e informe; excluir secretos/venv | Pendiente | Sin asignar | Probar ambas apps desde sus carpetas |
| D-03 | Confirmar fecha de entrega en campus | Pendiente | Sin asignar | PDF contradice 29/11 con tabla hasta 6/12 sin descuento |
| X-01 | A2A | Opcional | Sin asignar | Solo después de cerrar requisitos mínimos |

## Orden sugerido

1. Completar la validación en navegador de Etapa 2 y, si hay tiempo, repetir consultas para medir variabilidad.
2. Consolidar evidencia de ambas etapas y redactar el informe D-01 con los diagramas y la decisión documentada sobre beneficios pendientes.
3. Empaquetar ambas aplicaciones y el CSV en D-02, excluyendo `.env` y entornos virtuales; probar las dos interfaces.
4. Confirmar y cumplir la fecha de entrega indicada por el equipo.

Al cambiar un estado, enlazar evidencia en la bitácora de la etapa. Evitar duplicar esta tabla en otros documentos.

## Rama actual

`feat/e1-04-evaluacion-marketing`: implementación y evaluación de Etapa 1 completas en el árbol local. Integrar esta rama antes de iniciar la siguiente tarea del roadmap.
