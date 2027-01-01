# memoria.md — Memoria institucional del proyecto

> Acumula decisiones de diseño, conceptos clave del dominio y lecciones aprendidas.
> **Nunca se borra** — se agrega al inicio de cada entrada nueva.
> Para el estado operativo de la última sesión, ver `handoff.md`.
>
> **Actualizar al cierre de sesión** cuando: se tomó una decisión de diseño, se aclaró
> un concepto del dominio, se descartó algo con razonamiento, o se aprendió una lección
> que evita repetir un error. No esperar a que Jordi lo pida.

---

## 2026-12-31 — No perder mensajes tras una caída (v28.14.1)

- El 31-dic el servicio estuvo 5 h 20 min en 503 (también 17 h el 14-dic). Volvió con una visita directa a la URL. Causa probable, sin confirmar en logs: Render lo durmió y los pings de UptimeRobot no lo despertaron. No fue la cuota de 750 h: un servicio usa máx. 744 al mes.
- Al arrancar, el bot borraba los mensajes pendientes. Con ok de Jordi ahora se procesan. Como Telegram reintenta, se agregó un filtro por `update_id` para no duplicar gastos.

---

## 2026-12-01 — Foto del ticket en la página del gasto (v28.14.0)

- Pedido de Jordi: guardar la foto del ticket en Notion, lo más ligera posible sin perder legibilidad.
- Se pega como bloque de imagen en la página (no como propiedad «Ticket»): agregar una propiedad a Gastos es cambio de estructura y el Manual pide el ok de Jordi. Si la quiere para vistas de galería, se agrega después.
- Compresión: gris + autocontraste + WebP calidad 45, sin reescalar (Telegram ya manda ≤1280 px; bajar a 1000 ahorra poco y achica la letra de tickets largos). En pruebas: JPEG de Telegram ~110 KB → ~20–25 KB, legible; calidad 35 aún se lee. JPEG calidad 60 en gris pesa el doble que WebP. El autocontraste sube un poco el peso (amplifica ruido) pero rescata tinta térmica deslavada; se queda.
- Se comprime al recibir la foto (no al confirmar) para no guardar la foto original en RAM.

---

## 2026-11-30 — Corregir un ticket antes de confirmarlo (v28.13.2)

- Un ticket por foto no es «el último gasto» hasta que se confirma; las correcciones escritas mientras espera son del ticket. Se aplican solo los campos que el usuario nombra («solo la categoría» = subcategoría + presupuesto).
- `conversation_timeout` de PTB necesita JobQueue (el bot usa APScheduler aparte), por eso la caducidad del ticket (30 min) va con timestamp en `user_data`.

---

## 2026-11-30 — Reporte semanal en 3 bloques (v28.13.1)

- El LLM, aunque el prompt prohíba repetir el desglose, a veces escribe tablas sin «|» (renglones «HEYB25   $3,060»). `_limpiar_tablas_md` ahora las quita: solo si hay 2+ renglones seguidos de etiqueta corta (≤3 palabras) + monto, para no borrar frases como «En total $4,210».
- El bloque mostraba solo «vs anterior ▲$4,144» y la frase decía «$66 la semana pasada»: cifras correctas pero no se veía la relación. Ahora el bloque muestra el total anterior y la diferencia.
- Jordi propuso 3 bloques; se eligió así (Resumen · Categoría · Tarjeta, mismo ancho) en vez de un bloque largo.

---

## 2026-11-30 — Un solo estilo para todo lo que lleva números (v28.13.0)

- Jordi pidió revisar las demás respuestas que salían como texto o bullets y dejarlas igual de armoniosas que el bloque de gastos.
- Regla: si una respuesta tiene 2+ cifras, la tabla la arma el código (`_tabla_kv`) y el LLM solo comenta en una frase. Así nunca se parten renglones en el iPhone ni se inventan formatos.
- Sin emojis dentro de bloques monoespaciados: miden distinto en iOS y descuadran columnas.
- El primer renglón de cada bloque es una palabra corta («Categoría», «Ciclo»): el icono «</>» de Telegram tapa la esquina derecha.

