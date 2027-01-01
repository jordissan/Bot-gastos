# Bot Gastos — Contexto para Claude Code

> **⚠️ PROTOCOLO DE INICIO DE SESIÓN — leer en este orden:**
> 1. `handoff.md` — qué quedó pendiente, qué cambió, qué sigue.
> 2. `docs/MEMORIA.md` — decisiones de diseño, conceptos del dominio, lecciones aprendidas.
> 3. Este archivo — arquitectura técnica y referencia del bot.
> 4. `docs/NOTION_SCHEMA.md` — solo si vas a tocar código de Notion (schema, IDs, tipos de campos).
> 5. `docs/REGLAS_NEGOCIO.md` — solo si vas a tocar categorización, tarjetas o ciclos.
> 6. `docs/DEBUGGING.md` — solo si algo está fallando.
> 7. `docs/TESTING.md` — solo después de un deploy.

---

## Resumen del proyecto

Bot de Telegram personal de Jordi y Nane para registrar gastos, conectado a Notion como fuente de verdad. Entiende lenguaje natural (texto y voz), lee tickets por foto, responde preguntas sobre finanzas y manda reportes automáticos. Corre 24/7 en Render.com con Docker.

**Versión actual:** 28.14.1
**Esquema:** `MAJOR` = nuevo dominio/capacidad estructural · `MINOR` = feature individual · `PATCH` = fix o ajuste

---

## Stack técnico

| Componente | Detalle |
|------------|---------|
| Lenguaje | Python 3.11 |
| Telegram | python-telegram-bot==21.3, modo **webhook** (no polling) |
| Servidor | Render.com free tier — https://bot-gastos-socj.onrender.com |
| Keep-alive | UptimeRobot ping cada 5 min |
| Base de datos | Notion API (6 BDs) |
| IA texto | Groq — `openai/gpt-oss-120b` con `reasoning_effort=low` (env `GROQ_MODELO_TEXTO`): redacta y platica |
| IA rápida | Groq — `openai/gpt-oss-20b` (env `GROQ_MODELO_RAPIDO`): clasifica, planea JSON, insights. Respaldo mutuo con el de texto |
| IA visión | Groq — `qwen/qwen3.8-27b` con `reasoning_effort=none` (env `GROQ_MODELO_VISION`) |
| IA voz | Groq — `whisper-large-v3-turbo` (env `GROQ_MODELO_AUDIO`) |
| Categorización | Google Maps Places API |
| OCR fallback | Google Vision API |
| Correo | Resend API |
| Scheduler | APScheduler==3.10.4 (`AsyncIOScheduler`) |
| Repositorio | github.com/jordissan/Bot-gastos (branch: main) |

Groq free tier: ~1,000 llamadas y ~200k tokens/día **por modelo**. `groq_completar(prompt, max_tokens, nivel)` prueba los modelos en orden (`nivel="rapido"` → 20b, 120b · `"texto"` → 120b, 20b); un 429 pausa ese modelo (`_groq_pausa`, `retry-after`, máx. 1 h). **Si falta `GROQ_API_KEY` o fallan los dos, el bot cae al parser clásico sin romperse.** Regla de la casa: todo dentro de lo gratis, sin tarjeta registrada.

---

## Variables de entorno (configuradas en Render)

```
TELEGRAM_TOKEN
NOTION_TOKEN
NOTION_DATABASE_ID      = 9c66972a98e74d5b80df8a7e6569e3ca
NOTION_BALANCE_ID       (meses dinámicos — via env var)
GOOGLE_MAPS_API_KEY
GOOGLE_VISION_API_KEY   (misma key que Maps; Vision API habilitada en GCloud)
WEBHOOK_SECRET          (opcional)
RENDER_EXTERNAL_URL     = https://bot-gastos-socj.onrender.com
SHORTCUT_SECRET         (para iOS Shortcut y el endpoint /reporte)
GROQ_API_KEY            (.env local, en .gitignore)
GROQ_MODELO_TEXTO       (opcional — default openai/gpt-oss-120b; volver a 20b si se siente lento)
GROQ_MODELO_VISION      (opcional — default qwen/qwen3.8-27b; en Render ya está fijada a ese valor)
GROQ_MODELO_AUDIO       (opcional — default whisper-large-v3-turbo)
GROQ_MODELO_RAPIDO      (opcional — default openai/gpt-oss-20b; clasificación y planes)
GROQ_REASONING_EFFORT   (opcional — default "low", para gpt-oss)
GROQ_VISION_EFFORT      (opcional — default "none", para qwen)
RESEND_API_KEY
REPORTE_EMAIL           (destino del reporte mensual; default jor.jorwww@gmail.com)
```

---

## Usuarios

| Nombre | Telegram ID | Notifica a |
|--------|-------------|------------|
| Jordi  | 8663298433  | Nane       |
| Nane   | 8093171397  | Jordi      |

Cada gasto/edición que hace uno se notifica al otro. **Finanzas conjuntas — nunca separar por usuario en consultas.**

---

## Bases de datos Notion

