"""Micrófono continuo SIN pitidos para Jarvis Móvil (Termux).

En vez del reconocedor de Android (que pita cada vez que empieza a escuchar), el micrófono queda abierto de forma
continua con PulseAudio (`pkg install pulseaudio`) y Jarvis detecta solo cuándo hay voz: cuando hablas, guarda ese
fragmento; cuando te callas (0,8 s), lo manda a transcribir con Whisper de Groq (gratis); si no hay voz, no hace nada.
Sin pitidos y sin cortar palabras. Privacidad: lo que se oiga como voz de menos de 8 s se manda a Groq para saber si
empieza con la palabra clave; los fragmentos largos (conversaciones) se descartan SIN enviarlos.
"""
import array, collections, io, math, os, re, subprocess, tempfile, threading, time, wave
from collections import deque

import requests

import config

RATE = 16000
FRAME_MS = 100
FRAME_BYTES = RATE * 2 * FRAME_MS // 1000      # 3200 bytes = 100 ms de audio de 16 bits mono
FUENTE = "OpenSL_ES_source"


def rms(frame: bytes) -> float:
    """Volumen (raíz cuadrática media) de un fragmento de audio s16le."""
    n = len(frame) // 2
    if n == 0:
        return 0.0
    a = array.array("h")
    a.frombytes(frame[:n * 2])
    return math.sqrt(sum(x * x for x in a) / n)


