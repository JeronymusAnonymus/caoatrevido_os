#!/usr/bin/env bash
# Constroi C_A Tools.app (macOS) + zip. Corre em Linux ou Mac.
# A app usa o python3 do sistema Mac (python.org ou Xcode CLT, com
# tkinter). Sem assinatura Apple: no 1o arranque, clique direito >
# Abrir (Gatekeeper). Assinar/notarizar precisa de conta Apple paga.
set -euo pipefail
cd "$(dirname "$0")"
BUILD="$PWD/build"; APP="$BUILD/C_A Tools.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/app"
cp cao_tools.py cao_tools_core.py README.md "$APP/Contents/Resources/app/"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>C_A Tools</string>
<key>CFBundleDisplayName</key><string>C_A Tools</string>
<key>CFBundleIdentifier</key><string>pt.caostudios.cao-tools</string>
<key>CFBundleVersion</key><string>1.0</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleExecutable</key><string>cao-tools</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
cat > "$APP/Contents/MacOS/cao-tools" <<'SH'
#!/bin/bash
# C_A Tools (macOS): usa python3 com tkinter.
DIR="$(cd "$(dirname "$0")/../Resources/app" && pwd)"
for PY in /usr/local/bin/python3 /opt/homebrew/bin/python3 \
          /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
          /usr/bin/python3; do
  if [ -x "$PY" ] && "$PY" -c "import tkinter" 2>/dev/null; then
    exec "$PY" "$DIR/cao_tools.py" "$@"
  fi
done
osascript -e 'display alert "C_A Tools" message "Falta Python 3 com tkinter. Instala de python.org e tenta outra vez."'
exit 1
SH
chmod +x "$APP/Contents/MacOS/cao-tools"
python3 - <<'PY'
import zipfile, pathlib
app = pathlib.Path("build/C_A Tools.app")
with zipfile.ZipFile("build/C_A-Tools-macOS.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(app.rglob("*")):
        if p.is_file():
            info = zipfile.ZipInfo(str(p.relative_to("build")))
            info.external_attr = (0o755 if p.name == "cao-tools" else 0o644) << 16
            z.writestr(info, p.read_bytes())
print("build/C_A-Tools-macOS.zip criado")
PY
ls -lh "$BUILD/C_A-Tools-macOS.zip"; sha256sum "$BUILD/C_A-Tools-macOS.zip"
