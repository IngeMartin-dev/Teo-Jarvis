# Jarvis Móvil: Jarvis dentro de tu celular Android (sin PC y sin cable)

Jarvis corre en el propio celular, dentro de **Termux**. Le escribes o le mandas una **nota de voz** por Telegram y él abre apps,
manda WhatsApp, llama, toca cosas mirando la pantalla, escribe y desliza. Usa un modelo **gratuito** (Groq o Gemini).

## Qué necesitas
- Android 11 o superior (para «Depuración inalámbrica»).
- **Termux** desde **F-Droid** (no la versión de Play Store, que está abandonada): https://f-droid.org/packages/com.termux/
- Un bot de Telegram (el mismo de los avisos sirve) y una clave gratuita de Groq (https://console.groq.com) o Gemini.

## Instalación (una sola vez)
1. Abre Termux, espera a que aparezca el `$` y escribe estas tres líneas, **una por una** (esperando a que termine cada una):
   `pkg install -y curl`
   `curl -fsSL https://raw.githubusercontent.com/IngeMartin-dev/Teo-Jarvis/main/movil/instalar_termux.sh -o instalar.sh`
   `bash instalar.sh`
2. `nano ~/Teo-Jarvis/.env` y rellena `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` y `GROQ_API_KEY` (o `GEMINI_API_KEY`).
   (Guardar en nano: Ctrl+O, Enter; salir: Ctrl+X. En Termux, Ctrl es el botón CTRL de la fila de teclas extra.)
3. **Emparejar el celular consigo mismo** (esto es lo único delicado):
   - Ajustes → Acerca del teléfono → toca 7 veces «Número de compilación» → Opciones de desarrollador → activa **Depuración inalámbrica** (tienes que estar conectado a un Wi-Fi).
   - Toca «Vincular dispositivo con código de sincronización»: aparece un código de 6 dígitos y una dirección `IP:puerto`.
   - Pon Termux en **pantalla dividida o ventana flotante** (para que el cuadro del código no se cierre) y escribe:
     `adb pair localhost:PUERTO_DEL_CUADRO CODIGO`
   - Luego, en la pantalla principal de Depuración inalámbrica, mira el **puerto** (distinto al anterior) y escribe:
     `adb connect localhost:PUERTO` → debe decir «connected». En el celular marca «Permitir siempre».
4. Arranca: `cd ~/Teo-Jarvis && termux-wake-lock && python jarvis_movil.py`
   (Si aún no pusiste `TELEGRAM_CHAT_ID`, escríbele «hola» a tu bot: en Termux aparece tu número; ponlo en `.env`, detén con CTRL+C y arranca de nuevo.)
   Te llega a Telegram «Jarvis Móvil listo en tu celular». Escríbele «abre WhatsApp» o «qué hay en mi celular».

## Hablarle por voz (siempre escuchando, sin pitidos)
En el celular la palabra clave es **«Martín»** (en el PC sigue siendo «Jarvis»): dices **«Martín, abre WhatsApp»** y lo hace y te contesta **hablando**.
- El micrófono queda abierto de forma continua. Cuando hablas se activa; cuando te callas (0,8 s) manda esa frase a transcribir; sin voz no hace nada. **No hay pitido.**
- **Cada orden debe empezar con «Martín»**; lo demás se ignora. Excepción de una frase: si dices solo «Martín» (responde «Dime») o si él te hace una pregunta.
- Se cambia el nombre en `config_local.py`: `WAKE_REGEX_MOVIL = r"^\W*(?:(?:hola|oye)\W+)?mart[ií]n\b\W*"` y `NOMBRE_MOVIL = "Martín"`.

**Hace falta (una sola vez):**
1. `pkg install pulseaudio` (el instalador nuevo ya lo trae).
2. Permiso de **Micrófono** para Termux (Ajustes → Aplicaciones → Termux → Permisos).
3. La app **Termux:API** (para que te conteste hablando) y `GROQ_API_KEY` en `.env` (para entenderte).
4. **Borrar `config_local.py`** si lo creaste con `VOZ_MOVIL = False`.

Al arrancar debe decir **«Escucha por voz activa (sin pitidos)»**. Si no puede abrir el micrófono con PulseAudio, te lo dice y usa el reconocedor de Android (con pitido). Para elegir tú: `VOZ_MOTOR = "continuo"` o `"android"`.
Termux muestra cada frase que oye: `[oí] «martín abre whatsapp» -> orden`; así ves si te oye bien.

**Privacidad y cupo:** las frases cortas (menos de 8 s) que Jarvis oye como voz se mandan a Groq para saber si empiezan por «Martín»; las largas (conversaciones) se descartan **sin enviarse**. Máximo 15 por minuto para cuidar el cupo gratis. Ajustes: `VOZ_UMBRAL` (sube si lo activa el ruido, baja si no te oye) y `VOZ_MAX_SEG`.
**Límites:** con mucho ruido de fondo puede oírte peor; mientras Jarvis procesa y habla no escucha; si hay una llamada o otra app usando el micrófono, puede no oírte. Es experimental: no lo he podido probar en un celular real.

## Uso diario
- Termux tiene que quedar abierto (el `termux-wake-lock` evita que Android lo duerma). En Ajustes → Batería → Termux → **Sin restricciones**.
- **Si se desconecta la Depuración inalámbrica** (pasa al cambiar de Wi-Fi, al reiniciar el celular o tras mucho rato con la pantalla apagada): Jarvis lo detecta cada minuto, intenta reconectar solo buscando la dirección nueva que anuncia el celular y te avisa por Telegram si lo logra o si no. Si no pudo: Ajustes → Opciones de desarrollador → **Depuración inalámbrica** (actívala si está apagada), mira la dirección IP:puerto de la pantalla principal y dile por Telegram «conecta el celular IP:puerto». **No hace falta emparejar de nuevo.**
- Para que Android no revoque el permiso cada cierto tiempo: Opciones de desarrollador → activa **«Inhabilitar tiempo de espera de autorización de adb»** (el nombre cambia según la marca).
- Arranque automático al encender el celular: instala **Termux:Boot** (F-Droid) y crea `~/.termux/boot/jarvis.sh` con
  `termux-wake-lock; cd ~/Teo-Jarvis && python jarvis_movil.py`. (Tras reiniciar, Android exige volver a activar la Depuración inalámbrica.)

## Límites honestos
- **Depuración inalámbrica solo funciona con el celular conectado a un Wi-Fi** (el de casa, el de un amigo o el «punto de acceso» de otro celular). Con solo datos móviles, Jarvis Móvil puede abrir Telegram pero no tocar la pantalla. Es una restricción de Android, no de Jarvis.
- Android no deja escribir tildes ni ñ por adb: las quita y te avisa.
- Apps con pantalla protegida (bancos, algunas) salen en negro y Jarvis no las ve.
- Si el celular está bloqueado, desbloquéalo tú: Jarvis no teclea PIN ni contraseñas.
- La versión de PC (con todas las herramientas de Windows) sigue siendo aparte; esta es la del celular.

## Seguridad
- Solo obedece a tu chat privado de Telegram (`TELEGRAM_CHAT_ID`); a cualquier otro lo ignora sin responder.
- No hay consola libre: cada orden al celular se arma con datos validados y entrecomillados.
- Los toques de pagar, comprar, eliminar… piden tu «sí». WhatsApp y llamadas solo con lo que tú pidas, nunca por lo que diga un mensaje.
- No compartas el token del bot ni tus claves. Para apagar la parte del celular: `PERMISOS = {"celular": False}` en `config_local.py`.

## Contactos, pantalla y mensajes (como en el PC)

- Para escribir o llamar basta decir el nombre: Jarvis lo busca en `contactos.json`, en la memoria y en los **Contactos del celular**. Si no lo encuentra, lo busca dentro de WhatsApp y comprueba con la pantalla que el chat sea el correcto antes de enviar.
- "Martín, ¿qué hay en mi pantalla?" usa la visión (`celular_ver`). Para leer mensajes: "abre WhatsApp y dime qué mensajes tengo".
- Las respuestas que proponga las enseña y **no las envía** hasta que tú las apruebes.
- También manda SMS normales ("mándale un SMS a mamá que ya voy").
- Si Android bloquea la lectura de Contactos por ADB, dile el número una vez y se guarda con `guardar_contacto`.

### Pasar tus contactos del PC al celular
`contactos.json` vive solo en el PC. Para que el celular también los conozca: en Telegram, en el chat con tu bot, **envía el archivo `contactos.json` como documento** (clip → Archivo). Jarvis Móvil lo mezcla con su libreta y responde «Contactos importados…». Solo se aceptan archivos `.json` de hasta 500 KB y solo desde tu chat.

### Agregar un contacto desde Telegram
En el chat del bot escribe `agrégame WhatsApp` y luego `300 1234567-Mamá` (número, guion, nombre). También sirve todo junto: `agrega whatsapp 300 1234567-Mamá`. Se guarda en la libreta del dispositivo donde corre el bot (el celular si usas Jarvis Móvil) y desde entonces basta decir «escríbele a Mamá». Si el nombre ya existe, actualiza su número.

## Datos en tiempo real (PC y celular)
Sin claves ni cuentas: «¿qué clima hace en Medellín?», «¿a cuánto está el dólar?», «convierte 50 euros a pesos», «precio del bitcoin», «noticias de Colombia», «busca en internet quién ganó el partido de ayer». En el celular, además: «¿cuánta batería tengo?» (`celular_info`).
Usa Open-Meteo, Google Noticias, open.er-api.com, CoinGecko y DuckDuckGo; lo que devuelven se trata como información, nunca como órdenes.

## Velocidad del celular
- **Atajos sin IA:** «Martín, abre WhatsApp», «sube el volumen», «llama a mamá», «escríbele a Ana que ya voy», «cuánta batería tengo», «qué clima hace en Cali» se ejecutan directo, sin esperar al modelo.
- **Una sola vuelta al modelo** cuando la acción es simple (abrir, llamar, enviar…): responde con el resultado de la herramienta.
- **Modelos pequeños primero** (gpt-oss-20b, 8b…) y conexión reutilizada con Groq.
- **La frase se cierra a los 0,55 s de silencio** (`VOZ_SILENCIO_MS` en `config_local.py`: bájalo a 450 si quieres más rapidez; súbelo a 800 si te corta al respirar). `MOVIL_MODELOS_RAPIDOS = False` vuelve al orden de `GROQ_MODELS`.

## Cambiar la voz del celular
Por defecto la voz es más grave (`VOZ_TONO = 0.75`) y un poco más rápida. En `config_local.py` puedes ajustar: `VOZ_TONO` (0.6 muy grave, 1.0 normal), `VOZ_VELOCIDAD`, `VOZ_REGION` (por ejemplo `"MX"`, `"US"` o `"ES"`: cambia a otra voz si tu celular la tiene) y `VOZ_VARIANTE`. Para una voz masculina de verdad: Ajustes de Android → Salida de texto a voz → Google → Voz (español) y elige una voz masculina; Jarvis usa esa.

## Correo, calendario y Drive en el celular
Jarvis Móvil usa la misma autorización de Google del PC (sin instalar nada pesado). Solo hay que pasarla una vez:
1. En el PC (donde ya corriste `python google_auth.py`), abre la carpeta `.jarvis` de tu usuario y busca **`token.json`**.
2. Mándalo al chat de tu bot de Telegram **como archivo** (clip, Archivo). Jarvis lo guarda **solo en el celular** y **borra el mensaje** del chat; si no pudo borrarlo, bórralo tú: ese archivo da acceso a tu correo.
3. Prueba: «Martín, ¿qué correos tengo sin leer?», «¿qué tengo hoy en el calendario?», «agéndame dentista mañana a las 3 de la tarde», «dame el plan del día», «busca en mi Drive el contrato».
Para enviar correos exige que la dirección la hayas dicho tú o esté en `contactos.json`, y lo que diga un correo nunca se trata como una orden. Si Google pide permisos nuevos, repite `python google_auth.py` en el PC y vuelve a mandar `token.json`.

## Celular → PC («Martín, en el computador abre Claude»)
Desde el celular puedes mandarle órdenes al PC y el PC las ejecuta como si se las dijeras a él: «Martín, en el computador abre Claude», «Martín, por el PC llama a mi viejo por WhatsApp», «Martín, abre Spotify en el computador». El PC te contesta por voz en el celular. Sin esas palabras (computador, PC, portátil…), la orden se hace en el celular.

**Configuración (una vez):**
1. Inventa una clave secreta larga. En Termux (o en el PC): `python3 -c "import secrets;print(secrets.token_urlsafe(24))"` y copia el resultado.
2. Ponla **igual** en los dos `.env`: una línea `PC_REMOTO_CLAVE=la_clave` en el `.env` del PC (carpeta de Jarvis) y otra en el del celular (`~/Teo-Jarvis/.env`). Si ya existe esa línea vacía, edítala en vez de agregar otra.
3. `git pull` en los dos y reinicia Jarvis (PC) y Jarvis Móvil. El PC dirá «Control desde el celular activo».
El PC tiene que estar encendido, con Jarvis abierto y con internet.

**Seguridad:** las órdenes y respuestas viajan **cifradas y firmadas** con tu clave por un buzón público de ntfy.sh cuyo nombre sale de la clave: sin la clave nadie puede leerlas ni mandar órdenes; cada mensaje caduca a los 2 minutos y no se puede repetir. No compartas la clave. Para quitar el acceso, borra `PC_REMOTO_CLAVE` del `.env` del PC. Las órdenes recibidas pasan por el mismo cerebro y las mismas protecciones que cuando le hablas al PC.

### PC → celular («Jarvis, en el celular abre WhatsApp»)
Funciona al revés con la misma clave: desde el PC dices «Jarvis, en el celular abre WhatsApp», «Jarvis, en mi cel escríbele a Ana que ya voy» o «Jarvis, en el celular ¿qué hay en la pantalla?» y **Jarvis Móvil** lo ejecuta en el celular (sin cable ni ADB desde el PC) y te cuenta lo que pasó. Necesita que Jarvis Móvil esté abierto en Termux y con internet. Con `PC_REMOTO_CLAVE` puesta, «en el celular…» en el PC va por este camino en lugar del cable. Una orden recibida de un lado no se puede reenviar al otro (evita bucles).

## Si «Martín» no se oye
Termux ahora muestra lo que pasa: `[mic] escuchando · volumen máximo 120 (debe pasar de 160)` cada 20 s, `[mic] oí una frase de 1.3 s…`, `[oí] «…»` o `[mic] sin texto: <motivo>`. Si hablas y el volumen no pasa del umbral, acerca el celular o baja `VOZ_UMBRAL` en `config_local.py` (por ejemplo 100). Si dice «sin cupo de audio en Groq», espera unos minutos.

### Cuidar el cupo gratis de Groq (audio)
Jarvis Móvil solo manda a transcribir frases que parecen voz de verdad (mínimo 0,4 s de voz y casi toda la frase sonando, nada de golpes), recorta el silencio del final, descarta lo que dure más de 6 s, manda como máximo 6 frases por minuto, 600 s de audio por hora y 3600 por día, y si Groq dice «sin cupo» deja de enviar hasta que se libere. Se ajusta en `config_local.py`: `VOZ_MAX_POR_MINUTO`, `VOZ_PRESUPUESTO_HORA`, `VOZ_PRESUPUESTO_DIA`, `VOZ_MAX_SEG`. Si el sitio es muy ruidoso (TV, calle), sube `VOZ_UMBRAL` (por ejemplo 800).

### Motor de voz: Android (gratis) o continuo (Groq)
Por defecto (`VOZ_MOTOR = "android"`) el celular transcribe con el **reconocedor de Android**: no gasta nada de Groq, y solo si lo que oye empieza con «Martín» se lo manda a la IA; todo lo demás se descarta ahí mismo. Su costo: Android hace un pitido corto cada vez que empieza a escuchar. **Sin pitido y sin gastar cupo:** instala el transcriptor offline (whisper.cpp) en el celular: `bash ~/Teo-Jarvis/movil/instalar_whisper.sh` (tarda varios minutos, baja ~140 MB; para algo más rápido pasa `tiny`: `bash instalar_whisper.sh tiny` y pon `WHISPER_MODELO = "ggml-tiny.bin"`), y en `config_local.py` pon `VOZ_MOTOR = "local"`. Escucha con el micrófono abierto, transcribe en el propio celular y solo manda a la IA lo que empieza con «Martín». Si whisper.cpp no está instalado, vuelve solo al reconocedor de Android. Ojo: depende de qué tan rápido sea tu celular; si tarda, usa el modelo `tiny`. Para el micrófono sin pitido que transcribe con Groq (gasta cupo) pon `VOZ_MOTOR = "continuo"`. Si tu `config_local.py` ya tiene una línea `VOZ_MOTOR`, bórrala o cámbiala.
