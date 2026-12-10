#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIA LATTEA 3D - la nostra galassia in 3D, con i suoi oggetti
============================================================
© 2026 Edoardo Battistel

La Via Lattea ricostruita in 3D (barra, bracci, il Sole nel braccio di Orione)
che ruota piano; nebulose, ammassi, resti di supernova e stelle nella loro
posizione vera, con i pin dei nomi. Clic su un pin: foto, dati e Wikipedia.
Usa il database e le foto dell'Atlante Celeste.

Avvio:  python3 via_lattea.py                   apre la pagina 3D nel browser
        python3 via_lattea.py --prepara         rifà i dati
        python3 via_lattea.py --atlante <cartella>
        python3 via_lattea.py --autotest        prova senza rete
"""

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from datetime import datetime
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dati_atomo as D  # noqa: E402
import dati_galassia as G  # noqa: E402

NOME = "Via Lattea 3D"
VERSIONE = "1.0"
COPYRIGHT = "© 2026 Edoardo Battistel"
FILE_CONFIG = Path.home() / ".via_lattea_3d.json"
FILE_LISTA = Path.home() / ".lista_da_cercare_fits.json"      # condivisa con Atlante e Ricerca archivi
CARTELLA_PROGRAMMA = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
VERSIONE_THREE = "0.160.0"
FILE_THREE = {
    "three.module.js": f"https://cdn.jsdelivr.net/npm/three@{VERSIONE_THREE}/build/three.module.js",
    "OrbitControls.js": f"https://cdn.jsdelivr.net/npm/three@{VERSIONE_THREE}/examples/jsm/controls/OrbitControls.js",
}
PORTA = 8785


def carica_json(p, predefinito):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return predefinito


def salva_json(p, d):
    tmp = Path(str(p) + ".tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def cartella_atlante(cfg):
    """Stessa cartella usata dall'Atlante Celeste."""
    if cfg.get("atlante"):
        return Path(cfg["atlante"]).expanduser()
    a = carica_json(Path.home() / ".atlante_celeste.json", {})
    if a.get("cartella"):
        return Path(a["cartella"]).expanduser()
    r = carica_json(Path.home() / ".ricerca_archivi_fits.json", {})
    if r.get("cartella_dati"):
        return Path(r["cartella_dati"]).expanduser() / "Atlante_celeste"
    for n in ("Scrivania", "Desktop"):
        if (Path.home() / n / "Astronomia" / "Atlante_celeste").is_dir():
            return Path.home() / n / "Astronomia" / "Atlante_celeste"
    return Path.home() / "Atlante_celeste"


FILE_FACOLTATIVI = {}   # nessun file facoltativo


def scarica_facoltativi(cartella_lib):
    for nome, url in FILE_FACOLTATIVI.items():
        p = cartella_lib / nome
        if p.exists() and p.stat().st_size > 1000:
            continue
        try:
            print(f"Scarico {nome}…", flush=True)
            p.write_bytes(D.scarica(url, timeout=120, tentativi=1))
        except Exception as e:
            print(f"   {nome} non scaricato ({type(e).__name__}): la pagina funziona lo stesso")


def scarica_three(cartella_lib):
    cartella_lib.mkdir(parents=True, exist_ok=True)
    for nome, url in FILE_THREE.items():
        p = cartella_lib / nome
        if p.exists() and p.stat().st_size > 1000:
            continue
        print(f"Scarico {nome}…", flush=True)
        dati = D.scarica(url, timeout=120)
        if nome == "OrbitControls.js":
            dati = dati.replace(b"from 'three'", b"from './three.module.js'").replace(
                b'from "three"', b"from './three.module.js'")
        p.write_bytes(dati)


# =============================================================================
# LISTA "DA CERCARE" E RICERCA ARCHIVI FITS
# =============================================================================
def leggi_lista():
    d = carica_json(FILE_LISTA, [])
    return [x for x in d if isinstance(x, dict) and x.get("nome")] if isinstance(d, list) else []


def commuta_lista(o):
    lista = leggi_lista()
    if any(x["nome"] == o["nome"] for x in lista):
        lista = [x for x in lista if x["nome"] != o["nome"]]
        dentro = False
    else:
        lista.append({"nome": o["nome"], "ra": round(float(o["ra"]), 6), "dec": round(float(o["dec"]), 6),
                      "tipo": o.get("tipo", ""), "aggiunto": datetime.now().strftime("%Y-%m-%d %H:%M")})
        dentro = True
    salva_json(FILE_LISTA, lista)
    return dentro


