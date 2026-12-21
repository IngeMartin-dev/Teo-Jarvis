"""Jarvis en Discord: un mensaje que EMPIEZA con «Jarvis» se ejecuta en tu PC y Jarvis responde en ese mismo chat.

Usa un bot oficial de Discord (DISCORD_BOT_TOKEN en .env), en canales de servidor o por mensaje directo al bot. Seguridad:
- Jarvis controla tu PC, así que solo obedece a los usuarios de DISCORD_USUARIOS (sus ID numéricos). Los demás se ignoran.
- Ignora a otros bots, a los webhooks y a sí mismo.
- Responde sin menciones (@everyone, @usuario).
- Ojo: en un canal de servidor, la respuesta la ve todo el que vea el canal.
El envío de mensajes A otras personas o canales es aparte: tools_discord.py.
"""
import asyncio, re, threading, time
import config

_LIMITE = 2000   # máximo de Discord por mensaje
_PREFIJO = re.compile(r"^\s*jarvis\b[\s,.:;!¡¿-]*", re.I)


def orden(texto: str):
    """La orden sin la palabra «Jarvis», o None si el mensaje no empieza con ella."""
    m = _PREFIJO.match(texto or "")
    return texto[m.end():].strip() if m else None


def trozos(texto: str, n: int = _LIMITE):
    texto = (texto or "").strip()
    while len(texto) > n:
        corte = texto.rfind("\n", 0, n)
        corte = corte if corte > n // 2 else n
        yield texto[:corte]
        texto = texto[corte:].lstrip("\n")
    if texto:
        yield texto


def autorizados() -> set:
    return set(re.findall(r"\d{15,22}", str(getattr(config, "DISCORD_USUARIOS", ""))))


class Atendedor:
    """Decide qué hacer con cada mensaje (no depende de la librería de Discord)."""

    def __init__(self, responder, escribir=lambda quien, texto: None, usuarios=None):
        self.responder = responder                       # brain.responder
        self.escribir = escribir                         # chat de la ventana de Jarvis
        self.usuarios = autorizados() if usuarios is None else {str(u) for u in usuarios}
        self._lock = threading.Lock()                    # una orden a la vez
        self._avisado = set()

    def filtrar(self, autor_id, es_bot: bool, texto: str):
        """La orden que hay que ejecutar, o None si el mensaje se ignora."""
        pedido = orden(texto)
        if es_bot or pedido is None:
            return None
        autor = str(autor_id)
        if autor not in self.usuarios:
            if autor not in self._avisado:
                self._avisado.add(autor)
                self.escribir("Jarvis", f"El usuario de Discord con ID {autor} me escribió y no está autorizado. Si eres tú, pon "
                                        f"DISCORD_USUARIOS={autor} en .env y reinicia Jarvis.")
            return None
        return pedido

    def ejecutar(self, pedido: str) -> str:
        if not pedido:
            return "Dime."
        self.escribir("Tú (Discord)", pedido)
        try:
            with self._lock:
                salida = self.responder(pedido)
        except Exception as e:
            salida = f"Algo falló: {type(e).__name__}"
        self.escribir("Jarvis", salida)
        return salida or "Listo."


def _conectar(token: str, atendedor: Atendedor):
    """Conecta el bot y se queda escuchando. Reintenta si al arrancar no hay internet."""
    try:
        import discord
    except ImportError:
        atendedor.escribir("Jarvis", "Para responder en Discord falta una librería: pip install -r requirements.txt")
        return

    async def sesion():
        intents = discord.Intents.default()
        intents.message_content = True
        cliente = discord.Client(intents=intents, allowed_mentions=discord.AllowedMentions.none())

        @cliente.event
        async def on_ready():
            atendedor.escribir("Jarvis", f"Conectado a Discord como {cliente.user}. Escríbeme empezando con «Jarvis».")

        @cliente.event
        async def on_message(msg):
            pedido = atendedor.filtrar(msg.author.id, msg.author.bot, msg.content)
            if pedido is None:
                return
            try:
                async with msg.channel.typing():
                    salida = await asyncio.to_thread(atendedor.ejecutar, pedido)
                for t in trozos(salida):
                    await msg.channel.send(t)
            except discord.HTTPException as e:
                atendedor.escribir("Jarvis", f"No pude responder en Discord (error {e.status}); revisa los permisos del bot.")

        async with cliente:
            await cliente.start(token)

    espera = 5
    while True:
        try:
            asyncio.run(sesion())
            return
        except discord.LoginFailure:
            atendedor.escribir("Jarvis", "El token de Discord es incorrecto; revisa DISCORD_BOT_TOKEN en .env.")
            return
        except discord.PrivilegedIntentsRequired:
            atendedor.escribir("Jarvis", "Activa «Message Content Intent» en el portal de desarrolladores de Discord (apartado Bot) "
                                         "y reinicia Jarvis.")
            return
        except Exception as e:
            print(f"[discord] problema ({type(e).__name__}); reintento en {espera} s", flush=True)
            time.sleep(espera)
            espera = min(espera * 2, 60)


def disponible() -> bool:
    return bool(getattr(config, "DISCORD_BOT_TOKEN", "") and getattr(config, "PERMISOS", {}).get("discord", True))


def iniciar(responder, escribir=lambda q, t: None):
    """Arranca el bot en un hilo. Devuelve el atendedor, o None si no hay token de Discord."""
    if not disponible():
        return None
    atendedor = Atendedor(responder, escribir)
    threading.Thread(target=_conectar, args=(config.DISCORD_BOT_TOKEN, atendedor), daemon=True, name="discord-jarvis").start()
    return atendedor
