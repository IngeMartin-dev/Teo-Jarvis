"""Voces «modernas» de Windows (las que salen en Configuración → Voz: Raul, y las naturales), que el motor clásico SAPI5
de pyttsx3 no ve. Se usa el sintetizador de Windows (WinRT) y se obtiene un WAV, igual que con pyttsx3.

Necesita:  pip install winrt-runtime winrt-Windows.Foundation winrt-Windows.Media.SpeechSynthesis winrt-Windows.Storage.Streams
Si no está instalado o falla algo, Jarvis sigue con las voces clásicas (no se rompe nada)."""
import asyncio
import unicodedata


def _norm(x: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (x or "").lower()) if unicodedata.category(c) != "Mn")


def _api():
    from winrt.windows.media.speechsynthesis import SpeechSynthesizer
    from winrt.windows.storage.streams import DataReader
    return SpeechSynthesizer, DataReader


def voces() -> list:
    """Nombres de las voces que ve el sintetizador moderno ([] si no está disponible)."""
    try:
        Sint, _ = _api()
        return [v.display_name for v in Sint.all_voices]
    except Exception:
        return []


def tiene(nombre: str) -> bool:
    quiero = _norm(nombre)
    return bool(quiero) and any(quiero in _norm(v) for v in voces())


async def _sintetizar(texto: str, nombre: str, velocidad: float) -> bytes:
    Sint, Lector = _api()
    s = Sint()
    quiero = _norm(nombre)
    for v in Sint.all_voices:
        if quiero in _norm(v.display_name):
            s.voice = v
            break
    else:
        raise RuntimeError(f"el sintetizador moderno no tiene la voz «{nombre}»")
    try:
        s.options.speaking_rate = velocidad
    except Exception:
        pass
    flujo = await s.synthesize_text_to_stream_async(texto)
    n = int(flujo.size)
    lector = Lector(flujo.get_input_stream_at(0))
    await lector.load_async(n)
    buf = bytearray(n)
    lector.read_bytes(buf)
    return bytes(buf)


def velocidad_desde(rate: int) -> float:
    """VOICE_RATE de pyttsx3 (185 = normal) → velocidad del sintetizador moderno (1.0 = normal)."""
    return max(0.5, min(2.0, (rate or 185) / 185))


def sintetizar_wav(texto: str, ruta, nombre: str, rate: int = 185) -> None:
    """Escribe en `ruta` un WAV con `texto` dicho por la voz `nombre`. Lanza excepción si no se puede."""
    datos = asyncio.run(_sintetizar(texto, nombre, velocidad_desde(rate)))
    if not datos.startswith(b"RIFF"):
        raise RuntimeError("el sintetizador moderno no devolvió un WAV")
    with open(ruta, "wb") as f:
        f.write(datos)
