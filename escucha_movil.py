"""Escucha continua en el celular (Termux): dices «Martín, ...» y Jarvis Móvil lo hace y te contesta HABLANDO.

Usa el reconocimiento de voz de Android a través de Termux:API (`termux-speech-to-text`) y la voz del celular
(`termux-tts-speak`). Mismas reglas que en el PC: cada orden debe empezar con «Jarvis»; lo que no la lleve se ignora
(salvo una frase de seguimiento si dices solo «Jarvis» o si él te pregunta algo).
Necesita: la app **Termux:API** (F-Droid) con permiso de micrófono, `pkg install termux-api` y Termux abierto con
`termux-wake-lock`. Límites de Android: suena un pitido corto en cada ciclo, gasta batería, y durante una llamada
o si otra app usa el micrófono no escucha (así no se mete en tus llamadas).
"""
import re, subprocess, threading, time

import config
import voice

_PAUSA = 0.5


def _wake():
    """Palabra clave del celular («Martín»); el PC sigue con la suya."""
    return re.compile(config.WAKE_REGEX_MOVIL, re.I)


def _limpio(texto: str) -> str:
    return " ".join((texto or "").lower().split())


def escuchar_una_vez(run=subprocess.run, timeout: int = 25) -> str:
    """Una pasada del reconocedor de Android. Devuelve el texto en minúsculas, o '' si no oyó nada o falló."""
    try:
        p = run(["termux-speech-to-text"], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise
    except Exception:
        return ""
    lineas = [l.strip() for l in (p.stdout or "").splitlines() if l.strip()]
    return lineas[-1].lower() if lineas else ""


def _seguimiento() -> float:
    """Segundos que sigue escuchando sin la palabra clave tras un «Martín» suelto (corto, para no atender conversaciones ajenas)."""
    return float(getattr(config, "MOVIL_SEGUIMIENTO_SEG", 5))


def limpiar_para_voz(texto: str) -> str:
    """Quita lo que la voz lee mal: asteriscos, viñetas, paréntesis, enlaces, emojis y símbolos sueltos. Queda texto corrido y natural."""
    t = texto or ""
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)                  # [texto](enlace) -> texto
    t = re.sub(r"https?://\S+|www\.\S+", " ", t)
    t = re.sub(r"(?m)^\s*(?:[-*•·▪►]+|\d+[.)]|#+|>+)\s+", "", t)         # viñetas, títulos y citas al inicio de línea
    t = t.replace("°C", " grados").replace("°", " grados").replace("%", " por ciento").replace("US$", "dólares ").replace("$", " pesos ")
    t = re.sub(r"[*_`#~^|\\<>{}\[\]=+]+", " ", t)                       # símbolos de formato
    t = re.sub(r"\s*[—–]\s*", ", ", t)
    t = re.sub(r"\s*/\s*", " ", t)
    t = re.sub(r"[()«»\"“”]", " ", t)                                    # paréntesis y comillas
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200d]", "", t)   # emojis
    t = re.sub(r"\s*\n+\s*", ". ", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r"([,.;:])\1+", r"\1", t)
    t = re.sub(r"[.]\s*,|,\s*[.]", ".", t)
    return " ".join(t.split()).strip(" ,;")


def hablar(texto: str, run=subprocess.run):
    """Lee la respuesta en voz alta con la voz del celular (corta lo muy largo)."""
    texto = limpiar_para_voz(texto)[:500]
    if not texto:
        return
    try:
        cmd = ["termux-tts-speak", "-l", "es", "-p", str(getattr(config, "VOZ_TONO", 0.75)), "-r", str(getattr(config, "VOZ_VELOCIDAD", 1.05))]
        for opcion, ajuste in (("-n", "VOZ_REGION"), ("-v", "VOZ_VARIANTE"), ("-e", "VOZ_MOTOR_TTS")):
            if (valor := str(getattr(config, ajuste, "") or "").strip()):
                cmd += [opcion, valor]
        run(cmd + [texto], timeout=90)
    except Exception:
        pass


def bucle(responder, parar, escuchar=escuchar_una_vez, decir=hablar, avisar=print):
    """Escucha, filtra por «Jarvis», ejecuta y contesta en voz alta. Termina cuando `parar` se activa."""
    errores = 0
    while not parar.is_set():
        try:
            texto = escuchar()
        except FileNotFoundError:
            avisar("No encuentro termux-speech-to-text: instala la app Termux:API (F-Droid) y `pkg install termux-api`.")
            return
        if not texto:
            errores += 1
            parar.wait(min(1 + errores, 10) * _PAUSA)          # sin habla o sin micrófono: espera más cada vez
            continue
        errores = 0
        estaba_armado = voice.armado()
        accion, comando = voice.clasificar(texto, False, estaba_armado, _wake())
        avisar(f"[oí] «{texto}» -> " + {"ignorar": f"ignorado (no empezó con «{config.NOMBRE_MOVIL}»)", "fin": "despedida",
                                       "solo_clave": f"solo «{config.NOMBRE_MOVIL}»", "comando": "orden"}[accion])
        if accion == "ignorar":
            continue                                              # no empezó con «Jarvis»: no era para él
        voice.desarmar()
        if accion == "fin":
            decir("Aquí estaré cuando me necesites.")
        elif accion == "solo_clave":
            decir("Dime.")
            voice.armar(_seguimiento())                           # solo tras un «Martín» suelto: la siguiente frase no necesita la palabra
        else:
            salida = responder(comando)
            decir(salida)
            if salida.rstrip().endswith("?") and getattr(config, "MOVIL_SEGUIMIENTO_PREGUNTAS", False):
                voice.armar(_seguimiento())                       # (opcional) te hizo una pregunta: aceptas la respuesta sin la palabra