| BD | ID | Propósito |
|----|-----|-----------|
| Gastos | `9c66972a98e74d5b80df8a7e6569e3ca` | Registro principal — fuente de verdad |
| Aprendizaje Bot | `3ba6f37c717948a1a6aeac3b384ff33c` | Diccionario de categorías aprendidas |
| Historial Bot | `35f7eb0cbb9280ae8f02f69b4f242298` | Snapshot últimos 5 gastos + filas `MEM_{uid}` para memoria persistente |
| Balance | via `NOTION_BALANCE_ID` | Meses dinámicos (ENE26, FEB26…) con rollups |
| Metas Bot | `cf7906bcccfd4690b7ef8c1e996a8e17` | Metas por ciclo/presupuesto + `presupuesto="INGRESO"` para ingreso estimado |
| Alias Bot | `9000583a97204e6db41994ec96bf5a71` | Alias personales aprendidos en conversación |

---

## Lógica de tarjetas y ciclos de pago

El campo **Mes** en Notion = mes de *pago*, no de compra. Formato: `MAY26`, `JUN26`.

| Tarjeta | Corte | Regla |
|---------|-------|-------|
| BBVA05 | día 5 | día ≥ 5 → mes+1 |
| BBVA12 | día 12 | día ≥ 12 → mes+1 |
| HEYB25 | día 25 | día ≥ 25 → mes+2; resto → mes+1 |
| BMEX04 | día 4 | día ≥ 4 → mes+1 |
| EFVO | — | mes actual siempre |

- **Tarjeta por defecto** (sin tarjeta explícita): la que acaba de cortar según el día de la compra: 5–11 → BBVA05, 12–24 → BBVA12, 25 al 4 → HEYB25 (`config.TARJETA_DEFAULT_POR_DIA`). BMEX04 pendiente de definir.
- **Mes activo** (para `/resumen` y "este mes"): el ciclo de HEYB25 para hoy → hoy ≥ día 25 → mes+2; hoy < 25 → mes+1 (`config.DIA_INICIO_CICLO`). Ej.: 25-nov-2026 → ENE27.
- Contexto financiero y decisiones (no técnicas): Notion › Finanzas › 🤖 Contexto Claude — https://app.notion.com/p/4237eb0cbb928181880ec5cac649beb1

---

## Qué puede hacer el bot

### 1. Registrar un gasto — 5 vías de entrada

1. **Texto libre** — "gasté 200 en el súper", "pagué 350 de gasolina ayer"
2. **Formato estricto** — `Concepto Monto [Tarjeta] [Fecha]` (ej. `Starbucks 150 BBVA05 ayer`) — salta Groq, más rápido
3. **Voz** — transcripción Whisper → mismo flujo que texto
4. **Foto de ticket** — `GROQ_MODELO_VISION` extrae comercio, monto, fecha y lista de productos
5. **iOS Shortcut / Siri** — endpoint `POST /log`

Detalles:
- Fechas: `ayer`, `hoy`, `15-may`, `15/05`. Sin fecha = hoy. Zona: America/Mexico_City.
- Monto ≥ $5,000 → pide confirmación con botones inline ✅ / ❌.
- Concepto desconocido → abre menú grupo → subcategoría.
- Varios gastos en un mensaje: por coma (`super 350, gasolina 500`) o lenguaje natural (`multi_gasto`).
- Cada confirmación incluye `🔗 Ver en Notion`.

**Alertas en background (solo al que registró):**
- `generar_insight_groq`: si la categoría supera ~$3,000 acumulado, comenta.
- `verificar_hormiga`: gasto < $150 en Treat/Abarrotes/Restaurantes/Gasolina con 3+ en esa cat esta semana.
- `detectar_anomalia`: monto > max(2.5·media, media+2·std) sobre 5+ registros del mismo concepto.

### 2. El cerebro — cómo entiende cada mensaje

`_procesar_conversacion` decide qué hacer:
1. Si **no** es formato estricto (o el bot acaba de hacer una pregunta: `hay_aclaracion_pendiente`, 10 min) y hay Groq, `clasificar_mensaje_groq` clasifica en: `gasto / multi_gasto / consulta / edicion / editar_gasto / aclarar / meta / ingreso / alias / comando / otro`. Ve los últimos `HIST_TURNOS`=6 turnos y el día de la semana.
2. Según intención: consulta → `responder_consulta_groq`; edicion (último gasto) y editar_gasto (cualquiera) → `_proponer_edicion` (✅/❌); aclarar → pregunta corta y marca la aclaración; meta → `guardar_meta`; ingreso → `guardar_meta(..., "INGRESO", ...)` + posición financiera; otro → `charlar_groq` (charla corta, nunca da cifras).
3. Sin Groq → parser clásico `parsear_mensaje`.

**Varias peticiones en un mensaje** (v28.11.0): si el clasificador devuelve `{"tipo": "varios", "partes": [...]}` (máx. `VARIOS_MAX`=3; no para varios gastos nuevos, que es `multi_gasto`), `_procesar_conversacion` procesa cada parte en orden con el flujo completo (`_parte=True`, sin recursión). Devuelve el primer estado de ConversationHandler que quede esperando (menú de categoría, monto alto). Cada propuesta con botones lleva su token en el `callback_data` (`edicion_confirm:<tok>`, `elim_si:<tok>`; `_propuestas`, 6 h), así dos propuestas del mismo mensaje se confirman por separado. Costo: solo los mensajes con varias peticiones gastan llamadas extra (1 clasificación por parte, modelo rápido). Límite conocido: si dos partes abren el menú de categoría a la vez, la segunda pisa a la primera.

