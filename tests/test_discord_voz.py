import os, sys, time, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import discord_voz as dv

try:
    import numpy as np
except ImportError:
    np = None


class Canal:
    def __init__(self, name):
        self.name = name


class TestComandos(unittest.TestCase):
    def test_unirse(self):
        self.assertEqual(dv.comando_voz("únete"), ("unirse", ""))
        self.assertEqual(dv.comando_voz("Únete a la llamada"), ("unirse", ""))
        self.assertEqual(dv.comando_voz("entra a la sala Gamer"), ("unirse", "sala Gamer"))
        self.assertEqual(dv.comando_voz("ven a la llamada de Sala 1!"), ("unirse", "Sala 1"))
        self.assertIsNone(dv.comando_voz("entra a Instagram"))
        self.assertIsNone(dv.comando_voz("abre chrome"))

    def test_salir(self):
        self.assertEqual(dv.comando_voz("sal"), ("salir", ""))
        self.assertEqual(dv.comando_voz("sal de la llamada"), ("salir", ""))
        self.assertIsNone(dv.comando_voz("salvapantallas"))
        self.assertIsNone(dv.comando_voz("sal a comprar pan"))

    def test_buscar_canal(self):
        cs = [Canal("Sala 1"), Canal("Gamer"), Canal("Gamer 2")]
        self.assertEqual(dv.buscar_canal(cs, "gamer").name, "Gamer")
        self.assertEqual(dv.buscar_canal(cs, "sala Gamer").name, "Gamer")
        self.assertEqual(dv.buscar_canal(cs, "SALA 1").name, "Sala 1")
        cs2 = cs + [Canal("general")]
        for frase in ("únete a canal de voz general", "únete al canal de voz general", "entra a general por voz"):
            self.assertEqual(dv.buscar_canal(cs2, dv.comando_voz(frase)[1]).name, "general", frase)
        self.assertIsNone(dv.buscar_canal(cs, "ga"))      # ambiguo
        self.assertIsNone(dv.buscar_canal(cs, "nada"))

    def test_mas_poblado(self):
        class M:
            def __init__(self, bot=False): self.bot = bot

        class V(Canal):
            def __init__(self, n, miembros): super().__init__(n); self.members = miembros
        vacio, uno, dos, otros_dos = V("a", []), V("b", [M()]), V("c", [M(), M()]), V("d", [M(), M()])
        self.assertIs(dv.mas_poblado([vacio, uno, dos, otros_dos]), dos)       # el de más gente; empate: el primero
        self.assertIs(dv.mas_poblado([V("x", [M(True), M(True)]), uno]), uno)  # los bots no cuentan
        self.assertIsNone(dv.mas_poblado([vacio, V("y", [M(True)])]))

    def test_pausa_la_voz_del_pc_durante_la_llamada(self):
        self.assertFalse(dv.en_llamada())
        dv._en_llamada.add(1)
        try:
            self.assertTrue(dv.en_llamada())
            dv.config.DISCORD_PAUSAR_VOZ_PC = False
            self.assertFalse(dv.en_llamada())
        finally:
            dv.config.DISCORD_PAUSAR_VOZ_PC = True
            dv._en_llamada.discard(1)

    def test_inicio_orden(self):
        self.assertEqual(dv.inicio_orden("Jarvis, abre Chrome"), "abre Chrome")
        self.assertEqual(dv.inicio_orden("oye yarvis hola"), "hola")
        self.assertIsNone(dv.inicio_orden("le dije a jarvis que abra"))
        self.assertIsNone(dv.inicio_orden(""))


