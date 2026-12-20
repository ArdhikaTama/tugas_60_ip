#!/usr/bin/env python3
"""SVM linear (LinearSVC, soft margin): tuning C dan class_weight di validation, evaluasi di test."""

import argparse
import sys
import time
import warnings
from pathlib import Path

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.svm import LinearSVC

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
    ap = argparse.ArgumentParser(description="Latih SVM linear pada dataset login SSH")
    ap.add_argument("--data", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--c", nargs="+", type=float, default=[0.01, 0.1, 1.0, 10.0, 100.0])
    ap.add_argument("--class-weight", nargs="+", default=["none", "balanced"])
    ap.add_argument("--tune-train-rows", type=int, default=0)
    ap.add_argument("--tune-val-rows", type=int, default=0)
    ap.add_argument("--final-train-rows", type=int, default=0)
    ap.add_argument("--max-iter", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    d = load_data(args.data)
    stem = Path(args.data).stem
    task = "binary" if "binary" in stem else "multi"
    scenario, split = stem.split("_")[0], stem.split("_")[1]
    metric_key = select_metric(task)

    X_train, y_train = d["X_train"], d["y_train"]
    X_val, y_val = d["X_val"], d["y_val"]

    tune_tr = stratified_subsample(y_train, args.tune_train_rows, args.seed) if args.tune_train_rows else np.arange(len(y_train))
    tune_va = stratified_subsample(y_val, args.tune_val_rows, args.seed) if args.tune_val_rows else np.arange(len(y_val))

    print(f"=== SVM scen{scenario} {split} {task} ===")
    print(f"tuning: train {len(tune_tr):,} baris, validation {len(tune_va):,} baris")

    weights = {w: (None if w == "none" else w) for w in args.class_weight}
    rows = []
    best = None
    for cw_label, cw in weights.items():
        for c in args.c:
            model = LinearSVC(C=c, class_weight=cw, max_iter=args.max_iter, random_state=args.seed)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                t0 = time.perf_counter()
                model.fit(X_train[tune_tr], y_train[tune_tr])
                fit_s = time.perf_counter() - t0
                t0 = time.perf_counter()
                pred = model.predict(X_val[tune_va])
                pred_s = time.perf_counter() - t0
            n_warn = sum(1 for w in caught if issubclass(w.category, ConvergenceWarning))

            m = score(y_val[tune_va], pred, task)
            row = {
                "config": f"C={c:g} cw={cw_label}",
                "C": c,
                "class_weight": cw_label,
                "fit_seconds": round(fit_s, 2),
                "predict_seconds": round(pred_s, 2),
                "convergence_warnings": n_warn,
                **m,
            }
            rows.append(row)
            print(f"  C={c:<7g} cw={cw_label:<9} {metric_key}={m[metric_key]:.4f} accuracy={m['accuracy']:.4f} fit={fit_s:.1f}s")

            if best is None or m[metric_key] > best["metric"]:
                best = {"C": c, "cw_label": cw_label, "cw": cw, "metric": m[metric_key]}

    write_csv(Path(args.outdir) / f"val_svm_{scenario}_{split}_{task}.csv", rows)
    print(f"\nC terbaik: {best['C']:g} (class_weight={best['cw_label']}, {metric_key}={best['metric']:.4f})")

    # Refit training+validation untuk setiap opsi class_weight terbaik, supaya efek imbalance terlihat di test.
    X_full = np.vstack([X_train, X_val])
    y_full = np.concatenate([y_train, y_val])
    fit_idx = stratified_subsample(y_full, args.final_train_rows, args.seed) if args.final_train_rows else np.arange(len(y_full))

    for cw_label, cw in weights.items():
        name = f"svm_{scenario}_{split}_{task}_C{best['C']:g}_cw{cw_label}"
        model = LinearSVC(C=best["C"], class_weight=cw, max_iter=args.max_iter, random_state=args.seed)
        t0 = time.perf_counter()
        model.fit(X_full[fit_idx], y_full[fit_idx])
        fit_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        y_pred = model.predict(d["X_test"])
        pred_s = time.perf_counter() - t0

        m = score(d["y_test"], y_pred, task)
        print(f"TEST C={best['C']:g} cw={cw_label} (train {len(fit_idx):,}): " + ", ".join(f"{k}={v:.4f}" for k, v in m.items()))

        info = {
            "model": "SVM(LinearSVC)",
            "params": {"C": best["C"], "class_weight": cw_label, "max_iter": args.max_iter},
            "task": task,
            "scenario": scenario,
            "split": split,
            "fit_rows": int(len(fit_idx)),
            "test_rows": int(len(d["X_test"])),
            "fit_seconds": round(fit_s, 3),
            "predict_seconds": round(pred_s, 3),
            **m,
        }
        save_preds(args.outdir, name, task, d["y_test"], y_pred, info)
        log(args.outdir, f"SVM {name} fit {fit_s:.1f}s predict {pred_s:.1f}s test=" + " ".join(f"{k}={v:.4f}" for k, v in m.items()))
        print(f"Prediksi disimpan: preds/{name}.npz")


if __name__ == "__main__":
    main()
