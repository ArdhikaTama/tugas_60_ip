#!/usr/bin/env python3
"""K-NN: tuning K di validation, lalu evaluasi sekali di test."""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.neighbors import KNeighborsClassifier

sys.path.insert(0, str(Path(__file__).parent))
from common import (  # noqa: E402
    load_data,
    log,
    save_preds,
    score,
    select_metric,
    stratified_subsample,
    write_csv,
)


def main():
    ap = argparse.ArgumentParser(description="Latih KNN pada dataset login SSH")
    ap.add_argument("--data", required=True, help="File .npz hasil prepare_data.py")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--k", nargs="+", type=int, default=[1, 3, 5, 7, 9, 15])
    ap.add_argument("--tune-train-rows", type=int, default=0, help="0 = seluruh training")
    ap.add_argument("--tune-val-rows", type=int, default=0, help="0 = seluruh validation")
    ap.add_argument("--final-train-rows", type=int, default=0, help="0 = seluruh training+validation")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    d = load_data(args.data)
    task = "binary" if "binary" in Path(args.data).stem else "multi"
    name = f"knn_{Path(args.data).stem}"
    metric_key = select_metric(task)

    X_train, y_train = d["X_train"], d["y_train"]
    X_val, y_val = d["X_val"], d["y_val"]

    tune_tr = stratified_subsample(y_train, args.tune_train_rows, args.seed) if args.tune_train_rows else np.arange(len(y_train))
    tune_va = stratified_subsample(y_val, args.tune_val_rows, args.seed) if args.tune_val_rows else np.arange(len(y_val))

    print(f"=== KNN {name} ===")
    print(f"tuning: train {len(tune_tr):,} baris, validation {len(tune_va):,} baris")
    print(f"test: {len(d['X_test']):,} baris (dievaluasi sekali di akhir)")

    rows = []
    best = None
    for k in args.k:
        model = KNeighborsClassifier(n_neighbors=k, metric="euclidean", algorithm="brute", n_jobs=-1)
        t0 = time.perf_counter()
        model.fit(X_train[tune_tr], y_train[tune_tr])
        fit_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        pred = model.predict(X_val[tune_va])
        pred_s = time.perf_counter() - t0

        m = score(y_val[tune_va], pred, task)
        row = {"config": f"K={k}", "k": k, "train_seconds": round(fit_s, 3), "predict_seconds": round(pred_s, 3), **m}
        rows.append(row)
        print(f"  K={k:<3} {metric_key}={m[metric_key]:.4f} accuracy={m['accuracy']:.4f} fit={fit_s:.1f}s predict={pred_s:.1f}s")

        if best is None or m[metric_key] > best["metric"]:
            best = {"k": k, "metric": m[metric_key], "row": row}

    write_csv(Path(args.outdir) / f"val_{name}.csv", rows)
    print(f"\nK terbaik: {best['k']} ({metric_key}={best['metric']:.4f})")

    # Refit pada training + validation, uji sekali di test.
    X_full = np.vstack([X_train, X_val])
    y_full = np.concatenate([y_train, y_val])
    fit_idx = stratified_subsample(y_full, args.final_train_rows, args.seed) if args.final_train_rows else np.arange(len(y_full))

    model = KNeighborsClassifier(n_neighbors=best["k"], metric="euclidean", algorithm="brute", n_jobs=-1)
    t0 = time.perf_counter()
    model.fit(X_full[fit_idx], y_full[fit_idx])
    fit_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    y_pred = model.predict(d["X_test"])
    pred_s = time.perf_counter() - t0

    m = score(d["y_test"], y_pred, task)
    print(f"TEST K={best['k']} (train {len(fit_idx):,} baris): " + ", ".join(f"{k}={v:.4f}" for k, v in m.items()))

    info = {
        "model": "KNN",
        "params": {"k": int(best["k"]), "metric": "euclidean"},
        "task": task,
        "scenario": Path(args.data).stem.split("_")[0],
        "split": Path(args.data).stem.split("_")[1],
        "fit_rows": int(len(fit_idx)),
        "test_rows": int(len(d["X_test"])),
        "fit_seconds": round(fit_s, 3),
        "predict_seconds": round(pred_s, 3),
        "tuning": {"train_rows": int(len(tune_tr)), "val_rows": int(len(tune_va))},
        **m,
    }
    save_preds(args.outdir, name, task, d["y_test"], y_pred, info)
    log(args.outdir, f"KNN {name} K={best['k']} fit {fit_s:.1f}s predict {pred_s:.1f}s test={json_dumps(m)}")
    print(f"Prediksi disimpan: preds/{name}.npz")


def json_dumps(m):
    return " ".join(f"{k}={v:.4f}" for k, v in m.items())


if __name__ == "__main__":
    main()