---

## 2026-11-30 — Lista de consulta agrupada por categoría (v28.12.0)

- Jordi vio que el bloque de código se ve bien, pero el LLM agregaba abajo una tabla Markdown («| Categoría | Monto |») que Telegram no pinta. Eligió la opción de juntar todo en un solo bloque agrupado por categoría.
- Decisión: la agrupación se arma en código (`_tabla_por_categoria`), nunca la escribe el LLM. El total de cada categoría sale de `por_categoria` (total real aunque la lista venga recortada a 20).
- El LLM solo escribe una frase. Doble defensa contra tablas: regla en el prompt + `_limpiar_tablas_md`.

---

## 2026-11-30 — Varias peticiones en un mensaje (v28.11.0)

**Pedido de Jordi:** que atienda dos peticiones en un mismo mensaje, si es sostenible con la infraestructura gratis.
**Decisión:** el clasificador (que ya se llama en cada mensaje) puede devolver `varios` con las partes; cada parte pasa por el flujo normal, en orden. No hay llamada extra para los mensajes normales; uno con 2 peticiones gasta 2 clasificaciones más con el modelo rápido (~1–2 s más). Máximo 3 partes.
**Lo que hubo que arreglar para que fuera seguro:** las propuestas con botones se guardaban una por usuario, así que la segunda pisaba a la primera. Ahora cada una lleva su token. De paso apareció un bug viejo: «cambia el Oxxo a 200» se registraba como gasto nuevo por el atajo del formato estricto.
**Límite aceptado:** si dos partes abren el menú de categoría a la vez, gana la segunda. Es muy raro (varios gastos nuevos van por `multi_gasto`).

---

## 2026-11-30 — Conversación de siguiente nivel (v28.10.0)

**Pedido de Jordi:** «análisis profundo… desde los sesgos que yo tengo… que de verdad esté en un siguiente nivel la forma en que Nane y yo interactuamos».
**Lectura de cómo lo usan (los «sesgos»):** hablan por voz y se corrigen a media frase; señalan («ese», «el segundo», «este gasto») en vez de describir; responden (deslizar) a los mensajes del bot, sobre todo Nane a los avisos de gastos de Jordi; esperan que el bot se acuerde de lo que acaba de pasar, aunque Render se haya reiniciado; y quieren poder arrepentirse («no, déjalo como estaba»).
**Hallazgos en el código:** (1) la memoria persistente se corrompía al pasar de 1,900 caracteres, así que tras cada reinicio el bot olvidaba todo; (2) el bot no sabía a qué mensaje se respondía; (3) «el segundo» solo funcionaba para pedir links; (4) solo se podía borrar el último gasto; (5) no había deshacer; (6) «más caro» secuestraba consultas nuevas; (7) el redactor de consultas no veía la conversación y contestaba sin continuidad.
**Decisión:** concepto de «gasto en foco» (último registrado, mostrado, editado o citado) + última lista numerada como contexto del clasificador. Identificar un gasto es determinístico cuando se puede (enlace de Notion en el mensaje citado, número de la lista) y por búsqueda cuando no. Toda escritura sigue con confirmación ✅/❌; borrar = archivar.
**Descartado por ahora:** varias intenciones en un solo mensaje («registra el Oxxo y dime cuánto llevamos»). Duplica llamadas y complica la confirmación; se atiende la primera. Si se vuelve frecuente, es el siguiente paso.

---

## 2026-11-30 — Bot más conversacional, siempre gratis (v28.9.0)

