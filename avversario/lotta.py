"""
lotta.py - motore della lotta 1 contro 1. Tutta l'aritmetica sta qui, mai nell'LLM.

Regole semplificate (decise per il gioco, non sono le regole del TCG):
- un Pokémon per parte, niente energie, panchina, premi o abilità; il giocatore attacca per primo, poi si alterna;
- danno = numero stampato sulla mossa ("70×" e "120+" valgono 70 e 120, una mossa senza numero fa 0);
  gli effetti scritti sulla carta NON si applicano, sono solo testo descrittivo;
- debolezza al tipo dell'attaccante: danno ×2; resistenza: danno −30 (mai sotto 0);
- vince chi manda l'altro a 0 PS; dopo MAX_MOSSE mosse senza KO è pareggio (Spewpa, Haunter e
  Mega Skarmory-ex non hanno mosse con danno numerico, quindi senza limite la lotta potrebbe non finire).
"""
import json
import re
from pathlib import Path

POKEMON = json.loads((Path(__file__).parent / "pokemon.json").read_text(encoding="utf-8"))
MAX_MOSSE = 30
LATI = ("giocatore", "avversario")
ALTRO = {"giocatore": "avversario", "avversario": "giocatore"}


def danno_base(danno):
    """Danno stampato sulla carta -> intero: 200 -> 200, "70×" -> 70, "120+" -> 120, None -> 0."""
    if danno is None:
        return 0
    if isinstance(danno, int):
        return danno
    m = re.fullmatch(r"(\d+)[×+]", danno)
    assert m, f"formato di danno sconosciuto: {danno!r}"
    return int(m.group(1))


# Controllo all'avvio: ogni mossa del file ha un danno leggibile.
for _p in POKEMON.values():
    for _m in _p["mosse"]:
        danno_base(_m["danno"])


def danno_effettivo(attaccante, difensore, mossa):
    danno = danno_base(mossa["danno"])
    if difensore["debolezza"] == attaccante["tipo"]:
        danno *= 2
    if difensore["resistenza"] == attaccante["tipo"]:
        danno = max(0, danno - 30)
    return danno


class Lotta:
    def __init__(self, classe_giocatore, classe_avversario):
        assert classe_giocatore in POKEMON, f"classe senza Pokémon: {classe_giocatore}"
        assert classe_avversario in POKEMON, f"classe senza Pokémon: {classe_avversario}"
        self.pokemon = {"giocatore": POKEMON[classe_giocatore], "avversario": POKEMON[classe_avversario]}
        self.ps = {lato: self.pokemon[lato]["ps"] for lato in LATI}
        self.mosse_fatte = 0
        self.ultima_mossa = None   # {"lato", "mossa", "danno"} dell'ultimo attacco

    def di_turno(self):
        return LATI[self.mosse_fatte % 2]

    def finita(self):
        return min(self.ps.values()) == 0 or self.mosse_fatte == MAX_MOSSE

    def vincitore(self):
        """"giocatore", "avversario" o None (pareggio). Solo a lotta finita."""
        assert self.finita()
        for lato in LATI:
            if self.ps[ALTRO[lato]] == 0:
                return lato
        return None

    def mossa(self, lato, nome):
        trovate = [m for m in self.pokemon[lato]["mosse"] if m["nome"] == nome]
        assert len(trovate) == 1, f"{self.pokemon[lato]['nome']} non ha la mossa {nome!r}"
        return trovate[0]

    def attacca(self, lato, nome_mossa):
        assert not self.finita(), "la lotta è già finita"
        assert lato == self.di_turno(), f"non è il turno di {lato}"
        difensore = ALTRO[lato]
        danno = danno_effettivo(self.pokemon[lato], self.pokemon[difensore], self.mossa(lato, nome_mossa))
        self.ps[difensore] = max(0, self.ps[difensore] - danno)
        self.mosse_fatte += 1
        self.ultima_mossa = {"lato": lato, "mossa": nome_mossa, "danno": danno}
        return self.ultima_mossa

    def richiesta(self, lato):
        """JSON per l'LLM dal punto di vista di `lato` (che deve essere di turno): stato e mosse con danno già calcolato."""
        assert not self.finita() and lato == self.di_turno()
        difensore = ALTRO[lato]
        io, lui = self.pokemon[lato], self.pokemon[difensore]
        mosse = []
        for m in io["mosse"]:
            danno = danno_effettivo(io, lui, m)
            mosse.append({
                "move_id": m["nome"],
                "descrizione": m["effetto"],
                "danno": danno,
                "manda_ko": danno >= self.ps[difensore],
            })
        ultima = self.ultima_mossa
        return {
            "mosse_rimaste_prima_del_pareggio": MAX_MOSSE - self.mosse_fatte,
            "tuo_pokemon": {"nome": io["nome"], "tipo": io["tipo"], "ps": self.ps[lato], "ps_max": io["ps"]},
            "pokemon_avversario": {"nome": lui["nome"], "tipo": lui["tipo"], "ps": self.ps[difensore], "ps_max": lui["ps"]},
            # chi è di turno ha appena subito l'ultima mossa (None solo se attacca per primo)
            "ultima_mossa_subita": None if ultima is None else {"mossa": ultima["mossa"], "danno": ultima["danno"]},
            "mosse_disponibili": mosse,
        }

    def stato(self):
        """Stato completo per il client (Unity o terminale)."""
        return {
            "pokemon": {lato: {"nome": self.pokemon[lato]["nome"], "tipo": self.pokemon[lato]["tipo"],
                               "ps": self.ps[lato], "ps_max": self.pokemon[lato]["ps"],
                               "mosse": [m["nome"] for m in self.pokemon[lato]["mosse"]]} for lato in LATI},
            "di_turno": None if self.finita() else self.di_turno(),
            "finita": self.finita(),
            "vincitore": self.vincitore() if self.finita() else None,
        }
