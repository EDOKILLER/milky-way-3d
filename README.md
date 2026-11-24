<p align="center"><img src="web/via_lattea.png" width="128" alt="Milky Way 3D icon"></p>

# Milky Way 3D

*Our galaxy seen from outside in 3D, with nebulae, clusters and bright stars in their true positions* — original Italian name: «Via Lattea 3D»

The Milky Way seen from outside, slowly rotating. Nebulae, clusters, supernova remnants and bright stars sit in their true position in the Galaxy (from their direction on the sky and their distance), each with a pin, a photo and a name. The galaxy itself is a reconstruction with about 150,000 points following the measured structure: the central bar, the bulge, the four spiral arms and the Orion Arm where the Sun is, about 26,000 light-years from the centre.

## Features

* Uses the database and photos of [Celestial Atlas](https://github.com/EDOKILLER/celestial-atlas)
* Click a pin: photo, data and a Wikipedia link (only if the page exists)
* Portable version for a USB stick: open the page with a double click, no Internet (`--esporta-chiavetta`)
* Executable with its own icon for Ubuntu and Windows 11

> **Language note.** The interface is in **Italian** (large, adjustable text); plots, PDF/PNG cards and scientific output are in **English**. Code comments are in Italian. The original Italian guide is [`LEGGIMI.txt`](LEGGIMI.txt).

**Version:** 1.6 (2026-11-09). **Status:** 1.5 built and tested (portable version); 1.6 adds the icon.

## Quick start

Requirements: Python 3.10+ (tested with Python 3.14 on Ubuntu) with `tkinter` (Ubuntu: `sudo apt install python3-tk`).

```bash
git clone https://github.com/EDOKILLER/milky-way-3d.git
cd milky-way-3d
python3 -m pip install -r requirements.txt

python3 via_lattea.py --autotest
python3 via_lattea.py        # opens the window
```

### Standalone executable

`bash crea_eseguibile_ubuntu.sh` builds a single-file executable with PyInstaller in a temporary virtual environment, runs the self-test, and adds the program with its icon to the application menu and the desktop (first time on GNOME: right-click → *Allow launching*). On Windows 11 install Python from python.org (tick *Add python.exe to PATH*) and double-click `crea_eseguibile_windows.bat`.

The build scripts were written for the author's machine: check the paths at the top before running them.

## Data sources and acknowledgements

Data are downloaded at run time from public services. If you publish results, please follow their acknowledgement policies:

* [Wikidata / Wikipedia](https://www.wikidata.org/)
* [VizieR catalogue service, CDS, Strasbourg (the Harvard mirror is used)](https://vizier.cds.unistra.fr/)

This project is independent and not endorsed by any of these institutions.

## License

Code: [BSD 3-Clause](LICENSE) © 2026 Edoardo Battistel. You can use, modify and redistribute it, also commercially, as long as you keep the copyright notice; the author's name may not be used to promote derived works without permission. If you use it in research, see [`CITATION.cff`](CITATION.cff).

---
Part of a series of astronomy programs by Edoardo Battistel — see also [X-rays from Black Holes](https://github.com/EDOKILLER/x-rays-from-black-holes) and the other repositories on [this profile](https://github.com/EDOKILLER?tab=repositories).
