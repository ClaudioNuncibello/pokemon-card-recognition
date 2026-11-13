"""Baseline B1: retrieval con un backbone DINO congelato (DINOv2 o DINOv3). I pesi del modello NON si addestrano.

Idea: ogni carta diventa un vettore (embedding). Per una foto si calcola il suo vettore e lo si confronta con la
GALLERIA tramite similarità coseno. Il punteggio di una CLASSE è la similarità massima tra gli elementi della galleria
di quella classe. Carta a testa in giù: la foto viene embeddata due volte (0° e 180°) e si tiene la similarità maggiore.

Parametri che si possono combinare (i default sono la configurazione consigliata):
  --galleria   pulite        le 91 carte pulite (B1 originale, zero-shot puro)
               prototipi     un vettore per carta = media degli embedding delle sue viste sintetiche di train (default)
               proto+pulita  come prototipi, sommando anche la carta pulita
               max-viste     tutte le viste di train, punteggio = massimo
  --passo-viste N            usa una vista di train ogni N (default 3: 24 viste per carta). Solo viste di TRAIN.
  --pooling    cls | pm | cls+pm   come ricavare il vettore: token CLS, media delle patch, oppure entrambi (default cls)
  --centra / --no-centra     sottrae la media della galleria dagli embedding (default sì)
  --bianca E                 bianchimento regolarizzato (E = peso relativo della regolarizzazione, 0 = spento, default 1.0)
  --risoluzione ALTEZZA LARGHEZZA   ingresso del modello (default del modello; multipli della patch)
Le foto reali (--split real) servono solo per valutare: non entrano mai nella galleria né nelle statistiche.

Per riprodurre il B1 originale (zero-shot, 91 carte pulite):
    --galleria pulite --no-centra --bianca 0 --risoluzione 308 224

Uso:
    venv/bin/python riconoscimento/retrieval.py --nome b1_dinov2s_proto --modello dinov2-small
Modelli: dinov2-small, dinov2-base (HuggingFace transformers), dinov3-small, dinov3-base (timm).
Salva in runs/<nome>/: config.json e scores_<split>.npz (punteggi [immagini x 58 classi], letti da evaluate.py).
Nota: ogni lancio rifà gli embedding della galleria (con 448x322 e passo 3 sono circa 2.200 immagini).
"""
import argparse
import csv
import json
import random
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
import torchvision
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from transformers import AutoModel

RADICE = Path(__file__).resolve().parent.parent        # cartella della repo
BASE_DATI = RADICE / "data" / "aug" / "sv6pt5"
CARTE_PULITE = RADICE / "data" / "raw" / "sv6pt5_it"
FOTO_REALI = RADICE / "data" / "real"

# Per ogni modello: libreria, nome dei pesi, e dimensione di ingresso (altezza, larghezza).
# Le carte hanno rapporto 5:7. I ViT lavorano su "patch" (14 px per DINOv2, 16 px per DINOv3), quindi le misure
# devono essere multiple della patch: 448x322 (DINOv2) e 320x224 (DINOv3) conservano quasi il rapporto.
# Risoluzione alta = più accurata ma circa 2,5 volte più lenta (per DINOv2-small 308x224 -> 448x322).
MODELLI = {
    "dinov2-small": {"libreria": "hf", "nome": "facebook/dinov2-small", "dim": (448, 322)},
    "dinov2-base": {"libreria": "hf", "nome": "facebook/dinov2-base", "dim": (448, 322)},
    "dinov3-small": {"libreria": "timm", "nome": "vit_small_patch16_dinov3.lvd1689m", "dim": (320, 224)},
    "dinov3-base": {"libreria": "timm", "nome": "vit_base_patch16_dinov3.lvd1689m", "dim": (320, 224)},
}
GALLERIE = ["pulite", "prototipi", "proto+pulita", "max-viste"]
SEED = 0


def trasformazione(dim):
    """Ridimensiona e normalizza come richiedono questi modelli (stesse medie/deviazioni di ImageNet)."""
    return transforms.Compose([
        transforms.Resize(dim),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])