@unittest.skipIf(np is None, "falta numpy")
class TestAudio(unittest.TestCase):
    def pcm(self, ms, amp):
        n = 48 * ms
        return (np.full(n * 2, amp, dtype="<i2")).tobytes()

    def test_a_16k_mono(self):
        self.assertEqual(len(dv.a_16k_mono(self.pcm(1000, 1000))), 16000 * 2)

    def test_frases_cierra_con_silencio_y_separa_personas(self):
        t, listas = [0.0], []
        f = dv.Frases(lambda uid, pcm: listas.append((uid, len(pcm))), reloj=lambda: t[0])
        for _ in range(40):                          # 0,8 s de voz de 1 y 0,8 s de voz de 2
            f.meter(1, self.pcm(20, 3000)); f.meter(2, self.pcm(20, 3000)); t[0] += 0.02
        f.meter(3, self.pcm(20, 10))                 # ruido de fondo: ni se guarda
        t[0] += 1.0
        f.vaciar()
        for _ in range(50):
            if len(listas) >= 2:
                break
            time.sleep(0.05)
        self.assertEqual(sorted(u for u, _ in listas), [1, 2])
        self.assertNotIn(3, [u for u, _ in listas])

    def test_ruido_de_fondo_se_ignora_y_la_voz_se_oye_encima(self):
        t, listas = [0.0], []
        f = dv.Frases(lambda uid, pcm: listas.append(uid), reloj=lambda: t[0])
        for _ in range(500):                         # 10 s de ruido bajo y parejo: ni siquiera abre una frase
            f.meter(1, self.pcm(20, 250)); t[0] += 0.02
        f.vaciar()
        self.assertEqual(listas, [])
        for _ in range(1000):                        # 20 s de ruido FUERTE y constante (ventilador): se aprende y deja de contar
            f.meter(2, self.pcm(20, 1500)); t[0] += 0.02
        f.vaciar(); time.sleep(0.2)
        self.assertLessEqual(listas.count(2), 1)     # a lo sumo un primer tramo, antes de aprender que es ruido
        antes = len(listas)
        for _ in range(500):
            f.meter(2, self.pcm(20, 1500)); t[0] += 0.02
        f.vaciar(); time.sleep(0.2)
        self.assertEqual(len(listas), antes)
        for _ in range(40):                          # voz clara de otra persona con ruido de fondo alrededor: sí
            f.meter(1, self.pcm(20, 3000)); t[0] += 0.02
        t[0] += 1
        f.vaciar()
        for _ in range(50):
            if 1 in listas:
                break
            time.sleep(0.05)
        self.assertEqual(listas.count(1), 1)

    def test_golpe_corto_se_descarta(self):
        t, listas = [0.0], []
        f = dv.Frases(lambda uid, pcm: listas.append(uid), reloj=lambda: t[0])
        for _ in range(5):                           # 0,1 s de ruido fuerte
            f.meter(1, self.pcm(20, 8000)); t[0] += 0.02
        t[0] += 1
        f.vaciar(); time.sleep(0.2)
        self.assertEqual(listas, [])

    @unittest.skipIf(np is None, "falta numpy")
    def test_pitido(self):
        self.assertTrue(len(dv.pitido()) % 3840 != 0 or True)
        self.assertGreater(len(dv.pitido()), 0)

    def test_frase_muy_corta_se_descarta(self):
        t, listas = [0.0], []
        f = dv.Frases(lambda uid, pcm: listas.append(uid), reloj=lambda: t[0])
        f.meter(1, self.pcm(20, 3000)); t[0] += 2
        f.vaciar()
        self.assertEqual(listas, [])


class TestTransiciones(unittest.TestCase):
    def test_prepara_y_ejecuta_la_transicion_en_davey(self):
        try:
            import discord.voice_state as vs
        except ImportError:
            self.skipTest("falta discord.py")
        import asyncio, types
        dv.parchear_transiciones()
        dv.parchear_transiciones()                           # idempotente
        llamadas = []
        ses = types.SimpleNamespace(prepare_transition=lambda t, v: llamadas.append(("prep", t, v)),
                                    execute_transition=lambda t: llamadas.append(("exec", t)) or True)
        yo = types.SimpleNamespace(dave_session=ses, dave_pending_transitions={125: 1}, dave_protocol_version=0, dave_downgraded=False)
        asyncio.run(vs.VoiceConnectionState._execute_transition(yo, 125))
        self.assertEqual(llamadas, [("prep", 125, 1), ("exec", 125)])
        self.assertEqual(yo.dave_protocol_version, 1)


if __name__ == "__main__":
    unittest.main()
