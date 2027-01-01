# DEBUGGING.md — Guía de diagnóstico y troubleshooting

> Cuando algo falla, empezar aquí. Síntomas → causa probable → cómo verificar → solución.

---

## Varios bloques de código salen fundidos en uno (resuelto v28.13.3)

**Síntoma:** el reporte muestra un solo bloque y los títulos pegados al renglón anterior («▲$4,389Categoría»).
**Causa:** `<pre>…</pre><pre>…</pre>` sin nada entre ellos: Telegram une las entidades contiguas.
**Solución:** siempre un renglón vacío (`\n\n`) entre bloques `<pre>`.

## Corrección escrita a un ticket por foto edita OTRO gasto (resuelto v28.13.2)

**Síntoma:** con el preview del ticket esperando Confirmar, «cambia la categoría a restaurantes» muestra «Propuesta de cambio» de un gasto anterior (otro concepto, tarjeta, fecha), o el bot dice «Listo» sin cambiar nada.
**Causa:** `conv_foto` solo escuchaba los botones; el texto caía en `conv_gasto`, que edita el último gasto GUARDADO (el ticket aún no lo está).
**Solución:** `FOTO_CONFIRMAR` tiene handlers de texto y voz (`_foto_texto`) que editan solo el ticket pendiente.

## Checklist rápido post-deploy

Antes de investigar cualquier fallo, verificar estas 4 cosas en los logs de Render:

```
✅ [APScheduler] Scheduler iniciado. Jobs: reporte_semanal (lun 9am), reporte_mensual (día 25 2pm)
✅ Webhook set successfully
✅ Application started
✅ (sin líneas de ERROR o Traceback al arrancar)
```

---

## Consultas: tabla con «|» debajo del bloque de código
- **Causa:** el LLM escribe tablas Markdown que Telegram no pinta.
- **Solución (v28.12.0):** el prompt lo prohíbe y `_limpiar_tablas_md` borra las filas `| … |` y las `**`. Si reaparece, revisar que la respuesta pase por `_limpiar_tablas_md` en `responder_consulta_groq`.

## Problemas de deploy / arranque

### El bot no responde a ningún mensaje

**Causas posibles (en orden de probabilidad):**
1. Webhook no configurado o apuntando a URL antigua
2. Render no terminó el deploy (sigue corriendo la versión anterior)
3. `TELEGRAM_TOKEN` incorrecto o vacío en env vars de Render

**Diagnóstico:**
```
# Verificar webhook activo:
https://api.telegram.org/bot{TOKEN}/getWebhookInfo
# Debe mostrar: "url": "https://bot-gastos-socj.onrender.com/webhook"
# pending_update_count alto = mensajes acumulados sin procesar
```

**Solución:**
1. Borrar webhook: `https://api.telegram.org/bot{TOKEN}/deleteWebhook?drop_pending_updates=false`
2. Push cualquier cambio a `main` en GitHub → Render hace **Auto Deploy** automáticamente.
3. El bot se autoconfigura el webhook al arrancar.

> ⚠️ Render tiene Auto Deploy activado — nunca se hace deploy manual desde la UI de Render.

### Render "dormido" — primer mensaje tarda 30-60s

El plan gratuito de Render hiberna el servicio si no hay tráfico. UptimeRobot hace ping cada 5 min al endpoint `GET /` para mantenerlo vivo. Si UptimeRobot está caído o el intervalo cambió, el bot puede dormirse.

**Verificar:** https://uptimerobot.com → monitor "Bot Gastos" → debe estar UP con intervalo 5 min.

### `[APScheduler] Scheduler iniciado` no aparece en logs

El scheduler no arrancó. Causas:
- Error de importación de APScheduler (verificar `requirements.txt` tiene `APScheduler==3.10.4`)
- Error en `main()` antes de que llegue a `scheduler.start()`
- Conflicto de event loop con python-telegram-bot

**Solución:** revisar el traceback completo en logs de Render desde el inicio del deploy.

---

## Problemas con Notion / Balance

### `/resumen` dice "No encontré el mes ENE27" o el gasto queda sin Mes
Log: `Mes XXX no encontrado en BD Balance` / `gasto guardado SIN relacion de mes`.
Dos causas posibles:
1. **La fila del ciclo no existe en Balance.** Las filas se crean a mano (el bot no las crea). Con el ciclo desde el día 25 (v28.3.0) el ciclo activo va dos meses adelante, así que hay que tener creado el año siguiente antes de noviembre. Crear `ENE27`…`DIC27` con las cuatro etiquetas (Gasto:, Ingreso:, Restante:, Ahorro:) igual que las demás filas.
2. **Cache sin paginar (arreglado en v28.3.2).** Antes se leía solo la primera página de 50 filas de Balance; desde la fila 51 algún mes quedaba fuera. Ahora `_cargar_meses_balance()` usa `query_notion_db` (paginado).

