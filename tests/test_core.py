# Tests de las funciones puras de bot.py — reglas de negocio críticas.
# Correr: .venv/bin/pytest tests/ -v
# No tocan red: solo funciones de parseo, ciclos de tarjeta y categorización por reglas.
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot


# ── Ciclos de tarjeta (docs/REGLAS_NEGOCIO.md) ────────────────────────────────

class TestCalcularTarjeta:
    def test_explicita_gana(self):
        assert bot.calcular_tarjeta(datetime.date(2026, 5, 20), "efvo") == "EFVO"

    def test_auto_sin_tarjeta_por_dia_de_corte(self):
        # Tarjeta por defecto = la que acaba de cortar (Jordi, 25-nov-2026):
        # 5–11 BBVA05 · 12–24 BBVA12 · 25 al 4 HEYB25.
        esperado = {1: "HEYB25", 4: "HEYB25", 5: "BBVA05", 11: "BBVA05",
                    12: "BBVA12", 24: "BBVA12", 25: "HEYB25", 31: "HEYB25"}
        for dia, tarjeta in esperado.items():
            assert bot.calcular_tarjeta(datetime.date(2026, 5, dia)) == tarjeta, dia

    def test_auto_mes_de_pago(self):
        # El Mes sale del corte de la tarjeta elegida.
        d = datetime.date
        assert bot.calcular_mes(d(2026, 11, 3), bot.calcular_tarjeta(d(2026, 11, 3))) == "DIC26"   # HEYB25
        assert bot.calcular_mes(d(2026, 11, 7), bot.calcular_tarjeta(d(2026, 11, 7))) == "DIC26"   # BBVA05
        assert bot.calcular_mes(d(2026, 11, 15), bot.calcular_tarjeta(d(2026, 11, 15))) == "DIC26" # BBVA12
        assert bot.calcular_mes(d(2026, 11, 25), bot.calcular_tarjeta(d(2026, 11, 25))) == "ENE27" # HEYB25


