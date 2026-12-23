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
_SILENCIO_S = 0.7              # pausa que cierra una frase
_MIN_S, _MAX_S = 0.4, 8.0      # voz mínima para considerar una frase; máximo que se escucha (una orden cabe de sobra)
_UMBRAL = 350                  # volumen mínimo para considerar que alguien habla
_RACHA_MAX = 4.0               # segundos seguidos «con voz» sin una sola pausa: eso es ruido constante
_FACTOR = 2.5                  # además, la voz debe superar el ruido de fondo de esa persona por este factor


_en_llamada = set()           # servidores con una llamada activa


def en_llamada() -> bool:
    """¿Está Jarvis dentro de una llamada de voz de Discord? (el Jarvis del PC deja de escuchar el micrófono mientras tanto)"""
    return bool(_en_llamada) and bool(getattr(config, "DISCORD_PAUSAR_VOZ_PC", True))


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
    """Junta el audio de cada persona y entrega cada frase completa (cerrada por un silencio) a `al_terminar(id, pcm)`.
    Ignora el ruido de fondo: aprende el nivel de ruido de cada persona y solo cuenta como voz lo que lo supera con claridad;
    descarta frases con muy poca voz (golpes, ruido) y el ruido constante."""

    def __init__(self, al_terminar, reloj=time.monotonic):
        self.al_terminar, self.reloj = al_terminar, reloj
        self._buf = {}                                   # id -> {"pcm", "ultimo_sonido", "voz_s", "total_s"}
        self._piso = {}                                  # id -> nivel de ruido de fondo (volumen)
        self._racha = {}                                 # id -> segundos seguidos sonando sin pausa
        self._lock = threading.Lock()
        self.paquetes = 0                                # para el diagnóstico («¿me llega audio?»)
        self.con_voz = 0

    def _es_voz(self, uid: int, nivel: float, seg: float) -> bool:
        piso = self._piso.get(uid, 100.0)
        voz = nivel >= max(_UMBRAL, piso * _FACTOR)
        if not voz:                                      # el piso solo aprende de lo que no es voz
            self._piso[uid] = piso + (nivel - piso) * (0.2 if nivel < piso else 0.05)
            self._racha[uid] = 0.0
        else:
            self._racha[uid] = self._racha.get(uid, 0.0) + seg
            if self._racha[uid] > _RACHA_MAX:            # una persona hace pausas; algo que suena sin parar (ventilador) es ruido
                self._piso[uid] = nivel * 0.9
                self._racha[uid] = 0.0
        return voz

    def meter(self, uid: int, pcm: bytes):
        ahora, seg = self.reloj(), len(pcm) / (_TASA * 4)
        self.paquetes += 1
        voz = self._es_voz(uid, volumen(pcm), seg)
        self.con_voz += voz
        listo = None
        with self._lock:
            b = self._buf.get(uid)
            if b is None and not voz:
                return
            if b is None:
                b = self._buf[uid] = {"pcm": bytearray(), "ultimo": ahora, "voz": 0.0, "total": 0.0}
            b["pcm"] += pcm
            b["total"] += seg
            if voz:
                b["ultimo"] = ahora
                b["voz"] += seg
            if ahora - b["ultimo"] >= _SILENCIO_S or b["total"] >= _MAX_S:
                listo = self._buf.pop(uid)
        if listo:
            self._entregar(uid, listo)

    def vaciar(self):
        """Cierra lo pendiente de quien dejó de hablar sin que llegue más audio (Discord deja de enviar en los silencios)."""
        ahora, listos = self.reloj(), []
        with self._lock:
            for uid in [u for u, b in self._buf.items() if ahora - b["ultimo"] >= _SILENCIO_S]:
                listos.append((uid, self._buf.pop(uid)))
        for uid, b in listos:
            self._entregar(uid, b)

    def _entregar(self, uid, b):
        if b["voz"] < _MIN_S or b["voz"] < 0.25 * b["total"]:
            return                                       # casi no hubo voz: ruido
        if b["total"] >= _MAX_S and b["voz"] > 0.95 * b["total"]:
            return                                       # sonido constante sin pausas: no es una persona hablando una orden
        threading.Thread(target=self.al_terminar, args=(uid, bytes(b["pcm"])), daemon=True).start()


