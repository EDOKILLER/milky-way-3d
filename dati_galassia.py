# -*- coding: utf-8 -*-
"""
VIA LATTEA 3D - PREPARAZIONE DEI DATI
=====================================
© 2026 Edoardo Battistel

Dagli oggetti dell'Atlante Celeste tiene solo quelli della nostra galassia
(nebulose, ammassi, resti di supernova, stelle…), con le distanze di Wikidata
e HEASARC (stimate dal tipo quando mancano), li mette in coordinate galattiche,
cerca su Wikidata se esiste la pagina di Wikipedia (italiana o inglese) e crea
le miniature per i pin.
"""

import json
import math
import os
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

import dati_atomo as D

VERSIONE_DATI = 1
DIST_MAX = 300_000              # anni luce: oltre non è più la nostra galassia (tranne pochi globulari)
R0 = 26_000                     # distanza del Sole dal centro galattico (anni luce)
Z0 = 65                         # il Sole sta circa 65 anni luce sopra il piano
MINI = 96                       # lato delle miniature dei pin

# matrice da equatoriali J2000 a galattiche
_M = [[-0.0548755604, -0.8734370902, -0.4838350155],
      [+0.4941094279, -0.4448296300, +0.7469822445],
      [-0.8676661490, -0.1980763734, +0.4559837762]]


def galattiche(ra, dec):
    a, d = math.radians(ra), math.radians(dec)
    v = (math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d))
    x, y, z = (sum(_M[i][j] * v[j] for j in range(3)) for i in range(3))
    l = math.degrees(math.atan2(y, x)) % 360
    b = math.degrees(math.asin(max(-1, min(1, z))))
    return l, b


def wikipedia(codici_per_id):
    """{id: (titolo_it, titolo_en)} per i nomi di catalogo trovati su Wikidata."""
    codici = {}
    for oid, nomi in codici_per_id.items():
        for n in nomi:
            codici.setdefault(n, set()).add(oid)
    elenco = sorted(codici)
    out = {}
    passo = 300
    D._log(f"Wikipedia: controllo {len(elenco)} nomi su Wikidata…")
    for i in range(0, len(elenco), passo):
        valori = " ".join(json.dumps(c) for c in elenco[i:i + passo])
        q = f"""SELECT ?code ?it ?en WHERE {{
  VALUES ?code {{ {valori} }}
  ?item wdt:P528 ?code .
  OPTIONAL {{ ?ait schema:about ?item ; schema:isPartOf <https://it.wikipedia.org/> ; schema:name ?it . }}
  OPTIONAL {{ ?aen schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?en . }}
  FILTER(BOUND(?it) || BOUND(?en))
}}"""
        try:
            dati = D.scarica(D.URL_WIKIDATA, urllib.parse.urlencode({"query": q, "format": "json"}).encode(), 120)
            ris = json.loads(dati)["results"]["bindings"]
        except Exception as e:
            D._log(f"   richiesta {i // passo + 1}: {type(e).__name__}")
            continue
        for r in ris:
            it = r.get("it", {}).get("value", "")
            en = r.get("en", {}).get("value", "")
            for oid in codici.get(r["code"]["value"], ()):
                vit, ven = out.get(oid, ("", ""))
                out[oid] = (vit or it, ven or en)
        print(f"\r   {min(i + passo, len(elenco))}/{len(elenco)}", end="", flush=True)
        time.sleep(1)
    print()
    D._log(f"Wikipedia: {len(out)} oggetti con una pagina")
    return out