class TestMesActivo:
    """Ciclo activo = ciclo de HEYB25 para hoy: día ≥ 25 → mes+2; antes → mes+1."""

    def _con_hoy(self, monkeypatch, fecha):
        class _DT(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.datetime(fecha.year, fecha.month, fecha.day, 12, 0, tzinfo=tz)
        monkeypatch.setattr(bot.datetime, "datetime", _DT)

    def test_dia_25_salta_dos_meses(self, monkeypatch):
        self._con_hoy(monkeypatch, datetime.date(2026, 11, 25))
        assert bot.mes_activo_str() == "ENE27"

    def test_antes_del_25_es_mes_siguiente(self, monkeypatch):
        self._con_hoy(monkeypatch, datetime.date(2026, 11, 24))
        assert bot.mes_activo_str() == "DIC26"
        self._con_hoy(monkeypatch, datetime.date(2026, 11, 3))
        assert bot.mes_activo_str() == "DIC26"

    def test_dias_en_ciclo_ancla_dia_25(self, monkeypatch):
        self._con_hoy(monkeypatch, datetime.date(2026, 11, 25))
        assert bot._dias_en_ciclo() == 1
        self._con_hoy(monkeypatch, datetime.date(2026, 12, 1))
        assert bot._dias_en_ciclo() == 7  # 25–30 nov (6 días) + 1 dic


class TestCalcularMes:
    def test_bbva05_corte_dia_5(self):
        assert bot.calcular_mes(datetime.date(2026, 5, 4), "BBVA05") == "MAY26"
        assert bot.calcular_mes(datetime.date(2026, 5, 5), "BBVA05") == "JUN26"

    def test_bbva12_corte_dia_12(self):
        assert bot.calcular_mes(datetime.date(2026, 5, 11), "BBVA12") == "MAY26"
        assert bot.calcular_mes(datetime.date(2026, 5, 12), "BBVA12") == "JUN26"

    def test_bmex04_corte_dia_4(self):
        assert bot.calcular_mes(datetime.date(2026, 5, 3), "BMEX04") == "MAY26"
        assert bot.calcular_mes(datetime.date(2026, 5, 4), "BMEX04") == "JUN26"

    def test_heyb25_siempre_al_menos_mes_siguiente(self):
        assert bot.calcular_mes(datetime.date(2026, 5, 24), "HEYB25") == "JUN26"
        assert bot.calcular_mes(datetime.date(2026, 5, 25), "HEYB25") == "JUL26"

    def test_efvo_mes_actual(self):
        assert bot.calcular_mes(datetime.date(2026, 5, 28), "EFVO") == "MAY26"

    def test_cruce_de_anio(self):
        assert bot.calcular_mes(datetime.date(2026, 12, 15), "BBVA12") == "ENE27"
        assert bot.calcular_mes(datetime.date(2026, 12, 26), "HEYB25") == "FEB27"


class TestMesAnterior:
    def test_normal(self):
        assert bot._mes_anterior("JUN26") == "MAY26"

    def test_cruce_de_anio(self):
        assert bot._mes_anterior("ENE26") == "DIC25"


# ── Parseo de mensajes ────────────────────────────────────────────────────────

class TestParsearFecha:
    def test_ayer(self):
        hoy = datetime.datetime.now(datetime.timezone.utc).astimezone().date()
        f, resto = bot.parsear_fecha(["starbucks", "ayer", "150"])
        assert resto == ["starbucks", "150"]
        # ayer en MX puede diferir ±1 día del local; solo validar cercanía
        assert abs((hoy - f).days) <= 2

    def test_sin_fecha_devuelve_hoy_y_tokens_intactos(self):
        f, resto = bot.parsear_fecha(["oxxo", "45"])
        assert resto == ["oxxo", "45"]
        assert isinstance(f, datetime.date)


class TestParsearMensaje:
    def test_formato_estricto(self):
        g = bot.parsear_mensaje("Starbucks 150")
        assert g["concepto"] == "Starbucks"
        assert g["monto"] == 150.0
        assert g["subcategoria"] == "Treat"       # regla: starbucks
        assert g["presupuesto"] == "Diversión"
        assert g["seguro"] is True

    def test_con_tarjeta_explicita(self):
        g = bot.parsear_mensaje("Oxxo 45 BBVA05")
        assert g["tarjeta"] == "BBVA05"
        assert g["subcategoria"] == "Abarrotes"   # regla: oxxo
        assert g["presupuesto"] == "Despensa"

    def test_sin_monto_lanza_valueerror(self):
        try:
            bot.parsear_mensaje("Starbucks")
            assert False, "debió lanzar ValueError"
        except ValueError:
            pass


class TestPareceGastoEstricto:
    def test_gasto_corto_con_numero(self):
        assert bot._parece_gasto_estricto("Oxxo 45") is True

    def test_pregunta_no_es_estricto(self):
        assert bot._parece_gasto_estricto("¿cuánto gasté este mes en abarrotes y restaurantes?") is False


# ── Categorización por reglas (sin red) ───────────────────────────────────────

class TestInferirCategoria:
    def test_regla_starbucks(self):
        assert bot.inferir_categoria("Starbucks Centro") == ("Treat", "Diversión", True)

    def test_regla_gasolina(self):
        assert bot.inferir_categoria("Pemex") == ("Gasolina", "Automovil", True)

    def test_regla_walmart(self):
        assert bot.inferir_categoria("Walmart") == ("Super", "Despensa", True)


class TestGrupoKey:
    def test_match_exacto_con_emoji(self):
        assert bot.grupo_key("🛒 Despensa") == "🛒 Despensa"

    def test_match_sin_emoji(self):
        assert bot.grupo_key("Despensa") == "🛒 Despensa"

    def test_sin_match_devuelve_texto(self):
        assert bot.grupo_key("Agua mineral 70") == "Agua mineral 70"
        assert bot.grupo_key("Agua mineral 70") not in bot.GRUPOS_CAT


# ── Lectura de tarjeta en props Notion (fix v27.1.0) ─────────────────────────

class TestLeerTarjeta:
    def test_prioridad_pago_select(self):
        props = {
            "Pago": {"select": {"name": "BBVA12"}},
            "Estado de Cuenta": {"rich_text": [{"plain_text": "HEYB25"}]},
        }
        assert bot._leer_tarjeta(props) == "BBVA12"

    def test_fallback_estado_de_cuenta(self):
        props = {"Pago": {"select": None},
                 "Estado de Cuenta": {"rich_text": [{"plain_text": "HEYB25"}]}}
        assert bot._leer_tarjeta(props) == "HEYB25"

    def test_fallback_tarjeta_legacy(self):
        props = {"Tarjeta": {"rich_text": [{"plain_text": "EFVO"}]}}
        assert bot._leer_tarjeta(props) == "EFVO"

    def test_vacio(self):
        assert bot._leer_tarjeta({}) == ""


# ── Edición local (base del flujo /corregir y edición contextual) ────────────

class TestEditarGastoLocal:
    BASE = {"concepto": "Oxxo", "monto": 45.0, "fecha": "2026-05-20",
            "tarjeta": "BBVA12", "mes": "JUN26",
            "subcategoria": "Abarrotes", "presupuesto": "Despensa"}

    def test_cambio_monto(self):
        g = bot._editar_gasto_local(self.BASE, {"monto": 95})
        assert g["monto"] == 95.0
        assert g["mes"] == "JUN26"  # sin recálculo

    def test_cambio_tarjeta_recalcula_mes(self):
        g = bot._editar_gasto_local(self.BASE, {"tarjeta": "EFVO"})
        assert g["tarjeta"] == "EFVO"
        assert g["mes"] == "MAY26"  # EFVO = mes calendario

    def test_subcategoria_deriva_presupuesto(self):
        g = bot._editar_gasto_local(self.BASE, {"subcategoria": "Gasolina"})
        assert g["subcategoria"] == "Gasolina"
        assert g["presupuesto"] == "Automovil"  # derivado de SUBCAT_PRESUPUESTO

    def test_no_muta_base(self):
        base = dict(self.BASE)
        bot._editar_gasto_local(base, {"monto": 999})
        assert base["monto"] == 45.0


class TestConstruirPropsEdicion:
    BASE = TestEditarGastoLocal.BASE

    def test_solo_cambios_en_props(self):
        g = dict(self.BASE); g["monto"] = 95.0
        props = bot._construir_props_edicion(self.BASE, g)
        assert set(props) == {"Monto"}
        assert props["Monto"] == {"number": 95.0}

    def test_sin_cambios_props_vacio(self):
        assert bot._construir_props_edicion(self.BASE, dict(self.BASE)) == {}


# ── Formato ──────────────────────────────────────────────────────────────────

class TestFechaCompacta:
    def test_formato(self):
        assert bot._fecha_compacta("2026-05-18") == "18/MAY/26"

    def test_vacia(self):
        assert bot._fecha_compacta("") == ""


# ── Nombres ambiguos SC∩PR (bug "Ezra": v28.1.0) ─────────────────────────────

class TestNombresAmbiguos:
    def test_ezra_y_restaurantes_son_ambiguos(self):
        assert "Ezra" in bot.NOMBRES_AMBIGUOS
        assert "Restaurantes" in bot.NOMBRES_AMBIGUOS

    def test_se_calcula_de_la_interseccion_real(self):
        assert bot.NOMBRES_AMBIGUOS == sorted(set(bot.SC) & set(bot.PR))

    def test_los_ambiguos_tienen_ids_distintos(self):
        # Si los IDs coincidieran no habría riesgo; el bug existe porque difieren.
        for nombre in bot.NOMBRES_AMBIGUOS:
            assert bot.SC[nombre] != bot.PR[nombre], f"{nombre} ya no es ambiguo"

    def test_el_prompt_los_lista(self):
        import inspect
        src = inspect.getsource(bot.responder_consulta_groq)
        assert "NOMBRES_AMBIGUOS" in src


# ── Descripción del plan (transparencia v28.1.0) ─────────────────────────────

class TestDescribirPlan:
    def test_modo_legible_sin_guion_bajo(self):
        assert bot._describir_plan({"modo": "promedio_mensual"}) == "promedio mensual"

    def test_incluye_subcategoria_y_meses(self):
        d = bot._describir_plan({"modo": "promedio_mensual", "subcategoria": "Ezra",
                                 "meses": ["AGO26"]})
        assert "promedio mensual" in d and "Ezra" in d and "AGO26" in d

    def test_historico_gana_sobre_meses(self):
        d = bot._describir_plan({"modo": "detalle", "historico": True, "meses": ["AGO26"]})
        assert "toda la historia" in d and "AGO26" not in d

    def test_plan_vacio_no_revienta(self):
        assert bot._describir_plan({}) == "detalle"


# ── Modelos de Groq (v28.2.0) ────────────────────────────────────────────────
# Groq retiró llama-3.3-70b-versatile y llama-4-scout en agosto/2026: el bot quedó
# inutilizable porque toda clasificación devolvía 404 y caía al parser clásico.

class TestModelosGroq:
    MUERTOS = ("llama-3.3-70b-versatile", "meta-llama/llama-4-scout-17b-16e-instruct",
               "llama3-70b-8192", "mixtral-8x7b-32768")

    def test_no_se_usan_modelos_retirados(self):
        """Busca solo en literales de código — las menciones en comentarios y
        docstrings son documentación histórica y deben poder quedarse."""
        import ast
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for ruta in ("bot.py", "config.py"):
            tree = ast.parse(open(os.path.join(raiz, ruta)).read())
            docstrings = set()
            for nodo in ast.walk(tree):
                if isinstance(nodo, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    doc = ast.get_docstring(nodo, clean=False)
                    if doc:
                        docstrings.add(doc)
            for nodo in ast.walk(tree):
                if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) \
                        and nodo.value not in docstrings:
                    for muerto in self.MUERTOS:
                        assert muerto not in nodo.value, \
                            f"{ruta}:{nodo.lineno} usa el modelo retirado {muerto}"

    def test_modelos_vienen_de_config_no_hardcodeados(self):
        import inspect
        for fn, const in ((bot._modelos_para, "GROQ_MODELO_TEXTO"),
                          (bot._modelos_para, "GROQ_MODELO_RAPIDO"),
                          (bot.groq_vision,    "GROQ_MODELO_VISION"),
                          (bot.groq_transcribir, "GROQ_MODELO_AUDIO")):
            src = inspect.getsource(fn)
            assert const in src, f"{fn.__name__} debe usar {const}, no un literal"

    def test_min_tokens_protege_el_razonamiento(self):
        # Con presupuesto corto los modelos de razonamiento devuelven "" en vez de texto.
        assert bot.GROQ_MIN_TOKENS >= 500

    def test_efforts_distintos_por_familia(self):
        # gpt-oss acepta low/medium/high; qwen solo none/default. Mandar el valor
        # equivocado da HTTP 400, por eso son constantes separadas.
        assert bot.GROQ_REASONING_EFFORT != bot.GROQ_VISION_EFFORT


class TestExtraerJsonRazonamiento:
    def test_quita_bloque_think(self):
        crudo = '<think>El usuario {quiere} X</think>\n{"tipo":"consulta"}'
        assert bot._extraer_json(crudo) == {"tipo": "consulta"}

    def test_think_truncado_no_revienta(self):
        assert bot._extraer_json("<think>sin cerrar…") is None

    def test_sigue_soportando_fences(self):
        assert bot._extraer_json('```json\n{"a":1}\n```') == {"a": 1}

    def test_json_pelado(self):
        assert bot._extraer_json('{"a":1}') == {"a": 1}


# ── Orden cronológico de ciclos (v28.2.1) ────────────────────────────────────
# Los códigos MES+AA no se pueden ordenar como texto: alfabéticamente
# "ABR22" < "AGO22" < "DIC25" < "ENE26", que no es el orden real.

class TestCicloOrden:
    def test_ordena_por_fecha_no_alfabeticamente(self):
        meses = ["AGO26", "ABR22", "DIC25", "ENE26", "ABR26"]
        assert sorted(meses, key=bot._ciclo_orden) == ["ABR22", "DIC25", "ENE26", "ABR26", "AGO26"]

    def test_abril_antes_que_agosto_del_mismo_anio(self):
        assert bot._ciclo_orden("ABR26") < bot._ciclo_orden("AGO26")

    def test_cruce_de_anio(self):
        assert bot._ciclo_orden("DIC25") < bot._ciclo_orden("ENE26")

    def test_codigo_invalido_no_revienta(self):
        assert bot._ciclo_orden("XXX") == (0, 0)
        assert bot._ciclo_orden("") == (0, 0)


# ── Cache de meses de Balance (v28.3.2) ───────────────────────────────────────

class TestCacheMeses:
    """Balance tiene 51+ filas: el cache debe leerlas todas (paginado), no solo 50."""

    def _paginas(self, n):
        return [{"id": f"id-{i}", "properties": {"Mes": {"type": "title",
                 "title": [{"plain_text": f"M{i:02d}", "text": {"content": f"M{i:02d}"}}]}}}
                for i in range(n)]

    def test_encuentra_mes_mas_alla_de_50(self, monkeypatch):
        import notion_api
        monkeypatch.setattr(notion_api, "NOTION_BALANCE_ID", "bal")
        monkeypatch.setattr(notion_api, "_meses_cache", {})
        monkeypatch.setattr(notion_api, "query_notion_db", lambda db, f=None: self._paginas(60))
        assert notion_api.buscar_mes_id("M55") == "id-55"

    def test_mes_inexistente_devuelve_none(self, monkeypatch):
        import notion_api
        monkeypatch.setattr(notion_api, "NOTION_BALANCE_ID", "bal")
        monkeypatch.setattr(notion_api, "_meses_cache", {})
        monkeypatch.setattr(notion_api, "query_notion_db", lambda db, f=None: self._paginas(3))
        assert notion_api.buscar_mes_id("ENE27") is None


# ── Presupuestos existentes en Notion (v28.4.1) ──────────────────────────────

class TestPresupuestosValidos:
    """Todo presupuesto al que el bot manda un gasto debe existir en PR (BD Presupuestos).
    Antes, Generosidad/Iglesia/Departamento apuntaban fuera de la BD y esos gastos no sumaban."""

    def test_subcat_presupuesto_existe(self):
        faltan = {s: p for s, p in bot.SUBCAT_PRESUPUESTO.items() if p not in bot.PR}
        assert not faltan, faltan

    def test_reglas_concepto_presupuesto_existe(self):
        faltan = [(sc, p) for _, sc, p in bot.REGLAS_CONCEPTO if p not in bot.PR]
        assert not faltan, faltan

    def test_decisiones_jordi(self):
        sp = bot.SUBCAT_PRESUPUESTO
        assert sp["Diezmo"] == sp["Ofrenda"] == "Diezmo"
        assert sp["Regalos"] == sp["Muebles"] == sp["Decoracion"] == "Personal"
        assert sp["Mercado"] == sp["Comida"] == "Despensa"
        assert bot.PR["Impuestos"].endswith("ad31170d")


# ── Desglose de ticket desplegable (v28.5.0) ─────────────────────────────────

class TestDesgloseTicket:
    G = {"concepto": "Super <Rancherita> & Buga*", "monto": 215.5, "fecha": "2026-11-25",
         "tarjeta": "HEYB25", "mes": "ENE27", "subcategoria": "Abarrotes", "presupuesto": "Despensa"}
    P = [{"nombre": "HUEVO", "precio": 45.88}, {"nombre": "TORTILLA", "precio": 26.04},
         {"nombre": "CILANTRO", "precio": None}, {"nombre": "", "precio": 3}]

    def test_sin_productos_no_hay_desglose(self):
        assert bot._desglose_html([]) == ""
        assert "blockquote" not in bot.msg_gasto_html(self.G)

    def test_cita_desplegable_con_todos(self):
        d = bot._desglose_html(self.P)
        assert "<blockquote expandable>" in d and d.endswith("</blockquote>")
        assert "• HUEVO — $45.88" in d and "• CILANTRO" in d
        assert "(4 artículos)" in d

    def test_escapa_html_y_link(self):
        m = bot.msg_gasto_html(self.G, notion_id="abc-123", productos=self.P)
        assert "Super &lt;Rancherita&gt; &amp; Buga*" in m
        assert '<a href="https://www.notion.so/abc123">🔗 Ver en Notion</a>' in m

    def test_limite(self):
        muchos = [{"nombre": f"P{i}", "precio": 1.0} for i in range(70)]
        d = bot._desglose_html(muchos, limite=60)
        assert "… y 10 más" in d and "• P59" in d and "• P60 " not in d


# ── Comandos en lenguaje natural (v28.7.0) ────────────────────────────────────

class TestComandoNL:
    @staticmethod
    def _det(t):
        return bot.detectar_comando_nl(t)

    def test_frases_que_son_comando(self):
        casos = {
            "Corre una prueba": ("prueba", []),
            "oye bot, corre una prueba porfa": ("prueba", []),
            "quiero hacer una prueba": ("prueba", []),
            "modo prueba": ("prueba", []),
            "haz un diagnóstico": ("diagnostico", []),
            "dame el resumen": ("resumen", []),
            "resumen de JUN26": ("resumen", ["JUN26"]),
            "el top de MAY26": ("top", ["MAY26"]),
            "manda el reporte mensual": ("reporte", ["mensual"]),
            "estadísticas": ("estadisticas", []),
            "quiero corregir un gasto": ("corregir", []),
            "borra el último gasto": ("eliminar", []),
            "busca los gastos de uber": ("buscar", ["uber"]),
            "¿qué puedes hacer?": ("ayuda", []),
            "cancela": ("cancelar", []),
        }
        for frase, esperado in casos.items():
            assert self._det(frase) == esperado, frase

    def test_gastos_y_preguntas_no_son_comando(self):
        for frase in ["Starbucks 150", "gasté 350 en una prueba de covid",
                      "pagué la prueba de laboratorio", "super 350, gasolina 500",
                      "elimina el gasto de uber", "borra los gastos chicos de uber",
                      "corrige el monto a 400", "cámbialo a restaurantes",
                      "¿cuánto gasté en uber?", "Hola", ""]:
            assert self._det(frase) is None, frase

    def test_salir_del_sandbox(self):
        assert bot.es_salida_prueba_nl("sal del modo prueba")
        assert bot.es_salida_prueba_nl("Cancela.")
        assert not bot.es_salida_prueba_nl("Oxxo 45")
        assert not bot.es_salida_prueba_nl("cámbialo a 400")

    def test_prueba_en_palabras_deja_al_usuario_en_el_sandbox(self):
        # Llega por conv_gasto, pero el siguiente mensaje debe caer en conv_prueba.
        import asyncio
        from types import SimpleNamespace
        from telegram.ext import ConversationHandler, CommandHandler

        class Msg:
            def __init__(self): self.enviados = []
            async def reply_text(self, txt, **kw): self.enviados.append(txt)

        uid = next(iter(bot.USUARIOS_AUTORIZADOS))
        msg = Msg()
        update = SimpleNamespace(effective_user=SimpleNamespace(id=uid),
                                 effective_chat=SimpleNamespace(id=uid),
                                 message=msg, effective_message=msg)
        context = SimpleNamespace(user_data={}, args=None)
        conv = ConversationHandler(entry_points=[CommandHandler("prueba", bot.cmd_prueba)],
                                   states={bot.PRUEBA_GASTO: []}, fallbacks=[])
        viejo, bot._conv_prueba = bot._conv_prueba, conv
        viejo_hist, bot.agregar_historial = bot.agregar_historial, lambda *a, **k: None
        try:
            r = asyncio.run(bot.ejecutar_comando_nl(update, context, "prueba", []))
        finally:
            bot._conv_prueba, bot.agregar_historial = viejo, viejo_hist
        assert r == ConversationHandler.END
        assert "Sandbox activado" in msg.enviados[0]
        assert conv._conversations[(uid, uid)] == bot.PRUEBA_GASTO


# ── Tablas de gastos (listados alineados para Telegram) ───────────────────────

class TestTablaGastos:
    ITEMS = [("Temu", 450.69, "2026-11-26"),
             ("Soriana Bugambilias", 429.51, "2026-11-25"),
             ("MERPAGO*ABARROTESBAR", 163, "2026-11-27"),
             ("Super Rancherita Buga", 77, "2026-11-27")]

    def test_renglones_caben_en_iphone(self):
        t = bot._tabla_gastos(self.ITEMS, total=2131.49, n_total=12)
        for linea in t.splitlines():
            assert len(linea) <= bot.TABLA_ANCHO, linea

    def test_columnas_alineadas(self):
        filas = bot._tabla_gastos(self.ITEMS, encabezado=False).splitlines()
        assert len({len(f) for f in filas}) == 1          # mismo ancho → montos alineados
        assert filas[0].startswith("26/NOV Temu")
        assert filas[0].endswith("$451")

    def test_total_y_faltantes(self):
        t = bot._tabla_gastos(self.ITEMS, total=2131.49, n_total=12)
        assert "… y 8 más" in t
        assert t.splitlines()[-1].startswith("Total") and t.endswith("$2,131")

    def test_varios_anios_muestra_anio(self):
        t = bot._tabla_gastos([("A", 1, "2025-12-31"), ("B", 2, "2026-01-01")], encabezado=False)
        assert t.startswith("31/12/25")

    def test_encabezado_deja_libre_la_esquina(self):
        # Telegram pinta el icono «</>» arriba a la derecha del bloque: el primer
        # renglón no debe llevar nada en esa zona.
        primera = bot._tabla_gastos(self.ITEMS).splitlines()[0]
        assert primera.startswith("Fecha") and len(primera) <= bot.TABLA_ANCHO - 12

    def test_html_escapa(self):
        h = bot._tabla_html([("A&B <x>", 10, "2026-11-01")])
        assert h.startswith("<pre>") and "A&amp;B &lt;x&gt;" in h

    def test_vacia(self):
        assert bot._tabla_gastos([]) == "" and bot._tabla_html([]) == ""


# ── Sugerir categoría (v28.8.0) ───────────────────────────────────────────────

class TestSugerenciaCategoria:
    def test_detecta_pedido(self):
        for t in ["Es un libro infantil, ¿en qué categoría me recomiendas ponerlo?",
                  "¿en qué categoría va?",
                  "fue un regalo para Ezra, sugiéreme una categoría",
                  "¿cómo lo clasifico?"]:
            assert bot.pide_sugerencia_categoria(t), t

    def test_no_confunde_consultas(self):
        for t in ["¿cuánto gasté en la categoría Despensa?",
                  "¿qué categoría llevamos más alta?",
                  "Starbucks 150",
                  "ponlo en restaurantes"]:
            assert not bot.pide_sugerencia_categoria(t), t

    def test_respuestas(self):
        assert bot.respuesta_sugerencia("Sí, ponla") == ("si", "")
        assert bot.respuesta_sugerencia("va") == ("si", "")
        assert bot.respuesta_sugerencia("dame otra") == ("otra", "")
        assert bot.respuesta_sugerencia("otra, algo de Ezra") == ("otra", "algo de ezra")
        assert bot.respuesta_sugerencia("déjala así") == ("no", "")
        assert bot.respuesta_sugerencia("gasolina 500") is None

    def test_valida_catalogo(self, monkeypatch):
        base = {"concepto": "Combel*", "monto": 290, "subcategoria": "Abarrotes", "presupuesto": "Despensa"}
        monkeypatch.setattr(bot, "GROQ_API_KEY", "x")
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k:
            '{"subcategoria": "libros", "presupuesto": "ezra", "razon": "Es un libro para Ezra."}')
        assert bot.sugerir_categoria_groq(base, "libro infantil") == {
            "subcategoria": "Libros", "presupuesto": "Ezra", "razon": "Es un libro para Ezra."}
        # Ya rechazada → no se repite
        assert bot.sugerir_categoria_groq(base, "x", [{"subcategoria": "Libros", "presupuesto": "Ezra"}]) is None
        # Categoría inventada → None
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k:
            '{"subcategoria": "Juguetería", "presupuesto": "Ezra", "razon": "x"}')
        assert bot.sugerir_categoria_groq(base, "x") is None
        # Sin presupuesto válido → el de la subcategoría
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k:
            '{"subcategoria": "Cursos", "presupuesto": "nada", "razon": "x"}')
        assert bot.sugerir_categoria_groq(base, "x")["presupuesto"] == "Educación"


