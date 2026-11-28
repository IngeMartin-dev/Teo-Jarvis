"""Cambiar el micrófono predeterminado de Windows (solo Windows).

Se usa para las llamadas de WhatsApp: tu micrófono real (p. ej. el JBL) cuando hablas tú, y «CABLE Output» cuando contesta Jarvis
(así quien llama oye la voz de Jarvis). WhatsApp sigue el micrófono predeterminado de Windows solo si en WhatsApp →
Ajustes → Voz y video el micrófono está en «Predeterminado».

Windows no ofrece una función oficial para esto: se usa la interfaz interna IPolicyConfig (la que usa el propio panel de
sonido) mediante comtypes, y pycaw para listar los dispositivos. Todo el código que toca Windows está en funciones aparte para
poder probar sin Windows la parte que elige el dispositivo. Nunca lanza errores: devuelve (ok, mensaje).
"""
import threading
import registro

_ROLES = (0, 1, 2)       # consola, multimedia y comunicaciones: así «predeterminado» vale para todas las aplicaciones
_TIMEOUT = 8.0


def elegir(dispositivos: list, parte: str):
    """(id, nombre) del primer micrófono cuyo nombre contiene `parte` (sin distinguir mayúsculas), o None.
    Si `parte` no menciona «cable», se saltan los cables virtuales."""
    parte = (parte or "").strip().lower()
    if not parte:
        return None
    for id_, nombre in dispositivos:
        n = nombre.lower()
        if parte in n and ("cable" in parte or "cable" not in n):
            return id_, nombre
    return None


def _listar_microfonos() -> list:
    """[(id, nombre)] de los micrófonos activos (se ejecuta con COM iniciado)."""
    from pycaw.pycaw import AudioUtilities
    enumerador = AudioUtilities.GetDeviceEnumerator()
    coleccion = enumerador.EnumAudioEndpoints(1, 1)     # 1 = entradas, 1 = solo activos
    res = []
    for i in range(coleccion.GetCount()):
        d = coleccion.Item(i)
        res.append((d.GetId(), AudioUtilities.CreateDevice(d).FriendlyName or ""))
    return res


def _fijar_predeterminado(id_dispositivo: str):
    import comtypes
    from comtypes import COMMETHOD, GUID, IUnknown
    from ctypes import HRESULT
    from ctypes.wintypes import DWORD, LPCWSTR

    class IPolicyConfig(IUnknown):
        _iid_ = GUID("{F8679F50-850A-41CF-9C72-430F290290C8}")
        _methods_ = (       # solo importa la POSICIÓN de cada método; únicamente se llama SetDefaultEndpoint
            COMMETHOD([], HRESULT, "GetMixFormat"), COMMETHOD([], HRESULT, "GetDeviceFormat"),
            COMMETHOD([], HRESULT, "ResetDeviceFormat"), COMMETHOD([], HRESULT, "SetDeviceFormat"),
            COMMETHOD([], HRESULT, "GetProcessingPeriod"), COMMETHOD([], HRESULT, "SetProcessingPeriod"),
            COMMETHOD([], HRESULT, "GetShareMode"), COMMETHOD([], HRESULT, "SetShareMode"),
            COMMETHOD([], HRESULT, "GetPropertyValue"), COMMETHOD([], HRESULT, "SetPropertyValue"),
            COMMETHOD([], HRESULT, "SetDefaultEndpoint", (["in"], LPCWSTR, "wszDeviceId"), (["in"], DWORD, "role")),
            COMMETHOD([], HRESULT, "SetEndpointVisibility"),
        )

    politica = comtypes.CoCreateInstance(GUID("{870AF99C-171D-4F9E-AF0D-E63DF40C2BC9}"), interface=IPolicyConfig,
                                         clsctx=comtypes.CLSCTX_ALL)
    for rol in _ROLES:
        politica.SetDefaultEndpoint(id_dispositivo, rol)


def poner_microfono(parte: str, listar=None, fijar=None):
    """Pone como micrófono predeterminado el que contenga `parte` en su nombre. Devuelve (ok, mensaje).
    Corre en un hilo aparte con COM propio y límite de tiempo, para no congelar a Jarvis."""
    resultado = {}

    def tarea():
        try:
            try:
                import comtypes
                comtypes.CoInitialize()
                com = True
            except Exception:       # sin Windows (pruebas): no hay COM que iniciar
                com = False
            try:
                dispositivos = (listar or _listar_microfonos)()
                elegido = elegir(dispositivos, parte)
                if elegido is None:
                    nombres = ", ".join(n for _i, n in dispositivos) or "ninguno"
                    resultado["v"] = (False, f"no encuentro un micrófono llamado «{parte}» (veo: {nombres})")
                    return
                (fijar or _fijar_predeterminado)(elegido[0])
                resultado["v"] = (True, elegido[1])
            finally:
                import gc
                gc.collect()
                if com:
                    comtypes.CoUninitialize()
        except Exception as e:   # noqa: BLE001
            resultado["v"] = (False, f"{type(e).__name__}: {e}")

    h = threading.Thread(target=tarea, daemon=True, name="micrófono-predeterminado")
    h.start()
    h.join(_TIMEOUT)
    ok, msg = resultado.get("v", (False, "Windows tardó demasiado en responder"))
    registro.escribir(f"micrófono predeterminado «{parte}»: {'ok' if ok else 'falló'} ({msg})")
    return ok, msg