**Pedido de Jordi:** que el bot sea mucho más conversacional, sobre todo para corregir cualquier gasto platicando («cambia la compra del Oxxo del jueves», «modifica esto») sin comandos, y que **nunca le cueste**.
**Factibilidad:** sí. Groq gratis da por modelo ~1,000 llamadas y ~200k tokens al día; cada consulta con contexto gasta 2 llamadas de 3–5k tokens. Render y Notion no limitan (el trabajo pesado es de Groq). Garantía de costo cero: no hay tarjeta en Groq, Render ni Notion; si se acaba lo gratis, el servicio deja de contestar, no cobra.
**Opciones evaluadas:** (1) conversación ligera con escalones de modelo — elegida; (2) lo mismo + Gemini Flash gratis de respaldo — más resiliente pero otra cuenta/clave; (3) agente libre con herramientas — gasta 3–5× tokens, exagerado para el plan gratis.
**Decisión (Jordi):** opción 1. El modelo rápido (`gpt-oss-20b`) clasifica, planea y hace insights; el de texto (`gpt-oss-120b`) redacta y platica. Como la cuota es por modelo, el límite casi se duplica. 429 → pausa ese modelo y usa el otro; si caen los dos, parser clásico.
**Diseño de la edición:** Groq solo dice cómo encontrar el gasto (`buscar`) y qué cambiar (`cambios`); la búsqueda en Notion es determinística (día exacto → ±2 días → últimos 45 días; comercio sin acentos y con tolerancia a erratas). Siempre propuesta con ✅/❌ antes de escribir; misma ruta de PATCH que /corregir. Si no dice qué cambiar, el bot muestra el gasto y pregunta; ese gasto queda como «el de la conversación».
**Si en el futuro Groq recorta el plan gratis:** la opción 2 (Gemini de respaldo) es el siguiente paso, no un plan de pago.

---

## 2026-11-29 — Sugerir categoría al corregir (v28.8.0)

**Pedido de Jordi:** el ticket de Combel (libro infantil para Ezra, FIL) se guardó como Abarrotes/Despensa. Quiere decirle al bot qué fue y que le recomiende categoría; él decide si la acepta o pide otra.
**Decisión:** el bot solo propone combinaciones del catálogo existente (`SC`/`PR`), validadas en código: nunca crea categorías (eso sería cambio de estructura en «Sistema (no tocar)»). Nada se escribe hasta que el usuario acepta; la escritura reusa `aplicar_edicion_contextual`, así no hay otra ruta de PATCH. El prompt lleva las reglas de la casa (todo lo de Ezra va al presupuesto Ezra; limpieza → Servicios).
**Detalle:** detector determinístico primero (tema «categoría/clasificar/presupuesto» + verbo de pedir), excluyendo consultas («cuánto gasté…»). Las respuestas «sí / otra / déjala» se leen por texto también, porque Jordi dicta por voz.

---

## 2026-11-28 — Comandos en lenguaje natural (v28.7.0)

**Pedido de Jordi:** por voz dijo «corre una prueba» y el bot respondió «No entendí». Decir o escribir el comando en palabras debe ser igual que usar la diagonal.
**Decisión:** detector determinístico primero (regex sobre el texto sin acentos) y la intención `comando` de Groq como respaldo. El detector no gasta llamadas a Groq y es predecible; es conservador a propósito: un número de 2+ dígitos lo anula, para que «pagué 350 de una prueba» siga siendo gasto. «Elimina el gasto de Uber» no es comando (no sabemos cuál); va a Groq.
**Lección:** un comando en palabras llega por `conv_gasto`, así que `conv_prueba`/`conv_corregir` no se enteran. Se fija su estado a mano con la API interna de PTB 21; si PTB cambia, solo se pierde el estado (queda en el log) y la diagonal sigue funcionando. De paso: los botones «Sí, eliminar» de «bórralo» no tenían handler fuera de `/eliminar`; ahora hay uno global.

---

## 2026-11-28 — El icono «</>» de Telegram tapaba el primer monto (v28.7.1)

**Hallazgo (captura de Jordi):** Telegram iOS pinta un icono «</>» en la esquina superior derecha de todo bloque `<pre>` y se encimaba con el monto del primer gasto.
**Decisión:** primer renglón de la tabla = encabezado corto «Fecha  Concepto», sin nada a la derecha. Además sirve de encabezado de columnas. Regla para cualquier bloque monoespaciado futuro: el primer renglón no lleva nada en sus últimos ~12 caracteres.

---

## 2026-11-28 — Listados de gastos como tabla alineada (v28.6.0)

