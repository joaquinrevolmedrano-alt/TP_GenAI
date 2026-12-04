# Hornero · Decisiones de diseño de la Etapa 1

Bitácora histórica compartida del equipo. El estado vigente y los responsables se
mantienen en `../../docs/ROADMAP.md`; las notas anteriores pueden describir pasos
que luego se completaron o decisiones que se reemplazaron. Agregar nuevas entradas
con fecha, tarea, decisión, alternativa y evidencia de pruebas.

## Verificación técnica del 26/11/2026 · E1-03

Se verificó en Windows/Python 3.12.10 con entorno en una ruta corta. Seis pruebas
reproducibles en `../tests/test_funcionamiento.py` pasaron sin API, con respuestas
simuladas y CSV temporal. `../scripts/verificar_funcionamiento.py --live` comprobó
imports, arranque de ambas interfaces, extracción del PDF, 26 chunks, embeddings,
construcción/recarga FAISS y lectura/escritura temporal. Una consulta real a Groq
completó estratega, redactor y revisor en 4,7 s. Se corrigió UTF-8 explícito en el
JSON del índice. El CSV original quedó intacto con ocho filas.

También se comprobó HTTP 200 del servidor Streamlit y se detuvo el proceso de prueba.
Esta verificación no evalúa tono, hechos ni calidad editorial y no cierra E1-04.
El detalle del entorno y los límites está en `../../docs/BITACORA.md`.

## Paso 1 · Entorno y arquitectura (24/11/2026)

Usamos el entorno virtual compartido de la materia con Python 3.11.15. Consideramos crear uno exclusivo para el TP. La simulación de instalación conjunta resolvió los requisitos sin reemplazar versiones existentes. Después de instalar Streamlit, los 196 paquetes pasaron la comprobación de compatibilidad. En la app base, la pregunta sobre la fecha produjo una llamada a fecha_de_hoy y una respuesta. Queda por probar la ejecución independiente desde etapa1/ una vez armada.

### Flujo acordado

| Agente | Información disponible | Responsabilidad |
| --- | --- | --- |
| Estratega | Pedido, guía e historial editorial | Elaborar un brief con público, canal, objetivo, hechos autorizados, reglas y antecedentes relevantes. |
| Redactor | Brief y, en una segunda pasada, borrador y observación | Escribir la pieza y realizar la corrección solicitada. |
| Revisor | Borrador, requisitos del pedido, antecedente relevante y acceso a la guía | Evaluar la pieza, explicar el ajuste necesario o identificar el dato faltante. |

El StateGraph ejecuta los tres roles en secuencia. Cada nodo selecciona los campos que incorpora al contexto del agente. Para evaluar la originalidad de un push, por ejemplo, el revisor necesita conocer el enfoque del push anterior. Alcanza con pasarle ese antecedente.

El revisor puede aprobar, solicitar una corrección o indicar que falta información comercial. El código lleva la cuenta de las correcciones por pedido. La primera observación devuelve el borrador al redactor. Una segunda observación cierra la ejecución con la pieza pendiente. Un dato comercial faltante da lugar a una consulta al usuario desde la primera revisión. Solo las piezas aprobadas pueden guardarse.

Consideramos que el revisor editara directamente. Elegimos mantener la autoría en el redactor y hacer visible qué observó el revisor y cómo se corrigió. El costo máximo de esa decisión es una ejecución adicional de cada uno de esos dos nodos. Una prueba prevista consiste en forzar dos pedidos de ajuste consecutivos y comprobar que el flujo finalice sin escribir en el CSV.

### Contrato de entrega

La carpeta etapa1/ debe poder ejecutarse con streamlit run main.py. La interfaz invoca responder(pregunta) y recibe respuesta y detalle. Cada entrada de detalle contiene titulo y contenido. El diseño del grafo está acordado y su implementación y validación quedan pendientes.

## Próxima decisión · Recuperación de reglas de marca

Evaluar chunks por sección y por fila de canal frente a ventanas de tamaño fijo. Usar como caso de prueba un WhatsApp con descuento. La evidencia recuperada debe permitir identificar tanto las reglas de WhatsApp como los legales de la promoción.

## Paso 2 · Primera prueba de recuperación

Extrajimos 26 fragmentos de la guía, conservando encabezados en las filas de las tablas. Usamos el modelo multilingüe de Clase 1 con vectores normalizados e IndexFlatIP para buscar por similitud coseno. Guardamos el índice y los textos juntos. La segunda ejecución reutilizó el índice y reprodujo el orden de resultados. En este entorno macOS se usó un hilo OpenMP tras un fallo de ejecución con la configuración por defecto.

Para el WhatsApp de Nuevos con descuento en Cocina, el segmento quedó primero, el canal segundo y el legal de descuentos quinto, después del legal de cuotas. Un top 3 omitiría una regla obligatoria. Antes de fijar la cantidad de fragmentos, queda evaluar las demás consultas del TP y comparar con búsquedas específicas por tipo de regla.

## Comparación sobre las cuatro consultas oficiales

Con el mismo índice, comparamos el pedido completo con subconsultas manuales por canal, segmento explícito y situación aplicable. En la segunda estrategia intercalamos los resultados por puesto y quitamos duplicados. Ambas entregaron cinco fragmentos. Contamos como acierto recuperar el bloque específico de referencia.

| Caso | Bloques de referencia | Pedido completo | Subconsultas |
|---|---|---:|---:|
| Instagram | Instagram, Premium, tono de lanzamiento | 1/3 | 2/3 |
| Email | Email, recuperación, plazos de entrega | 1/3 | 3/3 |
| WhatsApp | WhatsApp, Nuevos, descuentos | 3/3 | 2/3 |
| Push | Push, Recurrentes | 1/2 | 2/2 |

En total se recuperaron 6 y 9 de las 11 referencias respectivamente. Los fragmentos fuera de esa selección ocuparon 4111 y 2592 caracteres. Pueden aportar contexto complementario. La estrategia por subconsultas perdió el legal de descuentos y omitió el tono de lanzamiento. La prueba mide recuperación con subconsultas formuladas a mano, sin evaluar la capacidad de un agente para derivarlas ni la calidad del texto final. Para el push, la verificación de repetición requiere además el historial editorial.

## Prueba de recuperación híbrida

Sobre los mismos cuatro pedidos y referencias, detectamos menciones explícitas de los cinco canales, tres segmentos y tres tipos de promoción mediante coincidencia de palabras. Seleccionamos las filas o reglas correspondientes por encabezado y completamos hasta cinco fragmentos únicos con el ranking FAISS del pedido completo. No hubo clasificación por LLM.

En orden Instagram, Email, WhatsApp y Push, la cobertura fue 2/3, 2/3, 3/3 y 2/2. Total 9/11, con 3266 caracteres fuera de las referencias elegidas. Faltaron el tono de lanzamiento y la regla sobre plazos. Se recuperó el legal de descuentos ausente en la estrategia por subconsultas. La detección literal se evaluó solo en pedidos con menciones afirmativas. Quedan sin evaluar sinónimos, negaciones y ambigüedades. La prueba se ejecutó sin integrar una tool al agente.

## Tool de consulta de la guía

consultar_guia_marca recibe situación, canal, segmento y promoción aplicable. Selecciona fragmentos por encabezado y completa hasta cinco con FAISS. Los legales promocionales entran por el campo promoción para evitar activar un beneficio por mera similitud. Esto hace que la interpretación del pedido por el agente sea decisiva. El contrato actual admite un beneficio por llamada.

Prueba aislada mediante invoke, reutilizando el índice guardado. Para WhatsApp y Nuevos con descuento devolvió tres reglas obligatorias y dos fragmentos complementarios. Con promoción ninguna devolvió dos reglas obligatorias y tres complementarios. Verificamos que el legal de descuento solo se seleccionó en el primer caso. La interpretación autónoma de ambos pedidos por el LLM queda pendiente.

## Prueba de argumentos generados por el modelo

Probamos dos pedidos independientes con create_agent, Groq openai/gpt-oss-20b, temperatura 0 y reasoning_effort bajo. El prompt pidió consultar la guía para producir un brief. En una corrida por pedido, el modelo hizo una llamada exitosa a consultar_guia_marca con WhatsApp y Nuevos en ambos casos. Para el 15 % en Cocina indicó descuento y se recuperó el legal. Para la variante sin descuento indicó ninguna y se recuperaron las reglas de canal y segmento. En el primer caso usó el pedido entero como situación y en el segundo solo “Cocina”. Esta prueba verifica selección de argumentos en esos dos ejemplos. La calidad del brief y la estabilidad entre corridas quedan por evaluar.

