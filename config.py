"""Configuración de Jarvis.
Para tus cambios personales (modelo, rutas, etc.) crea un archivo config_local.py
junto a este y pon ahí solo las líneas que quieras cambiar, por ejemplo:
    MODEL = "el-nombre-de-tu-modelo"
Así, si actualizas Jarvis, no pierdes tu configuración.
"""
from pathlib import Path
import os

_ENV_FILE = Path(__file__).with_name(".env")
if _ENV_FILE.exists():
    for _line in _ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _name, _value = _line.split("=", 1)
            os.environ.setdefault(_name.strip(), _value.strip().strip("\"'"))

HOME = Path.home()
DATA_DIR = HOME / ".jarvis"
DATA_DIR.mkdir(exist_ok=True)

# --- Cerebro (Ollama local) ---
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:4b"          # tu modelo de Ollama (mira `ollama list`)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
MISTRAL_MODEL = os.getenv("MISTRAL_MODEL", "codestral-latest")
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "")
CLOUDFLARE_MODEL = "@cf/zai-org/glm-5.3"
GEMINI_MODEL = "gemini-4-hydrogen"
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_VISION_MODEL = "qwen/qwen3.8-27b"
# Con Groq elegido, si un modelo da 429 Jarvis pasa al siguiente sin avisar. Orden de preferencia:
GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "minimaxai/minimax-m2.7",
    "meta-models/muse-spark-open",
    "llama-3.3-70b-versatile",
]
GROQ_VISION_MODELS = [GROQ_VISION_MODEL]  # modelos que aceptan imágenes (ver la pantalla)
TIMEZONE = "America/Bogota"

# --- Voz ---
# Frase de activación (acepta variantes que el reconocedor suele confundir)
WAKE_REGEX = r"^\s*(?:hola|oye|hey|ey|ok)?[ ,]*(?:jarvis|yarvis|harvis|jarvi|yervis|jarbis|jarves|yarbis)\b[ ,.!¿?]*"
# False (por defecto) = CADA orden por voz debe empezar con «Jarvis» («Jarvis, abre Chrome»). Todo lo que se oiga sin esa
# palabra se ignora, así no se mete cuando hablas con otra persona o estás en una llamada.
# True = modo antiguo: dices «Hola Jarvis» una vez y sigue escuchando hasta una de las END_PHRASES.
CONVERSACION_CONTINUA = False
# Excepción pequeña del modo estricto: si dices solo «Jarvis» (él responde «Dime») o si Jarvis te hace una pregunta,
# acepta UNA frase más sin la palabra clave durante estos segundos. 0 = nunca: siempre hace falta decir «Jarvis».
SEGUIMIENTO_SEG = 8
END_PHRASES = ["adiós jarvis", "adios jarvis", "hasta luego", "eso es todo", "descansa",
               "ya puedes descansar", "modo reposo", "chao jarvis"]
# Solo modo continuo: segundos de silencio tras los que vuelve a reposo. 0 = nunca (solo con las frases de arriba).
CONVERSATION_TIMEOUT = 0
LANG = "es-CO"
VOICE_ENABLED = True
VOICE_RATE = 185
VOICE_NAME = "Microsoft Raul"      # voz de Windows: parte de su nombre (p. ej. "Sabina", "Helena", "Pablo"). Vacío = la primera en español. Ver cuáles tienes: python voces.py

# --- Carpetas ---
PROJECTS_DIR = HOME / "Proyectos"          # proyectos de código
DOCS_DIR = HOME / "Documents" / "Jarvis"   # Word / Excel / PowerPoint creados por Jarvis
PROJECTS_DIR.mkdir(exist_ok=True)
DOCS_DIR.mkdir(parents=True, exist_ok=True)

# --- Rutinas (frases clave -> acciones) ---
ROUTINES = {
    "inicia mi día": {
        "urls": ["https://www.instagram.com", "https://www.youtube.com"],
        "apps": ["whatsapp", "claude", "visual studio code"],
        "say": "Buenos días. Todo listo para empezar tu día.",
    },
}

