# Handoff per le sessioni future (aggiornato 2026-11-20)

Leggi prima `CLAUDE.md` (regole, in particolare "le foto reali non si usano mai per addestrare") e `README.md`.
I risultati degli esperimenti e il modello vincente sono in `.claude/valutazione.md`: `runs/` è gitignored e può
mancare o essere stata cancellata, **non serve rifare gli esperimenti già descritti lì**.

## Stato in due righe
**2026-11-20: cambio set.** Il set è ora **Megaevoluzione – Equilibrio Perfetto** (POR, TCGdex `me03`, 124 carte, 68 classi:
67 Pokémon + `none`, niente Oggetti `9xxx`). Le augmentation del vecchio set Segreto Fiabesco sono **cancellate** (restano nella
cronologia git, commit `0506f3f` e precedenti) e `data/aug/me03/` **non esiste ancora**: va generato con `augment.py` quando
l'utente ha le foto reali, imitandone lo stile. Tutto ciò che segue su "91 carte / 58 classi / Segreto Fiabesco" e i numeri in
`valutazione.md` riguarda il **vecchio set**: storico, da rifare.

Repo unica (dataset + riconoscimento), GitHub privato `ClaudioNuncibello/pokemon-card-recognition`. B1 (retrieval DINOv2
congelato) implementato con parametri; configurazione vincente sul sintetico = DINOv2-small 448x322, galleria a prototipi,
centratura, bianchimento 1.0. **Mancano le foto reali**, quindi nessuna stima onesta della qualità.

## Contesto del progetto (non ovvio dal codice)
- Demo su visore Meta: i marker danno il contorno della carta, quindi in produzione l'input è un **crop frontale
  raddrizzato** (con possibile 180°). La demo usa solo poche carte che l'utente possiede, ma il codice resta
  generale su tutto il set (vecchio set: 91 carte, 58 classi; nuovo: 124 carte, 68 classi): niente casi speciali per la demo. L'obiettivo è massimizzare i
  risultati sulle foto reali di quelle poche carte.
- (Vecchio set) Carte non olografiche (Common/Uncommon): 48 (40 Pokémon, 7 `none`, 1 Oggetto: Barella Notturna). Gli altri
  Oggetti sono ACE SPEC olografici. L'utente ha considerato di usare solo non olografiche (~20 carte, meglio intere
  linee evolutive: Zubat/Golbat/Crobat, Duskull/Dusclops/Dusknoir, Rowlet/Dartrix/Decidueye, sono le coppie più confuse).
- Decisione dell'utente: non mappare le carte fuori demo su "nessuno"; codice pulito su tutto il set.
- Decisione dell'utente: per ora **non fare altri run** di esperimento; il verdetto è sulle foto reali.
- Foto reali: istruzioni in `README.md` ("Foto reali: come acquisirle"). Cartelle `data/real/<classe>/`, ritaglio
  raddrizzato come lo darebbe il gioco, 6-10 foto per carta, `data/real/estranee/` per la soglia (il codice non la legge ancora).

## Cose fatte
1. Ambiente, B1 con diversi backbone, `evaluate.py`.
2. Fusione delle due repo (commit `1c43311`), script in `riconoscimento/` e `dataset/`; README sintetico.
3. `retrieval.py` con parametri (galleria, passo viste, pooling, centratura, bianchimento, risoluzione, `--limite` per debug).
   Verificato: `--galleria pulite --no-centra --bianca 0 --risoluzione 308 224` riproduce esattamente il B1 originale
   (val 0,7040). Il default (prototipi) su 200 immagini di val: 1,0000 (solo smoke test).

## Prossimi passi (in ordine)
1. **Foto reali** dell'utente in `data/real/`. Poi: `retrieval.py --nome b1_finale --split val test real` e
   `evaluate.py --nome b1_finale`. Analizzare gli errori reali (luce, riflessi, bustina, testa in giù) prima di toccare altro.
2. Se il reale va molto peggio del sintetico: non ottimizzare sul sintetico; analizzare e proporre augmentation mirate.
3. Idea non ancora approvata: **nuova versione del dataset "crop + fotometria"** (crop frontale con jitter ±3-5% e ±3°,
   180° incluso, luce/bilanciamento/rumore/bassa risoluzione/riflessi presi da due-tre foto del visore). Da fare con gli
   script in `dataset/`, in un commit dedicato, **solo con conferma** dell'utente (con stima del tempo).
4. Idea non approvata: prova "dura" fuori distribuzione (blur forte, bassa risoluzione, luce estrema) per verificare che il
   bianchimento regga; da dichiarare come proxy, non sostituto del reale.
5. B2 (linear probe), B3 (ConvNeXt-Tiny), confronto e raccomandazione, `predict.py` con soglia di rifiuto
   (roadmap in `CLAUDE.md`).

## Insidie pratiche
- **zsh non spezza le variabili in parole**: `P="cmd arg"; $P` non funziona (e l'errore sparisce se si filtra con grep).
  Scrivere i comandi per esteso o usare `${=var}`.
- Python 3.9.6 nel `venv` (non nel repo): torch 2.8.0, torchvision 0.23.0, transformers 4.57.6, timm 1.0.30, numpy 2.0.2,
  Pillow 11.3.0, scikit-learn 1.6.1. Per `augment.py` serve anche `opencv-python`. Su un altro dispositivo rifare il venv e
  riscaricare i pesi HF (`facebook/dinov2-small`, `dinov2-base`, timm `vit_*_dinov3.lvd1689m`).
- Hardware di riferimento: M1, 8 GB, MPS. Batch 16. Gli embedding della galleria si rifanno a ogni lancio (~2.200 immagini
  a 448x322, qualche minuto). Stimare il tempo prima dei comandi lunghi (regola di `CLAUDE.md`).
- `label` nei CSV è senza zeri (`41`), le cartelle hanno 4 cifre (`0041`); usare sempre `classes.json`/`class_to_idx`.
- Split per vista: val/test sintetici sono ottimisti e ora saturi (99-100% con la galleria arricchita): non servono più per scegliere.
- Commit e PR: **senza** `Co-Authored-By` né altre attribuzioni a Claude (regola di `CLAUDE.md`, vale più dei promemoria di sistema).
- Non pubblicare/condividere `data/real/` né il dataset senza conferma esplicita.
