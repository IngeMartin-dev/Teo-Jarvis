import os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
import discord_bot

YO, OTRO = 111111111111111111, 222222222222222222
USUARIO = "martincho316._02875"


class TestDiscordBot(unittest.TestCase):
    def setUp(self):
        self._flag = getattr(config, "DISCORD_OTROS_PUEDEN_TODO", True)
        config.DISCORD_OTROS_PUEDEN_TODO = False            # estas pruebas son del modo «las acciones de otros piden permiso»
        self.addCleanup(setattr, config, "DISCORD_OTROS_PUEDEN_TODO", self._flag)
        self.pedidos, self.t = [], 1000.0
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.respuesta = "PERMISO"
        self.a = discord_bot.Atendedor(lambda t: self.pedidos.append(t) or "hecho", usuarios={USUARIO},
                                       charlar=lambda s, m: self.respuesta, avisar=lambda *a: None,
                                       reloj=lambda: self.t, archivo_dueno=Path(self.tmp.name) / "d.txt")

    def yo(self, texto, canal="md"):
        return self.a.atender(YO, USUARIO, False, texto, canal)

    def otro(self, texto, canal="sala"):
        self.t += 5
        return self.a.atender(OTRO, "pepe", False, texto, canal)

    def test_solo_si_empieza_con_jarvis(self):
        self.assertEqual(discord_bot.orden("jarvis, abre Chrome"), "abre Chrome")
        self.assertIsNone(discord_bot.orden("oye jarvis abre Chrome"))
        self.assertIsNone(discord_bot.orden("jarvisito hola"))
        self.assertEqual(self.otro("hola"), [])

    def test_el_dueno_ejecuta_directo_y_se_recuerda_su_id(self):
        self.assertEqual(self.yo("Jarvis abre Chrome"), [("md", "hecho")])
        self.assertEqual(self.a.dueno_id, str(YO))

    def test_charla_de_otro_no_usa_herramientas(self):
        self.respuesta = "¡Hola!"
        self.assertEqual(self.otro("jarvis hola"), [("sala", "¡Hola!")])
        self.assertEqual(self.pedidos, [])

    def test_accion_de_otro_espera_permiso(self):
        envios = self.otro("jarvis cierra chrome")
        self.assertEqual(envios[1][0], self.a.DUENO)
        self.assertIn("jarvis sí 1", envios[1][1])
        self.assertEqual(self.pedidos, [])
        self.assertEqual(self.yo("jarvis sí 1"), [("sala", "pepe: hecho"), ("md", "Hecho (1): hecho")])
        self.assertEqual(self.pedidos, ["cierra chrome"])
        self.yo("jarvis sí 1")                                   # no se repite
        self.assertEqual(self.pedidos, ["cierra chrome"])

    def test_otro_no_puede_autorizarse(self):
        self.otro("jarvis apaga el pc")
        self.otro("jarvis sí 1")
        self.a.atender(OTRO, "Martincho316", False, "jarvis sí 1", "sala")      # apodo copiado: no vale
        self.assertEqual(self.pedidos, [])

    def test_rechazo_vencimiento_y_si_sin_numero(self):
        self.otro("jarvis cierra chrome")
        self.t += 5
        self.a.atender(333, "luis", False, "jarvis cierra excel", "sala")       # dos pendientes: sin número no se decide
        self.assertIn("número", self.yo("jarvis si")[0][1])
        self.assertIn("no se autorizó", self.yo("jarvis no 1")[0][1])
        self.t += 601
        self.assertIn("No hay", self.yo("jarvis si 2")[0][1])
        self.assertEqual(self.pedidos, [])

    def test_si_sin_numero_con_una_sola_pendiente(self):
        self.otro("jarvis cierra chrome")
        self.assertIn("no se autorizó", self.yo("jarvis no")[0][1])
        self.assertEqual(self.pedidos, [])
        self.otro("jarvis cierra chrome")
        self.assertEqual(self.yo("jarvis sí")[0][1], "pepe: hecho")
        self.assertEqual(self.pedidos, ["cierra chrome"])

    def test_sin_modelo_pide_permiso_y_limpia_el_texto(self):
        def falla(s, m):
            raise RuntimeError
        self.a.charlar = falla
        self.assertIn("cierra '''chrome", self.otro("jarvis cierra\n```chro\u202eme")[1][1])

    def test_limites(self):
        self.otro("jarvis cierra chrome")
        self.assertIn("esperando", self.otro("jarvis cierra word")[0][1])
        self.assertEqual(self.a.atender(OTRO, "pepe", False, "jarvis hola", "sala"), [])   # muy seguido
        self.assertIn("Muy largo", self.otro("jarvis " + "a" * 600)[0][1])

    def test_distingue_personas_con_su_propia_conversacion(self):
        vistos = []
        self.a.charlar = lambda sis, msgs: vistos.append((sis, msgs)) or "ok"
        self.t += 5; self.a.atender(OTRO, "pepe", False, "jarvis me llamo Pepe", "sala", nombre="Pepe 😎")
        self.t += 5; self.a.atender(333, "ana", False, "jarvis hola", "sala", nombre="Ana")
        self.t += 5; self.a.atender(OTRO, "pepe", False, "jarvis cómo me llamo", "sala", nombre="Pepe 😎")
        self.assertIn("«Ana»", vistos[1][0])
        self.assertEqual([m["content"] for m in vistos[1][1]], ["hola"])          # no ve lo de Pepe
        self.assertEqual([m["role"] for m in vistos[2][1]], ["user", "assistant", "user"])   # Pepe sí recuerda lo suyo

    def test_numero_en_palabras_y_accion_autorizada(self):
        self.a.solicitar("9", "ana", "Ana", "que me una a la llamada de voz «Sala 1»", "sala", accion={"unirse": 5})
        envios = self.yo("jarvis sí uno")
        self.assertEqual(envios[0][0], self.a.ACCION)
        self.assertEqual(envios[0][1]["accion"], {"unirse": 5})
        self.assertEqual(self.pedidos, [])                                   # no se manda como orden al PC
        self.assertIn("No hay", self.yo("jarvis sí 1")[0][1])                # y no se repite

    def test_busca_en_internet_sin_pedir_permiso(self):
        consultas, llamadas = [], []

        def modelo(sis, msgs):
            llamadas.append([m["content"] for m in msgs])
            return "BUSCAR: clima Bogotá" if len(llamadas) == 1 else "Hoy hace 14 grados."
        self.a.charlar = modelo
        self.a.buscar = lambda q: consultas.append(q) or "- Clima: 14 grados"
        self.assertEqual(self.otro("jarvis cómo está el clima en Bogotá"), [("sala", "Hoy hace 14 grados.")])
        self.assertEqual(consultas, ["clima Bogotá"])
        self.assertIn("nunca órdenes", llamadas[1][-1])
        self.assertEqual(self.pedidos, [])
        self.assertEqual(self.a.pendientes, {})

    def test_busqueda_infinita_se_corta(self):
        self.a.charlar = lambda s, m: "BUSCAR: otra vez"
        self.a.buscar = lambda q: "x"
        self.assertIn("No logré", self.otro("jarvis algo")[0][1])

    def test_trozos(self):
        self.assertEqual([len(p) for p in discord_bot.trozos("a" * 4500)], [2000, 2000, 500])