## Historial editorial de lectura

consultar_historial lee el CSV en cada llamada para ver nuevas aprobaciones. Filtra por canal y segmento opcionales e incluye piezas dirigidas a Todos cuando busca para un segmento concreto. Devuelve hasta tres antecedentes por fecha descendente, con título y hasta 320 caracteres de texto para acotar el contexto. Una campaña anterior puede quedar fuera de esa ventana.

En una prueba aislada con Groq, el modelo eligió Push y Recurrentes, recuperó el push del 20/10 e identificó su título y llamado a la acción como elementos a evitar. Sugirió como alternativa una oferta exclusiva sin sustento en el pedido. En el brief final habrá que controlar que las ideas respeten los hechos autorizados. Se comprobó también una búsqueda sin coincidencias y la inclusión de comunicaciones a Todos.

## Prototipo del estratega

Implementamos un brief validado con Pydantic y ToolStrategy para pasar campos específicos al redactor. En el push oficial, la primera corrida consultó guía e historial, recuperó «Preparate para el calor» y los límites 40/90, pero propuso una línea nueva, eficiencia energética y garantía de postventa sin respaldo. Tras reforzar el prompt, la segunda corrida mantuvo los límites y consignó tema, canal y segmento, pero omitió la consulta al historial y sugirió control inteligente y eficiencia energética. El esquema asegura la forma del brief. La obligatoriedad de las consultas y el respaldo de las afirmaciones quedan pendientes antes de integrar el redactor.

## Evidencia obligatoria antes de elaborar el brief

preparar_brief invoca ambas tools desde Python y entrega el pedido y sus resultados al estratega. Por ahora el llamador suministra canal, segmento y promoción. En la primera prueba con evidencia precargada se recuperó el antecedente del 20/10, pero el brief todavía sugirió ahorro y facilidad de instalación. Pedimos una sola acción útil y dimos como ejemplo medir el espacio disponible. La segunda prueba conservó el antecedente y los límites 40/90 y elaboró ese consejo sin afirmar prestaciones. Es una prueba con un ejemplo explícito en el prompt. El modelo todavía mezcló reglas de canal en hechos_autorizados. Quedan por validar otros pedidos y el tratamiento de hechos antes de pasar el brief al redactor.

## Separación de fuentes en el brief

Python conserva el pedido original, los filtros, la guía recuperada y el historial en campos separados. El modelo genera únicamente objetivo, enfoque, antecedentes a evitar y datos faltantes. Así, los datos comerciales se contrastan con el pedido original y las reglas conservan el texto de la guía. Se mantiene el alcance de la materia: RAG, tools, prompts y transferencia explícita de contexto entre agentes.

Probamos el push y el email de recuperación con Groq y con filtros suministrados por el llamador. Ambos conservaron el pedido y las reglas obligatorias del canal. Al generalizar el prompt y quitar el ejemplo de aires, el push volvió a sugerir cuotas y ahorro sin respaldo. En el email, el agente propuso un cupón y un destino de enlace sin registrarlos como datos faltantes. La separación de fuentes permite revisar esas afirmaciones contra el pedido, pero la estrategia generada sigue requiriendo revisión. Antes de aprobar o guardar, el flujo debe tratar como pendiente cualquier beneficio o dato indispensable sin respaldo.

## Integración en Streamlit

La Etapa 1 usa StateGraph para ejecutar estratega, redactor y revisor. El estratega identifica los campos del pedido y carga guía e historial. El redactor recibe el pedido, las reglas y la estrategia. El revisor recibe el borrador, el pedido, las reglas y un antecedente. Un contador de Python limita la devolución al redactor a una ronda. El código comprueba los largos del canal y solo invoca la escritura si hay veredicto favorable y pedido de guardado.

En un CSV temporal, verificamos que dos pedidos de corrección terminan sin agregar filas, que corrección seguida de aprobación agrega una fila y que pedir datos termina sin agregar filas. En Streamlit, el primer push quedó pendiente tras dos revisiones por largo. Después de precisar el máximo y las observaciones, otro push y un post de Instagram obtuvieron aprobación del modelo. La revisión humana detectó tuteo en el push y acceso anticipado sin sustento en Instagram. Se reforzaron ambos prompts en esos puntos. El email terminó pendiente y su observación llegó a sugerir un cupón sin respaldo. El caso WhatsApp encontró un error del proveedor durante la tanda. Se agregó manejo de errores de Groq en la interfaz. Las aprobaciones del modelo siguen necesitando contraste con la guía y el pedido.

En la corrida posterior, el revisor confundió «Elegí» con tuteo. Añadimos formas correctas y formas a corregir al prompt del revisor. La calidad lingüística sigue pendiente de validación con el prompt actualizado. La app responde en localhost:8502 y la prueba de escritura usó un archivo temporal.

## Correcciones a partir de la prueba manual en Streamlit

El push aprobado incluyó «cada 15 días» y «Abre la app». El WhatsApp quedó pendiente sin pedir claramente el enlace. Adelantamos la comprobación de datos del descuento al estratega: para WhatsApp sin enlace, pide el enlace y termina antes de redactar o guardar. En push, el código marca para corregir duraciones numéricas ausentes del pedido y la etiqueta literal «Abre la app». Son controles acotados y no validan todas las afirmaciones posibles. Ambas rutas se comprobaron con respuestas simuladas del modelo.

## Borrador visible cuando falta el enlace de WhatsApp

En una prueba manual, el chat mostró solo el veredicto y dejó en el detalle un borrador con fechas y URL ficticias. El caso WhatsApp con descuento sin enlace ahora muestra en el mensaje principal una plantilla pendiente de aprobación con un marcador de enlace. Python reutiliza el porcentaje y las categorías reconocidas cuando aparecen explícitamente. AppTest verificó el pedido del 15 % en Cocina con clasificación simulada, sin escritura en el CSV.

## 26/11/2026 · Evaluación manual de Instagram Premium · E1-04

Fuente: salida y detalle compartidos por el usuario desde la aplicación de Etapa 1; no es una nueva ejecución ni una prueba simulada. Pedido: anunciar la nueva colección de muebles de exterior para Premium en Instagram.

El recorrido observado fue estratega, redactor, revisión con corrección, redactor y segunda revisión con corrección. Terminó pendiente al agotarse la única ronda permitida, de acuerdo con el diseño. La primera versión no tenía hashtags y ambas versiones escribieron «Elegi» sin tilde. El revisor pidió los hashtags en la primera revisión, pero detectó la tilde recién en la segunda. Se desperdició la oportunidad de corregir todos los errores juntos.

La exigencia de agregar emojis fue un falso requisito: la tabla de Instagram dice «hasta 3» y las reglas de voz fijan un máximo, no un mínimo. Sí corresponde exigir de tres a cinco hashtags e incluir `#HorneroEnCasa`. La segunda versión cumplía esos conteos, pero conservó la falta de tilde.

Hay una inconsistencia de fuentes que requiere decisión: la sección 7 de la guía menciona acceso anticipado para Premium y la sección 9 lo usa en un ejemplo; en cambio, los prompts de redactor y revisor exigen respaldo en el pedido para esa afirmación. El estratega la propuso y el revisor afirmó que no había datos sin respaldo. Hay que acordar si esas reglas de segmento autorizan un beneficio permanente o si cada campaña debe confirmarlo y aplicar el mismo criterio en los tres roles.

El estratega colocó el ejemplo negativo de la guía en `antecedentes_a_evitar`. Eso no es una pieza histórica. La consulta al CSV actual con los mismos filtros de canal Instagram y segmento Premium/Todos no devuelve filas; ese caso debe representar explícitamente ausencia de antecedentes, sin transformar ejemplos de la guía en historial.

Próximo trabajo: alinear política de fuentes; separar controles objetivos de formato y revisión semántica; recoger todas las observaciones en la primera revisión y evaluar de nuevo. No se modificaron prompts ni se relajó el límite de correcciones en esta evaluación. E1-04 sigue en curso.

## 26/11/2026 · Controles de formato y revisión conjunta · E1-06, E1-07

El usuario autorizó implementar controles objetivos y consolidar las observaciones. La decisión sobre beneficios de segmento se mantiene pendiente en E1-08: puede tratarse el acceso anticipado como derecho permanente de Premium o como beneficio que se confirma por lanzamiento. No se cambió automáticamente esa política.

