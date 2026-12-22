"""Jarvis en los canales de voz de Discord: se une, escucha, entiende «Jarvis, …» y responde hablando.

- Oye a cada persona por separado (así sabe QUIÉN habla) y transcribe lo que dice con el reconocedor de Google (el mismo de la voz del PC).
  OJO: para saber si dijeron «Jarvis», el audio de TODOS en el canal se transcribe, no solo el de quien lo llama.
- Solo actúa si la frase EMPIEZA con «Jarvis»; el resto se descarta sin guardarse.
- Habla con la voz de Windows (pyttsx3), sin necesitar ffmpeg.
- Discord cifra de extremo a extremo todas las llamadas (DAVE). discord.py ya lo maneja para HABLAR; para ESCUCHAR, la extensión
  discord-ext-voice-recv aún no, así que aquí se le añade el descifrado con la sesión DAVE de la conexión (parchear_dave).
"""
import asyncio, io, re, tempfile, threading, time
from pathlib import Path
import config

_TASA = 48000
_BLOQUE = 3840                 # 20 ms de audio estéreo de 16 bits a 48 kHz
_SILENCIO_S = 0.9              # pausa que cierra una frase
_MIN_S, _MAX_S = 0.5, 15.0     # frases más cortas o largas se descartan
_UMBRAL = 350                  # volumen mínimo para considerar que alguien habla


def inicio_orden(texto: str):
    """La orden tras «Jarvis» si la frase empieza con él (acepta las variantes del reconocedor), o None."""
    m = re.match(getattr(config, "WAKE_REGEX", r"^\s*jarvis\b[ ,.!¿?]*"), texto or "", re.I)
    return (texto[m.end():].strip() if m else None)


def a_16k_mono(pcm48_estereo: bytes) -> bytes:
    """48 kHz estéreo -> 16 kHz mono (promedia canales y cada 3 muestras)."""
    import numpy as np
    x = np.frombuffer(pcm48_estereo[: len(pcm48_estereo) // 12 * 12], dtype="<i2").astype("int32").reshape(-1, 6)
    return x.mean(axis=1).astype("<i2").tobytes()


def volumen(pcm: bytes) -> float:
    import numpy as np
    x = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype="<i2")
    return float(np.sqrt(np.mean(x.astype("float64") ** 2))) if len(x) else 0.0


class Frases:
    """Junta el audio de cada persona y entrega cada frase completa (ya cerrada por un silencio) a `al_terminar(id, pcm)`."""

    def __init__(self, al_terminar, reloj=time.monotonic):
        self.al_terminar, self.reloj = al_terminar, reloj
        self._buf = {}                                   # id -> [bytes, hora_del_último_sonido]
        self._lock = threading.Lock()

    def meter(self, uid: int, pcm: bytes):
        ahora, fuerte = self.reloj(), volumen(pcm) >= _UMBRAL
        listo = None
        with self._lock:
            b = self._buf.get(uid)
            if b is None and not fuerte:
                return
            if b is None:
                b = self._buf[uid] = [bytearray(), ahora]
            b[0] += pcm
            if fuerte:
                b[1] = ahora
            if ahora - b[1] >= _SILENCIO_S or len(b[0]) >= _MAX_S * _TASA * 4:
                listo = bytes(self._buf.pop(uid)[0])
        if listo:
            self._entregar(uid, listo)

    def vaciar(self):
        """Cierra lo pendiente de quien dejó de hablar sin que llegue más audio (Discord deja de enviar en los silencios)."""
        ahora, listos = self.reloj(), []
        with self._lock:
            for uid in [u for u, b in self._buf.items() if ahora - b[1] >= _SILENCIO_S]:
                listos.append((uid, bytes(self._buf.pop(uid)[0])))
        for uid, pcm in listos:
            self._entregar(uid, pcm)

    def _entregar(self, uid, pcm):
        if _MIN_S * _TASA * 4 <= len(pcm) <= (_MAX_S + 1) * _TASA * 4:
            threading.Thread(target=self.al_terminar, args=(uid, pcm), daemon=True).start()


def transcribir(pcm48: bytes) -> str:
    import speech_recognition as sr
    audio = sr.AudioData(a_16k_mono(pcm48), 16000, 2)
    try:
        return sr.Recognizer().recognize_google(audio, language=config.LANG).strip()
    except (sr.UnknownValueError, sr.RequestError):
        return ""


def sintetizar(texto: str):
    """Texto -> (pcm 48 kHz estéreo de 16 bits) con la voz de Windows. Lanza excepción si no se pudo."""
    import numpy as np
    import voice
    texto = re.sub(r"[*_`#]+", "", texto).strip()[:400]
    ruta = Path(tempfile.gettempdir()) / f"jarvis_discord_{threading.get_ident()}.wav"
    try:
        with voice._lock:
            datos, canales, tasa = voice._sintetizar_wav(texto, ruta)
    finally:
        try:
            ruta.unlink()
        except OSError:
            pass
    x = np.frombuffer(datos, dtype="<i2").astype("float64")
    if canales > 1:
        x = x.reshape(-1, canales).mean(axis=1)
    n = int(len(x) * _TASA / tasa)
    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).clip(-32768, 32767).astype("<i2")
    return np.repeat(x, 2).tobytes()


