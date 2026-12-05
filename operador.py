"""Operador de IA (Local, Gemini, Groq, OpenRouter, Mistral, Cloudflare): recordarlo, listarlo y cambiarlo.

- La elección se guarda en ~/.jarvis/operador.json: al volver a encender el PC Jarvis arranca con ese operador, sin preguntar.
- «Jarvis, muéstrame los operadores» abre la ventana para elegir otro (o, sin ventana, los lista).
- «Jarvis, usa Groq» / «cambia a Gemini» lo cambia al instante con la voz, si tiene su clave (y lo recuerda).
Nada de esto manda datos a ningún sitio. Las claves siguen en .env.
"""
import json, re
import config

NOMBRES = {"local": "Local (Ollama)", "gemini": "Gemini", "groq": "Groq", "openrouter": "OpenRouter gratis",
           "mistral": "Mistral", "cloudflare": "Cloudflare gratis"}
_ALIAS = {"local": ("local", "ollama"), "gemini": ("gemini", "géminis", "geminis", "yemini"),
          "groq": ("groq", "grok", "grock", "gruck"), "openrouter": ("openrouter", "open router", "openrouter gratis"),
          "mistral": ("mistral",), "cloudflare": ("cloudflare", "cloud flare", "cloudfare")}
_CLAVES = {"gemini": ("GEMINI_API_KEY",), "groq": ("GROQ_API_KEY",), "openrouter": ("OPENROUTER_API_KEY",),
           "mistral": ("MISTRAL_API_KEY",), "cloudflare": ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")}

mostrar_ventana = None   # main.py pone aquí una función que abre la ventana de elección


def _ruta():
    return config.DATA_DIR / "operador.json"


def guardado():
    """Operador recordado, o None si no hay (o el archivo no sirve)."""
    try:
        nombre = json.loads(_ruta().read_text(encoding="utf-8")).get("operador")
    except Exception:
        return None
    return nombre if nombre in NOMBRES else None


def guardar(nombre: str) -> bool:
    if nombre not in NOMBRES:
        return False
    try:
        _ruta().write_text(json.dumps({"operador": nombre}), encoding="utf-8")
        return True
    except OSError:
        return False


def actual() -> str:
    return getattr(config, "PROVEEDOR_ACTUAL", "local")


def configurado(nombre: str) -> bool:
    """¿Tiene lo necesario para usarse? (local no necesita clave)"""
    return all(getattr(config, c, "") for c in _CLAVES.get(nombre, ()))


def reconocer(texto: str):
    """Nombre interno del operador que menciona el texto (acepta «grok» por «groq»), o None."""
    t = " " + re.sub(r"[^\wáéíóúñ ]", " ", texto.lower()) + " "
    for nombre, alias in _ALIAS.items():
        if any(f" {a} " in t for a in alias):
            return nombre
    return None


def listar() -> str:
    act = actual()
    lineas = [f"{'✓' if n == act else '•'} {et}" + ("" if configurado(n) else " (falta su clave)") for n, et in NOMBRES.items()]
    return "Operadores de IA (✓ = el que uso ahora):\n" + "\n".join(lineas) + \
        "\nDime «usa Groq» (o el que quieras) para cambiarlo; lo recordaré para la próxima vez."


def cambiar(nombre: str) -> str:
    if nombre not in NOMBRES:
        return "No conozco ese operador. Dime «muéstrame los operadores» para ver los que hay."
    if not configurado(nombre):
        return (f"A {NOMBRES[nombre]} le falta la clave. Dime «muéstrame los operadores», elígelo ahí y pega la clave; "
                "después lo recordaré.")
    config.PROVEEDOR_ACTUAL = nombre
    guardar(nombre)
    return f"Listo, ahora uso {NOMBRES[nombre]} y lo recordaré la próxima vez que enciendas el PC."


_RE_MOSTRAR = re.compile(r"\b(mu[eé]strame|mostrar|muestra|ens[eé][ñn]ame|lista(?:me)?|cu[aá]les|qu[eé]|ver)\b.*\boperador(?:es)?\b|"
                         r"\boperador(?:es)?\b.*\b(hay|disponibles)\b|\b(cambiar|cambia)\b.*\b(de )?operador\b(?!.*\b(a|por)\b)", re.I)
_RE_CAMBIAR = re.compile(r"\b(usa|usar|utiliza|utilizar|cambia|cambiar|c[aá]mbiate|pon|poner|activa|elige|elegir|quiero)\b", re.I)


def manejar_texto(texto: str):
    """Para brain.py. None si no habla de operadores."""
    t = texto.strip()
    nombre = reconocer(t)
    if nombre and _RE_CAMBIAR.search(t) and not re.search(r"\b(muestra|mu[eé]strame|lista)\b", t, re.I):
        # «usa groq», «cambia a gemini», «pon grok como operador»; con un solo operador nombrado
        if re.search(r"\b(operador|ia|modelo|inteligencia|cerebro)\b", t, re.I) or len(t.split()) <= 6:
            return cambiar(nombre)
    if _RE_MOSTRAR.search(t):
        if mostrar_ventana:
            try:
                mostrar_ventana()
                return "Te muestro los operadores para que elijas."
            except Exception:
                pass
        return listar()
    return None
