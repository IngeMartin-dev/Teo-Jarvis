"""Voz: escucha con palabra clave + síntesis de voz.

Modo estricto (por defecto, CONVERSACION_CONTINUA = False): CADA orden debe empezar con «Jarvis». Lo que se oiga sin esa
palabra se ignora (llamadas, reuniones, charlas). Única excepción, de una sola frase y pocos segundos (SEGUIMIENTO_SEG):
después de un «Jarvis» solo, o de una pregunta que Jarvis te haga a ti.
Modo continuo (CONVERSACION_CONTINUA = True): «Hola Jarvis» una vez y sigue escuchando hasta «adiós Jarvis» / «eso es todo».
Mientras habla o piensa no escucha, para no oírse a sí mismo.
"""
import re, threading, time, wave
from pathlib import Path
import tempfile
import config

try:
    import speech_recognition as sr
    import pyttsx3
    OK = True
except ImportError:
    OK = False

ocupado = threading.Event()      # activo mientras Jarvis piensa o habla
conversando = threading.Event()  # activo en modo conversación
en_llamada = threading.Event()   # activo mientras hay una llamada de WhatsApp en curso: Jarvis no habla en voz alta
on_estado = lambda estado: None  # lo asigna main.py: "reposo" | "escuchando" | "pensando" | "hablando"
_lock = threading.Lock()
_WAKE = re.compile(config.WAKE_REGEX, re.I)


def set_estado(e: str):
    try:
        on_estado(e)
    except Exception:
        pass


def hablar(texto: str):
    """Habla en voz alta y espera a terminar."""
    if not (OK and config.VOICE_ENABLED) or en_llamada.is_set():
        return
    texto = re.sub(r"[*_`#]+", "", texto)[:500]
    with _lock:
        set_estado("hablando")
        try:
            if not _decir_moderna(texto):
                motor = pyttsx3.init()
                motor.setProperty("rate", config.VOICE_RATE)
                _poner_voz(motor)
                motor.say(texto)
                motor.runAndWait()
        except Exception:
            pass
        time.sleep(0.4)  # deja que se apague el eco antes de volver a escuchar


def _dispositivos_salida(parte: str) -> list:
    """Índices de TODOS los dispositivos de salida cuyo nombre contiene `parte` (p. ej. «CABLE Input»). Windows lista el
    mismo cable una vez por cada API de audio (MME, DirectSound, WASAPI...); se ordenan para probar primero MME."""
    import sounddevice as sd
    parte = parte.lower()
    try:
        apis = [a["name"] for a in sd.query_hostapis()]
    except Exception:
        apis = []
    orden = {"MME": 0, "Windows DirectSound": 1, "Windows WASAPI": 2}
    res = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_output_channels"] > 0 and parte in d["name"].lower():
            api = apis[d["hostapi"]] if apis and d.get("hostapi") is not None and d["hostapi"] < len(apis) else ""
            res.append((orden.get(api, 9), i, d["name"], api))
    res.sort()
    return res


def _dispositivo_salida(parte: str):
    """Compatibilidad: el primer dispositivo que coincide, o None."""
    try:
        d = _dispositivos_salida(parte)
    except Exception:
        return None
    return d[0][1] if d else None


def _subir_volumen_propio_directo() -> str:
    """Pone en 100 % y sin silencio TODAS las sesiones de audio de este programa, en todos los dispositivos de salida.
    El mezclador de Windows guarda un volumen por aplicación (a veces queda en 1 y no deja subirlo a mano). Necesita
    pycaw (opcional); si no está, solo lo anota. Nunca lanza errores."""
    try:
        import os
        from comtypes import CLSCTX_ALL
        from ctypes import POINTER, cast
        from pycaw.pycaw import AudioUtilities, IAudioSessionManager2, IAudioSessionControl2, ISimpleAudioVolume
        pid, cambios = os.getpid(), []
        enumerador = AudioUtilities.GetDeviceEnumerator()
        dispositivos = enumerador.EnumAudioEndpoints(0, 1)   # 0 = salidas, 1 = activos
        for i in range(dispositivos.GetCount()):
            try:
                dev = dispositivos.Item(i)
                gestor = cast(dev.Activate(IAudioSessionManager2._iid_, CLSCTX_ALL, None), POINTER(IAudioSessionManager2))
                sesiones = gestor.GetSessionEnumerator()
                for j in range(sesiones.GetCount()):
                    ctl = sesiones.GetSession(j)
                    if ctl.QueryInterface(IAudioSessionControl2).GetProcessId() != pid:
                        continue
                    vol = ctl.QueryInterface(ISimpleAudioVolume)
                    antes, mudo = vol.GetMasterVolume(), vol.GetMute()
                    if antes < 0.99 or mudo:
                        vol.SetMasterVolume(1.0, None)
                        vol.SetMute(0, None)
                        cambios.append(f"dispositivo {i}: volumen {antes:.2f}{' (silenciado)' if mudo else ''} -> 1.00")
            except Exception as e:
                _log(f"volumen: dispositivo {i} no se pudo revisar ({type(e).__name__}: {e})")
        return "; ".join(cambios) or "sin cambios (ya estaba al máximo)"
    except ImportError:
        return "pycaw no está instalado (pip install pycaw); no puedo corregir el volumen"
    except Exception as e:
        return f"no pude corregir el volumen: {type(e).__name__}: {e}"


