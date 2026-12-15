"""Jarvis en el celular: le escribes (o le mandas una nota de voz) por Telegram y él lo hace en tu PC.

Reutiliza el mismo bot de los avisos (TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID en .env). Seguridad:
- Solo obedece al chat TELEGRAM_CHAT_ID (el tuyo). Cualquier otro se ignora sin responder.
- Al arrancar descarta los mensajes viejos pendientes, para no ejecutar órdenes de hace horas.
- Solo sale a internet a api.telegram.org (sondeo largo): no abre puertos en tu PC ni en tu router.
Notas de voz: necesitan ffmpeg instalado (winget install Gyan.FFmpeg). Sin ffmpeg, Jarvis te lo dice y sigues con texto.
Comandos: /captura (foto de la pantalla del PC), /celular (foto de la pantalla del celular), /ayuda.
"""
import io, json, os, re, subprocess, tempfile, threading, time
import requests
import config

_LIMITE = 4000   # Telegram admite 4096 caracteres por mensaje


def _trozos(texto: str, n: int = _LIMITE):
    texto = texto or ""
    while len(texto) > n:
        corte = texto.rfind("\n", 0, n)
        corte = corte if corte > n // 2 else n
        yield texto[:corte]
        texto = texto[corte:].lstrip("\n")
    if texto.strip():
        yield texto


_AGREGAR = re.compile(r"^\s*/?agr[eé]g(?:a|ame|ar|uen)\b(?:\s+(?:un\s+|el\s+)?(?:contacto|whats\s?app))*\s*(?:de\s+whats\s?app)?\s*[:,]?\s*(.*)$", re.I | re.S)
_NUM_NOMBRE = re.compile(r"^\s*(\+?[\d][\d\s().]{6,18}\d)\s*[-–—]\s*(\S.{0,59})\s*$", re.S)


