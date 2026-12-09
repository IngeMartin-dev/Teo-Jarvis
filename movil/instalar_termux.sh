#!/data/data/com.termux/files/usr/bin/bash
# Instala Jarvis Móvil dentro de Termux (el celular Android). Uso, dentro de Termux:
#   pkg install -y curl
#   curl -fsSL https://raw.githubusercontent.com/IngeMartin-dev/Teo-Jarvis/main/movil/instalar_termux.sh -o instalar.sh
#   bash instalar.sh
# (No lo ejecutes con «curl ... | bash»: pkg lee del teclado/entrada y se come el script.)
set -e
pkg update -y </dev/null
pkg install -y python git android-tools python-pillow termux-api pulseaudio </dev/null
pip install --break-system-packages requests 2>/dev/null || pip install requests
cd "$HOME"
if [ -d Teo-Jarvis ]; then git -C Teo-Jarvis pull; else git clone https://github.com/IngeMartin-dev/Teo-Jarvis.git; fi
cd Teo-Jarvis
[ -f .env ] || cp .env.example .env
echo
echo "Listo. Ahora:"
echo "  1) nano ~/Teo-Jarvis/.env   -> pon TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID y GROQ_API_KEY (o GEMINI_API_KEY)"
echo "  2) sigue movil/LEEME.md para emparejar el celular consigo mismo (una sola vez)"
echo "  3) termux-wake-lock && python jarvis_movil.py"