# ── v28.9.0: escalones de modelo y conversación ───────────────────────────────
class _Err429(Exception):
    status_code = 429
    class response:
        headers = {"retry-after": "30"}


class TestEscalonesGroq:
    def _setup(self, monkeypatch, comportamiento):
        llamadas = []
        def fake_chat(modelo, mensajes, max_tokens, effort):
            llamadas.append(modelo)
            r = comportamiento.get(modelo, "ok")
            if isinstance(r, Exception):
                raise r
            return r
        monkeypatch.setattr(bot, "get_groq", lambda: object())
        monkeypatch.setattr(bot, "_groq_chat", fake_chat)
        monkeypatch.setattr(bot, "_groq_pausa", {})
        return llamadas

    def test_orden_por_nivel(self):
        assert bot._modelos_para("rapido")[0] == bot.GROQ_MODELO_RAPIDO
        assert bot._modelos_para("texto")[0] == bot.GROQ_MODELO_TEXTO

    def test_sin_duplicados_si_son_el_mismo(self, monkeypatch):
        monkeypatch.setattr(bot, "GROQ_MODELO_RAPIDO", bot.GROQ_MODELO_TEXTO)
        assert bot._modelos_para("rapido") == [bot.GROQ_MODELO_TEXTO]

    def test_429_pasa_al_otro_y_pausa(self, monkeypatch):
        llamadas = self._setup(monkeypatch, {bot.GROQ_MODELO_TEXTO: _Err429("429 rate_limit")})
        assert bot.groq_completar("hola") == "ok"
        assert llamadas == [bot.GROQ_MODELO_TEXTO, bot.GROQ_MODELO_RAPIDO]
        assert bot.groq_modelo_en_pausa(bot.GROQ_MODELO_TEXTO)
        llamadas.clear()
        bot.groq_completar("otra vez")
        assert llamadas == [bot.GROQ_MODELO_RAPIDO]      # el pausado ni se intenta

    def test_respuesta_vacia_prueba_el_otro(self, monkeypatch):
        llamadas = self._setup(monkeypatch, {bot.GROQ_MODELO_RAPIDO: None})
        assert bot.groq_completar("x", nivel="rapido") == "ok"
        assert llamadas == [bot.GROQ_MODELO_RAPIDO, bot.GROQ_MODELO_TEXTO]

    def test_si_fallan_todos_devuelve_none(self, monkeypatch):
        self._setup(monkeypatch, {bot.GROQ_MODELO_TEXTO: RuntimeError("404 model"),
                                  bot.GROQ_MODELO_RAPIDO: _Err429("429")})
        assert bot.groq_completar("x") is None

    def test_retry_after_acotado(self):
        assert bot._segundos_retry(_Err429()) == 30
        assert bot._segundos_retry(RuntimeError("sin headers")) == bot.GROQ_PAUSA_DEFAULT