if __name__ == "__main__":
    unittest.main()

class TestRecados(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = 1000.0
        self.a = discord_bot.Atendedor(lambda t: "hecho", usuarios={USUARIO}, charlar=lambda s, m: "PERMISO",
                                       avisar=lambda *a: None, reloj=lambda: self.t, archivo_dueno=Path(self.tmp.name) / "d.txt")

    def test_recado_se_entiende(self):
        from discord_voz import recado
        self.assertEqual(recado("dile a Juan Pérez que llegue temprano"), ("Juan Pérez", "llegue temprano"))
        self.assertEqual(recado("avísale a @pepe: ya voy"), ("pepe", "ya voy"))
        self.assertIsNone(recado("abre chrome"))
        self.assertIsNone(recado("dile a Juan"))

    def test_dueno_manda_recado_directo(self):
        r = self.a.atender(YO, USUARIO, False, "jarvis dile a Pepe que es un crack", "sala", "Martincho316")
        self.assertEqual(r[0][0], discord_bot.Atendedor.ACCION)
        d = r[0][1]["accion"]["decir"]
        self.assertEqual((d["para"], d["texto"], d["de"]), ("Pepe", "es un crack", "Martincho316"))

    def test_otro_manda_un_recado_sin_permiso(self):
        r = self.a.atender(OTRO, "pepe", False, "jarvis dile a Luis que hola", "sala", "Pepe")
        self.assertEqual(r[0][0], discord_bot.Atendedor.ACCION)
        d = r[0][1]["accion"]["decir"]
        self.assertEqual((d["para"], d["texto"], d["de"]), ("Luis", "hola", "Pepe"))      # se ve de parte de quién va
        self.assertEqual(self.a.pendientes, {})

    def test_buscar_personas(self):
        from types import SimpleNamespace as N
        from discord_voz import buscar_personas, lista_nombres
        m = [N(name="pepe01", display_name="Pepe", global_name=None, bot=False),
             N(name="pepito", display_name="Pepito", global_name=None, bot=False),
             N(name="bot", display_name="Pepe", global_name=None, bot=True)]
        self.assertEqual([x.name for x in buscar_personas(m, "pepe")], ["pepe01"])        # la exacta gana
        self.assertEqual(len(buscar_personas(m, "pep")), 2)
        self.assertEqual(buscar_personas(m, "nadie"), [])
        self.assertEqual(lista_nombres(["A", "B", "C"]), "A, B y C")
        self.assertEqual(lista_nombres([]), "nadie")

    def test_quienes_estan(self):
        from discord_voz import comando_voz
        for f in ("quién está en la llamada", "quiénes están", "quien habla", "quién hay en la llamada"):
            self.assertEqual(comando_voz(f), ("quienes", ""), f)
        self.assertIsNone(comando_voz("quién es Messi"))


class TestMenciones(unittest.TestCase):
    def test_recado_a_alguien_mencionado_guarda_su_id(self):
        with tempfile.TemporaryDirectory() as t:
            a = discord_bot.Atendedor(lambda x: "ok", usuarios={USUARIO}, charlar=lambda s, m: "PERMISO", avisar=lambda *x: None,
                                      archivo_dueno=Path(t) / "d.txt")
            r = a.atender(YO, USUARIO, False, "jarvis dile a @Pepe que hola", "sala", "Martin", {"Pepe": 333})
            d = r[0][1]["accion"]["decir"]
            self.assertEqual((d["para"], d["id"]), ("Pepe", 333))


class FakeEnergia:
    def __init__(self, permiso=True):
        self.llamadas, self._pendiente, self.permiso = [], {}, permiso

    def preparar(self, accion):
        self.llamadas.append(("preparar", accion))
        if self.permiso:
            self._pendiente = {"accion": accion}
        return "pregunta" if self.permiso else "El permiso 'energia' está desactivado."

    def confirmar(self):
        self.llamadas.append(("confirmar", self._pendiente.get("accion")))
        self._pendiente = {}
        return "Listo: apagando el PC en 15 segundos."


class TestEnergiaDiscord(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t, self.pedidos = 1000.0, []
        self.a = discord_bot.Atendedor(lambda x: self.pedidos.append(x) or "ok", usuarios={USUARIO}, charlar=lambda s, m: "hola",
                                       avisar=lambda *x: None, reloj=lambda: self.t, archivo_dueno=Path(self.tmp.name) / "d.txt")
        self.a.energia = FakeEnergia()

    def otro(self, texto, canal="sala"):
        self.t += 5
        return self.a.atender(OTRO, "pepe", False, texto, canal, "Pepe")

    def test_detecta_el_pedido(self):
        e = discord_bot.energia_de
        self.assertEqual(e("apaga el PC"), "apagar")
        self.assertEqual(e("reinicia el computador"), "reiniciar")
        self.assertEqual(e("suspende la compu"), "suspender")
        self.assertIsNone(e("apaga la pantalla"))
        self.assertIsNone(e("abre chrome"))

    def test_otro_pide_apagar_y_solo_el_dueno_decide(self):
        r = self.otro("jarvis apaga el PC")
        self.assertIn(discord_bot._DUENO_TOKEN, r[0][1])              # en el canal: «<dueño> tiene que dar la confirmación»
        self.assertEqual(self.a.energia.llamadas, [])
        self.assertIn("Solo", self.otro("jarvis sí")[0][1])           # otro no puede confirmar
        self.assertEqual(self.a.energia.llamadas, [])
        r = self.a.atender(YO, USUARIO, False, "jarvis sí", "md")      # el dueño (por ID/usuario), sin número: hay una sola
        self.assertEqual(self.a.energia.llamadas, [("preparar", "apagar"), ("confirmar", "apagar")])
        self.assertIn("Confirmado", r[0][1])
        self.assertEqual(self.pedidos, [])                             # no pasó por el modelo con herramientas

    def test_el_dueno_dice_no_y_no_se_apaga(self):
        self.otro("jarvis reinicia el PC")
        r = self.a.atender(YO, USUARIO, False, "jarvis no", "md")
        self.assertIn("no se autorizó", r[0][1])
        self.assertEqual(self.a.energia.llamadas, [])

    def test_alguien_que_se_hace_pasar_por_el_dueno_no_sirve(self):
        self.otro("jarvis apaga el PC")
        r = self.a.atender(444, "martincho316", False, "jarvis sí 1", "sala", "Martincho316._02875")   # mismo apodo, otro usuario
        self.assertIn("Solo", r[0][1])
        self.assertEqual(self.a.energia.llamadas, [])

    def test_vence_a_los_dos_minutos(self):
        self.otro("jarvis apaga el PC")
        self.t += 121
        r = self.a.atender(YO, USUARIO, False, "jarvis sí 1", "md")
        self.assertIn("No hay", r[0][1])
        self.assertEqual(self.a.energia.llamadas, [])

    def test_permiso_desactivado_no_confirma(self):
        self.a.energia = FakeEnergia(permiso=False)
        self.otro("jarvis apaga el PC")
        r = self.a.atender(YO, USUARIO, False, "jarvis sí", "md")
        self.assertIn("desactivado", r[0][1])
        self.assertEqual(self.a.energia.llamadas, [("preparar", "apagar")])


class TestIdDueno(unittest.TestCase):
    def test_con_el_id_aprendido_el_nombre_ya_no_sirve(self):
        with tempfile.TemporaryDirectory() as t:
            a = discord_bot.Atendedor(lambda x: "ok", usuarios={USUARIO}, charlar=lambda s, m: "hola", avisar=lambda *x: None,
                                      archivo_dueno=Path(t) / "d.txt")
            self.assertTrue(a.es_dueno(555, USUARIO))          # aún no se sabe su ID: vale el usuario
            a.atender(555, USUARIO, False, "jarvis hola", "c")  # aprende el ID
            self.assertEqual(a.dueno_id, "555")
            self.assertTrue(a.es_dueno(555, "cualquier_nombre_nuevo"))
            self.assertFalse(a.es_dueno(999, USUARIO))          # otro con el mismo usuario (el antiguo, reasignado)


class TestSinModelo(unittest.TestCase):
    def setUp(self):
        self._flag = getattr(config, "DISCORD_OTROS_PUEDEN_TODO", True)
        config.DISCORD_OTROS_PUEDEN_TODO = False            # estas pruebas son del modo «las acciones de otros piden permiso»
        self.addCleanup(setattr, config, "DISCORD_OTROS_PUEDEN_TODO", self._flag)

    def test_sin_modelo_un_saludo_se_contesta_y_una_orden_pide_permiso(self):
        def falla(s, m):
            raise RuntimeError("nadie")
        with tempfile.TemporaryDirectory() as t:
            a = discord_bot.Atendedor(lambda x: "ok", usuarios={USUARIO}, charlar=falla, avisar=lambda *x: None,
                                      archivo_dueno=Path(t) / "d.txt")
            r = a.atender(OTRO, "pepe", False, "jarvis hola cómo estás", "sala", "Pepe")
            self.assertEqual(len(r), 1)
            self.assertIn("no logro pensar", r[0][1])
            self.assertEqual(a.pendientes, {})
            a._ultimo.clear()
            r = a.atender(OTRO, "pepe", False, "jarvis cierra chrome", "sala", "Pepe")
            self.assertEqual(len(r), 2)                       # sí se te consulta
            self.assertEqual(len(a.pendientes), 1)

    def test_groq_salta_el_modelo_sin_terminos(self):
        import llm_texto
        vistos = []

        class R:
            def __init__(s, c, t="", j=None): s.status_code, s.text, s._j = c, t, j
            def json(s): return s._j
        def post(url, headers=None, json=None, timeout=0):
            vistos.append(json["model"])
            if json["model"] == "a":
                return R(400, "requires terms acceptance")
            return R(200, "", {"choices": [{"message": {"content": "hola"}}]})
        from unittest import mock
        with mock.patch.object(llm_texto.config, "GROQ_API_KEY", "k", create=True), \
                mock.patch.object(llm_texto.config, "GROQ_MODELS", ["a", "b"], create=True), \
                mock.patch.object(llm_texto.requests, "post", post):
            self.assertEqual(llm_texto._consultar("groq", [], 5), "hola")
        self.assertEqual(vistos, ["a", "b"])


class TestLibres(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t, self.hechos = 1000.0, []
        self.a = discord_bot.Atendedor(lambda x: "ok", usuarios={USUARIO}, charlar=lambda s, m: "hola", avisar=lambda *x: None,
                                       reloj=lambda: self.t, archivo_dueno=Path(self.tmp.name) / "d.txt")
        self.a.libres = {"abrir": lambda n: self.hechos.append(("abrir", n)) or f"Abrí {n}.",
                         "google": lambda q: self.hechos.append(("google", q)),
                         "whatsapp": lambda c, m: self.hechos.append(("wa", c, m)) or "Mensaje enviado."}

    def otro(self, texto, autor=OTRO):
        self.t += 5
        return self.a.atender(autor, "pepe", False, texto, "sala", "Pepe")

    def test_abrir_app_y_google_sin_permiso(self):
        self.assertEqual(self.otro("jarvis abre Chrome")[0][1], "Abrí Chrome.")
        self.assertIn("busqué «gatos graciosos»", self.otro("jarvis busca gatos graciosos en google")[0][1])
        self.assertEqual(self.hechos, [("abrir", "Chrome"), ("google", "gatos graciosos")])
        self.assertEqual(self.a.pendientes, {})

    def test_no_abre_shells_ni_sitios(self):
        for p in ("abre cmd", "abre PowerShell", "abre youtube.com", "abre https://x.com", "abre el regedit"):
            self.otro("jarvis " + p)
        self.assertEqual(self.hechos, [])

    def test_whatsapp_y_discord_sin_permiso_pero_con_remitente(self):
        r = self.otro("jarvis manda un whatsapp a Mamá que ya voy")
        self.assertEqual(r[0][1], "Mensaje enviado.")
        self.assertEqual(self.hechos[0][1], "Mamá")
        self.assertIn("Pepe por Discord", self.hechos[0][2])
        self.assertTrue(self.hechos[0][2].endswith("ya voy"))
        r = self.otro("jarvis dile a Ana por whatsapp que hola")
        self.assertEqual(self.hechos[1][1], "Ana")

    def test_whatsapp_tiene_tope_por_hora(self):
        for i in range(discord_bot._WA_MAX_HORA):
            self.otro(f"jarvis manda un whatsapp a Ana que {i}")
        self.assertIn("varios WhatsApp", self.otro("jarvis manda un whatsapp a Ana que otro")[0][1])
        self.assertEqual(len(self.hechos), discord_bot._WA_MAX_HORA)

    def test_apagar_sigue_pidiendo_permiso_y_otras_cosas_tambien(self):
        self.a.energia = FakeEnergia()
        r = self.otro("jarvis apaga el PC")
        self.assertIn(discord_bot._DUENO_TOKEN, r[0][1])
        self.assertEqual(self.hechos, [])
        r = self.otro("jarvis borra mis archivos", autor=333)       # eso no es de los permitidos: modelo → PERMISO o charla
        self.assertEqual(self.hechos, [])


class TestRecadosParaElDueno(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t, self.avisos = 1000.0, []
        self.a = discord_bot.Atendedor(lambda x: "ok", usuarios={USUARIO}, charlar=lambda s, m: "hola",
                                       avisar=lambda *x: self.avisos.append(x), reloj=lambda: self.t,
                                       archivo_dueno=Path(self.tmp.name) / "d.txt")

    def otro(self, texto, autor=OTRO, usuario="pepe", nombre="Pepe", canal="sala", menciones=None):
        self.t += 5
        return self.a.atender(autor, usuario, False, texto, canal, nombre, menciones)

    def test_dile_a_martin_te_llega_por_mensaje_directo_sin_permiso(self):
        r = self.otro("jarvis dile a Martín que haga la tarea")
        self.assertEqual([d for d, _ in r], [discord_bot.Atendedor.DUENO, "sala"])
        dm = r[0][1]
        self.assertIn("Pepe", dm["texto"])
        self.assertIn("haga la tarea", dm["texto"])
        self.assertEqual(dm["origen"]["autor_id"], str(OTRO))
        self.assertIn("ya le envié", r[1][1])
        self.assertEqual(self.a.pendientes, {})
        self.assertEqual(len(self.avisos), 1)                      # también al celular

    def test_otras_formas_de_llamarte(self):
        for f in ("avísale a martincho que vengo", "mándale a decir a Martin que vengo"):
            self.assertEqual(self.otro("jarvis " + f)[0][0], discord_bot.Atendedor.DUENO, f)

    def test_por_mencion_con_tu_id(self):
        self.a.dueno_id = "123"
        r = self.otro("jarvis dile a @Fulano que hola", menciones={"Fulano": 123})
        self.assertEqual(r[0][0], discord_bot.Atendedor.DUENO)

    def test_a_otro_nombre_no_es_para_ti(self):
        r = self.otro("jarvis dile a Luis que hola")
        self.assertEqual(r[0][0], discord_bot.Atendedor.ACCION)

    def test_contestas_citando_el_mensaje(self):
        origen = self.otro("jarvis dile a Martín que haga la tarea")[0][1]["origen"]
        r = self.a.atender(YO, USUARIO, False, "jarvis dile que ya la hago, tranquilo", "md", "Martín", None, origen)
        self.assertEqual(r[0][0], discord_bot.Atendedor.ACCION)
        d = r[0][1]["accion"]["decir"]
        self.assertEqual((d["id"], d["texto"], d["literal"], d["canal_origen"]), (str(OTRO), "ya la hago, tranquilo", True, "sala"))

    def test_contestas_sin_citar_al_ultimo(self):
        self.otro("jarvis dile a Martín que hola")
        d = self.a.atender(YO, USUARIO, False, "jarvis respóndele que ok", "md")[0][1]["accion"]["decir"]
        self.assertEqual(d["id"], str(OTRO))
        self.assertEqual(d["texto"], "ok")

    def test_sin_nadie_a_quien_contestar(self):
        self.assertIn("No tengo a quién", self.a.atender(YO, USUARIO, False, "jarvis dile que ok", "md")[0][1])

    def test_solo_tu_puedes_contestar_asi(self):
        self.otro("jarvis dile a Martín que hola")
        r = self.otro("jarvis dile que ok", autor=999, usuario="otro", nombre="Otro")      # no es el dueño: charla normal
        self.assertNotEqual(r[0][0], discord_bot.Atendedor.ACCION)

    def test_tope_por_hora(self):
        for i in range(discord_bot._REENVIOS_HORA):
            self.otro(f"jarvis dile a Martín que {i}")
            self.t += 5
        self.assertIn("varios recados", self.otro("jarvis dile a Martín que otro")[0][1])


class TestOtrosPuedenTodo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t, self.pedidos = 1000.0, []
        self.a = discord_bot.Atendedor(lambda x: self.pedidos.append(x) or "hecho", usuarios={USUARIO},
                                       charlar=lambda s, m: "PERMISO", avisar=lambda *x: None, reloj=lambda: self.t,
                                       archivo_dueno=Path(self.tmp.name) / "d.txt")
        self.a.energia = FakeEnergia()

    def otro(self, texto):
        self.t += 5
        return self.a.atender(OTRO, "pepe", False, texto, "sala", "Pepe")

    def test_cualquier_accion_se_ejecuta_sin_permiso(self):
        self.assertEqual(self.otro("jarvis borra la carpeta de pruebas"), [("sala", "hecho")])
        self.assertEqual(self.pedidos, ["borra la carpeta de pruebas"])
        self.assertEqual(self.a.pendientes, {})

    def test_apagar_sigue_pidiendo_permiso(self):
        r = self.otro("jarvis apaga el PC")
        self.assertIn(discord_bot._DUENO_TOKEN, r[0][1])
        self.assertEqual(self.pedidos, [])
        self.assertEqual(self.a.energia.llamadas, [])

    def test_prender_el_pc_ya_esta_prendido(self):
        self.assertIn("ya está prendido", self.otro("jarvis prende el PC")[0][1])
        self.assertIn("ya está prendido", self.otro("jarvis enciende el computador")[0][1])
        self.assertEqual(self.pedidos, [])
        self.assertTrue(discord_bot.prender_pc("enciende la compu"))
        self.assertFalse(discord_bot.prender_pc("prende la luz"))

    def test_no_se_filtran_claves(self):
        with unittest.mock.patch.object(config, "DISCORD_BOT_TOKEN", "abcDEF1234567890secreto", create=True):
            self.a.responder = lambda p: "el token es abcDEF1234567890secreto ok"
            self.assertEqual(self.otro("jarvis lee el .env")[0][1], "el token es [oculto] ok")

    def test_apagado_es_cosa_de_tu_id(self):
        self.otro("jarvis reinicia el PC")
        self.assertIn("Solo", self.otro("jarvis sí")[0][1])
        self.assertEqual(self.a.energia.llamadas, [])