`_parece_gasto_estricto`: devuelve `True` (salta Groq) solo si ≤ 9 tokens, alguno de los últimos 3 es número, no hay «?», no empieza con un verbo de edición/consulta (`_VERBOS_NO_GASTO`), no trae «fue/era/cambia/ponle…» (`_VERBOS_EN_MEDIO`) y el número no va precedido de «a/en». Antes «cambia el Oxxo a 200» se registraba como gasto «Cambia El Oxxo A».

**Memoria conversacional persistente:**
- **RAM** (`_memoria_ram`): `turns` (últimos `MEM_TURNOS`=10, 300 caracteres c/u), `last_results`, `last_query`, `last_gasto`. Se guardan los turnos de consultas, registros, ediciones, aclaraciones y charla.
- **Notion** (Historial Bot): filas `MEM_8663298433` y `MEM_8093171397` (UsuarioID=0), JSON en campo `NotionID`, partido en trozos de 1,900 caracteres (`_memoria_a_rich_text`; si no cabe en `MEM_MAX_CHARS` recorta turnos, nunca corta el JSON). Sobrevive reinicios.
- `mem_cargar(uid)`: cold-start, carga Notion → RAM una vez por sesión.
- `mem_guardar(uid)`: persiste RAM → Notion en background. TTL 2h para `last_results`.
- `_manejar_referencia()`: intercepta "dame el link", "elimínalo" y «el más caro / más barato» (este último solo si el mensaje es corto o dice «de esos»; «¿cuál fue el gasto más caro de octubre?» es consulta) antes de Groq.
- **Plan carryover**: `last_query` se inyecta al planner para resolver "¿y la semana pasada?".

### 3. Consultas en lenguaje natural (Hub Financiero)

Flujo de 2 pasos — el LLM nunca inventa cifras:
1. Groq genera **plan JSON**: `{modo, meses, categoria, subcategoria, tarjeta, comercio, fecha_desde, fecha_hasta, anio, historico}`.
2. `ejecutar_consulta_finanzas` / `_datos_consulta_especial` traen datos **determinísticos** de Notion.
3. Groq redacta la respuesta solo con esos datos.

**Filtros disponibles:**
- `categoria` — bolsa de presupuesto (Despensa, Restaurantes, Automovil…)
- `subcategoria` — tipo específico (Abarrotes, Gasolina, Treat…)
- `tarjeta` — BBVA05 / BBVA12 / HEYB25 / BMEX04 / EFVO
- `comercio` — búsqueda de texto en concepto
- `meses` — códigos de ciclo de pago (JUN26, MAY26…)
- `fecha_desde` / `fecha_hasta` — rango exacto (ignora `meses`)
- `historico: true` — toda la historia desde 2020

**Modos disponibles:**

| Pregunta | modo |
|----------|------|
| "¿cuánto gasté ayer / la semana pasada?" | `detalle` + `fecha_desde/hasta` |
| "¿cuánto gasté este mes en Abarrotes?" | `detalle` + `subcategoria` |
| "¿cuánto gasté con BBVA12?" | `detalle` + `tarjeta` |
| "¿cuánto llevo pagado del Polo?" | `historico: true` |
| "¿qué año gasté más?" | `por_anio` |
| "el gasto más caro / más antiguo" | `mayor` / `primero` |
| "¿en qué se me va el dinero?" | `ranking_categorias` |
| "¿dónde compro más seguido?" | `ranking_frecuencia` |
| "¿cuánto gasto al mes / día en promedio?" | `promedio_mensual` / `promedio_dia` |
| "¿gasto más entre semana o fin de semana?" | `dia_semana` |
| "¿qué día del mes gasto más?" | `dia_mas_caro` |
| "¿cómo se reparte por semana del mes?" | `semana_mes` |
| "¿voy por encima de mi promedio?" | `desviacion` |
| "¿está subiendo mi gasto en Abarrotes?" | `tendencia` |
| "¿qué mes de 2025 fue el más caro?" | `mes_mas_caro` |
| "¿cuáles son mis gastos fijos?" | `recurrentes` |
| "¿cuánto llevo sin gastar en X?" | `dias_sin_gasto` |
| "¿cuál es mi gasto hormiga?" | `hormiga` |
| "¿cuándo fui por última vez a Costco?" | `ultima_visita` |
| "¿cuánto ahorraría si dejo Starbucks?" | `proyeccion_ahorro` |
| "¿qué MSIs tengo activos?" | `msi_tracker` |
| "¿dónde puedo ahorrar?" | `oportunidades_ahorro` |
| "¿cómo voy este mes?" | `posicion_financiera` |
| "¿cuánto hemos ganado vs gastado?" | `tendencia_ingresos` |

Si una consulta con `comercio` sale vacía en el ciclo pedido (sin fechas explícitas), se reintenta con los últimos 4 ciclos y luego con toda la historia. `comercio` también acepta nombres de personas que aparecen en conceptos («Gloria»).

Consulta histórica avisa "🔍 Buscando en toda la historia…" (puede tardar 15-30 s).

### 4. Ingresos estimados (freelance)