class TestEditarGastoNL:
    G = [
        {"notion_id": "a", "concepto": "Oxxo", "monto": 45, "fecha": "2026-11-26", "tarjeta": "HEYB25"},
        {"notion_id": "b", "concepto": "OXXO Bugambilias", "monto": 120, "fecha": "2026-11-28", "tarjeta": "BBVA12"},
        {"notion_id": "c", "concepto": "Costco*", "monto": 2300, "fecha": "2026-11-15", "tarjeta": "BBVA12"},
        {"notion_id": "d", "concepto": "Gasolina Pemex", "monto": 500, "fecha": "2026-11-27", "tarjeta": "EFVO"},
    ]

    def test_payload_limpia_nulos_y_tarjeta(self):
        p = bot._payload_editar_gasto({"buscar": {"comercio": "Oxxo", "fecha": "2026-11-26", "monto": "null",
                                                  "tarjeta": "xx"},
                                       "cambios": {"monto": 200, "tarjeta": "bbva12", "concepto": None}})
        assert p == {"buscar": {"comercio": "Oxxo", "fecha": "2026-11-26"},
                     "cambios": {"monto": 200, "tarjeta": "BBVA12"}}

    def test_filtra_por_comercio_sin_mayusculas(self):
        ids = [g["notion_id"] for g in bot._filtrar_candidatos(self.G, {"comercio": "oxxo"})]
        assert ids == ["b", "a"]     # el más reciente primero

    def test_filtra_por_monto_y_tarjeta(self):
        assert [g["notion_id"] for g in bot._filtrar_candidatos(self.G, {"comercio": "oxxo", "monto": 45})] == ["a"]
        assert [g["notion_id"] for g in bot._filtrar_candidatos(self.G, {"tarjeta": "EFVO"})] == ["d"]

    def test_tolera_asterisco_acentos_y_erratas(self):
        assert [g["notion_id"] for g in bot._filtrar_candidatos(self.G, {"comercio": "costco"})] == ["c"]
        assert [g["notion_id"] for g in bot._filtrar_candidatos(self.G, {"comercio": "gasolína"})] == ["d"]
        assert [g["notion_id"] for g in bot._filtrar_candidatos(self.G, {"comercio": "cosco"})] == ["c"]

    def test_sin_coincidencias(self):
        assert bot._filtrar_candidatos(self.G, {"comercio": "starbucks"}) == []

    def test_buscar_reintenta_con_dias_alrededor(self, monkeypatch):
        rangos = []
        def fake_query(db, filtro):
            rangos.append(filtro["and"][0]["date"]["on_or_after"])
            if len(rangos) == 1:
                return []
            return [{"id": "x-1", "properties": {
                "Concepto": {"title": [{"text": {"content": "Oxxo"}}]},
                "Monto": {"number": 45}, "Fecha": {"date": {"start": "2026-11-27"}},
                "Pago": {"select": {"name": "HEYB25"}}}}]
        monkeypatch.setattr(bot, "query_notion_db", fake_query)
        r = bot.buscar_gastos_para_editar({"comercio": "oxxo", "fecha": "2026-11-26"})
        assert rangos == ["2026-11-26", "2026-11-24"]
        assert r[0]["notion_id"] == "x1" and r[0]["mes"] == "ENE27"


