#!/usr/bin/env python3
"""Evaluasi: confusion matrix, metrik per kelas, baseline, tabel perbandingan."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from common import write_csv  # noqa: E402

# Urutan kelas: Serangan dulu, sesuai slide dosen.
ORDERS = {
    "binary": ([1, 0], ["Serangan", "Normal"]),
    "multi": ([1, 0, 2], ["Serangan", "Normal", "Perlu Ditinjau"]),
}


def plot_cm(cm, labels, title, path):
    fig, ax = plt.subplots(figsize=(1.6 * len(labels) + 2.2, 1.3 * len(labels) + 2))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(labels)), labels=labels)
    ax.set_yticks(range(len(labels)), labels=labels)
    ax.set_xlabel("Prediksi")
    ax.set_ylabel("Aktual")
    ax.set_title(title, fontsize=10)

    total = cm.sum()
    row_totals = cm.sum(axis=1, keepdims=True)
    for i in range(len(labels)):
        for j in range(len(labels)):
            value = cm[i, j]
            share = value / row_totals[i, 0] if row_totals[i, 0] else 0
            ax.text(
                j, i, f"{value:,}\n({share:.1%})",
                ha="center", va="center", fontsize=9,
                color="white" if value > cm.max() * 0.5 else "black",
            )
    fig.colorbar(im, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()

    outdir = Path(args.outdir)
    pred_files = sorted((outdir / "preds").glob("*.npz"))
    if not pred_files:
        raise SystemExit("Tidak ada file prediksi di ml/output/preds")

    rows = []
    per_class_rows = []
    baseline_rows = []
    seen_tests = set()

    for path in pred_files:
        d = np.load(path, allow_pickle=True)
        meta = json.loads(str(d["meta"]))
        y_true, y_pred = d["y_true"], d["y_pred"]
        task = meta.get("task", "binary")
        order, labels = ORDERS[task]
        name = path.stem

        cm = confusion_matrix(y_true, y_pred, labels=order)
        precision, recall, f1, support = precision_recall_fscore_support(
            y_true, y_pred, labels=order, average=None, zero_division=0
        )

        tn, fp, fn, tp = (0, 0, 0, 0)
        if task == "binary":
            cm_full = confusion_matrix(y_true, y_pred, labels=[o for o in order])
            # urutan [Serangan, Normal] -> TP, FN / FP, TN
            tp = int(cm_full[0, 0]); fn = int(cm_full[0, 1])
            fp = int(cm_full[1, 0]); tn = int(cm_full[1, 1])

        macro_f1 = f1_score(y_true, y_pred, average="macro", zero_division=0)
        micro_f1 = f1_score(y_true, y_pred, average="micro", zero_division=0)
        weighted_f1 = f1_score(y_true, y_pred, average="weighted", zero_division=0)
        accuracy = accuracy_score(y_true, y_pred)

        rows.append({
            "config": name,
            "model": meta.get("model"),
            "scenario": meta.get("scenario"),
            "split": meta.get("split"),
            "task": task,
            "params": json.dumps(meta.get("params", {}), ensure_ascii=False),
            "accuracy": round(float(accuracy), 6),
            "precision_serangan": round(float(precision[0]), 6),
            "recall_serangan": round(float(recall[0]), 6),
            "f1_serangan": round(float(f1[0]), 6),
            "macro_f1": round(float(macro_f1), 6),
            "micro_f1": round(float(micro_f1), 6),
            "weighted_f1": round(float(weighted_f1), 6),
            "TP": tp, "FN": fn, "FP": fp, "TN": tn,
            "fit_rows": meta.get("fit_rows"),
            "fit_seconds": meta.get("fit_seconds"),
            "predict_seconds": meta.get("predict_seconds"),
            "micro_eq_accuracy": bool(abs(micro_f1 - accuracy) < 1e-9),
        })

        for lab, p, r, f, s in zip(labels, precision, recall, f1, support):
            per_class_rows.append({
                "config": name, "task": task, "kelas": lab,
                "precision": round(float(p), 6), "recall": round(float(r), 6),
                "f1": round(float(f), 6), "support": int(s),
            })

        key = (meta.get("split"), task)
        if key not in seen_tests:
            seen_tests.add(key)
            baseline_rows.append({
                "split": meta.get("split"),
                "task": task,
                "model": "Baseline (semua Normal)",
                "accuracy": round(float(np.mean(y_true == 0)), 6),
                "precision_serangan": 0.0,
                "recall_serangan": 0.0,
                "f1_serangan": 0.0,
                "TP": 0,
                "FN": int(np.sum(y_true == 1)),
                "FP": 0,
                "TN": int(np.sum(y_true == 0)),
                "fit_seconds": 0.0,
                "predict_seconds": 0.0,
            })

        cdir = outdir / "confusion"
        cdir.mkdir(parents=True, exist_ok=True)
        plot_cm(cm, labels, f"{name}\naccuracy={accuracy:.4f}", cdir / f"{name}.png")

        if not rows[-1]["micro_eq_accuracy"] and task == "multi":
            print(f"!! micro F1 != accuracy untuk {name}")

    summary = rows + baseline_rows
    write_csv(outdir / "metrics_summary.csv", summary)
    write_csv(outdir / "metrics_per_class.csv", per_class_rows)

    print(f"\n{len(rows)} konfigurasi dievaluasi. Ringkasan:")
    header = f"{'config':<44}{'acc':>9}{'P(ser)':>9}{'R(ser)':>9}{'F1(ser)':>9}{'F1mac':>9}"
    print(header)
    print("-" * len(header))
    for r in sorted(rows, key=lambda r: -r["f1_serangan"]):
        print(f"{r['config']:<44}{r['accuracy']:>9.4f}{r['precision_serangan']:>9.4f}{r['recall_serangan']:>9.4f}{r['f1_serangan']:>9.4f}{r['macro_f1']:>9.4f}")
    print("\nBaseline semua Normal:")
    for r in baseline_rows:
        print(f"  {r['split']:<12}{r['task']:<8}accuracy={r['accuracy']:.4f} recall_serangan={r['recall_serangan']:.4f}")

    print(f"\nTabel: {outdir / 'metrics_summary.csv'}")
    print(f"Per kelas: {outdir / 'metrics_per_class.csv'}")
    print(f"Heatmap: {outdir / 'confusion'}")


if __name__ == "__main__":
    main()