def comando_ricerca(o, cfg):
    arg = ["--oggetto", o["nome"], "--coordinate", f"{float(o['ra']):.6f} {float(o['dec']):+.6f}"]
    candidati = []
    for k in ("programma_ricerca",):
        if cfg.get(k):
            candidati.append(Path(cfg[k]))
    a = carica_json(Path.home() / ".atlante_celeste.json", {})
    if a.get("programma_ricerca"):
        candidati.append(Path(a["programma_ricerca"]))
    w = shutil.which("RicercaArchiviFITS")
    if w:
        candidati.append(Path(w))
    candidati += [Path.home() / ".local" / "bin" / "RicercaArchiviFITS",
                  Path(sys.executable).parent / "RicercaArchiviFITS.exe"]
    for c in candidati:
        if c.is_file():
            return ([sys.executable, str(c)] if c.suffix == ".py" else [str(c)]) + arg
    return None


# =============================================================================
# SERVER LOCALE
# =============================================================================
class Gestore(SimpleHTTPRequestHandler):
    atlante = Path(".")
    dati = Path(".")
    cfg = {}

    def log_message(self, *a):
        pass

    def _mappa(self, percorso):
        p = urllib.parse.unquote(urllib.parse.urlparse(percorso).path)
        if p in ("/", "/index.html"):
            return CARTELLA_PROGRAMMA / "web" / "index.html"
        if p.startswith("/foto/"):                       # prima la copia ritagliata, se c'è
            pulita = (self.dati / "foto_pulite" / p[len("/foto/"):]).resolve()
            if pulita.parent == (self.dati / "foto_pulite").resolve() and pulita.is_file():
                return pulita
        for pref, base in (("/web/", CARTELLA_PROGRAMMA / "web"), ("/lib/", self.dati / "lib"),
                           ("/dati/", self.dati), ("/mini/", self.dati / "mini"), ("/foto/", self.atlante / "foto")):
            if p.startswith(pref):
                f = (base / p[len(pref):]).resolve()
                if base.resolve() in f.parents or f == base.resolve():
                    return f
        return None

    def translate_path(self, path):
        f = self._mappa(path)
        return str(f) if f else "/nonesiste"

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _json(self, d, codice=200):
        b = json.dumps(d, ensure_ascii=False).encode()
        self.send_response(codice)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/api/lista"):
            return self._json([x["nome"] for x in leggi_lista()])
        if self.path.startswith("/api/info"):
            return self._json({"nome": NOME, "versione": VERSIONE, "copyright": COPYRIGHT})
        return super().do_GET()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            o = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._json({"errore": "richiesta non valida"}, 400)
        if self.path.startswith("/api/lista"):
            try:
                return self._json({"dentro": commuta_lista(o)})
            except OSError as e:
                return self._json({"errore": str(e)}, 500)
        if self.path.startswith("/api/cerca"):
            cmd = comando_ricerca(o, self.cfg)
            if not cmd:
                return self._json({"errore": "Programma Ricerca archivi FITS non trovato. Indica il percorso "
                                             "nell'Atlante Celeste (Opzioni -> Programma Ricerca archivi FITS)."})
            try:
                subprocess.Popen(cmd, start_new_session=True)
                return self._json({"ok": True})
            except OSError as e:
                return self._json({"errore": str(e)})
        return self._json({"errore": "sconosciuto"}, 404)


