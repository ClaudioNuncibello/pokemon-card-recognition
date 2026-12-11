# avversario

Lotta Pokémon 1 contro 1 tra la carta del giocatore e quella dell'avversario, entrambe riconosciute dal visore.
L'avversario è un LLM locale sul Mac (il Quest 3 non può eseguirlo): sceglie la mossa e la commenta.

## File

```
pokemon.json        dati di lotta delle 67 classi Pokémon del dataset (91 carte), da TCGdex in italiano
scarica_pokemon.py  rigenera pokemon.json a partire da riconoscimento/data/raw/me03_it/cards.csv
lotta.py            motore: PS, danni, debolezze, resistenze, turni. Tutta l'aritmetica sta qui
llm.py              avversario LLM (Qwen3-8B Q4_K_M via llama-cpp-python, Metal) e gioca_turno()
gioca.py            lotta da terminale contro l'LLM
server.py           server HTTP per il visore
```

## Dati (`pokemon.json`)

Una voce per **classe** del dataset (id Pokédex a 4 cifre, come le cartelle e l'output del riconoscitore):
`nome, carte, ps, tipo, debolezza, resistenza, mosse[{nome, danno, effetto}]`. `carte` elenca i `card_id` di
`cards.csv` di quella classe. Lo script verifica che:

- le carte siano esattamente le 91 Pokémon di `cards.csv` (nome e id Pokédex coincidono con TCGdex);
- ogni carta abbia PS, un solo tipo e almeno una mossa;
- le carte della stessa classe (versioni rare) abbiano dati identici, così la classe basta a sapere le mosse.

`danno` è quello stampato: intero, `"70×"`/`"120+"`, oppure `null` (mossa senza danno). Le carte Allenatore
ed Energia (classe `none`) non hanno voce: non fanno comparire nessun Pokémon.

## Regole (semplificate)

- Un Pokémon per parte, niente energie, panchina, premi o abilità. Il giocatore attacca per primo.
- Danno = numero stampato (`"70×"` vale 70, `null` vale 0). Gli effetti scritti sulle carte **non** si applicano.
- Debolezza al tipo dell'attaccante ×2, resistenza −30 (mai sotto 0).
- Vince chi porta l'altro a 0 PS. Dopo 30 mosse senza KO è pareggio: Spewpa, Haunter e Mega Skarmory-ex non
  hanno mosse con danno numerico.

## Avversario LLM

Per ogni mossa dell'avversario, due chiamate separate:

1. **scelta**: `lotta.richiesta("avversario")` (stato, mosse con danno già calcolato e `manda_ko`), temperatura 0,2,
   output vincolato da un JSON schema in cui `move_id` è un enum delle mosse disponibili;
2. **commento**: temperatura 0,9, testo libero in italiano. L'LLM riceve una cronaca del turno scritta dal motore
   in prima persona ("Io ho risposto con Supervolt: 200 danni al suo Rattata, che è andato KO. Ho vinto io la
   lotta."), con i numeri già calcolati e senza gli effetti delle carte (che non si applicano). Con un JSON a
   campi "giocatore"/"avversario" il modello confondeva i ruoli.

Il modello non è addestrato. Seed fisso (0). La modalità di ragionamento di Qwen3 è disattivata (`/no_think`).
Su M3 Pro: caricamento ~6 s, un turno dell'avversario (scelta + commento) ~3-4 s.

Prove fatte (2026-11-30): 12 scelte su 12 ottimali su 8 lotte casuali (mossa da KO quando c'è, altrimenti la
più dannosa). I commenti hanno ruoli e tono giusti, ma ogni tanto sbagliano un fatto (es. "non ti basta" dopo
un KO): sono colore, la verità sta sempre negli eventi restituiti dal motore.

## Installazione (Mac Apple Silicon)

```
uv venv --python 3.12 avversario/venv
CMAKE_ARGS="-DGGML_METAL=on" uv pip install --python avversario/venv/bin/python -r avversario/requirements.txt
```

Al primo avvio `llm.py` scarica da HuggingFace `Qwen/Qwen3-8B-GGUF` / `Qwen3-8B-Q4_K_M.gguf` (~5 GB).

## Uso

```
avversario/venv/bin/python avversario/gioca.py 0405 0121     # tu Luxray, l'LLM Mega Starmie-ex
avversario/venv/bin/python avversario/server.py --porta 8000
```

Server (una lotta alla volta):

```
POST /lotta  {"giocatore": "0405", "avversario": "0121"}  -> {"stato": ...}
POST /mossa  {"move_id": "Supervolt"}                      -> {"eventi": [...], "stato": ...}
```

Rigenerare i dati (serve la rete): `python3 avversario/scarica_pokemon.py`.