# --- Atajos de apps (opcional). Las demás apps las encuentra solo, por nombre. ---
APPS = {
    "whatsapp": "whatsapp:",
    "vscode": "code",
    "visual studio code": "code",
    "chrome": "chrome",
    "excel": "excel",
    "word": "winword",
    "powerpoint": "powerpnt",
    "calculadora": "calc",
    "bloc de notas": "notepad",
}

# True = pedir tu «sí» antes de enviar (False = se envía enseguida). Discord siempre se envía enseguida.
CONFIRMAR_ENVIOS = {"correo": False, "whatsapp": False}

# --- Llamadas de WhatsApp (llamadas.py) ---
USUARIO_NOMBRE = "Martín"          # nombre que Jarvis dice al contestar por ti
DISCORD_NOMBRES_DUENO = "martin,martincho,martincho316,teodocio"   # cómo lo llaman en Discord: «dile a Martín que…» llega a tu mensaje directo
# True: cualquiera que le escriba a Jarvis en Discord puede pedirle lo que sea (como tú), SIN pedirte permiso. Solo apagar, reiniciar
# o suspender el PC te pide confirmación (tu ID). False: las acciones de otros te piden permiso una por una.
DISCORD_OTROS_PUEDEN_TODO = True
LLAMADAS_VIGILAR = True            # vigilar llamadas entrantes en WhatsApp Desktop
LLAMADAS_AUTO_CONTESTAR = True     # si no respondes a tiempo, Jarvis contesta por ti (solo llamadas de voz)
LLAMADA_ESPERA_SEG = 3             # segundos que espera antes de contestar él (0 = de inmediato). En ese tiempo puedes decir «contesta», «rechaza» o «yo contesto»
LLAMADA_ANUNCIAR = False           # True = Jarvis te avisa por voz («Te está llamando X, di contesta») y la espera cuenta desde que termina de hablar
LLAMADA_PERMANENCIA_SEG = 45       # cuánto se queda en la línea tras el saludo antes de despedirse y colgar
LLAMADA_SALUDO = ("Hola, soy Jarvis, el asistente con IA de {usuario}. "
                  "Si se quiere comunicar con él, espere o deje un mensaje.")
