# handoff.md — Estado operativo

> Se sobreescribe al final de cada sesión. Responde: ¿dónde quedó el proyecto?
> Para arquitectura técnica: `CLAUDE.md`. Para decisiones y lecciones: `docs/MEMORIA.md`.

---

## 2026-12-31 — v28.14.1: no perder mensajes tras una caída

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-07db8j` → PR a main |
| Deploy | Auto Deploy de Render al hacer merge |

**Qué cambió:** al arrancar, el bot ya no descarta los mensajes pendientes de Telegram, y filtra reintentos por `update_id`. Los pasos de deploy usan `drop_pending_updates=false`.

**Verificar:** `/diagnostico` → 28.14.1.

**Pendiente:** si se repite el 503, abrir la URL del bot para despertarlo y revisar los Events/Logs de Render para confirmar la causa.

---

## 2026-12-01 — v28.14.0: la foto del ticket se guarda en Notion

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-ca1k3n` → PR a main |
| Tests | 134 passed |
| Deploy | Auto Deploy de Render al hacer merge (instala Pillow: el build tarda un poco más) |

**Qué cambió:** al confirmar un ticket por foto, la foto queda como imagen dentro de la página del gasto en Notion, abajo de la tabla de productos, con pie «Ticket · N KB». Se comprime a gris + autocontraste + WebP calidad 45: ~20–30 KB por ticket. Nueva dependencia: `Pillow`.

**Verificar:** caso «Foto del ticket en Notion» de `docs/TESTING.md`. Si la letra de un ticket deslavado no se lee, subir `TICKET_CALIDAD` en `config.py` (50–60).

**Pendiente (requiere ok de Jordi):** propiedad tipo Archivo «Ticket» en la base Gastos para ver la foto en vistas de galería. Es cambio de estructura; hoy no hace falta.

---

## 2026-11-30 — v28.13.3: bloques del reporte separados

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-hegxhp` → PR a main |
| Tests | 131 passed |

**Qué cambió:** tras el deploy de v28.13.2, Telegram fundió los 3 bloques en uno (los `<pre>` iban pegados). Ahora van separados por un renglón vacío. También se quitan los renglones «Total esta semana: $…» que el LLM repetía abajo.

**Verificar:** `/reporte` → 3 cajas separadas, títulos en su propio renglón, solo 1–2 frases abajo.

---

## 2026-11-30 — v28.13.2: corregir el ticket antes de confirmarlo

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-hegxhp` → PR #20 a main (junto con v28.13.1) |
| Tests | 129 passed |
| Deploy | Auto Deploy de Render al hacer merge |

**Qué cambió:** con el preview de un ticket esperando, el texto o la voz corrigen SOLO ese ticket («solo cambia la categoría a restaurantes»). Antes se iba a editar el último gasto guardado (otro).

**Verificar:** caso «Corregir ticket antes de confirmar» de `docs/TESTING.md`.

---

## 2026-11-30 — v28.13.1: reporte semanal en 3 bloques

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-hegxhp` → PR a main |
| Tests | 126 passed |
| Deploy | Auto Deploy de Render al hacer merge |

**Qué cambió:** el reporte de Telegram (`/reporte`, semanal y mensual) sale en 3 bloques del mismo ancho: Resumen (total, semana/ciclo anterior, diferencia), Categoría y Tarjeta, con 1–2 frases debajo. Se quitan las tablas sueltas que el LLM repetía debajo («Tarjeta  Monto…»).

**Verificar:** caso «Reporte en 3 bloques» de `docs/TESTING.md`.

---

## 2026-11-30 — v28.13.0: todas las respuestas con números en bloque alineado

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-avibcy` → PR a main |
| Tests | 123 passed |
| Deploy | Auto Deploy de Render al hacer merge |

