#!/usr/bin/env bash
# =============================================================================
# Crea l'eseguibile "ViaLattea3D" per Ubuntu, con la sua icona sulla Scrivania
# e nel menu delle applicazioni.            © 2026 Edoardo Battistel
#
# Uso:  cd ~/Claude/Astropy/programma_via_lattea/versione_1.6
#       bash crea_eseguibile_ubuntu.sh
# =============================================================================
set -e
cd "$(dirname "$(readlink -f "$0")")"

for f in via_lattea.py dati_atomo.py dati_galassia.py web/index.html web/app.js web/icona.png web/via_lattea.png web/via_lattea.ico; do
    [ -f "$f" ] || { echo "ERRORE: manca $f in questa cartella ($(pwd))."; exit 1; }
done

echo "=== 1/4  Ambiente Python per la compilazione ==="
VENV="$HOME/Claude/Astropy/venv_compila"
if [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "import PyInstaller" 2>/dev/null; then
    PY="$VENV/bin/python"
    echo "Uso l'ambiente già pronto: $VENV"
else
    echo "Ambiente $VENV non trovato: ne creo uno temporaneo (serve Internet)."
    [ -d .venv-build ] || python3 -m venv --system-site-packages .venv-build
    .venv-build/bin/python -m pip install --upgrade pip pyinstaller
    PY="$(pwd)/.venv-build/bin/python"
fi
"$PY" -c "import PIL, numpy" 2>/dev/null || {
    echo "Mancano Pillow o numpy: sudo apt install python3-pil python3-numpy"; exit 1; }

echo "=== 2/4  Creazione dell'eseguibile (un minuto circa) ==="
"$PY" -m PyInstaller --noconfirm --clean --onefile --console \
    --name ViaLattea3D \
    --add-data "web:web" \
    --hidden-import dati_atomo \
    --hidden-import dati_galassia \
    --hidden-import PIL.Image \
    --hidden-import numpy \
    --exclude-module astropy \
    --exclude-module matplotlib \
    --exclude-module scipy \
    --exclude-module tkinter \
    via_lattea.py

echo "=== 3/4  Verifica dell'eseguibile (autotest, senza rete) ==="
if ! ./dist/ViaLattea3D --autotest > autotest.txt 2>&1; then
    cat autotest.txt
    echo
    echo "L'autotest è FALLITO: i dettagli sono in $(pwd)/autotest.txt"
    echo "L'eseguibile non è stato installato. Invia autotest.txt per la correzione."
    rm -rf build ViaLattea3D.spec
    exit 1
fi
grep -E "^\[(ok|ERRORE)\]|AUTOTEST" autotest.txt

echo "=== 4/4  Installazione, icona nel menu e sulla Scrivania ==="
DEST="$HOME/.local/bin"
ICONE="$HOME/.local/share/icons/hicolor/512x512/apps"
mkdir -p "$DEST" "$HOME/.local/share/applications" "$ICONE"
cp web/via_lattea.png "$ICONE/via-lattea-3d.png"
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
cp dist/ViaLattea3D "$DEST/ViaLattea3D"
chmod +x "$DEST/ViaLattea3D"

# Terminal=true: si apre una finestra del terminale con i messaggi (la prima volta
# mostra la preparazione dei dati). Chiudendo quella finestra si chiude Via Lattea 3D.
cat > "$HOME/.local/share/applications/via-lattea-3d.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Via Lattea 3D
Comment=La nostra galassia in 3D con i suoi oggetti - © 2026 Edoardo Battistel
Exec=$DEST/ViaLattea3D
Icon=$ICONE/via-lattea-3d.png
Terminal=true
Categories=Science;Astronomy;Education;
Keywords=galassia;via lattea;3D;nebulose;ammassi;stelle;
EOF
chmod +x "$HOME/.local/share/applications/via-lattea-3d.desktop"
update-desktop-database -q "$HOME/.local/share/applications" 2>/dev/null || true

SCRIVANIA="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Scrivania")"
if [ -d "$SCRIVANIA" ]; then
    cp "$HOME/.local/share/applications/via-lattea-3d.desktop" "$SCRIVANIA/"
    chmod +x "$SCRIVANIA/via-lattea-3d.desktop"
    gio set "$SCRIVANIA/via-lattea-3d.desktop" metadata::trusted true 2>/dev/null || true
fi

rm -rf build ViaLattea3D.spec .venv-build

echo
echo "FATTO."
echo "  Eseguibile:  $DEST/ViaLattea3D   (copia anche in $(pwd)/dist/)"
echo "  Avvio:       cerca 'Via Lattea 3D' nel menu delle applicazioni,"
echo "               oppure doppio clic sull'icona sulla Scrivania"
echo "               (la prima volta: tasto destro -> 'Consenti avvio')."
echo "  Per chiudere: chiudi la finestra del terminale che si apre insieme alla pagina."
echo "  Chiavetta:   ViaLattea3D --esporta-chiavetta /media/$USER/NOME_CHIAVETTA"
