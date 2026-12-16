#!/data/data/com.termux/files/usr/bin/bash
# Instala whisper.cpp en Termux para transcribir la voz EN EL CELULAR: sin pitido y sin gastar cupo de Groq.
# Uso:  bash ~/Teo-Jarvis/movil/instalar_whisper.sh      (tarda unos minutos y baja ~140 MB; deja el celular conectado)
# Después, en ~/Teo-Jarvis/config_local.py pon:   VOZ_MOTOR = "local"
set -e
MODELO="${1:-base}"
pkg install -y git cmake clang make wget </dev/null
cd "$HOME"
if [ -d whisper.cpp ]; then git -C whisper.cpp pull -q; else git clone --depth 1 https://github.com/ggml-org/whisper.cpp; fi
cd whisper.cpp
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j 4 --config Release
mkdir -p models
[ -f "models/ggml-$MODELO.bin" ] || wget -O "models/ggml-$MODELO.bin" "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-$MODELO.bin"
echo
echo "Listo. Ahora:"
echo "  1) nano ~/Teo-Jarvis/config_local.py   -> agrega:  VOZ_MOTOR = \"local\""
[ "$MODELO" = "base" ] || echo "     y   WHISPER_MODELO = \"ggml-$MODELO.bin\""
echo "  2) reinicia:  cd ~/Teo-Jarvis && python jarvis_movil.py"