def avvia_server(atlante, dati, cfg):
    Gestore.atlante, Gestore.dati, Gestore.cfg = Path(atlante), Path(dati), cfg
    for porta in range(PORTA, PORTA + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", porta), Gestore)
            return srv, porta
        except OSError:
            continue
    raise OSError("nessuna porta libera")


# =============================================================================
# PRINCIPALE
# =============================================================================
def barra(k, tot):
    print(f"\r   miniature {k}/{tot}   ", end="", flush=True)


def main():
    arg = sys.argv[1:]
    cfg = carica_json(FILE_CONFIG, {})
    if "--atlante" in arg:
        i = arg.index("--atlante")
        cfg["atlante"] = arg[i + 1]
        salva_json(FILE_CONFIG, cfg)
    atlante = cartella_atlante(cfg)
    print(f"{NOME} {VERSIONE}  —  {COPYRIGHT}")
    print(f"Atlante Celeste: {atlante}")
    if not (atlante / "oggetti.sqlite").exists():
        print("\nNon trovo il database dell'Atlante Celeste (oggetti.sqlite).\n"
              "Indica la cartella con:  python3 via_lattea.py --atlante <cartella>")
        input("Premi Invio per chiudere…")
        return
    dati = atlante / "Via_lattea"
    vecchi = carica_json(dati / "dati.json", {}).get("versione", 0) < G.VERSIONE_DATI if (dati / "dati.json").exists() else True
    if "--prepara" in arg or vecchi:
        print("\nPreparo i dati (oggetti della galassia, distanze, Wikipedia, miniature): qualche minuto…\n")
        G.prepara(atlante, dati, riscarica="--wikidata" in arg)
        print()
    try:
        scarica_three(dati / "lib")
    except Exception as e:
        print(f"\nNon riesco a scaricare Three.js ({type(e).__name__}): serve Internet solo la prima volta.")
        input("Premi Invio per chiudere…")
        return
    scarica_facoltativi(dati / "lib")
    srv, porta = avvia_server(atlante, dati, cfg)
    url = f"http://127.0.0.1:{porta}/"
    print(f"\nPagina 3D: {url}\n(Il browser si apre da solo. Per chiudere Via Lattea 3D: Ctrl+C qui.)")
    if "--senza-browser" not in arg:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nChiuso.")


def autotest():
    """Prova senza rete: coordinate galattiche, dati finti, preparazione, server, API."""
    import sqlite3
    import tempfile
    import urllib.request
    ok = True

    def v(c, t):
        nonlocal ok
        print(("[ok] " if c else "[ERRORE] ") + t)
        ok &= bool(c)
    l, b = G.galattiche(266.405, -28.936)
    v((l < 0.2 or l > 359.8) and abs(b) < 0.2, f"centro galattico in coordinate galattiche (l={l:.2f}, b={b:.2f})")
    l, b = G.galattiche(192.859, 27.128)
    v(b > 89.8, f"polo nord galattico (b={b:.2f})")
    d = Path(tempfile.mkdtemp(prefix="vialattea_"))
    con = sqlite3.connect(d / "oggetti.sqlite")
    con.execute("CREATE TABLE oggetti (id, nome, catalogo, altri_nomi, nomi_comuni, tipo_codice, gruppo, tipo, "
                "costellazione, ra, dec, dimensione, magnitudine, fonte_dati, importanza, fonte_foto, campo_foto)")
    righe = [("M42", "M 42", "Messier", "NGC 1976", "Nebulosa di Orione", "HII", "Nebulose a emissione", "regione HII",
              "Ori", 83.82, -5.39, 65, 4, "", 9, "", ""),
             ("M31", "M 31", "Messier", "NGC 224", "Galassia di Andromeda", "G", "Galassie", "galassia",
              "And", 10.68, 41.27, 190, 3.4, "", 9, "", ""),
             ("NGC2070", "NGC 2070", "NGC", "", "Tarantola", "HII", "Nebulose a emissione", "regione HII",
              "Dor", 84.68, -69.10, 40, 8, "", 6, "", ""),
             ("B33", "B 33", "Barnard", "", "Testa di Cavallo", "DrkN", "Nebulose oscure", "nebulosa oscura",
              "Ori", 85.25, -2.46, 6, None, "", 5, "", "")]
    con.executemany("INSERT INTO oggetti VALUES (" + ",".join("?" * 17) + ")", righe)
    con.commit()
    con.close()
    (d / "foto").mkdir()
    try:
        from PIL import Image
        Image.new("RGB", (800, 800), (120, 60, 80)).save(d / "foto" / "M42.jpg")
    except ImportError:
        pass
    (d / "distanze_wikidata.json").write_text(json.dumps({"M42": [1344, "Wikidata", "distanza"],
                                                           "M31": [2.5e6, "Wikidata", "distanza"]}))
    D.heasarc = lambda t: []
    D.scarica = lambda *a, **k: (_ for _ in ()).throw(OSError("niente rete"))
    dati = G.prepara(d, d / "Via_lattea")
    og = {r[0]: r for r in dati["oggetti"]}
    v("M42" in og and og["M42"][12] == 0, "M 42 nella galassia, distanza misurata")
    v("M31" not in og, "M 31 esclusa (è un'altra galassia)")
    v("NGC2070" not in og, "Tarantola esclusa (sta nella Grande Nube di Magellano)")
    v("B33" in og and og["B33"][12] == 2, "nebulosa oscura con distanza stimata")
    v(og["M42"][17] == 1 and (d / "Via_lattea" / "mini" / "M42.jpg").exists(), "miniatura del pin")
    global FILE_LISTA
    FILE_LISTA = d / "lista.json"
    srv, porta = avvia_server(d, d / "Via_lattea", {})
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{porta}"
    v(b"Via Lattea 3D" in urllib.request.urlopen(base + "/").read(), "pagina servita")
    v(len(urllib.request.urlopen(base + "/mini/M42.jpg").read()) > 100, "miniatura servita")
    req = urllib.request.Request(base + "/api/lista", data=json.dumps({"nome": "M 42", "ra": 83.82, "dec": -5.39}).encode(),
                                 method="POST")
    v(json.loads(urllib.request.urlopen(req).read())["dentro"] is True, "lista da cercare")
    srv.shutdown()
    print("AUTOTEST SUPERATO" if ok else "AUTOTEST FALLITO")
    return d if ok else None


if __name__ == "__main__":
    if "--autotest" in sys.argv:
        sys.exit(0 if autotest() else 1)
    main()
