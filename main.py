"""Jarvis: icono en la bandeja + ventana de chat + orbe animado sobre la barra de Windows + voz."""
import ctypes, math, threading, time, tkinter as tk
from ctypes import wintypes
from tkinter import scrolledtext
from pathlib import Path
import pystray
from PIL import Image, ImageDraw

import brain, voice, config, llamadas, operador

try:  # coordenadas correctas en pantallas con escalado
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

activo = True
root = tk.Tk()
root.title("Jarvis")
root.geometry("420x520")
root.configure(bg="#0b1220")
root.withdraw()  # arranca oculto en la bandeja


def elegir_proveedor(forzar=False):
    """Pide el operador de IA solo la primera vez (o si forzar=True); después recuerda el elegido."""
    guardado = operador.guardado()
    if guardado and not forzar:
        elegido = {"valor": guardado}
    else:
        ventana = tk.Toplevel(root)
        ventana.title("Iniciar Jarvis")
        ventana.geometry("760x205")
        ventana.resizable(False, False)
        ventana.configure(bg="#0b1220")
        # La ventana raíz empieza oculta; no hacerla transient de esa raíz porque
        # Windows puede ocultarla junto con su padre antes de que arranque mainloop.
        ventana.attributes("-topmost", True)
        tk.Label(ventana, text="¿Cómo quieres iniciar Jarvis?", bg="#0b1220", fg="white",
                 font=("Segoe UI", 13, "bold")).pack(pady=(24, 16))
        tk.Label(ventana, text="Se recordará tu elección. Para cambiarla di «Jarvis, muéstrame los operadores».", bg="#0b1220",
                 fg="#94a3b8", font=("Segoe UI", 9)).pack(pady=(0, 14))
        fila = tk.Frame(ventana, bg="#0b1220")
        fila.pack()
        elegido = {"valor": None}

        def seleccionar(nombre):
            elegido["valor"] = nombre
            ventana.destroy()

        for nombre, etiqueta in (("local", "Local (Ollama)"), ("gemini", "Gemini"),
                                 ("groq", "Groq"), ("openrouter", "OpenRouter gratis"),
                                 ("mistral", "Mistral"), ("cloudflare", "Cloudflare gratis")):
            tk.Button(fila, text=etiqueta, command=lambda n=nombre: seleccionar(n), width=14,
                      bg=("#164e63" if nombre == operador.actual() else "#111a2e"), fg="white", activebackground="#164e63", relief="flat",
                      padx=5, pady=9).pack(side="left", padx=5)
        ventana.protocol("WM_DELETE_WINDOW", lambda: seleccionar(operador.actual() if forzar else "local"))
        ventana.update_idletasks()
        ventana.deiconify()
        ventana.lift()
        ventana.focus_force()
        ventana.grab_set()
        root.wait_window(ventana)
    proveedor = elegido["valor"] or "local"
    if proveedor == "cloudflare" and (not config.CLOUDFLARE_ACCOUNT_ID or not config.CLOUDFLARE_API_TOKEN):
        dialogo = tk.Toplevel(root)
        dialogo.title("Cloudflare Workers AI")
        dialogo.geometry("500x240")
        dialogo.resizable(False, False)
        dialogo.configure(bg="#0b1220")
        dialogo.attributes("-topmost", True)
        tk.Label(dialogo, text="Configura Cloudflare Workers AI", bg="#0b1220", fg="white",
                 font=("Segoe UI", 11, "bold")).pack(pady=(14, 8))
        tk.Label(dialogo, text="ID de cuenta:", bg="#0b1220", fg="#cbd5e1").pack(anchor="w", padx=20)
        campo_cuenta = tk.Entry(dialogo, width=62, bg="#111a2e", fg="white", insertbackground="white")
        campo_cuenta.pack(padx=20, fill="x", ipady=4)
        campo_cuenta.insert(0, config.CLOUDFLARE_ACCOUNT_ID)
        tk.Label(dialogo, text="Token API (permiso Workers AI: Read):", bg="#0b1220", fg="#cbd5e1").pack(anchor="w", padx=20, pady=(8, 0))
        campo_token = tk.Entry(dialogo, show="*", width=62, bg="#111a2e", fg="white", insertbackground="white")
        campo_token.pack(padx=20, fill="x", ipady=4)
        campo_token.insert(0, config.CLOUDFLARE_API_TOKEN)
        resultado = {"cuenta": None, "token": None}
        botones = tk.Frame(dialogo, bg="#0b1220")
        botones.pack(pady=12)

        def aceptar_cloudflare():
            cuenta, token = campo_cuenta.get().strip(), campo_token.get().strip()
            if cuenta and token:
                resultado.update(cuenta=cuenta, token=token)
            dialogo.destroy()

        tk.Button(botones, text="Guardar", command=aceptar_cloudflare, bg="#164e63", fg="white",
                  relief="flat", padx=14, pady=6).pack(side="left", padx=5)
        tk.Button(botones, text="Usar local", command=dialogo.destroy, bg="#111a2e", fg="white",
                  relief="flat", padx=12, pady=6).pack(side="left", padx=5)
        dialogo.protocol("WM_DELETE_WINDOW", dialogo.destroy)
        dialogo.update_idletasks()
        dialogo.deiconify()
        dialogo.lift()
        campo_cuenta.focus_set()
        dialogo.grab_set()
        root.wait_window(dialogo)
        if resultado["cuenta"] and resultado["token"]:
            config.CLOUDFLARE_ACCOUNT_ID = resultado["cuenta"]
            config.CLOUDFLARE_API_TOKEN = resultado["token"]
            ruta_env = Path(__file__).with_name(".env")
            lineas = ruta_env.read_text(encoding="utf-8").splitlines() if ruta_env.exists() else []
            for nombre, valor in (("CLOUDFLARE_ACCOUNT_ID", resultado["cuenta"]),
                                  ("CLOUDFLARE_API_TOKEN", resultado["token"])):
                prefijo = nombre + "="
                lineas = [linea for linea in lineas if not linea.strip().startswith(prefijo)]
                lineas.append(f"{nombre}={valor}")
            ruta_env.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        else:
            proveedor = "local"
    elif proveedor in ("gemini", "groq", "openrouter", "mistral"):
        atributo = {"gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY",
                    "openrouter": "OPENROUTER_API_KEY", "mistral": "MISTRAL_API_KEY"}[proveedor]
        if not getattr(config, atributo, ""):
            dialogo = tk.Toplevel(root)
            dialogo.title(f"Clave API de {proveedor.title()}")
            dialogo.geometry("430x160")
            dialogo.resizable(False, False)
            dialogo.configure(bg="#0b1220")
            dialogo.attributes("-topmost", True)
            tk.Label(dialogo, text=f"Pega tu clave de {proveedor.title()}:", bg="#0b1220",
                     fg="white", font=("Segoe UI", 11, "bold")).pack(pady=(18, 10))
            campo = tk.Entry(dialogo, show="*", width=48, bg="#111a2e", fg="white",
                             insertbackground="white")
            campo.pack(padx=16, ipady=5)
            resultado = {"clave": None}
            botones = tk.Frame(dialogo, bg="#0b1220")
            botones.pack(pady=14)

            def aceptar_clave():
                resultado["clave"] = campo.get().strip() or None
                dialogo.destroy()

            tk.Button(botones, text="Guardar clave", command=aceptar_clave, bg="#164e63",
                      fg="white", relief="flat", padx=12, pady=6).pack(side="left", padx=5)
            tk.Button(botones, text="Usar local", command=dialogo.destroy, bg="#111a2e",
                      fg="white", relief="flat", padx=12, pady=6).pack(side="left", padx=5)
            dialogo.protocol("WM_DELETE_WINDOW", dialogo.destroy)
            dialogo.update_idletasks()
            dialogo.deiconify()
            dialogo.lift()
            campo.focus_set()
            dialogo.grab_set()
            root.wait_window(dialogo)
            clave = resultado["clave"]
            if not clave:
                proveedor = "local"
            else:
                setattr(config, atributo, clave.strip())
                ruta_env = Path(__file__).with_name(".env")
                lineas = ruta_env.read_text(encoding="utf-8").splitlines() if ruta_env.exists() else []
                prefijo = atributo + "="
                lineas = [l for l in lineas if not l.strip().startswith(prefijo)]
                lineas.append(f"{atributo}={clave.strip()}")
                ruta_env.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    if proveedor == elegido["valor"]:      # solo se recuerda lo que de verdad quedó en uso (no el «local» de un intento fallido)
        operador.guardar(proveedor)
    config.PROVEEDOR_ACTUAL = proveedor
    return proveedor