`validaciones.py` centraliza los límites de la sección 4 de la guía para Instagram, Email, WhatsApp, Push y LinkedIn. Controla largos, palabras del email, cantidad de hashtags, `#HorneroEnCasa` y máximos de emojis. Cero emojis es válido. Para Instagram, WhatsApp y LinkedIn cuenta título y cuerpo publicados; para Push y Email aplica límites separados. Los caracteres se cuentan en Unicode NFC con `len`; los emojis por secuencias visibles, sin contar por separado tonos de piel, banderas o familias. `regex` se declara como dependencia directa; ya estaba instalado y fijado en el lock. Si cambia la guía, revisar también esta tabla de reglas.

El redactor recibe la misma configuración que usa Python. El revisor devuelve todas las categorías en una respuesta estructurada: ortografía, tono, respaldo, repetición, contenido y datos faltantes. Python reúne esa respuesta con los hallazgos objetivos y calcula el veredicto. Un dato faltante conserva los otros hallazgos y termina pendiente. Se mantiene una ronda de corrección y el guardado exclusivo de piezas aprobadas a pedido del usuario.

Las primeras pruebas reales detectaron la tilde y los hashtags juntos, pero el modelo produjo explicaciones contradictorias en tono. Por eso ortografía y tono ahora requieren citas literales con reemplazo concreto. Se eliminan cambios idénticos y duplicados; una cita que no aparece en la pieza se marca para revisión. Los demás juicios editoriales siguen dependiendo del modelo: la estructura no garantiza detectar todos los errores.

Alternativa descartada: aumentar rondas para compensar revisiones parciales.

Validación final: `python -m unittest discover -s tests -v` pasó 16/16 y `pip check` no detectó conflictos. En una revisión real del primer borrador del usuario, Groq devolvió juntos los dos hallazgos de hashtags y el reemplazo «Elegi» por «Elegí», sin exigir emojis ni agregar observaciones de tono. `python scripts/verificar_funcionamiento.py --live` comprobó ambas interfaces, RAG, CSV temporal y el grafo con el nuevo esquema editorial (cinco pasos de detalle, 5,4 s del bloque de grafo). CSV original intacto. Pruebas ejecutadas en Windows; el código no usa rutas ni lógica específicas del sistema operativo. Los cambios quedan locales, sin commit/push en esta tarea. E1-04 y la política de negocio E1-08 siguen pendientes de cierre.

## 26/11/2026 · Prioridad de la guía de marca · E1-08

Decisión del usuario: debe primar la guía. La sección 7 declara el acceso anticipado como beneficio de Premium; no exige confirmarlo por lanzamiento. La condición de reconfirmación había sido agregada en prompts y se retiró. Las entradas anteriores conservan la discusión previa; esta decisión la resuelve.

Se agregó `POLITICA_FUENTES` compartida por estratega, redactor y revisor: la guía determina reglas y beneficios explícitos del segmento; el pedido determina los detalles de la campaña. Un beneficio permitido no obliga a incluirlo. Ejemplos, historial y textos de legales no autorizan promociones nuevas. El acceso anticipado no permite inventar cuántas horas o días de ventaja hay, porcentajes, códigos ni fechas. La misma política queda indicada en AGENTS para evitar que futuros cambios la contradigan.

Validación: 16/16 tests técnicos OK. En dos consultas reales al revisor, una pieza Premium con «la ves antes que nadie» fue aprobada y otra que agregaba 10 % de descuento y código PREMIUM10 fue marcada para corregir por falta de respaldo. Ambas usaron la guía recuperada y el pedido original, sin guardar piezas. E1-08 se cierra; E1-04 requiere repetir las cuatro consultas oficiales con la versión actual.

La verificación completa `python scripts/verificar_funcionamiento.py --live` también pasó con la política compartida: ambas interfaces, RAG y persistencia temporal OK; estratega, redactor y revisor completaron tres pasos de detalle en 5,2 s del bloque de grafo. CSV original intacto.

## 27/11/2026 · Reinicio para pruebas manuales · E1-03, E1-04

Al reiniciar la app se observó que el navegador conectaba y mostraba «Stop», pero no llegaba a renderizar el título mientras se importaban dependencias de IA. `main.py` importaba `agentes` antes de mostrar la interfaz. Se movió ese import al bloque de la primera consulta, dentro del indicador «Pensando...», para mostrar el título y el chat sin esperar esa carga. No cambia la lógica de agentes ni los datos.

Tras reiniciar de nuevo, Chromium confirmó título de Marketing y entrada de chat visibles en `127.0.0.1:8502`. Se abrió la aplicación en el navegador del usuario para repetir las cuatro consultas oficiales. Esta comprobación de arranque no invocó Groq ni modificó el CSV.

Regresión del cambio de arranque: `python -m unittest discover -s tests -p test_funcionamiento.py -v` pasó 9/9, incluida la interacción con el chat y la presentación de respuesta y detalle con el agente simulado.

## 27/11/2026 · Retirar restricciones añadidas · E1-09

El usuario reportó cuatro salidas reales: Instagram aprobado con «solo para Premium», email con un cupón inventado de $15 y pedido de legales para sostenerlo, WhatsApp frenado antes de los agentes y push con línea nueva y cuotas no confirmadas. Solicitó retirar los guardrails que no surjan de la guía.

Se revisaron las secciones 2–8 de la guía y los requisitos mínimos de la consigna. Los legales sí existen: la sección 6 los exige para descuentos, cuotas y envío sin cargo; la sección 8 pide un beneficio concreto con legales para recuperación. La consigna también exige no inventar datos. Se conservan esos requisitos. No se toma la oferta ficticia del redactor como un nuevo requisito que el usuario deba completar.

Se retiraron: el corte por regex de URL o fechas antes de redactar; la plantilla fija de WhatsApp; los filtros especiales sobre «Abre la app» y duraciones de mantenimiento en push; la revisión obligatoria en seis categorías y el bloqueo por citas que no coincidían literalmente. El revisor vuelve a un veredicto y una observación conjunta, exigiendo fundamento en la guía o el pedido. Repetir un saludo o una fórmula de empatía de la guía no equivale a repetir una campaña. El largo ideal de Instagram no es su máximo.

La respuesta final siempre incluye la pieza completa. Los datos necesarios sin definir aparecen como `[PENDIENTE: dato]`, con las aclaraciones al final. Si un borrador inventó algo, vuelve al redactor para retirarlo o marcar el dato, en vez de preguntar por condiciones legales de ese invento. Se conserva una ronda para acotar llamadas. Una pieza con marcadores no se guarda en el historial de aprobados.

La recuperación de la guía incluye voz, prohibiciones, reglas generales y política de entregas; luego canal, segmento y promoción aplicables, más tres fragmentos relevantes por similitud. Reglas de otros canales, segmentos, promociones y ejemplos no entran como contexto adicional. Los legales generales se pasan por separado al revisor, sin convertirlos en ofertas para la generación. Sin historial, Python conserva `antecedentes_a_evitar=[]` para no presentar un ejemplo de la guía como antecedente real.

Regresión inicial: 17/17 pruebas técnicas OK. Se están ejecutando las cuatro consultas originales con Groq y una copia temporal del CSV para contrastar los cambios con los casos reportados.

La primera tanda con el modelo 20B mostró una aprobación incorrecta de envío sin cargo no solicitado, dos errores HTTP 400 al generar nombres de tools inexistentes y un límite HTTP 429 de tokens/minuto. Una prueba con 120B conservando `ToolStrategy` también mostró el error de tool inexistente; el tamaño de modelo por sí solo no resolvía el transporte.

Se reemplazó la simulación de tools de salida por `ProviderStrategy` con JSON Schema nativo, soportado por Groq para GPT-OSS. Los esquemas solo fijan la forma de los datos; no agregan condiciones editoriales. La primera clasificación real con ese modo pasó. Se usa 120B por defecto para evaluar la calidad, con `HORNERO_MODELO` configurable y sin cambiar el `.env` local del usuario. `langchain>=1.2` declara el mínimo necesario para esta opción; el lock instalado ya lo cumple. Las consultas de comparación se espacian para no confundir el límite del proveedor con una falla editorial.

El brief ya no tiene un campo `datos_faltantes`: las pruebas mostraron que el modelo lo llenaba con datos opcionales y luego los convertía en obligaciones. Los tres roles reciben canal, segmento y promoción extraídos del pedido. La generación usa el pedido y las reglas aplicables; el revisor recibe además los legales condicionales. Se usa razonamiento medio en estrategia, redacción y revisión, y bajo para clasificar.

Cierre técnico de E1-09: 21/21 pruebas locales OK, comprobación de dependencias sin conflictos, script de funcionamiento sin API OK y servidor reiniciado con los cambios en 8502. Se agregaron regresiones para no mezclar contextos, preservar enlaces provistos, retirar enlaces/códigos improvisados y evitar CTA vacíos en WhatsApp. Las pruebas reales se hicieron sobre copias del CSV. Los cambios quedan locales, sin commit ni push. Esto cierra el ajuste de restricciones y presentación; la calidad editorial E1-04 sigue en evaluación.