**Qué cambió:** todos los modos de consulta que devuelven varias cifras (ranking de categorías, por año, por tarjeta, tendencia, mes más caro, recurrentes, MSI, posición financiera, ingresos vs gasto, margen, proyección, comparar ciclos, semanas, días, duplicados, hormiga, desviación) ahora traen `_TextoConResumen` y se pintan con `_tabla_kv` (etiqueta · valor, ≤30 columnas), con una sola frase del LLM debajo. «El gasto más caro / más antiguo» usa la tabla de gastos. `/resumen`, `/estadisticas` y el reporte semanal/mensual de Telegram usan el mismo bloque, sin emojis dentro (descuadraban columnas) y con el total adentro. El reporte ya no pide bullets al LLM: solo 2 frases.

**Verificar:** «¿en qué se me va el dinero?», «¿cómo voy este mes?», «¿qué MSIs tengo?», `/resumen`, `/estadisticas`, `/reporte`.

---

## 2026-11-30 — v28.12.0: lista de consulta agrupada por categoría

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-avibcy` → PR a main |
| Tests | 120 passed |
| Deploy | Auto Deploy de Render al hacer merge |

**Qué cambió:** en las consultas con lista de gastos (modo detalle), todo sale en UN solo bloque monoespaciado agrupado por categoría (presupuesto): subtítulo «Despensa · $834», sus gastos debajo, grupos de mayor a menor, total general al final. Abajo va una sola frase de comentario del LLM. El prompt prohíbe tablas Markdown y `_limpiar_tablas_md` quita las que se cuelen (y las negritas).

**Verificar:** «¿cuánto gasté esta semana?» → bloque agrupado + 1 frase, sin tablas con «|».

---

## 2026-11-30 — v28.11.0: varias peticiones en un mensaje

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-avibcy` → PR a main (v28.10.0 #16 ya en main) |
| Tests | ✅ 117/117 + simulación: «cambia el Oxxo a 200 y borra el Temu» (dos propuestas, confirmadas en orden inverso) y «gasté 200 en el Oxxo y dime cuánto llevamos» |

- Intención `varios`: hasta 3 peticiones por mensaje, en orden, cada una por el flujo completo.
- Token por propuesta en los botones (edición y borrado) para que no se pisen.
- Fix: «cambia el Oxxo a 200» ya no se registra como gasto nuevo.
- [ ] Tras el deploy: caso 1l de `docs/TESTING.md`.

---

## 2026-11-30 — v28.10.0: conversación de siguiente nivel

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-avibcy` → PR a main (v28.9.0 #14 y v28.9.1 #15 ya en main) |
| Tests | ✅ 112/112 + simulación de conversación completa (responder a aviso → editar → deshacer → «el segundo» → borrar) |

- Responder a una ficha de gasto = ese gasto (por el enlace de Notion). «El segundo», «el de Temu» sobre la última lista. Borrar cualquier gasto platicando (archiva). Deshacer la última edición.
- Fix: la memoria persistente se corrompía al pasar de 1,900 caracteres (olvidaba todo tras reiniciar). Fix: «más caro» ya no secuestra consultas nuevas.
- Las respuestas a consultas ven la conversación reciente (solo para continuidad; las cifras siguen saliendo de Notion).
- [ ] Tras el deploy: caso 1k de `docs/TESTING.md`.
- Siguiente paso posible: varias intenciones en un mensaje (ver MEMORIA).

---

## 2026-11-30 — v28.9.1: ver un gasto y responder a mensajes

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-avibcy` → PR a main (v28.9.0 ya en main, #14) |
| Tests | ✅ 102/102 |

- Captura de Jordi (29-nov 6:58 pm): «¿cuál es el método de pago de Gloria?» y «dame los detalles de este gasto» (respondiendo a una tabla) devolvían toda la tabla de ENE27 con «Sin gastos que coincidan».
- Nuevo: intención `ver_gasto`, contexto del mensaje citado, `comercio` con personas y búsqueda ampliada si sale vacía.
- [ ] Tras el deploy: caso 1i-bis de `docs/TESTING.md`.

---

## 2026-11-30 — v28.9.0: bot más conversacional, siempre gratis

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-avibcy` → PR a main |
| Tests | ✅ 100/100 |
| Render | Sin cambios de env: `GROQ_MODELO_RAPIDO` es opcional (default `openai/gpt-oss-20b`) |

- Editar cualquier gasto platicando: «cambia la compra del Oxxo del jueves a 200», «quiero corregir el súper de ayer» → busca en Notion, propone con ✅/❌; si hay varios, botones para elegir.
- El bot pregunta cuando le falta un dato («cargué gasolina» → «¿De cuánto fue?») y combina la respuesta.
- Charla natural en vez de «No entendí»; registros y ediciones quedan en la memoria de conversación.
- Escalones de Groq: 20b clasifica, 120b redacta; un 429 pausa ese modelo y usa el otro; si caen los dos, parser clásico.
- [ ] Tras el deploy: casos 1i y 1j de `docs/TESTING.md` y `/diagnostico` con los dos renglones en 🟢.
- [ ] Vigilar unos días que el 20b clasifique bien. Si falla, `GROQ_MODELO_RAPIDO=openai/gpt-oss-120b` en Render, sin re-deploy.

---

## 2026-11-29 — v28.8.0: sugerir categoría de un gasto

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-eema5q` → PR a main |
| Tests | ✅ 86/86 |

- Tras registrar un gasto: «es un libro infantil, ¿en qué categoría me recomiendas ponerlo?» → el bot sugiere subcategoría + presupuesto del catálogo, con una línea de por qué. Botones ✅ Usar esta · 🔄 Otra · ✖️ Dejarla (o por texto/voz). Solo al aceptar edita Notion.
- Caso real: Combel* $290 HEYB25 ENE27 (29-nov), guardado como Abarrotes/Despensa; es un libro infantil para Ezra.
- [ ] Tras el deploy: correr el caso 1h de `docs/TESTING.md`.

---

## 2026-11-28 — v28.7.1: el icono «</>» ya no tapa el primer monto

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-kovt9n` → PR a main |
| Tests | ✅ 82/82 |

- En la tabla de gastos, Telegram iOS pinta su icono «</>» arriba a la derecha del bloque y se encimaba con el primer monto (captura de Jordi). Ahora el primer renglón es el encabezado «Fecha  Concepto», libre a la derecha.
- La tabla de 30 columnas cabe sin partirse en el iPhone (confirmado en la captura).
- [ ] Tras el deploy: «¿cómo va ENE27?» y ver que el icono quede sobre espacio vacío.

---

## 2026-11-28 — v28.7.0: comandos en lenguaje natural

| Item | Estado |
|------|--------|
| Branch | `claude/project-thread-ip1kex` → PR #11 (mergeado 28-nov) |
| Tests | ✅ 81/81 (con #10) |

- «corre una prueba», «haz un diagnóstico», «dame el resumen», «borra el último gasto»… por texto o voz = el comando con diagonal (`detectar_comando_nl` + intención `comando` de Groq).
- Fix: botones de eliminar que no salían de `/eliminar` no respondían (handler global `^elim_`).
- Va sobre v28.6.0 (#10, listas en tabla), ya mergeado en main.
- [ ] Tras el deploy: correr el caso 1g de `docs/TESTING.md`.

---

## Sesión en curso: 2026-11-25 → 2026-11-28 (v28.6.0) — mantenimiento

Sigue el «Plan de mantenimiento del bot de gastos» (fases 1–4). Desde el 28-nov-2026 Jordi y Nane vuelven a usar el bot a diario.

| Item | Estado |
|------|--------|
| Versión | 28.6.0 en PR (28.5.1 #9, 28.3.2 #4, 28.3.3 #5, 28.4.0 #6 y 28.4.1 #7 ya en main) |
| Branch | `claude/project-thread-kovt9n` → PR a main (v28.6.0) |
| Producción | v28.4.1 + `GROQ_MODELO_VISION=qwen/qwen3.8-27b` en Render; `/diagnostico` todo en 🟢 (28-nov 11:22) |
| Tests | ✅ 77/77 |

### Hecho
- v28.3.2 (#4): cache de meses de Balance paginado (antes solo 50 filas).
- ENE27…DIC27 creados en Balance (opción 2027 en «Año»).
- v28.3.3 (#5): `/diagnostico` lista el catálogo de Groq si visión o audio murieron.
- v28.4.0 (#6): tarjeta por defecto según el día de corte: 5–11 BBVA05, 12–24 BBVA12, 25 al 4 HEYB25.
- v28.4.1 (#7): presupuestos (Impuestos, Diezmo, Personal; Generosidad/Iglesia/Departamento fuera de `PR`).
- 28-nov: fotos de tickets reparadas. Groq retiró `qwen/qwen3.6-27b`; Jordi agregó `GROQ_MODELO_VISION=qwen/qwen3.8-27b` en Render.
- v28.5.0: desglose del ticket desplegable en Telegram (cita expandible) en preview, confirmación y aviso a la pareja (pedido de Jordi). Tests 71/71.
- v28.5.1: texto pasa a `openai/gpt-oss-120b` (default en `config.py`; revisión del catálogo de Groq con Jordi) y «Nani» → «Nane» en nombres y prompts.
- v28.6.0: listados de gastos como tabla alineada (fecha · concepto · monto, ≤30 columnas) armada en código; el LLM solo comenta. Antes la consulta decía «12 gastos» y listaba 8 (`res["top"]` cortado a 8): ahora salen hasta 20 + «… y N más». Mismo formato en `/top`, `/buscar` y el preview de acciones masivas.
- v28.4.2: default de visión en `config.py` = `qwen/qwen3.8-27b` (reemplaza al PR #3) + docs (DEBUGGING: receta para modelo retirado y 403 de Google Vision).

### Pendiente
- [ ] Tras el deploy de v28.6.0: preguntar «¿cómo vamos en ENE27?» en el iPhone y ver que ningún renglón de la tabla se parta. Si se parte, bajar `TABLA_ANCHO` (bot.py) a 28.
- [x] Foto real leída bien (Super Rancherita, 28-nov 11:24). El registro viejo del 25-nov (sin desglose) lo borró Jordi a mano; queda el de la foto.
- [ ] Tras el deploy de v28.5.0: mandar un ticket y ver que el desglose se abre y se cierra.
- [ ] Tras el deploy de v28.5.1: `/diagnostico` debe mostrar Texto · `openai/gpt-oss-120b` en 🟢 (si sale 20b, hay `GROQ_MODELO_TEXTO` en Render que lo pisa). Probar una consulta y ver que no tarde de más.
- [ ] Cerrar el PR #3 (lo reemplaza v28.4.2).
- [ ] Google Vision (respaldo) da 403: habilitar Cloud Vision API en la llave de Google Cloud.
- [ ] El log de Render imprime el token de Telegram (logger `httpx` en INFO): bajarlo a WARNING (PR aparte, si Jordi dice que sí).
- [ ] Definir BMEX04 en la regla de tarjeta por defecto (idea de Jordi).
- [ ] Crear filas 2028 en Balance antes de nov-2027 (con OK de Jordi).
- [ ] 10 gastos viejos (jun–ago 2026, $4,416) siguen ligados a presupuestos que no existen: Jordi decidió dejarlos así.

---

## Sesión cerrada: 2026-11-25 (v28.3.0)

### Objetivo
Cambio de reglas de Jordi: tarjeta por defecto **HEYB25** y ciclo activo desde el **día 25**.

| Item | Estado |
|------|--------|
| Versión | 28.3.0 |
| Branch | `claude/project-thread-h4w211` → PR a main (sin mergear) |
| Deploy | ⏳ pendiente: al mergear, seguir el flujo de deploy de abajo |
| Tests | ✅ 61/61 |

### Qué cambió
- `calcular_tarjeta`: sin tarjeta explícita → `TARJETA_DEFAULT = "HEYB25"` (config.py).
- `mes_activo_str()` = `calcular_mes(hoy, "HEYB25")`: hoy ≥ 25 → mes+2, hoy < 25 → mes+1. El 25-nov-2026 el ciclo activo es ENE27.
- `_dias_en_ciclo()` ancla en `DIA_INICIO_CICLO = 25` (proyección de `/resumen`).
- `job_reporte_mensual` pasa del día 5 al día 25 (2pm MX): reporta el ciclo que acaba de cerrar.
- Docs: CLAUDE.md, REGLAS_NEGOCIO.md, MEMORIA.md, DEBUGGING.md, TESTING.md. Se descartan las fechas de pago 15/30.

### Pendiente
- [ ] Mergear el PR y desplegar (borrar webhook → push a main).
- [ ] `/diagnostico`: confirmar que los modelos de Groq siguen vivos (el bot estuvo sin uso desde ~sep-2026). Si murieron, cambiar la env var en Render o hacer bypass.
- [ ] Probar: "Oxxo 45" sin tarjeta → HEYB25 y Mes correcto; `/resumen` muestra el ciclo activo nuevo.
- [ ] Log de Render: `Bot corriendo 28.3.0` y `reporte_mensual (día 25 2pm MX)`.

Contexto financiero (no técnico): Notion › Finanzas › 🤖 Contexto Claude — https://app.notion.com/p/4237eb0cbb928181880ec5cac649beb1

---

## Sesión anterior: 2026-08-17

### Objetivo
El bot no respondía a consultas en lenguaje natural. Resultaron **dos bugs
independientes y superpuestos**, uno tapando al otro.

---

### Estado del código

| Item | Estado |
|------|--------|
| Versión | 28.2.0 |
| Branch | main |
| GitHub | ✅ pushed |
| Deploy en Render | ✅ AUTO |
| Tests | ✅ 55/55 — `.venv/bin/pytest tests/ -q` |

---

### 🔴 Bug 1 (v28.1.0) — `_meses_cache` indefinido

Regresión propia de v28.0.0: la modularización usó `from X import *`, que **no trae
nombres con `_` inicial**. `_meses_cache` quedó indefinido y toda consulta moría con
`NameError`. Sin error handler global, PTB se lo tragaba → **silencio total**.
`py_compile` no lo ve porque `NameError` es de runtime.

### 🔴 Bug 2 (v28.2.0) — Groq retiró los modelos

**Groq eliminó `llama-3.3-70b-versatile` y `meta-llama/llama-4-scout`.** La API
devolvía `404 model_not_found` en cada llamada. Con Bug 1 arreglado el síntoma cambió
de silencio a *"No pude registrar ese gasto"*: al fallar la clasificación, el bot caía
al parser clásico y trataba la pregunta como un gasto.

Verificado contra la API real: el catálogo entero cambió. Ya no hay ningún modelo Llama.

---

### Qué cambió (v28.2.0)

**Modelos nuevos** — elegidos midiendo contra la API real, no por intuición:

| Uso | Modelo | Nota |
|-----|--------|------|
| Texto | `openai/gpt-oss-20b` (desde v28.5.1: 120b) | 5/5 aciertos de clasificación · ~0.6 s |
| Visión | `qwen/qwen3.6-27b` | único multimodal del catálogo |
| Audio | `whisper-large-v3-turbo` | sin cambios, sigue vivo |

Descartados con datos: `compound-mini` (rate limit 429 inmediato),
`gpt-oss-120b` (16 s/llamada), `qwen` para texto (contamina con `<think>`).

**`reasoning_effort` — el hallazgo que hace esto viable**
Los modelos nuevos razonan antes de responder. Sin limitarlo tardan **~16 s** y con
`max_tokens` bajo devuelven **cadena vacía** (el razonamiento agota el presupuesto).
Con `reasoning_effort=low`: **0.6 s**. Cada familia acepta valores distintos
(gpt-oss: low/medium/high · qwen: none/default) y uno inválido da HTTP 400, así que
`_groq_chat()` **reintenta sin el parámetro** en vez de dejar al bot sin LLM.
`GROQ_MIN_TOKENS=700` es el piso que protege la respuesta del razonamiento.

**Modelos configurables sin re-deploy**
Viven en `config.py` y se leen de env: si Groq vuelve a retirar uno, se cambia desde
el panel de Render sin tocar código.

**`/diagnostico` (nuevo)** — el comando que rompe el ciclo "captura → mandar → arreglar":
verifica que el modelo de texto responda, que visión y audio existan en el catálogo,
que Notion conteste y qué ciclos hay en cache. Con esto el fallo se ve en 5 segundos.

**Otros**
- `_extraer_json` limpia bloques `<think>` (incluidos los truncados sin cerrar).
- `VERSION` en config.py: una sola fuente para el log de arranque y `/diagnostico`.

**Tests 47 → 55:** modelos retirados no pueden reaparecer (busca en literales de
código, ignora comentarios), los modelos vienen de config y no hardcodeados,
`GROQ_MIN_TOKENS` suficiente, efforts distintos por familia, `_extraer_json` con
`<think>`. **Verificado que el test falla** al inyectar un modelo muerto.

---

### Pendiente de verificación (después del deploy)

- [ ] `/diagnostico` → todo 🟢 (si algo sale 🔴, ahí está el problema)
- [ ] **"En promedio cuánto gasto de Ezra al mes?"** → responde con la cifra real
- [ ] Se ve `🔍 promedio mensual · Ezra…` antes de la respuesta
- [ ] Foto de ticket → extrae comercio y monto (visión con qwen, **sin verificar aún
      contra una foto real** — qwen dio 503 por sobrecarga durante las pruebas)
- [ ] Nota de voz → transcribe
- [ ] Log de Render: `Bot corriendo 28.2.0`

---

### Flujo de deploy

1. `.venv/bin/pytest tests/ -q` ← obligatorio
2. Borrar webhook: `https://api.telegram.org/bot{TOKEN}/deleteWebhook?drop_pending_updates=true`
3. Push a main → Render Auto Deploy
4. `/diagnostico` en Telegram para confirmar que todo quedó 🟢

---

### Próximos pasos

1. Verificar la lista de arriba, sobre todo **fotos de ticket** (visión sin probar en real)
2. **Nivel 2 (pendiente de decisión):** sustituir los 39 modos hardcodeados por tool
   calling — 4-5 herramientas genéricas que el LLM combina. Hoy cada pregunta fuera
   de esos modos exige una sesión de desarrollo. Estimado 2-3 sesiones.
3. **Backlog:** bot proactivo (avisos de metas), reconciliación email BBVA (postergado)

---

### Lecciones

1. **Un proveedor de LLM puede retirar un modelo y dejar la app muerta.** No había
   ninguna alerta: el bot se degradaba en silencio al parser clásico. De ahí
   `/diagnostico` y los modelos por env var.
2. **Dos bugs pueden taparse mutuamente.** Al arreglar el `NameError`, el síntoma
   cambió y reveló el 404 que estaba debajo. Arreglar el primero no "no sirvió" —
   fue lo que permitió ver el segundo.
3. **Medir antes de elegir.** El candidato obvio (`compound-mini`, que respondía
   perfecto en la primera prueba) era inservible por rate limit; el que parecía
   lento (`gpt-oss`) resultó el bueno al descubrir `reasoning_effort`.
