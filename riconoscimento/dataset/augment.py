#!/usr/bin/env python3
"""
augment.py - genera il dataset sintetico per riconoscere il Pokémon dalla carta.

Parte dalle immagini "pulite" scaricate con fetch_tcgdex.py e produce, per ogni carta,
N viste che simulano la scansione di una carta sul tavolo: prospettiva, rotazione, sfondi vari, ombra,
luce/riflessi/olografico, sfocatura leggera, rumore, compressione JPEG. Sfondi = superfici
da tavolo uniformi; una parte delle carte è a testa in giù (carta dell'avversario). Niente dita.
NON si fa il flip orizzontale: testo e disegno specchiati non esistono nella realtà.

Esempi:
    python riconoscimento/dataset/augment.py --raw riconoscimento/data/raw/me03_it --out riconoscimento/data/aug/me03 --preview 24   # solo anteprima
    python riconoscimento/dataset/augment.py --raw riconoscimento/data/raw/me03_it --out riconoscimento/data/aug/me03 --per-card 60

Output (formato torchvision.datasets.ImageFolder):
    <out>/train|val|test/<classe>/<card_id>__<k>.jpg    classe = id Pokédex a 4 cifre ("0006") o "none"
    <out>/manifest.csv                                  percorso, split, card_id, label
    <out>/classes.json                                  elenco classi, indici, nomi delle carte

Split: le N viste di ogni carta sono divise 70/15/15 -> ogni carta compare in tutti e tre
gli split, con augmentation DIVERSE. Misura quindi "riconosco la stessa carta in condizioni
nuove", che è ciò che serve al gioco. Per una stima onesta aggiungi poi foto vere (data/real/).

Dipendenze: pip install opencv-python numpy
"""
import argparse
import csv
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np


# ----------------------------------------------------------------------------
# Carta: caricamento e maschera con angoli arrotondati
# ----------------------------------------------------------------------------
def rounded_mask(h, w, radius_frac=0.045):
    """Maschera 0/255 di un rettangolo con angoli arrotondati (come le carte vere)."""
    m = np.zeros((h, w), np.uint8)
    r = int(round(min(h, w) * radius_frac))
    cv2.rectangle(m, (r, 0), (w - r - 1, h - 1), 255, -1)
    cv2.rectangle(m, (0, r), (w - 1, h - r - 1), 255, -1)
    for cx, cy in [(r, r), (w - r - 1, r), (r, h - r - 1), (w - r - 1, h - r - 1)]:
        cv2.circle(m, (cx, cy), r, 255, -1, cv2.LINE_AA)
    return m


def load_card(path, work_height=720):
    """Legge la carta (BGR uint8) e la sua maschera; la riduce a un'altezza di lavoro."""
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(path)
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    alpha = None
    if img.shape[2] == 4:
        alpha, img = img[:, :, 3], img[:, :, :3]
    h, w = img.shape[:2]
    if h > work_height:
        w = int(round(w * work_height / h))
        h = work_height
        img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
        if alpha is not None:
            alpha = cv2.resize(alpha, (w, h), interpolation=cv2.INTER_AREA)
    mask = rounded_mask(h, w)
    if alpha is not None:
        mask = cv2.min(mask, alpha)
    return img, mask


# ----------------------------------------------------------------------------
# Augmentation sull'aspetto della carta (colore, riflessi)
# ----------------------------------------------------------------------------
def jitter_color(img_u8, rng):
    """Gamma, contrasto, luminosità, bilanciamento del bianco e saturazione. Ritorna float32 [0,1]."""
    x = img_u8.astype(np.float32) / 255.0
    x = np.power(np.clip(x, 0, 1), rng.uniform(0.7, 1.4))
    x = (x - 0.5) * rng.uniform(0.75, 1.25) + 0.5 + rng.uniform(-0.12, 0.12)
    x = x * rng.uniform(0.88, 1.12, size=3).astype(np.float32)
    gray = x.mean(axis=2, keepdims=True)
    x = gray + (x - gray) * rng.uniform(0.7, 1.3)
    return np.clip(x, 0, 1)


def add_glare(x, rng):
    """Riflesso luminoso: macchia morbida (luce) oppure fascia diagonale (effetto olografico)."""
    h, w = x.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    if rng.random() < 0.5:
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        sx, sy = rng.uniform(0.1, 0.5) * w, rng.uniform(0.1, 0.5) * h
        g = np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))
    else:
        ang = rng.uniform(0, np.pi)
        d = (xx - w / 2) * np.cos(ang) + (yy - h / 2) * np.sin(ang)
        d0 = rng.uniform(-0.4, 0.4) * max(h, w)
        wd = rng.uniform(0.05, 0.2) * max(h, w)
        g = np.exp(-(((d - d0) / wd) ** 2))
    tint = (0.85 + 0.15 * rng.random(3)).astype(np.float32)  # quasi bianco, leggermente colorato
    return np.clip(x + rng.uniform(0.15, 0.7) * g[..., None] * tint, 0, 1)