Jordi y Nane tienen ingresos variables. El bot maneja esto con ingresos estimados por ciclo:
- "Este mes esperamos ganar $45,000" → `guardar_meta(uid, "INGRESO", monto, ciclo)` en Metas Bot.
- Cualquier usuario puede declararlo; se lee de ambos UIDs (finanzas conjuntas).
- Modos `posicion_financiera` y `tendencia_ingresos` lo consumen.
- Si no hay ingreso declarado, lo indica y pide que se declare.

### 5. MSI Tracker

MSIs con formato `"Concepto X/Total"` (ej. `"MacBook Pro 4/18"`).
`msi_tracker` detecta todos los MSIs históricos, encuentra el pago más reciente de cada uno, calcula restantes y compromiso mensual total.

### 6. Tickets por foto (OCR)

- El modelo de visión extrae comercio, monto, fecha y lista de productos `[{nombre, precio}]`.
- Desglose se guarda como tabla Notion (Producto | Precio) dentro de la página del gasto.
- Concepto lleva `*` al final si hay productos (ej. `Walmart*`).
- Preview con botones Confirmar / Cancelar antes de guardar.
- **Corregir el ticket antes de confirmar** (v28.13.2): mientras el preview espera, el texto o la voz caen en `conv_foto` (`handle_foto_texto` / `handle_foto_voz` → `_foto_texto`) y editan SOLO el ticket pendiente con `_editar_gasto_local`: «solo cambia la categoría a restaurantes» toca subcategoría y presupuesto, nada más. `_categoria_en_texto` lo resuelve sin Groq; con números o frases más libres decide el clasificador (`edicion`). Una consulta se contesta y el ticket sigue esperando. Tras `FOTO_PENDIENTE_SEG` (30 min) el ticket deja de atrapar mensajes. Antes el texto se iba a `conv_gasto` y editaba el último gasto guardado (otro gasto).
- El desglose se muestra en Telegram como **cita desplegable** (`<blockquote expandable>`, HTML): colapsado ~3 líneas, se abre y cierra con un toque. Aparece en el preview, en la confirmación y en el aviso a la pareja (`msg_gasto_html` + `_desglose_html`, hasta 60 artículos).
- Fallback a Google Vision si Groq falla.
- **Foto del ticket en Notion** (v28.14.0): al confirmar, la foto se guarda como imagen al final de la página del gasto (después de la tabla de productos). `comprimir_ticket` la pasa a gris + autocontraste + WebP (`TICKET_CALIDAD`=45, lado largo ≤ `TICKET_LADO_MAX`, sin agrandar): ~20–30 KB en vez de ~150 KB. Se comprime al recibir la foto (`user_data["foto_ticket"]`) y se sube con la File Upload API de Notion (`subir_archivo_notion` → `guardar_ticket_notion`). Si falla, el gasto se guarda igual y avisa. Sin Pillow sube el JPEG original. No usa propiedad «Ticket» en la base (sería cambio de estructura).

### 7. Editar y borrar

- **`/corregir`**: muestra últimos 5 gastos combinados (ambos usuarios). Eliges número → panel inline con 6 campos editables (monto, fecha, tarjeta, categoría, presupuesto, concepto). Todos los cambios en un solo PATCH.
- **Edición contextual**: justo después de registrar, "cámbialo a 400" / "ponlo en restaurantes" edita el `last_gasto` en RAM.
- `/corregir` y edición contextual comparten la misma ruta interna de PATCH (`base + campos`), para evitar divergencias.
- **Editar cualquier gasto platicando** (v28.9.0): «cambia la compra del Oxxo del jueves a 200», «el Costco del 15 era con BBVA12», «quiero corregir el súper de ayer». Intención `editar_gasto` = `{buscar: {comercio, fecha, monto, tarjeta}, cambios: {...}}` (`_payload_editar_gasto`). `buscar_gastos_para_editar` consulta Notion por fecha (día exacto → ±2 días; sin fecha, 45 días) y `_filtrar_candidatos` filtra sin acentos y con tolerancia a erratas. 1 resultado → propuesta ✅/❌; varios → botones «¿Cuál es?» (`edsel_`, `_edicion_candidatos`, 30 min); 0 → pide otra pista. Sin cambios → muestra el gasto y pregunta qué cambiar; ese gasto queda en contexto (`guardar_contexto`) para «ponle 200». Escribe por la misma ruta de staging/PATCH que la edición del último gasto.
- **Ver un gasto y responder a mensajes** (v28.9.1): «¿con qué se pagó lo de Gloria?» o «dame los detalles de este gasto» → intención `ver_gasto` (misma búsqueda, sin fecha: 45 días y luego 180) → tarjeta «🧾 Detalle del gasto»; ese gasto queda en contexto para editarlo después. Si el usuario **responde** a un mensaje (deslizar → responder), `_texto_citado` agrega el texto citado al mensaje que ven Groq y el planner; el parser clásico nunca lo ve (`texto_base`).
- **Conversación sobre gastos existentes** (v28.10.0). Un gasto «en foco» (`obtener_contexto`) es el último registrado, mostrado, editado o **citado**: si el usuario responde a una ficha (registro, aviso a la pareja, detalle), `_nid_de_mensaje_citado` saca el id exacto del enlace «Ver en Notion» y ese gasto queda en foco antes de todo. El clasificador recibe además la **última lista mostrada numerada** (`_bloque_lista` de `mem_get_results`), así «el segundo ponlo en Ezra» usa `buscar.indice`. Intenciones nuevas: `borrar_gasto` (cualquier gasto, confirma con los botones `elim_` y archiva) y `deshacer` (revierte la última edición confirmada en 6 h: `_ultima_edicion`, `campos_para_deshacer`, con ✅/❌). Todo pasa por `iniciar_edicion_buscada(payload)` → `_proponer_edicion(..., accion="editar"|"ver"|"borrar")`.
- **`/eliminar`**: archiva el último gasto (pide confirmación).
- **Sugerir categoría** (v28.8.0): después de registrar, «es un libro infantil, ¿en qué categoría lo pongo?» → el bot propone subcategoría + presupuesto **del catálogo existente** (`SC`/`PR`) con una línea de por qué, y botones ✅ Usar esta · 🔄 Otra · ✖️ Dejarla (también por texto: «sí», «otra, algo de Ezra», «déjala así»). Solo al aceptar se edita, por `aplicar_edicion_contextual` (y se guarda en Aprendizaje). Detector determinístico `pide_sugerencia_categoria` + intención `sugerir_categoria` de Groq como respaldo; `sugerir_categoria_groq` valida contra el catálogo y no repite las descartadas. Estado en `_sugerencias_cat` (RAM, 30 min). Si no hay gasto en RAM (reinicio), relee el último de Notion con `_base_desde_notion`.

