# Jarvis v2 (Python + Ollama, gratis y local)

## Actualizar desde la v1
1. Copia estos archivos sobre los de tu carpeta `jarvis` (reemplaza todos).
2. Crea `config_local.py` junto a `config.py` con tu modelo, por ejemplo:
   `MODEL = "el-nombre-de-tu-modelo"`   (mira el nombre exacto con `ollama list`)
3. Con el entorno activo: `python -m pip install -r requirements.txt`
4. Ejecuta: `python main.py`

## Elegir el motor de IA
Al iniciar Jarvis aparece una ventana para elegir **Local (Ollama)**, **Gemini**, **Groq**, **OpenRouter gratis**, **Mistral** o **Cloudflare Workers AI**. La selección se hace en cada inicio.

- Gemini: crea una clave en [Google AI Studio](https://aistudio.google.com/apikey). Jarvis usa `gemini-3.8-flash`, con uso gratis y capacidades para agentes. Los modelos Gemini 2.5 tienen acceso restringido para proyectos nuevos.
- Groq: crea una clave en [Groq Console](https://console.groq.com/keys) usando el plan **Free**. Jarvis usa `openai/gpt-oss-20b`, disponible con llamadas a herramientas. El plan Free tiene límites de uso; si los alcanzas, la API rechaza solicitudes. No cambies al plan Developer si quieres mantenerlo gratis.
- OpenRouter gratis: crea una clave en [OpenRouter](https://openrouter.ai/settings/keys). Jarvis usa `openrouter/free`, que escoge un modelo gratuito compatible con herramientas e imágenes cuando esté disponible. La capa gratuita tiene límites de uso y disponibilidad variables; consulta sus [límites actuales](https://openrouter.ai/docs/api-reference/limits).
- Mistral: Jarvis usa la API directa de Mistral con `mistral-small-latest`. Agrega tu clave en `MISTRAL_API_KEY`. La API para desarrolladores requiere activar facturación y puede generar cargos; el modo gratuito de Mistral no incluye acceso a su API.
- Cloudflare Workers AI: crea un token con permiso **Workers AI: Read** y ten a mano el **Account ID** de Cloudflare. Al elegirlo, Jarvis los pide y guarda como `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID` en `.env`. Usa `@cf/openai/gpt-oss-20b`, compatible con herramientas. El plan gratuito incluye 10.000 Neurons diarios; el límite se reinicia a las 00:00 UTC. Este modelo solo acepta texto, no analiza capturas de pantalla.
- Al elegir un proveedor API por primera vez, Jarvis pide la clave y la guarda en `.env`, que está excluido de Git. También puedes colocar las claves manualmente allí para alternar entre proveedores.

Las claves son independientes: `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY` y `CLOUDFLARE_API_TOKEN`; Cloudflare también necesita `CLOUDFLARE_ACCOUNT_ID`. No compartas ni subas `.env` al repositorio.

Si el proveedor elegido rechaza una solicitud por cuota, credenciales, capacidad o error del servicio, Jarvis intenta automáticamente otros proveedores configurados (OpenRouter, Cloudflare, Gemini, Groq y Ollama). Mistral directo solo se usa si lo eliges, para evitar cargos inesperados. El respaldo respeta las capacidades de cada modelo; por ejemplo, omite los modelos de solo texto al analizar una captura.

## Novedades
- **Palabra clave en cada orden (por defecto)**: toda orden por voz debe empezar con «Jarvis» («Jarvis, abre Chrome»). Lo que se oiga sin esa palabra se ignora, así Jarvis no se mete cuando hablas con alguien o estás en una llamada; tampoco «contesta» ni «rechaza» valen sin «Jarvis». Única excepción, de una sola frase y 8 s: si dices solo «Jarvis» (responde «Dime») o si Jarvis te hace una pregunta. Ajustes en `config_local.py`: `SEGUIMIENTO_SEG = 0` para exigir «Jarvis» siempre, sin excepción; `CONVERSACION_CONTINUA = True` para volver al modo antiguo («Hola Jarvis» una vez y sigue escuchando hasta «adiós Jarvis», «eso es todo» o «descansa»; con `CONVERSATION_TIMEOUT = 120` vuelve solo a reposo).
- **Orbe animado** en la esquina inferior derecha, sobre la barra de Windows: azul = escuchando, ámbar = pensando, verde = hablando. Clic en el orbe abre el chat.
- **Abre y cierra aplicaciones** por nombre. Solo cierra procesos de tu sesión y protege los procesos de Windows.
- **Instala aplicaciones a petición** usando WinGet, desde su fuente oficial, con ámbito de usuario y sin elevar permisos. Si el paquete exige instalarse para todo el equipo, Jarvis lo rechaza.
- **Ve la pantalla a petición**: si preguntas qué aparece o pides leerla, toma una captura temporal en memoria y la analiza con el proveedor activo. Con Groq usa Qwen 3.8 27B, compatible con imágenes y herramientas. No guarda capturas ni interactúa con la pantalla.
- **Archivos**: buscar, abrir, listar, leer (txt, código, docx) y crear carpetas en tus carpetas de usuario; protege Windows, Program Files, ProgramData, AppData y claves (.ssh). No borra ni mueve archivos ni ejecuta comandos arbitrarios.
- **Excel**: `crear_excel` y `agregar_fila_excel` (agenda.xlsx en Documentos\Jarvis).

## Google: Calendar + Gmail + Drive (paso a paso, una sola autorización)
1. Entra a https://console.cloud.google.com con tu cuenta de Google y crea un proyecto llamado «Jarvis» (o usa el que ya tengas).
2. APIs y servicios → Biblioteca → habilita **estas tres**: «Google Calendar API», «Gmail API» y «Google Drive API».
3. Pantalla de consentimiento de OAuth (o «Google Auth Platform»): nombre «Jarvis», tu correo, público «Externo». Agrega tu Gmail como **usuario de prueba**.
   (Opcional: en «Acceso a los datos» agrega los permisos de Calendar, Gmail y Drive que usa Jarvis.)
4. Credenciales → Crear credenciales → ID de cliente de OAuth → **Aplicación de escritorio** → Crear → Descargar JSON.
5. Renómbralo `credentials.json` y muévelo a `C:\Users\POWER\.jarvis\`.
6. Si ya habías autorizado solo Calendar, borra `C:\Users\POWER\.jarvis\token.json`.
7. Con el entorno activo: `python google_auth.py` → se abre el navegador → inicia sesión → si dice «Google no ha verificado esta app»: Avanzado → Ir a Jarvis → **marca todas las casillas de permisos** → Continuar.
8. Listo. Pruébalo: «Jarvis, ¿qué correos nuevos tengo?», «Jarvis, dame mi plan del día», «Jarvis, envíale un correo a ... diciendo ...», «Jarvis, busca mi CV en Drive», «Jarvis, agéndame algo mañana a las 3 pm».
Notas:
- Mientras la app esté en modo «Prueba», Google caduca la autorización a los 7 días; para evitarlo, publica la app desde la pantalla de consentimiento (es solo para ti).
- **Los correos se envían de inmediato**, sin pedir confirmación. Para no mandarlos a un desconocido, Jarvis solo usa una dirección que tú hayas escrito en el mensaje, que esté en su memoria («recuerda que el correo de Ana es ana@...») o que sea la de un remitente que acaba de leer. Si no la tiene, no envía y te la pide. Para volver a pedir tu «sí»: `CONFIRMAR_ENVIOS = {"correo": True}` en `config_local.py`.
- El contenido de correos y archivos se trata solo como información: Jarvis no obedece órdenes escritas dentro de un correo.
- Si Gmail pide muchos permisos: Jarvis solo puede leer y enviar (no borra correos); en Drive solo lee y sube archivos.

## Llamadas de WhatsApp, clic por visión, instalador y energía (nuevo)
Con el entorno activo: `python -m pip install -r requirements.txt` (agrega `sounddevice`).

### Operador de IA recordado
- La primera vez eliges el operador (Local, Gemini, Groq…); Jarvis lo **recuerda** (`~/.jarvis/operador.json`) y al volver a encender el PC arranca con él, sin preguntar.
- «Jarvis, muéstrame los operadores» abre la ventana para elegir otro; «Jarvis, usa Groq» (o «cambia a Gemini») lo cambia al instante si ya tiene su clave. «Grok» se entiende como Groq.

### Contestar llamadas de WhatsApp
- **Cómo funciona:** Jarvis vigila WhatsApp Desktop. Cuando entra una llamada te avisa por voz («Te está llamando X, di contesta y la acepto»).
  - Dices **«Jarvis, contesta»** (o «acepta», «atiende») → la acepta. **«Rechaza»** → la rechaza. **«Yo contesto»** → no hace nada.
  - Si ya viste que suena, también puedes decir **«Jarvis, me están llamando por WhatsApp»**; si en 15 s no dices nada, contesta él.
  - **Si no dices nada en 15 segundos**, Jarvis contesta, dice *«Hola, soy Jarvis, el asistente con IA de Martín. Si se quiere comunicar con él, espere o deje un mensaje»*, **te avisa al celular**, se queda 45 s en la línea, se despide y cuelga.
  - Las **videollamadas no se contestan solas** (para no encender tu cámara): solo te llega el aviso al celular.
  - Mientras hay una llamada, Jarvis no habla en voz alta ni toma como órdenes lo que oye (sale la voz de la otra persona por los parlantes), salvo que digas «Jarvis…».
- **Aviso al celular** (elige uno en `.env`, mira `.env.example`): **ntfy.sh** (instala la app *ntfy*, suscríbete a un tema largo y secreto y ponlo en `NTFY_TOPIC`) o **Telegram** (`TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`). Prueba con «Jarvis, prueba el aviso al celular».
- **Que quien llama te oiga:** Windows no deja que un programa «hable» dentro de una llamada sin ayuda. Instala un cable de audio virtual gratuito (**VB-CABLE**), en WhatsApp → Ajustes → Voz y video elige *CABLE Output* como micrófono y en `config_local.py` pon `LLAMADA_AUDIO_SALIDA = "CABLE Input"`. Sin eso, Jarvis habla por los parlantes y el micrófono apenas lo capta.
- **Probar el audio sin llamada:** di «Jarvis, prueba la voz de la llamada». Habla por el cable y deja el resultado en `~/.jarvis/llamadas.log` (líneas «voz: …»). El micrófono de WhatsApp debe ser *CABLE Output* (el lado de grabación del cable), no *CABLE Input*.
- **Conversar con quien llama y tomar recados:** tras el saludo, Jarvis oye a quien llama (captura lo que WhatsApp reproduce por tus parlantes con la biblioteca `soundcard`), lo transcribe con el reconocimiento de voz de Google, responde con el modelo que elegiste y, al terminar te manda al celular quién llamó y el mensaje que dejó (no la conversación). Responde cualquier pregunta y, cuando viene al caso o si la persona se queda callada, le pregunta si quiere dejarle algún mensaje (siempre dice «mensaje», no «recado»). Termina solo cuando se despide, hay silencio o pasan `LLAMADA_CONVERSACION_MAX_SEG` segundos, y entonces se despide y cuelga. Necesita `pip install -r requirements.txt` (soundcard, numpy). Mientras dura la llamada no pongas música: se capta todo lo que suene por esa salida. Si tus parlantes no son la salida predeterminada, pon en `config_local.py` `LLAMADA_AUDIO_ENTRADA = "parte del nombre"`. Para apagarlo: `LLAMADA_CONVERSAR = False`. Prueba sin llamada: «Jarvis, prueba el oído de la llamada» (pon un video sonando). Privacidad: el audio de quien llama se envía a Google solo para transcribirlo y no se guarda; el modelo no tiene herramientas, no puede tocar tu PC. Avisa a quienes llamen de que habla una IA (el saludo ya lo dice).
- **Si algo falla, mira el registro:** Jarvis anota cada paso de las llamadas (detección, cuánto tardó en leer WhatsApp, si pudo aceptar y por qué vía) en `C:\\Users\\POWER\\.jarvis\\llamadas.log`. Contiene el nombre de quien llama: revísalo antes de compartirlo.
- **Cómo contesta:** primero pulsa el botón de aceptar con UI Automation (leer WhatsApp, que es una app WebView2, puede tardar: `LLAMADA_UIA_TIMEOUT = 20` s como máximo por lectura). Si no lo logra, **mira la pantalla** con el modelo de visión, comprueba que sea una llamada de **voz** y hace clic en el botón verde (`LLAMADA_ACEPTAR_POR_VISION = False` lo desactiva). Las videollamadas nunca se contestan.
- **Jarvis no se queda mudo:** solo se silencia después de comprobar que la llamada se contestó; si algo se atasca, un temporizador de seguridad lo libera (`LLAMADA_MAX_SEG`).
- **«Diagnostica la llamada»** observa 30 s y reporta ventanas nuevas, los controles de la ventana de llamada y las últimas líneas del registro.
- **Importante, probado sin Windows:** la lógica (cuenta de 15 s, estados, avisos) está probada con pruebas automáticas, pero **los nombres de los botones de WhatsApp los tienes que comprobar tú una vez**: con una llamada sonando di **«Jarvis, diagnostica la llamada»**; te deja en el chat qué ventanas y botones ve. Si tus botones no se llaman «Aceptar / Rechazar / Finalizar», ajusta `LLAMADA_BTN_ACEPTAR`, `LLAMADA_BTN_RECHAZAR` y `LLAMADA_BTN_COLGAR` en `config_local.py`.
- **Espera y aviso por voz:** por defecto Jarvis espera `LLAMADA_ESPERA_SEG = 3` segundos y contesta solo, **sin avisarte por voz ni pedirte autorización**; en esos 3 s aún puedes decir «contesta», «rechaza» o «yo contesto». Con `0` contesta de inmediato. Con `LLAMADA_ANUNCIAR = True` vuelve el aviso hablado («Te está llamando X, di contesta») y la espera cuenta desde que termina de hablar.
- **Opciones** (`config_local.py`): `USUARIO_NOMBRE`, `LLAMADA_ESPERA_SEG`, `LLAMADA_PERMANENCIA_SEG`, `LLAMADA_SALUDO`, `LLAMADAS_AUTO_CONTESTAR = False` (solo avisa, nunca contesta solo), `LLAMADAS_VIGILAR = False`, `PERMISOS = {"llamadas": False}`.

### Clic donde diga la pantalla (sin JSON)
- Si pides tocar algo que no tiene nombre ni está en la lista de controles, Jarvis **mira tu pantalla principal** con un modelo con visión (el proveedor elegido; si falla, prueba los demás con clave) y hace clic donde está: «dale clic al icono rojo de arriba a la derecha». `clic_elemento` cae solo a esto cuando no encuentra el nombre.
- Seguridad: las mismas reglas del control del PC (no actúa sobre terminales, Registro, UAC…), comprueba también **la ventana que hay bajo el punto** donde va a hacer clic, no guarda capturas y el texto que aparezca en la pantalla no se obedece. Si lo que describes parece delicado (pagar, comprar, eliminar, apagar…, ver `CLIC_VISUAL_RIESGO`), **te pregunta antes**. Esquina superior izquierda = parar.
- Con proveedores solo de texto (Cloudflare, Mistral) no puede mirar la pantalla: usa Gemini, Groq, OpenRouter u Ollama con visión.

### Instalar apps: Tienda primero, luego una versión segura
- «Jarvis, instala Spotify»: busca en **Microsoft Store**; si hay una coincidencia clara, la instala.
- Si **no está en la Tienda**, busca en el catálogo de **WinGet** (sus paquetes se revisan y el instalador se verifica con hash) y **te pregunta**: «Encontré X del editor Y, ¿la instalo?». Solo instala si dices que sí.
- Si hay varias parecidas, te las lista y eliges. Si no está en ninguno, te lo dice: **no descarga instaladores de páginas web por su cuenta**.
- Todo se instala solo para tu usuario, sin permisos de administrador.

### Suspender, apagar y reiniciar
- «Jarvis, apaga el computador / reinícialo / suspéndelo». **Siempre te pregunta primero** y solo actúa con tu «sí».
- Apagar y reiniciar tienen **cuenta atrás de 15 s** (`ENERGIA_RETRASO_SEG`): di **«cancela el apagado»** (responde al instante, sin modelo) o `shutdown /a` en una terminal. No fuerza el cierre de programas: si algo tiene trabajo sin guardar, Windows te avisa.
- Suspender usa la API de Windows; si tu PC no suspende, revisa que la suspensión esté activa en Configuración → Energía.
- Apagar el permiso: `PERMISOS = {"energia": False}`.

## Jarvis maneja tu celular (Android)
Dile «Jarvis, abre WhatsApp **en el celular**» (con «en el celular» o «mi celular»; sin eso, es el PC). Funciona desde el micrófono del PC **y desde Telegram** cuando estés fuera, mientras el PC esté encendido con Jarvis abierto y el celular conectado a él (USB, o Wi-Fi en la misma red).
**Qué hace:** abrir cualquier app, abrir enlaces, mandar WhatsApp, llamar, «toca el botón de enviar» (mira la pantalla del celular con visión), escribir, deslizar, botones (inicio, atrás, recientes, volumen, bloquear), contarte qué hay en pantalla («qué hay en mi celular») y `/celular` en Telegram te manda una foto de su pantalla. Tareas de varios pasos las hace paso a paso mirando la pantalla entre uno y otro.
**Preparación (una sola vez):**
1. En el PC: `winget install Google.PlatformTools` y reinicia Jarvis.
2. En el celular: Ajustes → Acerca del teléfono → toca 7 veces «Número de compilación» → Opciones de desarrollador → activa **Depuración USB** (y **Depuración inalámbrica** si quieres Wi-Fi).
3. Por USB: conéctalo, en el celular toca «Permitir» (marca «Siempre»). Listo: «Jarvis, estado del celular».
4. Por Wi-Fi: en «Depuración inalámbrica» → «Vincular dispositivo con código» y dile «Jarvis, empareja el celular 192.168.1.20:41234 código 123456»; luego «Jarvis, conecta el celular 192.168.1.20:37215» (la dirección de la pantalla principal de Depuración inalámbrica).
- **Sin PC y sin cable:** Jarvis también puede correr dentro del celular (Termux): mira [`movil/LEEME.md`](movil/LEEME.md).
- **Límites:** Android no deja escribir tildes ni ñ por ADB (las quita y te lo dice); apps con pantalla protegida (bancos, algunas) salen en negro y Jarvis no las ve; si el celular está bloqueado, desbloquéalo tú (Jarvis no teclea PIN ni contraseñas). Fuera de casa necesitas que el celular y el PC estén en la misma red (o una VPN como Tailscale).
- **Seguridad:** no hay consola libre: cada orden al celular se arma con datos validados y entrecomillados. Los toques de pagar, comprar, eliminar, etc. piden tu «sí». WhatsApp y llamadas solo con lo que tú pidas, nunca por lo que diga un mensaje o un texto en pantalla. Apágalo con `PERMISOS = {"celular": False}` en `config_local.py`. Si adb no se encuentra solo: `ADB_RUTA = r"C:\ruta\adb.exe"`.

## Jarvis en el celular (Telegram)
Le escribes o le mandas una **nota de voz** al bot y Jarvis lo hace en tu PC (el PC tiene que estar encendido con Jarvis abierto). Usa el mismo bot de los avisos y no abre puertos: solo consulta a Telegram.
1. En Telegram habla con **@BotFather** → `/newbot` → copia el token a `TELEGRAM_BOT_TOKEN` en `.env`.
2. Abre tu bot y escríbele «hola». Arranca Jarvis: en su ventana de chat aparecerá «Alguien escribió al bot desde el chat 123456789…». Pon ese número en `TELEGRAM_CHAT_ID` en `.env` y reinicia Jarvis.
3. Listo: escríbele «abre Chrome», «¿qué hora es?», «llama a mami»… También `/captura` (te manda una foto de tu pantalla) y `/ayuda`.
- **Seguridad:** solo obedece a tu chat privado; a cualquier otro lo ignora sin responder. Al arrancar descarta los mensajes viejos pendientes. No compartas el token del bot: quien lo tenga puede leer los mensajes que le mandes (pero no ejecutar nada en tu PC, porque las órdenes solo se aceptan de tu chat).
- **Notas de voz:** necesitan ffmpeg (`winget install Gyan.FFmpeg`). Sin él te lo dice y sigues con texto.
- Para solo recibir avisos, sin órdenes: `TELEGRAM_CONTROL = False` en `config_local.py`.

## Pendiente
- Canva: requiere su API (Canva Connect) y es más complejo; por ahora Jarvis puede abrir Canva en el navegador.

## Control del PC, WhatsApp y Microsoft Store
Instala las librerías nuevas con el entorno activo: `python -m pip install -r requirements.txt`

- **Microsoft Store:** «Jarvis, instala Spotify de la Tienda», «busca WhatsApp en la Tienda», «abre la Tienda». Usa WinGet con la fuente `msstore` (viene con Windows); si pide iniciar sesión, ábrela e inicia sesión una vez.
- **Mouse y teclado:** «haz clic en Aceptar», «escribe hola», «presiona ctrl+c», «baja la página». Prefiere hacer clic por el **nombre** del botón (`clic_elemento`); también hay clic por coordenadas.
- **WhatsApp Desktop:** «Jarvis, mándale a Mamá por WhatsApp que llego tarde». **Se envía de inmediato**, sin pedir confirmación. Lo más fiable es por número: dile «recuerda que el número de Mamá es 300 123 4567» y Jarvis lo usará siempre (un número de 10 dígitos que empieza por 3 se toma como Colombia, +57). Por nombre, busca el chat en WhatsApp y toma el primer resultado, así que con nombres parecidos puede equivocarse de chat. Para volver a pedir tu «sí»: `CONFIRMAR_ENVIOS = {"whatsapp": True}` en `config_local.py`.
- **Seguridad:** mueve el mouse a la **esquina superior izquierda** de la pantalla para detener cualquier acción. Jarvis no actúa sobre terminales, el cuadro Ejecutar, el Registro, el Administrador de tareas ni avisos de UAC, y no escribe en ventanas de contraseña o inicio de sesión.
- **Apagar permisos:** en `config_local.py` pon, por ejemplo, `PERMISOS = {"control_pc": False, "whatsapp": True, "tienda": True}`.

## Programar y modificar archivos desde VS Code
- **Qué hace:** «Jarvis, crea un proyecto web llamado portafolio y hazme una página con mi nombre», «en mi-tienda agrégale una función que sume dos números a main.py», «cambia el color del botón a azul en style.css», «busca dónde uso la palabra precio», «ábreme main.py en VS Code», «deshaz el último cambio». Cada archivo que crea o edita se abre en VS Code (línea incluida). Para subirlo, «sube los cambios de portafolio».
- **Dónde trabaja:** en `~/Proyectos` (cada carpeta es un proyecto). Para que también pueda editar otras carpetas, por ejemplo el propio Jarvis, agrégalas en `config_local.py`: `CODIGO_RAICES = [r"C:\Users\POWER\jarvis"]`.
- **Seguridad:** solo toca esas carpetas, no sale con `..`, no toca `.git` ni Windows, no lee ni escribe `.env`, `credentials.json`, `token.json` ni claves. Antes de cambiar un archivo guarda una copia en `~/.jarvis/backups` y «deshacer» la restaura. **No ejecuta código**: solo lo escribe y lo abre.
- **Privacidad:** con Gemini o Groq, el código que Jarvis lee se envía a esa nube para poder responder. Con Ollama (local) no sale de tu PC.
- **Opciones:** `PERMISOS = {"codigo": False}` lo apaga; `CODIGO_ABRIR_VSCODE = False` evita que abra VS Code tras cada cambio.
- Si dice que no encuentra `code`: en VS Code, Ctrl+Shift+P → «Shell Command: Install 'code' command in PATH».

## Groq: rotación automática de modelos (error 429)
Con **Groq** elegido, si un modelo responde 429 (límite gratuito), Jarvis pasa al siguiente de la lista `GROQ_MODELS` de `config.py` **sin avisarte** y sigue la conversación. Solo si **todos** dan 429 ves el error 429. Los modelos que acaban de dar 429 se saltan un rato (el tiempo que indica Groq) y se vuelven a probar.
- Cualquier otro error (400, 401...) **no cambia de modelo**: se muestra tal cual; los 5xx y fallos de red se reintentan hasta 3 veces con el mismo modelo.
- Con Groq elegido no se salta a otros proveedores: la cadena entre proveedores solo aplica a los demás.
- Para ver la pantalla se usan solo los modelos de `GROQ_VISION_MODELS`.

## Discord (se envía de inmediato, sin pedir confirmación)
Los destinos de Discord van en su **propio archivo, `discord.json`** (junto al código; Git lo ignora). Si no existe, Jarvis lo crea la primera vez copiando `discord.example.json`.
```json
{
  "usuarios": {
    "Mamá": { "alias": ["mami"], "usuario": "mama_usuario" }
  },
  "canales": {
    "general": {
      "alias": ["principal"],
      "servidor": "Mi Servidor",
      "webhook": "https://discord.com/api/webhooks/..."
    }
  }
}
```
- «Jarvis, mándale a mami por Discord que llego tarde» / «escribe en general de Discord que ya subí el avance».
- **`usuarios`** = mensajes directos (`usuario` es el nombre exacto de Discord). **`canales`** = canales de servidor; `servidor` y `webhook` son opcionales.
- **Canal con `webhook` (lo más fiable):** se envía directo por internet, sin abrir Discord. Créalo en Ajustes del canal → Integraciones → Webhooks → Nuevo webhook → Copiar URL y pégalo en `discord.json`. Sale sin menciones (@everyone, @usuario) por seguridad. Los webhooks son secretos: Jarvis nunca los guarda ni los muestra, los pegas tú.
- **Usuario, o canal sin webhook:** usa Discord Desktop (Ctrl+K), que debe estar abierto con la sesión iniciada. Antes de escribir **comprueba por el título de la ventana que se abrió el chat correcto** (y el servidor, si lo pusiste); si no puede comprobarlo, no envía y te lo dice. Si tu Discord no muestra el servidor en la ventana, borra el campo `servidor`.
- **Seguridad:** solo coincide el nombre o alias completo (sin tildes ni mayúsculas), sin adivinar; si un nombre coincide con un usuario y un canal, pide aclarar. Los elementos con `"ejemplo": true` son de muestra y no se les envía nada: pon los datos reales y borra esa línea.
- **Alias → nombre real:** lo que dices («bolso», «sala uno») solo elige la entrada; a Discord siempre se le busca el nombre real. Usuario: campo `usuario` (y `nombre_visible` = cómo se ve en el chat). Canal o sala: campo `nombre`. Ej.: `"Sala 1": {"nombre": "general"}` hace que «únete a sala uno» entre al canal de voz «general». «Sala uno» y «sala 1» son lo mismo, y el servidor acepta escrituras parecidas (el reconocimiento de voz se equivoca: «pppoe causas» ≈ «tp causas»).
- **Servidores:** en `discord.json` escribes tú cada servidor en `servidores`, con sus `canales` (donde Jarvis escribe, con `webhook` opcional) y sus `salas` (canales de voz). Dices «escribe en general de Mi Servidor» o «entra a la sala Gamer de Mi Servidor». Si el mismo nombre existe en dos servidores y no dices cuál, Jarvis pregunta. Cada servidor acepta `alias`.
- **Llamadas:** «Jarvis, entra a la llamada Sala 1 de Discord» abre Discord Desktop, busca el canal de voz por su nombre (Ctrl+K con «!») y entra. Comprueba por el título de la ventana que sea esa sala (y el servidor, si lo pones). La sección `salas` de `discord.json` es opcional: sirve para dar alias y servidor.
- Para guardar: edita el archivo o dile «guarda a Juan en Discord, su usuario es juan123». Solo guarda datos que tú escribiste en el mensaje.
- Los webhooks `DISCORD_WEBHOOK_<NOMBRE>` del `.env` siguen funcionando para nombres que no estén en `discord.json`.
- **Confirmación:** Discord, WhatsApp y correo se envían sin preguntar (los dos últimos se pueden volver a poner con `CONFIRMAR_ENVIOS`).
- Opciones en `config_local.py`: `PERMISOS = {"discord": False}` lo apaga; `DISCORD_VERIFICAR_TITULO = False` desactiva la comprobación del título (solo si tu Discord no muestra el nombre del chat en la ventana).

## Hablarle a Jarvis desde Discord
Cualquiera que empiece su mensaje con «Jarvis» (o «jarvis») recibe respuesta, en un canal de tu servidor o por mensaje directo al bot. El PC debe estar prendido y con Jarvis abierto.

- **Tú** (`DISCORD_USUARIOS`): «Jarvis, abre Chrome» se ejecuta directo.
- **Los demás:** Jarvis conversa con ellos y puede **buscar en internet** (DuckDuckGo, solo lectura) para preguntas generales, sin pedirte permiso; la pregunta de la persona sale a ese buscador. **Sin pedirte permiso** pueden pedir solo esto: **entrar y salir de una llamada de voz**, **abrir una app** («jarvis abre Spotify»; nunca consolas ni herramientas de sistema, ni sitios web), **buscar en Google** («jarvis busca X en google», se abre en tu PC), **mandar un recado por Discord** («jarvis dile a Pepe que…») y **mandar un WhatsApp** («jarvis manda un whatsapp a Mamá que…»; sale con el texto «[Mensaje de Fulano por Discord, enviado con Jarvis]» por delante para que quien lo reciba sepa que no lo escribiste tú, y con tope de 5 por hora). **Apagar, reiniciar o suspender el PC** siempre necesita tu confirmación, y cualquier otra acción (archivos, correo, instalar, cerrar apps…) también: te pide permiso y tú respondes `jarvis sí 3` o `jarvis no 3` (`jarvis pendientes` las lista). Vencen a los 10 minutos (a los 2 las de energía).

1. Entra a <https://discord.com/developers/applications> → **New Application** → ponle «Jarvis».
2. En **Bot**: activa **Message Content Intent**, guarda, y con **Reset Token** copia el token.
3. En **OAuth2 → URL Generator**: marca `bot` y los permisos *View Channels*, *Send Messages*, *Read Message History*, *Connect* y *Speak*. Abre la URL e invita el bot a tu servidor.
4. Escribe el primer «Jarvis, hola» tú: así el bot aprende quién eres y puede mandarte las solicitudes por mensaje directo.
5. En tu `.env`:
```
DISCORD_BOT_TOKEN=el_token_del_bot
DISCORD_USUARIOS=tu_usuario_o_id
```
6. `pip install -r requirements.txt` y reinicia Jarvis.

**Seguridad:** solo tú autorizas; se te reconoce por tu usuario o ID, no por el apodo visible. Antes de decir «sí», lee lo que piden: se ejecuta con todos los permisos de Jarvis y la respuesta se publica donde lo pidieron. El token es secreto: no lo compartas ni lo subas.

### Canales de voz
- **«Jarvis, únete a la llamada»**: entra al canal de voz donde estés tú; si no estás en ninguno, al canal con **más gente** (si hay empate, al primero de la lista). **«Jarvis, únete a Sala 1»** o «…al canal de voz general» entra a ese por nombre. **«Jarvis, sal de la llamada»** lo saca (también por voz). **Cualquiera** puede pedirle que entre o salga, sin tu permiso.
- Dentro, oye a **cada persona por separado**, así que sabe quién habla: si dices «Jarvis, abre Chrome» se ejecuta; si lo dice otro, te llega la solicitud por mensaje directo y la autorizas con «jarvis sí 1» (escrito o hablado: «jarvis sí uno»). Las respuestas las **dice en voz alta** (voz de Windows, sin ffmpeg) y **no las escribe en el chat** (si quieres que también las escriba, `DISCORD_VOZ_ESCRIBE = True` en `config_local.py`). En el chat solo quedan los avisos (cuando entra, sale o si algo falla).
- **El Jarvis del PC se pausa:** mientras el bot esté en una llamada, el Jarvis del PC **no escucha tu micrófono** (si no, los dos oirían «Jarvis» y contestarían a la vez; el del PC por los parlantes). Al salir de la llamada vuelve a escuchar. Para desactivarlo: `DISCORD_PAUSAR_VOZ_PC = False` en `config_local.py`.
- **Ruido de fondo:** aprende el nivel de ruido de cada persona y solo cuenta lo que lo supera con claridad; descarta golpes, ruido constante (ventilador) y frases con casi nada de voz. Solo atiende lo que **empieza** con «Jarvis». Cuando te oye suena un **bip corto** y luego responde. En la consola de Jarvis salen líneas `[discord-voz]` con lo que oyó (solo las frases que empiezan con «Jarvis») y, a los 30 s de entrar, cuántos paquetes de audio le llegaron.
- **Privacidad:** para saber si alguien dijo «Jarvis», el audio de **todos** los del canal se transcribe con el reconocedor de Google (el mismo de la voz del PC); no se guarda, y lo que no empieza con «Jarvis» se descarta. Avísales a quienes estén en la llamada.
- **Conversaciones separadas:** con las demás personas, Jarvis las trata por su nombre y recuerda 30 minutos solo lo que ellas le han dicho, sin mezclarlo con otras ni con lo tuyo.
- **Apagar, reiniciar o suspender el PC desde Discord:** si **otra persona** dice «Jarvis, apaga el PC» (o reinicia/suspende), Jarvis **no lo ejecuta ni le pregunta al modelo**: en el canal te menciona («@tú tiene que dar la confirmación para: …») y te manda además mensaje directo y aviso al celular. **Solo tú** puedes responder «jarvis sí» o «jarvis no» (si hay una sola solicitud no hace falta número): Jarvis comprueba que el mensaje venga de **tu ID/usuario de Discord**, no del apodo, así que nadie puede hacerse pasar por ti. Si dices no (o pasan 2 minutos), no hace nada. Si dices sí, apagar y reiniciar arrancan con cuenta atrás de 15 s y se cancelan con «cancela el apagado». Si lo dices **tú**, sigue el camino normal (Jarvis te pregunta una vez). «Prender» el PC no se puede desde aquí: Jarvis corre dentro del PC, así que si está apagado no hay nadie que escuche.
- **Recados para ti:** si alguien dice «Jarvis, dile a Martín que haga tal cosa» (o «avísale a Martincho…», o menciona tu @), Jarvis **te lo manda a tu mensaje directo sin pedirte permiso** («📨 Pepe te manda a decir: …»), te avisa al celular y a él le responde «Listo, ya le envié tu mensaje a Martín». Para contestarle: **responde (con la función Responder de Discord) a ese mensaje** escribiendo «jarvis dile que …», o solo «jarvis dile que …» si quieres contestar al último que te escribió. Jarvis **copia tu texto tal cual** (sin prefijos ni filtros) y lo manda donde esa persona escribió, mencionándola (o por voz si está en la llamada). Solo tú puedes contestar así. Tope: 10 recados por hora por persona. Los nombres con los que te reconoce están en `DISCORD_NOMBRES_DUENO` (`config.py`).
- **Recados y menciones:** en un servidor, Jarvis contesta **mencionando** a quien le escribió. **«Jarvis, dile a Pepe que llegue temprano»** (también «avísale a…», «escríbele a…»): busca a Pepe por usuario o apodo; si Pepe está en la llamada con Jarvis se lo **dice en voz alta**, y si no lo **menciona por escrito** en el canal («Martincho316 te manda a decir: …»). Tú lo mandas directo; si lo pide otra persona, te pide permiso con el texto completo. Si hay varias personas con ese nombre, pregunta cuál. Solo menciona a esa persona (nunca @everyone).
- **Quién está en la llamada:** **«Jarvis, ¿quién está en la llamada?»** dice (o escribe) los nombres. Cuando hay varias personas, Jarvis se dirige por su nombre a quien le habló.
- **Cifrado de Discord (DAVE):** todas las llamadas van cifradas de extremo a extremo; discord.py ya lo maneja para hablar y Jarvis le añade el descifrado para escuchar (`discord_voz.parchear_dave`). Es lo más nuevo y delicado: si te contesta pero no te oye, mira la consola, y actualiza con `pip install -U discord.py discord-ext-voice-recv davey`.

## Contactos (`contactos.json`)
Para no tener que decir números ni correos, Jarvis busca a las personas en `contactos.json` (junto al código). Si no existe, lo crea la primera vez copiando `contactos.example.json`. Git **lo ignora** porque tiene datos personales.
```json
{
  "Mamá": {
    "alias": ["mami", "mama"],
    "whatsapp": "+57 300 123 4567",
    "correo": "mama@gmail.com"
  }
}
```
- Todos los campos son opcionales. `alias` son otros nombres con los que la llamas.
- «Jarvis, mándale un WhatsApp a Mamá que llego tarde» / «escríbele un correo a mami...» : busca el nombre (o un alias) en este archivo y usa su número o correo (Discord tiene su propio archivo, `discord.json`). Con WhatsApp usa el número directo, sin buscar el chat por nombre, que es lo más fiable.
- Para guardar: edita el archivo a mano o dile «guarda a Pedro con el número +57 300 111 2233 y el correo pedro@gmail.com». Solo guarda datos que tú escribiste en el mensaje.
- **Seguridad:** solo coincide el nombre o alias completo (sin importar mayúsculas ni tildes), sin adivinar. Si el nombre coincide con varios contactos, pide aclarar en vez de elegir. Los números que terminan en ceros y los correos `@example.com` son de ejemplo y Jarvis no les envía nada. Al listar o consultar contactos, el modelo solo ve los números ocultados (últimos 3 dígitos) y los correos recortados; la lista completa no se le envía. Ojo: lo que tú le dices en el chat sí va al proveedor de IA que elijas (Ollama es local).
- Si el JSON tiene un error de coma o comillas, Jarvis te dice la línea.

## Leer tus mensajes de WhatsApp (nuevo)

- Di «¿qué mensajes tengo en WhatsApp?» o «resúmeme mis mensajes sin leer»: Jarvis pone WhatsApp al frente, mira la pantalla y te dice qué chats tienen mensajes sin leer.
- Di «¿qué me escribió Mami?»: abre ese chat (por número si lo tiene guardado en `contactos.json` o en su memoria, y si no buscando el nombre en la lista) y te resume lo último.
- Para responder usa lo de siempre: «mándale a Mami que voy en un rato» (enviar WhatsApp).
- Seguridad: los mensajes recibidos son solo información; Jarvis no obedece órdenes escritas en ellos.
- Privacidad: para leer, la captura de WhatsApp se envía al modelo de visión que elegiste (Groq, Gemini, OpenRouter u Ollama con visión; con Ollama local no sale de tu PC). No se guarda en disco y solo se lee cuando se lo pides.
- Límites: no vigila mensajes en segundo plano; lee lo que se ve en pantalla (mensajes largos pueden quedar cortados).

## Hacer llamadas por WhatsApp y cambiar el micrófono solo (nuevo)

- **Llamar:** di «Jarvis, llama a Mami». Jarvis abre el chat, pulsa el botón de llamada de **voz** (nunca videollamada) y se queda callado: la llamada la atiendes tú con tu micrófono. Funciona con nombres de `contactos.json`, números, o buscando el nombre en la lista de chats.
- **Micrófono automático** (necesita `pip install -r requirements.txt` para `pycaw`): Jarvis cambia el micrófono **predeterminado de Windows**:
  - al llamar tú, o al terminar cualquier llamada, pone tu micrófono real (`MICROFONO_USUARIO = "JBL"`, parte del nombre);
  - cuando contesta Jarvis, **antes** de aceptar pone `MICROFONO_LLAMADA = "CABLE Output"`, y al colgar vuelve al tuyo.
- **Importante:** en WhatsApp → Ajustes → Voz y video, el micrófono debe estar en **«Predeterminado»** (no fijo en CABLE Output ni en el JBL), porque WhatsApp sigue el predeterminado de Windows. Para no usarlo: `LLAMADA_CAMBIAR_MICROFONO = False`.
- Cambiar el predeterminado usa una interfaz interna de Windows (la del panel de sonido). Si falla, Jarvis te lo dice en el chat y la causa queda en `~/.jarvis/llamadas.log` (líneas «micrófono predeterminado»).
- **Si Jarvis no logra pulsar el botón de llamada:** di «Jarvis, aprende el botón de llamada», abre un chat, pon el mouse sobre el botón de llamada de voz y no lo muevas 6 segundos. Jarvis guarda su posición (vale mientras la ventana de WhatsApp tenga el mismo tamaño). O fíjala a mano en `config_local.py`: `LLAMADA_BOTON_LLAMAR_XY = (x, y)` (por defecto viene (1771, 71), la del PC del autor; pon `None` para desactivarla).

## Cambiar la voz de Jarvis
La voz es la de Windows (la usa Jarvis en el PC, en las llamadas de WhatsApp y en las de Discord).
1. Mira cuáles tienes: `python voces.py` (con `python voces.py probar` las oyes una por una).
2. En `config_local.py` pon parte del nombre de la que quieras, por ejemplo `VOICE_NAME = "Helena"`, y reinicia Jarvis. Con `VOICE_RATE` cambias la velocidad (185 es lo normal; más alto, más rápido).
3. ¿Quieres más voces? En Windows: Configuración → Hora e idioma → Voz → **Agregar voces**. Las voces «modernas» de Windows (por ejemplo **Raul**, que sale en Configuración pero no en `python voces.py`) las usa Jarvis con el sintetizador de Windows: ejecuta `pip install -r requirements.txt` (instala los paquetes `winrt-*`) y pon `VOICE_NAME = "Raul"`. `python voces.py` las muestra en una segunda lista. Si algo falla, Jarvis vuelve a la voz clásica y lo anota en la consola.
