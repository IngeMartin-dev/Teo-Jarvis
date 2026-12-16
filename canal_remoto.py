"""Celular -> PC: «Martín, en el computador abre Claude» (y también «por el PC llama a mi viejo por WhatsApp»).

Cómo viaja: el celular publica la orden en un buzón público de ntfy.sh (gratis, sin cuenta) cuyo nombre sale de tu clave secreta, y el PC,
que está escuchando ese buzón, la ejecuta con su propio cerebro (igual que si se la dijeras al PC) y contesta por el mismo buzón.
Seguridad: todo viaja CIFRADO y FIRMADO con PC_REMOTO_CLAVE (la misma en el PC y en el celular); quien no tenga la clave no puede leer
ni mandar órdenes. Cada mensaje caduca a los 2 minutos y no se puede repetir. Si no pones la clave, esta función queda apagada.

Cifrado (solo biblioteca estándar): HMAC-SHA256 como generador de flujo en modo contador + etiqueta HMAC (cifrar y luego firmar), con
claves distintas para cada cosa derivadas de la clave secreta y un valor aleatorio nuevo en cada mensaje.
"""
import base64, hashlib, hmac, json, os, secrets, threading, time
import requests
import config

_VENTANA = 120            # segundos de vida de un mensaje
_visto: dict = {}         # identificadores ya usados (contra repeticiones)
_MAX_ORDEN, _MAX_RESPUESTA = 400, 1200
_local = threading.local()      # mientras se ejecuta una orden RECIBIDA no se puede reenviar otra al otro lado (evita rebotes PC<->celular)


def ejecutando_remota() -> bool:
    return getattr(_local, "remota", False)


def clave() -> str:
    return (getattr(config, "PC_REMOTO_CLAVE", "") or "").strip()


def disponible() -> bool:
    return len(clave()) >= 24


def _k(uso: str) -> bytes:
    return hmac.new(clave().encode(), b"jarvis-remoto-" + uso.encode(), hashlib.sha256).digest()


def buzon() -> str:
    return "jarvis-" + hashlib.sha256(_k("buzon")).hexdigest()[:28]