**Pedido de Jordi:** la respuesta a «¿cómo vamos en ENE27?» se veía desordenada: renglones «• Comercio $monto · DD/NOV/26» que se partían en el iPhone y no alineaban. Además decía «12 gastos» y solo listaba 8.
**Causa:** el LLM redactaba la lista a partir de `res["top"]`, que estaba recortado a 8; y el ancho del renglón dependía del nombre del comercio.
**Decisión:** la lista la pinta el código, no el LLM: bloque monoespaciado (`<pre>`) de ≤30 columnas con fecha corta (26/NOV), concepto recortado con «…» y monto alineado a la derecha, más total. Hasta 20 gastos; si hay más, «… y N más». El LLM solo agrega 1–2 frases. Se descartó la cita desplegable (como el desglose de tickets) porque no alinea columnas y esconde lo que preguntaste. Mismo formato en `/top`, `/buscar` y el preview de acciones masivas.
**Lección:** todo lo que deba verse ordenado o completo (listas, conteos) se arma en código; el LLM solo comenta.

---

## 2026-11-28 — Texto con gpt-oss-120b; Llama y Muse fuera de alcance

**Revisión del catálogo de Groq (28-nov-2026):** en el plan gratis/Developer solo quedan `openai/gpt-oss-20b` y `openai/gpt-oss-120b` para texto, `qwen/qwen3.8-27b` como único modelo con visión y `whisper-large-v3(-turbo)` para voz. Llama 3.1/3.3 y Meta `muse-spark-open` están en el catálogo pero solo para Enterprise; Llama 4 ya no aparece. Ninguno de los modelos del bot tiene retiro anunciado.
**Decisión (Jordi):** texto pasa a `gpt-oss-120b` (mejor razonamiento y redacción en español, mismo límite de 1,000 llamadas/día, ~500 t/s contra ~1,000 del 20b). Visión y voz se quedan. Si se siente lento, poner `GROQ_MODELO_TEXTO=openai/gpt-oss-20b` en Render, sin re-deploy.
**De paso:** el bot llamaba «Nani» a Nane en `USUARIOS_NOMBRES` y en los prompts; corregido.

---

## 2026-11-28 — Desglose del ticket dentro de Telegram

**Pedido de Jordi:** ver el desglose rápido en Telegram, sin ir a Notion ni recibir otro mensaje largo, y poder cerrarlo.
**Decisión:** usar la cita desplegable nativa de Telegram (`<blockquote expandable>`, Bot API 7.4) en HTML. Se descartaron un mensaje aparte (ensucia el chat con tickets largos) y un botón «Ver desglose» (requiere guardar los productos y otro callback). Solo el flujo de fotos usa HTML (`msg_gasto_html`); el resto sigue con `msg_gasto` en Markdown.

---

## 2026-11-28 — Fotos de tickets de vuelta; el bot vuelve al uso diario