class Segmentador:
    """Corta el audio continuo en frases: empieza cuando sube el volumen sobre el ruido de fondo y termina tras un silencio."""

    def __init__(self, umbral_min=None, silencio_fin_ms=None, max_ms=None, min_ms=500, preroll_ms=300, factor=2.5, min_voz_ms=400, min_ratio=0.4):
        self.umbral_min = umbral_min if umbral_min is not None else getattr(config, "VOZ_UMBRAL", 150)
        self.max_ms = max_ms if max_ms is not None else int(getattr(config, "VOZ_MAX_SEG", 8) * 1000)
        silencio_fin_ms = silencio_fin_ms or int(getattr(config, "VOZ_SILENCIO_MS", 550))   # tras ese silencio, la frase se da por terminada
        self.silencio_fin_ms, self.min_ms, self.factor = silencio_fin_ms, min_ms, factor
        self.min_voz_frames, self.min_ratio = max(1, min_voz_ms // FRAME_MS), min_ratio     # cuánta parte de la frase debe ser voz: descarta golpes y ruidos sueltos
        self.preroll = deque(maxlen=max(1, preroll_ms // FRAME_MS))
        self.floor = 80.0                       # ruido de fondo estimado; se ajusta solo
        self.nivel_max = 0.0                    # volumen más alto desde la última vez que se leyó (para el aviso de estado)
        self.reiniciar()

    def reiniciar(self):
        self.en_voz = False
        self.ignorando = False                  # frase demasiado larga: se descarta hasta que haya silencio
        self.buf = bytearray()
        self.frames = 0
        self.voz_frames = 0
        self.sil = 0
        self.preroll.clear()

    def feed(self, frame: bytes):
        """Recibe 100 ms de audio. Devuelve los bytes de una frase completa, o None."""
        nivel = rms(frame)
        self.nivel_max = max(self.nivel_max, nivel)
        voz = nivel >= max(self.umbral_min, self.floor * self.factor)
        if not self.en_voz:
            if voz:
                self.en_voz, self.buf, self.frames, self.sil, self.voz_frames = True, bytearray(b"".join(self.preroll)), 1, 0, 1
                self.buf += frame
                self.preroll.clear()
            else:
                self.floor = min(2000.0, 0.95 * self.floor + 0.05 * nivel)   # sigue el ruido de fondo
                self.preroll.append(frame)
            return None
        self.frames += 1
        self.sil = 0 if voz else self.sil + 1
        self.voz_frames += 1 if voz else 0
        if not self.ignorando:
            self.buf += frame
            if self.frames * FRAME_MS > self.max_ms:        # demasiado larga: no es una orden, es una conversación
                self.ignorando, self.buf = True, bytearray()
        else:
            # Si «habla» tanto rato puede ser ruido constante (un ventilador, la calle): aprende ese nivel como fondo,
            # con tope para no dejar de oírte después de una charla larga.
            self.floor = min(1000.0, 0.9 * self.floor + 0.1 * nivel)
        if self.sil * FRAME_MS >= self.silencio_fin_ms:
            util_frames = self.frames - self.sil
            ok = (not self.ignorando and util_frames * FRAME_MS >= self.min_ms and self.voz_frames >= self.min_voz_frames
                  and self.voz_frames / max(1, util_frames) >= self.min_ratio)
            # se recorta el silencio del final (menos segundos de audio que pagar al transcribir), dejando 100 ms
            seg = bytes(self.buf[:max(0, len(self.buf) - max(0, self.sil - 1) * FRAME_BYTES)]) if ok else None
            self.reiniciar()
            return seg
        return None


class LimiteRitmo:
    """Máximo de transcripciones por minuto (para no gastar de golpe el cupo gratis de Groq)."""

    def __init__(self, por_minuto=None, reloj=time.time):
        por_minuto = por_minuto or int(getattr(config, "VOZ_MAX_POR_MINUTO", 6))
        self.por_minuto, self.reloj, self.t = por_minuto, reloj, collections.deque()

    def permite(self) -> bool:
        ahora = self.reloj()
        while self.t and ahora - self.t[0] > 60:
            self.t.popleft()
        if len(self.t) >= self.por_minuto:
            return False
        self.t.append(ahora)
        return True


class Presupuesto:
    """Tope de segundos de audio que se mandan a transcribir por hora y por día (el cupo gratis de Groq es limitado)."""

    def __init__(self, hora=None, dia=None, reloj=time.time):
        self.hora = hora if hora is not None else int(getattr(config, "VOZ_PRESUPUESTO_HORA", 600))
        self.dia = dia if dia is not None else int(getattr(config, "VOZ_PRESUPUESTO_DIA", 3600))
        self.reloj, self.gastos = reloj, collections.deque()

    def _suma(self, ventana):
        ahora = self.reloj()
        return sum(s for t, s in self.gastos if ahora - t <= ventana)

    def permite(self, segundos: float) -> bool:
        ahora = self.reloj()
        while self.gastos and ahora - self.gastos[0][0] > 86400:
            self.gastos.popleft()
        if self._suma(3600) + segundos > self.hora or self._suma(86400) + segundos > self.dia:
            return False
        self.gastos.append((ahora, segundos))
        return True

    def usado_hora(self) -> float:
        return self._suma(3600)


def a_wav(pcm: bytes) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return b.getvalue()


_http = requests.Session()      # conexión reutilizada con Groq: la segunda frase ya no paga el saludo TLS


def _habla_real(r: dict) -> str:
    """Texto de la respuesta verbose_json de Whisper sin los trozos que parecen ruido (Whisper inventa frases con ruido o silencio)."""
    partes = []
    for seg in r.get("segments") or []:
        # Criterio de Whisper: silencio = (probabilidad de silencio alta Y poca confianza), o texto repetitivo. Antes se descartaba con
        # solo una de las dos y se perdían frases cortas como «Martín».
        if seg.get("no_speech_prob", 0) > 0.9 or (seg.get("no_speech_prob", 0) > 0.7 and seg.get("avg_logprob", 0) < -0.8) or seg.get("compression_ratio", 0) > 2.4:
            continue
        partes.append(seg.get("text", ""))
    return " ".join(p.strip() for p in partes).strip()


ultimo = {"error": ""}      # por qué la última transcripción no dio texto ('' = fue solo que no había voz)


def transcribir(pcm: bytes, nombre: str = "Martín") -> str:
    """Whisper de Groq, sin texto de ejemplo (con él inventaba «Martín, llama a mamá» al oír ruido). '' si falla o no era voz."""
    try:
        r = _http.post("https://api.groq.com/openai/v1/audio/transcriptions", timeout=30,
                          headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
                          data={"model": "whisper-large-v3-turbo", "language": "es", "response_format": "verbose_json",
                                "temperature": "0"},
                          files={"file": ("voz.wav", a_wav(pcm), "audio/wav")})
        ultimo["error"] = ""
        if r.status_code == 429:
            try:
                espera = float(r.headers.get("retry-after", 300))
            except (TypeError, ValueError, AttributeError):
                espera = 300.0
            ultimo["pausa_hasta"] = time.time() + min(max(espera, 60.0), 3600.0)      # no insistir mientras no haya cupo
        if r.status_code != 200:
            ultimo["error"] = {401: "la clave de Groq no sirve (revisa GROQ_API_KEY)", 429: "sin cupo de audio en Groq por ahora"}.get(
                r.status_code, f"Groq respondió {r.status_code}")
            return ""
        return _habla_real(r.json())
    except Exception as e:
        ultimo["error"] = "sin conexión con Groq" if isinstance(e, requests.RequestException) else f"error ({type(e).__name__})"
        return ""


def _binario_whisper() -> str:
    """Ruta del ejecutable de whisper.cpp (whisper-cli, o main en versiones viejas) y su modelo, o '' si no está instalado."""
    base = os.path.expanduser(getattr(config, "WHISPER_RUTA", "~/whisper.cpp"))
    for rel in ("build/bin/whisper-cli", "build/bin/main", "main"):
        ruta = os.path.join(base, rel)
        if os.path.isfile(ruta):
            return ruta
    return ""


def _modelo_whisper() -> str:
    base = os.path.expanduser(getattr(config, "WHISPER_RUTA", "~/whisper.cpp"))
    ruta = os.path.join(base, "models", getattr(config, "WHISPER_MODELO", "ggml-base.bin"))
    return ruta if os.path.isfile(ruta) else ""


def whisper_local_listo() -> bool:
    return bool(_binario_whisper() and _modelo_whisper())


_RUIDO_LOCAL = re.compile(r"\[[^\]]*\]|\([^)]*\)|♪+|(?i:subt[ií]tulos?[^.]*|gracias por ver[^.]*|amara\.org[^.]*)")


_servidor = {"proc": None, "puerto": 0, "malo": False}


def _binario_servidor() -> str:
    base = os.path.expanduser(getattr(config, "WHISPER_RUTA", "~/whisper.cpp"))
    for rel in ("build/bin/whisper-server", "server"):
        ruta = os.path.join(base, rel)
        if os.path.isfile(ruta):
            return ruta
    return ""


def iniciar_servidor_local(popen=subprocess.Popen, espera=time.sleep) -> bool:
    """Deja whisper.cpp cargado en memoria (whisper-server): cada frase ya no paga volver a leer el modelo (~0,5-1,5 s)."""
    if _servidor["proc"] and _servidor["proc"].poll() is None:
        return True
    binario, modelo = _binario_servidor(), _modelo_whisper()
    if _servidor["malo"] or not binario or not modelo or not getattr(config, "WHISPER_SERVIDOR", True):
        return False
    puerto = int(getattr(config, "WHISPER_PUERTO", 8178))
    try:
        _servidor["proc"] = popen([binario, "-m", modelo, "-l", "es", "-t", str(getattr(config, "WHISPER_HILOS", 4)), "-bs", "1", "-bo", "1",
                                   "--host", "127.0.0.1", "--port", str(puerto)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _servidor["puerto"] = puerto
        for _ in range(40):                                  # hasta ~8 s para que cargue el modelo
            espera(0.2)
            if _servidor["proc"].poll() is not None:
                break
            try:
                requests.get(f"http://127.0.0.1:{puerto}/", timeout=1)
                return True
            except requests.RequestException:
                continue
    except Exception:
        pass
    _servidor["malo"] = True                                # no insistir: se usa el modo normal (un proceso por frase)
    return False


def detener_servidor_local():
    p = _servidor.get("proc")
    if p and p.poll() is None:
        p.terminate()
    _servidor["proc"] = None


def _via_servidor(pcm: bytes) -> "str | None":
    if not (_servidor["proc"] and _servidor["proc"].poll() is None):
        return None
    try:
        r = _http.post(f"http://127.0.0.1:{_servidor['puerto']}/inference", timeout=getattr(config, "WHISPER_TIMEOUT", 25),
                       data={"response_format": "json", "temperature": "0", "language": "es"},
                       files={"file": ("voz.wav", a_wav(pcm), "audio/wav")})
        if r.status_code != 200:
            return None
        return r.json().get("text", "")
    except Exception:
        return None


def transcribir_local(pcm: bytes, nombre: str = "Martín", run=subprocess.run) -> str:
    """Transcribe en el propio celular con whisper.cpp (sin internet, sin cupo, sin pitidos). '' si falla o no era voz."""
    binario, modelo = _binario_whisper(), _modelo_whisper()
    rapido = _via_servidor(pcm) if binario else None
    if rapido is not None:
        ultimo["error"] = ""
        return " ".join(_RUIDO_LOCAL.sub(" ", rapido).split())
    if not binario or not modelo:
        ultimo["error"] = "whisper.cpp no está instalado (ejecuta movil/instalar_whisper.sh)"
        return ""
    ruta = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(a_wav(pcm))
            ruta = f.name
        r = run([binario, "-m", modelo, "-f", ruta, "-l", "es", "-nt", "-np", "-t", str(getattr(config, "WHISPER_HILOS", 4)), "-bs", "1", "-bo", "1", "-nf"],
                capture_output=True, text=True, timeout=getattr(config, "WHISPER_TIMEOUT", 25))
        ultimo["error"] = ""
        if r.returncode != 0:
            ultimo["error"] = f"whisper.cpp falló (código {r.returncode})"
            return ""
        texto = _RUIDO_LOCAL.sub(" ", r.stdout or "")
        return " ".join(texto.split())
    except subprocess.TimeoutExpired:
        ultimo["error"] = "whisper.cpp tardó demasiado (usa un modelo más pequeño: ggml-tiny.bin)"
        return ""
    except Exception as e:
        ultimo["error"] = f"error ({type(e).__name__})"
        return ""
    finally:
        if ruta:
            try:
                os.remove(ruta)
            except OSError:
                pass


def preparar(run=subprocess.run, espera=time.sleep):
    """Deja PulseAudio con el micrófono listo. Devuelve (fuente, '') o (None, motivo)."""
    def r(*a):
        return run(list(a), capture_output=True, text=True, timeout=20)
    try:
        if r("pulseaudio", "--check").returncode != 0:
            r("pulseaudio", "--start", "--exit-idle-time=-1")
            espera(1.5)
        fuentes = r("pactl", "list", "short", "sources").stdout or ""
        if FUENTE not in fuentes:
            r("pactl", "load-module", "module-sles-source")
            fuentes = r("pactl", "list", "short", "sources").stdout or ""
    except FileNotFoundError:
        return None, "Falta PulseAudio: escribe `pkg install pulseaudio` en Termux."
    except Exception as e:
        return None, f"No pude preparar el micrófono ({type(e).__name__})."
    if FUENTE not in fuentes:
        return None, "Este celular no dejó abrir el micrófono con PulseAudio."
    return FUENTE, ""


def frames(parar, fuente=FUENTE, popen=subprocess.Popen):
    """Audio del micrófono en trozos de 100 ms, hasta que `parar` se active."""
    p = popen(["parec", f"--device={fuente}", "--format=s16le", f"--rate={RATE}", "--channels=1", "--latency-msec=50"],
              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while not parar.is_set():
            datos = p.stdout.read(FRAME_BYTES)
            if len(datos) < FRAME_BYTES:
                break
            yield datos
    finally:
        try:
            p.terminate()
        except Exception:
            pass
