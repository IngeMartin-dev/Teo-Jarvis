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

## Hablarle por voz (siempre escuchando)
Con `VOZ_MOVIL = True` (viene activado) Jarvis Móvil escucha todo el tiempo: dices **«Jarvis, abre WhatsApp»** y lo hace y te contesta **hablando**.
Mismas reglas que en el PC: **cada orden debe empezar con «Jarvis»**; lo que no la lleve se ignora (así no se mete en tus charlas). Única excepción, una frase: si dices solo «Jarvis» (responde «Dime») o si él te hace una pregunta.
Para que funcione hace falta, además:
1. Instalar desde F-Droid la app **Termux:API** (distinta de Termux) y abrirla una vez.
2. Ajustes → Aplicaciones → Termux:API → Permisos → **Micrófono: permitir**. (Termux también: Micrófono permitido.)
3. Haber ejecutado `pkg install termux-api` (el instalador ya lo hace).
**Límites de Android (no de Jarvis):** suena un pitido corto en cada ciclo de escucha; gasta bastante batería; si hay una llamada o otra app usando el micrófono, no escucha (y por eso no se mete en tus llamadas); con la pantalla apagada algunos celulares cortan el micrófono a las apps en segundo plano. Si te molesta el pitido o la batería, pon `VOZ_MOVIL = False` en `config_local.py` y usa las notas de voz de Telegram.
Esto es experimental: no lo he podido probar en un celular real.

## Uso diario
- Termux tiene que quedar abierto (el `termux-wake-lock` evita que Android lo duerma). En Ajustes → Batería → Termux → **Sin restricciones**.
- Si cambia el puerto de Depuración inalámbrica (al reiniciar el celular o cambiar de Wi-Fi), Jarvis reintenta solo con el último; si no, dile por Telegram «conecta el celular localhost:PUERTO_NUEVO».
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