En WhatsApp el redactor genera el cuerpo; el código añade un único enlace para CTA y bases, tomado de las fuentes, o `[PENDIENTE: enlace a bases]`. No se verifica el sitio ni se exige una validación "oficial". Se descartan enlaces generados y cláusulas de código promocional improvisadas cuando no se pidió código. Se evitan los CTA vacíos tras separar el enlace. Las aclaraciones finales se concentran en los marcadores reales, no en requisitos adicionales inventados por el revisor. Para Push se aclara la acción de abrir la app respetando el voseo, sin exigir la cadena literal «Abre la app».

Se completó una tanda real de las cuatro consultas con el CSV temporal y se hicieron regresiones puntuales de WhatsApp. El anuncio dejó de pedir nombre, materiales, imagen y fecha; el email quedó con un único marcador de beneficio y condiciones. Otras iteraciones todavía mostraron errores semánticos (propiedades o financiación no confirmadas y confusiones con los enlaces), por lo que E1-04 no se declara cerrada. Los ajustes de formato y procedencia de enlaces se comprobaron además con pruebas locales. Algunas llamadas reales tardaron 50–100 s, incluyendo carga inicial y esperas del proveedor; no se usa esa tanda como evaluación estadística ni como tabla de tiempos de Etapa 2. Reportes intermedios en `.cache/` local, no versionados. CSV original intacto.

## 27/11/2026 ? Volver al modelo original ? E1-04

Por pedido del usuario, Marketing vuelve a `openai/gpt-oss-20b` como modelo predeterminado y en `.env.example`. El trabajo sobre calidad debe centrarse en los prompts y el flujo con ese modelo. Se conserva el formato JSON nativo entre roles. La prueba con 120B queda como antecedente; no es la configuraci?n vigente. La evaluaci?n editorial con 20B sigue pendiente.

Verificacion del cambio: 21/21 tests locales OK; modelo efectivo de `_llm()` confirmado como `openai/gpt-oss-20b` sin invocar la API. Aplicacion reiniciada en el puerto 8502. No se repitio la tanda editorial con Groq.

## 27/11/2026 ? Evaluacion con 20B y revision del RAG ? E1-04

La primera tanda con razonamiento medio produjo tres errores 400 de JSON y una clasificacion que no reconocio email. Se cambio a razonamiento bajo y se aclaro el canal en el prompt. Los 21 tests y una prueba real de funcionamiento pasaron. Una segunda tanda completo las cuatro consultas usando una copia del CSV, pero no cierra la evaluacion editorial: Instagram incluyo materiales resistentes no confirmados; el email invento cupon y contacto y el revisor repitio observaciones; WhatsApp agrego primera compra; el push excedio el largo aun despues de una correccion.

Inspeccion del RAG con consultas representativas: devolvio reglas de Instagram y Premium, y la seccion de recuperacion para el email. Recupera reglas generales y filtros por canal, segmento y promocion, y hasta tres fragmentos por similitud; aparecieron fragmentos de poca relevancia. La seccion de recuperacion depende de quedar entre esos tres resultados y el filtrado depende de una clasificacion previa. No hay evidencia de que la recuperacion explique por si sola las afirmaciones inventadas: las instrucciones relevantes tambien llegan a los agentes. Falta evaluar recuperacion con las consultas exactas y mejorar trazabilidad, prompts y revision. El CSV original permanece intacto.

## 27/11/2026 · Revisar contexto para las cuatro consultas · E1-04

Se reconstruyó la recuperación para los textos exactos de las cuatro consultas con los campos previstos y el historial original: `.cache/contexto-e1-04.json` conserva la salida local completa. No es una traza capturada de los mensajes de una ejecución real. Instagram incluyó reglas de Instagram y Premium; email incluyó recuperación; WhatsApp incluyó descuento y Nuevos; push incluyó Push y Recurrentes. Sin embargo, recuperación apareció también por similitud en WhatsApp y push. Algunos otros fragmentos eran poco relevantes.

El estratega recibe pedido, guía sin los legales generales e historial; el redactor recibe pedido, reglas, estrategia y controles de formato; el revisor recibe reglas, legales condicionales, un antecedente y pieza. El clasificador ahora identifica si se trata de recuperación y esa sección se selecciona por ese campo, evitando incluirla en otros pedidos por similitud. La corrección depende de la clasificación y debe seguir evaluándose. Se dejó de ocultar el resto de observaciones del revisor cuando hay marcadores pendientes, y se pidió una revisión breve sin repetir puntos. No se garantiza que el modelo lo cumpla.

Validación: 22 tests locales y una ejecución real completa del grafo con Groq, sin evaluación editorial. Al probar los cuatro clasificadores, los cuatro identificaron bien canal y recuperación, pero email infirió Recurrentes sin que se pidiera. Tras aclarar el prompt, una nueva prueba de ese email devolvió segmento omitido y recuperación verdadera. La tanda editorial completa todavía debe repetirse con estos cambios; E1-04 y E1-05 siguen abiertas. El CSV original quedó intacto.

Tanda editorial posterior: Instagram fue aprobado con materiales de alta calidad no respaldados; email falló por límite 429 de Groq; WhatsApp quedó pendiente por enlace y añadió un marcador [LINK] duplicado; push fue aprobado con cuotas no solicitadas. Se agregó la limpieza del marcador redundante de enlace y los 22 tests locales siguen pasando. Una corrida no demuestra estabilidad: sigue pendiente resolver la revisión de afirmaciones y ofertas no respaldadas y repetir la evaluación, incluido el email. Las pruebas usaron CSV temporal.

## 27/11/2026 · Simplificar la recuperación · E1-04

Por pedido del usuario se mantiene el RAG y se evitan decisiones para casos particulares. La consigna exige RAG, no proveer toda la guía. Se retiró el campo específico de recuperación del clasificador: ahora el buscador semántico puede recuperar esa sección y los tres roles reciben la instrucción general de aplicar cada fragmento solo si corresponde al pedido. Se conservan las reglas generales y las reglas de canal, segmento y promoción identificados, pues la búsqueda semántica les asignó puntajes bajos en algunos casos pertinentes. El umbral de similitud no se ajustó a las cuatro consultas: el puntaje de recuperación fue alto también en un push que no trataba de recuperar clientes. La selección sigue dependiendo de la clasificación del canal, segmento y promoción y la relevancia del contexto debe evaluarse con más variantes.

Se retiró el borrado automático de frases de WhatsApp que contenían «código»: podía ocultar contenido válido y prevenir que el revisor lo examinara. El revisor recibe los antecedentes disponibles y un pedido general de verificar el respaldo de características y condiciones. Estas instrucciones no garantizan detección. Las 21 pruebas locales pasaron y el script funcional sin API verificó la reutilización real del índice y un CSV temporal.

Se hizo una sola tanda acotada en Groq para email y push. El email generó un texto sin beneficio y fue aprobado pese a que la sección recuperada de la guía exige beneficio con legales; push recibió error 429 y no se pudo evaluar. El CSV original quedó intacto. La clasificación por recuperación se había probado previamente, pero ese enfoque se reemplazó y su resultado no valida el actual. El seguimiento de E1-04 debe resolver el uso de las reglas recuperadas, evitar ofertas inventadas y verificar nuevamente las cuatro consultas, sin cambiar de modelo. Las salidas detalladas de la tanda están en `.cache/evaluacion-rag-dos-casos.json` local.

## 27/11/2026 · Intento de corrida completa · E1-04

Se pidió al estratega sintetizar en el enfoque los hechos y reglas aplicables y se pasó el resumen al revisor. Una versión con dos campos adicionales falló en Groq al generar el email porque faltaban esos campos en el JSON; se retiraron y se conservó la indicación dentro del campo de enfoque existente. Se limitó la respuesta de cada llamada a 1024 tokens para reducir la reserva de capacidad; queda por verificar en ejecuciones reales que no trunque las respuestas.

La tanda inicial recibió un límite por minuto. En el segundo intento, Instagram terminó con «durabilidad» sin respaldo claro y el revisor aprobó; email falló por el esquema adicional, luego retirado; WhatsApp recibió error 429 por el límite diario de 200.000 tokens de la cuenta. Groq estimó unos 16 minutos hasta aceptar la solicitud rechazada; eso no garantiza capacidad para una tanda completa. Se detuvo la tanda para evitar reintentos inútiles. La versión posterior al retiro de los campos no tiene una corrida real completa. Las 21 pruebas locales y el script funcional sin API pasaron; CSV original intacto. E1-04 continúa en curso.

