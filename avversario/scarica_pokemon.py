#!/usr/bin/env python3
"""
scarica_pokemon.py - scarica da TCGdex (in italiano) i dati di lotta delle carte Pokémon del dataset
e scrive avversario/pokemon.json.

Le carte sono quelle di riconoscimento/data/raw/me03_it/cards.csv con supertype "Pokémon": nessuna in più, nessuna in meno.
Il file ha una voce per classe del dataset (id Pokédex a 4 cifre, come le cartelle: "0121"), perché il
riconoscitore restituisce la classe e non la singola carta. Le carte della stessa classe (versioni rare)
devono avere dati identici: lo script lo verifica e si ferma se non è così.

Ogni voce: nome, carte (card_id del dataset), ps, tipo, debolezza, resistenza, mosse [{nome, danno, effetto}].
`danno` è quello stampato sulla carta: intero, stringa con "×"/"+" (es. "70×") o null (mossa senza danno).

Uso (dalla radice della repo, serve la rete):
    python3 avversario/scarica_pokemon.py
"""
import csv
import json
import urllib.request
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
CARDS_CSV = RADICE / "riconoscimento/data/raw/me03_it/cards.csv"
USCITA = RADICE / "avversario/pokemon.json"
API = "https://api.tcgdex.net/v2/it/cards/me03-{:03d}"   # TCGdex usa il numero a 3 cifre (me03-028)


def voce_da_tcgdex(riga):
    """Scarica una carta e la riduce ai campi usati dalla lotta, controllando che sia quella del dataset."""
    with urllib.request.urlopen(API.format(int(riga["number"])), timeout=60) as r:
        d = json.load(r)
    assert d["category"] == "Pokémon", riga
    assert d["name"] == riga["name"], (d["name"], riga["name"])
    assert str(d["dexId"][0]) == riga["label"], (d["dexId"], riga["label"])
    assert isinstance(d["hp"], int) and d["hp"] > 0, riga
    assert len(d["types"]) == 1, (riga["card_id"], d["types"])

    debolezze = d.get("weaknesses") or []
    resistenze = d.get("resistances") or []
    assert len(debolezze) <= 1 and all(w["value"] == "×2" for w in debolezze), debolezze
    assert len(resistenze) <= 1 and all(w["value"] == "-30" for w in resistenze), resistenze

    mosse = [{"nome": a["name"], "danno": a.get("damage"), "effetto": a.get("effect")} for a in d["attacks"]]
    assert mosse, f"{riga['card_id']} senza mosse"
    assert len({m["nome"] for m in mosse}) == len(mosse), f"{riga['card_id']}: mosse con lo stesso nome"

    return {
        "nome": d["name"],
        "ps": d["hp"],
        "tipo": d["types"][0],
        "debolezza": debolezze[0]["type"] if debolezze else None,
        "resistenza": resistenze[0]["type"] if resistenze else None,
        "mosse": mosse,
    }


def main():
    with open(CARDS_CSV, newline="", encoding="utf-8") as f:
        righe = [r for r in csv.DictReader(f) if r["supertype"] == "Pokémon"]

    pokemon = {}   # classe -> voce
    for riga in righe:
        classe = f"{int(riga['label']):04d}"
        voce = voce_da_tcgdex(riga)
        if classe in pokemon:
            gia_vista = {k: v for k, v in pokemon[classe].items() if k != "carte"}
            assert gia_vista == voce, f"{riga['card_id']} diversa dalle altre carte della classe {classe}"
            pokemon[classe]["carte"].append(riga["card_id"])
        else:
            pokemon[classe] = {"nome": voce["nome"], "carte": [riga["card_id"]], **voce}
        print(riga["card_id"], classe, voce["nome"])

    assert set(pokemon) == {f"{int(r['label']):04d}" for r in righe}
    assert sum(len(v["carte"]) for v in pokemon.values()) == len(righe)
    USCITA.write_text(json.dumps(dict(sorted(pokemon.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(righe)} carte, {len(pokemon)} classi -> {USCITA.relative_to(RADICE)}")


if __name__ == "__main__":
    main()
