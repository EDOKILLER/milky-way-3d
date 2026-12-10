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

Avvio:  ViaLattea3D (icona sulla Scrivania o nel menu, dopo crea_eseguibile_ubuntu.sh)
        python3 via_lattea.py                   apre la pagina 3D nel browser
        python3 via_lattea.py --prepara         rifà i dati
        python3 via_lattea.py --atlante <cartella>
        python3 via_lattea.py --autotest        prova senza rete
        python3 via_lattea.py --esporta-chiavetta <cartella> [--solo-miniature]
                                                versione portatile: pagina che si apre con un
                                                doppio clic, su Windows e Linux, senza Internet
        python3 via_lattea.py --importa-lista <file>
                                                aggiunge la lista scaricata dalla chiavetta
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
VERSIONE = "1.6"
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


def ambiente_pulito():
    """Ambiente per i programmi esterni (browser, Ricerca archivi FITS).
    L'eseguibile di PyInstaller cambia LD_LIBRARY_PATH: il browser lanciato con quello
    può non partire. Si rimette il valore originale."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        for k in ("LD_LIBRARY_PATH", "LD_PRELOAD"):
            orig = env.pop(k + "_ORIG", None)
            if orig is not None:
                env[k] = orig
            else:
                env.pop(k, None)
    return env


def apri_browser(url):
    """Apre la pagina nel browser predefinito (con l'ambiente originale)."""
    if sys.platform.startswith("linux") and shutil.which("xdg-open"):
        try:
            subprocess.Popen(["xdg-open", url], env=ambiente_pulito(), start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except OSError:
            pass
    webbrowser.open(url)


def gia_aperto():
    """Se Via Lattea 3D è già in funzione, restituisce l'indirizzo della sua pagina."""
    import urllib.request
    for porta in range(PORTA, PORTA + 20):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/info", timeout=0.5) as r:
                if json.loads(r.read()).get("nome") == NOME:
                    return f"http://127.0.0.1:{porta}/"
        except Exception:
            continue
    return None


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
# VERSIONE PORTATILE (CHIAVETTA)
# =============================================================================
# Una pagina aperta con un doppio clic (file://) non può caricare moduli JavaScript separati né
# leggere file con fetch: Three.js, OrbitControls e la pagina vengono uniti in un solo script
# dentro l'HTML, e i dati diventano dati/dati.js (window.DATI). Nessun programma da avviare.
NOME_CARTELLA_CHIAVETTA = "Via_Lattea_3D"
NOME_PAGINA_CHIAVETTA = "Apri Via Lattea 3D.html"


def _senza_chiusure(js):
    """Nel testo di uno <script> non devono comparire </script né <!--."""
    return js.replace("</script", "<\\/script").replace("<!--", "<\\!--")


def unisci_script(three_js, orbit_js, app_js):
    """Three.js + OrbitControls + pagina in un solo script classico (senza import/export)."""
    import re
    m = re.search(r"^export\s*\{([^}]*)\}\s*;?\s*$", three_js, re.M)
    if not m or re.search(r"^\s*(import|export)\b", three_js[:m.start()], re.M):
        raise ValueError("three.module.js: formato inatteso")
    nomi = [n.strip() for n in m.group(1).split(",") if n.strip()]
    if any(" as " in n for n in nomi):
        raise ValueError("three.module.js: esportazioni con 'as' non gestite")
    corpo_three = three_js[:m.start()] + three_js[m.end():]
    m2 = re.search(r"^import\s*\{([^}]*)\}\s*from\s*['\"][^'\"]+['\"]\s*;?", orbit_js, re.M)
    if not m2:
        raise ValueError("OrbitControls.js: formato inatteso")
    nomi_orbit = [n.strip() for n in m2.group(1).split(",") if n.strip()]
    corpo_orbit = orbit_js[:m2.start()] + orbit_js[m2.end():]
    corpo_orbit = re.sub(r"^export\s*\{\s*OrbitControls\s*\}\s*;?", "", corpo_orbit, flags=re.M)
    righe = app_js.split("\n")
    via = [r for r in righe if re.match(r"^import\b", r)]
    if len(via) != 2:
        raise ValueError("pagina: mi aspettavo 2 righe import")
    corpo_app = "\n".join(r for r in righe if not re.match(r"^import\b", r))
    return ('const THREE = (() => { "use strict";\n' + corpo_three + "\nreturn { " + ", ".join(nomi) + " };\n})();\n"
            'const OrbitControls = (() => { "use strict";\nconst { ' + ", ".join(nomi_orbit) + " } = THREE;\n"
            + corpo_orbit + "\nreturn OrbitControls;\n})();\n"
            '(() => { "use strict";\n' + corpo_app + "\n})();\n")


def pagina_portatile(index_html, script, icona_png=None):
    """La pagina della chiavetta. L'icona sta dentro la pagina (data URI): si vede nella
    scheda del browser e nella schermata di caricamento anche se la pagina viene spostata."""
    import base64
    import re
    h = re.sub(r'<script type="importmap">.*?</script>\s*', "", index_html, flags=re.S)
    if icona_png:
        uri = "data:image/png;base64," + base64.b64encode(icona_png).decode("ascii")
        h = h.replace('href="./web/icona.png"', f'href="{uri}"').replace('src="./web/icona.png"', f'src="{uri}"')
    tag = re.search(r'<script type="module" src="[^"]*app\.js"></script>', h)
    if not tag:
        raise ValueError("index.html: non trovo lo script della pagina")
    nuovo = ('<script src="dati/dati.js"></script>\n'
             '<script>if (!window.DATI) document.addEventListener("DOMContentLoaded", () => {'
             ' const e = document.getElementById("stato_car"); if (e) e.textContent ='
             ' "Non trovo dati/dati.js: tieni la pagina nella sua cartella, accanto a «dati»."; });</script>\n'
             "<script>\n" + _senza_chiusure(script) + "</script>")
    return h[:tag.start()] + nuovo + h[tag.end():]


LEGGIMI_CHIAVETTA = """VIA LATTEA 3D {versione} - versione portatile
{riga}
{copyright}

Per aprirla: doppio clic su «{pagina}».
Funziona su Windows e Linux (anche su computer vecchi) con un browser recente:
Chrome, Edge o Firefox. Non serve installare niente e non serve Internet.

Tieni la pagina nella sua cartella, accanto a «dati»: insieme formano il programma.
Si può copiare tutta la cartella «{cartella}» dove si vuole (anche sul disco).

Cosa c'è: la galassia in 3D, {n_ogg} oggetti con le loro schede e {n_stelle} stelle,
{n_foto} foto, le frecce per muoversi (Shift + frecce per girare, Pag su / Pag giù per
salire e scendere, + e - per avvicinarsi).

Differenze dal programma sul computer di casa:
  - Wikipedia si apre solo se il computer è collegato a Internet.
  - «Cerca i FITS» non c'è (serve Ricerca archivi FITS e Internet).
  - La «Lista da cercare» si salva nel browser del computer che stai usando.
    Con «Scarica la lista» (pannello a sinistra) la salvi in un file; a casa:
        ViaLattea3D --importa-lista lista_da_cercare_via_lattea.json
    e gli oggetti compaiono in Ricerca archivi FITS, tendina «Da cercare».

Dati preparati il {creato}; chiavetta creata il {oggi}.
"""


def _dimensione(n):
    for u in ("byte", "kB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "byte" else f"{n:.1f} {u}".replace(".", ",")
        n /= 1024


def esporta_chiavetta(atlante, dati, destinazione, solo_miniature=False, cartella_web=None):
    """Crea <destinazione>/Via_Lattea_3D: pagina + dati, da aprire con un doppio clic."""
    atlante, dati = Path(atlante), Path(dati)
    web = Path(cartella_web) if cartella_web else CARTELLA_PROGRAMMA / "web"
    dest = Path(destinazione).expanduser() / NOME_CARTELLA_CHIAVETTA
    d = json.loads((dati / "dati.json").read_text(encoding="utf-8"))
    script = unisci_script((dati / "lib" / "three.module.js").read_text(encoding="utf-8"),
                           (dati / "lib" / "OrbitControls.js").read_text(encoding="utf-8"),
                           (web / "app.js").read_text(encoding="utf-8"))
    icona = web / "icona.png"
    html = pagina_portatile((web / "index.html").read_text(encoding="utf-8"), script,
                            icona.read_bytes() if icona.is_file() else None)
    # file da copiare: miniature e (se richieste) foto, prima la copia ritagliata
    F = {c: i for i, c in enumerate(d["campi"])}
    copie = []
    for r in d["oggetti"]:
        if not r[F["foto"]]:
            continue
        nome = f"{r[F['id']]}.jpg"
        if (dati / "mini" / nome).is_file():
            copie.append((dati / "mini" / nome, dest / "dati" / "mini" / nome))
        if not solo_miniature:
            for sorgente in (dati / "foto_pulite" / nome, atlante / "foto" / nome):
                if sorgente.is_file():
                    copie.append((sorgente, dest / "dati" / "foto" / nome))
                    break
    if solo_miniature:                      # senza foto grandi la scheda mostra la miniatura
        for r in d["oggetti"]:
            r[F["foto"]] = r[F["foto"]] if (dati / "mini" / f"{r[F['id']]}.jpg").is_file() else 0
    totale = sum(a.stat().st_size for a, _ in copie) + len(html) + (dati / "dati.json").stat().st_size
    print(f"Destinazione: {dest}\nDa copiare: {len(copie)} immagini, in tutto circa {_dimensione(totale)}")
    dest.mkdir(parents=True, exist_ok=True)
    libero = shutil.disk_usage(dest).free
    if libero < totale * 1.05:
        raise OSError(f"spazio insufficiente: servono {_dimensione(totale)}, liberi {_dimensione(libero)}"
                      + ("" if solo_miniature else " (prova con --solo-miniature)"))
    (dest / "dati").mkdir(exist_ok=True)
    nuove = 0
    for k, (a, b) in enumerate(copie, 1):
        b.parent.mkdir(parents=True, exist_ok=True)
        if not (b.exists() and b.stat().st_size == a.stat().st_size):     # rifatta: copia solo le nuove
            shutil.copyfile(a, b)
            nuove += 1
        if k % 200 == 0 or k == len(copie):
            print(f"\r   immagini {k}/{len(copie)}   ", end="", flush=True)
    print()
    if solo_miniature and (dest / "dati" / "foto").is_dir():
        shutil.rmtree(dest / "dati" / "foto")
    (dest / "dati" / "dati.js").write_text("window.DATI = " + json.dumps(d, ensure_ascii=False, separators=(",", ":"))
                                           + ";\n", encoding="utf-8")
    (dest / NOME_PAGINA_CHIAVETTA).write_text(html, encoding="utf-8")
    icone_chiavetta(Path(destinazione).expanduser(), dest)
    n_foto = sum(1 for _, b in copie if b.parent.name == "foto")
    (dest / "LEGGIMI.txt").write_text(LEGGIMI_CHIAVETTA.format(
        versione=VERSIONE, riga="=" * (len(VERSIONE) + 37), copyright=COPYRIGHT, pagina=NOME_PAGINA_CHIAVETTA,
        cartella=NOME_CARTELLA_CHIAVETTA, n_ogg=len(d["oggetti"]), n_stelle=len(d["stelle"]),
        n_foto=n_foto if n_foto else "nessuna (solo miniature),",
        creato=str(d.get("creato", "?"))[:16], oggi=datetime.now().strftime("%d/%m/%Y %H:%M")),
        encoding="utf-8", newline="\r\n")                    # leggibile anche nel Blocco note di Windows
    print(f"Fatto: {nuove} immagini copiate ({len(copie) - nuove} già presenti).\n"
          f"Sulla chiavetta: doppio clic su «{NOME_PAGINA_CHIAVETTA}».")
    return dest


def icone_chiavetta(radice, dest):
    """Icona della chiavetta: autorun.inf (Windows; anche Ubuntu lo legge) e .xdg-volume-info (Linux).
    Si scrivono solo nella cartella principale di una chiavetta (punto di montaggio) e senza
    toccare un autorun.inf che non è nostro. Le icone vanno anche in dati/."""
    for nome in ("via_lattea.ico", "via_lattea.png"):
        sorgente = CARTELLA_PROGRAMMA / "web" / nome
        if sorgente.is_file():
            shutil.copyfile(sorgente, dest / "dati" / nome)
    if not os.path.ismount(radice) or not (dest / "dati" / "via_lattea.ico").is_file():
        return False
    autorun = radice / "autorun.inf"
    if autorun.exists() and NOME_CARTELLA_CHIAVETTA not in autorun.read_text(encoding="utf-8", errors="replace"):
        print("autorun.inf esiste già e non è di Via Lattea 3D: lascio l'icona della chiavetta com'è.")
        return False
    autorun.write_text(f"[autorun]\r\nicon={NOME_CARTELLA_CHIAVETTA}\\dati\\via_lattea.ico\r\nlabel=Via Lattea 3D\r\n",
                       encoding="ascii")
    (radice / ".xdg-volume-info").write_text(
        f"[XDG Volume Info]\nName=Via Lattea 3D\nIconFile={NOME_CARTELLA_CHIAVETTA}/dati/via_lattea.png\n", encoding="utf-8")
    print("Icona della chiavetta impostata (si vede dopo averla tolta e rimessa).")
    return True


def importa_lista(file):
    """Aggiunge alla lista condivisa gli oggetti scaricati dalla versione portatile."""
    nuovi = json.loads(Path(file).expanduser().read_text(encoding="utf-8"))
    if not isinstance(nuovi, list):
        raise ValueError("il file non contiene una lista")
    lista = leggi_lista()
    presenti = {x["nome"] for x in lista}
    aggiunti = 0
    for o in nuovi:
        if isinstance(o, dict) and o.get("nome") and o["nome"] not in presenti and "ra" in o and "dec" in o:
            lista.append({"nome": o["nome"], "ra": round(float(o["ra"]), 6), "dec": round(float(o["dec"]), 6),
                          "tipo": o.get("tipo", ""), "aggiunto": o.get("aggiunto") or datetime.now().strftime("%Y-%m-%d %H:%M")})
            presenti.add(o["nome"])
            aggiunti += 1
    salva_json(FILE_LISTA, lista)
    return aggiunti, len(lista)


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
                subprocess.Popen(cmd, start_new_session=True, env=ambiente_pulito())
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
    if "--importa-lista" in arg:
        i = arg.index("--importa-lista")
        try:
            aggiunti, tot = importa_lista(arg[i + 1])
            print(f"Lista da cercare: {aggiunti} oggetti aggiunti, {tot} in tutto ({FILE_LISTA}).")
        except (IndexError, OSError, ValueError) as e:
            print(f"Non riesco a importare la lista: {e}")
        return
    if "--atlante" in arg:
        i = arg.index("--atlante")
        cfg["atlante"] = arg[i + 1]
        salva_json(FILE_CONFIG, cfg)
    atlante = cartella_atlante(cfg)
    print(f"{NOME} {VERSIONE}  —  {COPYRIGHT}")
    if not any(a in arg for a in ("--prepara", "--esporta-chiavetta")):
        gia = gia_aperto()
        if gia:                       # già in funzione (per esempio doppio clic sull'icona due volte)
            print(f"Via Lattea 3D è già aperta: riapro la pagina {gia}")
            if "--senza-browser" not in arg:
                apri_browser(gia)
            time.sleep(2)
            return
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
    if "--esporta-chiavetta" in arg:
        i = arg.index("--esporta-chiavetta")
        if i + 1 >= len(arg):
            print("Indica la cartella della chiavetta, per esempio:  --esporta-chiavetta /media/edo/CHIAVETTA")
            return
        try:
            esporta_chiavetta(atlante, dati, arg[i + 1], solo_miniature="--solo-miniature" in arg)
        except (OSError, ValueError) as e:
            print(f"\nEsportazione non riuscita: {e}")
        return
    srv, porta = avvia_server(atlante, dati, cfg)
    url = f"http://127.0.0.1:{porta}/"
    print(f"\nPagina 3D: {url}\n(Il browser si apre da solo. Per chiudere Via Lattea 3D: Ctrl+C qui.)")
    if "--senza-browser" not in arg:
        threading.Timer(0.8, lambda: apri_browser(url)).start()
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
    v(urllib.request.urlopen(base + "/web/icona.png").read()[:4] == b"\x89PNG", "icona della pagina servita")
    v(gia_aperto() is not None, "programma già aperto riconosciuto")
    req = urllib.request.Request(base + "/api/lista", data=json.dumps({"nome": "M 42", "ra": 83.82, "dec": -5.39}).encode(),
                                 method="POST")
    v(json.loads(urllib.request.urlopen(req).read())["dentro"] is True, "lista da cercare")
    srv.shutdown()
    # versione portatile: unione degli script ed esportazione (Three.js finto)
    lib = d / "Via_lattea" / "lib"
    lib.mkdir(parents=True, exist_ok=True)
    (lib / "three.module.js").write_text("class Vector3 {}\nconst REVISION = '160';\nexport { REVISION, Vector3 };\n")
    (lib / "OrbitControls.js").write_text("import {\n\tVector3\n} from './three.module.js';\n"
                                          "class OrbitControls { constructor() { this.v = new Vector3(); } }\n"
                                          "export { OrbitControls };\n")
    try:
        dest = esporta_chiavetta(d, d / "Via_lattea", d / "chiavetta")
        pag = (dest / NOME_PAGINA_CHIAVETTA).read_text(encoding="utf-8")
        v("dati/dati.js" in pag and 'type="module"' not in pag and "importmap" not in pag, "pagina portatile senza moduli")
        v("const THREE = (() =>" in pag and "return { REVISION, Vector3 }" in pag, "Three.js unito nella pagina")
        v((dest / "dati" / "dati.js").read_text(encoding="utf-8").startswith("window.DATI = {"), "dati per la chiavetta")
        v('rel="icon" type="image/png" href="data:image/png;base64,' in pag and "./web/icona.png" not in pag,
          "icona dentro la pagina della chiavetta")
        v((dest / "dati" / "via_lattea.ico").is_file(), "icona .ico nella cartella dati")
        v((dest / "dati" / "mini" / "M42.jpg").exists() and (dest / "dati" / "foto" / "M42.jpg").exists(),
          "miniatura e foto copiate")
    except Exception as e:
        v(False, f"versione portatile ({type(e).__name__}: {e})")
    f = d / "lista_chiavetta.json"
    f.write_text(json.dumps([{"nome": "M 42", "ra": 83.82, "dec": -5.39}, {"nome": "B 33", "ra": 85.25, "dec": -2.46}]))
    v(importa_lista(f) == (1, 2), "lista della chiavetta importata (senza doppioni)")
    print("AUTOTEST SUPERATO" if ok else "AUTOTEST FALLITO")
    return d if ok else None


if __name__ == "__main__":
    if "--autotest" in sys.argv:
        sys.exit(0 if autotest() else 1)
    main()