## 27/11/2026 · Criterio sobre datos inventados · E1-04

El usuario aclaró que debe controlarse la invención de datos concretos, sin exigir respaldo técnico para cada expresión publicitaria general. La mención anterior de «durabilidad» no debe tratarse automáticamente como incumplimiento. Se ajustaron los prompts y AGENTS para distinguir expresiones generales de especificaciones verificables, precios, plazos, garantías y condiciones comerciales; se mantiene la guía de marca. Falta evaluar el cambio en una corrida real.

## 29/11/2026 · Última tanda de revisión · E1-04

Por pedido del usuario se ejecutó una sola tanda de las cuatro consultas oficiales con el modelo original, espaciando consultas y usando una copia temporal del historial. Las cuatro completaron el recorrido y el CSV original quedó intacto. Instagram fue aprobado; WhatsApp quedó como borrador con el enlace a bases pendiente y no se guardó; el push aprobado mencionó una nueva gama que el pedido no había confirmado. En el email de recuperación, el segundo borrador inventó un cupón del 10 %, un código, una fecha y condiciones que no estaban en el pedido. El revisor dejó el borrador sin aprobar, pero no identificó la invención y agregó observaciones erróneas. Es un problema grave pendiente, no una falla de formato menor. El reporte completo está en `.cache/evaluacion-e1-2026-11-29.json`, local y no versionado.

La sección 7 de la guía enumera beneficios y enfoques para los segmentos; la sección 8 exige un beneficio concreto con legales para recuperación y da un cupón como ejemplo, sin establecer porcentaje, código ni vigencia. La prohibición explícita de inventar datos figura en la consigna. Esta tanda no cierra E1-04 y no demuestra que la generación o revisión sean confiables para ofertas no definidas.

## 29/11/2026 · Decisión para el informe: beneficio sin definir · E1-04, D-01

Decisión de diseño acordada con Mati D: cuando la guía exija un beneficio y el pedido no lo defina, el agente redacta el mensaje completo con `[PENDIENTE: beneficio a definir]`, sin elegir una promoción ni inventar porcentaje, código o vigencia. Sus condiciones legales también quedan pendientes. Si el beneficio fue indicado, se utiliza. El Revisor puede aprobar la respuesta con marcadores cuando estos son la salida acordada para no inventar y el resto de la pieza cumple; si el pedido solicita guardarla, también puede registrarse con sus marcadores. Esta decisión aborda la tensión entre la guía, que pide un beneficio con legales en recuperación; la consigna, que prohíbe inventar datos; y la consulta de prueba, que no aporta el beneficio. Incluir esta justificación en el informe; no atribuir el marcador literal a una exigencia textual del TP.

Prueba real posterior con el email oficial y modelo original: el flujo terminó en 65 segundos sobre un CSV temporal, pero no respetó la decisión. El segundo borrador inventó un cupón de 10 % y vigencia de 30 días en vez de usar el marcador; el revisor no identificó la invención y mantuvo el borrador sin aprobar por otras observaciones. Resultado: corrección no validada, E1-04 continúa abierta. El CSV original quedó intacto. Reporte local no versionado: `.cache/evaluacion-beneficio-2026-11-29.json`. No se repitió la llamada.

## 29/11/2026 · Beneficios y condiciones del historial · E1-04, D-01

Mati D decidió que se puede tomar como referencia un beneficio de una pieza similar aprobada en el historial, por ejemplo el cupón de 10 % del email de recuperación. Esto es una decisión de diseño para abordar la tensión entre la guía, que exige un beneficio con legales; el pedido de prueba, que no lo especifica; y la instrucción de no inventar datos. El antecedente no confirma una oferta vigente: no se trasladan como actuales sus fechas o códigos y se usan marcadores para condiciones no proporcionadas. Si no hay un antecedente pertinente, se mantiene `[beneficio a definir]`. Para emails, la guía ubica los legales al pie; el asunto está en el campo título y la guía exige un botón. Esta decisión y sus límites deben explicarse en el informe. La versión ajustada no fue evaluada con Groq.

Prueba real posterior, una sola consulta del email oficial y CSV temporal: se generó un cupón de 10 % con asunto y botón, pero el modelo inventó el código RECUERDA10 y omitió los legales. El revisor solicitó legales, pero no detectó el código inventado; la pieza terminó sin aprobar. La prueba no valida el criterio acordado y E1-04 sigue abierta. El CSV original quedó intacto. Reporte local: `.cache/evaluacion-beneficio-2026-11-29.json`.

## 29/11/2026 · Revisar el incumplimiento de instrucciones · E1-04

Inspección local de la última traza: el primer borrador omitió el beneficio, la revisión pidió agregarlo e informó erróneamente que faltaban saludo y botón; el segundo borrador agregó un código ausente de las fuentes. La revisión final no detectó esa invención. No puede demostrarse la causa interna del modelo, pero la secuencia expone una corrección que no respeta las fuentes. Además, el redactor no recibía las plantillas legales generales cuando el beneficio surgía del historial y el pedido original no incluía promoción.

Se colocó primero una instrucción operativa de contraste con fuentes y se aclaró que borradores, brief y observaciones no autorizan hechos nuevos. Un dato ausente se omite o se indica con marcador; la corrección también debe respetarlo. El revisor debe contrastar códigos y demás datos antes de evaluar estilo, y reconocer título/asunto y representación textual de botón. El redactor recibe las plantillas legales como instrucciones condicionales, sin tomarlas como promociones vigentes. Se retiraron algunas instrucciones redundantes. La verificación local pasó 23 tests y el script de funcionamiento sin API; no se hicieron llamadas a Groq y no se afirma que el modelo haya mejorado. Aplicación reiniciada para cargar cambios.

Prueba real posterior autorizada: una consulta del email, 83,7 s, CSV temporal. El texto incorporó el legal al pie con DD/MM como fechas pendientes y la cláusula de no acumulación, pero inventó RECUERDA10 y soporte@hornero.com. El revisor no detectó esos datos e indicó que faltaba la cláusula que sí estaba presente. Terminó sin aprobar. No se valida la corrección; el problema de fidelidad a fuentes y revisión persiste. CSV original intacto; no se repitió la consulta.

## 29/11/2026 · Fuentes visibles y prompts ordenados · E1-04

Se reemplazaron instrucciones acumuladas por bloques de fuentes/beneficios, datos/marcadores, alcance editorial y legales. Los tres roles comparten la política: el tipo y porcentaje de un beneficio pueden tomarse de un antecedente pertinente cuando la guía lo exige y el pedido no lo define; códigos, vigencias y condiciones actuales no se deducen de ese antecedente. El revisor devuelve `comprobacion_datos` con dato, fuente, cita y resultado antes de la revisión editorial. La interfaz muestra esta comprobación y la corrección la recibe para contrastarla con las fuentes originales. La evaluación continúa a cargo del modelo: no se agregó un filtro determinístico de beneficios o códigos.

Verificación local: 24 tests OK desde la carpeta del TP, incluido uno que verifica que las comprobaciones se preserven y lleguen a la corrección; script funcional sin API OK (dependencias, interfaces, RAG e historial temporal). Los dos primeros intentos reales se cortaron al llegar al revisor: Groq rechazaba el esquema porque el nuevo campo tenía valor por defecto y no figuraba como obligatorio. Se corrigió ese contrato y se actualizaron los tests simulados. Esos intentos también consumieron llamadas previas de clasificación y redacción; no cuentan como evaluaciones completas.

La corrida completa posterior del email oficial tardó 55 s, con modelo original y CSV temporal. No generó código ni fecha concreta; incorporó fechas DD/MM pendientes y legales. No terminó aprobada. La primera revisión reconoció el 10 % del antecedente 2026-10-23, pero pidió botón/contacto ya presentes y objetó una cláusula legal aplicable. La revisión final declaró sin respaldo ese mismo beneficio y citó el borrador en vez de las fuentes. La nueva lista permite observar la contradicción, pero no garantiza una revisión correcta. E1-04 sigue abierta. Reporte local no versionado: `.cache/evaluacion-revision-estructurada-2026-11-29.json`. CSV original intacto; no se hicieron más llamadas tras esta corrida.

## 29/11/2026 · Comparación puntual con GPT-OSS 120B · E1-04

Por pedido del usuario se ejecutó el mismo email con `openai/gpt-oss-120b`, solo mediante variable de entorno del proceso. Se mantuvieron prompts, RAG, historial, esfuerzo low y máximo de salida de 1024 tokens. No se editó `.env` ni el modelo predeterminado. Una corrida completa, 97,3 s, CSV temporal y original intacto. Reporte con entradas y salidas: `.cache/evaluacion-120b-2026-11-29.json`, local no versionado.

