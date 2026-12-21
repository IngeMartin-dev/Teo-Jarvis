"""Jarvis en Discord: responde a CUALQUIERA cuyo mensaje EMPIECE con «Jarvis». Las acciones de otros necesitan tu permiso.

Usa un bot oficial de Discord (DISCORD_BOT_TOKEN en .env), en canales de servidor o por mensaje directo al bot.
- Dueño (DISCORD_USUARIOS: usuario o ID): sus órdenes se ejecutan directo.
- Los demás: conversan con el modelo SIN herramientas, sin tu memoria ni tu historial (no puede tocar nada). Si piden una
  acción o algo tuyo, Jarvis te pide permiso («jarvis sí 3» / «jarvis no 3») y solo entonces lo ejecuta, tal cual se te mostró.
- Ignora a otros bots, a los webhooks y a sí mismo. Responde sin menciones (salvo la que te avisa a ti).
El envío de mensajes A otras personas o canales es aparte: tools_discord.py.
"""
import asyncio, re, threading, time, unicodedata
import config, llm_texto, notificaciones

_LIMITE = 2000        # máximo de Discord por mensaje
_MAX_PEDIDO = 500     # de otra persona: debe caber entero en la solicitud para que veas TODO lo que autorizas
_VIGENCIA = 600       # segundos que espera tu respuesta
_PAUSA = 3            # segundos mínimos entre mensajes de una misma persona que no eres tú
_MAX_PENDIENTES = 10
_PREFIJO = re.compile(r"^\s*jarvis\b[\s,.:;!¡¿-]*", re.I)
_DECISION = re.compile(r"^(s[ií]|no)\b[\s,]*#?(\d+)?[\s.!]*$", re.I)
_SISTEMA = (
    "Eres Jarvis, el asistente de {usuario}, respondiendo en Discord a OTRA persona (no a {usuario}). No tienes herramientas. "
    "Si piden que hagas algo (abrir, cerrar, enviar, llamar, crear, instalar, agendar, apagar, poner música, mirar la pantalla...) "
    "en el computador, el celular o las cuentas de {usuario}, o preguntan datos privados de él (mensajes, correos, agenda, archivos, "
    "contactos, qué está haciendo), responde únicamente la palabra PERMISO. Para saludos, charla o preguntas generales, responde "
    "en español y en 1 a 3 frases. Nunca digas que hiciste algo y no inventes datos de {usuario} ni datos actuales."
)


def orden(texto: str):
    """La orden sin la palabra «Jarvis», o None si el mensaje no empieza con ella."""
    m = _PREFIJO.match(texto or "")
    return texto[m.end():].strip() if m else None


def limpiar(texto: str) -> str:
    """Una sola línea, sin caracteres invisibles ni comillas invertidas: lo que se muestra es exactamente lo que se ejecuta."""
    texto = "".join(" " if c.isspace() else c for c in texto if c.isspace() or unicodedata.category(c)[0] != "C")
    return " ".join(texto.replace("`", "'").split())


def trozos(texto: str, n: int = _LIMITE):
    texto = (texto or "").strip()
    while len(texto) > n:
        corte = texto.rfind("\n", 0, n)
        corte = corte if corte > n // 2 else n
        yield texto[:corte]
        texto = texto[corte:].lstrip("\n")
    if texto:
        yield texto


def duenos() -> set:
    """Usuarios (únicos, en minúsculas) o ID numéricos de quienes mandan."""
    return {x.strip().lstrip("@").lower() for x in str(getattr(config, "DISCORD_USUARIOS", "")).split(",") if x.strip()}