### 8. Reportes automáticos

- **Semanal** (Telegram): últimos 7 días — lunes 9am MX (`job_reporte_semanal`).
- **Mensual** (Telegram + correo HTML): ciclo recién cerrado — día 25 2pm MX, cuando arranca el ciclo nuevo (`job_reporte_mensual`).
- Ambos incluyen desglose por tarjeta. Redactados por Groq con fallback a texto.
- Disparo manual: `/reporte [mensual]` o `GET /reporte?secret=...&tipo=semanal|mensual`.

### 9. Voz

Whisper transcribe → `_procesar_conversacion`. Todo lo que se puede hacer escribiendo se puede hacer hablando.

### 10. Comandos en lenguaje natural

Todo comando con diagonal también se dispara con palabras, por texto o voz: «corre una prueba» = `/prueba`, «haz un diagnóstico», «dame el resumen de JUN26», «el top», «manda el reporte mensual», «quiero corregir un gasto», «borra el último gasto», «busca los gastos de Uber», «¿qué puedes hacer?», «cancela».
- `detectar_comando_nl(texto)` (determinístico, sin Groq) corre en `_procesar_conversacion` justo después de `_manejar_referencia`. Es conservador: si el mensaje trae un número de 2+ dígitos (monto) o más de 12 palabras, no es comando.
- Respaldo: Groq tiene la intención `comando` (`{"comando": ..., "args": ...}`) para frases que el detector no atrapa.
- `ejecutar_comando_nl` llama al mismo handler del comando. Para `/prueba` y `/corregir` mete al usuario en el estado de su ConversationHandler con `_entrar_conversacion` (API interna de PTB: `_get_key`/`_update_state`); `main()` guarda esos handlers en `_conv_prueba`/`_conv_corregir`.
- Eliminar siempre pide confirmación con botones; hay un `CallbackQueryHandler` global de `^elim_` para los botones que no salen de `/eliminar`.
- Dentro de `/prueba`, «sal del modo prueba» o «cancela» salen del sandbox (`es_salida_prueba_nl`).

### 11. Categorización y aprendizaje

`inferir_categoria(concepto)`: reglas → aprendizaje (BD) → similitud >80% → Google Maps.
Lo aprendido se guarda en Aprendizaje Bot (con limpieza automática de entradas de 1 solo uso).

---

## Comandos disponibles

| Comando | Qué hace |
|---------|----------|
| `/start` | Bienvenida e instrucciones |
| `/resumen [MES]` | Tabla por categoría + proyección de cierre + narrativa (Groq) |
| `/estadisticas` | Mes anterior vs mes activo |
| `/top [MES]` | Top 5 gastos más caros del mes |
| `/buscar <texto>` | Busca por concepto (últimos 12, con suma) |
| `/corregir` | Panel inline para editar gasto reciente |
| `/eliminar` | Archiva el último gasto |
| `/reporte [mensual]` | Dispara reporte semanal o mensual |
| `/prueba` | Sandbox multi-turno: registra y edita gastos sin guardar en Notion · misma lógica de confirmación que producción · /cancelar para salir |
| `/diagnostico` | Estado de Groq (modelos vivos), Notion y cache — para auto-diagnóstico |
| `/cancelar` | Cancela acción en curso |

```
# BotFather
start        - 👋 Ver instrucciones
resumen      - 📊 Resumen del mes activo
estadisticas - 📈 Comparar este mes vs el anterior
reporte      - 📰 Reporte semanal (o /reporte mensual)
top          - 🏆 Top 5 gastos del mes
buscar       - 🔍 Buscar gasto
corregir     - ✏️ Editar un gasto reciente
eliminar     - 🗑️ Eliminar el último gasto
prueba       - 🧪 Simular un gasto
diagnostico  - 🩺 Estado de los servicios del bot
cancelar     - ❌ Cancelar acción en curso
```

