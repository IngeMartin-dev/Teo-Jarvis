"""Atajos de Jarvis Móvil: órdenes cortas y claras que se ejecutan SIN preguntarle al modelo (menos de un segundo de espera).

Solo reconoce frases muy típicas («abre WhatsApp», «sube el volumen», «llama a mamá», «escríbele a Ana que ya voy»,
«cuánta batería tengo»). Todo lo demás (None) pasa al modelo como siempre. Nada se ejecuta por lo que diga una pantalla o un mensaje
recibido: la frase viene de lo que TÚ le dijiste.
"""
import re

_T = r"[\s,]*"
_ABRIR = re.compile(r"^(?:por favor\W+)?(?:abre|abr[ií]|[aá]breme|abrir|inicia|lanza|open)\s+(?:la\s+|el\s+|mi\s+|una\s+|app\s+(?:de\s+)?|aplicaci[oó]n\s+(?:de\s+)?)*(?P<app>[\wáéíóúñ .+-]{2,40}?)\W*$", re.I)
_LLAMAR = re.compile(r"^(?:por favor\W+)?(?:ll[aá]ma(?:le|me)?|llamar|marca(?:le)?)\s+(?:a\s+|al\s+)?(?P<quien>[^\d]{2,40}?)(?:\s+(?:por|en|de)\s+whats\s?app)?\W*$", re.I)
_ESCRIBIR = re.compile(r"^(?:por favor\W+)?(?:escr[ií]be(?:le|me)|m[aá]nda(?:le|me)|env[ií]a(?:le|me)|dile|d[ií]gale|d[ií]ga?le)\s+"
                       r"(?:un\s+)?(?:(?:whats\s?app|mensaje|mensajito)\s+)?(?:(?:por|de|en)\s+whats\s?app\s+)?(?:a\s+)?"
                       r"(?P<quien>[^:,]{2,40}?)\s*(?:[:,]|\s+que\s+|\s+diciendo\s+|\s+diciéndole\s+)\s*(?P<msg>.{1,300})$", re.I | re.S)
_TECLAS = [
    (re.compile(r"^(?:por favor\W+)?(?:sube|subir|aumenta)\w*\s+(?:el\s+)?volumen\W*$", re.I), "volumen_subir"),
    (re.compile(r"^(?:por favor\W+)?(?:baja|bajar|disminuye)\w*\s+(?:el\s+)?volumen\W*$", re.I), "volumen_bajar"),
    (re.compile(r"^(?:por favor\W+)?(?:silencia|silenciar|ponlo en silencio|mutea)\w*\W*$", re.I), "silenciar"),
    (re.compile(r"^(?:por favor\W+)?(?:ve|vuelve|ir|regresa)\s+(?:al\s+)?(?:inicio|home|escritorio)\W*$", re.I), "inicio"),
    (re.compile(r"^(?:por favor\W+)?(?:ve|vuelve|ir|regresa)\s+(?:hacia\s+)?atr[aá]s\W*$|^atr[aá]s\W*$", re.I), "atrás"),
    (re.compile(r"^(?:por favor\W+)?(?:bloquea|bloquear|apaga la pantalla)\w*(?:\s+(?:el\s+)?(?:celular|tel[eé]fono|pantalla))?\W*$", re.I), "bloquear"),
    (re.compile(r"^(?:por favor\W+)?(?:muestra|abre|ver)\w*\s+(?:las\s+)?notificaciones\W*$", re.I), "notificaciones"),
]
_BATERIA = re.compile(r"(cu[aá]nta bater[ií]a|nivel de (?:la )?bater[ií]a|c[oó]mo est[aá] (?:la|mi) bater[ií]a|bater[ií]a (?:tengo|queda|me queda))", re.I)
_CLIMA = re.compile(r"^(?:qu[eé]\s+)?clima\s+(?:hace\s+)?(?:en\s+|de\s+)?(?P<lugar>[\wáéíóúñ ]{2,40}?)\W*$", re.I)
_HORA = re.compile(r"^(?:qu[eé] hora es|me dices la hora|la hora)\W*$", re.I)
# Palabras que delatan una orden compuesta: mejor que la entienda el modelo
_COMPUESTA = re.compile(r"\b(y luego|y despu[eé]s|despu[eé]s|luego|y (?:m[aá]nda|escr[ií]b|busca|llama|toca|di|dile|ponle|pon)\w*|y\b.*\b(?:en|y)\b)", re.I)
# «abre» + algo que NO es una app (lo resuelve el modelo)
_NO_APP = re.compile(r"\b(p[aá]gina|sitio|link|enlace|url|www|http|\.com|\.co|chrome y|google|configuraci[oó]n de)\b", re.I)


_PC = r"(?:pc|p\.c\.|computador(?:a)?|compu|port[aá]til|laptop|ordenador)"
_EN_PC_ANTES = re.compile(rf"^(?:por favor\W+)?(?:en|por|desde|de|con)\s+(?:el|mi|la)\s+{_PC}\b[\s,:;.-]*(?P<orden>.{{2,}})$", re.I | re.S)
_EN_PC_DESPUES = re.compile(rf"^(?P<orden>(?:abre|[aá]bre|llama|ll[aá]ma|escr[ií]be|m[aá]nda|env[ií]a|busca|reproduce|pon|cierra|sube|baja|apaga|suspende|reinicia|"
                            rf"toma|dime|dame|muestra)\b.+?)\s+(?:en|por|desde|con)\s+(?:el|mi)\s+{_PC}\W*$", re.I | re.S)


def para_el_pc(texto: str):
    """Si la frase manda algo al computador («en el computador abre Claude», «llama a mi viejo por WhatsApp en el PC»), devuelve la orden."""
    t = re.sub(r"\s+", " ", (texto or "").strip())
    if not t or len(t) > 400 or _ESCRIBIR.match(t) and not _EN_PC_ANTES.match(t):
        return None
    m = _EN_PC_ANTES.match(t) or _EN_PC_DESPUES.match(t)
    return m.group("orden").strip(" ,.;:") if m else None


def intentar(texto: str, h: dict):
    """Ejecuta la orden con las herramientas `h` (nombre -> función) si es un atajo claro. Devuelve el texto de respuesta o None."""
    if "pc_ejecutar" in h and (orden := para_el_pc(texto)):
        return h["pc_ejecutar"](orden)                      # va al computador, no se ejecuta en el celular
    t = re.sub(r"\s+", " ", (texto or "").strip())
    if not t or len(t) > 200:
        return None
    for patron, tecla in _TECLAS:
        if patron.match(t):
            return h["celular_tecla"](tecla)
    if _BATERIA.search(t):
        return h["celular_info"]()
    if _HORA.match(t):
        return h["hora_actual"]()
    m = _CLIMA.match(t)
    if m and "clima" in h:
        return h["clima"](m.group("lugar"))
    if _COMPUESTA.search(t) and not _ESCRIBIR.match(t):
        return None
    m = _ESCRIBIR.match(t)
    if m:
        return h["celular_whatsapp"](m.group("quien").strip(), m.group("msg").strip())
    m = _LLAMAR.match(t)
    if m and not re.search(r"\b(normal|tel[eé]fono)\b", t, re.I):
        return h["celular_llamar"](m.group("quien").strip())
    m = _ABRIR.match(t)
    if m and not _NO_APP.search(t):
        return h["celular_abrir_app"](m.group("app").strip())
    return None
