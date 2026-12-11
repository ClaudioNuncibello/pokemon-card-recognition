# pokemon-card-recognition

> **Sessioni future:** leggi `.claude/HANDOFF.md` (stato, decisioni, insidie, prossimi passi) e
> `.claude/valutazione.md` (risultati e modello vincente; `runs/` è gitignored e può mancare).

## A cosa serve questa repo
Qui si **addestrano, valutano e confrontano i modelli** che riconoscono una carta Pokémon a partire da
un'immagine, per un gioco. La repo contiene anche il dataset sintetico e gli script che lo generano
(`dataset/`): è la stessa repo di `ClaudioNuncibello/pokemon-segreto-fiabesco-dataset` (privata).

**Il gioco.** Il giocatore scansiona una carta appoggiata sul tavolo da gioco (anche a testa in giù: carta
dell'avversario). Se è una carta Pokémon, nel gioco compare quel Pokémon. Il modello deve quindi restituire:
`immagine -> id Pokédex (+ nome italiano + confidenza)`, oppure "nessuno" (non appare nulla) per carte non
Pokémon, carte estranee o confidenza bassa.

**Cosa si produce qui:**
1. **Baseline B1, retrieval con backbone congelato**: DINOv2-S/14 congelato + similarità coseno con una galleria
   (le carte pulite, oppure un prototipo per carta dalle viste di train), poi mapping `card_id -> id Pokédex`.
   Nessun peso addestrato. Parametri e configurazione vincente: `.claude/valutazione.md`.
2. **Baseline B2, linear probe**: DINOv2-S/14 congelato + sola testa lineare a 68 classi addestrata sul sintetico.
3. **Baseline B3, fine-tuning completo**: CNN ImageNet (ConvNeXt-Tiny) con testa a 68 classi, tutti i pesi addestrati.
4. **Valutazione comparabile** delle tre baseline (`evaluate.py`): stesse metriche, stessi dati.
5. **`predict.py`**: immagine -> id Pokédex + nome + confidenza, con soglia di rifiuto.
6. Una **raccomandazione** per il gioco: quale baseline regge meglio sulle foto reali. L'utente **non aggiungerà
   altri set**: l'estendibilità non è un criterio.
- Carta a testa in giù: B1 e B2 calcolano l'embedding a 0° e 180° e prendono il punteggio massimo; B3 la impara.

## Il dataset (`data/raw`, `data/aug`; script in `dataset/`)
I dati in `data/raw` e `data/aug` sono **di sola lettura per gli script di riconoscimento**: ogni cambiamento
(augmentation, carte, etichette) si fa con gli script in `dataset/`, **solo con conferma**, e crea una nuova
versione (commit dedicato, mai mescolato a modifiche del codice di riconoscimento). Per i dettagli completi
leggi `README.md`. Riassunto:

- Set unico: **Megaevoluzione – Equilibrio Perfetto** (sigla POR, TCGdex `me03`), edizione **italiana**. Sostituisce
  il set precedente (Segreto Fiabesco `sv06.5`), le cui carte e augmentation sono nella cronologia git.
- 124 carte sorgente (`data/raw/me03_it/`, PNG 600x825 + `cards.csv`) -> 12.400 immagini sintetiche previste
  (`data/aug/me03/`, JPEG 256x360), 100 viste per carta. **Le augmentation non ci sono ancora**: quelle del vecchio
  set sono state cancellate e le si rigenera con lo stile delle foto reali appena l'utente le ha. Simulano la scansione sul tavolo
  (prospettiva, rotazione, riflessi, sfondi da tavolo, blur leggero, 30% a testa in giù). Niente flip orizzontale.
- **68 classi**: 67 Pokémon (91 carte; etichetta = id Pokédex a 4 cifre, `0121`), `none` (30 Allenatore + 3 Energia;
  nessuna classe Oggetto `9xxx`: il set non ha ACE SPEC). Più carte dello stesso Pokémon (normale, ex, rare) stanno nella stessa classe.
- Formato `ImageFolder`: `train|val|test/<classe>/<card_id>__<k>.jpg`. Il valore `k` della vista decide lo
  split: train 000-069, val 070-084, test 085-099. Usare **sempre** `class_to_idx` di `classes.json`.
- `manifest.csv`: `path, split, card_id, label`. Attenzione: `label` è senza zeri (`41`), le cartelle hanno 4 cifre.
- **Split per vista, non per carta**: ogni carta compare in train, val e test. Il test sintetico è quindi
  **ottimista**: misura "riconosco la stessa carta in condizioni nuove", non la generalizzazione al reale.
- Classi **sbilanciate** nel train: da 70 immagini (una carta) a 2.310 (`none`). Gestirlo (pesi per classe o
  campionamento bilanciato) e riportare metriche per classe, non solo l'accuratezza globale.
- Tutto è **italiano**: non reintrodurre immagini, dati o script in inglese.

## Regola più importante: le foto reali
- Le foto reali delle carte dell'utente stanno in **`data/real/<classe>/`** (stesse classi del dataset). Sono
  l'unico test onesto.
- **Mai usarle per addestrare**, né per scegliere iperparametri in modo da "adattarsi" a quelle foto. Il
  test sintetico serve per controllare che il codice funzioni; la qualità si giudica sulle foto reali.
- Se le foto reali vanno molto peggio del test sintetico: **non ottimizzare sul test sintetico**. Analizza gli
  errori (luce? riflessi? olografico? bustina? carta a testa in giù?), mostrali all'utente e proponi augmentation
  mirate; il dataset si rigenera con gli script in `dataset/`, con conferma.
- Eventuale fine-tuning futuro sulle foto reali solo con due gruppi separati (uno per addestrare, uno mai toccato
  per testare, scattati in sessioni diverse) e solo se l'utente lo decide.
- Sono previste foto anche di carte non del set o non Pokémon, per tarare la **soglia di rifiuto**.

## Struttura della repo
```
CLAUDE.md               questo file
README.md               descrizione completa del dataset
dataset/                script del dataset: augment.py, fetch_tcgdex.py
data/raw/, data/aug/    carte sorgente e immagini sintetiche (versionate)
data/real/<classe>/     foto reali (solo valutazione, gitignored)
runs/<nome>/            un esperimento: config.json, metriche, log (tutta runs/ è gitignored)
riconoscimento/         script di riconoscimento (si lanciano dalla radice: venv/bin/python riconoscimento/x.py)
  retrieval.py          baseline B1 (e feature per B2)
  evaluate.py           valutazione comune di B1-B3
  train.py              baseline B2 e B3                [da creare]
  predict.py            inferenza con soglia di rifiuto [da creare]
avversario/             lotta 1 contro 1 e avversario LLM locale (venv proprio: avversario/venv)
```

## Avversario (`avversario/`, dettagli in `avversario/README.md`)
- Lotta 1 contro 1 tra le due carte riconosciute; l'avversario è un LLM locale sul Mac (Qwen3-8B Q4_K_M da
  HuggingFace, llama-cpp-python su Metal), senza fine-tuning. Due chiamate: scelta a bassa temperatura con
  `move_id` vincolato da JSON schema (enum), commento a temperatura alta.
