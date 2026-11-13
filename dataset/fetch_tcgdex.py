#!/usr/bin/env python3
"""
fetch_tcgdex.py - scarica da TCGdex le immagini italiane di un set, partendo da un cards.csv
già preparato (colonne: card_id, number, name, supertype, subtypes, rarity, pokedex_ids, label, image).

Perché: le carte fisiche sono in italiano, quindi il dataset sintetico parte da immagini italiane.

Cosa fa:
  1. legge <src>/cards.csv (con le etichette `label` già corrette a mano)
  2. chiede a TCGdex l'elenco del set nella lingua scelta e abbina le carte per NUMERO
     (sv6pt5-39 -> localId 039)
  3. scarica le immagini in <out>/<card_id>.png
  4. scrive <out>/cards.csv: stesse righe e stesse label, con `name` = nome nella lingua scelta

Esempio:
    python dataset/fetch_tcgdex.py --src data/raw/sv6pt5 --out data/raw/sv6pt5_it --tcgdex-set sv06.5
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True, help="cartella con il cards.csv di partenza")
    ap.add_argument("--out", required=True, help="cartella di output (es. data/raw/sv6pt5_it)")
    ap.add_argument("--tcgdex-set", required=True, help="id del set su TCGdex (es. sv06.5)")
    ap.add_argument("--lang", default="it", help="lingua (default: it)")
    ap.add_argument("--force", action="store_true", help="sovrascrive un cards.csv già esistente in --out")
    args = ap.parse_args()

    src, out = Path(args.src), Path(args.out)
    if (out / "cards.csv").exists() and not args.force:
        sys.exit(f"{out}/cards.csv esiste già: mi fermo. Usa --force per sovrascriverlo.")
    out.mkdir(parents=True, exist_ok=True)

    with open(src / "cards.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    r = requests.get(f"{API}/{args.lang}/sets/{args.tcgdex_set}", timeout=60)
    r.raise_for_status()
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
