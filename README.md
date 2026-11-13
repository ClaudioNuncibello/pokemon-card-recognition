# Segreto Fiabesco (`sv06.5`): scansioni sintetiche di carte Pokémon

Dataset di immagini sintetiche che simulano la **scansione di una carta Pokémon appoggiata su un tavolo da gioco**,
per addestrare e valutare modelli che riconoscono la carta (e quindi il Pokémon) a partire da un'immagine.
Copre un solo set, **Scarlatto e Violetto – Segreto Fiabesco** (TCGdex `sv06.5`), nella sua edizione **italiana**.

| | |
|---|---|
| Immagini | 9.100 (JPEG, 256 × 360 px, rapporto 5:7) |
| Carte sorgente | 91 (immagini italiane pulite, PNG 600 × 825 px) |
| Viste per carta | 100 |
| Classi | 58: 53 Pokémon, 4 Oggetti, 1 `none` (altri Allenatori) |
| Split | train 6.370 / val 1.365 / test 1.365 (70 / 15 / 15 viste per carta) |
| Formato | cartelle in stile `torchvision.datasets.ImageFolder` + `manifest.csv` + `classes.json` |
| Dimensione | circa 290 MB (262 MB immagini sintetiche, 27 MB carte sorgente) |

![Esempi](data/aug/sv6pt5/preview.jpg)

*24 campioni casuali generati con gli stessi parametri del dataset (non sono file del dataset). Il testo in alto a
sinistra, `card_id -> classe`, è sovrapposto solo in questa figura e non è presente nelle immagini.*

---

## 1. Struttura

```
data/
├── raw/sv6pt5_it/                       carte sorgente, pulite
│   ├── cards.csv                        metadati ed etichette delle 91 carte
│   └── sv6pt5-<n>.png                   immagine della carta (600 × 825)
└── aug/sv6pt5/                          dataset sintetico
    ├── train/<classe>/<card_id>__<k>.jpg
    ├── val/<classe>/<card_id>__<k>.jpg
    ├── test/<classe>/<card_id>__<k>.jpg
    ├── manifest.csv                     una riga per immagine (percorso, split, carta, etichetta)
    ├── classes.json                     elenco classi, indici, nomi delle carte
    └── preview.jpg                      figura di esempio
dataset/augment.py                               script che genera il dataset sintetico dalle carte sorgente
dataset/fetch_tcgdex.py                          script che ha scaricato le immagini italiane da TCGdex
```

## 2. Come trovare una vista

Ogni immagine sintetica si chiama **`<card_id>__<k>.jpg`** e sta in **`<split>/<classe>/`**:

```
data/aug/sv6pt5/test/0356/sv6pt5-19__091.jpg
                    │    │          └─ k = 091: indice della vista (000-099)
                    │    └─ card_id = sv6pt5-19  (Dusclops)
                    └─ classe = 0356 (id Pokédex di Dusclops)
```

- **`card_id`** identifica la carta nel set: `sv6pt5-<numero>`, dove il numero è quello stampato sulla carta.
  La carta pulita da cui deriva la vista è `data/raw/sv6pt5_it/<card_id>.png`.
- **`k`** è l'indice della vista, da `000` a `099`, e **determina lo split**:

  | Split | Viste `k` |
  |---|---|
  | train | `000` – `069` |
  | val | `070` – `084` |
  | test | `085` – `099` |

- **`classe`** è il nome della cartella: l'id Pokédex a 4 cifre (`0356`), un id Oggetto (`9001`–`9004`) oppure `none`.
  Più carte dello stesso Pokémon (versione normale, ex, illustration rare…) stanno nella **stessa classe**.

### Cercare per carta, classe o split

Il modo più comodo è **`manifest.csv`**, una riga per immagine:

```
path,split,card_id,label
test/0041/sv6pt5-27__085.jpg,test,sv6pt5-27,41
```

| Colonna | Significato |
|---|---|
| `path` | percorso relativo a `data/aug/sv6pt5/` |
| `split` | `train`, `val` o `test` |
| `card_id` | carta sorgente |
| `label` | id della classe **senza zeri iniziali** (`41`), oppure `none`. La cartella ha invece 4 cifre (`0041`) |

**Attenzione:** `label` (nel manifest e in `cards.csv`) è un numero senza zeri a sinistra, mentre le cartelle e
`classes.json` usano 4 cifre. La conversione è `f"{int(label):04d}"`.

### `classes.json`

```json
{
  "classes": ["0041", "0042", ..., "9004", "none"],
  "class_to_idx": {"0041": 0, "0042": 1, ..., "none": 57},
  "names": {"0041": ["Zubat"], "1014": ["Okidogi", "Okidogi-ex"], ...}
}
```

