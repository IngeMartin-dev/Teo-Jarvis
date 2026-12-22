"""Lista las voces de Windows instaladas, para elegir una con VOICE_NAME en config_local.py. Uso: python voces.py [probar]"""
import sys
import pyttsx3

motor = pyttsx3.init()
voces = motor.getProperty("voices")
for i, v in enumerate(voces, 1):
    idioma = ",".join(str(x.decode() if isinstance(x, bytes) else x) for x in (getattr(v, "languages", None) or []))
    print(f"{i}. {v.name}   (idioma: {idioma or '?'})")
try:
    import voz_moderna
    mod = voz_moderna.voces()
except Exception:
    mod = []
if mod:
    print("\nVoces modernas de Windows (también sirven con VOICE_NAME):")
    for n in mod:
        print("  -", n)
else:
    print("\n(Para ver/usar las voces modernas de Windows, como Raul: pip install winrt-runtime winrt-Windows.Foundation "
          "winrt-Windows.Media.SpeechSynthesis winrt-Windows.Storage.Streams)")
print("\nPon en config_local.py, por ejemplo:  VOICE_NAME = \"" + (voces[0].name.split()[1] if voces and len(voces[0].name.split()) > 1 else "Sabina") + "\"")
if "probar" in sys.argv:
    for v in voces:
        print("Probando:", v.name)
        motor.setProperty("voice", v.id)
        motor.say("Hola, soy Jarvis. Así sueno.")
        motor.runAndWait()