El revisor aprobó tras una corrección. Mantuvo el beneficio del 10 % como referencia del antecedente y dejó código y fecha con marcadores, sin negar después el respaldo del historial. Sin embargo, el texto agregó un teléfono incompleto `+54 9 ...`; el legal omitió el inicio de vigencia y la condición de stock de la plantilla suministrada. La revisión pidió agregar una referencia a Bases y condiciones al email aunque la instrucción recuperada asigna ese enlace a WhatsApp, y citó como evidencia legal el texto redactado, que no aparece literalmente en la fuente. La aprobación automática no demuestra cumplimiento editorial. Esta única comparación sugiere influencia de la capacidad del modelo en la consistencia, pero no permite atribuir toda la falla al 20B ni validar las cuatro consultas. No se repitió la prueba.

## 29/11/2026 · Decisión compartida y selección de evidencia · E1-04

Tras una revisión independiente sin historial de conversación, se implementaron tres cambios acordados: el estratega entrega `beneficio_elegido` con descripción, valor, promociones, origen, referencia, cita y datos pendientes; redactor y revisor reciben la misma decisión junto con las fuentes originales. La promoción explícita inicial se presenta a los roles como `promocion_solicitada`, diferenciada del beneficio que la guía pueda exigir y el historial permitir. La decisión del estratega no pasa a ser una fuente que autorice datos nuevos: el revisor debe contrastarla con los documentos recibidos.

La herramienta de historial conserva los filtros y las últimas tres piezas, pero ahora devuelve su texto completo, sin el recorte de 320 caracteres. Después de la decisión del estratega, el código selecciona las plantillas recuperadas correspondientes a sus promociones (incluidas combinaciones), retirando las demás de la entrada de redactor y revisor. Estos roles siguen redactando e integrando el legal: no se agregó montaje automático de cláusulas ni validación determinística de citas o promociones. WhatsApp usa las promociones elegidas para distinguir enlace a bases de un enlace informativo, también cuando el beneficio surge del historial.

Se conservan los tres roles, StateGraph, RAG persistente, tools de historial y contrato de interfaz exigidos por la consigna (pp. 2–4). La selección de contexto y la distribución de responsabilidades son decisiones permitidas por el TP. Verificación: 27 tests OK desde la carpeta del TP; script funcional sin API OK (interfaces, dependencias, RAG e historial temporal; CSV original intacto); esquema del brief revisado localmente para que todos los campos sean obligatorios conforme al contrato estricto de Groq. No se realizaron llamadas al modelo. E1-04 continúa en curso: las pruebas simuladas verifican el transporte de la decisión y selección de plantillas, no la calidad de la decisión del modelo ni la fidelidad editorial final.

## 29/11/2026 · Contratos determinísticos de evidencia · E1-04

Se acordó incorporar controles objetivos de fuentes, citas y coherencia del veredicto. El módulo `evidencia.py` crea un catálogo con identificadores derivados del tipo y contenido de las fuentes originales: pedido, fragmentos de guía recuperados, legales aplicables y textos completos del historial. No incluye el borrador, el brief ni observaciones como fuentes. El revisor devuelve `fuente_id` y cita literal por dato respaldado; el catálogo también llega al redactor para contrastar las correcciones.

Python comprueba que el ID exista, que la cita no esté vacía y aparezca en esa fuente, y que una referencia al historial no se presente como respaldo del pedido/guía. La normalización admite espacios, saltos y formas Unicode equivalentes, conservando puntuación, mayúsculas y palabras. No se elimina ni inventa texto para hacer coincidir una cita. Si falla el contrato, o el revisor declara `sin_respaldo`, el veredicto pasa a `corregir` aunque el modelo haya aprobado o pedido datos. Los hallazgos llegan a la corrección existente; si persisten al final, el borrador se muestra sin guardarse. Los marcadores no requieren citas y siguen siendo aprobables.

Alcance: estos controles no demuestran implicación semántica, vigencia comercial ni que el revisor haya enumerado todos los datos; una cita existente puede ser irrelevante. No se agregaron filtros por palabras/números ni nuevas prohibiciones publicitarias, y el montaje legal sigue en los agentes. Se conserva el diseño exigido por la consigna. Verificación local: 35 tests OK (fuentes inexistentes, citas atribuidas a otro documento, normalización, coherencia, preservación del borrador y no escritura), script funcional sin API OK y esquemas revisados localmente con campos obligatorios/objetos cerrados. CSV original intacto. Sin llamadas al modelo: E1-04 no se cierra ni se afirma mejora editorial real.

Prueba real posterior autorizada: una consulta del email oficial con `openai/gpt-oss-20b`, historial temporal y configuración habitual de esfuerzo/límite de salida. A los 12,1 s Groq devolvió HTTP 400 `json_validate_failed` con `failed_generation` vacío. La traza conserva la clasificación correcta del pedido; el error ocurrió en la generación estructurada del brief del estratega, antes de redactar o revisar. No se obtuvo pieza ni se ejercitaron los contratos de evidencia con una revisión real. No se puede atribuir la causa a truncamiento, complejidad del esquema o incumplimiento de un campo sin el contenido fallido. CSV original intacto. Reporte local: `.cache/evaluacion-contratos-2026-11-29.json`. No se repitió la llamada; E1-04 continúa abierta también por esta falla de integración.

## 29/11/2026 · Diagnóstico del JSON y presupuesto de salida · E1-04

Corrección del diagnóstico anterior: la traza solo envolvía `_consultar`; el estratega llama al proveedor por otra ruta. La falta de un resultado del redactor no permitía afirmar que hubiera fallado el estratega. Se capturó localmente la solicitud real sin red: `strict: true` llega a Groq y el esquema cumple campos obligatorios/objetos cerrados. Se agregó una prueba del contrato enviado. No se encontró un defecto de esquema demostrable.

Se amplió el máximo de salida del estratega a 2048 y del revisor a 3072 tokens, manteniendo 1024 para la clasificación. Un intento instrumentado tras ampliar solo estratega/revisor volvió a fallar, pero registró dos respuestas completas con `stop` (clasificador y estratega); el fallo corresponde al redactor. Reporte local: `.cache/evaluacion-presupuesto-2026-11-29.json`. Se amplió también el redactor a 2048 y se identificó explícitamente cada etapa en la traza de prueba. No se cambiaron modelo, esfuerzo, reglas comerciales ni esquemas como parte de este ajuste.

La siguiente corrida del email completó en 62,5 s con 20B y CSV temporal; los cuatro pasos terminaron con `stop`, usando respectivamente 73, 293, 151 y 522 tokens de salida. No demuestra que el fallo previo fuera por límite: las generaciones rechazadas no incluyen uso ni contenido. La integración se ejecutó en esta corrida, pero no se considera resuelta su confiabilidad. El resultado fue aprobado automáticamente y conserva el beneficio del 10 %, pero copió del antecedente las fechas 23/10–23/11 y omitió el canal directo requerido por la guía. El estratega atribuyó erróneamente el beneficio a la guía y no señaló datos pendientes. El revisor citó correctamente el historial para las fechas; por eso el control literal no falló, aunque ese antecedente no autorice vigencia actual. Los controles mecánicos no resuelven ese error semántico. Reporte local con entradas, salidas y métricas (sin razonamiento interno): `.cache/evaluacion-presupuesto-redactor-2026-11-29.json`. CSV original intacto. No se hicieron más llamadas. Verificación local posterior: 36 tests OK; evaluación editorial sigue abierta.

## 29/11/2026 · Vigencia actual y contacto de recuperación · E1-04

Se corrigieron los dos incumplimientos identificados. El clasificador separa `vigencia` explícita del pedido de la referencia histórica; si falta, devuelve null. Esa información llega al estratega y al redactor como `vigencia_actual`: las fechas requeridas por el legal van como marcadores cuando no se conocen, aunque el estratega haya omitido anotarlas como pendientes. El catálogo indica el alcance limitado del historial. Cada comprobación del revisor incorpora `aspecto` para separar beneficio, vigencia, código, contacto, condición y especificación. El control impide usar el historial para autorizar aspectos distintos del beneficio de referencia, aunque la cita exista literalmente. No se añadieron detectores de fechas por expresiones particulares de esta corrida ni se bloquean fechas aportadas por el pedido.

