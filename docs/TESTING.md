# TESTING.md — Verificación manual post-deploy

> Ejecutar en orden después de cada deploy. Cada test tiene un input exacto y el output esperado.
> Si alguno falla, ver `DEBUGGING.md` antes de investigar el código.

---

## Mensajes durante una caída (v28.14.1)

- [ ] `/diagnostico` responde y muestra 28.14.1.
- [ ] Después de una caída o reinicio, lo que se mandó mientras tanto se contesta y se registra una sola vez.

## Foto del ticket en Notion (v28.14.0)

- [ ] Manda foto de un ticket → Confirmar → abre «Ver en Notion»: abajo de la tabla de productos está la foto en gris con pie «Ticket · N KB» (≈20–40 KB).
- [ ] Haz zoom a la foto en el iPhone: se leen los productos, precios y el total.
- [ ] Cancelar un ticket no sube nada.

## Corregir ticket antes de confirmar (v28.13.2)

- [ ] Manda foto de un ticket y, antes de tocar Confirmar, escribe «solo cambia la categoría a restaurantes» → nuevo preview con «✏️ Cambié: categoría → Restaurantes, presupuesto → Restaurantes»; concepto, monto, fecha y tarjeta iguales. Confirmar guarda el ticket corregido.
- [ ] Lo mismo por voz.
- [ ] Ningún otro gasto recibe una «Propuesta de cambio».

## Reporte en 3 bloques (v28.13.1)

- [ ] `/reporte` → 3 bloques del mismo ancho (Resumen, Categoría, Tarjeta) y 1–2 frases debajo. Nada de «Tarjeta  Monto» ni «Categoría  Monto» repetidos como texto suelto.
- [ ] La frase y el bloque Resumen cuadran: «Semana anterior» muestra el mismo monto que menciona la frase.

## Respuestas con cifras en bloque (v28.13.0)

| Input | Esperado |
|-------|----------|
| «¿en qué se me va el dinero?» | Bloque Categoría · monto · %, total adentro, 1 frase |
| «¿cómo voy este mes?» (con ingreso declarado) | Bloque Ingreso / Gastado / Saldo / Cierre, Ahorro estimado al final |
| «compara este mes con el anterior» | Bloque con los 2 ciclos, «Lo que más cambió» y Diferencia |
| `/resumen`, `/estadisticas`, `/reporte` | Mismo estilo de bloque, sin emojis adentro |

---

## Consultas agrupadas por categoría (v28.12.0)

| Input | Esperado |
|-------|----------|
| «¿cuánto gasté esta semana?» | Un solo bloque: subtítulos «Categoría · $total», gastos debajo, total general. Debajo, 1 frase. Sin «\|» ni negritas |
| «¿cuánto gasté en Oxxo este mes?» | Mismo formato (una sola categoría si todo es de una) |

---

## 0. Verificación de arranque (antes de cualquier test)

En logs de Render confirmar:
- `[APScheduler] Scheduler iniciado. Jobs: reporte_semanal (lun 9am), reporte_mensual (día 25 2pm)`
- Sin tracebacks ni errores de importación

---

## 1. Registro de gastos

### 1a. Texto libre básico
**Input:** `"gasté 150 en starbucks"`
**Esperado:** confirmación con concepto, monto $150, tarjeta BBVA12 o BBVA05 (según día), ciclo correcto, categoría Treat/Diversión.

### 1b. Formato estricto
**Input:** `"Starbucks 150 BBVA05 ayer"`
**Esperado:** misma confirmación, tarjeta BBVA05, fecha = ayer. Debe procesarse SIN llamar a Groq (más rápido).

### 1c. Monto alto (confirmación)
**Input:** `"gasté 6000 en muebles"`
**Esperado:** bot pide confirmación con botones ✅ Confirmar / ❌ Cancelar antes de guardar.

### 1d. Multi-gasto
**Input:** `"súper 350, gasolina 500"`
**Esperado:** "✅ 2 gastos registrados" con ambos conceptos.