def transcribir(pcm48: bytes) -> str:
    import speech_recognition as sr
    audio = sr.AudioData(a_16k_mono(pcm48), 16000, 2)
    rec = sr.Recognizer()
    rec.operation_timeout = 8                            # sin internet o muy lento, no se queda colgado
    try:
        return rec.recognize_google(audio, language=config.LANG).strip()
    except (sr.UnknownValueError, sr.RequestError):
        return ""


def pitido() -> bytes:
    """Un «bip» corto (PCM 48 kHz estéreo) para avisar que oyó «Jarvis» mientras piensa la respuesta."""
    import numpy as np
    t = np.arange(int(_TASA * 0.14)) / _TASA
    x = (np.sin(2 * np.pi * 880 * t) * np.minimum(1, np.minimum(t, t[::-1]) * 60) * 6000).astype("<i2")
    return np.repeat(x, 2).tobytes()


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


DAVE = {"ok": 0, "error": 0, "sin_sesion": 0, "sin_usuario": 0, "opus_error": 0, "transiciones": 0, "ultimo_error": ""}   # contadores de diagnóstico


def parchear_transiciones() -> bool:
    """discord.py 2.7.1 procesa el «welcome»/«commit» del cifrado pero nunca llama a prepare_transition/execute_transition de davey,
    que davey exige para dejar la sesión lista: sin eso no se puede ni cifrar (nadie oye al bot) ni descifrar (no se oye a nadie).
    Aquí se añade ese paso. Es idempotente y no hace nada si discord.py ya lo hace."""
    try:
        import discord.voice_state as vs
        import discord.gateway as gw
    except ImportError:
        return False
    if getattr(vs.VoiceConnectionState, "_dave_transiciones", False):
        return True
    ejecutar = vs.VoiceConnectionState._execute_transition
    binario = gw.DiscordVoiceWebSocket.received_binary_message

    def cambiar(sesion, tid, version):
        try:
            sesion.prepare_transition(tid, version)
            sesion.execute_transition(tid)
            DAVE["transiciones"] += 1
        except Exception as e:
            DAVE["error"] += 1
            DAVE["ultimo_error"] = f"transición {tid}: {type(e).__name__}: {e}"[:200]

    async def _execute_transition(self, transition_id):
        sesion, version = self.dave_session, self.dave_pending_transitions.get(transition_id)
        await ejecutar(self, transition_id)
        if sesion is not None and version is not None:
            cambiar(sesion, transition_id, version)

    async def received_binary_message(self, msg):
        await binario(self, msg)
        # welcome (30) / commit (29) con transición 0: se ejecuta de inmediato y discord.py no la registra
        try:
            if len(msg) >= 5 and msg[2] in (29, 30) and int.from_bytes(msg[3:5], "big") == 0:
                con = self._connection
                if con.dave_session is not None and not con.dave_session.ready:
                    cambiar(con.dave_session, 0, con.dave_protocol_version)
        except Exception:
            pass
    vs.VoiceConnectionState._execute_transition = _execute_transition
    gw.DiscordVoiceWebSocket.received_binary_message = received_binary_message
    vs.VoiceConnectionState._dave_transiciones = True
    return True