# ----------------------------------------------------------------------------
# Geometria: posizione, rotazione e prospettiva della carta nell'immagine
# ----------------------------------------------------------------------------
def sample_quad(tw, th, W, H, rng, rot_max, persp):
    """Sceglie dove cadono i 4 angoli della carta (ordine: alto-sx, alto-dx, basso-dx, basso-sx)."""
    theta = np.deg2rad(np.clip(rng.normal(0, rot_max / 2), -rot_max, rot_max))
    pts = np.array([[-tw / 2, -th / 2], [tw / 2, -th / 2], [tw / 2, th / 2], [-tw / 2, th / 2]], np.float32)
    R = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]], np.float32)
    pts = pts @ R.T
    pts = pts + (rng.uniform(-persp, persp, size=(4, 2)) * np.array([tw, th])).astype(np.float32)
    ext_w = pts[:, 0].max() - pts[:, 0].min()
    ext_h = pts[:, 1].max() - pts[:, 1].min()
    max_dx = max(0.0, (W - ext_w) / 2) + 0.02 * W
    max_dy = max(0.0, (H - ext_h) / 2) + 0.02 * H
    c = np.array([W / 2 + rng.uniform(-max_dx, max_dx), H / 2 + rng.uniform(-max_dy, max_dy)], np.float32)
    return (pts + c).astype(np.float32)


# ----------------------------------------------------------------------------
# Sfondi procedurali: superfici da tavolo, uniformi
# ----------------------------------------------------------------------------
# Colori tipici di un tavolo/tappetino da gioco (BGR, 0..1). Ogni sfondo parte da uno di questi
# e viene variato un po' (luminosità, tinta), così non esistono sfondi "arcobaleno".
TABLE_COLORS = [
    (0.20, 0.32, 0.50),  # legno chiaro
    (0.12, 0.20, 0.35),  # legno scuro
    (0.28, 0.42, 0.62),  # legno naturale
    (0.55, 0.55, 0.55),  # grigio
    (0.85, 0.85, 0.85),  # bianco/laminato chiaro
    (0.10, 0.10, 0.10),  # tappetino nero
    (0.30, 0.25, 0.15),  # feltro/tappetino blu scuro
    (0.18, 0.35, 0.18),  # feltro verde
    (0.15, 0.15, 0.40),  # tappetino rosso scuro
]


def random_background(W, H, rng):
    """Tavolo quasi uniforme: colore di base + luce che sfuma + venature/grana leggere."""
    base = np.array(TABLE_COLORS[int(rng.integers(0, len(TABLE_COLORS)))], np.float32)
    base = base * rng.uniform(0.8, 1.2) + rng.uniform(-0.04, 0.04, size=3).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # luce non perfettamente uniforme: gradiente morbido in una direzione a caso (+-15%)
    ang = rng.uniform(0, 2 * np.pi)
    t = (xx / W - 0.5) * np.cos(ang) + (yy / H - 0.5) * np.sin(ang)
    bg = base + (t * rng.uniform(-0.3, 0.3))[..., None]

    if rng.random() < 0.4:  # venature del legno, molto leggere
        ang = rng.uniform(0, np.pi)
        d = xx * np.cos(ang) + yy * np.sin(ang)
        wave = np.sin(d / rng.uniform(4, 20) + 3 * np.sin(d / rng.uniform(40, 120)))
        bg = bg + rng.uniform(0.01, 0.04) * wave[..., None]

    bg = bg + rng.normal(0, rng.uniform(0.005, 0.02), size=(H, W, 1)).astype(np.float32)  # grana
    return np.clip(bg, 0, 1).astype(np.float32)