### 1e. Gasto con fecha explícita
**Input:** `"farmacia guadalajara 200 el 15 de mayo"`
**Esperado:** Fecha = 15/MAY/26, nombre completo de la farmacia, Subcategoría = Medicina.

### 1f. Gasto de Ezra
**Input:** `"pañales 350"`
**Esperado:** Presupuesto = Ezra, Subcategoría = algo relevante (no Ezra). Si el bot no sabe, pregunta.

---

### 1g. Comandos en lenguaje natural (v28.7.0)
- Voz o texto «corre una prueba» → entra al sandbox; el siguiente mensaje («Oxxo 45») sale como 🧪 sin guardar; «sal del modo prueba» sale.
- «haz un diagnóstico» → mismo reporte que `/diagnostico`.
- «quiero corregir un gasto» → lista de los últimos 5; elegir número abre el panel.
- «borra el último gasto» → pide confirmación con botones; «Sí, eliminar» funciona.
- «gasté 350 en una prueba de laboratorio» → se registra como gasto (no abre el sandbox).

### 1h. Sugerir categoría (v28.8.0)
**Input:** registrar `"Combel 290"` y luego `"es un libro infantil para Ezra, ¿en qué categoría me recomiendas ponerlo?"`
**Esperado:** «💡 … te sugiero» con una subcategoría y presupuesto que existen (p. ej. Libros / Ezra), una línea de por qué y botones ✅ Usar esta · 🔄 Otra · ✖️ Dejarla. «🔄 Otra» da una distinta. «✅ Usar esta» → «✏️ Gasto actualizado» y aviso a la pareja. «✖️ Dejarla» no toca Notion.
**No debe disparar:** `"¿cuánto gasté en la categoría Despensa?"` (es consulta).

### 1i. Editar cualquier gasto platicando (v28.9.0)
**Input 1:** `"cambia la compra del Oxxo del jueves a 200"` (con un Oxxo registrado ese jueves).
**Esperado:** «📝 Propuesta de cambio» con el Oxxo correcto, la línea «Monto: $X → $200» y ✅/❌. ✅ → «✏️ Gasto actualizado» y aviso a la pareja.
**Input 2:** `"quiero corregir el súper de ayer"` → «🔎 Encontré este gasto… ¿Qué le cambio?». Luego `"era con BBVA12"` → propuesta sobre ESE gasto (no el último registrado).
**Input 3:** si hay 2+ Oxxos que coinciden → botones «¿Cuál es?» con fecha · concepto · monto, y «✖️ Ninguno».
**Input 4:** `"cambia el Starbucks del 3 de marzo"` sin ese gasto → «🤔 No encontré…» y pide otra pista; la respuesta («era el 4») se combina con la pregunta.

### 1i-bis. Ver un gasto y responder a un mensaje (v28.9.1)
**Input:** `"¿cuál es el método de pago de Gloria?"` → «🧾 Detalle del gasto» de Limpieza Gloria ($400, EFVO). Antes salía la tabla de todo ENE27 con «Sin gastos que coincidan».
**Input:** deslizar para responder a una tabla de 1 gasto y escribir `"dame los detalles de este gasto"` → «🧾 Detalle del gasto» de ese gasto. Luego `"ponlo en BBVA12"` → propuesta sobre ese mismo gasto.

### 1l. Varias peticiones en un mensaje (v28.11.0)
- «gasté 200 en el Oxxo y dime cuánto llevamos este mes» → registra el Oxxo y LUEGO responde la consulta (ya incluye los 200).
- «cambia el Oxxo del jueves a 200 y borra el Temu» → dos propuestas, cada una con sus botones. Confirmar primero la de abajo y luego la de arriba: cada botón aplica SU cambio.
- «registra 150 de Starbucks y ponle BBVA12» → registra y propone el cambio de tarjeta sobre ese gasto.
- Solo «cambia el Oxxo a 200» (sin nada más) → propuesta de edición, NUNCA un gasto nuevo llamado «Cambia El Oxxo A».

