#!/bin/zsh
set -eu
cd "${0:A:h}/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
choice=$(osascript -e 'button returned of (display dialog "¿Qué quieres ver?" with title "Bloodyfin" buttons {"Cancelar", "Biblioteca local", "Traer del mini-PC"} default button 3 cancel button 1)')
if [[ "$choice" = "Traer del mini-PC" ]]; then
  python3 mac/importar.py
fi
mkdir -p "$HOME/Movies/Bloodyfin"
./bloodyfin "$HOME/Movies/Bloodyfin" 8787 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in {1..50}; do
  kill -0 "$server" 2>/dev/null || exit 1
  if curl -fsS --max-time 1 -o /dev/null http://127.0.0.1:8787/ 2>/dev/null; then
    open http://127.0.0.1:8787/
    echo "Mantén esta ventana abierta mientras ves el vídeo. Pulsa Ctrl+C para cerrar Bloodyfin."
    wait "$server"
    exit
  fi
  sleep 0.1
done
echo "No se pudo iniciar Bloodyfin."
exit 1