---

## Formatos de mensaje

**Confirmación de gasto:**
```
✅ Gasto guardado

📌 Starbucks
💵 $150.00
🗓️ 17/MAY/26
💳 BBVA05
🧾 JUN26
🏷️ Treat
🗂️ Diversión
🔗 Ver en Notion
```

**Respuestas con varias cifras (v28.13.0):** los modos especiales devuelven `_TextoConResumen(texto, filas, titulo, encabezado, total)` y se pintan con `_tabla_kv` (etiqueta · valor, ≤ `TABLA_ANCHO`; `None` = renglón vacío, `(etq, None)` = subtítulo, `"─"` = raya). El LLM solo escribe una frase. `/resumen`, `/estadisticas` y el reporte de Telegram usan el mismo bloque, sin emojis adentro. El reporte semanal/mensual de Telegram (v28.13.1, `_bloques_reporte`) va en 3 bloques del mismo ancho: Resumen (total, periodo anterior, diferencia), Categoría y Tarjeta, separados por un renglón vacío (dos `<pre>` pegados Telegram los funde en uno). `_limpiar_tablas_md` también quita renglones «Etiqueta: $monto». `_limpiar_tablas_md` también quita tablas sueltas sin «|» (2+ renglones «etiqueta  $monto» seguidos y su encabezado).

**Consultas con lista (modo detalle, v28.12.0):** un solo bloque agrupado por categoría con `_tabla_por_categoria` (subtítulo «Despensa · $834», sus gastos debajo, grupos de mayor a menor, total general) y una sola frase del LLM debajo. El prompt prohíbe tablas Markdown; `_limpiar_tablas_md` quita las que se cuelen.

**Listados de gastos (consultas, `/top`, `/buscar`, acciones masivas):** tabla monoespaciada armada en código con `_tabla_gastos` / `_tabla_html` (fecha · concepto · monto, ≤ `TABLA_ANCHO`=30 columnas para que no se parta en el iPhone), con renglón de total y «… y N más». El primer renglón es un encabezado corto («Fecha  Concepto») con el lado derecho libre: ahí Telegram pinta el icono «</>» del bloque de código, que tapaba el primer monto. El LLM ya no escribe la lista: solo 1–2 frases de comentario debajo. Los modos especiales que devuelven gastos sueltos (`ranking_monto`, `fechas_futuras`) mandan su lista con `_TextoConLista`.
```
🧾 ENE27 · 12 gastos
Fecha  Concepto
26/NOV Temu               $451
25/NOV Soriana Bugambili… $430
…
──────────────────────────────
Total                   $2,131
```

**Fechas:** `_fecha_compacta` → `18/MAY/26` (estándar). `_fecha_larga` → `18 de mayo, 2026` (solo correo mensual).

---

## Arquitectura del código (bot.py)

### Funciones clave

| Función | Rol |
|---------|-----|
| `_procesar_conversacion(update, context, texto, uid)` | Cerebro compartido de texto y voz |
| `clasificar_mensaje_groq(texto, ultimo, historial)` | Clasifica intención (gasto / consulta / edición / meta / ingreso / alias / otro) |
| `responder_consulta_groq(...)` | Consultas NL: plan JSON → datos Notion → redacción |
| `ejecutar_consulta_finanzas(plan)` | **Única función que trae datos para consultas.** Filtros: categoria, subcategoria (SC dict), tarjeta (rich_text), comercio, fecha, historico |
| `_datos_consulta_especial(modo, plan)` | Modos de agregación; propaga subcategoria_id a todos los modos |
| `_gastos_recientes(n, categoria, meses, subcategoria_id)` | Lista de gastos con filtro de subcategoría |
| `_agg_ciclo(mes)` | Agrega gastos de un ciclo; devuelve `por_tarjeta` |
| `aplicar_edicion_contextual(...)` | **Única ruta de escritura** para editar gastos |
| `groq_completar(prompt, max_tokens, nivel)` | Escalones de modelo con pausa por 429 |
| `iniciar_edicion_buscada` / `_proponer_edicion` | Editar cualquier gasto en lenguaje natural (busca → ✅/❌) |
| `charlar_groq(texto, historial)` | Respuesta de charla cuando no es gasto/consulta/edición |
| `guardar_meta(uid, presupuesto, limite, ciclo)` | Upsert en Metas Bot (`presupuesto="INGRESO"` para ingreso estimado) |
| `cargar_meta(uid, presupuesto, ciclo)` | Lee límite o ingreso específico |
| `mem_cargar(uid)` / `mem_guardar(uid)` | Memoria persistente Notion |
| `_manejar_referencia()` | Intercepta referencias contextuales antes de Groq |
| `enviar_reporte(tipo)` | Reporte Telegram + correo; incluye desglose por tarjeta |
| `_agg_gastos(gastos)` | Agregación compartida: total, por_categoria, por_tarjeta, items |

### ConversationHandlers (el orden importa)

1. `conv_prueba` — `/prueba`
2. `conv_foto` — `filters.PHOTO` ← **debe ir ANTES que conv_gasto**
3. `conv_corregir` — `/corregir`
4. `conv_eliminar` — `/eliminar`
5. `conv_gasto` — `filters.TEXT` + `filters.VOICE | filters.AUDIO`