def parchear_dave() -> bool:
    """Hace que voice-recv descifre la capa DAVE de cada paquete (con la sesión de la conexión). False si no hay librerías."""
    parchear_transiciones()
    try:
        import davey
        from discord.ext.voice_recv import reader
    except ImportError:
        return False
    if getattr(reader.AudioReader, "_dave_parcheado", False):
        return True
    iniciar_lector = reader.AudioReader.__init__
    from discord.ext.voice_recv import opus as opus_recv
    from discord.opus import OpusError
    decodificar = opus_recv.PacketDecoder._decode_packet

    def _decode_packet(self, packet):
        try:
            return decodificar(self, packet)
        except OpusError as e:                           # sin esto, UN paquete corrupto mata el hilo y no se oye a nadie más
            DAVE["opus_error"] += 1
            DAVE["ultimo_error"] = f"audio corrupto ({e}); casi siempre es el cifrado de Discord sin descifrar"
            return packet, b""
    opus_recv.PacketDecoder._decode_packet = _decode_packet

    def __init__(self, sink, voice_client, **kw):
        iniciar_lector(self, sink, voice_client, **kw)
        transporte = self.decryptor.decrypt_rtp          # descifra la capa de transporte (se elige por modo al crearse)

        def decrypt_rtp(packet):
            datos = transporte(packet)
            sesion = getattr(getattr(voice_client, "_connection", None), "dave_session", None)
            uid = voice_client._ssrc_to_id.get(packet.ssrc)
            if uid is None:
                DAVE["sin_usuario"] += 1
                return datos                             # aún no sé de quién es ese audio
            if sesion is None or not getattr(sesion, "ready", False):
                DAVE["sin_sesion"] += 1
                return datos                             # sin DAVE (o el cifrado aún no está listo): tal cual
            try:
                r = bytes(sesion.decrypt(uid, davey.MediaType.audio, bytes(datos)))
                DAVE["ok"] += 1
                return r
            except Exception as e:
                DAVE["error"] += 1
                DAVE["ultimo_error"] = f"{type(e).__name__}: {e}"[:200]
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


_QUIENES = re.compile(r"^qui[eé]n(?:es)?\s+(?:est[aá]n?|hay|anda|habla(?:n)?|me\s+escucha|m[aá]s\s+hay)\b", re.I)
_RECADO = re.compile(r"^(?:d[ií]le|d[ií]gale|d[ií]cele|d[ií]selo|av[ií]sale|cu[eé]ntale|escr[ií]bele|hazle\s+saber|m[aá]ndale(?:\s+a\s+decir)?)"
                     r"\s+(?:a\s+)?(.{1,40}?)\s*(?:\bque\b|:)\s*(.+)$", re.I | re.S)
_MAX_RECADO = 300


def recado(pedido: str):
    """«dile a Juan que llegue temprano» -> ('Juan', 'llegue temprano'); None si no es un recado."""
    m = _RECADO.match((pedido or "").strip())
    if not m:
        return None
    para, texto = m.group(1).strip(" ,.@"), " ".join(m.group(2).split())[:_MAX_RECADO]
    return (para, texto) if para and texto else None


def buscar_personas(miembros, nombre: str) -> list:
    """Las personas (no bots) cuyo usuario o apodo coincide con `nombre`: las exactas si las hay; si no, las que lo contienen."""
    q = norm(nombre.lstrip("@"))
    if not q:
        return []
    cand = [m for m in miembros if not getattr(m, "bot", False)]
    nombres = lambda m: [norm(getattr(m, a, "") or "") for a in ("name", "display_name", "global_name")]
    exactas = [m for m in cand if q in nombres(m)]
    return exactas or [m for m in cand if any(q in n for n in nombres(m))]


def lista_nombres(nombres) -> str:
    n = [x for x in nombres if x]
    return "nadie" if not n else n[0] if len(n) == 1 else ", ".join(n[:-1]) + " y " + n[-1]