`class_to_idx` è l'ordinamento ufficiale delle classi (alfabetico, quindi `none` è l'ultima). `names` elenca i nomi
italiani delle carte di ciascuna classe.

### `cards.csv` (carte sorgente)

Una riga per carta, in `data/raw/sv6pt5_it/cards.csv`:

| Colonna | Significato |
|---|---|
| `card_id` | `sv6pt5-<numero>` |
| `number` | numero della carta nel set |
| `name` | nome italiano della carta |
| `supertype`, `subtypes`, `rarity` | categoria, sottotipi e rarità (valori tecnici in inglese, es. `Pokémon`, `Basic\|ex`, `Double Rare`) |
| `pokedex_ids` | id Pokédex nazionale del Pokémon; per gli Oggetti l'id assegnato (9001+) |
| `label` | etichetta della classe, come sopra |
| `image` | nome del file PNG della carta |

## 3. Etichette

- **Pokémon (53 classi)**: `label` = numero del Pokédex nazionale (`0006` = Charizard…). L'identificativo è la **specie**,
  non la carta: Pecharunt-ex normale, ultra rare e hyper rare sono tutte la classe `1025`.
  Gli id di sette specie recenti (Tapu Bulu 787, Alirasenti 988, Falenaferrea 994, Okidogi 1014, Munkidori 1015,
  Fezandipiti 1016, Pecharunt 1025) sono stati inseriti a mano, perché non presenti nei metadati di partenza.