### Endpoints HTTP

| Endpoint | Uso |
|----------|-----|
| `GET /` | Health check (UptimeRobot) |
| `POST /webhook` | Updates de Telegram |
| `POST /log` | Gastos desde iOS Shortcut/Siri |
| `GET /reporte?secret=...&tipo=semanal\|mensual` | Dispara reporte a ambos usuarios |
| `POST /propuesta_mes` | Apertura de ciclo con botones inline |

---

## Notas técnicas críticas

1. **IDs de relación Notion:** llegan con guiones → `.replace("-", "")` antes de comparar con `SC`/`PR`.
2. **Tarjeta en Notion:** campo `rich_text` (no select) → `props.get("Tarjeta", {}).get("rich_text", [])`.
3. **Nombres ambiguos SC ∩ PR:** hay 10 (Deudas, Emergencias, Ezra, Impuestos, MSI, Otros, Renta, Restaurantes, Servicios, Vacaciones) que existen en ambos dicts con **IDs distintos**. `config.NOMBRES_AMBIGUOS` los calcula solo y el prompt del planner los inyecta: siempre van en `subcategoria`, con `categoria=null`. Nunca poner ambos a la vez.
3c. **Groq retira modelos sin aviso.** En agosto/2026 murieron `llama-3.3-70b-versatile` y `llama-4-scout`, y ~sep/2026 `qwen/qwen3.6-27b` (visión; reemplazado por `qwen/qwen3.8-27b` el 28-nov-2026): el bot quedó inutilizado porque toda clasificación daba 404 y caía al parser clásico. Los modelos viven en `config.py` y se pueden sobrescribir por env var en Render **sin re-deploy**. `/diagnostico` verifica que sigan vivos. Cada familia acepta valores distintos de `reasoning_effort` (gpt-oss: low/medium/high · qwen: none/default) — mandar uno inválido da HTTP 400, por eso `_groq_chat` reintenta sin el parámetro.
3d. **Modelos de razonamiento:** consumen tokens pensando antes de responder. Con `max_tokens` bajo devuelven cadena vacía; por eso `GROQ_MIN_TOKENS=700` es el piso. Sin `reasoning_effort=low` tardan ~16 s por llamada en vez de ~0.6 s.

3b. **Nunca usar `import *` entre módulos:** no trae nombres con `_` inicial y ciega al análisis estático. Causó el bug de v28.0.0 (`_meses_cache` indefinido → toda consulta NL moría). `tests/test_nombres.py` lo verifica.
4. **Ingreso estimado:** `presupuesto="INGRESO"` en Metas Bot. Se busca en ambos UIDs (finanzas conjuntas).
5. **MSI formato:** regex `^(.+?)\s+(\d{1,2})\s*/\s*(\d{1,2})\s*$` sobre el concepto.
6. **gastos_raw:** máximo 20 resultados, ordenados por monto desc.
7. **parse_mode="Markdown":** usar solo cuando el mensaje incluya deep links o negritas.
8. **conv_foto antes que conv_gasto:** si se invierte, las fotos caen en el handler de texto.
8b. **Mensajes durante una caída** (v28.14.1): `setup_webhook` usa `drop_pending_updates=False`, así que al volver se procesa lo que Telegram guardó (máx. 24 h). `_update_repetido` descarta reintentos con el mismo `update_id`. Un gasto sin fecha toma la fecha en que se procesa, no en la que se mandó.
9. **Fallback silencioso:** sin `GROQ_API_KEY` el bot usa el parser clásico — nunca se rompe.
10. **Anti-alucinación en `prompt_resp`:** incluye REGLA CRÍTICA explícita prohibiendo usar datos de turnos anteriores o inventar meses.

---

## Deploy — procedimiento

Render está configurado con **Auto Deploy** desde GitHub. Cada push a `main` dispara un deploy automático — no hay acción manual en Render.

**Flujo completo:**
1. Borrar webhook antes del push: `https://api.telegram.org/bot{TOKEN}/deleteWebhook?drop_pending_updates=false`
2. Push a `main` → Render detecta el cambio y despliega automáticamente.
3. Verificar en logs de Render: `[APScheduler] Scheduler iniciado.`

**Nota sobre GitHub:** arrastrar archivos al repo — nunca copy-paste (evita comillas tipográficas que rompen el código Python).

**Rollback:** revertir el commit en GitHub → Render lo detecta y hace rollback automático.

---

## Archivos del proyecto