class BotTelegram:
    def __init__(self, responder, escribir=lambda quien, texto: None, token=None, chat_id=None,
                 api=None, transcribir=None, captura=None):
        self.responder = responder                       # brain.responder
        self.escribir = escribir                         # al chat de la ventana de Jarvis (registro de lo pedido desde el celular)
        self.token = token if token is not None else getattr(config, "TELEGRAM_BOT_TOKEN", "")
        self.chat_id = str(chat_id if chat_id is not None else getattr(config, "TELEGRAM_CHAT_ID", "")).strip()
        self._api_fn = api                               # para pruebas
        self._transcribir = transcribir or self._transcribir_voz
        self._captura = captura or self._tomar_captura
        self._offset = None
        self._parar = threading.Event()
        self._lock = threading.Lock()                    # una orden a la vez, como cuando hablas
        self._esperando_contacto = False
        self._avisado = set()

    # ---------- Telegram ----------
    def _api(self, metodo: str, http_timeout: int = 15, **datos):
        """`timeout` dentro de **datos es el sondeo largo de Telegram; `http_timeout` es la espera de la conexión."""
        if self._api_fn:
            return self._api_fn(metodo, **datos)
        r = requests.post(f"https://api.telegram.org/bot{self.token}/{metodo}", json=datos, timeout=http_timeout)
        r.raise_for_status()
        return r.json()

    def _enviar(self, texto: str):
        for t in _trozos(texto):
            self._api("sendMessage", chat_id=self.chat_id, text=t)

    def _autorizado(self, msg: dict) -> bool:
        if not self.chat_id:
            return False
        chat = str((msg.get("chat") or {}).get("id", ""))
        quien = str((msg.get("from") or {}).get("id", ""))
        return chat == self.chat_id and quien == self.chat_id   # chat privado contigo; no vale un grupo

    # ---------- mensajes ----------
    def atender(self, msg: dict):
        """Procesa un mensaje de Telegram. Devuelve True si lo atendió."""
        if not self._autorizado(msg):
            chat = (msg.get("chat") or {}).get("id")
            if not self.chat_id and chat not in self._avisado:
                self._avisado.add(chat)
                self.escribir("Jarvis", f"Alguien escribió al bot desde el chat {chat}. Si eres tú, pon TELEGRAM_CHAT_ID={chat} "
                                        "en .env y reinicia Jarvis.")
            return False
        texto = (msg.get("text") or "").strip()
        try:
            doc = msg.get("document")
            if doc:
                if (doc.get("file_name") or "").lower() == "token.json":
                    self._importar_token_google(doc, msg)
                else:
                    self._importar_contactos(doc)
                return True
            if msg.get("voice") or msg.get("audio"):
                self._api("sendChatAction", chat_id=self.chat_id, action="typing")
                texto = self._transcribir(msg.get("voice") or msg.get("audio"))
                if not texto:
                    self._enviar("No te entendí la nota de voz. Intenta de nuevo o escríbelo.")
                    return True
                self._enviar(f"Entendí: «{texto}»")
            if not texto:
                return False
            if self._agregar_contacto(texto):
                return True
            if texto.lower().split("@")[0] in ("/start", "/ayuda", "/help"):
                self._enviar("Soy Jarvis. Escríbeme lo que quieras que haga en tu PC o mándame una nota de voz. "
                             "/captura te manda una foto de la pantalla del PC y /celular la del celular.")
                return True
            if texto.lower().split("@")[0] in ("/captura", "captura", "captura de pantalla"):
                self._enviar_captura()
                return True
            if texto.lower().split("@")[0] == "/celular":
                self._enviar_captura(self._captura_celular, "No pude capturar el celular: ¿está conectado por ADB? (dime «estado del celular»)")
                return True
            self._api("sendChatAction", chat_id=self.chat_id, action="typing")
            self.escribir("Tú (celular)", texto)
            with self._lock:
                salida = self.responder(texto)
            self.escribir("Jarvis", salida)
            self._enviar(salida or "Listo.")
        except Exception as e:
            try:
                self._enviar(f"Algo falló: {type(e).__name__}")   # sin str(e): podría traer la URL con el token
            except Exception:
                pass
        return True

    def _enviar_captura(self, fuente=None, error="No pude tomar la captura de pantalla."):
        datos = (fuente or self._captura)()
        if not datos:
            self._enviar(error)
            return
        if self._api_fn:
            self._api("sendPhoto", chat_id=self.chat_id, foto=len(datos))
            return
        r = requests.post(f"https://api.telegram.org/bot{self.token}/sendPhoto", timeout=30,
                          data={"chat_id": self.chat_id}, files={"photo": ("pantalla.jpg", datos, "image/jpeg")})
        r.raise_for_status()

    @staticmethod
    def _captura_celular():
        import tools_celular
        return tools_celular.captura_jpeg()

    @staticmethod
    def _tomar_captura():
        try:
            from PIL import ImageGrab
            img = ImageGrab.grab(all_screens=True)
            img.thumbnail((1920, 1920))
            b = io.BytesIO()
            img.convert("RGB").save(b, format="JPEG", quality=80)
            return b.getvalue()
        except Exception:
            return None

    def _agregar_contacto(self, texto: str) -> bool:
        """«agrégame WhatsApp» y luego «300 1234567-Mamá» (o todo junto). Guarda el número sin pasar por el modelo."""
        m = _AGREGAR.match(texto)
        if m:
            resto = m.group(1).strip()
            if not resto:
                self._esperando_contacto = True
                self._enviar("Dime el número, un guion y el nombre. Ejemplo: 300 1234567-Mamá")
                return True
            if not _NUM_NOMBRE.match(resto):
                self._esperando_contacto = False
                if re.match(r"\+?\d", resto):
                    self._enviar("El número no parece válido o falta el guion. Ejemplo: 300 1234567-Mamá")
                    return True
                return False                        # «agrega un recordatorio…» y similares siguen su camino normal
        else:
            resto = texto.strip()
            if not (self._esperando_contacto and _NUM_NOMBRE.match(resto)):
                self._esperando_contacto = False
                return False
        self._esperando_contacto = False
        n = _NUM_NOMBRE.match(resto)
        import contactos
        ok, msg = contactos.agregar(n.group(2), n.group(1))
        if ok:
            msg += " Ya puedes decirme «escríbele a " + n.group(2).strip() + "»."
        self._enviar(msg)
        return True

    def _importar_token_google(self, doc: dict, msg: dict):
        """Recibe el token.json de Google del PC (autorización de Gmail/Calendar/Drive), lo guarda solo para este dispositivo
        y borra el mensaje del chat para que el archivo no se quede en Telegram."""
        if (doc.get("file_size") or 0) > 20_000:
            self._enviar("Ese token.json es demasiado grande; no parece el correcto.")
            return
        info = self._api("getFile", file_id=doc["file_id"])["result"]
        r = requests.get(f"https://api.telegram.org/file/bot{self.token}/{info['file_path']}", timeout=30)
        r.raise_for_status()
        try:
            d = json.loads(r.content.decode("utf-8-sig"))
            if not all(isinstance(d.get(k), str) and d[k] for k in ("refresh_token", "client_id", "client_secret")):
                raise ValueError
        except (ValueError, UnicodeDecodeError):
            self._enviar("Ese archivo no es un token.json de Google válido (le falta refresh_token, client_id o client_secret).")
            return
        import google_movil
        google_movil.TOKEN.write_text(json.dumps(d), encoding="utf-8")
        try:
            os.chmod(google_movil.TOKEN, 0o600)
        except OSError:
            pass
        google_movil._acceso.update(token="", hasta=0.0)
        borrado = False
        try:
            self._api("deleteMessage", chat_id=self.chat_id, message_id=msg.get("message_id"))
            borrado = True
        except Exception:
            pass
        self._enviar("Listo, ya tengo acceso a tu Gmail, Calendario y Drive en este dispositivo. "
                     + ("Borré el archivo del chat. " if borrado else "Borra tú el archivo token.json de este chat (da acceso a tu correo). ")
                     + "Prueba: «Martín, ¿qué correos tengo sin leer?»")

    def _importar_contactos(self, doc: dict):
        """Si mandas tu contactos.json como archivo, lo mezcla con la libreta de este dispositivo (así el celular conoce tus contactos del PC)."""
        nombre = (doc.get("file_name") or "").lower()
        if not nombre.endswith(".json") or (doc.get("file_size") or 0) > 500_000:
            self._enviar("Solo sé importar un archivo contactos.json (máx. 500 KB).")
            return
        info = self._api("getFile", file_id=doc["file_id"])["result"]
        r = requests.get(f"https://api.telegram.org/file/bot{self.token}/{info['file_path']}", timeout=30)
        r.raise_for_status()
        import contactos
        try:
            nuevos, act = contactos.importar(r.content.decode("utf-8-sig"))
        except (ValueError, UnicodeDecodeError) as e:
            self._enviar(f"No pude importar: {e}")
            return
        self._enviar(f"Contactos importados: {nuevos} nuevos y {act} actualizados. Ya puedo escribirles desde aquí.")

    def _transcribir_voz(self, archivo: dict) -> str:
        """Descarga la nota de voz (OGG/Opus), la pasa a WAV con ffmpeg y la transcribe con el mismo reconocedor de la voz."""
        try:
            info = self._api("getFile", file_id=archivo["file_id"])["result"]
            r = requests.get(f"https://api.telegram.org/file/bot{self.token}/{info['file_path']}", timeout=30)
            r.raise_for_status()
            with tempfile.TemporaryDirectory() as d:
                ogg, wav = os.path.join(d, "n.ogg"), os.path.join(d, "n.wav")
                with open(ogg, "wb") as f:
                    f.write(r.content)
                try:
                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", ogg, "-ar", "16000", "-ac", "1", wav],
                                   check=True, timeout=60)
                except FileNotFoundError:
                    self._enviar("Para entender notas de voz instala ffmpeg: winget install Gyan.FFmpeg (y reinicia Jarvis). "
                                 "Mientras tanto, escríbeme.")
                    return ""
                import speech_recognition as sr
                rec = sr.Recognizer()
                with sr.AudioFile(wav) as fuente:
                    audio = rec.record(fuente)
                return rec.recognize_google(audio, language=config.LANG).strip()
        except Exception:
            return ""

    # ---------- bucle ----------
    def _sondear(self):
        datos = {"timeout": 25, "allowed_updates": ["message"]}
        if self._offset is not None:
            datos["offset"] = self._offset
        res = self._api("getUpdates", http_timeout=40, **datos)
        for u in res.get("result", []):
            self._offset = u["update_id"] + 1
            if u.get("message"):
                threading.Thread(target=self.atender, args=(u["message"],), daemon=True).start()

    def _descartar_pendientes(self):
        """Ignora todo lo que llegó mientras Jarvis estaba apagado."""
        try:
            res = self._api("getUpdates", offset=-1, timeout=0)
            r = res.get("result", [])
            if r:
                self._offset = r[-1]["update_id"] + 1
        except Exception:
            pass

    def correr(self):
        self._descartar_pendientes()
        espera, ultimo = 2, None
        while not self._parar.is_set():
            try:
                self._sondear()
                espera, ultimo = 2, None
            except Exception as e:
                cod = getattr(getattr(e, "response", None), "status_code", None)
                clave = cod or type(e).__name__
                if clave != ultimo:          # se avisa una vez por tipo de problema (nunca se muestra la URL: lleva el token)
                    ultimo = clave
                    ayuda = {401: ": el token es incorrecto, revisa TELEGRAM_BOT_TOKEN en .env",
                             404: ": el token es incorrecto, revisa TELEGRAM_BOT_TOKEN en .env",
                             409: ": otro programa está usando este bot a la vez (¿Jarvis abierto dos veces?)"}.get(cod, "")
                    print(f"[telegram] problema ({clave}){ayuda}", flush=True)
                self._parar.wait(espera)
                espera = min(espera * 2, 60)

    def parar(self):
        self._parar.set()


def disponible() -> bool:
    return bool(getattr(config, "TELEGRAM_CONTROL", True) and getattr(config, "TELEGRAM_BOT_TOKEN", ""))


def iniciar(responder, escribir=lambda q, t: None):
    """Arranca el control por celular en un hilo. Devuelve el bot, o None si no hay token de Telegram."""
    if not disponible():
        return None
    bot = BotTelegram(responder, escribir)
    threading.Thread(target=bot.correr, daemon=True, name="telegram-jarvis").start()
    return bot