LLAMADA_DESPEDIDA = "Le avisaré a {usuario} que usted llamó. Hasta luego."
# Para que quien llama oiga a Jarvis hace falta un cable de audio virtual (ver README, «Llamadas de WhatsApp»).
# Pon aquí parte del nombre del dispositivo de salida, por ejemplo "CABLE Input". Vacío = habla por los parlantes.
LLAMADA_AUDIO_SALIDA = "CABLE Input"   # si no tienes VB-CABLE instalado, Jarvis habla por los parlantes
# Nombres de los botones de la ventana de llamada de WhatsApp (expresiones regulares). Si tu WhatsApp usa otros
# textos, corre «Jarvis, diagnostica la llamada» con una llamada sonando y ajústalos en config_local.py.
# Leer los botones de WhatsApp (app WebView2) es lento: segundos máximos por lectura, y segundo intento mirando la pantalla.
LLAMADA_UIA_TIMEOUT = 20
LLAMADA_ACEPTAR_POR_VISION = True   # si UI Automation no logra pulsar «aceptar», lo busca en la pantalla (solo llamadas de voz)
LLAMADA_BTN_ACEPTAR = r"\b(aceptar|Accept Call|contestar|responder|answer|atender|accept|Accept)\b"
# Título de la ventana de una llamada EN CURSO (esa ventana no expone botones: se reconoce por su título).
LLAMADA_TITULO_ACTIVA = r"voice call|video call|llamada de voz|videollamada|^\s*llamada\b|^\s*call\b"
LLAMADA_GANANCIA = 5.0            # sube el volumen de la voz de Jarvis hacia el cable (1 = sin cambio; máx. 6). Si suena saturada, bájala
LLAMADA_RETRASO_SALUDO = 0       # segundos tras contestar antes de hablar (el audio de WhatsApp tarda en establecerse)
LLAMADA_SALUDO_REPETIR = 2         # veces que dice el saludo (por si la primera se pierde al abrirse el audio)
LLAMADA_COLGAR_POR_VISION = True   # si no halla el botón de colgar, lo busca en la pantalla
# Conversación: Jarvis oye a quien llama (captura lo que suena por tus parlantes), le responde y anota recados que te manda al celular.
# Micrófono predeterminado de Windows que Jarvis pone solo (en WhatsApp → Ajustes → Voz y video el micrófono debe estar en «Predeterminado»):
LLAMADA_CAMBIAR_MICROFONO = True
MICROFONO_USUARIO = "JBL"             # parte del nombre de tu micrófono real: se usa cuando hablas tú (y al terminar toda llamada)
MICROFONO_LLAMADA = "CABLE Output"    # se usa cuando Jarvis contesta, para que quien llama oiga su voz
LLAMADA_CONVERSAR = True
LLAMADA_AUDIO_ENTRADA = "audifoneishons de martinchito"            # parte del nombre de la salida que usa WhatsApp para sonar (vacío = la predeterminada de Windows)
LLAMADA_CONVERSACION_MAX_SEG = 240    # tiempo máximo de la conversación antes de despedirse y colgar
LLAMADA_CONVERSACION_TURNOS = 12      # máximo de intercambios
LLAMADA_ESPERA_VOZ = 10               # segundos esperando a que quien llama hable (tras 2 silencios se despide)
LLAMADA_UMBRAL_VOZ = 0.01             # volumen mínimo para considerar que alguien habla (sube si capta ruido, baja si no te oye)
LLAMADA_RESUMEN_CELULAR = True        # al terminar, manda al celular un resumen de la llamada
# Posición en pantalla del botón de llamada de voz de WhatsApp (x, y), si no se halla por su nombre. Se puede aprender diciendo
# «Jarvis, aprende el botón de llamada» (con el mouse encima), o fijar aquí: LLAMADA_BOTON_LLAMAR_XY = (1771, 71)
LLAMADA_BOTON_LLAMAR_XY = (1771, 71)   # respaldo si no se halla el botón por su nombre; pon None para desactivarlo
# WhatsApp a veces pregunta «Llamar a X» (Cancelar / Llamada): posición del botón verde «Llamada» de ese cuadro, por si no se halla por nombre
LLAMADA_BOTON_CONFIRMAR_XY = (1120, 563)
LLAMADA_BTN_RECHAZAR = r"\b(rechazar|decline|reject)\b"
LLAMADA_BTN_COLGAR = r"\b(finalizar|terminar|colgar|end call|hang up|leave call|salir de la llamada)\b"

# --- Energía (energia.py): segundos de cuenta atrás al apagar o reiniciar (5 a 300). Se puede cancelar en ese tiempo. ---
ENERGIA_RETRASO_SEG = 15