PROVEEDOR_ACTUAL = elegir_proveedor()
operador.mostrar_ventana = lambda: root.after(0, lambda: elegir_proveedor(forzar=True))   # «Jarvis, muéstrame los operadores»

log = scrolledtext.ScrolledText(root, bg="#0b1220", fg="#7dd3fc", font=("Consolas", 10), wrap="word", state="disabled")
log.pack(fill="both", expand=True, padx=8, pady=(8, 4))
entrada = tk.Entry(root, bg="#111a2e", fg="white", insertbackground="white", font=("Consolas", 11))
entrada.pack(fill="x", padx=8, pady=(0, 8), ipady=6)


def escribir(quien: str, texto: str):
    def _w():
        log.config(state="normal"); log.insert("end", f"{quien}: {texto}\n\n"); log.see("end"); log.config(state="disabled")
    root.after(0, _w)


# ---------------- Orbe animado (esquina inferior derecha, sobre la barra de Windows) ----------------
TAM = 120
CLAVE = "#010203"  # color que se vuelve transparente
COLORES = {"escuchando": "#38bdf8", "pensando": "#fbbf24", "hablando": "#34d399"}
estado_actual = {"v": "reposo"}

ov = tk.Toplevel(root)
ov.overrideredirect(True)
ov.attributes("-topmost", True)
ov.attributes("-transparentcolor", CLAVE)
ov.configure(bg=CLAVE)
cv = tk.Canvas(ov, width=TAM, height=TAM, bg=CLAVE, highlightthickness=0)
cv.pack()
ov.withdraw()