def comando_voz(pedido: str):
    """('unirse', nombre_del_canal_o_'') / ('salir', '') / ('quienes', '') si la orden es unirse, salir o preguntar quién está
    en la llamada; si no, None."""
    pedido = (pedido or "").strip(" .,!¡¿?")
    if _QUIENES.match(norm(pedido)):
        return ("quienes", "")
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
        import logging
        class SoloCifrado(logging.Filter):                 # de lo detallado, solo lo del cifrado DAVE/MLS (y todo lo de WARNING para arriba)
            def filter(self, r):
                return r.levelno >= logging.WARNING or any(x in r.getMessage() for x in ("DAVE", "MLS", "dave"))
        for nombre, nivel in (("discord.ext.voice_recv", logging.WARNING), ("discord.voice_client", logging.WARNING),
                              ("discord.voice_state", logging.DEBUG), ("discord.gateway", logging.DEBUG)):
            lg = logging.getLogger(nombre)
            if not lg.handlers:                           # que los errores de audio y de cifrado se vean en la consola de Jarvis
                h = logging.StreamHandler()
                h.setFormatter(logging.Formatter("[discord-voz] %(name)s: %(message)s"))
                h.addFilter(SoloCifrado())
                lg.addHandler(h)
                lg.setLevel(nivel)
                lg.propagate = False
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
        _en_llamada.add(gid)

        def vaciar():
            n = caido = 0
            def informe():
                dave = vc._connection.dave_session if hasattr(vc, "_connection") else None
                print(f"[discord-voz] audio: {frases.paquetes} paquetes ({frases.con_voz} con voz) | cifrado DAVE: "
                      f"sesión={'lista' if getattr(dave, 'ready', False) else 'NO lista' if dave is not None else 'ninguna'}, "
                      f"descifrados={DAVE['ok']}, transiciones={DAVE['transiciones']}, errores={DAVE['error']}, sin sesión={DAVE['sin_sesion']}, "
                      f"sin usuario={DAVE['sin_usuario']}, audio corrupto={DAVE['opus_error']}, puedo cifrar={'sí' if self.cifrado_listo(vc) else 'NO'}"
                      + (f", último error: {DAVE['ultimo_error']}" if DAVE["ultimo_error"] else ""),
                      flush=True)
            while not parar.wait(0.3):
                frases.vaciar()
                n += 1
                caido = 0 if vc.is_connected() else caido + 1
                if caido >= 30:                           # ~9 s desconectado (me sacaron o se cayó): el PC vuelve a escuchar
                    _en_llamada.discard(gid)
                    self.activas.pop(gid, None)
                    print("[discord-voz] me desconectaron de la llamada.", flush=True)
                    return
                if n in (33, 100) or n % 200 == 0:        # a los ~10 s, ~30 s y luego cada minuto: ¿llega audio?
                    informe()
        threading.Thread(target=vaciar, daemon=True, name="discord-voz-silencios").start()
        asyncio.create_task(self.saludar(gid))                # prueba de que sé hablar (cuando el cifrado esté listo)
        return (f"Entré a «{canal_voz.name}». Escucho lo que empiece con «Jarvis». Ojo: para saberlo, el audio del canal se transcribe "
                "con el reconocedor de Google; no se guarda. Mientras esté en la llamada, el Jarvis del PC no escucha tu micrófono.")

    async def salir(self, servidor_id) -> str:
        s = self.activas.pop(servidor_id, None)
        if not s:
            return "No estoy en ninguna llamada."
        s["parar"].set()
        _en_llamada.discard(servidor_id)
        await s["vc"].disconnect(force=True)
        return "Salí de la llamada."

    def _frase(self, gid, uid, pcm):
        """Hilo: transcribe lo que dijo `uid`; si empieza con «Jarvis», lo atiende como a cualquier mensaje."""
        s = self.activas.get(gid)
        if not s:
            return
        try:
            oido = transcribir(pcm)
            pedido = inicio_orden(oido)
        except Exception as e:
            print(f"[discord-voz] no pude transcribir ({type(e).__name__})", flush=True)
            return
        if pedido is None:
            return                                        # no empezó con «Jarvis»: se descarta sin guardarse
        print(f"[discord-voz] oí: «{oido}»", flush=True)
        asyncio.run_coroutine_threadsafe(self.pitar(gid), self.bucle)
        guild = s["vc"].guild
        miembro = guild.get_member(uid) or self.cliente.get_user(uid)
        usuario = getattr(miembro, "name", "") or "alguien"
        nombre = getattr(miembro, "display_name", "") or usuario
        texto = ("jarvis " + pedido)
        gente = self.presentes(gid)
        destino = self.destino_voz(gid, s["texto"])
        cmd = comando_voz(pedido)
        if cmd and cmd[0] == "salir":                       # «jarvis, sal de la llamada» (por voz): lo puede pedir cualquiera
            async def adios():
                await self.hablar(gid, "Hasta luego.")
                await self.salir(gid)
            asyncio.run_coroutine_threadsafe(adios(), self.bucle)
            return
        if cmd and cmd[0] == "quienes":
            envios = [(destino, f"{nombre}, te oigo. En la llamada estamos: {lista_nombres(gente)}.")]
        else:
            envios = self.atendedor.atender(uid, usuario, False, texto, destino, nombre=nombre)
            if len(gente) > 1:                            # con varias personas, se dirige por su nombre a quien le habló
                envios = [(d, f"{nombre}, {t}" if d is destino else t) for d, t in envios]
        asyncio.run_coroutine_threadsafe(self.despachar(envios, s["texto"]), self.bucle)

    def canal_de(self, gid):
        """El canal de voz donde estoy en ese servidor, o None."""
        s = self.activas.get(gid)
        return getattr(s["vc"], "channel", None) if s else None

    def presentes(self, gid) -> list:
        """Nombres de las personas (no bots) que están en la llamada."""
        canal = self.canal_de(gid)
        return [m.display_name for m in getattr(canal, "members", []) if not getattr(m, "bot", False)]

    @staticmethod
    def cifrado_listo(vc) -> bool:
        con = getattr(vc, "_connection", None)
        return bool(getattr(con, "can_encrypt", True))

    async def esperar_cifrado(self, servidor_id, segundos: float = 15) -> bool:
        """Espera a que Discord termine de montar el cifrado de la llamada (sin él, el audio que envío no lo oye nadie)."""
        fin = time.monotonic() + segundos
        while time.monotonic() < fin:
            s = self.activas.get(servidor_id)
            if not s:
                return False
            if self.cifrado_listo(s["vc"]):
                return True
            await asyncio.sleep(0.25)
        return False

    async def saludar(self, servidor_id):
        if await self.esperar_cifrado(servidor_id):
            await self.hablar(servidor_id, "Hola, soy Jarvis. Dime Jarvis y tu orden.")
            return
        s = self.activas.get(servidor_id)
        if s:
            try:
                version = __import__("davey").__version__
            except Exception:
                version = "no instalada"
            await s["texto"].send("No logré montar el cifrado de la llamada (DAVE), así que no me oirían ni te oiría. "
                                  f"Mi librería de cifrado: davey {version}. Actualiza con "
                                  "`pip install -U discord.py discord-ext-voice-recv davey`, reinicia Jarvis y mira la consola.")

    async def pitar(self, servidor_id):
        """Bip de «te oí» (no espera a que termine de hablar otra cosa)."""
        import discord
        s = self.activas.get(servidor_id)
        if not s or not s["vc"].is_connected() or s["vc"].is_playing() or not self.cifrado_listo(s["vc"]):
            return
        datos = pitido()

        class Bip(discord.AudioSource):
            def __init__(self):
                self.f = io.BytesIO(datos)

            def read(self):
                b = self.f.read(_BLOQUE)
                return b.ljust(_BLOQUE, b"\x00") if b else b""

            def is_opus(self):
                return False
        s["vc"].play(Bip())

    async def hablar(self, servidor_id, texto: str):
        import discord
        s = self.activas.get(servidor_id)
        if not s or not texto.strip():
            return
        try:
            pcm = await asyncio.to_thread(sintetizar, texto)
        except Exception as e:
            print(f"[discord-voz] no pude sintetizar la voz: {type(e).__name__}: {e}", flush=True)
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
        if not await self.esperar_cifrado(servidor_id, 10):
            await s["texto"].send("(No pude hablar en la llamada: el cifrado de Discord no está listo. Te lo dejo escrito.)")
            return
        async with s["lock"]:
            vc = s["vc"]
            if not vc.is_connected():
                return
            while vc.is_playing():                        # espera a que termine el bip
                await asyncio.sleep(0.05)
            vc.play(Fuente())
            while vc.is_playing():
                await asyncio.sleep(0.1)