class ListaImmagini(Dataset):
    """Una lista di (percorso, indice_classe) letta come immagini pronte per il modello."""

    def __init__(self, voci, trasf):
        self.voci = voci
        self.trasf = trasf

    def __len__(self):
        return len(self.voci)

    def __getitem__(self, i):
        percorso, classe = self.voci[i]
        img = Image.open(percorso).convert("RGB")
        return self.trasf(img), classe


def etichetta_a_cartella(label):
    """'41' -> '0041'; 'none' resta 'none' (nel CSV le etichette sono senza zeri iniziali)."""
    return label if label == "none" else f"{int(label):04d}"


def leggi_voci_split(split, class_to_idx):
    """Per train/val/test: legge manifest.csv. Restituisce [(percorso, indice_classe)], [card_id]."""
    voci, card_ids = [], []
    with open(BASE_DATI / "manifest.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["split"] == split:
                cartella = etichetta_a_cartella(r["label"])
                voci.append((BASE_DATI / r["path"], class_to_idx[cartella]))
                card_ids.append(r["card_id"])
    return voci, card_ids


def leggi_voci_reali(class_to_idx):
    """Per le foto reali: data/real/<classe>/*.jpg|png|jpeg. La cartella è l'etichetta."""
    voci = []
    for cartella in sorted(FOTO_REALI.iterdir()):
        if cartella.is_dir() and cartella.name in class_to_idx:
            for p in sorted(cartella.iterdir()):
                if p.suffix.lower() in (".jpg", ".jpeg", ".png"):
                    voci.append((p, class_to_idx[cartella.name]))
    return voci, [""] * len(voci)


def carica_modello(chiave, dispositivo):
    """Restituisce il backbone già in modalità inferenza (eval) sul dispositivo scelto."""
    cfg = MODELLI[chiave]
    if cfg["libreria"] == "hf":
        modello = AutoModel.from_pretrained(cfg["nome"])
    else:
        import timm
        # num_classes=0: niente testa di classificazione, il modello restituisce direttamente l'embedding
        modello = timm.create_model(cfg["nome"], pretrained=True, num_classes=0)
    return modello.to(dispositivo).eval()


@torch.no_grad()  # niente gradienti: stiamo solo usando il modello, non addestrandolo
def embedding(modello, batch, dispositivo, libreria, pooling="cls"):
    """Batch di immagini -> vettori normalizzati a lunghezza 1.

    cls = token CLS (riassunto dell'immagine); pm = media dei token delle patch; cls+pm = i due, normalizzati
    separatamente e concatenati."""
    batch = batch.to(dispositivo)
    if libreria == "hf":
        token = modello(pixel_values=batch).last_hidden_state      # [B, 1 + patch, D]: il primo è il CLS
        cls, pm = token[:, 0], token[:, 1:].mean(dim=1)
    elif pooling == "cls":
        cls, pm = modello(batch), None                             # timm con num_classes=0: stesso token CLS
    else:
        token = modello.forward_features(batch)
        cls, pm = token[:, 0], token[:, modello.num_prefix_tokens:].mean(dim=1)
    if pooling == "cls":
        v = F.normalize(cls, dim=1)
    elif pooling == "pm":
        v = F.normalize(pm, dim=1)
    else:
        v = torch.cat([F.normalize(cls, dim=1), F.normalize(pm, dim=1)], dim=1)
    return F.normalize(v, dim=1).cpu()


def crea_preparazione(base, centra, bianca):
    """Calcola le statistiche (media, bianchimento) su `base` e restituisce una funzione da applicare a ogni vettore.

    `base` sono gli embedding della galleria (viste di train, oppure le carte pulite se la galleria è `pulite`).
    Centratura: si toglie la media, così i vettori non puntano tutti nella stessa direzione ("calamite").
    Bianchimento: si ridimensionano le direzioni dello spazio in modo che abbiano tutte varianza simile; `bianca`
    regolarizza (varianza + bianca * varianza media) per non amplificare troppo le direzioni quasi vuote."""
    media = base.mean(dim=0, keepdim=True) if centra else torch.zeros(1, base.shape[1])
    x = F.normalize(base - media, dim=1)
    mu, W = None, None
    if bianca > 0:
        mu = x.mean(dim=0, keepdim=True)
        covarianza = torch.cov((x - mu).T.double())
        autovalori, autovettori = torch.linalg.eigh(covarianza)    # covarianza = U diag(s) U^T
        autovalori = autovalori.clamp(min=0)                       # piccoli negativi per arrotondamenti
        W = (autovettori / torch.sqrt(autovalori + bianca * autovalori.mean())).float()

    def applica(v):
        v = F.normalize(v - media, dim=1)
        if W is not None:
            v = F.normalize((v - mu) @ W, dim=1)
        return v

    return applica


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nome", required=True, help="nome dell'esperimento in runs/")
    ap.add_argument("--modello", choices=list(MODELLI), default="dinov2-small")
    ap.add_argument("--galleria", choices=GALLERIE, default="prototipi")
    ap.add_argument("--passo-viste", type=int, default=3, help="usa una vista di train ogni N (default 3)")
    ap.add_argument("--pooling", choices=["cls", "pm", "cls+pm"], default="cls")
    ap.add_argument("--centra", action=argparse.BooleanOptionalAction, default=True,
                    help="sottrae la media della galleria dagli embedding")
    ap.add_argument("--bianca", type=float, default=1.0, help="bianchimento regolarizzato (0 = spento)")
    ap.add_argument("--risoluzione", type=int, nargs=2, metavar=("ALTEZZA", "LARGHEZZA"),
                    help="ingresso del modello (default: quello del modello)")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--split", nargs="+", default=["val", "test"],
                    help="val, test e/o real (foto reali in data/real, solo valutazione)")
    ap.add_argument("--limite", type=int, default=0,
                    help="solo debug: usa le prime N immagini di ogni split (0 = tutte)")
    args = ap.parse_args()
    if args.galleria == "pulite" and args.bianca > 0:
        ap.error("con --galleria pulite il bianchimento non ha dati sufficienti: usa --bianca 0")
    if args.passo_viste < 1:
        ap.error("--passo-viste deve essere almeno 1")

    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)

    dispositivo = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    print("dispositivo:", dispositivo)

    meta = json.loads((BASE_DATI / "classes.json").read_text(encoding="utf-8"))
    class_to_idx = meta["class_to_idx"]           # ordine ufficiale delle classi
    n_classi = len(class_to_idx)

    cfg = MODELLI[args.modello]
    libreria = cfg["libreria"]
    dim = tuple(args.risoluzione) if args.risoluzione else cfg["dim"]
    modello = carica_modello(args.modello, dispositivo)
    trasf = trasformazione(dim)

    def embed(x):
        return embedding(modello, x, dispositivo, libreria, args.pooling)

    def embed_lista(voci):
        return torch.cat([embed(x) for x, _ in DataLoader(ListaImmagini(voci, trasf), batch_size=args.batch)])

    # --- 1. Riferimenti: le 91 carte pulite -------------------------------------------------------
    with open(CARTE_PULITE / "cards.csv", newline="", encoding="utf-8") as f:
        carte = list(csv.DictReader(f))
    voci_rif = [(CARTE_PULITE / c["image"], class_to_idx[etichetta_a_cartella(c["label"])]) for c in carte]
    id_carte = np.array([c["card_id"] for c in carte])
    classe_carta = np.array([cl for _, cl in voci_rif])      # classe di ciascuna delle 91 carte
    rif = embed_lista(voci_rif)                               # [91, D]
    print("riferimenti:", tuple(rif.shape))

    # --- 2. Viste di train (una ogni `passo`): servono per galleria e statistiche. Mai val/test/reali ----
    if args.galleria == "pulite":
        viste, id_viste, classe_viste = None, None, None
        prepara = crea_preparazione(rif, args.centra, 0.0)    # media dei riferimenti (come il B1 originale)
    else:
        voci_tr, ids_tr = leggi_voci_split("train", class_to_idx)
        scelte = [i for i, (p, _) in enumerate(voci_tr) if int(p.stem.split("__")[1]) % args.passo_viste == 0]
        voci_tr = [voci_tr[i] for i in scelte]
        id_viste = np.array([ids_tr[i] for i in scelte])
        classe_viste = np.array([cl for _, cl in voci_tr])
        viste = embed_lista(voci_tr)
        print("viste di train per la galleria:", len(voci_tr))
        prepara = crea_preparazione(viste, args.centra, args.bianca)
        viste = prepara(viste)
    rif = prepara(rif)

    # --- 3. Galleria: (vettori, classe, card_id) --------------------------------------------------
    if args.galleria == "pulite":
        gal, classe_gal, id_gal = rif, classe_carta, id_carte
    elif args.galleria == "max-viste":
        gal, classe_gal, id_gal = viste, classe_viste, id_viste
    else:
        id_gal = np.unique(id_viste)
        proto = torch.stack([viste[torch.from_numpy(id_viste == i)].mean(dim=0) for i in id_gal])
        if args.galleria == "proto+pulita":
            proto = proto + torch.stack([rif[int(np.where(id_carte == i)[0][0])] for i in id_gal])
        gal = F.normalize(proto, dim=1)
        classe_gal = np.array([classe_viste[id_viste == i][0] for i in id_gal])
    print("galleria:", args.galleria, tuple(gal.shape))

    # --- 4. Cartella dell'esperimento -------------------------------------------------------------
    cartella_run = RADICE / "runs" / args.nome
    cartella_run.mkdir(parents=True, exist_ok=True)
    hash_dataset = subprocess.run(["git", "-C", str(RADICE), "rev-parse", "HEAD"],
                                  capture_output=True, text=True).stdout.strip()
    (cartella_run / "config.json").write_text(json.dumps({
        "metodo": "B1 retrieval (backbone DINO congelato)",
        "modello": args.modello,
        "pesi": cfg["nome"],
        "ingresso_hxw": list(dim),
        "pooling": args.pooling,
        "galleria": args.galleria,
        "passo_viste_train": args.passo_viste if args.galleria != "pulite" else None,
        "elementi_galleria": int(gal.shape[0]),
        "centratura": args.centra,
        "bianchimento": args.bianca,
        "orientamenti_query": [0, 180],
        "punteggio_classe": "massimo della similarita coseno tra gli elementi della galleria della classe",
        "seed": SEED,
        "dispositivo": str(dispositivo),
        "batch": args.batch,
        "hash_commit_dataset": hash_dataset,
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "data": datetime.now().isoformat(timespec="seconds"),
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    # --- 5. Valutazione sugli split richiesti -----------------------------------------------------
    for split in args.split:
        if split == "real":
            if not FOTO_REALI.exists():
                print("data/real non esiste ancora: salto le foto reali")
                continue
            voci, card_ids = leggi_voci_reali(class_to_idx)
        else:
            voci, card_ids = leggi_voci_split(split, class_to_idx)
        if args.limite:
            voci, card_ids = voci[:args.limite], card_ids[:args.limite]

        tutte_sim, ruotata = [], []
        for x, _ in DataLoader(ListaImmagini(voci, trasf), batch_size=args.batch):
            sim0 = prepara(embed(x)) @ gal.T                                            # [B, elementi galleria]
            sim180 = prepara(embed(torch.rot90(x, 2, dims=(2, 3)))) @ gal.T
            tutte_sim.append(torch.maximum(sim0, sim180))                               # tiene l'orientamento migliore
            ruotata.append(sim180.max(dim=1).values > sim0.max(dim=1).values)
        sim = torch.cat(tutte_sim).numpy()                       # [N, elementi galleria]
        ruotata = torch.cat(ruotata).numpy()                     # True se ha vinto la lettura a 180°

        # Punteggio di classe = similarità massima tra gli elementi della galleria di quella classe
        punteggi = np.full((len(voci), n_classi), -1.0, dtype=np.float32)
        for c in range(n_classi):
            if (classe_gal == c).any():
                punteggi[:, c] = sim[:, classe_gal == c].max(axis=1)

        np.savez(cartella_run / f"scores_{split}.npz",
                 punteggi=punteggi,
                 etichette=np.array([cl for _, cl in voci]),
                 percorsi=np.array([str(p.relative_to(RADICE)) for p, _ in voci]),
                 carta_vera=np.array(card_ids),
                 carta_migliore=np.array([id_gal[i] for i in sim.argmax(axis=1)]),
                 ruotata_180=ruotata,
                 classi=np.array(meta["classes"]))
        top1 = (punteggi.argmax(axis=1) == np.array([cl for _, cl in voci])).mean()
        print(f"{split}: {len(voci)} immagini, top-1 = {top1:.4f}, "
              f"scelto 180° nel {ruotata.mean():.1%} dei casi")


if __name__ == "__main__":
    main()