# ----------------------------------------------------------------------------
# Effetti "fotocamera" applicati a tutta l'immagine
# ----------------------------------------------------------------------------
def motion_blur(x, rng):
    k = int(rng.integers(3, 6))
    kern = np.zeros((k, k), np.float32)
    kern[k // 2, :] = 1.0
    M = cv2.getRotationMatrix2D(((k - 1) / 2, (k - 1) / 2), float(rng.uniform(0, 180)), 1.0)
    kern = cv2.warpAffine(kern, M, (k, k))
    return cv2.filter2D(x, -1, kern / max(kern.sum(), 1e-6))


def camera_effects(x, rng):
    # Blur leggero: la carta sta su un tavolo ed è scansionata, non è una foto mossa.
    # if/elif: non si sommano mai due tipi di blur.
    r = rng.random()
    if r < 0.15:
        x = cv2.GaussianBlur(x, (0, 0), rng.uniform(0.4, 1.0))  # leggermente fuori fuoco
    elif r < 0.25:
        x = motion_blur(x, rng)  # micro-movimento
    if rng.random() < 0.15:  # bassa risoluzione: riduci e reingrandisci
        H, W = x.shape[:2]
        f = rng.uniform(0.6, 0.85)
        x = cv2.resize(cv2.resize(x, (max(8, int(W * f)), max(8, int(H * f))), interpolation=cv2.INTER_AREA),
                       (W, H), interpolation=cv2.INTER_LINEAR)
    if rng.random() < 0.3:  # vignettatura
        H, W = x.shape[:2]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = ((xx / W - 0.5) ** 2 + (yy / H - 0.5) ** 2) / 0.5
        x = x * (1 - rng.uniform(0.1, 0.4) * d)[..., None]
    x = x + rng.normal(0, rng.uniform(0, 0.05), size=x.shape).astype(np.float32)  # rumore del sensore
    img = (np.clip(x, 0, 1) * 255).astype(np.uint8)
    ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(35, 96))])
    return cv2.imdecode(enc, cv2.IMREAD_COLOR) if ok else img


# ----------------------------------------------------------------------------
# Un campione completo
# ----------------------------------------------------------------------------
def generate_sample(card, mask, W, H, rng, a):
    ch0, cw0 = card.shape[:2]
    s = rng.uniform(a.min_scale, a.max_scale)
    th = s * H
    tw = th * cw0 / ch0
    if tw > 0.98 * W:
        tw = 0.98 * W
        th = tw * ch0 / cw0
    tw_i, th_i = max(8, int(round(tw))), max(8, int(round(th)))
    c = cv2.resize(card, (tw_i, th_i), interpolation=cv2.INTER_AREA)
    m = cv2.resize(mask, (tw_i, th_i), interpolation=cv2.INTER_AREA)
    if rng.random() < a.upside_down_prob:  # carta dell'avversario: ruotata di 180 gradi
        c = cv2.rotate(c, cv2.ROTATE_180)
        m = cv2.rotate(m, cv2.ROTATE_180)

    x = jitter_color(c, rng)
    if rng.random() < a.glare_prob:
        x = add_glare(x, rng)

    dst = sample_quad(tw_i, th_i, W, H, rng, a.rot_max, a.persp)
    src = np.float32([[0, 0], [tw_i, 0], [tw_i, th_i], [0, th_i]])
    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(x, M, (W, H), flags=cv2.INTER_LINEAR)
    wm = cv2.warpPerspective(m, M, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32) / 255.0

    bg = random_background(W, H, rng)
    # ombra morbida sotto la carta
    sh = cv2.warpAffine(wm, np.float32([[1, 0, rng.uniform(-8, 8)], [0, 1, rng.uniform(2, 10)]]), (W, H))
    sh = cv2.GaussianBlur(sh, (0, 0), rng.uniform(2, 7))
    bg = bg * (1 - rng.uniform(0.15, 0.5) * sh[..., None])

    out = bg * (1 - wm[..., None]) + warped * wm[..., None]
    return camera_effects(out, rng)


# ----------------------------------------------------------------------------
# Split, cartelle, orchestrazione
# ----------------------------------------------------------------------------
def class_folder(label):
    return "none" if label == "none" else f"{int(label):04d}"


def split_of(k, n, ratios):
    n_val = max(1, int(round(n * ratios[1]))) if n >= 3 else 0
    n_test = max(1, int(round(n * ratios[2]))) if n >= 3 else 0
    n_train = n - n_val - n_test
    return "train" if k < n_train else ("val" if k < n_train + n_val else "test")


def process_card(job):
    idx, row, a = job
    cv2.setNumThreads(1)
    card, mask = load_card(Path(a.raw) / row["image"])
    rows = []
    for k in range(a.per_card):
        rng = np.random.default_rng(np.random.SeedSequence([a.seed, idx, k]))  # riproducibile
        img = generate_sample(card, mask, a.width, a.height, rng, a)
        split = split_of(k, a.per_card, a.ratios)
        rel = Path(split) / class_folder(row["label"]) / f"{row['card_id']}__{k:03d}.jpg"
        (Path(a.out) / rel).parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(Path(a.out) / rel), img, [cv2.IMWRITE_JPEG_QUALITY, 93])
        rows.append((rel.as_posix(), split, row["card_id"], row["label"]))
    return rows