class TestAclaracion:
    def test_pendiente_expira(self, monkeypatch):
        monkeypatch.setattr(bot, "_aclaracion_pendiente", {})
        bot._marcar_aclaracion(1, "¿De cuánto fue?")
        assert bot.hay_aclaracion_pendiente(1)
        bot._aclaracion_pendiente[1] -= bot.ACLARACION_TTL + 1
        assert not bot.hay_aclaracion_pendiente(1)
        assert not bot.hay_aclaracion_pendiente(2)

    def test_clasificador_devuelve_aclarar_y_editar(self, monkeypatch):
        monkeypatch.setattr(bot, "GROQ_API_KEY", "x")
        monkeypatch.setattr(bot, "groq_completar",
                            lambda *a, **k: '{"tipo":"aclarar","pregunta":"¿De cuánto fue?"}')
        assert bot.clasificar_mensaje_groq("cargué gasolina") == ("aclarar", "¿De cuánto fue?")
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k:
            '{"tipo":"editar_gasto","buscar":{"comercio":"Oxxo","fecha":"2026-11-26"},"cambios":{"monto":200}}')
        tipo, p = bot.clasificar_mensaje_groq("cambia el oxxo del jueves a 200")
        assert tipo == "editar_gasto" and p["cambios"] == {"monto": 200}