### 1k. Platicar sobre gastos existentes (v28.10.0)
- **Responder a una ficha:** deslizar sobre «🔔 Nuevo gasto de Jordi» (Nane) y escribir «ese fue con BBVA12» → propuesta sobre ESE gasto. ✅ → actualizado.
- **Deshacer:** luego «no, regrésalo como estaba» → propuesta que lo regresa (tarjeta original). ✅ → queda como antes.
- **Lista:** «¿qué gastamos ayer?» → tabla. Luego «el segundo ponlo en Ezra» → propuesta sobre el renglón 2.
- **Borrar cualquiera:** «borra el Temu del 26» → ficha con «🗑️ Sí, eliminar / ❌ No»; sí → archivado.
- **No interceptar:** «¿cuál fue el gasto más caro de octubre?» hace consulta nueva (antes respondía con la lista anterior).
- **Memoria tras reinicio:** platicar varios turnos, hacer redeploy y preguntar «¿y en restaurantes?»: debe seguir el hilo.

### 1j. Aclaraciones y charla (v28.9.0)
**Input:** `"cargué gasolina"` → el bot pregunta «¿De cuánto fue?». Responder `"500 BBVA12"` → registra Gasolina $500 BBVA12 (no el parser estricto con concepto «500»).
**Input:** `"hola"`, `"gracias"`, `"¿qué puedes hacer?"` → respuesta corta y natural, sin cifras inventadas (antes: «🤔 No entendí»).
**`/diagnostico`:** muestra dos renglones de texto: «Texto · gpt-oss-120b» y «Rápido · gpt-oss-20b», ambos 🟢.

---

## 2. Ciclos de pago — verificación de asignación

### 2a. Compra con BBVA12 en día ≥ 12
**Input:** `"Netflix 250 BBVA12"` (hacer en día ≥ 12 del mes)
**Esperado:** Mes = mes siguiente. Ej. si hoy es 26-may → Mes = JUN26.

### 2b. Compra con EFVO
**Input:** `"renta 9300 efvo"`
**Esperado:** Mes = mes actual siempre. Si hoy es 26-may → Mes = MAY26.

### 2c. Compra con HEYB25 en día ≥ 25
**Input:** `"Disney+ 149 heyb25"` (hacer en día ≥ 25)
**Esperado:** Mes = mes+2. Si hoy es 26-may → Mes = JUL26.

---

## 3. Consultas en lenguaje natural (Hub Financiero)

### 3a. Total del mes activo
**Input:** `"¿cuánto he gastado este mes?"`
**Esperado:** total en pesos, lista de categorías con montos, período correcto.

### 3a-bis. Listado como tabla (v28.6.0)
**Input:** `"¿cómo vamos en los gastos de ENE27?"`
**Esperado:** título `🧾 ENE27 · N gastos`, tabla monoespaciada con fecha · concepto · monto alineados, ningún renglón partido en el iPhone, TODOS los gastos (hasta 20; si hay más, «… y N más») y renglón de Total. Debajo, 1–2 frases del bot. Lo mismo en `/top` y `/buscar uber`.

### 3b. Filtro por subcategoría
**Input:** `"¿cuánto he gastado en abarrotes este mes?"`
**Esperado:** total SOLO de gastos con Subcategoría=Abarrotes, no el total de Despensa.

### 3c. Filtro por tarjeta
**Input:** `"¿cuánto he gastado con BBVA12 este mes?"`
**Esperado:** total solo de gastos donde Tarjeta=BBVA12.

### 3d. Filtro por ciclo específico
**Input:** `"dame los gastos de abarrotes de MAY26"` (ciclo ya cerrado)
**Esperado:** lista real de gastos de Abarrotes en Mes=MAY26. Si no hay, decirlo sin inventar.

### 3e. Anti-alucinación (crítico)
**Input:** preguntar por un ciclo sin gastos, ej. `"gastos de FEB25"` si no hay datos ahí.
**Esperado:** "No encontré gastos para FEB25" o similar. **NUNCA** debe mencionar datos de otros meses ni inventar cifras.