def _atender(texto, responder, decir, avisar):
    """Decide qué hacer con una frase ya transcrita (misma lógica que el motor de Android)."""
    texto = _limpio(texto)
    if not texto:
        return
    estaba_armado = voice.armado()
    accion, comando = voice.clasificar(texto, False, estaba_armado, _wake())
    avisar(f"[oí] «{texto}» -> " + {"ignorar": f"ignorado (no empezó con «{config.NOMBRE_MOVIL}»)", "fin": "despedida",
                                   "solo_clave": f"solo «{config.NOMBRE_MOVIL}»", "comando": "orden"}[accion])
    if accion == "ignorar":
        return
    if accion == "comando":
        resto = comando or ""
        while (m := _wake().match(resto)):                       # «Martín, Martín»: solo te llamaron
            resto = resto[m.end():]
        if not resto.strip(" ,.;:!¡¿?"):
            accion = "solo_clave"
    voice.desarmar()
    if accion == "fin":
        decir("Aquí estaré cuando me necesites.")
    elif accion == "solo_clave":
        decir("Dime.")
        voice.armar(_seguimiento())
    else:
        salida = responder(comando)
        decir(salida)
        if salida.rstrip().endswith("?") and getattr(config, "MOVIL_SEGUIMIENTO_PREGUNTAS", False):
            voice.armar(_seguimiento())


def bucle_continuo(responder, parar, audio, transcribir, decir=hablar, avisar=print, hilos=True):
    """Micrófono abierto sin pitidos: `audio` entrega trozos de 100 ms; cuando hay una frase corta la transcribe y,
    si empieza con la palabra clave, la ejecuta. Mientras Jarvis procesa y habla no escucha (para no oírse a sí mismo)."""
    import microfono_movil as mic
    seg, limite, ocupado = mic.Segmentador(), mic.LimiteRitmo(), threading.Event()
    presupuesto, avisado = mic.Presupuesto(), {}

    def avisar_poco(clave, texto, cada=600):                   # el mismo aviso no se repite más de una vez cada 10 min
        if time.time() - avisado.get(clave, 0) > cada:
            avisado[clave] = time.time()
            avisar(texto)

    def trabajar(pcm):
        try:
            texto = transcribir(pcm, config.NOMBRE_MOVIL)
            if not _limpio(texto):
                motivo = getattr(mic, "ultimo", {}).get("error") or "no distinguí palabras (parecía ruido)"
                avisar(f"[mic] sin texto: {motivo}.")
            _atender(texto, responder, decir, avisar)
        except Exception as e:
            avisar(f"[mic] error: {type(e).__name__}")
        finally:
            if hilos:
                time.sleep(0.6)                 # deja pasar el eco de su propia voz
            ocupado.clear()

    estado_seg, ultimo_estado = float(getattr(config, "VOZ_ESTADO_SEG", 20)), time.time()
    for frame in audio:
        if parar.is_set():
            break
        if estado_seg and time.time() - ultimo_estado >= estado_seg:
            ultimo_estado = time.time()
            pico, umbral = seg.nivel_max, max(seg.umbral_min, seg.floor * seg.factor)
            seg.nivel_max = 0.0
            avisar(f"[mic] escuchando · volumen máximo {pico:.0f} (para detectar voz debe pasar de {umbral:.0f})"
                   + (" · si hablaste y no llega, acerca el celular o baja VOZ_UMBRAL en config_local.py" if 0 < pico < umbral * 0.8 else ""))
        if ocupado.is_set():
            seg.reiniciar()
            continue
        pcm = seg.feed(frame)
        if pcm is None:
            continue
        segundos = len(pcm) / (mic.RATE * 2)
        pausa = getattr(mic, "ultimo", {}).get("pausa_hasta", 0)
        if pausa > time.time():
            avisar_poco("pausa", f"[mic] Groq no tiene cupo de audio ahora; dejo de transcribir {int((pausa - time.time()) / 60) + 1} min para no gastar más.")
            continue
        if not presupuesto.permite(segundos):
            avisar_poco("presupuesto", f"[mic] ya usé {presupuesto.usado_hora():.0f} s de audio esta hora (tope VOZ_PRESUPUESTO_HORA); espero para cuidar el cupo gratis.")
            continue
        avisar(f"[mic] oí una frase de {len(pcm) / (mic.RATE * 2):.1f} s, transcribiendo…")
        if not limite.permite():
            avisar_poco("ritmo", "[mic] demasiadas frases por minuto; espero un momento para cuidar el cupo gratis.", 60)
            continue
        ocupado.set()
        if hilos:
            threading.Thread(target=trabajar, args=(pcm,), daemon=True).start()
        else:
            trabajar(pcm)


def elegir_motor(avisar=print):
    """«continuo» (sin pitidos, PulseAudio + Whisper de Groq) o «android» (reconocedor de Android, con pitido)."""
    motor = getattr(config, "VOZ_MOTOR", "auto")
    if motor == "android":
        return "android", None
    if not config.GROQ_API_KEY:
        avisar("El micrófono sin pitidos necesita GROQ_API_KEY en .env; uso el reconocedor de Android (con pitido).")
        return "android", None
    import microfono_movil as mic
    fuente, motivo = mic.preparar()
    if fuente:
        return "continuo", fuente
    avisar(f"{motivo} Uso el reconocedor de Android (con pitido).")
    return "android", None
