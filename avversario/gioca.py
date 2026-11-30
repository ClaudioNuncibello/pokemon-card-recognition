#!/usr/bin/env python3
"""
gioca.py - lotta da terminale contro l'avversario LLM, per provarlo senza visore.

Uso (dalla radice della repo), con le classi del dataset (id Pokédex a 4 cifre):
    avversario/venv/bin/python avversario/gioca.py 0405 0121     # Luxray (tu) contro Mega Starmie-ex
"""
import argparse

from llm import Avversario, gioca_turno
from lotta import Lotta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("giocatore", help="classe del tuo Pokémon (es. 0405)")
    ap.add_argument("avversario", help="classe del Pokémon avversario (es. 0121)")
    args = ap.parse_args()

    lotta = Lotta(args.giocatore, args.avversario)
    avversario = Avversario()
    while not lotta.finita():
        stato = lotta.stato()["pokemon"]
        for lato in ("giocatore", "avversario"):
            print(f"{lato:10} {stato[lato]['nome']:18} {stato[lato]['ps']}/{stato[lato]['ps_max']} PS")
        richiesta = lotta.richiesta("giocatore")
        for i, m in enumerate(richiesta["mosse_disponibili"]):
            print(f"  {i}) {m['move_id']} ({m['danno']} danni)")
        scelta = richiesta["mosse_disponibili"][int(input("Mossa: "))]["move_id"]
        for evento in gioca_turno(lotta, avversario, scelta):
            print(f"> {evento['lato']} usa {evento['mossa']}: {evento['danno']} danni")
            if "commento" in evento:
                print(f'  "{evento["commento"]}"')
    print("Vincitore:", lotta.vincitore() or "pareggio")


if __name__ == "__main__":
    main()
