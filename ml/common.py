"""Fungsi bersama untuk train_knn.py dan train_svm.py."""

import csv
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
)

# Label: 0 = Normal, 1 = Serangan, 2 = Perlu_Ditinjau. Positive class = Serangan (1).
SERANGAN = 1


def load_data(path):
    data = np.load(Path(path), allow_pickle=False)
    return {k: data[k] for k in data.files}


def select_metric(task):
    """Kelas Serangan untuk biner, macro F1 untuk 3 kelas."""
    return "f1_serangan" if task == "binary" else "f1_macro"


def score(y_true, y_pred, task):
    out = {"accuracy": accuracy_score(y_true, y_pred)}

    if task == "binary":
        out["precision_serangan"] = precision_score(y_true, y_pred, pos_label=SERANGAN, zero_division=0)
        out["recall_serangan"] = recall_score(y_true, y_pred, pos_label=SERANGAN, zero_division=0)
        out["f1_serangan"] = f1_score(y_true, y_pred, pos_label=SERANGAN, zero_division=0)
    else:
        out["f1_macro"] = f1_score(y_true, y_pred, average="macro", zero_division=0)
        out["recall_macro"] = recall_score(y_true, y_pred, average="macro", zero_division=0)

    return {k: float(v) for k, v in out.items()}


def stratified_subsample(y, n, seed=42):
    """Ambil n baris dengan proporsi kelas terjaga. n=0 atau >= len(y) berarti pakai semua."""
    n = int(n)
    if n <= 0 or n >= len(y):
        return np.arange(len(y))

    rng = np.random.default_rng(seed)
    picked = []
    for cls, count in zip(*np.unique(y, return_counts=True)):
        idx = np.flatnonzero(y == cls)
        take = max(1, int(round(n * count / len(y))))
        take = min(take, len(idx))
        picked.append(rng.choice(idx, size=take, replace=False))
    out = np.concatenate(picked)
    out.sort()
    return out


def write_csv(path, rows, fieldnames=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    fieldnames = fieldnames or list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def save_preds(outdir, name, task, y_true, y_pred, info):
    path = Path(outdir) / "preds" / f"{name}.npz"
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        path,
        y_true=y_true.astype(np.int8),
        y_pred=y_pred.astype(np.int8),
        meta=json.dumps({"name": name, "task": task, **info}),
    )
    return path


def log(outdir, text):
    path = Path(outdir) / "run_log.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().isoformat(timespec='seconds')}] {text}\n")


def timer():
    return time.perf_counter()