class TestResponderAMensaje:
    def test_texto_citado(self):
        class R: text = "🧾 28/NOV/26 · 1 gasto\nFecha  Concepto\n28/NOV Limpieza Gloria $400"; caption = None
        class M: reply_to_message = R()
        class U: message = M()
        assert bot._texto_citado(U()) == "🧾 28/NOV/26 · 1 gasto Fecha Concepto 28/NOV Limpieza Gloria $400"
        class M2: reply_to_message = None
        class U2: message = M2()
        assert bot._texto_citado(U2()) == ""

    def test_clasificador_ver_gasto(self, monkeypatch):
        monkeypatch.setattr(bot, "GROQ_API_KEY", "x")
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k:
            '{"tipo":"ver_gasto","buscar":{"comercio":"Gloria","fecha":null,"monto":null}}')
        tipo, p = bot.clasificar_mensaje_groq("¿cuál es el método de pago de Gloria?")
        assert tipo == "ver_gasto" and p == {"buscar": {"comercio": "Gloria"}, "cambios": {}, "accion": "ver"}


# ── v28.10.0: conversación de siguiente nivel ─────────────────────────────────
import asyncio as _asyncio
import json as _json


class TestMemoriaPersistente:
    def test_no_corta_el_json_y_cabe_en_trozos(self):
        data = {"turns": [{"r": "u", "t": "x" * 300}] * 10,
                "last_results": [{"concepto": "Soriana Bugambilias", "monto": 430, "notion_id": "a" * 32,
                                  "fecha": "2026-11-25"}] * 10, "last_query": {}, "last_gasto": {}}
        rt = bot._memoria_a_rich_text(data)
        assert all(len(t["text"]["content"]) <= 1900 for t in rt)
        raw = "".join(t["text"]["content"] for t in rt)
        assert _json.loads(raw)["turns"][-1]["t"] == "x" * 300   # JSON válido y completo

    def test_si_no_cabe_recorta_turnos_no_el_texto(self, monkeypatch):
        monkeypatch.setattr(bot, "MEM_MAX_CHARS", 1500)
        data = {"turns": [{"r": "u", "t": "y" * 300}] * 10, "last_results": []}
        raw = "".join(t["text"]["content"] for t in bot._memoria_a_rich_text(data))
        assert len(_json.loads(raw)["turns"]) < 10


class TestGastoCitado:
    def _upd(self, urls):
        class E:
            def __init__(self, u): self.url = u
        class R:
            entities = [E(u) for u in urls]; caption_entities = None; text = "x"
        class M: reply_to_message = R()
        class U: message = M()
        return U()

    def test_un_link_de_notion(self):
        nid = "35f7eb0cbb9280ae8f02f69b4f242298"
        assert bot._nid_de_mensaje_citado(self._upd([f"https://www.notion.so/{nid}"])) == nid

    def test_varios_links_no_adivina(self):
        assert bot._nid_de_mensaje_citado(self._upd(["https://notion.so/" + "a" * 32,
                                                     "https://notion.so/" + "b" * 32])) == ""

    def test_sin_respuesta(self):
        class M: reply_to_message = None
        class U: message = M()
        assert bot._nid_de_mensaje_citado(U()) == ""


class TestListaYDeshacer:
    def test_bloque_lista_numerada(self):
        b = bot._bloque_lista([{"concepto": "Temu", "monto": 451, "fecha": "2026-11-26"},
                               {"concepto": "Soriana", "monto": 430, "fecha": "2026-11-25"}])
        assert "1. 2026-11-26 Temu $451" in b and "2. 2026-11-25 Soriana $430" in b
        assert bot._bloque_lista([]) == ""

    def test_payload_con_indice(self):
        p = bot._payload_editar_gasto({"buscar": {"indice": "2"}, "cambios": {"subcategoria": "Ezra"}})
        assert p == {"buscar": {"indice": 2}, "cambios": {"subcategoria": "Ezra"}}

    def test_indice_usa_la_ultima_lista(self, monkeypatch):
        vistos = []
        monkeypatch.setattr(bot, "mem_get_results", lambda uid: [{"notion_id": "n1"}, {"notion_id": "n2"}])
        monkeypatch.setattr(bot, "_base_desde_notion", lambda nid: {"notion_id": nid, "concepto": "X"})
        async def fake_prop(update, context, uid, base, cambios, accion="editar"):
            vistos.append((base["notion_id"], cambios, accion))
        monkeypatch.setattr(bot, "_proponer_edicion", fake_prop)
        _asyncio.run(bot.iniciar_edicion_buscada(None, None, 1, {"buscar": {"indice": 2}, "cambios": {"monto": 5},
                                                              "accion": "editar"}))
        assert vistos == [("n2", {"monto": 5}, "editar")]

    def test_campos_para_deshacer(self):
        antes   = {"monto": 45, "tarjeta": "HEYB25", "concepto": "Oxxo", "subcategoria": "Treat"}
        despues = {"monto": 200, "tarjeta": "HEYB25", "concepto": "Oxxo", "subcategoria": "Abarrotes"}
        assert bot.campos_para_deshacer(antes, despues) == {"monto": 45, "subcategoria": "Treat"}

    def test_clasificador_borrar_y_deshacer(self, monkeypatch):
        monkeypatch.setattr(bot, "GROQ_API_KEY", "x")
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k:
            '{"tipo":"borrar_gasto","buscar":{"comercio":"Oxxo","fecha":"2026-11-26"}}')
        tipo, p = bot.clasificar_mensaje_groq("borra el oxxo del jueves")
        assert tipo == "borrar_gasto" and p["accion"] == "borrar" and p["buscar"]["comercio"] == "Oxxo"
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k: '{"tipo":"deshacer"}')
        assert bot.clasificar_mensaje_groq("regrésalo como estaba") == ("deshacer", None)


