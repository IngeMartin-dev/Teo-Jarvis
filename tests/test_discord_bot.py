import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import discord_bot

YO, OTRO = "111111111111111111", "222222222222222222"


class TestDiscordBot(unittest.TestCase):
    def setUp(self):
        self.pedidos, self.chat = [], []
        self.a = discord_bot.Atendedor(lambda t: self.pedidos.append(t) or "hecho",
                                       lambda q, t: self.chat.append(t), usuarios={YO})

    def test_solo_si_empieza_con_jarvis(self):
        self.assertEqual(discord_bot.orden("Jarvis abre Chrome"), "abre Chrome")
        self.assertEqual(discord_bot.orden("jarvis, abre Chrome"), "abre Chrome")
        self.assertEqual(discord_bot.orden("Jarvis"), "")
        self.assertIsNone(discord_bot.orden("oye jarvis abre Chrome"))
        self.assertIsNone(discord_bot.orden("jarvisito hola"))
        self.assertIsNone(discord_bot.orden(""))

    def test_solo_usuarios_autorizados_y_no_bots(self):
        self.assertEqual(self.a.filtrar(int(YO), False, "jarvis hola"), "hola")
        self.assertIsNone(self.a.filtrar(int(YO), True, "jarvis hola"))
        self.assertIsNone(self.a.filtrar(OTRO, False, "jarvis apaga el pc"))
        self.assertIsNone(self.a.filtrar(OTRO, False, "jarvis apaga el pc"))
        self.assertEqual(len(self.chat), 1)          # avisa una sola vez
        self.assertEqual(self.pedidos, [])

    def test_sin_usuarios_configurados_no_obedece_a_nadie(self):
        a = discord_bot.Atendedor(lambda t: "x", usuarios=set())
        self.assertIsNone(a.filtrar(YO, False, "jarvis hola"))

    def test_ejecutar(self):
        self.assertEqual(self.a.ejecutar("hola"), "hecho")
        self.assertEqual(self.a.ejecutar(""), "Dime.")
        self.assertEqual(self.pedidos, ["hola"])

    def test_trozos(self):
        partes = list(discord_bot.trozos("a" * 4500))
        self.assertEqual([len(p) for p in partes], [2000, 2000, 500])


if __name__ == "__main__":
    unittest.main()