def _subir_volumen_propio() -> str:
    """Como _subir_volumen_propio_directo, pero en un hilo aparte con COM propio y límite de 4 s: si Windows se atasca
    con el audio, Jarvis no se congela."""
    res = {}

    def tarea():
        try:
            import comtypes
            comtypes.CoInitialize()
            try:
                res["v"] = _subir_volumen_propio_directo()
            finally:
                import gc
                gc.collect()               # suelta los objetos COM antes de cerrar COM en este mismo hilo
                comtypes.CoUninitialize()
        except Exception as e:
            res["v"] = f"no pude corregir el volumen: {type(e).__name__}: {e}"

    h = threading.Thread(target=tarea, daemon=True, name="volumen-jarvis")
    h.start()
    h.join(4)
    return res.get("v", "el ajuste de volumen tardó demasiado; lo dejo así")


def _con_ganancia(datos: bytes, ganancia: float) -> bytes:
    """Sube el volumen de audio de 16 bits (recortando para no distorsionar). ganancia 1 = igual."""
    if not ganancia or abs(ganancia - 1.0) < 0.01:
        return datos
    import array
    a = array.array("h")
    a.frombytes(datos[: len(datos) - len(datos) % 2])
    g = max(0.1, min(float(ganancia), 6.0))
    for i, v in enumerate(a):
        a[i] = max(-32768, min(32767, int(v * g)))
    return a.tobytes()


def _log(msg: str):
    try:
        import registro
        registro.escribir("voz: " + msg)
    except Exception:
        pass


_voz_avisada = set()


