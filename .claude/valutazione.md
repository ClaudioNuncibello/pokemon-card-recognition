# Valutazione: risultati e modello vincente (aggiornato 2026-11-13)

> **Attenzione (2026-11-20): tutti i numeri qui sotto riguardano il VECCHIO set (Segreto Fiabesco, 91 carte, 58 classi)
> e le sue augmentation, ora cancellate.** Il set attuale è Equilibrio Perfetto (POR, 124 carte, 68 classi) e va
> rivalutato da zero quando ci sono dataset rigenerato e foto reali. Restano valide solo le indicazioni qualitative.

Questo file conserva i risultati degli esperimenti, così `runs/` (gitignored, pesante) si può cancellare e la
repo si può usare su altri dispositivi. Tutti i numeri sono **sul dataset sintetico**: le foto reali (`data/real/`)
non esistono ancora, quindi **nessun risultato qui è una stima della qualità reale**. Il verdetto resta sul reale.

## Modello che vince per ora

**DINOv2-small congelato (`facebook/dinov2-small`, 22M parametri), ingresso 448x322, retrieval con galleria a prototipi.**

```
venv/bin/python riconoscimento/retrieval.py --nome b1_finale --modello dinov2-small --split val test real
```
(sono i default di `retrieval.py`: galleria `prototipi`, passo viste 3, pooling `cls`, centratura sì, bianchimento 1.0,
risoluzione 448x322, query a 0° e 180°). Il test sintetico di questa esatta configurazione **non è ancora stato
misurato**: va guardato una sola volta, insieme alle foto reali.

Perché questa e non un'altra: su val sintetico molte varianti arrivano al 99,9-100%, quindi **il benchmark è
saturo e non le distingue**. La scelta è per robustezza e costo, non per un numero più alto:
- small = 22M parametri, circa 3 volte più veloce di base, che con la galleria arricchita non fa meglio.
- DINOv3 (small e base) è peggiore di DINOv2-small con la galleria originale, quindi scartato.
- Il bianchimento è regolarizzato (1.0 e non 0.1) per non amplificare direzioni che una foto vera potrebbe non avere.

## Cosa è implementato e a cosa serve (in `riconoscimento/retrieval.py`)

Nessun peso del modello viene addestrato. Si cambia solo come si costruisce e si usa la galleria.

| Parametro | Cosa fa | Perché aiuta |
|---|---|---|
| query a 0° e 180° | ogni immagine è embeddata due volte, si tiene la similarità maggiore | carta a testa in giù (carta dell'avversario) senza dati extra. Il flag `ruotata_180` nei punteggi dice quando vince il 180° |
| `--galleria prototipi` | un vettore per carta = media degli embedding delle sue viste sintetiche di **train** (default) | la carta pulita digitale è lontana da come appare fotografata: la media delle viste porta la galleria vicino alle condizioni reali e fa da denoise. 91 vettori, costo a runtime identico al B1 originale |
| `--passo-viste N` | usa una vista di train ogni N (default 3: 24 per carta) | meno calcolo; con i prototipi 24 viste bastano |
| `--centra` | sottrae la media della galleria da tutti gli embedding, poi rinormalizza | evita le "calamite": poche carte (es. `0686`, `0356`, `0717`) attraggono molte query perché gli embedding puntano in una direzione comune |
| `--bianca E` | bianchimento regolarizzato (covarianza della galleria, autovalori + E x media) | rende simile la varianza di tutte le direzioni: sopprime ciò che varia molto tra le viste della stessa carta (luce, sfondo, prospettiva) e rende pesanti i dettagli distintivi. E = 1.0 evita di amplificare le direzioni quasi vuote |
| `--risoluzione 448 322` | ingresso più grande (multipli della patch 14) | più dettaglio per distinguere carte simili. Costo circa 2,5 volte il tempo per immagine |
| `--pooling cls|pm|cls+pm` | CLS, media delle patch o entrambi | `cls` è il default: su val `cls` e `cls+pm` sono alla pari, `pm` poco sotto |
| `--galleria pulite/proto+pulita/max-viste` | alternative per confronto | `pulite` = B1 originale zero-shot (riproduce 0,7040 su val) |
| statistiche su train | media e bianchimento sono calcolati **solo** su viste di train | niente val/test/foto reali nelle statistiche |

`riconoscimento/evaluate.py --nome <run>` legge `runs/<nome>/scores_<split>.npz` e produce `metrics.json` con top-1/top-5,
accuratezza per classe, confusioni più frequenti, comportamento su `none`.

## Risultati (tutti sintetici, dataset commit `a251b7b`)

### B1 originale: solo le 91 carte pulite come galleria (308x224 per DINOv2, 320x224 per DINOv3)

| Run | Split | Top-1 | Top-5 | Media per classe | `none` riconosciute |
|---|---|---|---|---|---|
| dinov2-small | val | 70,4% | 86,8% | 67,0% | 73,3% |
| dinov2-small | test | 69,9% | 88,2% | 68,1% | 65,8% |
| dinov3-small | val | 51,6% | 79,1% | 51,5% | 32,5% |
| dinov3-small | test | 49,7% | 77,8% | 49,3% | 36,7% |
| dinov3-small, centrato | val | 57,9% | 83,4% | 49,9% | 87,5% |
| dinov3-base | val | 67,4% | 86,0% | 68,9% | 89,2% |

Confusioni più frequenti (dinov2-small, test): `none→0356` x17, `0355→0686` x10, `0096→0686` x9, `0646→0717` x9,
`1016→1015` x9. Classi peggiori: `0453` 7%, `0596` 7%, `0133` 20%, `0096` 27%. La centratura aiuta (dinov3-small 51,6 → 57,9%).

### Galleria arricchita (dinov2-small, 308x224, test, galleria = pulite + 6.370 viste di train)

| Galleria | Top-1 | Top-5 | Media per classe | `none` |
|---|---|---|---|---|
| 91 carte pulite | 69,9% | 88,2% | 68,1% | 65,8% |
| pulite + tutte le viste (massimo) | 92,4% | 98,6% | 90,9% | 96,7% |
| un prototipo per carta (91 vettori) | 92,0% | 97,9% | 91,4% | 92,5% |

I prototipi valgono quasi quanto 6.461 vettori. Lo split è per vista: le carte della galleria sono le stesse del test,
quindi il numero è ottimista.

### Varianti su val (galleria = 24 viste di train per carta; "pulite" = solo carte pulite)

| Modello / ingresso | Solo pulite | Prototipi + centratura | + bianchimento 0,1 o 1,0 |
|---|---|---|---|
| dinov2-small 308x224 | 70,4% | 96,0% (proto+pulita 97,2%) | 99,9-100% |
| dinov2-small 448x322 | 78,7% (top-5 92,3%) | 99,1% (proto+pulita 99,3%) | 100% |
| dinov2-base 308x224 | 76,8% (top-5 89,4%) | non rilevato | 100% |

Con la galleria arricchita i modelli non si distinguono più: val è saturo. Bianchimento calcolato sulle stesse 91 carte
delle query: sul reale potrebbe valere meno.

## Cosa NON sappiamo
- Quanto vale tutto questo su foto reali dal visore (nessuna foto ancora in `data/real/`).
- Il test sintetico della configurazione vincente.
- La soglia di rifiuto per carte estranee / non Pokémon (servono foto in `data/real/estranee/`).
- B2 (linear probe) e B3 (ConvNeXt-Tiny): non ancora fatti.