**Hallazgo:** las fotos fallaban por dos cosas a la vez: Groq retiró `qwen/qwen3.6-27b` (404) y el respaldo de Google Vision da 403 (llave sin permiso para Vision).
**Cómo se resolvió:** `/diagnostico` (v28.3.3) mostró el catálogo vivo de Groq; el único modelo de visión era `qwen/qwen3.8-27b`. Jordi agregó `GROQ_MODELO_VISION` en Render y quedó en verde sin tocar código. v28.4.2 cambia el default en `config.py` al mismo modelo (reemplaza al PR #3).
**Lección:** cuando Groq retira un modelo, el arreglo rápido es la variable de entorno guiada por `/diagnostico`; el código se alinea después. Desde el 28-nov-2026 Jordi y Nane retoman el bot para las finanzas del hogar: priorizar que registrar y leer tickets nunca se caiga.
**Pendiente:** el log de Render imprime la URL de Telegram con el token (logger `httpx` en INFO); conviene bajarlo a WARNING.

---

## 2026-11-25 (tarde) — Presupuestos que no sumaban

**Hallazgo:** `PR` mandaba gastos a Generosidad, Iglesia y Departamento, páginas que no están en la BD Presupuestos: se guardaban pero no sumaban en ningún presupuesto (Ikea, Home Depot, Amazon, ofrendas…). Impuestos tenía un ID con una letra mal.
**Decisión de Jordi:** Diezmo y Ofrenda → Diezmo; Regalos → Personal; Muebles y Decoración → Personal; Mercado y Comida siguen juntas en Abarrotes.
**Cómo:** el presupuesto ahora sale de `SUBCAT_PRESUPUESTO` aunque el menú agrupe distinto (los grupos del menú son solo UI). Al guardar, si el presupuesto aprendido no existe en `PR`, se deriva de la subcategoría. Un test verifica que todo destino exista en `PR`.

---

## 2026-11-25 (tarde) — Tarjeta por defecto según el día de corte

**Decisión de Jordi:** sin tarjeta explícita se usa la tarjeta que acaba de cortar: días 5–11 → BBVA05, 12–24 → BBVA12, 25 al 4 → HEYB25. Sustituye a «HEYB25 cualquier día» de la mañana. La regla vive en `config.TARJETA_DEFAULT_POR_DIA`.
**Interpretación:** Jordi dijo «HEYB25 si es día 25, BBVA05 si es día 5 y BBVA12 si es día 12»; se leyó como rangos desde cada corte hasta el siguiente. Los días 1–4 quedan en HEYB25 porque BMEX04 (corte 4) está pendiente.
**Pendiente:** cómo entra Banamex Joy (BMEX04); Jordi tiene una idea.
**Sin cambio:** el ciclo activo sigue anclado en el día 25 (`DIA_INICIO_CICLO`).

---

## 2026-11-25 — Tarjeta por defecto HEYB25 y ciclo activo desde el día 25

**Decisión de Jordi:** sin tarjeta explícita, el gasto va a **HEYB25** (antes: BBVA05 días 5–11, BBVA12 el resto). El **ciclo activo** arranca el **día 25** (corte de HEYB25), no el 5: hoy ≥ 25 → mes+2, hoy < 25 → mes+1. `mes_activo_str()` ahora es literalmente `calcular_mes(hoy, "HEYB25")`, así que ambas reglas no pueden divergir. El reporte mensual se movió al día 25 para coincidir con el cierre.
**Historia:** Jordi recuerda que el ancla había sido 25 antes de pasar a 5. El repo no lo muestra: el día 5 ya estaba en el primer commit (268888c, 25-may-2026), así que el cambio fue antes de subirlo a GitHub.
**Descartado:** la lógica de pagar unas tarjetas el 15 y otras el 30 (sus ingresos ya no caen en esas fechas).

---

## Conceptos del dominio — verdades permanentes

### Ciclo de pago vs mes calendario
`JUN26` en Notion = **"gastos que se pagan en junio 2026"** (mes de pago), NO "gastos comprados en junio".
Una compra del 26 de junio queda en:
- **EFVO** → JUN26 (siempre mes actual)
- **BBVA05** → JUL26 (corte día 5, 26 ≥ 5)
- **BBVA12** → JUL26 (corte día 12, 26 ≥ 12)
- **BMEX04** → JUL26 (corte día 4, 26 ≥ 4)
- **HEYB25** → AGO26 (corte día 25, 26 ≥ 25 → mes+2)

Cuando el usuario dice "dame los gastos de JUN26", quiere exactamente `Mes = JUN26` en Notion — filtrado por subcategoría o lo que pida. Es determinístico, no ambiguo. Si no hay resultados, decirlo claro.

### Finanzas conjuntas
Jordi y Nane manejan finanzas como unidad familiar. **Nunca separar gastos por usuario en consultas.** El ingreso estimado también es conjunto — se guarda y se lee en ambos UIDs.

### Subcategoría vs Categoría (presupuesto)
"Restaurantes" existe en SC (subcategoría) Y en PR (presupuesto). El planner debe usar `subcategoria=Restaurantes` por default cuando hay ambigüedad — es más preciso. **Nunca poner `subcategoria` y `categoria` simultáneamente en el plan.**

### Semántica de "JUN26" en consultas
El usuario entiende `JUN26` como ciclo de pago. Nunca intentar "ayudar" traduciendo automáticamente a fechas calendario — rompe la semántica del sistema. Si JUN26 está vacío en Notion, es porque los gastos de esas fechas quedaron en otro ciclo. El bot debe informarlo, no inventar.

---

## Decisiones de diseño

### Query en 2 pasos (plan → datos → redacción)
El LLM nunca toca los datos directamente — primero genera un plan JSON, luego `ejecutar_consulta_finanzas` hace la query determinística, y solo entonces el LLM redacta con esos datos. Esto elimina alucinaciones de cifras. Aprendido desde el inicio del Hub Financiero.

### `prompt_resp` con REGLA CRÍTICA
La instrucción débil "usa SOLO estos datos" no fue suficiente — Groq usaba el historial de la conversación cuando los datos estaban vacíos. Se cambió a una REGLA CRÍTICA explícita: "PROHIBIDO usar información de mensajes anteriores, inventar cifras o mencionar meses/gastos que no aparezcan en los datos." Si los datos están vacíos, el bot debe decirlo directamente.

### APScheduler dentro del bot (no rutinas externas)
Las rutinas remotas de Claude Code (CCR) no pueden hacer llamadas HTTP salientes desde el entorno de Render. Por eso los reportes se movieron a APScheduler dentro del propio bot. El bot ya corre 24/7 y tiene toda la lógica — es el lugar correcto.

### Ingreso estimado en Metas Bot con presupuesto="INGRESO"
Jordi y Nane son freelancers con ingresos variables. No hay forma de saber el ingreso real antes de que llegue. Se usa `guardar_meta(uid, "INGRESO", monto, ciclo)` para declarar el ingreso esperado. Metas Bot ya existía — se reusó con una clave especial en lugar de crear una nueva BD.

### Tarjeta como `rich_text` en Notion (no select)
El campo Tarjeta en Notion es `rich_text`, no `select`. Leer con `.get("Tarjeta", {}).get("rich_text", [])`. Confundir esto causa que el filtro de tarjeta no funcione silenciosamente.

### `conv_foto` antes que `conv_gasto`
Si se invierte el orden de registro de los ConversationHandlers, las fotos caen en el handler de texto y se rompe el OCR. El orden en `main()` es crítico.

---

## Cosas intentadas y descartadas — con razonamiento

### Auto-retry por mes calendario (descartado)
**Qué era:** cuando `Mes=JUN26` devolvía 0 resultados, se reintentaba la query con `fecha_desde/fecha_hasta` del mes calendario equivalente.
**Por qué se descartó:** el usuario aclaró que `JUN26` = ciclo de pago, no mes calendario. El auto-retry "ayudaba" de forma que contradecía la semántica del sistema. Si JUN26 está vacío, es la respuesta correcta.
**Qué quedó:** el helper `_ciclo_a_rango_calendario(ciclo)` se mantiene en el código — puede ser útil en el futuro para algo más explícito.

### Rutinas remotas CCR para reportes (reemplazadas)
**Qué era:** reportes semanal y mensual disparados desde rutinas de Claude Code remoto.
**Por qué se reemplazó:** las rutinas CCR no pueden hacer llamadas HTTP salientes desde Render. Los reportes nunca llegaban.
**Solución:** APScheduler dentro del bot (ver arriba).

### Rutina "Nuevo mes" con notificación al bot (simplificada)
**Qué era:** la rutina de Claude Code "Nuevo mes" terminaba con un POST al bot notificando el nuevo ciclo.
**Por qué se eliminó:** el endpoint `POST /propuesta_mes` existe en el bot, pero la notificación al bot no agrega valor — solo creaba una dependencia frágil. La rutina ahora solo crea recurrentes en Notion y termina.

---

## Backlog — features explorados, postergados indefinidamente

| Feature | Motivo de postergación |
|---------|------------------------|
| Reconciliación email BBVA (Gmail API + PDF) | Alta complejidad; requiere parsear PDFs de banco, cruzar con Notion. Versión futura. |
| Búsqueda híbrida ciclo+calendario | Evaluar si tiene sentido cuando la pregunta es genuinamente ambigua — pero NO como comportamiento default. |