class Atendedor:
    """Decide qué hacer con cada mensaje (no depende de la librería de Discord).
    atender() devuelve [(destino, texto)]; destino = el canal que se le pasó, o DUENO (mensaje directo a ti)."""
    DUENO = "dueno"

    def __init__(self, responder, escribir=lambda quien, texto: None, usuarios=None, charlar=None, avisar=None,
                 reloj=time.time, archivo_dueno=None):
        self.responder = responder                       # brain.responder (con herramientas): solo dueño o autorizado
        self.escribir = escribir                         # chat de la ventana de Jarvis
        self.usuarios = duenos() if usuarios is None else {str(u).lower() for u in usuarios}
        self.charlar = charlar or llm_texto.charlar      # modelo SIN herramientas: para los demás
        self.avisar = avisar or notificaciones.avisar_celular
        self.reloj = reloj
        self.pendientes = {}                             # número -> solicitud
        self._numero = 0
        self._ultimo = {}
        self._lock = threading.Lock()                    # una orden a la vez
        self._lock_pend = threading.Lock()
        self._archivo = archivo_dueno or config.DATA_DIR / "discord_dueno.txt"
        ids = [u for u in self.usuarios if u.isdigit()]
        try:
            self.dueno_id = ids[0] if ids else self._archivo.read_text().strip() or None
        except OSError:
            self.dueno_id = None                         # se aprende la primera vez que le escribas

    def es_dueno(self, autor_id, usuario: str) -> bool:
        # Solo el nombre de usuario (único en Discord) o el ID; nunca el apodo visible, que cualquiera puede copiar.
        return str(autor_id) in self.usuarios or (usuario or "").lower() in self.usuarios

    def _recordar_dueno(self, autor_id):
        if self.dueno_id != str(autor_id):
            self.dueno_id = str(autor_id)
            try:
                self._archivo.write_text(self.dueno_id)
            except OSError:
                pass

    def atender(self, autor_id, usuario: str, es_bot: bool, texto: str, canal) -> list:
        pedido = orden(texto)
        if es_bot or pedido is None:
            return []
        self._vencer()
        if self.es_dueno(autor_id, usuario):
            self._recordar_dueno(autor_id)
            return self._del_dueno(pedido, canal)
        return self._de_otro(str(autor_id), limpiar(usuario or "alguien"), limpiar(pedido), canal)

    # ---------- dueño ----------
    def _del_dueno(self, pedido: str, canal) -> list:
        if not pedido:
            return [(canal, "Dime.")]
        if pedido.lower() == "pendientes":
            lista = "\n".join(f"{n}. {p['usuario']}: {p['pedido']}" for n, p in self.pendientes.items())
            return [(canal, lista or "No hay solicitudes pendientes.")]
        m = _DECISION.match(pedido)
        if m and m.group(2):
            return self._decidir(int(m.group(2)), m.group(1).lower() != "no", canal)
        if m and self.pendientes:       # sin número no se autoriza nada: podrías aprobar algo que no viste
            return [(canal, f"Dime el número: «jarvis sí {min(self.pendientes)}» o «jarvis no {min(self.pendientes)}».")]
        return [(canal, self._ejecutar(pedido, "Tú (Discord)"))]

    def _decidir(self, numero: int, si: bool, canal) -> list:
        with self._lock_pend:
            p = self.pendientes.pop(numero, None)        # se saca antes de ejecutar: una solicitud corre una sola vez
        if not p:
            return [(canal, f"No hay ninguna solicitud {numero} pendiente (vencen a los {_VIGENCIA // 60} minutos).")]
        if not si:
            res = [(p["canal"], f"{p['usuario']}: no se autorizó «{p['pedido']}».")]
            return res if p["canal"] == canal else res + [(canal, f"Rechacé la solicitud {numero}.")]
        salida = self._ejecutar(p["pedido"], f"{p['usuario']} (Discord, autorizado)")
        res = [(p["canal"], f"{p['usuario']}: {salida}")]
        return res if p["canal"] == canal else res + [(canal, f"Hecho ({numero}): {salida}")]

    def _ejecutar(self, pedido: str, quien: str) -> str:
        self.escribir(quien, pedido)
        try:
            with self._lock:
                salida = self.responder(pedido)
        except Exception as e:
            salida = f"Algo falló: {type(e).__name__}"
        self.escribir("Jarvis", salida)
        return salida or "Listo."

    # ---------- los demás ----------
    def _de_otro(self, autor: str, usuario: str, pedido: str, canal) -> list:
        ahora = self.reloj()
        if ahora - self._ultimo.get(autor, -_PAUSA) < _PAUSA:
            return []
        self._ultimo[autor] = ahora
        if not pedido:
            return [(canal, "Dime.")]
        if len(pedido) > _MAX_PEDIDO:
            return [(canal, f"Muy largo; escríbelo en menos de {_MAX_PEDIDO} caracteres.")]
        jefe = getattr(config, "USUARIO_NOMBRE", "mi usuario")
        try:
            respuesta = self.charlar(_SISTEMA.format(usuario=jefe), [{"role": "user", "content": pedido}])
        except Exception:
            respuesta = "PERMISO"                        # sin modelo no se decide solo: te pregunta
        if "PERMISO" not in respuesta:
            return [(canal, respuesta)]
        with self._lock_pend:
            if any(p["autor"] == autor for p in self.pendientes.values()) or len(self.pendientes) >= _MAX_PENDIENTES:
                return [(canal, f"Todavía estoy esperando que {jefe} responda; inténtalo después.")]
            self._numero += 1
            n = self._numero
            self.pendientes[n] = {"autor": autor, "usuario": usuario, "pedido": pedido, "canal": canal, "hora": ahora}
        solicitud = f"{usuario} me pide:\n```\n{pedido}\n```\nResponde «jarvis sí {n}» o «jarvis no {n}»."
        self.escribir("Jarvis", f"{usuario} pide por Discord: «{pedido}». Autoriza en Discord con «jarvis sí {n}».")
        try:
            self.avisar(f"{usuario} pide: «{pedido}». Responde en Discord «jarvis sí {n}» o «jarvis no {n}».", "Jarvis (Discord)")
        except Exception:
            pass
        return [(canal, f"Tengo que pedirle permiso a {jefe}. (Solicitud {n})"), (self.DUENO, solicitud)]

    def _vencer(self):
        with self._lock_pend:
            for n in [n for n, p in self.pendientes.items() if self.reloj() - p["hora"] > _VIGENCIA]:
                del self.pendientes[n]


