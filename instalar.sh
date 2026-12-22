#!/usr/bin/env bash
# Uso: ./instalar.sh            instala ou atualiza
#      ./instalar.sh --remover  desinstala
set -euo pipefail

APP_ID="io.github.shovelcheco2.Nexo"
TARBALL="https://github.com/shovelcheco2/nexo/archive/refs/heads/main.tar.gz"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
BIN="$HOME/.local/bin"

if [[ "${1:-}" == "--remover" ]]; then
  gapplication action "$APP_ID" quit 2>/dev/null || true
  rm -rf "$DATA/nexo"
  rm -f "$BIN/nexo" "$BIN/nexo-toggle" \
        "$DATA/applications/$APP_ID.desktop" \
        "$DATA/icons/hicolor/scalable/apps/$APP_ID.svg" \
        "$DATA/dbus-1/services/$APP_ID.service" \
        "$CONFIG/autostart/$APP_ID.desktop"
  update-desktop-database "$DATA/applications" 2>/dev/null || true
  echo "Nexo removido. Se você criou um atalho de teclado para ele, apague em Configurações → Teclado."
  exit 0
fi

deps_ok() {
  /usr/bin/python3 - 2>/dev/null <<'PY'
import gi
import gi.events
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk
assert (Gtk.get_major_version(), Gtk.get_minor_version()) >= (4, 12)
assert (Adw.get_major_version(), Adw.get_minor_version()) >= (1, 5)
PY
}

if ! deps_ok; then
  . /etc/os-release 2>/dev/null || true
  echo "Faltam dependências: PyGObject 3.50+, GTK 4.12+ e libadwaita 1.5+. Instale com:" >&2
  case " ${ID:-} ${ID_LIKE:-} " in
    *" debian "*|*" ubuntu "*) echo "  sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1" >&2 ;;
    *" fedora "*) echo "  sudo dnf install python3-gobject gtk4 libadwaita" >&2 ;;
    *" arch "*) echo "  sudo pacman -S python-gobject gtk4 libadwaita" >&2 ;;
    *) echo "  (veja a seção Requisitos do README)" >&2 ;;
  esac
  echo "Depois rode este instalador de novo." >&2
  exit 1
fi

SRC="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [[ ! -d "$SRC/nexo" ]]; then
  SRC="$(mktemp -d)"
  trap 'rm -rf "$SRC"' EXIT
  curl -fsSL "$TARBALL" | tar xz -C "$SRC" --strip-components=1
fi

gapplication action "$APP_ID" quit 2>/dev/null || true
rm -rf "$DATA/nexo"
mkdir -p "$DATA/nexo"
cp -r "$SRC/nexo" "$DATA/nexo/"
find "$DATA/nexo" -name __pycache__ -prune -exec rm -rf {} +
install -Dm755 "$SRC/nexo.sh" "$BIN/nexo"
install -Dm755 "$SRC/nexo-toggle.sh" "$BIN/nexo-toggle"
install -Dm644 "$SRC/$APP_ID.desktop" "$DATA/applications/$APP_ID.desktop"
install -Dm644 "$SRC/$APP_ID.svg" "$DATA/icons/hicolor/scalable/apps/$APP_ID.svg"
# O GNOME Shell só relê o tema de ícones quando a data da pasta raiz muda.
touch "$DATA/icons/hicolor"

mkdir -p "$DATA/dbus-1/services" "$CONFIG/autostart"
cat > "$DATA/dbus-1/services/$APP_ID.service" <<SERVICE
[D-BUS Service]
Name=$APP_ID
Exec=$BIN/nexo --gapplication-service
SERVICE
cat > "$CONFIG/autostart/$APP_ID.desktop" <<AUTOSTART
[Desktop Entry]
Type=Application
Name=Nexo
Exec=$BIN/nexo --gapplication-service
NoDisplay=true
AUTOSTART

update-desktop-database "$DATA/applications" 2>/dev/null || true

bus() {
  gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
    --method "org.freedesktop.DBus.$1" "${@:2}" 2>/dev/null
}

# A versão antiga leva um instante para sair; enquanto ela tem o nome no D-Bus, a nova não inicia.
for _ in {1..50}; do
  [[ "$(bus NameHasOwner "$APP_ID")" == "(true,)" ]] || break
  sleep 0.1
done

if bus ReloadConfig >/dev/null && bus StartServiceByName "$APP_ID" 0 >/dev/null; then
  echo "Nexo instalado e em execução. Ele também inicia junto com a sessão."
else
  echo "Nexo instalado. Ele inicia no próximo login."
fi
echo "Para escolher o atalho de teclado, abra o Nexo pela grade de aplicativos."