| Archivo | Cuándo leer | Propósito |
|---------|------------|-----------|
| `handoff.md` | Siempre al inicio (auto via hook) | Estado operativo de la última sesión |
| `MEMORIA.md` | Al tomar decisiones de diseño | Decisiones, conceptos, lecciones |
| `CLAUDE.md` | Siempre al inicio | Arquitectura técnica (este archivo) |
| `NOTION_SCHEMA.md` | Al tocar código Notion | Schema completo, IDs, tipos de campos, dicts SC/PR |
| `REGLAS_NEGOCIO.md` | Al tocar categorización/tarjetas | Reglas de dominio, casos especiales, gastos fijos |
| `DEBUGGING.md` | Cuando algo falla | Síntomas → causas → soluciones |
| `TESTING.md` | Después de un deploy | Checklist de verificación manual |
| `bot.py` | Al escribir código | Código principal — handlers, IA, reportes, main |
| `config.py` | Al tocar constantes/dicts | Env vars, IDs, diccionarios de dominio (SC/PR/emojis/reglas) — solo datos |
| `notion_api.py` | Al tocar la capa HTTP Notion | nh, notion_request, query_notion_db, cache de meses |
| `tests/test_core.py` | Antes de cada deploy | Reglas de negocio: ciclos, parseo, categorización, edición |
| `tests/test_nombres.py` | Antes de cada deploy | Detecta NameError cross-módulo que `py_compile` no ve |
| `requirements.txt` | Al cambiar dependencias | Dependencias Python |
| `Dockerfile` | Al cambiar infra | Imagen Docker para Render (copia bot.py + config.py + notion_api.py) |

### Estructura `.claude/` (Claude Code)

| Archivo | Propósito |
|---------|-----------|
| `.claude/settings.json` | Modelo fijo (claude-sonnet-4-6) + permisos pre-aprobados para git/grep/ls |
| `.claude/hooks/SessionStart.sh` | Carga automática de versión, git status y handoff.md al iniciar sesión |
| `.claude/commands/deploy.md` | Slash command `/deploy` — flujo completo: borrar webhook → push → confirmar |
| `.claude/settings.local.json` | Overrides personales — gitignored, no commitear |

**Ruta local del proyecto:** `/Users/jordi/Documents/Claude/Projects/Bot-gastos/`

---

## Cómo trabajar en este proyecto

- Respuestas directas, sin postambles. Una sola pregunta si hay duda.
- No confirmar de más — si ya está documentado, actuar directamente.
- Cuando Jordi aclara su intención, escuchar primero antes de implementar lo que "parece más inteligente".
- Siempre verificar fecha real del sistema. "Ayer" = día anterior real.
- Deploy en orden: borrar webhook → push a GitHub → Manual Deploy en Render.
- GitHub: arrastrar archivos — nunca copy-paste (evita comillas tipográficas que rompen el código Python).

### Flujo de mantenimiento — Google Drive "Bot-gastos"

Jordi sube capturas de pantalla de errores del bot a la carpeta **Bot-gastos** de Google Drive (ID: `1tOuK2JpoeVIItaNimtuFEmvM7Llrh1YK`). Al inicio de cada sesión de mantenimiento:

1. Abrir la carpeta con el Google Drive MCP (`search_files` con `parentId = '1tOuK2JpoeVIItaNimtuFEmvM7Llrh1YK'`).
2. **Limpieza:** si hay más de 10 archivos, borrar los más viejos (por `createdTime`) hasta dejar exactamente 10.
3. Revisar las capturas nuevas y diagnosticar/corregir los errores encontrados.

---

## ⚠️ PROTOCOLO DE CIERRE DE SESIÓN — ejecutar siempre, sin esperar que Jordi lo pida

Al terminar cualquier sesión en la que se haya tocado código o tomado decisiones, actualizar los
documentos antes del último commit. **Jordi no debería tener que pedir esto nunca.**

### Qué actualizar según lo que se hizo

| Si en esta sesión... | Actualizar |
|----------------------|------------|
| Cualquier cambio (siempre) | `handoff.md` — sobreescribir con estado actual |
| Se tomó una decisión de diseño, se aclaró un concepto, se descartó algo con razonamiento | `memoria.md` — agregar entrada nueva al inicio |
| Cambió una función clave, un endpoint, una capacidad del bot, la versión | `CLAUDE.md` — sección correspondiente |
| Se descubrió/corrigió un tipo de campo en Notion, cambió un ID, se agregó un dict | `NOTION_SCHEMA.md` |
| Cambió una regla de categorización, tarjeta, ciclo, o caso especial | `REGLAS_NEGOCIO.md` |
| Se encontró y resolvió un fallo nuevo no documentado antes | `DEBUGGING.md` — agregar síntoma + solución |
| Se agregó una feature que necesita verificación | `TESTING.md` — agregar caso de test |

### Cómo cerrar bien una sesión

1. Actualizar los archivos `.md` que correspondan (tabla arriba).
2. Actualizar `handoff.md` con el commit hash final, estado del deploy y próximos pasos.
3. Hacer commit de los docs junto con el código: `git add *.md && git commit`.
4. Push a GitHub.

### Qué va en cada archivo (resumen rápido)

- **`handoff.md`** — el "qué": commit, deploy, cambios de esta sesión, qué verificar, qué sigue.
- **`memoria.md`** — el "por qué": decisiones, conceptos, lecciones, cosas descartadas con razonamiento.
- **`CLAUDE.md`** — el "cómo es": arquitectura actual, capacidades, funciones clave. Sin historia.
- **`NOTION_SCHEMA.md`** — schema vivo de las BDs. Actualizar cuando cambia algún campo o ID.
- **`REGLAS_NEGOCIO.md`** — reglas del dominio. Actualizar cuando Jordi aclara o cambia una regla.
- **`DEBUGGING.md`** — base de conocimiento de fallos. Agregar cada problema nuevo resuelto.
- **`TESTING.md`** — checklist de verificación. Agregar tests para cada feature nueva.
