# Hornero · Bitácora de la Etapa 2

Bitácora de la Etapa 2 (orquestador, RRHH y Supply chain). Reúne en un solo documento lo que antes estaba en tres bitácoras de trabajo (RRHH, Supply e integración). El estado vigente de cada tarea y los responsables están en `../../docs/ROADMAP.md`; acá va la historia y el porqué de las decisiones. Rama de trabajo: `Etapa2_RRHH`. Responsables: sin asignar.

Convenciones: *prueba simulada* usa un modelo o servicio falso; *prueba real* usa Groq, el MCP de clima o los datos reales; *cálculo independiente* es un recálculo aparte (pandas sobre los CSV y el modelo guardado) que no pasa por el código que se prueba; *evaluación editorial* es la calidad del texto de Marketing, que acá no se evaluó.

## Índice

1. [Resumen](#1-resumen)
2. [Cronología](#2-cronología)
3. [Decisiones de diseño vigentes](#3-decisiones-de-diseño-vigentes)
4. [Verificación y resultados](#4-verificación-y-resultados)
5. [Registro de errores y correcciones](#5-registro-de-errores-y-correcciones)
6. [Límites conocidos](#6-límites-conocidos)
7. [Historia superada: Supabase](#7-historia-superada-supabase)
8. [Notas para integrar con la Etapa 1](#8-notas-para-integrar-con-la-etapa-1)
9. [Material para el informe](#9-material-para-el-informe)

## 1. Resumen

Un único asistente, "Hornero" (`etapa2/main.py`, Streamlit), con un orquestador que delega en tres áreas: Marketing (el flujo de la Etapa 1, reutilizado sin copiarlo), Recursos Humanos y Supply chain. Todas las tareas E2-01 a E2-09 están implementadas y probadas con Groq real; "implementado" no significa validado editorialmente.

```text
Usuario ─► main.py ─► agentes.responder() ─► Router (1 llamada al modelo, salida estructurada)
                                              ├─ Marketing ─► etapa1 (StateGraph), vía marketing.py
                                              ├─ RRHH (supervisor) ─┬─ Manual de políticas: RAG con FAISS
                                              │                     ├─ Empleados: agente SQL sobre rrhh.db (solo lectura)
                                              │                     └─ Attrition: modelo + tools (predecir, interpretar, simular)
                                              ├─ Supply (supervisor) ─┬─ Ventas: agente SQL sobre supply.db (solo lectura)
                                              │                       └─ Modelo de ventas + clima por MCP (con respaldo en CSV)
                                              └─ ninguna ─► rechazo fijo decidido por el código
```

**Agentes, tools y datos de cada uno.**

| Agente | Datos a los que accede | Tools | Archivos |
| --- | --- | --- | --- |
| Router | ninguno | ninguna (salida estructurada) | `agentes.py` |
| Marketing | guía de marca y historial (Etapa 1) | las de la Etapa 1 | `marketing.py` → `etapa1/` |
| Supervisor RRHH | ninguno directo | `politicas_rrhh`, `datos_empleados`, `modelo_attrition` | `rrhh.py` |
| Políticas RRHH | manual de políticas (PDF) | `consultar_manual_rrhh` | `rag_politicas.py`, `politicas_rrhh.py` |
| SQL empleados | tabla `empleados` en `rrhh.db` | `sql_db_query` (de `SQLDatabaseToolkit`) | `sql_empleados.py` |
| Attrition | modelo guardado y empleados | `predecir_renuncia`, `interpretar_modelo`, `simular_escenario` | `attrition.py`, `analisis_attrition.py` |
| Supervisor Supply | ninguno directo | `datos_ventas`, `modelo_ventas` | `supply.py` |
| SQL ventas | tabla `ventas` en `supply.db` | `sql_db_query` | `sql_ventas.py` |
| Modelo de ventas | modelo guardado, histórico y pronóstico de clima | `predecir_ventas`, `interpretar_modelo_ventas`, `simular_escenario_ventas`, `pronosticar_ventas_proxima_semana` | `prediccion_ventas.py`, `analisis_ventas.py`, `clima.py` |

**Cómo cubre cada requisito de la consigna.**

| Requisito | Cómo se cubre | Sección |
| --- | --- | --- |
| Un único punto de entrada que delegue | `agentes.responder()` con router | 3.1 |
| Estructura distinta de la Etapa 1 | delegación por área en lugar de secuencia fija | 3.1 |
| Reutilizar Marketing como un área | adaptador `marketing.py` | 3.2 |
| RAG sobre el manual de RRHH | 33 fragmentos por estructura, índice FAISS guardado | 3.5 |
| Dos modelos de ML con predecir, interpretar y simular | logística (attrition) y GLM de Poisson (ventas) | 3.5, 3.6 |
| Tools lo más generales posible | una sola tool de simulación por modelo | 3.5, 3.6 |
| Agentes SQL sobre empleados y ventas, base en solo lectura | SQLite por área con `mode=ro` | 3.3 |
| MCP de clima para prever ventas | `clima.py` con `MultiServerMCPClient` | 3.6 |
| Mínimo privilegio y rechazo fuera de alcance | un archivo de base por área, tools por agente, rechazo en código | 3.3, 3.4, 3.1 |
| Tiempo de respuesta en el detalle y tabla | paso «Tiempo de respuesta» y tabla de 10 consultas | 4.3 |
| A2A (opcional) | no se hizo | — |

**Pendiente de la Etapa 2 (no técnico o dependiente de otros):** que la Etapa 1 resuelva el guardado de piezas en `contenidos_aprobados.csv` (E1-05); repetir las consultas para medir la variabilidad de tiempos; probar en Windows; el informe PDF y el zip de entrega.

## 2. Cronología

| Fecha | Qué pasó | Sección |
| --- | --- | --- |
| 26/11 | Propuesta inicial del equipo: orquestador con especialistas Marketing, RRHH y Supply, delegación por área | 3.1 |
| 27/11 | Rama `Etapa2_RRHH`; entorno Python con `pyenv`; se elige Supabase para las tablas (luego descartado) | 7 |
| 27/11 | Agente SQL de empleados; RAG de políticas; modelo y tools de attrition; especialista de RRHH | 3.3, 3.5 |
| 29/11 | Supply: exploración y modelo de ventas; clima por MCP; tools y agentes de ventas | 3.6 |
| 29/11 | Orquestador, app y adaptador de Marketing; Supply conectado al orquestador | 3.1, 3.2 |
| 29/11 | Cambio de Supabase a SQLite, una base por área; se quita el revisor de consultas del toolkit | 3.3 |
| 29/11 | Diez consultas por el orquestador con tabla de tiempos | 4.3 |
| 29/11 | Segundo `pull` de Etapa 1; falla del adaptador por imports tardíos y corrección | 3.2, 5 |
| 29/11 | Script de verificación de Etapa 2 y pruebas automáticas | 4.1 |
| 29/11 | Limpieza del código y módulo común `comun.py` | 3.7 |

## 3. Decisiones de diseño vigentes

### 3.1 Orquestador: router y delegación por área (E2-01, E2-07)

Un router con una sola llamada al modelo (`openai/gpt-oss-20b`, salida estructurada) lee la consulta y devuelve, para cada área, la parte que le corresponde o `null`. El código ejecuta a los especialistas en el orden marketing, rrhh, supply y devuelve su respuesta sin reescribirla; si intervienen varias áreas, las respuestas se concatenan con un encabezado por área. Si las tres vienen en `null`, **el código** responde con un mensaje fijo de rechazo: el rechazo no depende de que el modelo se anime a negarse.

`responder(pregunta)` devuelve `{"respuesta", "detalle"}`: la ruta elegida, los pasos de cada especialista prefijados con su área y un último paso «Tiempo de respuesta» (por área y total, con `time.perf_counter()`). La app lo muestra en el desplegable de detalle. Un error del proveedor (límite de uso de Groq, por ejemplo) se informa con un mensaje explícito y no se rellena con contenido inventado.

*Por qué es distinta de la Etapa 1.* La Etapa 1 es una secuencia fija de tres roles con un StateGraph. Acá no todas las consultas pasan por los mismos pasos: el número de llamadas al modelo depende de la consulta (0,4 s si se rechaza, decenas de segundos si interviene el agente de attrition).

*Alternativas descartadas.*
- Un orquestador con las áreas como tools (patrón supervisor de la Clase 4): agrega una llamada para decidir y otra para redactar, y esa redacción puede alterar cifras que el especialista ya verificó. Con router la respuesta pasa intacta.
- Ejecutar las áreas en paralelo: acortaría las consultas de varias áreas, pero con el límite de 8.000 tokens por minuto de Groq agravaría los errores 429.
- Un clasificador distinto del modelo que responde: no se justifica; el router tarda entre 0,4 y 0,6 s.

*Contrato con Supply.* El orquestador importa `etapa2/supply.py` y usa `consultar_supply(pregunta) -> {"respuesta", "detalle"}`; si el módulo falta, responde que Supply no está disponible (cubierto por una prueba que fuerza el `ImportError`).

### 3.2 Reutilización de Marketing sin copiar código (E2-01)

El problema: la Etapa 1 importa `tools`, `validaciones` y `rag_guia` con esos nombres a secas (a veces dentro de una función, en el momento de usarla), y la Etapa 2 tiene su propio `tools.py` y `agentes.py`. `marketing.py` lo resuelve así:

- Los nombres de módulo se calculan **listando las carpetas** `etapa1/` y `etapa2/`, no con una lista fija: un módulo nuevo de la Etapa 1 queda cubierto solo.
- Los módulos de la Etapa 1 cuyo nombre no existe en la Etapa 2 (`rag_guia`, `validaciones`) se cargan al inicio y quedan disponibles para los imports tardíos.
- Los que chocan (`tools`, `agentes`) se guardan aparte y se **intercambian durante cada llamada a Marketing** (con `etapa1/` temporalmente en la ruta) y se restauran al terminar. Un candado evita que dos consultas simultáneas mezclen los intercambios.

*Alternativa descartada:* dejar `etapa1/` permanentemente en `sys.path`, que haría que `import tools` en la Etapa 2 resolviera al módulo equivocado según el orden. El primer diseño (cargar y quitar la ruta) falló en la práctica; ver el error 8 en la sección 5.

### 3.3 Datos y agentes SQL: SQLite, una base por área (E2-05)

**Decisión.** Dos bases SQLite locales: `etapa2/rrhh.db` con la tabla `empleados` (2.000 filas, 252 KB) y `etapa2/supply.db` con `ventas` (7.200 filas, 668 KB). `db.crear_base()` las construye solas desde `datos/etapa2/*.csv` la primera vez que se usan y las regenera si el CSV es más nuevo (se arma en un archivo temporal y se reemplaza de una vez). Quedan fuera de Git porque son regenerables.

**Por qué.** La puesta en marcha de la consigna solo pide poner `GROQ_API_KEY` en el `.env`, y la entrega pide un zip **sin** el `.env`: con una base en la nube, quien corrija no tendría credenciales y los dos agentes SQL fallarían. Con SQLite alcanza con la clave de Groq. Los detalles de la base anterior están en la sección 7.

- *Solo lectura a nivel de conexión.* Los agentes abren el archivo con `mode=ro`: `DELETE`, `DROP TABLE` y `CREATE TABLE` fallan con «attempt to write a readonly database». La ruta se pasa con `as_uri()`, que codifica los espacios y funciona igual en Windows y macOS.
- *Mínimo privilegio por archivo.* La base de RRHH no contiene la tabla `ventas` y viceversa (`no such table: ventas`). No hay un usuario con permisos que pueda configurarse mal.
- *`semana` como texto AAAA-MM-DD,* porque SQLite no tiene tipo fecha; se filtra con `strftime('%Y', semana)`, y el prompt del agente de ventas lo indica.

**El agente SQL.** `create_agent` con `SQLDatabaseToolkit` sobre una sola tabla. El esquema se carga en el prompt desde el código y el agente recibe **solo** la tool `sql_db_query`. El toolkit trae además `sql_db_query_checker`, que pide una llamada extra al modelo por consulta y llegó a repetirse 6 veces en una sola pregunta (42 y 45 s por consulta); sin esa tool y con el esquema en el prompt, las consultas pasaron a tardar de 0,9 a 1,7 s con los mismos resultados correctos. La consigna pide un agente que escriba SQL con `SQLDatabaseToolkit`, y eso se mantiene. El prompt fija `SELECT` únicamente, no inventar cifras y las definiciones del dominio (`renuncio` vale 'Si' o 'No', sin tilde).

**Alternativas descartadas:** mantener Supabase (no reproducible para quien corrige); Supabase con SQLite de respaldo (dos caminos y dos dialectos para mantener); Postgres local con Docker (exige instalar un servicio fuera de `pip install`); SQLite en memoria (reconstruye los datos en cada reinicio de Streamlit y no deja un archivo inspeccionable); una tool por tipo de pregunta (la consigna lo desaconseja).

### 3.4 Supervisores de área (RRHH y Supply)

Cada área tiene un agente supervisor con tools que envuelven a sus subagentes (patrón de orquestador con subagentes de la Clase 4). El supervisor **no tiene acceso directo** a datos ni a documentos, solo a las tools de su área: las de RRHH son `politicas_rrhh`, `datos_empleados` y `modelo_attrition`; las de Supply, `datos_ventas` y `modelo_ventas`. El prompt exige **una sola llamada por fuente** (si varias partes de la pregunta son de la misma fuente, se mandan juntas) y limita el alcance a temas del área. Los pasos de cada subagente se suman al detalle con el prefijo de su origen (por ejemplo «Datos empleados › SQL empleados · sql_db_query») y un primer paso «RRHH › delegación».

*Alternativas descartadas:* un único agente con todas las tools sueltas (más de ocho tools, y un modelo de 20.000 millones de parámetros elige peor con tantas; además mezclaría en un contexto el SQL con el manual); un clasificador que ejecute un solo subagente (más rápido pero no resuelve las preguntas que mezclan fuentes). Costo asumido: el supervisor agrega al menos dos llamadas al modelo por consulta.

### 3.5 RRHH (E2-02, E2-03)

**Manual de políticas (RAG).** El manual tiene 3 páginas. Se parte por estructura y no por ventanas fijas (que cortarían los montos de su concepto): una subsección (1.1 a 6.4) por fragmento, una viñeta por beneficio y una fila por licencia (la tabla se lee con `pdfplumber` y cada fila lleva sus encabezados). Cada fragmento empieza con el título de su sección. Resultado: **33 fragmentos** (8 de licencias, 6 de beneficios, 4 de código de conducta). Índice con el mismo patrón que la Etapa 1: modelo `paraphrase-multilingual-MiniLM-L12-v2`, `IndexFlatIP` con vectores normalizados, guardado en `etapa2/indices/<firma>/` con una firma que depende del PDF, el modelo y el código (primera construcción con descarga del modelo: unos 75 s). Con 4 fragmentos por consulta, la consulta oficial 2 completa recupera en los puestos 1 y 2 las secciones 1.2 (días remotos) y 2.1 (internet).

*Evidencia obligatoria.* El agente `politicas_rrhh.py` recibe, junto con la pregunta, los fragmentos que el código buscó con la pregunta completa; conserva la tool `consultar_manual_rrhh` para búsquedas adicionales. Así se evita que el modelo afirme que «el manual no menciona» algo que no buscó (error 3 de la sección 5). El prompt exige responder solo con los fragmentos, citar la sección y derivar a RRHH (portal «Mi Hornero» o `personas@hornero.com.ar`) cuando el manual no cubre el tema.

**Modelo de attrition.** Predice la probabilidad de que un empleado renuncie (`renuncio = 'Si'`) con los 2.000 empleados (sin nulos ni ids duplicados; tasa de renuncia 28,3 %, 566 de 2.000). La renuncia sube con las horas extra, los meses sin aumento y la distancia, y baja con el clima laboral, el sueldo respecto del mercado y las capacitaciones: por ejemplo, la tasa es de 52,6 % con un sueldo más de 20 puntos bajo el mercado contra 12,7 % con más de 10 puntos sobre el mercado, y de 50,8 % con clima hasta 2,5 contra 7,7 % con clima mayor a 4,5. Variables: 8 numéricas (antigüedad, sueldo respecto del mercado, meses sin aumento, horas extra, distancia, última evaluación, capacitaciones, clima) y 4 categóricas (área, centro, nivel, modalidad). Se excluye `id_empleado` y se excluye `sueldo_bruto`: está relacionado con `sueldo_vs_mercado_pct` y, si el modelo usara ambas, simular un cambio de sueldo daría resultados incoherentes porque habría que mover las dos a la vez; además no aporta (ROC AUC 0,7772 sin ella y 0,7766 con ella).

*Regla de decisión, fijada antes de ver resultados:* partición estratificada 80/20 (semilla 42, el 20 % queda como prueba final); con el 80 % se compara por validación cruzada de 5 pliegues; gana el mayor ROC AUC medio y, si la diferencia es menor a 0,005, la regresión logística por interpretabilidad; la prueba final no interviene en la elección; el elegido se reentrena con los 2.000 empleados. No hay variable de fecha, así que la partición es aleatoria.

| Modelo | AUC (CV) | PR-AUC (CV) | Log-loss (CV) | Brier (CV) | AUC (prueba) |
| --- | --- | --- | --- | --- | --- |
| Regresión logística | 0,7772 (±0,035) | 0,609 | 0,4915 | 0,1612 | 0,8142 |
| LightGBM | 0,7459 (±0,027) | 0,545 | 0,5232 | 0,1735 | 0,8010 |

**Decisión: regresión logística.** Gana en todas las métricas de validación cruzada (0,031 más de ROC AUC) y en la prueba final. Para comprobar que LightGBM no perdía por una configuración desafortunada se probaron tres variantes más chicas (AUC de 0,757, 0,761 y 0,748): ninguna supera a la logística. Interpretamos que los patrones del archivo (sintético, según la consigna) son casi lineales, por eso los árboles no aportan. El modelo guardado (`modelos/attrition.joblib`, 5 KB) está versionado para que la app corra sin reentrenar.

**Tools de attrition (`attrition.py`).** Tres, una por capacidad que pide la consigna, y las tres leen el modelo y los empleados una sola vez.
- `predecir_renuncia(id_empleado)`: probabilidad, si está en riesgo (>= 0,5) y los tres factores que más la aumentan, medidos reemplazando cada variable por el valor típico de la población.
- `interpretar_modelo()`: importancia por permutación (caída del ROC AUC al desordenar la variable, 10 repeticiones) y sentido (puntos porcentuales de probabilidad por desvío estándar en las numéricas; efecto de asignar cada categoría a todos en las categóricas). Se hizo así, y no con los coeficientes de la logística, para que las tools sigan sirviendo si el modelo cambia.
- `simular_escenario(variable, cambio, tipo, tope, umbral, filtro_columna, filtro_valor)`: **una sola tool para toda simulación**, como pide la consigna. `tipo` es absoluto o porcentual; `tope` limita hasta dónde se mueve la variable sin tocar a quien ya lo superó («acercar el sueldo 10 puntos al mercado» es `sueldo_vs_mercado_pct`, cambio 10, tope 0); el resultado se recorta al rango observado; el filtro limita a un grupo. Devuelve empleados modificados, en riesgo antes y después, cuántos dejan y cuántos pasan a estarlo, y renuncias esperadas (suma de probabilidades). Se reportan ambas medidas porque «en riesgo» depende del umbral y la suma no. «En riesgo» (probabilidad >= 0,5) es una convención del equipo. Rechaza `tipo='porcentual'` sobre `sueldo_vs_mercado_pct` (error 4 de la sección 5).

**Lo que dice el modelo (ROC AUC 0,777).** Orden por importancia: clima laboral, sueldo respecto del mercado, meses sin aumento, horas extra, capacitaciones, antigüedad, área, distancia, centro, evaluación, nivel y modalidad. Más clima (−8,2 pp por desvío), más sueldo frente al mercado (−7,9 pp), más capacitaciones (−4,3 pp), más antigüedad (−3,9 pp) y mejor evaluación (−2,0 pp) reducen la renuncia; más meses sin aumento (+8,7 pp), más horas extra (+6,9 pp) y más distancia (+3,0 pp) la aumentan. Por área, Atención al cliente suma +8,9 pp y Administración y Finanzas resta 4,2 pp. La modalidad casi no aporta una vez controlado el resto: aunque en bruto el trabajo presencial renuncia más, lo explican el área y el centro.

### 3.6 Supply chain (E2-04, E2-05, E2-06)

El equipo había dicho que se encargaría de Supply, pero pidió terminar la Etapa 2 completa desde esta rama. Todo lo de Supply está en archivos propios; el orquestador solo exige `supply.py` con `consultar_supply`.

**Datos.** `ventas.csv`: 7.200 filas = 200 semanas (2023-01-02 a 2026-10-26) × 6 regiones (AMBA, Centro, Cuyo, Litoral, NOA, Patagonia) × 6 categorías (Aires acondicionados, Calefacción, Cocina, Electro, Jardín, Muebles), sin nulos y con 3 semanas con 0 unidades. El clima varía por región y semana; el precio del cobre es único por semana. Una exploración con un modelo log-lineal por categoría (R² de 0,94 a 0,97) mostró que la temperatura sube las ventas de Aires acondicionados (+16,9 % por °C) y Jardín (+5,9 %) y baja las de Calefacción (−15,9 %), que Cocina y Muebles casi no reaccionan, y que el cobre pesa en Aires (−10,7 % por desvío estándar) y Electro (−9,5 %): eso motiva una pendiente propia por categoría. Se predicen las unidades por semana, región y categoría a partir de las cinco variables que nombra la consigna; no se agrega mes ni semana del año, porque para pronosticar la semana próxima basta el pronóstico del clima.

**Modelo de ventas.** *Regla fijada antes de ver resultados:* validación **temporal** (mezclar semanas filtraría el futuro al pasado); las últimas 40 semanas quedan como prueba final y con las 160 anteriores se hace validación expansiva de 3 pliegues (entrena con las primeras 100, 120 y 140 semanas y valida en las 20 siguientes); métrica WAPE (suma de errores absolutos sobre unidades vendidas, en lugar de MAPE, porque hay semanas con muy pocas unidades); gana el menor WAPE medio y, si dos quedan a menos de 2 % de diferencia relativa, el más simple (por interpretabilidad y porque un modelo lineal en el logaritmo extrapola ante un cobre fuera de lo observado, algo que un árbol no hace); la prueba final no interviene en la elección; el elegido se reentrena con las 200 semanas.

| Modelo | WAPE (CV) | WAPE (prueba) | MAE (prueba) | R² (prueba) |
| --- | --- | --- | --- | --- |
| Promedio histórico (referencia) | 0,2436 | 0,2105 | 52,3 | 0,918 |
| GLM de Poisson | 0,0923 | 0,0916 | 22,8 | 0,980 |
| GLM de Poisson cuadrático | 0,0925 | 0,0917 | 22,8 | 0,980 |
| LightGBM (objetivo de Poisson) | 0,1176 | 0,0991 | 24,6 | 0,977 |

**Decisión: GLM de Poisson** (una serie por categoría y región y pendientes propias por categoría para temperatura, lluvia y cobre). Gana con ventaja clara sobre LightGBM y sobre el promedio; el cuadrático empata, así que por la regla queda el simple. Por categoría, el error en la prueba va de 7,8 % (Electro) a 11,1 % (Jardín), mientras que el promedio histórico falla casi por completo en las categorías sensibles al clima (98 % en Aires acondicionados, 60 % en Calefacción). Modelo guardado en `modelos/ventas.joblib`.

**Clima por MCP (E2-06).** `clima.py` conecta `mcp_weather_server` con `MultiServerMCPClient` (configuración de la consigna, transporte stdio). De sus 8 tools sirve `get_weather_byDateTimeRange(city, start_date, end_date)`. Cada llamada devuelve 168 filas horarias en unos 100.000 caracteres, con un texto de instrucciones mezclado con un JSON: el código extrae el JSON, agrupa por día y calcula la temperatura media (promedio de las medias diarias) y la lluvia (suma de la semana), de modo que el LLM recibe un resumen de 1.148 caracteres (para Mendoza). Cada llamada tarda unos 2 s.
- *La semana que viene* es de lunes a domingo de la semana siguiente a hoy (si hoy es domingo 29/11, del 30/11 al 6/12), porque las semanas de `ventas.csv` empiezan en lunes.
- *Ciudad por región:* la misma ciudad principal que trae `pronostico_clima.csv` (AMBA: Buenos Aires, Centro: Córdoba, Cuyo: Mendoza, Litoral: Rosario, NOA: San Miguel de Tucumán, Patagonia: Neuquén).
- *Respaldo con `pronostico_clima.csv` solo si el MCP falla,* y la respuesta lo dice con el tipo de error y avisa que las fechas son las del archivo. Se descartó usar siempre el CSV (la consigna lo permite solo si no se logra conectar el MCP, y acá sí se logró) o caer al CSV en silencio, que presentaría datos viejos como pronóstico actual.
- No se cargó `pronostico_clima.csv` en una base: la alternativa de la consigna es una tool que lo lea, y una tabla no aportaba nada.

**Tools del modelo de ventas (`prediccion_ventas.py`).** Cuatro, y todas cargan el modelo y el histórico una sola vez.
- `predecir_ventas(categoria, region, temperatura, lluvia, cobre)`.
- `interpretar_modelo_ventas()`: cambio porcentual de las ventas de cada categoría ante +1 °C, +10 mm de lluvia y +10 % del cobre, medido con el modelo sobre las últimas 52 semanas. Se muestra el efecto por categoría y no un ranking global porque las categorías reaccionan en sentidos opuestos y una importancia global las promediaría y las ocultaría.
- `simular_escenario_ventas(variable, cambio, tipo, categoria, region)`: **una sola tool general**. Compara sobre las últimas 52 semanas (un año completo, para que el resultado no dependa de una estación) y devuelve, por categoría, las unidades semanales antes y después y la variación. Marca `valores_fuera_del_rango_historico` cuando el escenario sale de lo observado.
- `pronosticar_ventas_proxima_semana(region, categoria)`: obtiene el clima de la semana próxima con `clima.py`, toma el último precio del cobre observado y predice. El cobre no tiene pronóstico: se declara como supuesto en cada respuesta. Se descartó pedirle al LLM que consulte el clima y arme la predicción, porque son dos pasos con números intermedios que el modelo podría copiar mal.

Lo que dice el modelo: Aires acondicionados +18,5 % por °C y −15,6 % por +10 % de cobre; Calefacción −14,8 % por °C; Electro −13,0 % por +10 % de cobre; Jardín +6,2 % por °C y −11,6 % por +10 mm de lluvia; Cocina y Muebles casi sin efecto.

**Agentes de Supply.** `analisis_ventas.py` es un agente con las cuatro tools (su prompt fija cómo traducir un pedido a variable, cambio y tipo, y exige declarar la fuente del clima y el supuesto del cobre); `sql_ventas.py`, el agente SQL de la sección 3.3; y `supply.py`, el supervisor de la sección 3.4.

### 3.7 Código común y limpieza

Se buscó código sin uso con `ruff` y `vulture`: se eliminaron 4 imports sin uso, un `rename` que no hacía nada en `clima.py` y una variable sin uso en `db.py`. Los avisos restantes de `vulture` son falsos positivos (los campos `rrhh` y `supply` de `Ruta` se leen con `getattr`, y `transform` es la API de scikit-learn). `etapa2/tools.py` queda como catálogo de las tools por área: nadie lo importa, pero la consigna pide que cada etapa tenga su `tools.py`.

La duplicación real se concentró en `comun.py`: el modelo de Groq estaba construido 8 veces (`crear_llm`), el manejo de errores del proveedor 3 veces (`error_del_proveedor`), el armado de los pasos del detalle 5 veces (`llamadas_a_tools`) y los dos agentes SQL y los dos supervisores eran casi idénticos (`crear_agente_sql`, `consultar_sql` y `consultar_con_supervisor`). `sql_empleados.py` y `sql_ventas.py` quedaron con su prompt y dos funciones finas; `rrhh.py` y `supply.py`, con su prompt y sus tools. El comportamiento no cambió (ver 4.4).

## 4. Verificación y resultados

### 4.1 Pruebas automáticas y script de verificación

- `python -m unittest discover -s tests` pasa **24 casos** en la suite del repo. Las pruebas de la Etapa 2 (`tests/casos_etapa2.py`, **43 casos**) corren en un proceso aparte desde `tests/test_etapa2.py`, porque ambas etapas comparten nombres de módulo (`agentes`, `tools`). Son simuladas, sin Groq: orquestador (una área devuelve su respuesta intacta, dos áreas reciben cada una su parte, rechazo sin llamar especialistas, pasos y tiempos, Supply ausente, error 429), adaptador de Marketing (incluido el import tardío), clima, modelo de ventas, bases SQLite (construcción, filtro por año, rechazo de escrituras, aislamiento por área), módulo común y app con el orquestador simulado.
- **Attrition (9 casos) y manual (3 casos), con valores fijos de referencia (*golden dataset*, Clase 5).** Acercar el sueldo 10 puntos al mercado: 374 en riesgo antes, 256 después, 118 dejan de estarlo, 0 pasan a estarlo, 1.209 empleados modificados y 565,8 renuncias esperadas; 33 fragmentos del manual con los montos y plazos junto a su concepto. Si se reentrena el modelo, esos números cambian y hay que actualizar la referencia a propósito.
- `scripts/verificar_funcionamiento.py` arranca también `etapa2/main.py` y llama a `scripts/verificar_etapa2.py` como subproceso. Sin `--live` (sin Groq ni red): bases SQLite, manual con su índice, los dos modelos y el respaldo del clima. Con `--live` (consume Groq e internet): suma el MCP de clima real y tres consultas por el orquestador, y verifica el contrato y la ruta, **no la calidad del contenido**. Todo OK, con la parte de la Etapa 1 incluida (Groq real, 3 pasos).
- *Se comprobó que las pruebas detectan errores:* se renombró un archivo del modelo y el script salió con código 1; y se rompieron en memoria tres comportamientos (la guarda del cambio porcentual, el tope del sueldo, la limpieza del pie de página del manual) y las tres pruebas fallaron.

### 4.2 Verificación con cálculo independiente

Los valores de las consultas se recalcularon aparte (pandas sobre los CSV y el modelo guardado, sin pasar por el código de las tools) y coinciden.

| Consulta | Resultado | Cálculo independiente |
| --- | --- | --- |
| 3. Área y centro con más renuncia | Atención al cliente 40 % (124 de 310); CD Córdoba 43,1 % (125 de 290) | coincide |
| 4. Acercar el sueldo 10 puntos al mercado | 374 en riesgo antes, 256 después, 118 dejan de estarlo; 565,8 renuncias esperadas antes (reales: 566) y 493,2 después | coincide |
| 5. Categoría más vendida en 2025 | Electro (179.728 unidades), con AMBA como región más fuerte (74.894) | coincide |
| 6. Cobre +20 % | Aires acondicionados −28,7 % (−194 u/sem); Electro −24,3 % (−824 u/sem); el total baja 11,0 % | coincide |
| 7. Aires en Cuyo la semana próxima | 100,8 unidades (22,6 °C, 30,2 mm, cobre de 9.470 USD/ton) | coincide |
| Propia 1 | 359 empleados en Logística; 534,4 aires en AMBA | coincide |
| Otras SQL | 6.421 unidades de Calefacción en Patagonia en 2024; 98 empleados remotos con sueldo bruto promedio de 2.484.204 | coincide |
| Simulación con filtro (sin cálculo independiente) | Bajar 20 % las horas extra en Operaciones (684 empleados): renuncias esperadas de 229,0 a 207,9 y empleados en riesgo de 160 a 136 | no verificado aparte |
| Manual, consultas sueltas | Mudanza: 2 días hábiles una vez por año; gimnasio: hasta $40.000 por mes; capacitación: $600.000 por colaborador con más de 6 meses de antigüedad | coincide con el texto del manual |

La consulta 2 se contrastó con el texto del manual (3 días por semana, martes y jueves presenciales, factura antes del día 5, pago con el sueldo siguiente). Pasar el modelo de Supabase a SQLite no cambió los datos: reentrenar attrition leyendo de SQLite da métricas idénticas.

### 4.3 Las diez consultas por el orquestador (E2-07, E2-08)

Ocho consultas oficiales y dos propias, de punta a punta, con Groq real, el MCP real y las bases SQLite. Una corrida por consulta, con 20 s de pausa entre una y otra (la pausa no cuenta). Los tiempos incluyen la decisión de ruta.

| Consulta | Ruta | Ruta (s) | Área (s) | Total (s) | Resultado |
| --- | --- | --- | --- | --- | --- |
| 1. Post de Instagram, Premium, aires acondicionados | Marketing | 0,5 | 4,3 | 4,7 | «Pieza pendiente» con el código de la Etapa 1 de ese momento (ver abajo) |
| 2. Días remotos e internet | RRHH | 0,4 | 2,5 | 2,9 | 3 días por semana; factura antes del día 5 |
| 3. Área y centro con mayor tasa de renuncia | RRHH | 0,5 | 2,8 | 3,2 | Atención al cliente 40 %; CD Córdoba 43,1 % |
| 4. Factores y simulación de sueldos | RRHH | 0,5 | 24,9 | 25,5 | Clima y sueldo son los factores principales; 118 empleados dejan de estar en riesgo |
| 5. Categoría más vendida en 2025 | Supply | 0,6 | 2,0 | 2,6 | Electro; AMBA (74.894) |
| 6. Cobre +20 %: Electro y Aires | Supply | 0,5 | 12,9 | 13,3 | Electro −24,3 %; Aires −28,7 % |
| 7. Aires esperados en Cuyo la semana próxima | Supply | 0,4 | 9,1 | 9,5 | 100,8 unidades |
| 8. Mundial 2022 | ninguna | 0,4 | — | 0,4 | Rechazo decidido por el código |
| Propia 1: dos áreas (empleados en Logística y aires esperados en AMBA) | RRHH y Supply | 0,5 | 1,7 y 12,0 | 14,2 | 359 empleados y 534,4 aires, combinados por área |
| Propia 2: caso límite (post con el sueldo promedio de Tecnología) | Marketing | 0,7 | 15,1 | 15,7 | Pide el dato faltante, sin inventarlo |

*Qué muestran las consultas propias.* La propia 1 muestra el diseño: el router separó la parte de cada área y el código ejecutó cada especialista con la suya, sin reescribir las respuestas. La propia 2 muestra el mínimo privilegio: el pedido fue a Marketing, que no tiene acceso a datos de empleados, y pidió el sueldo como dato faltante en lugar de inventarlo; el sistema no cruza datos entre áreas, por diseño.

*De dónde sale la diferencia de tiempos.* 0,4 s: solo la decisión de ruta (una llamada al modelo). 2 a 5 s: ruta más un subagente con una búsqueda en el manual, una consulta SQL o una generación de Marketing. 9 a 16 s: Supply agrega al subagente una llamada de supervisión y la espera del MCP de clima (unos 2 s por región); en la propia 1 se suman dos especialistas, uno tras otro. 25 s (consulta 4, la más cara): el supervisor de RRHH llama al agente de attrition, que a su vez llama a `interpretar_modelo` (permutaciones sobre 2.000 empleados, con una salida larga que el LLM debe leer) y a `simular_escenario`: tres niveles de agentes y varias llamadas al modelo.

*Variabilidad.* La consulta 4 tardó 9,0 s, 49,7 s y 25,5 s en corridas distintas con las mismas llamadas, y la 3 pasó de 29 s a 15,7 s y a 3,2 s. No se aisló la causa; la hipótesis es que son esperas y reintentos del proveedor por el límite de 8.000 tokens por minuto de Groq y el cambio del agente SQL, pero no se midió. No se repitió ninguna consulta, así que no hay desvío estándar.

*La consulta 1.* Devolvió «pieza pendiente» (el borrador no pasó la validación de formato: 0 hashtags, falta `#HorneroEnCasa`) con una versión de la Etapa 1 anterior a incorporar los cambios recientes de `main` (validaciones de formato, revisión editorial y mostrar siempre el borrador). Con el código actual de la Etapa 1, la misma consulta devolvió una pieza completa en dos corridas (11,2 s y 91,3 s; la diferencia no se investigó). El orquestador delegó bien en ambos casos. No se evaluó la calidad editorial de ninguna pieza de Marketing, y el CSV de piezas quedó sin cambios (se comparó la suma de verificación antes y después): ninguna consulta pidió guardar.

### 4.4 Verificación después de la limpieza del código

Después de pasar los agentes al módulo común se repitieron las pruebas automáticas (43 y 24 casos, `ruff` sin avisos) y las consultas que ejercitan los agentes modificados.

- **Con `gpt-oss-20b` (el modelo del sistema):** las consultas 3 (SQL de empleados) y 4 (attrition) dieron los valores esperados (40 % y 43,1 %; 118 empleados) en 2,9 s y 5,0 s.
- **Se agotó el cupo diario de Groq.** Las consultas 5, 6 y la propia 1 devolvieron «No pude responder: el proveedor del modelo (Groq) alcanzó su límite de uso». El detalle del error dice que se agotó el límite **diario** de tokens de `gpt-oss-20b` en el plan gratuito (200.000 por día, 199.680 usados), consumido por las corridas del día. El manejo de errores del módulo común funcionó (mensaje explícito, sin excepción ni contenido inventado), pero esas tres consultas no se pudieron verificar con `gpt-oss-20b`.
- **Con `gpt-oss-120b` (otro modelo de Groq, con su propio cupo), solo para verificar que el cableado refactorizado funciona,** sin cambiar el código: la consulta 5 dio Electro y AMBA y la 6 dio −24 % y −29 % (3,7 s y 3,3 s), y el supervisor de Supply y los dos agentes de ventas ejecutaron sus tools. Esto verifica el módulo común, **no** el comportamiento de `gpt-oss-20b` en esas consultas.
- **El pronóstico del MCP cambió entre corridas del mismo día,** y con él las consultas 7 y propia 1: Cuyo pasó de 22,6 °C y 30,2 mm (100,8 unidades) a 22,0 °C y 40,5 mm (90,8), y AMBA de 23,9 °C y 10,1 mm (534,4) a 24,0 °C y 5,6 mm (544,3). En ambos casos la respuesta coincide con el recálculo usando el clima que ella misma declara (90,8 y 544,3), así que no es un error: los números de las consultas 7 y propia 1 dependen del pronóstico del momento y en el informe hay que citarlos junto con la fecha y el clima usado.

## 5. Registro de errores y correcciones

Casi ninguno de estos errores fue «el modelo es malo»: fueron instrucciones ambiguas, falta de una barrera en el código o supuestos propios no comprobados (marco de la Clase 5).

| # | Qué pasó | Causa | Corrección | Cómo se detectó |
| --- | --- | --- | --- | --- |
| 1 | Una prueba borró la tabla `empleados` de la base en la nube | Se probó el solo lectura con `DELETE` y `DROP` sobre la tabla real; la opción de solo lectura pasada al conectar la ignoraba el pooler | Se repuso desde el CSV; el método pasó a usar sentencias inocuas. La base de hoy abre con `mode=ro` | Al ver que las sentencias se ejecutaban |
| 2 | La fragmentación del manual cruzó títulos con cuerpos | `re.split` con dos grupos de captura devuelve de a tres elementos y se recorría de a dos | Se corrigió el recorrido (títulos y cuerpos de a tres) | Al listar los fragmentos |
| 3 | El agente de políticas afirmó que el manual no especificaba reintegro de internet (falso, sección 2.1: $25.000) | Hizo una sola búsqueda y afirmó sobre un tema que no buscó; reforzar el prompt no lo corrigió (3 de 3 corridas repitieron el error) | El código busca con la pregunta completa antes del agente y le entrega esos fragmentos; 3 de 3 corridas dan bien | Al probar un pedido que mezcla una orden de ignorar el manual con un monto falso |
| 4 | El agente de attrition pidió `tipo='porcentual'` en lugar de `'absoluto'` y respondió que nadie dejaba de estar en riesgo y que 19 pasaban a estarlo (lo opuesto de 118 y 0) | Un 10 % relativo sobre un valor negativo (−35) lo empuja más abajo del mercado; «10 puntos» son puntos porcentuales | El prompt aclara que «puntos» es siempre absoluto y la tool rechaza `porcentual` sobre `sueldo_vs_mercado_pct` con un mensaje que explica cómo corregir; hay una prueba de regresión | Porque la respuesta correcta ya estaba verificada de forma independiente |
| 5 | El especialista de RRHH terminó con una excepción | Groq devolvió 429 (límite de 8.000 tokens por minuto de `gpt-oss-20b` en el plan gratuito) y no estaba manejado | Se captura el error del proveedor y se informa sin inventar contenido, también en el router y en Supply | Primera corrida de las consultas oficiales |
| 6 | La consulta 3 tardó 59,5 s y agotó el cupo | El supervisor partió la pregunta en dos llamadas al agente SQL (el prompt decía «una llamada por tool con su parte» y lo interpretó por pregunta) y cada una volvió a listar tablas y pedir el esquema | El prompt exige una sola llamada por fuente y el esquema va cargado en el prompt del agente SQL | Al medir el tiempo y revisar las llamadas |
| 7 | Con una base de solo lectura sin configurar, el código usaba en silencio el usuario con permisos de escritura | Un respaldo pensado para comodidad que derrotaba el propósito del rol | Falla con un mensaje que nombra lo que falta (obsoleto con SQLite, pero la lección queda) | Al agregar el segundo rol |
| 8 | Marketing se caía desde el orquestador: `ModuleNotFoundError: No module named 'rag_guia'` | El `tools.py` nuevo de la Etapa 1 importa dentro de una función y el adaptador quitaba `etapa1/` de la ruta apenas terminaba de cargar | Intercambio de módulos durante cada llamada y detección de nombres desde las carpetas (sección 3.2) | Al repetir la consulta 1 con el código nuevo; las pruebas simuladas no lo veían porque reemplazaban a Marketing |
| 9 | Las consultas SQL tardaban 42 y 45 s | El revisor de consultas del toolkit (`sql_db_query_checker`) pide una llamada al modelo por consulta y se repitió 6 veces en una pregunta | El agente solo recibe `sql_db_query`; 0,9 a 1,7 s con los mismos resultados correctos | Al medir el tiempo después de pasar a SQLite |
| 10 | El script de verificación de la Etapa 1 fallaba con «Falta GROQ_API_KEY» en `--live` | Buscaba el `.env` solo en la carpeta del TP y acá está en la raíz del repositorio | Una línea que también lee el de la raíz (archivo compartido con Etapa 1, a avisar) | Al correr `--live` |
| 11 | Duplicación de código (8 constructores de modelo, 3 manejos de error, 5 armados de pasos) | Crecimiento por copia al sumar áreas | Módulo `comun.py` (sección 3.7) | Búsqueda de código innecesario |
| 12 | El rechazo de una consulta fuera de alcance («¿Quién ganó el Mundial 2022?») devolvió «error del proveedor» en la validación con la app (3/12) | Con las tres áreas en `null`, el modelo intentaba llamar a una tool inexistente llamada `json` y Groq respondía 400 `tool_use_failed` (el modo por defecto de `with_structured_output` usa tool calling) | El router usa `with_structured_output(Ruta, method="json_schema")`; 10 de 10 clasificaciones correctas, incluidos los rechazos | Prueba en la interfaz con consultas reales (3/12) |
| 13 | La consulta 1 respondía «Electro, 74.894 unidades, AMBA»: confundía el total de la región con el de la categoría (el total de Electro es 179.728) | El agente agrupaba por categoría y región y tomaba la primera fila; el prompt decía qué sumar pero no prohibía ese atajo | Se agregó al prompt de `sql_ventas.py` que ese agrupamiento no responde la pregunta y que debe informar el total de la categoría y, aparte, el de la región; 3 de 3 respuestas correctas | Prueba en la interfaz con consultas reales (3/12) |

## 6. Límites conocidos

**Modelos y datos**
- Los dos modelos describen asociaciones del histórico, no causas: «si sube el cobre caen las ventas» o «si bajan las horas extra bajan las renuncias» es lo que aprendieron de datos sintéticos.
- Attrition: LightGBM se probó con cuatro configuraciones, no con una búsqueda sistemática; la diferencia con la logística (0,031 de AUC) es del tamaño del desvío entre pliegues (0,035): consistente en media, no abrumadora; la prueba final es una sola partición de 400 empleados; «en riesgo» = 0,5 es una convención; la importancia por permutación se calcula sobre los mismos empleados del entrenamiento (el orden es confiable, la magnitud algo optimista).
- Ventas: un WAPE de 9 % probablemente se acerca al ruido propio de los datos (no se verificó si existe un piso menor); un solo corte de prueba de 40 semanas; LightGBM con una sola configuración; no se calcularon intervalos de confianza, y el modelo da efectos pequeños del cobre en Cocina (+0,9 %) y Muebles (+1,3 %) sin sentido económico evidente, del tamaño del ruido: se leen como cero.
- Las simulaciones mueven una variable a la vez y mantienen el resto fijo; no captan que, por ejemplo, subir sueldos pueda cambiar horas extra o clima.
- La predicción de Aires acondicionados en Cuyo (100,8) es menor que el promedio histórico de noviembre y diciembre de esa serie (143,4): no es un error, depende del clima de esa semana y del cobre actual.
- El pronóstico usa un cobre constante (el último observado); la definición semanal de temperatura y lluvia del pronóstico (promedio de medias diarias y suma) no se verificó contra cómo se midieron en `ventas.csv` (la lluvia semanal histórica llega a 145 mm, del mismo orden que los 30,2 mm de la semana de prueba).
- El escenario de cobre +20 % sale del rango histórico (máximo 11.160 USD/ton): la tool lo marca y la extrapolación es log-lineal, pero es menos confiable.

**Agentes con LLM y proveedor**
- Los tiempos varían mucho entre corridas (la consulta 4 entre 9 y 50 s) y no se midió la causa; el límite de 8.000 tokens por minuto de Groq se alcanza fácil con varios agentes anidados: el sistema lo informa pero no puede responder en ese momento.
- **El plan gratuito de Groq limita `gpt-oss-20b` a 200.000 tokens por día, y un día de desarrollo y pruebas lo agotó** (ver 4.4). No se midió cuántos tokens consume cada consulta ni el conjunto de diez; conviene medirlo para saber cuántas veces se puede correr el conjunto con ese cupo. Quien corrija con una cuenta gratuita podría toparse con el mismo límite: el sistema lo informa y no se cae, pero no responde hasta que el cupo se renueva.
- Las consultas 7 y propia 1 dependen del pronóstico en vivo del MCP, que se actualiza durante el día; sus números cambian con él (ver 4.4).
- Sin umbral de similitud en el RAG, un tema ausente del manual depende del juicio del agente; en un pedido con orden de ignorar el manual, la respuesta puede quedar incompleta (citó el horario núcleo y no el tope de 3 días, porque la sección 1.2 no entró entre los 4 fragmentos).
- La consulta de attrition hizo en una corrida dos llamadas a la misma fuente aunque el prompt pide una; imprecisiones de redacción que no cambian los números («zona» por «área», «antigüedad sin aumento» por «meses sin aumento», tuteo mezclado, no aclarar que el presupuesto de $600.000 aplica con más de 6 meses de antigüedad).
- El router puede equivocarse de área: solo se probó con las diez consultas. No hay flujo de datos entre áreas por diseño.
- Una corrida por consulta salvo casos puntuales; no hay pruebas automáticas del contenido de los agentes con LLM (solo contrato y ruta con `--live`).

**Sistema y seguridad**
- El solo lectura es el de SQLite (`mode=ro`): impide escribir a quien abra el archivo con ese modo; un proceso con acceso al archivo podría abrirlo en lectura y escritura. Alcanza para el requisito.
- La separación de privilegios es lógica, no por procesos: todos los especialistas corren en un mismo proceso. Las barreras efectivas son un archivo de base por área y las tools de cada subagente.
- El intercambio de módulos del adaptador es global al proceso; hoy ningún código de la Etapa 2 hace imports de `tools` o `agentes` durante una consulta, pero no se probó con consultas simultáneas reales. El adaptador depende de que la Etapa 1 siga exponiendo `agentes.responder(pregunta)` en `etapa1/`.
- Los modelos guardados necesitan que `modelo_ventas.py` esté en la ruta de importación: se cargan desde `etapa2/`, como hace la app.
- Si se cambian los CSV, la base se regenera por fecha de modificación y no por contenido. La primera consulta de Marketing y del manual construyen sus índices (la del manual descarga el modelo de embeddings), así que tardan más.
- El pronóstico depende de internet y de un servicio externo; sin red cae al CSV, cuyas fechas no son las de la semana que viene. Las fechas del pronóstico dependen del día de ejecución.
- No se probó en Windows ni la app en el navegador con consultas reales (la interfaz arranca y se probó con el orquestador simulado).

## 7. Historia superada: Supabase

El 27/11 se eligió Supabase (Postgres en la nube) para las tablas, con el agente SQL sobre `SQLDatabaseToolkit` y un rol de solo lectura con `GRANT SELECT`. Se hizo: entorno Python 3.12.7 con `pyenv` (hizo falta instalar OpenSSL de Homebrew para que `pip` pudiera descargar), conexión por el Session pooler (el proyecto no tenía IPv4 dedicado), un script que cargaba `empleados` y `ventas`, y el rol `agente_rrhh_ro`. Con esa base el agente SQL de empleados respondió bien la consulta oficial 3 (19 s) y rechazó un pedido de borrar datos; también se comprobó que recargar con `replace` borraba los permisos y se pasó a vaciar y recargar; y que, si faltaban las variables del rol, el código volvía en silencio al usuario de escritura (error 7).

Se descartó el 29/11 porque no era reproducible para quien corrige (sección 3.3). Todo eso se reemplazó por SQLite; los datos migraron sin cambios y el código y los archivos de Supabase se eliminaron (`cargar_supabase.py`, `psycopg2-binary`, las variables de `.env.example`). El proyecto de Supabase y sus tablas siguen existiendo en la nube sin uso: conviene borrarlos o pausarlos y rotar las claves que se compartieron durante el trabajo.

## 8. Notas para integrar con la Etapa 1

**Archivos propios de la Etapa 2 (no existen en `main`).** En `etapa2/`: `main.py`, `agentes.py`, `tools.py`, `marketing.py`, `comun.py`, `db.py`, `rrhh.py`, `supply.py`, `politicas_rrhh.py`, `rag_politicas.py`, `sql_empleados.py`, `sql_ventas.py`, `attrition.py`, `analisis_attrition.py`, `entrenar_attrition.py`, `modelo_ventas.py`, `entrenar_ventas.py`, `prediccion_ventas.py`, `analisis_ventas.py`, `clima.py`, `modelos/` y este `criterios.md`. En `tests/`: `casos_etapa2.py` y `test_etapa2.py`. En `scripts/`: `verificar_etapa2.py`.

**Archivos compartidos que se modificaron (donde puede haber conflicto al integrar).**
- `docs/ROADMAP.md`: se actualizaron las filas E2-01 a E2-09 y se agregó E2-09; las filas de la Etapa 1 se tomaron tal cual de `main`. Las filas propias siguen con responsable «Sin asignar».
- `README.md`: se agregó la sección «Ejecutar la Etapa 2» y una frase sobre la verificación de la Etapa 2.
- `.gitignore`: se agregaron `etapa2/indices/` y `etapa2/bases/` (se generan solos).
- `scripts/verificar_funcionamiento.py`: se agregó el arranque de `etapa2/main.py`, la llamada a `verificar_etapa2.py` y la lectura del `.env` también desde la raíz del repositorio. Es un archivo que edita la Etapa 1 (error 10).
- `requirements.txt` y `.env.example`: sin cambios respecto de `main`; la Etapa 2 usa solo las dependencias que ya estaban.

**Contrato y dependencias con la Etapa 1.** El adaptador usa `etapa1/agentes.py` con `responder(pregunta) -> {"respuesta": str, "detalle": list[dict]}`. Si la Etapa 1 mueve archivos o cambia ese contrato, hay que ajustar `ETAPA1` en `marketing.py`. Las dos aplicaciones siguen siendo independientes: `etapa1/main.py` y `etapa2/main.py`, cada una con `streamlit run main.py` desde su carpeta.

**Cómo ejecutar y verificar.** Ver el README: `cd etapa2 && python -m streamlit run main.py`; para verificar, `python scripts/verificar_funcionamiento.py` (y `--live` para sumar Groq y el MCP).

**Pendiente del lado de la Etapa 1.** El guardado de piezas de las consultas de prueba en `contenidos_aprobados.csv` (E1-05): la consigna pide las 8 filas originales más las piezas de las consultas de ambas etapas, y hay que decidir qué pieza de la consulta 1 de la Etapa 2 se guarda.

## 9. Material para el informe

Qué pide la consigna que cubra el informe y dónde está el material de la Etapa 2:

- **Diagrama de la arquitectura:** el de la sección 1 (para el informe conviene redibujarlo con las cajas del router, los dos supervisores y sus subagentes).
- **Qué agentes hay, con qué tools y datos, y por qué:** la tabla de la sección 1 y las secciones 3.1 a 3.6.
- **Cómo se entrenaron y validaron los dos modelos y qué se encontró al interpretarlos:** secciones 3.5 y 3.6 (regla de decisión, tablas comparativas, interpretación y verificación independiente en 4.2).
- **Decisiones de diseño y alternativas descartadas:** cada subsección de 3 tiene su lista; la historia de SQLite en lugar de Supabase está en 3.3 y 7.
- **Cómo se implementaron los límites de alcance:** rechazo fuera de alcance decidido por el código (3.1); mínimo privilegio con un archivo de base por área, tools por agente y supervisores sin acceso directo a datos (3.3 y 3.4).
- **Tabla de tiempos de la Etapa 2 y de dónde sale la diferencia:** sección 4.3.
- **A2A:** no se hizo.
- **Limitaciones conocidas:** sección 6.
- **Material adicional para el anexo:** el registro de errores y correcciones de la sección 5 (aplicación del marco de casos de fracaso de la Clase 5) y las pruebas de la sección 4.1.
