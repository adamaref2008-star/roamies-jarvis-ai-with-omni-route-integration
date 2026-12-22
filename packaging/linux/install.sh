#!/bin/sh
# Installs Ultron for this user (no root). Unpack the download, then:  ./install.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/ultron"
INST="$DATA/installer"
mkdir -p "$INST" "${XDG_DATA_HOME:-$HOME/.local/share}/applications"
rm -rf "$INST/payload"
cp -R "$HERE/payload" "$HERE/bootstrap.py" "$HERE/uv" "$HERE/ultron.png" "$INST/"
missing=""
for lib in libportaudio.so.2 libxcb-cursor.so.0; do
  (ldconfig -p 2>/dev/null || /sbin/ldconfig -p) | grep -q "$lib" || missing="$missing $lib"
done
cat > "$INST/ultron" <<RUN
#!/bin/sh
exec "$INST/uv" run --no-project --python 3.12 "$INST/bootstrap.py" --payload "$INST/payload" --uv "$INST/uv" "\$@" >>"$DATA/ultron.log" 2>&1
RUN
chmod +x "$INST/ultron" "$INST/uv"
"$INST/uv" run --no-project --python 3.12 "$INST/bootstrap.py" --payload "$INST/payload" --uv "$INST/uv" --setup-only
cat > "${XDG_DATA_HOME:-$HOME/.local/share}/applications/ultron.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=Ultron
Comment=Your AI assistant
Exec="$INST/ultron"
Icon=$INST/ultron.png
Terminal=false
Categories=Utility;
ENTRY
echo "Installed. Open Ultron from your applications menu."
if [ -n "$missing" ]; then
  echo "Your system is missing:$missing"
  echo "On Ubuntu or Debian:  sudo apt install libportaudio2 libxcb-cursor0"
fi