def prepara(cartella_atlante, cartella_out, riscarica=False):
    cartella_atlante, cartella_out = Path(cartella_atlante), Path(cartella_out)
    cartella_out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    tutti = [o for o in D.leggi_atlante(cartella_atlante) if o["ra"] is not None and o["dec"] is not None]
    # distanze: le stesse di Atomo Celeste (già scaricate, se c'è)
    trovati = {}
    for c in (cartella_atlante / "Atomo_celeste" / "distanze_wikidata.json", cartella_atlante / "distanze_wikidata.json",
              cartella_out / "distanze_wikidata.json"):
        if c.exists() and not riscarica:
            trovati.update({k: tuple(v) for k, v in json.loads(c.read_text(encoding="utf-8")).items()})
            D._log(f"Distanze da Wikidata già scaricate: {len(trovati)}")
            break
    else:
        try:
            trovati.update(D.wikidata(tutti))
            (cartella_out / "distanze_wikidata.json").write_text(json.dumps(trovati), encoding="utf-8")
        except Exception as e:
            D._log(f"Wikidata non disponibile ({type(e).__name__})")
    D.distanze_heasarc(tutti, trovati)
    stime = D.stima_mancanti(tutti, trovati)
    oggetti = []
    for o in tutti:
        if o["gruppo"] == "Galassie":
            continue
        if o["id"] in trovati:
            al, fonte, metodo = trovati[o["id"]]
            stato = 0
            if metodo == "redshift":
                continue                                     # un redshift vuol dire: fuori dalla galassia
        else:
            al, fonte, metodo = stime[o["id"]]
            if metodo == "ospite":
                continue                                     # dentro un'altra galassia (Nubi di Magellano, M 31…)
            stato = 2
        if al > DIST_MAX:
            continue
        o.update(al=al, fonte=fonte, stato=stato)
        oggetti.append(o)
    D._log(f"Oggetti della nostra galassia: {len(oggetti)} (su {len(tutti)} dell'Atlante)")
    stelle = [s for s in D.stelle_luminose(mag_max=4.5) if s[7]]  # solo stelle con distanza misurata
    # pagine di Wikipedia
    codici = {o["id"]: D.nomi_oggetto(o) for o in oggetti}
    for s in stelle:
        if s[6]:
            codici[f"HR{s[6]}"] = {f"HR {s[6]}"}
    cache_wiki = cartella_out / "wikipedia.json"
    if cache_wiki.exists() and not riscarica:
        wiki = {k: tuple(v) for k, v in json.loads(cache_wiki.read_text(encoding="utf-8")).items()}
        mancanti = {k: v for k, v in codici.items() if k not in wiki}
        if mancanti:
            wiki.update(wikipedia(mancanti))
    else:
        wiki = wikipedia(codici)
    cache_wiki.write_text(json.dumps(wiki, ensure_ascii=False), encoding="utf-8")
    # miniature e foto pulite
    ha_foto = miniature(oggetti, cartella_atlante, cartella_out)
    righe = []
    for o in oggetti:
        l, b = galattiche(float(o["ra"]), float(o["dec"]))
        w = wiki.get(o["id"], ("", ""))
        righe.append([o["id"], o["nome"], o.get("nomi_comuni") or "", o.get("altri_nomi") or "", o["gruppo"], o["tipo"],
                      o.get("costellazione") or "", round(float(o["ra"]), 5), round(float(o["dec"]), 5),
                      round(l, 4), round(b, 4), round(o["al"], 1), o["stato"], o["fonte"], o.get("magnitudine"),
                      o.get("dimensione"), round(o.get("importanza") or 0, 2), 1 if o["id"] in ha_foto else 0, w[0], w[1]])
    righe_stelle = []
    for s in stelle:
        l, b = galattiche(s[0], s[1])
        w = wiki.get(f"HR{s[6]}", ("", ""))
        righe_stelle.append([s[5], s[0], s[1], round(l, 4), round(b, 4), s[2], s[3], s[4], s[6], w[0], w[1]])
    dati = {"versione": VERSIONE_DATI, "creato": datetime.now().strftime("%Y-%m-%d %H:%M"), "R0": R0, "Z0": Z0,
            "campi": ["id", "nome", "nomi_comuni", "altri_nomi", "gruppo", "tipo", "costellazione", "ra", "dec",
                      "l", "b", "anni_luce", "stato", "fonte", "mag", "dim", "importanza", "foto", "wiki_it", "wiki_en"],
            "campi_stelle": ["nome", "ra", "dec", "l", "b", "anni_luce", "mag", "bv", "hr", "wiki_it", "wiki_en"],
            "oggetti": righe, "stelle": righe_stelle}
    tmp = cartella_out / "dati.json.tmp"
    tmp.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, cartella_out / "dati.json")
    n_w = sum(1 for r in righe if r[18] or r[19])
    D._log(f"Pronto: {len(righe)} oggetti ({sum(1 for r in righe if r[12] == 0)} con distanza misurata, "
           f"{n_w} con Wikipedia), {len(righe_stelle)} stelle, in {(time.time() - t0) / 60:.1f} minuti")
    return dati


def miniature(oggetti, cartella_atlante, cartella_out):
    """Miniature quadrate per i pin (mini/<id>.jpg) e foto senza zone vuote (foto_pulite/)."""
    try:
        from PIL import Image
    except ImportError:
        D._log("Pillow non installato: pin senza foto (sudo apt install python3-pil)")
        return set()
    cf = Path(cartella_atlante) / "foto"
    mini, pulite = Path(cartella_out) / "mini", Path(cartella_out) / "foto_pulite"
    mini.mkdir(parents=True, exist_ok=True)
    pulite.mkdir(parents=True, exist_ok=True)
    fatte = set()
    con_foto = [o for o in oggetti if (cf / f"{o['id']}.jpg").exists()]
    for k, o in enumerate(con_foto):
        dest = mini / f"{o['id']}.jpg"
        if dest.exists() and dest.stat().st_mtime >= (cf / f"{o['id']}.jpg").stat().st_mtime:
            fatte.add(o["id"])
            continue
        try:
            im = Image.open(cf / f"{o['id']}.jpg")
            im.load()
            im = im.convert("RGB")
        except Exception:
            continue
        r = D.ritaglio_valido(im)
        if r == "vuota":
            continue
        if r:
            im = im.crop(r)
            im.save(pulite / f"{o['id']}.jpg", quality=90)
        im.resize((MINI, MINI), Image.LANCZOS).save(dest, quality=85)
        fatte.add(o["id"])
        if k % 200 == 0:
            print(f"\r   miniature {k}/{len(con_foto)}   ", end="", flush=True)
    print()
    D._log(f"Miniature: {len(fatte)}")
    return fatte