# ── v28.11.0: varias peticiones en un mensaje ─────────────────────────────────
class TestVariasPeticiones:
    def test_clasificador_varios(self, monkeypatch):
        monkeypatch.setattr(bot, "GROQ_API_KEY", "x")
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k:
            '{"tipo":"varios","partes":["gasté 200 en el Oxxo","¿cuánto llevamos?","a","b"]}')
        tipo, partes = bot.clasificar_mensaje_groq("gasté 200 en el oxxo y dime cuánto llevamos")
        assert tipo == "varios" and partes == ["gasté 200 en el Oxxo", "¿cuánto llevamos?", "a"]

    def test_varios_de_una_sola_parte_no_cuenta(self, monkeypatch):
        monkeypatch.setattr(bot, "GROQ_API_KEY", "x")
        monkeypatch.setattr(bot, "groq_completar", lambda *a, **k: '{"tipo":"varios","partes":["x"]}')
        assert bot.clasificar_mensaje_groq("x") == (None, None)

    def test_propuestas_independientes(self):
        t1 = bot._nueva_propuesta({"uid": 1, "base": {"concepto": "Oxxo"}, "campos": {"monto": 200}})
        t2 = bot._nueva_propuesta({"uid": 1, "gasto": {"concepto": "Temu"}})
        assert t1 != t2 and bot._tok_de(f"edicion_confirm:{t1}") == t1 and bot._tok_de("elim_si") == ""
        assert bot._propuestas[t1]["campos"] == {"monto": 200} and bot._propuestas[t2]["gasto"]["concepto"] == "Temu"


class TestEstrictoNoSecuestraEdiciones:
    def test_ediciones_con_numero_van_a_groq(self):
        for t in ("cambia el oxxo a 200", "ponle 300", "el temu fue 451", "Uber a 120", "¿y el super 300?"):
            assert not bot._parece_gasto_estricto(t), t

    def test_gastos_estrictos_siguen(self):
        for t in ("Oxxo 45", "Starbucks 150 BBVA05", "Super 350 ayer", "pago luz 600", "Gloria 400 EFVO"):
            assert bot._parece_gasto_estricto(t), t


# ── v28.12.0: lista de consulta agrupada por categoría ─────────────────────
def test_tabla_por_categoria_agrupa_y_ordena():
    it = [("Oxxo", 404, "2026-11-26", "Despensa"), ("Temu", 451, "2026-11-26", "Ezra"),
          ("Soriana Bugambilias", 430, "2026-11-25", "Despensa"), ("Uber", 120, "2026-11-27", "")]
    t = bot._tabla_por_categoria(it, total=1405, totales_cat={"Despensa": 834})
    lineas = t.split("\n")
    assert lineas[0] == "Despensa · $834"
    assert "Ezra · $451" in lineas and "Sin categoría · $120" in lineas
    assert lineas.index("Ezra · $451") < lineas.index("Sin categoría · $120")
    assert lineas[-1].startswith("Total") and lineas[-1].endswith("$1,405")
    assert all(len(l) <= bot.TABLA_ANCHO for l in lineas)

def test_tabla_por_categoria_vacia():
    assert bot._tabla_por_categoria([]) == ""

def test_limpiar_tablas_md():
    txt = "Despensa pesa más.\n\n| Cat | Monto |\n|---|---|\n| Despensa | $834 |\n**ojo**"
    assert bot._limpiar_tablas_md(txt) == "Despensa pesa más.\n\nojo"
    assert bot._limpiar_tablas_md("Todo bien.") == "Todo bien."


# ── v28.13.0: agregados en bloque etiqueta · valor ─────────────────────────
def test_tabla_kv_alinea_y_cabe():
    t = bot._tabla_kv([("Despensa", "$12,300  51%"), ("Ezra", "$2,300  10%"), None,
                       ("Por tarjeta", None), ("BBVA05", "$900")],
                      total=("Diferencia", "-$9,000"), encabezado="Categoría")
    lineas = t.split("\n")
    assert lineas[0] == "Categoría"
    assert "" in lineas and "Por tarjeta" in lineas
    assert lineas[-1].startswith("Diferencia") and lineas[-1].endswith("-$9,000")
    datos = [l for l in lineas if l.endswith("%")]
    assert len({len(l) for l in datos}) == 1          # columnas alineadas
    assert all(len(l) <= bot.TABLA_ANCHO for l in lineas)

def test_tabla_kv_vacia():
    assert bot._tabla_kv([]) == ""

def test_texto_con_resumen_es_str():
    d = bot._TextoConResumen("datos", [("A", "$1")], titulo="T", encabezado="X")
    assert d == "datos" and d.filas == [("A", "$1")] and d.titulo == "T"


# ── v28.13.1: reporte en 3 bloques y sin tablas sueltas del LLM ─────────────
def test_limpiar_tablas_sueltas_sin_pipes():
    txt = ("Tarjeta   Monto\nHEYB25    $3,060\nEFVO      $895\nBBVA12    $255\n\n"
           "Categoría   Monto\nDespensa    $1,795\nOtros       $606\n\n"
           "Esta semana gastamos $4,210 en 21 compras. 😊")
    assert bot._limpiar_tablas_md(txt) == "Esta semana gastamos $4,210 en 21 compras. 😊"

def test_limpiar_tablas_respeta_frase_con_monto():
    txt = "Gastaron en total $4,210.\nLa despensa lidera con $1,795."
    assert bot._limpiar_tablas_md(txt) == txt
    assert bot._limpiar_tablas_md("En total $4,210") == "En total $4,210"

def test_bloques_reporte_coherentes():
    d = {"tipo": "semanal", "total": 4210, "total_prev": 66, "conteo": 21}
    h = bot._bloques_reporte(d, [("Despensa", 1795), ("Otros", 606)],
                             [("HEYB25", 3060), ("?", 5), ("EFVO", 895)])
    assert h.count("<pre>") == 3
    assert "Semana anterior" in h and "$66" in h and "▲$4,144" in h
    assert "Por tarjeta" not in h and "?" not in h.split("Tarjeta")[1]
    for bloque in h.split("<pre>")[1:]:
        assert all(len(l) <= bot.TABLA_ANCHO for l in bloque.split("</pre>")[0].splitlines())


# ── v28.13.1: corregir el ticket pendiente antes de confirmar ───────────────
def test_categoria_en_texto():
    c = bot._categoria_en_texto("Sólo cambia las categorías a restaurantes, lo demás está bien")
    assert c == {"subcategoria": "Restaurantes", "presupuesto": "Restaurantes"}
    assert bot._categoria_en_texto("Cambia las categorías a restaurante") == c
    assert bot._categoria_en_texto("cambia el monto a 300") == {}
    assert bot._categoria_en_texto("hola") == {}