- **Oggetti (4 classi)**: carte Allenatore di tipo Oggetto, una classe ciascuna, con id **9001–9004** (fuori
  dall'intervallo Pokédex): 9001 Laser Pericoloso, 9002 Barella Notturna, 9003 Poké Vitale A, 9004 Anfora Terrestre.
- **`none` (1 classe)**: gli altri Allenatori (Sostenitori, Stadi, Strumenti), 8 carte, una sola versione per nome.
  Rappresenta "nessun Pokémon".
- **Escluse**: le carte Energia (2) e le versioni rare duplicate degli Allenatori non Oggetto (6). Il set ha 99 carte,
  il dataset ne usa 91.

## 4. Generazione

Le viste sono generate da `augment.py` a partire dalle carte pulite. Ogni vista è una scena 256 × 360 px con una carta
su uno sfondo da tavolo. **Non c'è flip orizzontale** (testo e disegno specchiati non esistono nella realtà), né dita
o altri oggetti: la scansione è su un tavolo vuoto.

| Fase | Parametri (per vista, campionati a caso) |
|---|---|
| Dimensione | altezza della carta = 62 %–85 % dell'altezza dell'immagine; angoli arrotondati come sulle carte vere |
| Carta a testa in giù | rotazione di 180° con probabilità 0.3 (carta dell'avversario) |
| Colore | gamma 0.7–1.4, contrasto 0.75–1.25, luminosità ±0.12, bilanciamento del bianco ±12 %, saturazione 0.7–1.3 |
| Riflessi | probabilità 0.35: macchia di luce gaussiana oppure fascia diagonale (effetto olografico), intensità 0.15–0.7 |
| Posizione | rotazione nel piano con σ = 10°, limitata a ±20°; prospettiva: ogni angolo spostato fino al ±6 % delle dimensioni della carta; la carta può essere tagliata dal bordo dell'immagine, soprattutto se ruotata |
| Sfondo | superficie da tavolo quasi uniforme: legno (chiaro, scuro, naturale), grigio, bianco, nero, feltro verde/blu, rosso scuro, con variazione di luminosità, gradiente di luce, grana e, a volte, venature leggere |
| Ombra | morbida, sotto la carta |
| Fotocamera | blur gaussiano (σ 0.4–1.0, p = 0.15) **oppure** motion blur (p = 0.10), mai entrambi; riduzione e ingrandimento della risoluzione (fattore 0.6–0.85, p = 0.15); vignettatura (p = 0.3); rumore gaussiano (σ 0–0.05); ricompressione JPEG a qualità 35–95 |
| Salvataggio | JPEG, qualità 93 |

### Riproducibilità

Il dataset è deterministico. Ogni vista usa un generatore casuale inizializzato con `(seed, indice_carta, k)`, dove
`seed = 0`, `indice_carta` è la posizione della carta in `cards.csv` (da 0) e `k` l'indice della vista. Il risultato
non dipende dal numero di processi (`--workers`).

```bash
pip install opencv-python numpy
python dataset/augment.py --raw data/raw/sv6pt5_it --out data/aug/sv6pt5 --per-card 100 --max-scale 0.85
```

Generato con Python 3.14, OpenCV 5.0.0, NumPy 2.5.4. Con altre versioni delle librerie (in particolare il codec JPEG)
le immagini possono differire nei pixel pur mantenendo la stessa distribuzione.

## 5. Statistiche

- **Carte per classe**: 39 classi con 1 carta, 14 con 2, 4 con 4 (le specie con carta normale, ex e rare:
  Okidogi, Munkidori, Fezandipiti, Pecharunt), 1 con 8 (`none`).
- **Immagini per classe nel train**: da 70 (classe con una sola carta) a 560 (`none`). Le classi sono **sbilanciate**.
- **Rarità delle 91 carte**: Common 28, Uncommon 20, Illustration Rare 15, Rare 7, Double Rare 6, Ultra Rare 6,
  Special Illustration Rare 4, ACE SPEC Rare 3, Hyper Rare 2.
- **Tipo**: 79 Pokémon (49 Base, 23 Fase 1, 7 Fase 2) e 12 Allenatori (4 Oggetti, 4 Sostenitori, 2 Stadi, 2 Strumenti).

La tabella completa delle classi è in appendice.

## 6. Esempio di caricamento

Con PyTorch:

```python
import json
from torchvision.datasets import ImageFolder

base = "data/aug/sv6pt5"
with open(f"{base}/classes.json", encoding="utf-8") as f:
    meta = json.load(f)

train = ImageFolder(f"{base}/train")
assert train.class_to_idx == meta["class_to_idx"]   # stesso ordine delle classi
```

Con la sola libreria standard, scorrendo il manifest:

```python
import csv

with open("data/aug/sv6pt5/manifest.csv", newline="", encoding="utf-8") as f:
    test = [r for r in csv.DictReader(f) if r["split"] == "test"]
# r["path"] -> "test/0041/sv6pt5-27__085.jpg", r["card_id"] -> "sv6pt5-27"
```

## 7. Limiti e uso consigliato

- **Le immagini sono sintetiche**, create a partire da scansioni digitali pulite delle carte, non da fotografie. Il
  dataset **non contiene foto reali**.
- **Lo split è per vista, non per carta.** Ogni carta compare in train, val e test con trasformazioni diverse. Misura
  quindi la capacità di riconoscere la *stessa carta in condizioni nuove*, e il risultato sul test **è ottimista** per
  carte mai viste. Per una stima onesta bisogna valutare su foto o scansioni reali, tenute fuori da training e da ogni
  scelta di iperparametri.
- **Classi sbilanciate**: `none` pesa 8 volte una classe con una sola carta. Conviene usare pesi per classe o un
  campionamento bilanciato, e metriche per classe (non solo l'accuratezza globale).
- **`none` è eterogenea**: 8 carte Allenatore molto diverse tra loro, non rappresentano "tutto ciò che non è un Pokémon".
  Per rifiutare oggetti estranei serve comunque una soglia di confidenza o di similarità.
- **Pochi esempi indipendenti**: 39 classi hanno una sola carta, quindi la generalizzazione dipende interamente
  dalle trasformazioni.
- **Riflessi e olografico** sono simulati con effetti generici, non con la risposta ottica reale delle carte
  olografiche e delle illustration rare.
- **Un solo set, una sola lingua** (italiano).
- Le etichette di sette specie recenti sono state assegnate a mano (vedi §3).

## 8. Provenienza e copyright

Le immagini delle carte e i nomi italiani provengono da [TCGdex](https://tcgdex.dev) (set `sv06.5`, lingua `it`).
Le carte e le illustrazioni sono © Pokémon / Nintendo / Creatures / GAME FREAK. Questo dataset è destinato a uso
interno di ricerca e didattica: **non viene concessa alcuna licenza sulle immagini delle carte**, che restano dei
rispettivi titolari. Prima di ridistribuirlo fuori dal gruppo di lavoro, verificare i termini d'uso di TCGdex e del
titolare dei diritti.

---

## Appendice: classi

Le viste per classe sono 100 per ogni carta (70 train, 15 val, 15 test). Nella colonna "Carte" i numeri tra parentesi
sono i numeri delle carte nel set (`card_id = sv6pt5-<numero>`).

| Classe | Nome/i italiano/i | Carte (n. nel set) | Viste train / val / test |
|---|---|---|---|
| `0041` | Zubat | 1 (27) | 70 / 15 / 15 |
| `0042` | Golbat | 1 (28) | 70 / 15 / 15 |
| `0052` | Meowth | 1 (48) | 70 / 15 / 15 |
| `0053` | Persian | 2 (49, 78) | 140 / 30 / 30 |
| `0096` | Drowzee | 1 (16) | 70 / 15 / 15 |
| `0097` | Hypno | 1 (17) | 70 / 15 / 15 |
| `0116` | Horsea | 2 (10, 67) | 140 / 30 / 30 |
| `0117` | Seadra | 1 (11) | 70 / 15 / 15 |
| `0133` | Eevee | 1 (50) | 70 / 15 / 15 |
| `0169` | Crobat | 1 (29) | 70 / 15 / 15 |
| `0215` | Sneasel | 1 (13) | 70 / 15 / 15 |
| `0228` | Houndour | 1 (7) | 70 / 15 / 15 |
| `0229` | Houndoom | 2 (8, 66) | 140 / 30 / 30 |
| `0230` | Kingdra-ex | 2 (12, 80) | 140 / 30 / 30 |
| `0355` | Duskull | 2 (18, 68) | 140 / 30 / 30 |
| `0356` | Dusclops | 2 (19, 69) | 140 / 30 / 30 |
| `0359` | Absol | 1 (30) | 70 / 15 / 15 |
| `0453` | Croagunk | 1 (23) | 70 / 15 / 15 |
| `0454` | Toxicroak | 1 (24) | 70 / 15 / 15 |
| `0461` | Weavile | 1 (14) | 70 / 15 / 15 |
| `0477` | Dusknoir | 2 (20, 70) | 140 / 30 / 30 |
| `0488` | Cresselia | 2 (21, 71) | 140 / 30 / 30 |
| `0570` | Zorua | 2 (31, 75) | 140 / 30 / 30 |
| `0571` | Zoroark | 1 (32) | 70 / 15 / 15 |
| `0595` | Joltik | 1 (1) | 70 / 15 / 15 |
| `0596` | Galvantula | 1 (2) | 70 / 15 / 15 |
| `0610` | Axew | 1 (44) | 70 / 15 / 15 |
| `0611` | Fraxure | 2 (45, 77) | 140 / 30 / 30 |
| `0612` | Haxorus | 1 (46) | 70 / 15 / 15 |
| `0646` | Kyurem | 1 (47) | 70 / 15 / 15 |
| `0649` | Genesect | 1 (40) | 70 / 15 / 15 |
| `0676` | Furfrou | 1 (51) | 70 / 15 / 15 |
| `0686` | Inkay | 1 (33) | 70 / 15 / 15 |
| `0687` | Malamar | 1 (34) | 70 / 15 / 15 |
| `0700` | Sylveon | 1 (22) | 70 / 15 / 15 |
| `0717` | Yveltal | 1 (35) | 70 / 15 / 15 |
| `0722` | Rowlet | 1 (3) | 70 / 15 / 15 |
| `0723` | Dartrix | 1 (4) | 70 / 15 / 15 |
| `0724` | Decidueye | 1 (5) | 70 / 15 / 15 |
| `0759` | Stufful | 1 (52) | 70 / 15 / 15 |
| `0760` | Bewear | 2 (53, 79) | 140 / 30 / 30 |
| `0787` | Tapu Bulu | 2 (6, 65) | 140 / 30 / 30 |
| `0878` | Cufant | 2 (41, 76) | 140 / 30 / 30 |
| `0879` | Copperajah | 1 (42) | 70 / 15 / 15 |
| `0901` | Ursaluna Luna Cremisi | 1 (25) | 70 / 15 / 15 |
| `0965` | Varoom | 1 (43) | 70 / 15 / 15 |
| `0966` | Revavroom-ex | 2 (15, 81) | 140 / 30 / 30 |
| `0988` | Alirasenti | 1 (26) | 70 / 15 / 15 |
| `0994` | Falenaferrea | 1 (9) | 70 / 15 / 15 |
| `1014` | Okidogi-ex, Okidogi | 4 (36, 74, 82, 90) | 280 / 60 / 60 |
| `1015` | Munkidori-ex, Munkidori | 4 (37, 72, 83, 91) | 280 / 60 / 60 |
| `1016` | Fezandipiti-ex, Fezandipiti | 4 (38, 73, 84, 92) | 280 / 60 / 60 |
| `1025` | Pecharunt-ex | 4 (39, 85, 93, 95) | 280 / 60 / 60 |
| `9001` | Laser Pericoloso | 1 (58) | 70 / 15 / 15 |
| `9002` | Barella Notturna | 1 (61) | 70 / 15 / 15 |
| `9003` | Poké Vitale A | 1 (62) | 70 / 15 / 15 |
| `9004` | Anfora Terrestre | 1 (96) | 70 / 15 / 15 |
| `none` | Accademia di Notte, Mochi Soggiogante, Cassiopea, Perseveranza di Acromio, Arte Segreta di Nina, Area di Neutralizzazione, Clessidra Energetica, Macchinazioni di Xante | 8 (54, 55, 56, 57, 59, 60, 63, 64) | 560 / 120 / 120 |