def parchear_dave() -> bool:
    """Hace que voice-recv descifre la capa DAVE de cada paquete (con la sesión de la conexión). False si no hay librerías."""
    try:
        import davey
        from discord.ext.voice_recv import reader
    except ImportError:
        return False
    if getattr(reader.AudioReader, "_dave_parcheado", False):
        return True
    iniciar_lector = reader.AudioReader.__init__

    def __init__(self, sink, voice_client, **kw):
        iniciar_lector(self, sink, voice_client, **kw)
        transporte = self.decryptor.decrypt_rtp          # descifra la capa de transporte (se elige por modo al crearse)

        def decrypt_rtp(packet):
            datos = transporte(packet)
            sesion = getattr(getattr(voice_client, "_connection", None), "dave_session", None)
            uid = voice_client._ssrc_to_id.get(packet.ssrc)
            if sesion is None or not getattr(sesion, "ready", False) or uid is None:
                return datos                             # sin DAVE (o aún sin saber de quién es): tal cual
            try:
                return bytes(sesion.decrypt(uid, davey.MediaType.audio, bytes(datos)))
            except Exception:
                return datos                             # silencio de Discord y paquetes sin cifrar
        self.decryptor.decrypt_rtp = decrypt_rtp
    reader.AudioReader.__init__ = __init__
    reader.AudioReader._dave_parcheado = True
    return True


# ------------------------------ órdenes de texto: «jarvis únete» / «jarvis sal» ------------------------------
_RELLENO = {"a", "al", "la", "el", "en", "de", "del", "mi", "tu", "conmigo", "por", "favor", "llamada", "voz", "call", "chat"}
_CLAVE = re.compile(r"\b(llamada|voz|sala|canal|call)\b", re.I)
_UNIRSE = re.compile(r"^(?:[uú]nete|entra|ven|con[eé]ctate|m[eé]tete|acomp[aá][nñ]ame)\b(.*)$", re.I | re.S)
_SALIR = re.compile(r"^(?:sal|salte|vete|desc[oó]nectate|col[ií]game|ret[ií]rate)\b(.*)$", re.I | re.S)


def norm(x: str) -> str:
    import unicodedata
    return " ".join("".join(c for c in unicodedata.normalize("NFD", x.lower()) if unicodedata.category(c) != "Mn").split())


def comando_voz(pedido: str):
    """('unirse', nombre_del_canal_o_'') / ('salir', '') si la orden es unirse o salir de una llamada; si no, None."""
    pedido = (pedido or "").strip(" .,!¡¿?")
    m = _UNIRSE.match(pedido)
    if m:
        resto = m.group(1)
        if resto.strip() and not _CLAVE.search(resto):
            return None                                   # «entra a Instagram»: eso no es una llamada
        palabras = re.sub(r"[^\w ]", " ", resto).split()
        while palabras and norm(palabras[0]) in _RELLENO:      # solo el relleno del principio: «Sala 1» es un nombre
            palabras.pop(0)
        return ("unirse", " ".join(palabras))
    m = _SALIR.match(pedido)
    if m and (not m.group(1).strip() or _CLAVE.search(m.group(1))):
        return ("salir", "")
    return None


def buscar_canal(canales, nombre: str):
    """El canal de voz cuyo nombre coincide (completo, o contenido si hay uno solo); None si no hay o es ambiguo."""
    q0 = norm(nombre)
    limpio = re.sub(r"^(?:(?:sala|canal|voz|de|del|la|el|a|al)\s+)+", "", q0)       # «el canal de voz Gamer» también encuentra «Gamer»
    limpio = re.sub(r"(?:\s+(?:por|en)\s+voz|\s+de\s+voz)$", "", limpio)         # «general por voz»
    for q in dict.fromkeys([q0, limpio]):
        exactos = [c for c in canales if q and norm(c.name) == q]
        if len(exactos) == 1:
            return exactos[0]
        parecidos = [c for c in canales if q and q in norm(c.name)]
        if len(parecidos) == 1 and not exactos:
            return parecidos[0]
    return None