def make_preview(rows, a, n):
    """Griglia di n campioni casuali per controllare a occhio le augmentation."""
    rng0 = np.random.default_rng(a.seed + 12345)
    tiles = []
    for j in range(n):
        idx = int(rng0.integers(0, len(rows)))
        card, mask = load_card(Path(a.raw) / rows[idx]["image"])
        img = generate_sample(card, mask, a.width, a.height, np.random.default_rng([a.seed, idx, j]), a)
        cv2.putText(img, f"{rows[idx]['card_id']} -> {class_folder(rows[idx]['label'])}", (4, 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(img, f"{rows[idx]['card_id']} -> {class_folder(rows[idx]['label'])}", (4, 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1, cv2.LINE_AA)
        tiles.append(img)
    cols = min(6, n)
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    grid = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    path = Path(a.out) / "preview.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), grid)
    print(f"Anteprima salvata in {path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", required=True, help="cartella con cards.csv e le immagini (da fetch_tcgdex.py)")
    ap.add_argument("--out", required=True, help="cartella di output del dataset")
    ap.add_argument("--per-card", type=int, default=60, help="viste generate per ogni carta (default 60)")
    ap.add_argument("--width", type=int, default=256, help="larghezza immagini (default 256)")
    ap.add_argument("--height", type=int, default=360, help="altezza immagini (default 360, rapporto 5:7)")
    ap.add_argument("--ratios", type=float, nargs=3, default=[0.7, 0.15, 0.15], metavar=("TRAIN", "VAL", "TEST"))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--min-scale", type=float, default=0.62, help="altezza minima carta / altezza immagine")
    ap.add_argument("--max-scale", type=float, default=0.92, help="altezza massima carta / altezza immagine")
    ap.add_argument("--rot-max", type=float, default=20.0, help="rotazione massima in gradi")
    ap.add_argument("--persp", type=float, default=0.06, help="forza della prospettiva (0 = nessuna, max ~0.12)")
    ap.add_argument("--glare-prob", type=float, default=0.35, help="probabilità di riflesso/olografico")
    ap.add_argument("--upside-down-prob", type=float, default=0.3,
                    help="probabilità di carta a testa in giù (vista della carta dell'avversario)")
    ap.add_argument("--drop-none", action="store_true",
                    help="escludi Allenatore/Energia (default: restano nella classe 'none')")
    ap.add_argument("--limit", type=int, default=0, help="usa solo le prime N carte (per prove veloci)")
    ap.add_argument("--preview", type=int, default=0, metavar="N",
                    help="genera solo una griglia di N campioni (preview.jpg) ed esci")
    a = ap.parse_args()

    if abs(sum(a.ratios) - 1.0) > 1e-6:
        sys.exit("--ratios deve sommare a 1")
    with open(Path(a.raw) / "cards.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if a.drop_none:
        rows = [r for r in rows if r["label"] != "none"]
    if a.limit:
        rows = rows[: a.limit]
    if not rows:
        sys.exit("Nessuna carta da elaborare.")

    if a.preview:
        make_preview(rows, a, a.preview)
        return

    print(f"{len(rows)} carte x {a.per_card} viste = {len(rows) * a.per_card} immagini -> {a.out}")
    jobs = [(i, r, a) for i, r in enumerate(rows)]
    manifest = []
    with Pool(a.workers) as pool:
        for n, res in enumerate(pool.imap_unordered(process_card, jobs), 1):
            manifest.extend(res)
            if n % 20 == 0 or n == len(jobs):
                print(f"  {n}/{len(jobs)} carte")
    manifest.sort()

    out = Path(a.out)
    with open(out / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path", "split", "card_id", "label"])
        w.writerows(manifest)

    classes = sorted({class_folder(r["label"]) for r in rows})  # "0006" < "0025" < ... < "none"
    names = {}
    for r in rows:
        names.setdefault(class_folder(r["label"]), [])
        if r["name"] not in names[class_folder(r["label"])]:
            names[class_folder(r["label"])].append(r["name"])
    with open(out / "classes.json", "w", encoding="utf-8") as f:
        json.dump({"classes": classes,
                   "class_to_idx": {c: i for i, c in enumerate(classes)},
                   "names": names}, f, ensure_ascii=False, indent=2)

    counts = {s: sum(1 for m in manifest if m[1] == s) for s in ("train", "val", "test")}
    print(f"Fatto: {len(classes)} classi, immagini per split: {counts}")


if __name__ == "__main__":
    main()