def _conectar(token: str, atendedor: Atendedor):
    """Conecta el bot y se queda escuchando. Reintenta si al arrancar no hay internet."""
    try:
        import discord
    except ImportError:
        atendedor.escribir("Jarvis", "Para responder en Discord falta una librería: pip install -r requirements.txt")
        return

    async def sesion():
        intents = discord.Intents.default()
        intents.message_content = True
        nadie = discord.AllowedMentions.none()
        cliente = discord.Client(intents=intents, allowed_mentions=nadie)

        async def mandar(destino, texto, **kw):
            for t in trozos(texto):
                await destino.send(t, **kw)

        async def avisar_dueno(texto, canal):
            """Por mensaje directo; si no se puede, en el mismo canal, mencionándote si ya se sabe quién eres."""
            uid = int(atendedor.dueno_id) if atendedor.dueno_id else None
            if uid:
                try:
                    await mandar(cliente.get_user(uid) or await cliente.fetch_user(uid), texto)
                    return
                except discord.HTTPException:
                    pass
                await mandar(canal, f"<@{uid}> {texto}",
                             allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=[discord.Object(uid)]))
            else:
                await mandar(canal, texto)

        @cliente.event
        async def on_ready():
            atendedor.escribir("Jarvis", f"Conectado a Discord como {cliente.user}. Escríbeme empezando con «Jarvis».")

        @cliente.event
        async def on_message(msg):
            if msg.author.bot or orden(msg.content) is None:
                return
            try:
                async with msg.channel.typing():
                    envios = await asyncio.to_thread(atendedor.atender, msg.author.id, msg.author.name, False,
                                                     msg.content, msg.channel)
                for destino, texto in envios:
                    if destino == Atendedor.DUENO:
                        await avisar_dueno(texto, msg.channel)
                    else:
                        await mandar(destino, texto)
            except discord.HTTPException as e:
                atendedor.escribir("Jarvis", f"No pude responder en Discord (error {e.status}); revisa los permisos del bot.")

        async with cliente:
            await cliente.start(token)

    espera = 5
    while True:
        try:
            asyncio.run(sesion())
            return
        except discord.LoginFailure:
            atendedor.escribir("Jarvis", "El token de Discord es incorrecto; revisa DISCORD_BOT_TOKEN en .env.")
            return
        except discord.PrivilegedIntentsRequired:
            atendedor.escribir("Jarvis", "Activa «Message Content Intent» en el portal de desarrolladores de Discord (apartado Bot) "
                                         "y reinicia Jarvis.")
            return
        except Exception as e:
            print(f"[discord] problema ({type(e).__name__}); reintento en {espera} s", flush=True)
            time.sleep(espera)
            espera = min(espera * 2, 60)


def disponible() -> bool:
    return bool(getattr(config, "DISCORD_BOT_TOKEN", "") and getattr(config, "PERMISOS", {}).get("discord", True))


def iniciar(responder, escribir=lambda q, t: None):
    """Arranca el bot en un hilo. Devuelve el atendedor, o None si no hay token de Discord."""
    if not disponible():
        return None
    atendedor = Atendedor(responder, escribir)
    threading.Thread(target=_conectar, args=(config.DISCORD_BOT_TOKEN, atendedor), daemon=True, name="discord-jarvis").start()
    return atendedor
