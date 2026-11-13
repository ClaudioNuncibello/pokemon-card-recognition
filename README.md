# pokemon-card-recognition

Riconoscimento di carte Pokémon da un'immagine, per una demo su visore Meta: il giocatore inquadra una carta e nel
gioco compare quel Pokémon. Set unico: **Scarlatto e Violetto – Segreto Fiabesco** (TCGdex `sv06.5`), edizione
italiana. La demo gira solo sulle carte che l'autore possiede, non serve coprire tutto il set.

Il modello restituisce `immagine -> id Pokédex (+ nome + confidenza)`, oppure "nessuno" per carte non Pokémon,
estranee o con confidenza bassa. Obiettivo: riconoscere bene le carte della demo, non un sistema completo.

![Esempi](data/aug/sv6pt5/preview.jpg)

*Esempi di viste sintetiche (il testo in alto a sinistra c'è solo in questa figura).*

## Struttura

```
data/raw/sv6pt5_it/     91 carte pulite (PNG 600x825) + cards.csv
data/aug/sv6pt5/        9.100 viste sintetiche (JPEG 256x360): train|val|test/<classe>/<card_id>__<k>.jpg,
                        manifest.csv, classes.json
data/real/<classe>/     foto reali (solo valutazione, non versionate)
dataset/                augment.py (genera le viste), fetch_tcgdex.py (scarica le carte)
riconoscimento/         retrieval.py, evaluate.py (poi train.py, predict.py)
runs/<nome>/            esperimenti (non versionati)
```

## Dataset sintetico

- 91 carte sorgente x 100 viste = 9.100 immagini che simulano una carta su un tavolo (prospettiva, rotazione, riflessi,
  sfondi, blur, JPEG). 30% a testa in giù. Nessun flip orizzontale.
- **58 classi**: 53 Pokémon (cartella = id Pokédex a 4 cifre, es. `0356`; più carte della stessa specie stanno nella
  stessa classe), 4 Oggetti (`9001`-`9004`), `none` (8 carte Allenatore). L'ordine ufficiale è `classes.json`.
- Lo **split è per vista** (indice `k`): train 000-069, val 070-084, test 085-099. Ogni carta compare in tutti gli
  split, quindi il test sintetico è **ottimista**: dice che il codice funziona, non quanto va sul reale.
- `manifest.csv`: `path, split, card_id, label`. Attenzione: `label` è senza zeri (`41`), le cartelle hanno 4 cifre.
- Classi sbilanciate nel train (da 70 a 560 immagini): servono pesi per classe e metriche per classe.
- Rigenerazione (deterministica, seed 0; ogni modifica va fatta in un commit dedicato):
  `python dataset/augment.py --raw data/raw/sv6pt5_it --out data/aug/sv6pt5 --per-card 100 --max-scale 0.85`

## Foto reali: come acquisirle

Le foto reali sono l'**unico test onesto**. Non si usano mai per addestrare né per scegliere iperparametri.

- **Quali carte**: solo quelle che possiedi e userai nella demo. Le cartelle presenti in `data/real/` definiscono
  il set di valutazione.
- **Dove**: `data/real/<classe>/`, con la stessa cartella delle classi del dataset (id Pokédex a 4 cifre, `9001`...,
  `none` per gli Allenatori). Il nome del file è libero (es. `0356_001.jpg`); formati JPEG o PNG.
- **Come**: con lo stesso dispositivo e la stessa pipeline del gioco. Salva l'immagine **che riceverebbe il
  modello** (il ritaglio raddrizzato dai marker), non la foto grezza dell'intero tavolo.
- **Quante**: 6-10 foto per carta (minimo 5), da più sessioni.
- **Cosa variare**: luce (giorno, lampada, penombra), distanza, piccole inclinazioni, carta a testa in giù (circa un
  terzo delle foto), con e senza bustina, riflessi sulle carte olografiche.
- **Carte da rifiutare**: foto di carte non Pokémon o di altri set in `data/real/estranee/` (servono per tarare la
  soglia di rifiuto; il codice non le legge ancora).
- **Privacy**: `data/real/` è nel `.gitignore`; la repo è privata, ma non pubblicare le foto senza decidere
  esplicitamente.

## Uso

```
venv/bin/python riconoscimento/retrieval.py --nome b1_dinov2s --modello dinov2-small --split val test real
venv/bin/python riconoscimento/evaluate.py --nome b1_dinov2s
```

## Note

Immagini e nomi italiani vengono da [TCGdex](https://tcgdex.dev); le carte sono © Pokémon / Nintendo / Creatures /
GAME FREAK. Uso interno di ricerca e didattica, nessuna licenza sulle immagini: non ridistribuire.
