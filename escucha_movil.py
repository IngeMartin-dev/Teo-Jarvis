"""Escucha continua en el celular (Termux): dices «Jarvis, ...» y Jarvis Móvil lo hace y te contesta HABLANDO.

Usa el reconocimiento de voz de Android a través de Termux:API (`termux-speech-to-text`) y la voz del celular
(`termux-tts-speak`). Mismas reglas que en el PC: cada orden debe empezar con «Jarvis»; lo que no la lleve se ignora
(salvo una frase de seguimiento si dices solo «Jarvis» o si él te pregunta algo).
Necesita: la app **Termux:API** (F-Droid) con permiso de micrófono, `pkg install termux-api` y Termux abierto con
`termux-wake-lock`. Límites de Android: suena un pitido corto en cada ciclo, gasta batería, y durante una llamada
o si otra app usa el micrófono no escucha (así no se mete en tus llamadas).
"""
import subprocess, time

import voice

_PAUSA = 0.5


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


def hablar(texto: str, run=subprocess.run):
    """Lee la respuesta en voz alta con la voz del celular (corta lo muy largo)."""
    texto = " ".join((texto or "").split())[:500]
    if not texto:
        return
    try:
        run(["termux-tts-speak", "-l", "es", texto], timeout=90)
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
        accion, comando = voice.clasificar(texto, False, estaba_armado)
        avisar(f"[oí] «{texto}» -> " + {"ignorar": "ignorado (no empezó con «Jarvis»)", "fin": "despedida",
                                       "solo_clave": "solo «Jarvis»", "comando": "orden"}[accion])
        if accion == "ignorar":
            continue                                              # no empezó con «Jarvis»: no era para él
        voice.desarmar()
        if accion == "fin":
            decir("Aquí estaré cuando me necesites.")
        elif accion == "solo_clave":
            decir("Dime.")
            voice.armar()                                         # la siguiente frase no necesita la palabra clave
        else:
            salida = responder(comando)
            decir(salida)
            if salida.rstrip().endswith("?"):
                voice.armar()                                     # te hizo una pregunta: aceptas una respuesta sin «Jarvis»