### Un gasto se guarda pero no suma en su presupuesto
Causa: la relación Presupuesto apunta a una página que no está en la BD Presupuestos (pasó con Generosidad, Iglesia y Departamento hasta v28.4.1). Revisar que el destino exista en `PR` y en Notion; `TestPresupuestosValidos` lo vigila.

## Problemas con Groq

### «Cambia el Oxxo a 200» registraba un gasto nuevo — v28.11.0
**Causa:** `_parece_gasto_estricto` solo veía «≤9 palabras y termina en número», así que se saltaba Groq y el parser clásico guardaba «Cambia El Oxxo A» $200. **Fix:** excluye mensajes con «?», que empiezan con verbo de edición/consulta, que traen «fue/era/ponle…» o con «a/en» antes del número.

### Dos propuestas en el mismo chat se pisaban — v28.11.0
**Causa:** `_staged_edits[uid]` y `context.user_data["gasto_eliminar"]` guardaban una sola propuesta por usuario; la segunda reemplazaba a la primera y el ✅ de arriba aplicaba la de abajo. `callback_eliminar` además hacía `user_data.clear()`. **Fix:** token por propuesta en el `callback_data` (`_propuestas`); los botones viejos sin token siguen funcionando.

### El bot «olvida» la conversación después de un reinicio — v28.10.0
**Causa:** `_escribir_memoria_notion` cortaba el JSON a 1,900 caracteres a media cadena cuando la memoria crecía (8 turnos + 10 resultados ya pasaban). El JSON quedaba inválido y `mem_cargar` devolvía memoria vacía.
**Fix:** `_memoria_a_rich_text` parte el JSON en varios trozos de rich_text y, si aún no cabe, recorta turnos/resultados, nunca el texto.

### «El más caro» respondía con una lista vieja — v28.10.0
**Causa:** `_manejar_referencia` interceptaba cualquier mensaje con «más caro» y usaba `last_results`. **Fix:** solo si el mensaje es corto (≤5 palabras) o dice «de esos / de la lista».

### «Sin gastos que coincidan» debajo de una tabla llena — v28.9.1
**Síntoma:** «¿cuál es el método de pago de Gloria?» respondía con la tabla de todo el ciclo y «Sin gastos que coincidan». Responder (deslizar) a un mensaje del bot con «dame los detalles de este gasto» daba lo mismo.
**Causa:** el planner no ponía nombres de personas en `comercio`, así que traía todo el ciclo activo (ENE27) y el redactor no veía a Gloria (el gasto era de NOV26). El bot además ignoraba `reply_to_message`.
**Fix:** intención `ver_gasto` (busca el gasto y muestra su tarjeta), `_texto_citado` para respuestas a mensajes, `comercio` acepta personas y se amplía a 4 ciclos → historia si sale vacío.

### Se acabó la cuota diaria de Groq (429) — v28.9.0
**Síntoma:** en el log «Groq <modelo> sin cuota (429) — pausa Ns»; `/diagnostico` marca un escalón con «sin cuota por hoy».
**Causa:** el plan gratis limita por modelo (~1,000 llamadas y ~200k tokens al día cada uno).
**Qué pasa solo:** `groq_completar` pausa ese modelo (lo que diga `retry-after`, máx. 1 h) y usa el otro escalón; si los dos están sin cuota, el bot cae al parser clásico. Nunca cobra: no hay tarjeta registrada.
**Si se repite a diario:** bajar llamadas (p. ej. `GROQ_MODELO_RAPIDO` ya hace lo mecánico) o revisar si algo entró en bucle. No subir a plan de pago.

### Fotos de tickets: "❌ No pude leer el ticket" aunque la foto sea clara

**Causa principal:** Groq retiró el modelo de visión. En el log de Render (filtro `vision`) aparece `Groq vision error (...): Error code: 404 ... model_not_found`. Pasó con `qwen/qwen3.6-27b` (~sep-2026, resuelto el 28-nov-2026).
**Solución (sin tocar código):**
1. `/diagnostico` en Telegram: si Visión sale en 🔴, el mismo mensaje lista el catálogo vivo de Groq.
2. Render › Environment › agregar o editar `GROQ_MODELO_VISION` con un modelo de visión del catálogo (hoy `qwen/qwen3.8-27b`) › Save and deploy.
3. `/diagnostico` otra vez (Visión en 🟢) y probar con una foto.
Lo mismo aplica a `GROQ_MODELO_TEXTO` y `GROQ_MODELO_AUDIO`. Después, actualizar el default en `config.py` para no depender de la variable.