### 3f. Consulta histórica
**Input:** `"¿cuánto llevo pagado en total de gasolina?"`
**Esperado:** aviso "🔍 Buscando en toda la historia…" y luego total histórico.

### 3g. Plan carryover
**Input (2 mensajes seguidos):**
1. `"¿cuánto gasté en abarrotes este mes?"`
2. `"¿y el mes pasado?"`
**Esperado:** el segundo mensaje debe recordar el filtro `subcategoria=Abarrotes` sin que se lo repitas.

### 3h. MSI tracker
**Input:** `"¿qué MSIs tengo activos?"`
**Esperado:** lista de MSIs con pagos restantes y compromiso mensual total.

### 3i. Posición financiera
**Setup:** primero declarar `"este mes esperamos ganar $50,000"`
**Input:** `"¿cómo voy este mes?"`
**Esperado:** % gastado, saldo libre, proyección.

---

## 4. Edición y corrección

### 4a. Edición contextual inmediata
**Input (2 mensajes seguidos):**
1. `"Starbucks 150"` (registra el gasto)
2. `"cámbialo a 180"`
**Esperado:** el gasto anterior se actualiza a $180 en Notion.

### 4b. `/corregir`
**Input:** `/corregir`
**Esperado:** lista de los últimos 5 gastos (de ambos usuarios). Al elegir un número, aparece el panel inline con los 6 campos editables.

### 4c. `/eliminar`
**Input:** `/eliminar`
**Esperado:** pide confirmación. Al confirmar, el último gasto queda `Archivado=True` en Notion (NO se borra).

---

## 5. Comandos

### 5a. `/resumen`
**Input:** `/resumen`
**Esperado:** tabla por categoría del mes activo + proyección de cierre + narrativa de Groq.

### 5b. `/top`
**Input:** `/top`
**Esperado:** top 5 gastos más caros del mes.

### 5c. `/buscar`
**Input:** `/buscar starbucks`
**Esperado:** lista de gastos con "starbucks" en el concepto, últimos 12, con suma total.

### 5d. `/reporte`
**Input:** `/reporte`
**Esperado:** reporte semanal enviado a ambos usuarios (Jordi y Nane).

---

## 6. Memoria persistente

### 6a. Referencia contextual
**Input (2 mensajes seguidos):**
1. `"¿cuánto gasté en gasolina este mes?"` (el bot devuelve una lista)
2. `"dame el link del más caro"`
**Esperado:** el bot devuelve el deep link de Notion del gasto de gasolina más caro de la lista anterior.

### 6b. Sobrevive reinicio
1. Registrar un gasto
2. Esperar que Render haga un reinicio natural (o forzarlo con Manual Deploy)
3. Preguntar `"dame el link del último gasto"`
**Esperado:** el bot recuerda el gasto incluso después del reinicio (lo carga de Historial Bot).

---

## 7. Alertas inteligentes

### 7a. Gasto hormiga
**Setup:** registrar 3+ gastos < $150 en Treat o Abarrotes en los últimos 7 días.
**Esperado:** al registrar el cuarto, aparece alerta "☕ Llevas N gastos en X esta semana ($total)".

### 7b. Anomalía de monto
**Setup:** haber registrado el mismo concepto varias veces con montos similares.
**Input:** registrar el mismo concepto con monto 3x mayor al usual.
**Esperado:** alerta "⚠️ X por $Y parece inusual…" después de la confirmación normal.

---

## Criterios de aprobación

| Test | Crítico | Notas |
|------|---------|-------|
| 1a, 1b | ✅ Crítico | Base del bot |
| 1c | ✅ Crítico | Evita guardar montos erróneos |
| 3b | ✅ Crítico | Bug más frecuente (subcategoría vs categoría) |
| 3e | ✅ Crítico | Anti-alucinación |
| 3g | ✅ Crítico | Plan carryover |
| 4a, 4b | ✅ Crítico | Edición |
| 6a | ✅ Crítico | Memoria |
| Resto | ⚪ Importante | Verificar cuando sea posible |