def _posicionar():
    r = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0)  # área de trabajo (sin la barra)
    ov.geometry(f"{TAM}x{TAM}+{r.right - TAM - 10}+{r.bottom - TAM - 10}")


def set_estado(e: str):
    def _do():
        estado_actual["v"] = e
        if e == "reposo":
            ov.withdraw()
        elif ov.state() == "withdrawn":
            _posicionar(); ov.deiconify(); ov.attributes("-topmost", True)
    root.after(0, _do)


def animar():
    e = estado_actual["v"]
    if e != "reposo":
        t, c, col = time.time(), TAM / 2, COLORES[e]
        cv.delete("all")
        if e == "escuchando":
            p = (t * 1.1) % 1
            r = 20 + 36 * p
            cv.create_oval(c - r, c - r, c + r, c + r, outline=col, width=2)
        elif e == "pensando":
            a = (t * 270) % 360
            cv.create_arc(c - 36, c - 36, c + 36, c + 36, start=a, extent=100, style="arc", outline=col, width=5)
            cv.create_arc(c - 36, c - 36, c + 36, c + 36, start=a + 180, extent=100, style="arc", outline=col, width=5)
        else:  # hablando
            for i in range(3):
                r = 24 + 9 * i + 6 * math.sin(t * 9 + i * 1.3)
                cv.create_oval(c - r, c - r, c + r, c + r, outline=col, width=3)
        cv.create_oval(c - 16, c - 16, c + 16, c + 16, fill=col, outline="")
        cv.create_oval(c - 7, c - 7, c + 7, c + 7, fill="#e0f2fe", outline="")
    root.after(40, animar)


# ---------------- Lógica ----------------
def procesar(texto: str):
    voice.ocupado.set()  # no escuchar mientras piensa y habla
    escribir("Tú", texto)

    def _run():
        try:
            voice.set_estado("pensando")
            out = brain.responder(texto)
            escribir("Jarvis", out)
            voice.hablar(out)
            if out.rstrip().endswith("?"):
                voice.armar()   # si Jarvis te pregunta algo, aceptas UNA respuesta sin decir «Jarvis»
        finally:
            time.sleep(0.2)
            voice.ocupado.clear()
            voice.set_estado("escuchando" if voice.conversando.is_set() else "reposo")
    threading.Thread(target=_run, daemon=True).start()


def al_enviar(_=None):
    t = entrada.get().strip()
    if t:
        entrada.delete(0, "end"); procesar(t)


entrada.bind("<Return>", al_enviar)
root.protocol("WM_DELETE_WINDOW", root.withdraw)


def mostrar():
    root.after(0, lambda: (root.deiconify(), root.lift(), entrada.focus_set()))


cv.bind("<Button-1>", lambda e: mostrar())


def alternar_voz(icon, item):
    global activo
    activo = not activo


def salir(icon, item):
    icon.stop(); root.after(0, root.destroy)


def icono():
    img = Image.new("RGB", (64, 64), "#0b1220")
    d = ImageDraw.Draw(img)
    d.ellipse((8, 8, 56, 56), outline="#38bdf8", width=5)
    d.ellipse((24, 24, 40, 40), fill="#38bdf8")
    return img


menu = pystray.Menu(
    pystray.MenuItem("Abrir Jarvis", lambda i, it: mostrar(), default=True),
    pystray.MenuItem("Escucha por voz", alternar_voz, checked=lambda it: activo),
    pystray.MenuItem("Salir", salir),
)
tray = pystray.Icon("Jarvis", icono(), "Jarvis", menu)

voice.on_estado = set_estado
gestor_llamadas = llamadas.iniciar(escribir=escribir)   # vigila llamadas de WhatsApp (ver README: «Llamadas de WhatsApp»)
import telegram_bot
bot_celular = telegram_bot.iniciar(brain.responder, escribir)   # órdenes desde el celular por Telegram
import canal_remoto
if canal_remoto.iniciar(brain.responder, escribir) is not None:   # «Martín, en el computador…» desde Jarvis Móvil (cifrado)
    escribir("Jarvis", "Control desde el celular activo: puedes decirle a Martín «en el computador …».")
import discord_bot
discord_bot.iniciar(brain.responder, escribir)      # «Jarvis, …» escrito en Discord (ver README)
threading.Thread(target=tray.run, daemon=True).start()
import discord_voz
threading.Thread(target=voice.escuchar_en_bucle, args=(procesar, lambda: activo and not discord_voz.en_llamada()),
                 kwargs={"atajo": gestor_llamadas.atajo_voz}, daemon=True).start()

if config.CONVERSACION_CONTINUA:
    escribir("Jarvis", "Listo. Escríbeme o di «Hola Jarvis». Después seguiré escuchándote hasta que digas «adiós Jarvis».")
else:
    escribir("Jarvis", "Listo. Escríbeme o di «Jarvis» y tu orden en la misma frase, por ejemplo «Jarvis, abre Chrome». "
                       "Sin esa palabra no te escucho, así no me meto en tus llamadas.")
animar()
root.mainloop()