- **L'aritmetica sta solo in `lotta.py`** (danni, debolezze, PS, KO): l'LLM riceve i numeri già calcolati.
- `pokemon.json` copre **esattamente** le 67 classi Pokémon / 91 carte di `cards.csv` (dati TCGdex in italiano,
  verificati da `scarica_pokemon.py`): niente Pokémon in più o in meno.
- Stile: codice minimale, niente fallback né rami di riparazione, molti `assert` per fallire subito.

## Convenzioni per l'agente
- Rispondi e commenta il codice **in italiano**. L'utente viene soprattutto dal C++ e conosce poco Python:
  spiega brevemente le scelte non ovvie, evita trucchi "troppo pythonici".
- Codice semplice: pochi script (quelli sopra), niente framework di training pesanti.
- Prima di scelte grosse (cambiare modello, rigenerare il dataset, installare pacchetti pesanti, creare o
  pubblicare repo) **chiedi conferma**. Se un comando richiede molto tempo, dai una stima prima di lanciarlo.
- **Riproducibilità**: seed fisso; ogni esperimento salva in `runs/<nome>/` configurazione, metriche e
  l'**hash del commit del dataset** usato (`git rev-parse HEAD`; i dati del dataset cambiano solo nei commit dedicati).
- Hardware: Apple M1, 8 GB di RAM, nessuna CUDA: usare **MPS** (fallback CPU) e batch piccoli.
  Controllare sempre il dispositivo prima di scegliere batch size e modello.
- Nei commit e nelle PR **non** aggiungere righe `Co-Authored-By` o altre attribuzioni a Claude.
- Questa repo è privata: non pubblicare né condividere foto reali o dataset senza conferma esplicita.

## Metriche da riportare (per B1, B2 e B3, sugli stessi dati)
Top-1 e top-5 su: val sintetico, test sintetico, **foto reali**. Inoltre: accuratezza per classe, matrice di
confusione sulle classi sbagliate più spesso, comportamento sulle carte `none` e sulle carte estranee
(percentuale rifiutata dalla soglia), prestazioni sulle carte a testa in giù.

## Roadmap (aggiorna le caselle man mano)
- [x] Dataset italiano generato e pubblicato nella sua repo; repo del riconoscimento fusa nella repo del dataset (script in `riconoscimento/` e `dataset/`)
- [x] 1. Ambiente: `venv` (Python 3.9.6), torch 2.8.0 + torchvision 0.23.0 con MPS, transformers 4.57.6;
      DINOv2-S da HuggingFace (`facebook/dinov2-small`, 22M parametri, batch 32 a 224 in 0,35 s su MPS)
- [x] 2. B1, retrieval zero-shot (`runs/b1_dinov2s`) sul **vecchio set** Segreto Fiabesco: top-1 val 70,4% / test 69,9%,
      top-5 test 88,2%. Da rifare sul set Equilibrio Perfetto (nuove carte, niente più augmentation)
- [x] 2b. Cambio set: Segreto Fiabesco -> Equilibrio Perfetto (POR), augmentation vecchie cancellate
- [ ] 2c. Rigenerare `data/aug/me03/` con lo stile delle foto reali (dopo il punto 3)
- [ ] 3. Foto reali in `data/real/` (a cura dell'utente) e primo test reale di B1
- [ ] 4. B2 (linear probe su DINOv2-S): label smoothing, pesi per classe
- [ ] 5. B3 (fine-tuning ConvNeXt-Tiny): label smoothing, pesi per classe
- [ ] 6. Confronto B1/B2/B3 (tabella breve) e raccomandazione basata sulle foto reali
- [ ] 7. `predict.py` con soglia di rifiuto (sotto soglia o classe `none` = non spawnare nulla)