**Causa secundaria (respaldo):** `Vision API error 403` en el log = Google rechaza la llave de `GOOGLE_VISION_API_KEY`. En Google Cloud Console: APIs y servicios › Biblioteca › habilitar **Cloud Vision API**, y en Credenciales › la llave › Restricciones de API, incluir Cloud Vision API. Sin esto, si Groq falla no hay respaldo.

### El bot no entiende mensajes en lenguaje natural (responde "🤔 No entendí")

**Causa 1:** `GROQ_API_KEY` vacía o inválida → cae al parser clásico que es estricto.
**Verificar:** Render → Environment → buscar `GROQ_API_KEY`

**Causa 2:** Quota de Groq agotada (~1,000 req/día en free tier).
**Verificar:** https://console.groq.com → Usage → ver si hay errores 429.
**Solución temporal:** el bot funciona con parser clásico mientras se espera reset (00:00 UTC).

**Causa 3:** El clasificador devolvió `otro` para el mensaje.
**Verificar:** activar logging DEBUG y buscar el raw JSON que devolvió `clasificar_mensaje_groq`.

### Groq alucina datos en consultas (inventa cifras o meses)

El `prompt_resp` tiene una REGLA CRÍTICA que prohíbe esto. Si ocurre:
1. Verificar que el deploy más reciente está activo (el fix se hizo en sesión 2026-05-26)
2. Si persiste, puede ser que `datos` llegue con contenido de un ciclo diferente al esperado
3. Agregar logging del valor de `datos` justo antes de `prompt_resp` para verificar

### El plan de consulta (JSON) llega malformado o vacío

**Síntoma:** logs muestran `Plan de consulta inválido — raw: ...`
**Causa:** Groq devolvió texto en lugar de JSON, o el JSON tiene formato incorrecto.
**Solución:** `_extraer_json` intenta parsear el raw — el raw en el log muestra qué devolvió Groq.
Si el modelo está teniendo problemas, puede ser quota o context window lleno.

---

## Problemas con Notion

### Subcategoría no filtra correctamente (devuelve todos los gastos)

**Causa más probable:** el ID de relación llega con guiones pero se compara sin guiones (o viceversa).
**Verificar en código:**
```python
sc_id = SC.get(subcategoria, "").replace("-", "")  # SC no tiene guiones
rel_sc = props.get("Subcategoria", {}).get("relation", [])
if not any(r.get("id", "").replace("-", "") == sc_id for r in rel_sc):
```
Ambos lados deben tener `.replace("-", "")`.

### El campo Tarjeta no filtra (devuelve gastos de todas las tarjetas)

**Causa:** el campo `Tarjeta` es `rich_text`, no `select`. Si se lee como select, devuelve vacío y el filtro falla silenciosamente.
**Verificar:**
```python
# CORRECTO:
t = "".join(rt.get("plain_text", "") for rt in props.get("Tarjeta", {}).get("rich_text", []))
# INCORRECTO (falla silencioso):
t = props.get("Tarjeta", {}).get("select", {}).get("name", "")
```

### Queries de Notion devuelven 0 resultados inesperadamente

**Verificar en orden:**
1. ¿El filtro `Archivado=False` está presente? (si no, los gastos archivados se excluyen por defecto en algunos modos pero no en otros)
2. ¿El campo `Mes` tiene el formato exacto? (`"JUN26"` no `"Jun26"` ni `"jun26"`)
3. ¿Los IDs de relación tienen guiones removidos?
4. ¿El timeout es suficiente? Queries históricas necesitan `NOTION_T_LONG = 15`

### Error 401 en Notion API

`NOTION_TOKEN` inválido o expirado. Regenerar en https://www.notion.so/my-integrations.

### Error 400 / propiedad no encontrada

El nombre del campo en el filtro no coincide exactamente con el nombre en Notion (case-sensitive).
Usar los nombres exactos de `NOTION_SCHEMA.md`.

### Ticket con productos → "Error al guardar en Notion."

**Causa:** La API `POST /pages` de Notion **no admite** children anidados (tabla → filas). Al incluir la tabla de productos en el mismo `create_page`, Notion devuelve 400.  
**Solución (v26.7.0):** `guardar_notion` ahora crea la página sin children y luego agrega la tabla con `PATCH /blocks/{page_id}/children` (que sí soporta tabla+filas en una sola llamada). Si la tabla falla, el gasto igual queda guardado — solo se pierde el desglose; queda un `logger.warning` con el error real.