# --- Avisos al celular (notificaciones.py). Configura UNO de los dos en .env ---
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "")                    # ntfy.sh: sin cuenta; usa un nombre largo y secreto
NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")    # Telegram: bot de @BotFather
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
# Jarvis responde en Discord a los mensajes que empiecen con «Jarvis» (discord_bot.py)
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
DISCORD_USUARIOS = os.getenv("DISCORD_USUARIOS", "") or "martincho316._02875,1355305981474770984"   # dueño(s): usuario o ID; los demás necesitan tu permiso
# True = mientras Jarvis esté en una llamada de voz de Discord, el Jarvis del PC NO escucha tu micrófono (si no, los dos contestan a la vez)
DISCORD_PAUSAR_VOZ_PC = True
# True = además de decirlo en la llamada, Jarvis escribe en el chat lo que responde por voz (por defecto solo lo dice)
DISCORD_VOZ_ESCRIBE = False
# Control del PC desde el celular («Martín, en el computador…»): misma clave secreta (24+ caracteres) en el .env del PC y del celular
PC_REMOTO_CLAVE = os.getenv("PC_REMOTO_CLAVE", "")
PC_REMOTO_SERVIDOR = os.getenv("PC_REMOTO_SERVIDOR", "https://ntfy.sh")
# Palabra clave SOLO del celular (jarvis_movil.py); el PC sigue con WAKE_REGEX. Whisper entiende bien «Martín».
WAKE_REGEX_MOVIL = r"^\W*(?:(?:hola|oye|ey|hey|ok|okay)\W+)?(?:mar\s?t[ií]n|mart[ií]m|marting)\b\W*"
NOMBRE_MOVIL = "Martín"
VOZ_TONO = 1.0              # celular: tono de la voz (1.0 = normal; más bajo = más grave/masculina; 0.6 es muy grave)
VOZ_VELOCIDAD = 1.05           # celular: velocidad al hablar (1.0 = normal)
VOZ_REGION = ""                # celular: región de la voz, p. ej. "MX", "US", "ES" (cambia de voz si el celular tiene varias)
VOZ_VARIANTE = ""              # celular: variante/voz concreta (ver `termux-tts-engines` y los ajustes de voz de Android)
VOZ_MOTOR_TTS = ""             # celular: motor de voz, p. ej. com.google.android.tts
MOVIL_SEGUIMIENTO_SEG = 5       # celular: tras decir solo «Martín», segundos que acepta una frase sin la palabra clave (0 = nunca)
MOVIL_SEGUIMIENTO_PREGUNTAS = False   # celular: ¿aceptar tu respuesta sin «Martín» cuando Jarvis te hace una pregunta? (False = siempre exige «Martín»)
VOZ_ESTADO_SEG = 60            # celular: cada cuántos segundos muestra «escuchando… volumen X» en Termux (0 = nunca)
VOZ_MAX_POR_MINUTO = 6          # celular: máximo de frases que manda a transcribir por minuto (cada una gasta cupo gratis de Groq)
VOZ_PRESUPUESTO_HORA = 600     # celular: máximo de segundos de audio por hora que manda a Groq (el plan gratis permite 7200)
VOZ_PRESUPUESTO_DIA = 3600     # celular: máximo de segundos de audio por día
VOZ_SILENCIO_MS = 450          # celular: silencio que cierra una frase (menos = responde antes; más = no te corta al respirar)
MOVIL_MODELOS_RAPIDOS = True   # celular: prueba primero los modelos pequeños de Groq (20b, 8b…), que responden en menos de 1 s
VOZ_MOTOR = "local"      # celular: "local" = whisper.cpp en el propio celular (sin pitido y sin gastar cupo; instala con movil/instalar_whisper.sh); "android" = reconocedor de Android (gratis, sin gastar cupo de Groq; hace un pitido al empezar a escuchar), "continuo" = micrófono sin pitidos pero transcribe con Groq (gasta cupo), "auto" = continuo si se puede
WHISPER_RUTA = "~/whisper.cpp"   # celular: carpeta donde instalar_whisper.sh dejó whisper.cpp
WHISPER_MODELO = "ggml-base.bin" # celular: modelo local (ggml-tiny.bin = más rápido, ggml-small.bin = más preciso)
WHISPER_HILOS = 4
WHISPER_SERVIDOR = True          # celular: deja whisper.cpp cargado en memoria (más rápido); False = un proceso por frase
WHISPER_PUERTO = 8178
WHISPER_TIMEOUT = 25
VOZ_UMBRAL = 500           # celular: volumen mínimo para considerar que hablas (sube si lo activa el ruido, baja si no te oye)
VOZ_MAX_SEG = 6            # celular: frases de más de estos segundos se descartan sin enviarlas (no son órdenes)
VOZ_MOVIL = True           # Jarvis Móvil (jarvis_movil.py): escucha por voz «Jarvis, ...» y contesta hablando (necesita Termux:API). False = solo Telegram
ADB_RUTA = ""            # ruta de adb.exe si no lo encuentra solo (celular Android, tools_celular.py)
CELULAR_SERIAL = ""       # si tienes varios celulares conectados, el serial del que Jarvis maneja
TELEGRAM_CONTROL = True    # con el bot de Telegram configurado, también le das órdenes a Jarvis desde el celular (telegram_bot.py). False = solo avisos

# --- Clic por visión (tools_pc.clic_visual) ---
# Si lo que pides tocar coincide con esto, Jarvis pide tu «sí» antes de hacer clic.
CLIC_VISUAL_RIESGO = (r"\b(pagar|pago|comprar|compra|eliminar|borrar|formatear|desinstalar|transferir|"
                      r"enviar dinero|vaciar|apagar|reiniciar|cerrar sesi[oó]n)\b")

try:
    from config_local import *  # type: ignore  # noqa: F401,F403
except ImportError:
    pass