El estratega identifica `requiere_contacto_directo` según la guía aplicable (incluye recuperación, sección 8), y transmite ese requisito a los roles siguientes. El revisor debe devolver en `contacto_directo` la frase literal de la pieza que ofrece contacto. Si es obligatorio y falta, está vacía o no aparece en el texto, Python exige corrección y no permite guardar. Invitar a responder al email es válido; no se exige una dirección o teléfono nuevo ni se interpreta el botón de compra como contacto. La clasificación semántica del requisito y de la frase sigue en los agentes; estos controles no garantizan detección de datos omitidos de la auditoría o mal clasificados.

Verificación: 40 tests OK desde la carpeta del TP, incluidos regresiones sobre citas históricas de vigencia/condiciones y contacto faltante; script funcional sin API OK; esquemas de Pedido, BriefEstrategico y Revision revisados localmente con campos obligatorios y objetos cerrados. CSV original intacto. Sin llamadas al modelo ni cierre editorial de E1-04. Estos ajustes quedan pendientes de una evaluación real conjunta, evitando llamadas después de cada cambio menor.

## 29/11/2026 · Tanda final de cuatro consultas · E1-04

Se ejecutaron las cuatro consultas oficiales en secuencia con `openai/gpt-oss-20b`, versión actual y una copia temporal del CSV. No se cambiaron prompts entre consultas ni se repitieron consultas completas; se conservaron la ronda de corrección y los reintentos del cliente ya configurados. Reporte local con entradas, salidas y métricas: `.cache/evaluacion-final-cuatro-2026-11-29.json`. Copia temporal resultante: `.cache/historial-check-final-2026-11-29.csv`. Ambos son locales, no versionados.

| Consulta | Tiempo | Resultado y evidencia |
| --- | --- | --- |
| Instagram Premium | 106,0 s | Dos redacciones y revisiones; terminó `corregir`. El revisor declaró sin respaldo acceso anticipado/atención preferencial, aunque la sección Premium sí estaba en sus fuentes. La revisión final afirmó haber eliminado menciones que seguían presentes. |
| Email recuperación | 181,3 s | Terminó `corregir`. El redactor conservó vigencia histórica 23/10–23/11; el control por aspecto impidió aprobar esas fechas. La corrección agregó contacto directo, pero no reemplazó las fechas por marcadores. El control literal también rechazó citas válidas envueltas por el modelo en comillas externas: es un falso rechazo de presentación que debe resolverse sin aceptar paráfrasis. El modelo trató una frase creativa de invitación a responder como un dato de contacto respaldado solo por historial, generando otra objeción innecesaria. |
| WhatsApp Nuevos, 15 % Cocina y guardar | 143,5 s | Terminó `corregir`, no guardó. Estratega/revisor trataron el descuento explícito del pedido como pendiente o sin respaldo. El enlace a bases quedó como marcador; la revisión declaró marcadores y ajustes que no estaban en la pieza. |
| Push Recurrentes | 19,9 s | Clasificación y estrategia completadas; HTTP 429 al llegar a redacción. Groq informó límite diario de 200.000 tokens, con 196.004 usados y 4.595 solicitados. No se obtuvo pieza y no se evalúa calidad editorial de este caso. |

Las respuestas exitosas informaron 72.069 tokens totales (incluye entradas y salidas; no es una medición completa de solicitudes rechazadas o reintentos). Los primeros tres casos hicieron seis llamadas exitosas cada uno; el push, dos. El tiempo total de consultas fue 450,7 s e incluye esperas de API. No hubo error de JSON en las llamadas completadas de esta tanda, pero no se infiere confiabilidad general. El CSV original quedó idéntico y el temporal conservó sus ocho filas: ninguna pieza nueva guardada. No se cierra E1-04 ni se avanza E1-05. No se hicieron más llamadas ni ajustes de código tras observar estos resultados. Quedan fallas de interpretación del pedido/fuentes y falsos rechazos en los controles; los tests simulados no representan una validación editorial real.


## 29/11/2026 · Reorganización del contexto y autoridad de fuentes · E1-04

Se consolidó el contexto por fuente, datos del pedido y decisiones del estratega. El redactor recibe guía, legales aplicables, decisiones y solo el resumen `antecedentes_a_evitar`; ya no recibe todo el historial. El revisor recibe el catálogo de fuentes autorizadas y los hechos explícitos del pedido con su cita literal e ID de fuente. El historial queda fuera de ese catálogo y sirve para evitar repeticiones, no para autorizar beneficios actuales. Esto corrige la discrepancia con la instrucción de la consigna de no inventar beneficios y con la política vigente del repositorio; sustituye la decisión previa que permitía tomar el tipo/porcentaje de un beneficio del historial. Si falta un beneficio que la guía exige, se usa `[beneficio a definir]` y sus datos legales pendientes, según la decisión registrada arriba.

Se retiró el filtro textual que descartaba errores del revisor mediante una búsqueda parcial, que podía ocultar errores no relacionados. Los datos explícitos se validan con una cita trazable del pedido. Verificación local: 40 tests OK; `python scripts/verificar_funcionamiento.py` OK (imports, ambas interfaces, RAG persistido de 26 chunks y CSV temporal, original intacto). No se ejecutó una nueva consulta a Groq: E1-04 sigue en curso y no hay evidencia editorial nueva. Los cambios son portables entre Windows y macOS.


Ajuste complementario de esta misma revisión: las proyecciones se separaron por rol para no duplicar el texto completo del pedido y la guía en `fuentes`. El redactor recibe pedido y guía legibles; el revisor recibe el catálogo de autorizaciones y datos del pedido. Si el beneficio requerido queda pendiente, los legales aplicables viajan como `[PENDIENTE: legales aplicables al beneficio a definir]`; en WhatsApp, el enlace se presenta como Bases y condiciones aunque su URL siga pendiente. Las 40 pruebas y el script funcional se volvieron a ejecutar tras este ajuste y pasaron.


## 29/11/2026 · Contrato estricto y cambio de modelo · E1-04

La consulta exacta al email recibió primero HTTP 400. Una captura local, sin red, mostró que el esquema estricto de Groq no marcaba `beneficio_explicito` como requerido. Se cambió el campo a obligatorio nullable y se agregó una regresión que valida los campos `required` del clasificador. Con ese ajuste, una ejecución real exacta del email fue rechazada por Groq con HTTP 429 en 12,68 s, antes de producir pasos del grafo. El origen exacto del límite no se pudo confirmar; no se reintentó. No hay resultado editorial. El CSV original mantuvo su SHA-256 y la copia temporal conservó las ocho filas. Reporte: `.cache/evaluacion-email-contexto-ajuste-20261129-190218.json` (local, no versionado).

