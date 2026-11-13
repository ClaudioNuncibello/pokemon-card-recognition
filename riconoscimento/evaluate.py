"""Valutazione comune delle baseline (B1, B2, B3): legge i punteggi salvati in runs/<nome>/scores_<split>.npz
e calcola le stesse metriche per tutte. Non sa nulla del modello: vede solo una matrice [immagini x 58 classi].

Uso:
    venv/bin/python riconoscimento/evaluate.py --nome b1_dinov2s
Scrive runs/<nome>/metrics.json e stampa un riepilogo.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

RADICE = Path(__file__).resolve().parent.parent


def top_k(punteggi, etichette, k):
    """Frazione di immagini in cui la classe vera è tra le k con punteggio più alto."""
    migliori = np.argsort(-punteggi, axis=1)[:, :k]           # indici delle k classi migliori, per riga
    return float((migliori == etichette[:, None]).any(axis=1).mean())


def valuta(dati):
    punteggi, etichette = dati["punteggi"], dati["etichette"]
    classi = [str(c) for c in dati["classi"]]
    previste = punteggi.argmax(axis=1)
    giuste = previste == etichette
    confidenza = punteggi.max(axis=1)                          # punteggio della classe scelta

    # Accuratezza per classe (solo classi presenti nello split)
    per_classe = {}
    for c in np.unique(etichette):
        m = etichette == c
        per_classe[classi[c]] = {"n": int(m.sum()), "top1": float(giuste[m].mean())}

    # Coppie (classe vera -> classe prevista) sbagliate più spesso
    errori = Counter((classi[e], classi[p]) for e, p in zip(etichette[~giuste], previste[~giuste]))
    confusioni = [{"vera": v, "prevista": p, "n": n} for (v, p), n in errori.most_common(10)]

    # Carte `none`: quante vengono (giustamente) riconosciute come none, e quante carte non-none
    # vengono scambiate per none (il gioco non farebbe comparire nulla).
    r = {
        "n": int(len(etichette)),
        "top1": float(giuste.mean()),
        "top5": top_k(punteggi, etichette, 5),
        "top1_media_per_classe": float(np.mean([v["top1"] for v in per_classe.values()])),
        "confidenza_media_giuste": float(confidenza[giuste].mean()),
        "confidenza_media_sbagliate": float(confidenza[~giuste].mean()) if (~giuste).any() else None,
        "per_classe": per_classe,
        "confusioni_piu_frequenti": confusioni,
    }
    if "none" in classi:
        idx_none = classi.index("none")
        vere_none = etichette == idx_none
        if vere_none.any():
            r["none_riconosciute"] = float((previste[vere_none] == idx_none).mean())
        if (~vere_none).any():
            r["non_none_scambiate_per_none"] = float((previste[~vere_none] == idx_none).mean())
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", required=True, help="nome dell'esperimento in runs/")
    args = ap.parse_args()

    cartella = RADICE / "runs" / args.nome
    metriche = {}
    for file in sorted(cartella.glob("scores_*.npz")):
        split = file.stem.replace("scores_", "")
        dati = np.load(file, allow_pickle=False)
        metriche[split] = valuta(dati)

    (cartella / "metrics.json").write_text(json.dumps(metriche, indent=2, ensure_ascii=False), encoding="utf-8")

    for split, m in metriche.items():
        print(f"\n=== {args.nome} / {split}  (n = {m['n']}) ===")
        print(f"top-1 {m['top1']:.4f} | top-5 {m['top5']:.4f} | top-1 media per classe {m['top1_media_per_classe']:.4f}")
        print(f"confidenza media: giuste {m['confidenza_media_giuste']:.3f}, "
              f"sbagliate {m['confidenza_media_sbagliate']:.3f}")
        if "none_riconosciute" in m:
            print(f"carte none riconosciute come none: {m['none_riconosciute']:.1%}")
        if "non_none_scambiate_per_none" in m:
            print(f"carte non-none scambiate per none: {m['non_none_scambiate_per_none']:.1%}")
        peggiori = sorted(m["per_classe"].items(), key=lambda kv: kv[1]["top1"])[:8]
        print("classi peggiori:", ", ".join(f"{c} {v['top1']:.0%}" for c, v in peggiori))
        print("confusioni più frequenti (vera -> prevista):",
              ", ".join(f"{c['vera']}->{c['prevista']} x{c['n']}" for c in m["confusioni_piu_frequenti"][:6]))


if __name__ == "__main__":
    main()
