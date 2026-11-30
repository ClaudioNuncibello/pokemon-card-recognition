#!/usr/bin/env python3
"""
server.py - server HTTP per il gioco sul visore: una lotta alla volta, JSON in entrata e in uscita.

    POST /lotta  {"giocatore": "0405", "avversario": "0121"}  -> {"stato": ...}
    POST /mossa  {"move_id": "Supervolt"}                      -> {"eventi": [...], "stato": ...}

Le classi sono quelle del riconoscitore (id Pokédex a 4 cifre). Gli eventi sono la mossa del giocatore e,
se la lotta continua, quella dell'avversario con il suo "commento". Una richiesta non valida (classe senza
Pokémon, mossa inesistente, lotta finita) fa fallire l'assert: il client riceve 500 con il messaggio.
Dopo un errore la lotta può essere a metà turno: va ricominciata con /lotta.

Uso (dalla radice della repo):
    avversario/venv/bin/python avversario/server.py --porta 8000
"""
import argparse
import json
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer

from llm import Avversario, gioca_turno
from lotta import Lotta

AVVERSARIO = None   # il modello si carica una volta sola, all'avvio
LOTTA = None        # la lotta in corso


class Gestore(BaseHTTPRequestHandler):
    def do_POST(self):
        global LOTTA
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            if self.path == "/lotta":
                LOTTA = Lotta(corpo["giocatore"], corpo["avversario"])
                risposta = {"stato": LOTTA.stato()}
            elif self.path == "/mossa":
                assert LOTTA is not None, "nessuna lotta in corso: chiama prima /lotta"
                risposta = {"eventi": gioca_turno(LOTTA, AVVERSARIO, corpo["move_id"]), "stato": LOTTA.stato()}
            else:
                raise AssertionError(f"percorso sconosciuto: {self.path}")
            self._rispondi(200, risposta)
        except Exception as e:
            # Nessun recupero: l'errore arriva al client con il messaggio e il traceback resta nel log.
            traceback.print_exc()
            self._rispondi(500, {"errore": f"{type(e).__name__}: {e}"})

    def _rispondi(self, codice, dati):
        corpo = json.dumps(dati, ensure_ascii=False).encode("utf-8")
        self.send_response(codice)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)


def main():
    global AVVERSARIO
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--porta", type=int, default=8000)
    args = ap.parse_args()
    AVVERSARIO = Avversario()
    # 0.0.0.0: raggiungibile dal visore sulla stessa rete Wi-Fi
    print(f"In ascolto sulla porta {args.porta}", flush=True)
    HTTPServer(("0.0.0.0", args.porta), Gestore).serve_forever()


if __name__ == "__main__":
    main()
