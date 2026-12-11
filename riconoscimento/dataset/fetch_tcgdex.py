#!/usr/bin/env python3
"""
fetch_tcgdex.py - scarica da TCGdex le immagini italiane di un set e scrive il suo cards.csv
(colonne: card_id, number, name, supertype, subtypes, rarity, pokedex_ids, label, image).

Perché: le carte fisiche sono in italiano, quindi il dataset sintetico parte da immagini italiane.

Due modi:
  A) senza --src (set nuovo): costruisce il cards.csv dall'API di TCGdex, con questa regola per `label`:
       - carta Pokémon  -> id Pokédex della specie a 4 cifre (Mega Starmie-ex -> Starmie, 121)
       - Allenatore o Energia -> "none"
     card_id = <set>-<numero senza zeri>, es. me03-12
  B) con --src (modo storico, set sv06.5): legge <src>/cards.csv con le `label` già corrette a mano
     e abbina le carte per NUMERO.

In entrambi i casi poi scarica le immagini in <out>/<card_id>.png e scrive <out>/cards.csv con
`name` = nome nella lingua scelta.

Esempio (set Megaevoluzione - Equilibrio Perfetto, sigla POR):
    python riconoscimento/dataset/fetch_tcgdex.py --out riconoscimento/data/raw/me03_it --tcgdex-set me03
"""
import argparse
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

API = "https://api.tcgdex.net/v2"


def download(url, dest, retries=4):
    """Scarica un file; se esiste già (e non è vuoto) non lo riscarica."""
    if dest.exists() and dest.stat().st_size > 0:
        return True
    for _ in range(retries):
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 200 and r.content:
                dest.write_bytes(r.content)
                return True
        except requests.RequestException:
            pass
    return False


def costruisci_righe(set_id, lista_carte, lang):
    """Modo A: una riga di cards.csv per ogni carta del set, leggendo il dettaglio da TCGdex."""
    def dettaglio(c):
        for _ in range(4):
            try:
                r = requests.get(f"{API}/{lang}/cards/{c['id']}", timeout=60)
                if r.status_code == 200:
                    return r.json()
            except requests.RequestException:
                pass
        sys.exit(f"Impossibile leggere la carta {c['id']} da TCGdex")

    with ThreadPoolExecutor(8) as ex:
        dettagli = list(ex.map(dettaglio, lista_carte))

    righe = []
    for d in dettagli:
        numero = int(d["localId"])
        ids = d.get("dexId") or []
        if d["category"] == "Pokémon":
            if not ids:
                sys.exit(f"Carta Pokémon senza dexId: {d['id']} {d['name']}")
            label = str(ids[0])
        else:
            label = "none"          # Allenatore ed Energia: nessun Pokémon da far comparire
        righe.append({
            "card_id": f"{set_id}-{numero}",
            "number": str(numero),
            "name": d["name"],
            "supertype": d["category"],
            "subtypes": d.get("stage") or d.get("trainerType") or d.get("energyType") or "",
            "rarity": d.get("rarity", ""),
            "pokedex_ids": "|".join(str(i) for i in ids),
            "label": label,
            "image": "",
        })
    return righe


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", help="(opzionale) cartella con un cards.csv già etichettato; se manca, lo costruisce dall'API")
    ap.add_argument("--out", required=True, help="cartella di output (es. riconoscimento/data/raw/me03_it)")
    ap.add_argument("--tcgdex-set", required=True, help="id del set su TCGdex (es. me03)")
    ap.add_argument("--lang", default="it", help="lingua (default: it)")
    ap.add_argument("--force", action="store_true", help="sovrascrive un cards.csv già esistente in --out")
    args = ap.parse_args()

    out = Path(args.out)
    if (out / "cards.csv").exists() and not args.force:
        sys.exit(f"{out}/cards.csv esiste già: mi fermo. Usa --force per sovrascriverlo.")
    out.mkdir(parents=True, exist_ok=True)

    r = requests.get(f"{API}/{args.lang}/sets/{args.tcgdex_set}", timeout=60)
    r.raise_for_status()
    if args.src:
        with open(Path(args.src) / "cards.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    else:
        rows = costruisci_righe(args.tcgdex_set, r.json()["cards"], args.lang)
    # numero della carta (int) -> (url base immagine, nome nella lingua scelta)
    by_number = {int(c["localId"]): (c.get("image"), c["name"]) for c in r.json()["cards"]}

    jobs, missing = [], []
    for row in rows:
        n = int(row["number"])
        img_base, name_it = by_number.get(n, (None, None))
        if not img_base:
            missing.append(row["card_id"])
            continue
        row["name"] = name_it
        row["image"] = f"{row['card_id']}.png"
        jobs.append((f"{img_base}/high.png", out / row["image"]))
    if missing:
        sys.exit(f"Carte non trovate su TCGdex: {missing}")

    print(f"Scarico {len(jobs)} immagini ({args.lang}) in {out}/ ...")
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda j: download(*j), jobs))
    failed = [j[1].name for j, ok in zip(jobs, results) if not ok]
    if failed:
        sys.exit(f"Download fallito per: {failed}. Rilancia il comando: i file già scaricati restano.")

    fields = list(rows[0].keys())
    with open(out / "cards.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Fatto: {len(rows)} carte in {out}/")


if __name__ == "__main__":
    main()