def _flujo(llave: bytes, nonce: bytes, n: int) -> bytes:
    out, i = b"", 0
    while len(out) < n:
        out += hmac.new(llave, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    return out[:n]


def sellar(obj: dict) -> str:
    """Cifra y firma un mensaje; devuelve texto seguro para publicar."""
    d = json.dumps({**obj, "t": int(time.time()), "n": secrets.token_hex(8)}, ensure_ascii=False).encode()
    nonce = os.urandom(16)
    cif = bytes(a ^ b for a, b in zip(d, _flujo(_k("cifrar"), nonce, len(d))))
    etiqueta = hmac.new(_k("firmar"), nonce + cif, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + cif + etiqueta).decode()


def abrir(texto: str, reloj=time.time):
    """Devuelve el mensaje si es auténtico, reciente y no repetido; si no, None."""
    try:
        b = base64.urlsafe_b64decode((texto or "").strip().encode() + b"==")
        if len(b) < 16 + 2 + 32:
            return None
        nonce, cif, etiqueta = b[:16], b[16:-32], b[-32:]
        if not hmac.compare_digest(etiqueta, hmac.new(_k("firmar"), nonce + cif, hashlib.sha256).digest()):
            return None
        d = json.loads(bytes(a ^ c for a, c in zip(cif, _flujo(_k("cifrar"), nonce, len(cif)))).decode())
        ahora = reloj()
        if abs(ahora - int(d["t"])) > _VENTANA or d["n"] in _visto:
            return None
        for n in [n for n, t in _visto.items() if ahora - t > 2 * _VENTANA]:
            _visto.pop(n, None)
        _visto[d["n"]] = ahora
        return d
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return None


def _url() -> str:
    return f"{getattr(config, 'PC_REMOTO_SERVIDOR', 'https://ntfy.sh').rstrip('/')}/{buzon()}"


def publicar(obj: dict):
    requests.post(_url(), data=sellar(obj).encode(), timeout=15).raise_for_status()


# ----------------------------- lado del CELULAR -----------------------------
_ESPERA_ACUSE = 20.0      # segundos esperando que el otro lado confirme que la recibió
_TRAS_ACUSE = 8.0         # tras esa confirmación, segundos esperando el resultado antes de decir «se está ejecutando»


def enviar_orden(orden: str, esperar: float = 60.0, pausa: float = 0.4, dormir=time.sleep, destino: str = "pc") -> str:
    """Manda la orden al PC (destino="pc") o al celular (destino="cel") y espera su respuesta. Devuelve lo que contestó (o por qué no hubo)."""
    nombre = "PC" if destino == "pc" else "celular"
    if ejecutando_remota():
        return "Esta orden vino del otro dispositivo; no la reenvío para evitar rebotes."
    if not disponible():
        return ("El control del PC está apagado: pon la misma PC_REMOTO_CLAVE (mínimo 24 caracteres) en el .env del PC y del celular. "
                "Mira movil/LEEME.md.")
    orden = " ".join((orden or "").split())[:_MAX_ORDEN]
    if not orden:
        return "Dime qué quieres que haga el PC."
    ident, desde = secrets.token_hex(6), int(time.time()) - 2
    try:
        publicar({"k": "orden", "id": ident, "c": orden, "a": destino})
    except requests.RequestException:
        return f"No pude mandarle la orden al {nombre} (¿sin internet?)."
    inicio, acuse = time.time(), 0.0
    while True:
        ahora = time.time()
        if acuse and ahora - acuse > _TRAS_ACUSE:             # el otro lado ya la recibió y la está ejecutando: no lo hago esperar más
            return f"La orden ya llegó al {nombre} y se está ejecutando."
        if not acuse and ahora - inicio > _ESPERA_ACUSE:
            break
        if ahora - inicio > esperar:
            break
        dormir(pausa)
        try:
            r = requests.get(_url() + "/json", params={"poll": "1", "since": str(desde)}, timeout=15)
            for linea in r.text.splitlines():
                try:
                    ev = json.loads(linea)
                except ValueError:
                    continue
                m = abrir(ev.get("message", "")) if ev.get("event") == "message" else None
                if m and m.get("id") == ident:
                    if m.get("k") == "resp":
                        return m.get("r") or "Listo."
                    if m.get("k") == "ack" and not acuse:
                        acuse = time.time()
        except requests.RequestException:
            continue
    return (f"El {nombre} no respondió: no confirmó que recibiera la orden. Revisa que esté prendido, con internet y con Jarvis abierto "
            f"(y actualizado: git pull).")


def pc_ejecutar(orden: str) -> str:
    """Herramienta de Jarvis Móvil: manda la orden al PC y devuelve lo que contestó."""
    r = enviar_orden(orden)
    return r if r.startswith(("El PC no", "La orden ya", "No pude", "El control", "Dime", "Esta orden")) else f"En el PC: {r}"


def celular_ejecutar(orden: str) -> str:
    """Herramienta de Jarvis (PC): manda la orden al celular (Jarvis Móvil) y devuelve lo que contestó."""
    r = enviar_orden(orden, destino="cel")
    return r if r.startswith(("El celular no", "La orden ya", "No pude", "El control", "Dime", "Esta orden")) else f"En el celular: {r}"


SPEC = [{"type": "function", "function": {
    "name": "pc_ejecutar",
    "description": "Manda una orden al COMPUTADOR del usuario (abrir una app, llamar o escribir por WhatsApp del PC, etc.) y devuelve lo que respondió. "
                   "Solo si el usuario dijo expresamente que sea en el computador / PC.",
    "parameters": {"type": "object", "properties": {"orden": {"type": "string"}}, "required": ["orden"]}}}]
REGISTRY = {"pc_ejecutar": pc_ejecutar}
SPEC_PC = [{"type": "function", "function": {
    "name": "celular_ejecutar",
    "description": "Manda una orden al CELULAR del usuario (Jarvis Móvil, por internet: abrir una app, escribir o llamar por WhatsApp, ver su pantalla, "
                   "correo, etc.) y devuelve lo que respondió. Úsala cuando diga «en el celular» / «en mi cel» y el control remoto esté activo.",
    "parameters": {"type": "object", "properties": {"orden": {"type": "string"}}, "required": ["orden"]}}}]
REGISTRY_PC = {"celular_ejecutar": celular_ejecutar}


# ------------------------------- lado del PC -------------------------------
def _procesar(m: dict, responder, escribir) -> None:
    orden = " ".join(str(m.get("c", "")).split())[:_MAX_ORDEN]
    if not orden:
        return
    escribir("Remoto", orden)
    try:
        publicar({"k": "ack", "id": m.get("id")})            # «ya la recibí»: el que mandó la orden no tiene que esperar a que termine
    except requests.RequestException:
        pass
    _local.remota = True
    try:
        salida = str(responder(orden))
    except Exception as e:
        salida = f"No pude hacerlo ({type(e).__name__})."
    finally:
        _local.remota = False
    escribir("Jarvis", salida)
    try:
        publicar({"k": "resp", "id": m.get("id"), "r": salida[:_MAX_RESPUESTA]})
    except requests.RequestException:
        pass


def servir(responder, escribir=lambda q, t: None, parar: threading.Event | None = None, destino: str = "pc"):
    """Escucha el buzón y ejecuta las órdenes auténticas del celular (una por una). Se reconecta sola."""
    parar = parar or threading.Event()
    desde, espera, bloqueo = int(time.time()), 2, threading.Lock()
    while not parar.is_set():
        try:
            with requests.get(_url() + "/json", params={"since": str(desde)}, stream=True, timeout=(10, 90)) as r:
                r.raise_for_status()
                espera = 2
                for linea in r.iter_lines(chunk_size=1):       # chunk_size=1: entrega cada línea al llegar (con 512 la orden esperaba ~25-45 s)
                    if parar.is_set():
                        return
                    if not linea:
                        continue
                    try:
                        ev = json.loads(linea)
                    except ValueError:
                        continue
                    desde = max(desde, int(ev.get("time", desde)))
                    m = abrir(ev.get("message", "")) if ev.get("event") == "message" else None
                    if m and m.get("k") == "orden" and m.get("a", "pc") == destino:
                        with bloqueo:
                            _procesar(m, responder, escribir)
        except requests.RequestException:
            pass
        parar.wait(espera)
        espera = min(60, espera * 2)


def iniciar(responder, escribir=lambda q, t: None, destino: str = "pc"):
    """Arranca la escucha en un hilo (destino="pc" en el computador, "cel" en el celular). None si no hay clave."""
    if not disponible():
        return None
    parar = threading.Event()
    threading.Thread(target=servir, args=(responder, escribir, parar, destino), daemon=True, name=f"remoto-{destino}").start()
    return parar