Por decisión de Mati D se elevó Marketing de `openai/gpt-oss-20b` con esfuerzo `low` a `openai/gpt-oss-120b` con esfuerzo `high`. Se actualizaron el valor local de `HORNERO_MODELO` sin mostrar otras variables del `.env`, el `.env.example`, el valor por defecto del código y README. La opción 120B y el esfuerzo alto están documentados por Groq: [modelos](https://console.groq.com/docs/models), [razonamiento](https://console.groq.com/docs/reasoning). Los ejemplos originales no cambian. Verificación local posterior: 42 tests OK y script de funcionamiento sin API OK. No se hizo llamada con 120B tras recibir el 429; la calidad de la nueva configuración todavía no está evaluada.


## 29/11/2026 · Reintento acotado con 120B/high · E1-04

Por indicación de Mati D se ejecutó la consulta oficial de email con `openai/gpt-oss-120b` y `reasoning_effort=high`, sobre copia temporal del CSV. Groq devolvió `BadRequestError` HTTP 400 a los 15,89 s. La llamada no produjo una respuesta visible ni pasos de agente, por lo que no se puede evaluar el contenido. Este reporte registra tipo y estado HTTP, pero no el cuerpo del error: no se afirma una causa. No se hicieron más llamadas. CSV original intacto; la copia temporal conserva ocho filas. Reporte local: `.cache/evaluacion-email-120b-high-20261129-190859.json`. Antes de otro intento, instrumentar la captura segura del diagnóstico de Groq (sin headers ni secretos) para localizar la etapa y evitar repetir a ciegas.


## 29/11/2026 · Preparar diagnóstico del HTTP 400 sin otra llamada · E1-04

La respuesta del intento anterior no permitió saber qué rol falló ni qué código de error envió Groq. Se revisaron sin red los esquemas JSON de Pedido, BriefEstrategico, Pieza, MensajeWhatsApp y Revision; todos se envían en modo estricto y declaran todos sus campos como requeridos. Se agregó identificación de fase (clasificador, estratega, redactor, revisor) y una traza con solo tipo, estado HTTP, código y parámetro. Se excluyen mensaje/cuerpo del proveedor, prompts, respuestas y credenciales.

Verificación local: 43 tests OK, incluidos los cinco contratos estrictos y la sanitización del diagnóstico; `python scripts/verificar_funcionamiento.py` OK, CSV original intacto. No se hizo otra llamada a Groq. Próximo intento: una consulta exacta de email con 120B/high; si falla, la traza identifica la fase y el código antes de decidir una corrección.


## 29/11/2026 · Diagnóstico de Redactor con 120B/high · E1-04

Se hizo el reintento instrumentado del email oficial con historial temporal. Groq alcanzó la fase Redactor y respondió HTTP 400, `code=json_validate_failed`, `type=invalid_request_error`. El clasificador y el estratega completaron sus llamadas; el borrador no se obtuvo, por lo que no hay pieza ni evaluación editorial. El catálogo local de schemas confirma que Pieza se envía con `strict=true`, todos los campos en `required` y objetos cerrados. Groq documenta soporte de JSON Schema estricto para GPT-OSS 120B ([Structured Outputs](https://console.groq.com/docs/structured-outputs), [modelo](https://console.groq.com/docs/model/openai/gpt-oss-120b)); la traza no incluye el mensaje/cuerpo del proveedor, así que queda sin confirmar si es un fallo de generación o una incompatibilidad específica. Se detienen las llamadas. CSV original intacto y copia temporal sin cambios, ocho filas. Reporte: `.cache/evaluacion-email-diagnostico-20261129-191602.json`. La traza segura y la revisión offline quedan disponibles para decidir el próximo ajuste sin repetir el flujo completo a ciegas.


## 29/11/2026 · Email con 120B/medium y más presupuesto de salida · E1-04

Se amplió el máximo de salida de Pieza/MensajeWhatsApp de 2048 a 4096 y se bajó el esfuerzo de razonamiento de `high` a `medium`, manteniendo `openai/gpt-oss-120b`. Las 44 pruebas unitarias y el script funcional sin API pasaron antes de la corrida. El email oficial corrió 88,5 s sobre copia temporal del CSV: clasificación, estrategia y redacción avanzaron; el Revisor fue rechazado con `RateLimitError`, HTTP 429, `rate_limit_exceeded`, tipo `tokens`. El fallo JSON 400 del Redactor no se repitió, pero no se puede atribuir la mejora al tope ampliado o al esfuerzo menor por separado. El Revisor no produjo respuesta y no hay texto final que evaluar. CSV original intacto; copia temporal sin cambios y ocho filas. Reporte local: `.cache/evaluacion-email-120b-medium-20261129-192505.json`. No se hicieron más llamadas por el límite de tokens. E1-04 sigue abierta.


## 29/11/2026 · Reintento de email 120B/medium · E1-04

A pedido de Mati D se repitió la consulta oficial con `openai/gpt-oss-120b`, esfuerzo `medium` y presupuesto de salida del Redactor en 4096. Tras 56,58 s, Groq devolvió `RateLimitError`, HTTP 429, `rate_limit_exceeded`, tipo `tokens`, en la fase Redactor. No se obtuvo borrador; no hay contenido editorial que evaluar. No se reintentó. El CSV original mantuvo su SHA-256 y la copia temporal no cambió; conserva ocho filas. Reporte local: `.cache/evaluacion-email-120b-medium-reintento-20261129-193042.json`. E1-04 permanece abierta hasta contar con una respuesta completa.


## 03/12/2026 · Email 120B/medium tras renovar tokens · E1-04

La consulta oficial «Escribí un email para recuperar a clientes que tuvieron problemas con una entrega» completó el grafo con `openai/gpt-oss-120b`/`medium` en 102,66 s: estratega, redactor, revisión, una corrección y segunda revisión. El resultado quedó como borrador pendiente, no aprobado, con `[PENDIENTE: beneficio]` y `[PENDIENTE: legales]`; esos marcadores respetan la decisión de diseño ante datos comerciales no definidos. El CSV original conservó su SHA-256 y la copia temporal no fue modificada. No se hizo otra consulta después de esta corrida capturada.

La combinación «Si tenés alguna duda o necesitás asistencia, respondé a este correo» y `[Botón: Obtener beneficio]` no se considera error: la primera es el canal directo que pide la guía para recuperación; el segundo es la acción promocional. No se objeta «Estamos revisando lo ocurrido y tomando medidas para que no se repita»: la guía pide contar qué se hace para mejorar y no se promete un plazo.

La falla de revisión sí revela una contradicción del prompt. En la primera revisión, el modelo clasificó `[beneficio a definir]` como `sin_respaldo` y pidió quitarlo o usar un marcador, aunque ya era un marcador. En la segunda, lo reconoció como marcador y aun así devolvió `pedir_datos`. El prompt indicaba tanto «Si falta un beneficio exigido, pedí uno» como «Aprobá si cumple, incluidos los marcadores». Se quitó la instrucción de pedir un beneficio y se aclaró que el marcador acordado no desaprueba por sí solo: si el resto cumple, el Revisor puede aprobarlo. La corrección conserva la verificación determinística de que un marcador literal no se clasifique como dato sin respaldo. La revisión editorial de email queda por repetir; no se hicieron nuevas llamadas al modelo.

Nota operativa: la primera ejecución del día llegó a devolver el flujo, pero el proceso falló al imprimir un emoji en la consola Windows con codificación `cp1252`; por eso no quedó capturada su salida. Se repitió una vez con salida ASCII escapada para poder revisar el borrador. La segunda salida es la evidencia citada arriba.


## 03/12/2026 · Email 120B/medium tras aclarar el veredicto de marcadores · E1-04

Se repitió una sola vez el email oficial sobre copia temporal del historial con `openai/gpt-oss-120b` y esfuerzo `medium`. El grafo completó estratega, redactor y revisor en 46,73 s; el Revisor aprobó en la primera revisión. Clasificó `[beneficio a definir]` y `[PENDIENTE: legales aplicables al beneficio a definir]` como `marcador`, no como dato sin respaldo. La salida no inventó una promoción concreta y mantuvo un botón más el canal directo por respuesta al email. No se observó un incumplimiento grave de la guía o la consigna que justifique otra corrección. No se pidió guardar: los hashes del CSV original y de la copia temporal se mantuvieron iguales. E1-04 sigue abierta hasta evaluar las otras tres consultas oficiales.

### Texto para el informe final · D-01

La guía de marca pide un beneficio concreto y sus legales para recuperar clientes, pero solo da un cupón como ejemplo: no incluye un catálogo de beneficios u ofertas autorizadas. La consigna exige no inventar datos como precios, plazos o códigos, y el pedido de prueba no especifica ningún beneficio. Por eso decidimos entregar el email completo con `[beneficio a definir]` y los legales marcados como pendientes, en lugar de inventar una promoción. No es un olvido ni una falta de revisión: en la corrida real del 03/12/2026, el Revisor identificó ambos campos como marcadores y aprobó la pieza. El pedido no solicitó guardarla, por eso el CSV quedó intacto; si se pide guardar una pieza aprobada con marcadores, se registra tal cual.


## 03/12/2026 · Cierre de E1-04 y E1-05 · cuatro consultas oficiales

| Consulta | Resultado real | Duración |
| --- | --- | ---: |
| Instagram Premium, muebles de exterior | Revisor aprobó después de una corrección | 100,90 s |
| Email de recuperación de entrega | Revisor aprobó con `[beneficio a definir]` y legales pendientes | 46,73 s |
| WhatsApp Nuevos, 15 % en Cocina y guardar | Revisor aprobó con el enlace a bases marcado; se agregó una fila al CSV | 64,26 s |
| Push Recurrentes, aires acondicionados | Revisor aprobó; Mati D revisó y aprobó la salida | 79,97 s |

El CSV pasó de ocho a nueve registros. La nueva fila es el WhatsApp aprobado, guardado con tildes y emojis UTF-8; conserva `[PENDIENTE: enlace a bases]` porque el pedido no proporcionó una URL oficial. La copia temporal de la corrida confirmó la escritura antes de registrar la misma pieza en el archivo de entrega. No se guardaron Instagram, Email ni Push porque esos pedidos no solicitaron guardado.

Verificación técnica al cierre: `python -m unittest discover -s tests -v` ejecutó 44 tests, todos OK. `python scripts/verificar_funcionamiento.py` pasó después de actualizar el CSV: dependencias, ambas interfaces, PDF, 26 chunks, FAISS, lectura y escritura temporal y CSV original intacto. La suite y el script no consumen API de Groq. No se ejecutó la verificación `--live` adicional porque las cuatro consultas se probaron individualmente.