def _ticket():
    return {"concepto": "Carnitas Quiroga*", "monto": 245.0, "fecha": "2026-11-30", "tarjeta": "HEYB25",
            "mes": "ENE27", "subcategoria": "Abarrotes", "presupuesto": "Despensa", "seguro": False,
            "productos": [{"nombre": "Guacamole", "precio": 55.0}]}

def _fake_foto(texto_user_data):
    import asyncio, time
    from types import SimpleNamespace

    class Msg:
        def __init__(self): self.enviados = []
        async def reply_text(self, txt, **kw):
            self.enviados.append(txt)
            return SimpleNamespace(chat_id=1, message_id=99)

    class Bot:
        async def edit_message_reply_markup(self, **kw): pass

    uid = next(iter(bot.USUARIOS_AUTORIZADOS))
    msg = Msg()
    update = SimpleNamespace(effective_user=SimpleNamespace(id=uid), message=msg)
    context = SimpleNamespace(user_data={"gasto_foto": _ticket(), "foto_msg": (1, 5), "foto_ts": time.time()},
                              bot=Bot())
    return update, context, msg

def test_foto_texto_solo_cambia_categoria_del_ticket():
    import asyncio
    update, context, msg = _fake_foto(None)
    llamadas = []
    viejo = bot._procesar_conversacion
    bot._procesar_conversacion = lambda *a, **k: llamadas.append(a)   # no debe tocar otro gasto
    try:
        r = asyncio.run(bot._foto_texto(update, context, "Sólo cambia las categorías a restaurantes"))
    finally:
        bot._procesar_conversacion = viejo
    g = context.user_data["gasto_foto"]
    assert r == bot.FOTO_CONFIRMAR and not llamadas
    assert (g["subcategoria"], g["presupuesto"]) == ("Restaurantes", "Restaurantes")
    t = _ticket()
    assert all(g[k] == t[k] for k in ("concepto", "monto", "fecha", "tarjeta", "mes", "productos"))
    assert "Cambié" in msg.enviados[-1]

def test_foto_texto_ticket_viejo_sigue_flujo_normal():
    import asyncio
    update, context, msg = _fake_foto(None)
    context.user_data["foto_ts"] = 0
    llamadas = []
    async def fake(*a, **k): llamadas.append(a)
    viejo = bot._procesar_conversacion
    bot._procesar_conversacion = fake
    try:
        asyncio.run(bot._foto_texto(update, context, "gasté 200 en el oxxo"))
    finally:
        bot._procesar_conversacion = viejo
    assert llamadas and "gasto_foto" not in context.user_data


# ── v28.13.3: bloques del reporte separados y sin datos sueltos del LLM ─────
def test_bloques_reporte_separados():
    d = {"tipo": "semanal", "total": 4455, "total_prev": 66, "conteo": 22}
    h = bot._bloques_reporte(d, [("Despensa", 1540)], [("HEYB25", 3305)])
    assert "</pre><pre>" not in h and h.count("</pre>\n\n<pre>") == 2

def test_limpiar_datos_sueltos():
    txt = ("Total esta semana: $4,455 22 gastos\nPeriodo anterior: $66 Diferencia: $+4,389\n\n"
           "¡Esta semana gastamos $4,389 más que la anterior! HEYB25 concentra el 74 % del total. 😊")
    assert bot._limpiar_tablas_md(txt) == "¡Esta semana gastamos $4,389 más que la anterior! HEYB25 concentra el 74 % del total. 😊"


# ── v28.14.0: foto del ticket comprimida y guardada en la página del gasto ──
def _foto_ticket_jpg():
    import io
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (600, 1280), (235, 228, 215))
    d = ImageDraw.Draw(im)
    for i in range(40):
        d.text((40, 30 + i * 30), f"PRODUCTO {i:02d}      $ {i * 3.5:7.2f}", fill=(60, 60, 60))
    b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return b.getvalue()

def test_comprimir_ticket_webp_gris_y_mas_ligero():
    import io
    from PIL import Image
    orig = _foto_ticket_jpg()
    datos, nombre, mime = bot.comprimir_ticket(orig)
    assert (nombre, mime) == ("ticket.webp", "image/webp")
    assert len(datos) < len(orig) / 2
    im = Image.open(io.BytesIO(datos))
    assert im.size == (600, 1280)   # no se reescala hacia arriba ni se recorta (WebP decodifica gris como RGB)

def test_comprimir_ticket_basura_devuelve_original():
    datos, nombre, mime = bot.comprimir_ticket(b"no es imagen")
    assert (datos, nombre, mime) == (b"no es imagen", "ticket.jpg", "image/jpeg")

def test_guardar_ticket_notion_sube_y_pega_imagen():
    from types import SimpleNamespace
    llamadas = []
    def fake(method, url, **kw):
        llamadas.append((method, url, kw))
        if url.endswith("/file_uploads"):
            return SimpleNamespace(status_code=200, json=lambda: {"id": "fu1"}, text="")
        if url.endswith("/send"):
            return SimpleNamespace(status_code=200, json=lambda: {"status": "uploaded"}, text="")
        return SimpleNamespace(status_code=200, json=lambda: {}, text="")
    viejo = bot.notion_request
    bot.notion_request = fake
    try:
        ok, err = bot.guardar_ticket_notion("pag1", (b"x" * 2048, "ticket.webp", "image/webp"))
    finally:
        bot.notion_request = viejo
    assert ok and not err
    send = llamadas[1][2]
    assert "Content-Type" not in send["headers"] and send["files"]["file"][2] == "image/webp"
    m, url, kw = llamadas[2]
    assert (m, url.endswith("/blocks/pag1/children")) == ("PATCH", True)
    img = kw["json"]["children"][0]["image"]
    assert img["file_upload"]["id"] == "fu1" and img["type"] == "file_upload"


# ── v28.14.1: no perder ni duplicar mensajes tras una caída ──

class TestMensajesTrasCaida:
    def test_arranque_conserva_pendientes(self):
        import asyncio
        from unittest.mock import AsyncMock, MagicMock
        app = MagicMock()
        app.bot = AsyncMock()
        asyncio.run(bot.setup_webhook(app))
        assert app.bot.set_webhook.call_args.kwargs["drop_pending_updates"] is False

    def test_reintento_no_se_procesa_dos_veces(self, monkeypatch):
        monkeypatch.setattr(bot, "_updates_vistos", {})
        assert bot._update_repetido(10) is False
        assert bot._update_repetido(10) is True
        assert bot._update_repetido(11) is False
        assert bot._update_repetido(None) is False

    def test_memoria_de_updates_acotada(self, monkeypatch):
        monkeypatch.setattr(bot, "_updates_vistos", {})
        for i in range(bot.UPDATES_VISTOS_MAX + 5):
            bot._update_repetido(i)
        assert len(bot._updates_vistos) == bot.UPDATES_VISTOS_MAX
        assert bot._update_repetido(bot.UPDATES_VISTOS_MAX + 4) is True
