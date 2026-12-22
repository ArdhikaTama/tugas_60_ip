#!/usr/bin/env python3
"""Cek mandiri: angka kunci di slide harus cocok dengan metrics_summary.csv."""

import csv
from pathlib import Path

from pptx import Presentation

CSV = Path("ml/output/metrics_summary.csv")
PPTX = Path("PRESENTASI_HASIL_ML.pptx")

with open(CSV, newline="", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))


def get(config):
    hits = [r for r in rows if r["config"] == config]
    assert len(hits) == 1, f"{config}: {len(hits)} baris"
    return hits[0]


# Angka yang diklaim di slide, dibandingkan langsung dengan CSV.
svm_c = get("svm_C_stratified_binary_C0.01_cwnone")
checks = [
    ("svm C accuracy", svm_c["accuracy"], "0.982562"),
    ("svm C precision", svm_c["precision_serangan"], "1.0"),
    ("svm C recall", svm_c["recall_serangan"], "0.641384"),
    ("svm C f1", svm_c["f1_serangan"], "0.781516"),
    ("svm C TP", svm_c["TP"], "3856"),
    ("svm C FN", svm_c["FN"], "2156"),
    ("svm C FP", svm_c["FP"], "0"),
    ("svm C TN", svm_c["TN"], "117626"),
    ("svm A f1", get("svm_A_stratified_binary_C0.01_cwnone")["f1_serangan"], "1.0"),
    ("svm B f1", get("svm_B_stratified_binary_C0.01_cwnone")["f1_serangan"], "0.999917"),
    ("knn C f1", get("knn_C_stratified_binary")["f1_serangan"], "0.806266"),
    ("knn C time f1", get("knn_C_time_binary")["f1_serangan"], "0.745205"),
]

for name, actual, expected in checks:
    assert str(actual) == expected, f"{name}: slide klaim {expected}, CSV {actual}"
    print(f"OK  {name:22} = {expected}")

# Baseline accuracy 0,9514 harus datang dari baris Baseline, bukan dari model.
base = [r for r in rows if r["model"].startswith("Baseline") and r["split"] == "stratified"
        and r["task"] == "binary"][0]
assert base["accuracy"] == "0.951374", base["accuracy"]
assert base["TP"] == "0" and base["recall_serangan"] == "0.0"
print(f"OK  baseline stratified    = {base['accuracy']}, TP={base['TP']}")

# SVM Perlu Ditinjau harus benar-benar 0 di skenario C.
pc = Path("ml/output/metrics_per_class.csv")
with open(pc, newline="", encoding="utf-8-sig") as f:
    per_class = list(csv.DictReader(f))
pdt = [r for r in per_class
       if r["config"] == "svm_C_stratified_multi_C0.01_cwnone" and r["kelas"] == "Perlu Ditinjau"]
assert len(pdt) == 1 and pdt[0]["f1"] == "0.0", pdt
print("OK  SVM C Perlu Ditinjau   = F1 0,000000")

# Slide harus mengandung konfigurasi terbaik yang diklaim.
prs = Presentation(str(PPTX))
chunks = []
for slide in prs.slides:
    for shape in slide.shapes:
        if shape.has_text_frame:
            chunks.append(shape.text_frame.text)
        if shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    chunks.append(cell.text)
text = "\n".join(chunks)
for needle in ("0,9826", "0,7815", "0,8063", "36.67.6.139", "1.244", "0,9514"):
    assert needle in text, f"slide tidak memuat {needle}"
    print(f"OK  slide memuat {needle}")

print(f"\n{len(prs.slides.__iter__.__self__._sldIdLst)} slide, semua klaim cocok dengan CSV.")
