"""Baseline B1: retrieval zero-shot con un backbone DINO congelato (DINOv2 o DINOv3).

Idea: ogni carta pulita (91) diventa un vettore (embedding). Per una foto si calcola il suo vettore e lo si
confronta con quello di ogni carta tramite similarità coseno. Il punteggio di una CLASSE è la similarità
massima tra le carte di quella classe. Nessun addestramento.

Carta a testa in giù: la foto viene embeddata due volte (0° e 180°) e si tiene la similarità maggiore.

Uso:
    venv/bin/python riconoscimento/retrieval.py --nome b1_dinov3s --modello dinov3-small
Modelli: dinov2-small, dinov2-base (HuggingFace transformers), dinov3-small, dinov3-base (timm).
Salva in runs/<nome>/: config.json e scores_<split>.npz (punteggi [immagini x 58 classi], letti da evaluate.py).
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
# devono essere multiple della patch: 308x224 (DINOv2) e 320x224 (DINOv3) conservano quasi il rapporto.
MODELLI = {
    "dinov2-small": {"libreria": "hf", "nome": "facebook/dinov2-small", "dim": (308, 224)},
    "dinov2-base": {"libreria": "hf", "nome": "facebook/dinov2-base", "dim": (308, 224)},
    "dinov3-small": {"libreria": "timm", "nome": "vit_small_patch16_dinov3.lvd1689m", "dim": (320, 224)},
    "dinov3-base": {"libreria": "timm", "nome": "vit_base_patch16_dinov3.lvd1689m", "dim": (320, 224)},
}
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
    """Per val/test: legge manifest.csv. Restituisce [(percorso, indice_classe)], [card_id]."""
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
def embedding(modello, batch, dispositivo, libreria):
    """Batch di immagini -> vettori (token CLS), normalizzati a lunghezza 1."""
    batch = batch.to(dispositivo)
    if libreria == "hf":
        v = modello(pixel_values=batch).pooler_output   # token CLS (riassunto dell'immagine)
    else:
        v = modello(batch)                               # timm con num_classes=0: stesso token CLS
    return torch.nn.functional.normalize(v, dim=1).cpu()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", required=True, help="nome dell'esperimento in runs/")
    ap.add_argument("--modello", choices=list(MODELLI), default="dinov2-small")
    ap.add_argument("--centra", action="store_true",
                    help="sottrae la media dei riferimenti dagli embedding (riduce le 'calamite')")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--split", nargs="+", default=["val", "test"],
                    help="val, test e/o real (foto reali in data/real, solo valutazione)")
    args = ap.parse_args()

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
    modello = carica_modello(args.modello, dispositivo)
    trasf = trasformazione(cfg["dim"])

    def embed(x):
        return embedding(modello, x, dispositivo, libreria)

    # --- 1. Riferimenti: le 91 carte pulite -------------------------------------------------------
    with open(CARTE_PULITE / "cards.csv", newline="", encoding="utf-8") as f:
        carte = list(csv.DictReader(f))
    voci_rif = [(CARTE_PULITE / c["image"], class_to_idx[etichetta_a_cartella(c["label"])]) for c in carte]
    classe_carta = np.array([cl for _, cl in voci_rif])      # classe di ciascuna delle 91 carte
    id_carte = [c["card_id"] for c in carte]
    vettori = [embed(x) for x, _ in DataLoader(ListaImmagini(voci_rif, trasf), batch_size=args.batch)]
    rif = torch.cat(vettori)                                  # [91, dimensione dell'embedding]
    print("riferimenti:", tuple(rif.shape))

    # Centratura opzionale: si toglie la media dei riferimenti a riferimenti e query, poi si rinormalizza.
    media = rif.mean(dim=0, keepdim=True) if args.centra else torch.zeros(1, rif.shape[1])

    def prepara(v):
        return torch.nn.functional.normalize(v - media, dim=1)

    rif = prepara(rif)

    # --- 2. Cartella dell'esperimento -------------------------------------------------------------
    cartella_run = RADICE / "runs" / args.nome
    cartella_run.mkdir(parents=True, exist_ok=True)
    hash_dataset = subprocess.run(["git", "-C", str(RADICE), "rev-parse", "HEAD"],
                                  capture_output=True, text=True).stdout.strip()
    (cartella_run / "config.json").write_text(json.dumps({
        "metodo": "B1 retrieval zero-shot",
        "modello": args.modello,
        "pesi": cfg["nome"],
        "ingresso_hxw": list(cfg["dim"]),
        "embedding": "CLS normalizzato" + (", centrato sulla media dei riferimenti" if args.centra else ""),
        "orientamenti_query": [0, 180],
        "punteggio_classe": "massimo della similarita coseno tra le carte della classe",
        "seed": SEED,
        "dispositivo": str(dispositivo),
        "batch": args.batch,
        "hash_commit_dataset": hash_dataset,
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "data": datetime.now().isoformat(timespec="seconds"),
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    # --- 3. Valutazione sugli split richiesti -----------------------------------------------------
    for split in args.split:
        if split == "real":
            if not FOTO_REALI.exists():
                print("data/real non esiste ancora: salto le foto reali")
                continue
            voci, card_ids = leggi_voci_reali(class_to_idx)
        else:
            voci, card_ids = leggi_voci_split(split, class_to_idx)

        tutte_sim, ruotata = [], []
        for x, _ in DataLoader(ListaImmagini(voci, trasf), batch_size=args.batch):
            sim0 = prepara(embed(x)) @ rif.T                                            # [B, 91]
            sim180 = prepara(embed(torch.rot90(x, 2, dims=(2, 3)))) @ rif.T
            migliore = torch.maximum(sim0, sim180)                                      # tiene l'orientamento migliore
            tutte_sim.append(migliore)
            ruotata.append(sim180.max(dim=1).values > sim0.max(dim=1).values)
        sim = torch.cat(tutte_sim).numpy()                       # [N, 91]
        ruotata = torch.cat(ruotata).numpy()                     # True se ha vinto la lettura a 180°

        # Punteggio di classe = similarità massima tra le carte di quella classe
        punteggi = np.full((len(voci), n_classi), -1.0, dtype=np.float32)
        for c in range(n_classi):
            punteggi[:, c] = sim[:, classe_carta == c].max(axis=1)

        np.savez(cartella_run / f"scores_{split}.npz",
                 punteggi=punteggi,
                 etichette=np.array([cl for _, cl in voci]),
                 percorsi=np.array([str(p.relative_to(RADICE)) for p, _ in voci]),
                 carta_vera=np.array(card_ids),
                 carta_migliore=np.array([id_carte[i] for i in sim.argmax(axis=1)]),
                 ruotata_180=ruotata,
                 classi=np.array(meta["classes"]))
        top1 = (punteggi.argmax(axis=1) == np.array([cl for _, cl in voci])).mean()
        print(f"{split}: {len(voci)} immagini, top-1 = {top1:.4f}, "
              f"scelto 180° nel {ruotata.mean():.1%} dei casi")


if __name__ == "__main__":
    main()