def mas_poblado(canales):
    """El canal de voz con más personas (sin contar bots); si hay empate, el primero. None si todos están vacíos."""
    con_gente = [(sum(1 for m in c.members if not getattr(m, "bot", False)), c) for c in canales]
    con_gente = [x for x in con_gente if x[0] > 0]
    return max(con_gente, key=lambda x: x[0])[1] if con_gente else None    # max devuelve el primero en caso de empate


# ------------------------------ sesión de voz (necesita discord.py + discord-ext-voice-recv) ------------------------------
class SesionVoz:
    """Una conexión de voz por servidor: escucha a cada persona, entiende «Jarvis, …» y contesta hablando."""

    def __init__(self, cliente, atendedor, destino_voz, despachar, bucle):
        self.cliente, self.atendedor, self.bucle = cliente, atendedor, bucle
        self.destino_voz = destino_voz                    # (servidor_id, canal_de_texto) -> destino para Atendedor
        self.despachar = despachar                        # async (envios, canal_texto)
        self.activas = {}                                 # servidor_id -> {"vc", "texto", "frases", "parar", "lock"}

    async def unirse(self, canal_voz, canal_texto) -> str:
        import discord
        from discord.ext import voice_recv
        if not parchear_dave():
            return "Falta una librería para la voz: pip install -r requirements.txt"
        gid = canal_voz.guild.id
        if gid in self.activas:
            await self.activas[gid]["vc"].move_to(canal_voz)
            self.activas[gid]["texto"] = canal_texto
            return f"Me pasé a «{canal_voz.name}»."
        vc = await canal_voz.connect(cls=voice_recv.VoiceRecvClient, timeout=30)
        frases = Frases(lambda uid, pcm: self._frase(gid, uid, pcm))
        parar = threading.Event()

        class Sink(voice_recv.AudioSink):
            def wants_opus(self):
                return False

            def write(self, user, data):
                if user is not None and not getattr(user, "bot", False) and data.pcm:
                    frases.meter(user.id, data.pcm)

            def cleanup(self):
                pass
        vc.listen(Sink())
        self.activas[gid] = {"vc": vc, "texto": canal_texto, "frases": frases, "parar": parar, "lock": asyncio.Lock()}

        def vaciar():
            while not parar.wait(0.3):
                frases.vaciar()
        threading.Thread(target=vaciar, daemon=True, name="discord-voz-silencios").start()
        return (f"Entré a «{canal_voz.name}». Escucho lo que empiece con «Jarvis». Ojo: para saberlo, el audio del canal se transcribe "
                "con el reconocedor de Google; no se guarda.")

    async def salir(self, servidor_id) -> str:
        s = self.activas.pop(servidor_id, None)
        if not s:
            return "No estoy en ninguna llamada."
        s["parar"].set()
        await s["vc"].disconnect(force=True)
        return "Salí de la llamada."

    def _frase(self, gid, uid, pcm):
        """Hilo: transcribe lo que dijo `uid`; si empieza con «Jarvis», lo atiende como a cualquier mensaje."""
        s = self.activas.get(gid)
        if not s:
            return
        try:
            pedido = inicio_orden(transcribir(pcm))
        except Exception:
            return
        if pedido is None:
            return
        guild = s["vc"].guild
        miembro = guild.get_member(uid) or self.cliente.get_user(uid)
        usuario = getattr(miembro, "name", "") or "alguien"
        nombre = getattr(miembro, "display_name", "") or usuario
        texto = ("jarvis " + pedido)
        envios = self.atendedor.atender(uid, usuario, False, texto, self.destino_voz(gid, s["texto"]), nombre=nombre)
        asyncio.run_coroutine_threadsafe(self.despachar(envios, s["texto"]), self.bucle)

    async def hablar(self, servidor_id, texto: str):
        import discord
        s = self.activas.get(servidor_id)
        if not s or not texto.strip():
            return
        try:
            pcm = await asyncio.to_thread(sintetizar, texto)
        except Exception as e:
            await s["texto"].send(f"(No pude hablar: {type(e).__name__}. Te lo dejo escrito.)")
            return

        class Fuente(discord.AudioSource):
            def __init__(self):
                self.f = io.BytesIO(pcm)

            def read(self):
                b = self.f.read(_BLOQUE)
                return b.ljust(_BLOQUE, b"\x00") if b else b""

            def is_opus(self):
                return False
        async with s["lock"]:
            vc = s["vc"]
            if not vc.is_connected():
                return
            vc.play(Fuente())
            while vc.is_playing():
                await asyncio.sleep(0.1)
