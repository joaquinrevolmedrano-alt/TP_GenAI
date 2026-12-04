# Hoja de ruta del TP Hornero

Fuente única del estado actual. Última revisión: 03/12/2026. Mati D asume las tareas de Marketing y los avances generales realizados hasta ahora; las tareas futuras quedan sin asignar. `Implementado` no significa validado editorialmente.

| ID | Tarea / criterio de cierre | Estado | Responsable | Evidencia o dependencia |
| --- | --- | --- | --- | --- |
| G-01 | Ignorar secretos, entornos y cachés | Hecho | Mati D | `.gitignore`; `.env` no estaba versionado |
| G-02 | Documentar instalación, arquitectura y trabajo con IA | Hecho | Mati D | README, AGENTS, arquitectura y bitácoras |
| G-03 | Instalar y verificar entorno Windows | Hecho | Mati D | Python 3.12.10, 121 paquetes fijados, `pip check` sin conflictos; ver bitácora |
| G-04 | Acordar responsables, ramas, PR y protección de main | Pendiente | Sin asignar | Flujo propuesto en README; configuración remota no verificada |
| G-05 | Separar y renombrar ejemplos para evitar ejecutar el agente básico por error | Hecho | Mati D | `ejemplos/`; títulos distintos; seis tests y script funcional OK; ver bitácora |
| E1-01 | Tres roles con StateGraph y una ronda de corrección | Hecho | Mati D | Grafo y una corrección verificados en pruebas; Instagram real aprobado tras una corrección |
| E1-02 | RAG persistente y herramientas de historial | Hecho | Mati D | Verificación funcional: PDF, 26 chunks, FAISS, historial temporal y CSV original intacto |
| E1-03 | Pruebas técnicas reproducibles, UI y Groq | Hecho | Mati D | 45 tests OK tras integrar Etapa 2; ambas interfaces, RAG real de 26 chunks y verificación funcional OK; ver bitácora |
| E1-04 | Evaluar cuatro consultas oficiales contra guía y pedido | Hecho | Mati D | Las cuatro recibieron aprobación: Instagram, Email, WhatsApp y Push; evidencia en bitácora del 03/12 |
| E1-05 | Guardar y revisar piezas de entrega | Hecho | Mati D | Se aprobó y guardó el WhatsApp solicitado, con enlace legal pendiente según la decisión de diseño; CSV pasó de 8 a 9 filas |
| E1-06 | Validar largos, hashtags y máximos de emojis con Python | Hecho | Mati D | `etapa1/validaciones.py`; límites y Unicode verificados; 16 tests totales OK |
| E1-07 | Consolidar los ajustes del revisor antes de corregir | Hecho | Mati D | Revisión simple y conjunta contra guía/pedido; controles de formato en Python; las categorías obligatorias se retiraron en E1-09 |
| E1-08 | Unificar las fuentes con prioridad de la guía de marca | Hecho | Mati D | Decisión del usuario: prima la guía; política compartida por los tres roles; acceso anticipado aceptado y descuento inventado rechazado en pruebas reales |
| E1-09 | Retirar restricciones adicionales y mostrar siempre el borrador | Hecho | Mati D | Sin corte previo ni seis categorías; brief sin lista de faltantes; borradores completos y enlace único de WhatsApp; revisión final registrada en bitácora del 03/12 |
| E2-01 | Acordar orquestador, contratos y reutilización de Marketing | Implementado | Sin asignar | Router en `etapa2/agentes.py`; Marketing reutilizado con `etapa2/marketing.py` sin copiar código; contrato de Supply cumplido (ver `etapa2/criterios.md`, 3.1 y 3.2) |
| E2-02 | RAG de políticas RRHH | Implementado | Sin asignar | `etapa2/rag_politicas.py`, `politicas_rrhh.py`; 33 fragmentos e índice FAISS guardado; consulta oficial 2 verificada con Groq real; falta repetir para medir variabilidad (3.5) |
| E2-03 | Entrenar/validar attrition y tools de predicción, interpretación y simulación | Implementado | Sin asignar | Logística (AUC CV 0,777) frente a LightGBM (0,746); consulta oficial 4 verificada con cálculo independiente (118 empleados) y pruebas de regresión (3.5 y 4.2) |
| E2-04 | Entrenar/validar ventas y tools generales | Implementado | Sin asignar | GLM de Poisson (WAPE temporal 0,092) frente a LightGBM (0,118); consultas 6 y 7 verificadas con cálculo independiente (3.6 y 4.2) |
| E2-05 | Agentes SQL empleados/ventas con BD solo lectura | Implementado | Sin asignar | Dos bases SQLite (`rrhh.db`, `supply.db`) abiertas con `mode=ro`, una por área; consultas 3 y 5 y otras dos verificadas con pandas; escrituras rechazadas (3.3) |
| E2-06 | MCP clima y agregación para pronóstico de ventas | Implementado | Sin asignar | `etapa2/clima.py` conecta el MCP real y resume unos 100.000 caracteres en unos 1.100; respaldo en CSV probado (3.6) |
| E2-07 | App única, mínimo privilegio, rechazo fuera de alcance y tiempos | Implementado | Sin asignar | `etapa2/main.py` y orquestador; rechazo decidido en código; mínimo privilegio por base y por tools; tiempos en el detalle. Falta probar la app en el navegador con consultas reales (3.1, 3.3 y 3.4) |
| E2-08 | Ocho consultas oficiales y dos propias con tiempos | Implementado | Sin asignar | Diez consultas con resultado real y tabla de tiempos (4.3); una corrida cada una, falta repetir para medir variabilidad |
| E2-09 | Especialista RRHH que agrupa políticas, SQL empleados y attrition | Implementado | Sin asignar | `etapa2/rrhh.py`: supervisor con tres tools, integrado al orquestador; casos reales incluidos mixto y rechazos (3.4) |
| D-01 | Informe PDF de ambas etapas con diagramas y evidencia | En curso | Sin asignar | Borrador generado en `informe/` (7 páginas de contenido, ambas etapas, dos diagramas, tabla de tiempos del 3/12). Faltan nombres y legajos de la carátula, la revisión del equipo y, si se quiere, un anexo con capturas. Incluye la decisión sobre beneficio no definido |
| D-02 | Empaquetar ambas apps, CSV e informe; excluir secretos/venv | Pendiente | Sin asignar | Probar ambas apps desde sus carpetas |
| D-03 | Confirmar fecha de entrega en campus | Hecho | Sin asignar | Confirmado por el equipo (3/12): la entrega es el 6/12; la fecha del 29/11 del PDF no rige |
| X-01 | A2A | Opcional | Sin asignar | Solo después de cerrar requisitos mínimos |

## Orden sugerido

1. Completar la validación en navegador de Etapa 2 y, si hay tiempo, repetir consultas para medir variabilidad.
2. Consolidar evidencia de ambas etapas y redactar el informe D-01 con diagramas y la decisión documentada sobre datos promocionales pendientes.
3. Empaquetar ambas aplicaciones y el CSV en D-02, excluyendo `.env` y entornos virtuales; probar las dos interfaces.
4. Confirmar y cumplir la fecha de entrega indicada por el equipo.

Al cambiar un estado, enlazar evidencia en la bitácora de la etapa. Evitar duplicar esta tabla en otros documentos.

## Rama actual

`main`: Etapa 1 integrada y cerrada. Próximo trabajo: validación final de Etapa 2, informe D-01 y empaquetado D-02, según prioridades del equipo.
