set -e
R=pkg; rm -rf $R; mkdir -p $R/DEBIAN $R/usr/bin $R/usr/share/raposa-ia $R/usr/share/applications $R/usr/share/icons/hicolor/256x256/apps
cp app/*.py app/fox.png $R/usr/share/raposa-ia/
python3 -c "
from PIL import Image
f=Image.open('app/fox.png'); c=Image.new('RGBA',(28,28)); c.paste(f,(2,1))
c.resize((252,252),0).save('$R/usr/share/icons/hicolor/256x256/apps/raposa-ia.png')"
cat > $R/usr/bin/raposa-ia <<'X'
#!/bin/sh
exec /usr/bin/python3 /usr/share/raposa-ia/main.py "$@"
X
chmod 755 $R/usr/bin/raposa-ia
cat > $R/usr/share/applications/raposa-ia.desktop <<'X'
[Desktop Entry]
Type=Application
Name=Raposa IA
Comment=Mascote de IA para o desktop, com Gemini
Exec=raposa-ia
Icon=raposa-ia
Terminal=false
Categories=Utility;
StartupNotify=false
X
cat > $R/DEBIAN/control <<'X'
Package: raposa-ia
Version: 1.5.5
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-pyqt6, python3-pyqt6.qtmultimedia, libxcb-cursor0
Maintainer: Raposa IA <noreply@example.invalid>
Description: Mascote de IA em pixel art para o desktop
 Uma raposa animada que conversa com voce usando a API do Gemini.
X
dpkg-deb --root-owner-group -Zxz -b $R raposa-ia_1.5.5_all.deb