def _sin_tildes(x: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", x.lower()) if unicodedata.category(c) != "Mn")


def _poner_voz(motor):
    """Elige la voz de Windows: la de config.VOICE_NAME (parte del nombre o del id, sin importar mayúsculas ni tildes) si existe;
    si no, la primera en español."""
    voces = motor.getProperty("voices")
    quiero = _sin_tildes((getattr(config, "VOICE_NAME", "") or "").strip())
    if quiero:
        for v in voces:
            if quiero in _sin_tildes(v.name) or quiero in _sin_tildes(v.id):
                motor.setProperty("voice", v.id)
                return
        if quiero not in _voz_avisada and not _usar_moderna():                    # una sola vez: así se sabe por qué no suena la elegida
            _voz_avisada.add(quiero)
            aviso = f"VOICE_NAME={config.VOICE_NAME!r} no está entre las voces que ve Jarvis: " + "; ".join(v.name for v in voces)
            _log(aviso)
            print("[voz] " + aviso, flush=True)
    for v in voces:
        if "spanish" in v.name.lower() or "_es-" in v.id.lower():
            motor.setProperty("voice", v.id)
            return


_moderna_ok = {}   # VOICE_NAME -> True/False: ¿hay que usar el sintetizador moderno de Windows para esa voz?


def _usar_moderna() -> bool:
    """True si VOICE_NAME no es una voz clásica (SAPI5) pero sí una voz moderna de Windows (p. ej. Raul)."""
    nombre = (getattr(config, "VOICE_NAME", "") or "").strip()
    if not nombre:
        return False
    if nombre not in _moderna_ok:
        quiero, ok = _sin_tildes(nombre), False
        try:
            clasicas = pyttsx3.init().getProperty("voices")
            if not any(quiero in _sin_tildes(v.name) or quiero in _sin_tildes(v.id) for v in clasicas):
                import voz_moderna
                ok = voz_moderna.tiene(nombre)
                if ok:
                    _log(f"uso la voz moderna de Windows «{nombre}»")
                    print(f"[voz] Usando la voz moderna de Windows «{nombre}».", flush=True)
                elif voz_moderna.voces():
                    pass   # el aviso de _poner_voz ya dice qué voces hay
                else:
                    print("[voz] Para usar voces modernas de Windows (Raul...) instala:  pip install winrt-runtime "
                          "winrt-Windows.Foundation winrt-Windows.Media.SpeechSynthesis winrt-Windows.Storage.Streams", flush=True)
        except Exception as e:
            _log(f"voz moderna no disponible: {type(e).__name__}: {e}")
        _moderna_ok[nombre] = ok
    return _moderna_ok[nombre]


def _wav_moderna(texto: str, ruta) -> bool:
    """Genera el WAV con la voz moderna si toca; False si no toca o si falla (entonces se usa la clásica)."""
    if not _usar_moderna():
        return False
    try:
        import voz_moderna
        voz_moderna.sintetizar_wav(texto, ruta, config.VOICE_NAME, config.VOICE_RATE)
        return True
    except Exception as e:
        _log(f"voz moderna falló, uso la clásica: {type(e).__name__}: {e}")
        return False


def _decir_moderna(texto: str) -> bool:
    """Dice `texto` por los parlantes con la voz moderna si toca; False si no toca o falla."""
    if not _usar_moderna():
        return False
    ruta = Path(tempfile.gettempdir()) / "jarvis_voz_moderna.wav"
    try:
        if not _wav_moderna(texto, ruta):
            return False
        import winsound
        winsound.PlaySound(str(ruta), winsound.SND_FILENAME)
        return True
    except Exception as e:
        _log(f"no pude reproducir la voz moderna: {type(e).__name__}: {e}")
        return False
    finally:
        try:
            ruta.unlink()
        except OSError:
            pass


def _sintetizar_wav(texto: str, ruta) -> tuple:
    if not _wav_moderna(texto, ruta):
        motor = pyttsx3.init()
        motor.setProperty("rate", config.VOICE_RATE)
        _poner_voz(motor)
        motor.save_to_file(texto, str(ruta))
        motor.runAndWait()
    with wave.open(str(ruta), "rb") as w:
        datos, canales, tasa, ancho = w.readframes(w.getnframes()), w.getnchannels(), w.getframerate(), w.getsampwidth()
    if ancho != 2:
        raise RuntimeError(f"formato de audio no compatible ({ancho * 8} bits)")
    if not datos:
        raise RuntimeError("la voz generó un audio vacío")
    return datos, canales, tasa


def hablar_en_llamada(texto: str) -> str:
    """Habla DENTRO de una llamada. Si LLAMADA_AUDIO_SALIDA apunta a un cable de audio virtual (VB-CABLE), manda la voz
    allí para que quien llama la oiga; si no, o si falla, habla por los parlantes. Anota todo en el registro de llamadas
    y devuelve «cable» o «parlantes: <motivo>»."""
    if not (OK and config.VOICE_ENABLED):
        return "voz desactivada"
    texto = re.sub(r"[*_`#]+", "", texto)[:500]
    destino = getattr(config, "LLAMADA_AUDIO_SALIDA", "")
    if not destino:
        _log("LLAMADA_AUDIO_SALIDA vacío: hablo por los parlantes")
        _hablar_forzado(texto)
        return "parlantes: sin cable configurado"
    ruta, motivo = None, ""
    try:
        import sounddevice as sd
        candidatos = _dispositivos_salida(destino)
        _log(f"dispositivos de salida que coinciden con «{destino}»: {[(i, n, a) for _o, i, n, a in candidatos]}")
        if not candidatos:
            raise RuntimeError(f"no encuentro ninguna salida de audio llamada «{destino}» (¿instalaste VB-CABLE y reiniciaste?)")
        with _lock:
            set_estado("hablando")
            ruta = Path(tempfile.gettempdir()) / "jarvis_llamada.wav"
            datos, canales, tasa = _sintetizar_wav(texto, ruta)
            _log(f"audio generado: {len(datos)} bytes, {canales} canal(es), {tasa} Hz")
            datos = _con_ganancia(datos, getattr(config, "LLAMADA_GANANCIA", 2.0))
            silencio = b"\x00" * (int(tasa * 0.6) * canales * 2)   # el cable «despierta» y se come el principio
            datos = silencio + datos + silencio
            ultimo = ""
            for _o, i, nombre, api in candidatos:
                try:
                    with sd.RawOutputStream(samplerate=tasa, channels=canales, dtype="int16", device=i, latency="high") as salida:
                        _log("volumen de Jarvis: " + _subir_volumen_propio())   # la sesión de audio existe ya con el flujo abierto
                        salida.write(datos)
                    _log(f"reproducido por [{i}] {nombre} ({api})")
                    time.sleep(0.3)
                    return "cable"
                except Exception as e:
                    ultimo = f"[{i}] {nombre} ({api}): {type(e).__name__}: {e}"
                    _log("falló " + ultimo)
            raise RuntimeError("ningún dispositivo aceptó el audio; último error " + ultimo)
    except Exception as e:
        motivo = str(e)
        _log(f"no pude hablar por «{destino}»: {type(e).__name__}: {e}; uso los parlantes")
        print(f"[voz] No pude hablar por «{destino}» ({e}); uso los parlantes.")
    finally:
        if ruta is not None:
            try:
                ruta.unlink()
            except OSError:
                pass
    _hablar_forzado(texto)
    return "parlantes: " + motivo


def _hablar_forzado(texto: str):
    """Como hablar(), pero también durante una llamada."""
    with _lock:
        set_estado("hablando")
        try:
            if not _decir_moderna(texto):
                motor = pyttsx3.init()
                motor.setProperty("rate", config.VOICE_RATE)
                _poner_voz(motor)
                motor.say(texto)
                motor.runAndWait()
        except Exception:
            pass
        time.sleep(0.4)


def _es_fin(t: str) -> bool:
    return any(f in t for f in config.END_PHRASES)


_armado_hasta = 0.0   # hasta cuándo se acepta UNA frase sin «Jarvis» (solo modo estricto)


def armar(segundos=None):
    """Abre la ventana de una sola frase sin «Jarvis» (tras un «Jarvis» solo o una pregunta de Jarvis)."""
    global _armado_hasta
    seg = config.SEGUIMIENTO_SEG if segundos is None else segundos
    _armado_hasta = time.time() + seg if (seg and not config.CONVERSACION_CONTINUA) else 0.0


def desarmar():
    global _armado_hasta
    _armado_hasta = 0.0


def armado() -> bool:
    return time.time() < _armado_hasta


def clasificar(texto: str, conversando_: bool = False, armado_: bool = False, wake=None):
    """Decide qué hacer con una frase oída. Devuelve (accion, comando):
    «ignorar» (no se dirigía a Jarvis), «fin» (despedida), «solo_clave» (dijo solo «Jarvis») o «comando» (+ la orden).
    `wake`: otra palabra clave (expresión regular compilada), por ejemplo la del celular."""
    m = (wake or _WAKE).match(texto)
    if config.CONVERSACION_CONTINUA and conversando_:
        if _es_fin(texto):
            return "fin", ""
        return ("comando", texto[m.end():].strip(" ,.") if m else texto)
    if not m and not armado_:
        return "ignorar", ""
    if m and _es_fin(texto):
        return "fin", ""
    comando = texto[m.end():].strip(" ,.") if m else texto
    if comando:
        return "comando", comando
    return "solo_clave", ""


def escuchar_en_bucle(al_oir_comando, activo=lambda: True, atajo=None):
    """atajo(texto) -> True si ya se atendió esa frase (p. ej. «contesta» durante una llamada) y no hay que procesarla."""
    if not OK:
        return
    rec = sr.Recognizer()
    rec.dynamic_energy_threshold = True
    rec.pause_threshold = 1.0
    mic = sr.Microphone()
    with mic as fuente:
        rec.adjust_for_ambient_noise(fuente, duration=1)
    ultimo = time.time()
    while True:
        if not activo():
            conversando.clear(); set_estado("reposo"); time.sleep(0.3); continue
        if ocupado.is_set():
            ultimo = time.time(); time.sleep(0.15); continue
        if conversando.is_set() and config.CONVERSATION_TIMEOUT and time.time() - ultimo > config.CONVERSATION_TIMEOUT:
            conversando.clear()
        set_estado("escuchando" if conversando.is_set() else "reposo")
        try:
            with mic as fuente:
                audio = rec.listen(fuente, timeout=4, phrase_time_limit=15)
            texto = rec.recognize_google(audio, language=config.LANG).lower().strip()
        except Exception:   # silencio, no entendió, o sin internet
            continue
        ultimo = time.time()
        if re.search(r"\bllam", texto):       # para diagnosticar órdenes de llamada mal reconocidas (solo se anotan las que hablan de llamar)
            _log(f"oí: {texto!r} (conversando={conversando.is_set()}, armado={armado()})")
        estaba_armado = armado()
        if atajo is not None:
            try:
                if atajo(texto):
                    if estaba_armado:
                        desarmar()
                    continue
            except Exception:
                pass
        accion, comando = clasificar(texto, conversando.is_set(), estaba_armado)
        if accion == "ignorar":
            continue                                  # no empezó con «Jarvis»: no era para él
        desarmar()
        if accion == "fin":
            conversando.clear()
            ocupado.set()
            try:
                hablar("Aquí estaré cuando me necesites.")
            finally:
                ocupado.clear()
            continue
        if config.CONVERSACION_CONTINUA:
            conversando.set()
        if accion == "comando":
            al_oir_comando(comando)
        else:                                         # solo dijo «Jarvis»
            ocupado.set()
            try:
                hablar("Dime.")
            finally:
                ocupado.clear()
            armar()                                   # la siguiente frase (una sola) no necesita la palabra clave