### Memoria persistente (`MEM_{uid}`) no carga entre sesiones

**Síntoma:** el bot olvida contexto en cada conversación.
**Causa 1:** La fila `MEM_{uid}` no existe en Historial Bot — `mem_cargar` no encontró nada.
**Verificar:** en Notion → Historial Bot → buscar filas con `Concepto = "MEM_8663298433"` y `UsuarioID = 0`.
**Causa 2:** El JSON en `NotionID` está corrupto o truncado.
**Solución:** si la fila no existe, `mem_guardar` la crea en la próxima acción relevante.

---

## Problemas con Telegram

### Fotos de tickets no se procesan (caen como texto)

**Causa:** `conv_foto` no está registrado ANTES que `conv_gasto` en `main()`.
El orden correcto: conv_prueba → conv_foto → conv_corregir → conv_eliminar → conv_gasto.

### Botón Confirmar/Cancelar de foto queda en "Cargando..." infinito

**Causa:** El bot se reinició (deploy, Render sleeping, crash) DESPUÉS de mostrar el preview. El `ConversationHandler` perdió el estado `FOTO_CONFIRMAR` en memoria. El callback `foto_confirmar` / `foto_cancelar` no tiene ningún handler que lo capture → Telegram muestra el spinner para siempre. `/cancelar` también queda mudo porque era solo fallback del ConversationHandler.

**Solución (v26.8.0):**
- Registrado `CallbackQueryHandler(callback_foto, pattern="^foto_")` como handler global DESPUÉS de `conv_foto`. Cuando el conv está activo, `conv_foto` lo reclama primero; cuando el estado está perdido, el global lo captura y muestra "⚠️ El bot se reinició. Vuelve a enviar la foto."
- Registrado `CommandHandler("cancelar", cancelar)` globalmente. Funciona igual: el conv tiene prioridad si está activo, el global actúa si no.
- `guardar_notion` ahora se llama con `asyncio.to_thread` en `callback_foto` para no bloquear el event loop (dos llamadas síncronas a Notion podían congelar el bot ~16s).

### Botones inline no responden (callback timeout)

Telegram cancela callbacks después de ~60s. Si el bot tardó mucho en responder al mensaje inicial, el botón ya expiró. No hay forma de evitarlo — el usuario debe reenviar el mensaje.

### El bot responde a mensajes duplicados

Webhook recibiendo el mismo update dos veces (Telegram reintenta si no recibe 200 OK a tiempo).
**Solución:** verificar que el endpoint `/webhook` responde 200 rápido. El procesamiento pesado debe ser `asyncio.create_task` o `run_in_executor`.

---

## Problemas de categorización

### El bot siempre pregunta la categoría (nunca aprende)

**Causa 1:** Google Maps API devuelve categoría vacía para ese comercio.
**Causa 2:** El concepto no tiene suficiente similitud (< 80%) con entradas aprendidas.
**Solución:** decirle al bot la categoría una vez → se guarda en BD Aprendizaje con `Usos=1`. La segunda vez con el mismo concepto lo aprende automáticamente.

### El bot categoriza mal un comercio conocido

**Causa:** hay una entrada en BD Aprendizaje con la categoría incorrecta.
**Solución:** registrar el gasto corrigiendo la categoría → el bot actualiza la entrada existente.
Si persiste, ir directamente a Notion → Aprendizaje Bot → buscar el concepto y corregirlo.

### "Restaurantes" se categoriza como Despensa (o viceversa)

Ver `REGLAS_NEGOCIO.md` — "Restaurantes" existe en SC y en PR. El planner debe usar `subcategoria=Restaurantes`. Si el código usa `categoria=Restaurantes`, filtra por el PR (presupuesto) que agrupa todo lo de ese bolsillo, no por la subcategoría específica.

---

## Logs útiles para debugging

```bash
# En Render → Logs, buscar:
"[APScheduler]"          # estado del scheduler
"Plan de consulta"       # queries de consulta NL
"Error"                  # cualquier excepción
"Webhook"                # estado del webhook
"notion_request"         # si se agrega logging de Notion

# Para debugging local:
LOG_LEVEL=DEBUG python bot.py
```

---

## Procedimiento de rollback

Render tiene Auto Deploy — basta con revertir el commit en GitHub:

```bash
git revert HEAD        # crea un commit que deshace el último
git push origin main   # Render lo detecta y despliega automáticamente
```

O si el problema es de varios commits:
```bash
git revert <SHA_BUENO>..HEAD   # revierte el rango
git push origin main
```

No se necesita tocar Render — el Auto Deploy lo maneja.
