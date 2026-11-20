# pokemon-card-recognition

Riconoscimento di carte Pokémon da un'immagine, per una demo su visore Meta: il giocatore inquadra una carta e nel
gioco compare quel Pokémon. Set unico: **Megaevoluzione – Equilibrio Perfetto** (sigla **POR**, TCGdex `me03`), edizione
italiana. La demo gira solo sulle carte che l'autore possiede, non serve coprire tutto il set.

Il modello restituisce `immagine -> id Pokédex (+ nome + confidenza)`, oppure "nessuno" per carte non Pokémon,
estranee o con confidenza bassa. Obiettivo: riconoscere bene le carte della demo, non un sistema completo.

## Struttura

```
data/raw/me03_it/       124 carte pulite (PNG 600x825) + cards.csv
data/aug/me03/          viste sintetiche (JPEG 256x360): train|val|test/<classe>/<card_id>__<k>.jpg,
                        manifest.csv, classes.json  [DA RIGENERARE: vedi "Dataset sintetico"]
data/real/<classe>/     foto reali (solo valutazione, non versionate)
dataset/                augment.py (genera le viste), fetch_tcgdex.py (scarica le carte)
riconoscimento/         retrieval.py, evaluate.py (poi train.py, predict.py)
runs/<nome>/            esperimenti (non versionati)
```

## Dataset sintetico

- **Stato: le augmentation del vecchio set (Segreto Fiabesco) sono state cancellate** e `data/aug/me03/` non esiste
  ancora: si genera quando ci sono le foto reali, imitandone lo stile (luce, fondo, riflessi). Previste 124 carte x 100
  viste = 12.400 immagini che simulano una carta su un tavolo (prospettiva, rotazione, riflessi,
  sfondi, blur, JPEG). 30% a testa in giù. Nessun flip orizzontale.
- **68 classi**: 67 Pokémon (91 carte; cartella = id Pokédex a 4 cifre, es. `0121`; più carte della stessa specie
  stanno nella stessa classe: Mega Starmie-ex, Starmie ex e le sue versioni rare sono tutte `0121`), `none` (33 carte:
  30 Allenatore + 3 Energia). Questo set non ha ACE SPEC, quindi non ci sono le classi Oggetto `9001`+ del set
  precedente. L'ordine ufficiale è `classes.json` (creato da `augment.py`).
- Lo **split è per vista** (indice `k`): train 000-069, val 070-084, test 085-099. Ogni carta compare in tutti gli
  split, quindi il test sintetico è **ottimista**: dice che il codice funziona, non quanto va sul reale.
- `manifest.csv`: `path, split, card_id, label`. Attenzione: `label` è senza zeri (`41`), le cartelle hanno 4 cifre.
- Classi sbilanciate nel train (da 70 a 2.310 immagini: `none` ha 33 carte): servono pesi per classe e metriche per classe.
- Rigenerazione (deterministica, seed 0; ogni modifica va fatta in un commit dedicato):
  `python dataset/augment.py --raw data/raw/me03_it --out data/aug/me03 --per-card 100 --max-scale 0.85`

## Foto reali: come acquisirle

Le foto reali sono l'**unico test onesto**. Non si usano mai per addestrare né per scegliere iperparametri.

- **Quali carte**: solo quelle che possiedi e userai nella demo. Le cartelle presenti in `data/real/` definiscono
  il set di valutazione.
- **Dove**: `data/real/<classe>/`, con la stessa cartella delle classi del dataset (id Pokédex a 4 cifre,
  `none` per Allenatori ed Energie). Il nome del file è libero (es. `0356_001.jpg`); formati JPEG o PNG.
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
