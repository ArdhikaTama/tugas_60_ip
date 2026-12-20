#!/usr/bin/env python3
"""Tahap 0: audit dataset, split, dan scaling.

Output:
  ml/output/data/<skenario>_<split>_<task>.npz
  ml/output/audit.json
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

LABEL_COL = "Label"
TIME_COL = "Interval Mulai"
IP_COL = "IP Address"

CLASSES3 = ["Normal", "Serangan", "Perlu Ditinjau"]
LABEL_TO_INT = {"Normal": 0, "Serangan": 1, "Perlu Ditinjau": 2}

# Skenario A: ikut contoh dosen. Skenario B: buang fitur yang trivial menurunkan label.
# Skenario C: hanya fitur yang tidak menyusun aturan label (tanpa gagal, berhasil, total,
# login rate, max consecutive failed, failed ratio) supaya skor bebas kebocoran label.
SCENARIOS = {
    "A": ["Jumlah Gagal", "Jumlah Berhasil"],
    "B": [
        "Unique Username",
        "Durasi Window (detik)",
        "Login Rate (/s)",
        "Invalid User Count",
        "Max Consecutive Failed",
    ],
    "C": ["Unique Username", "Invalid User Count"],
}

SPLIT_RATIO = (0.64, 0.16, 0.20)


def read_csv_checked(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        head = f.readline()
    if head.startswith("version https://git-lfs"):
        raise SystemExit(
            f"{path} masih pointer Git LFS. Jalankan: git lfs pull"
        )
    return pd.read_csv(path, encoding="utf-8-sig")


def audit(df):
    info = {
        "file_rows": int(len(df)),
        "columns": list(df.columns),
        "dtypes": {c: str(t) for c, t in df.dtypes.items()},
        "missing_values": {c: int(v) for c, v in df.isna().sum().items() if v > 0},
        "label_distribution": {k: int(v) for k, v in df[LABEL_COL].value_counts().items()},
        "unique_ip": int(df[IP_COL].nunique()),
        "duplicate_ip_interval": int(df.duplicated(subset=[IP_COL, TIME_COL]).sum()),
    }

    ts = pd.to_datetime(df[TIME_COL])
    ip = df[IP_COL].to_numpy()
    info["time_range"] = [str(ts.min()), str(ts.max())]
    info["sorted_by_ip"] = bool(pd.Series(ip).is_monotonic_increasing)
    info["sorted_by_time"] = bool(ts.is_monotonic_increasing)

    # Berapa kali timestamp mundur di dalam blok IP yang sama?
    # Kalau 0, berarti urutan baris = per IP lalu per waktu.
    diffs = ts.diff().dt.total_seconds().to_numpy()
    same_ip = ip[1:] == ip[:-1]
    info["time_backwards_within_ip"] = int(np.sum(same_ip & (diffs[1:] < 0)))
    return info


def split_indices(df, scheme, y3, seed=42):
    n = len(df)
    idx = np.arange(n)
    a = int(n * SPLIT_RATIO[0])
    b = int(n * SPLIT_RATIO[1])

    if scheme == "sequential":
        return idx[:a], idx[a : a + b], idx[a + b :]

    if scheme == "stratified":
        train, rest = train_test_split(
            idx, test_size=1 - SPLIT_RATIO[0], stratify=y3, random_state=seed
        )
        val, test = train_test_split(
            rest,
            test_size=SPLIT_RATIO[2] / (SPLIT_RATIO[1] + SPLIT_RATIO[2]),
            stratify=y3[rest],
            random_state=seed,
        )
        return train, val, test

    if scheme == "time":
        order = np.argsort(pd.to_datetime(df[TIME_COL]).to_numpy(), kind="stable")
        return order[:a], order[a : a + b], order[a + b :]

    raise SystemExit(f"skema split tidak dikenal: {scheme}")


def describe_split(name, df, tr, va, te):
    out = {}
    for part_name, part in (("train", tr), ("validation", va), ("test", te)):
        dist = df[LABEL_COL].iloc[part].value_counts().to_dict()
        out[f"{name}_{part_name}"] = {k: int(v) for k, v in dist.items()}
    return out


def build_matrix(df, features):
    return df[features].to_numpy(dtype=np.float64)


def save_split(outdir, scen, scheme, task, X, y, tr, va, te, features):
    scaler = StandardScaler().fit(X[tr])

    def pack(rows):
        return X[rows].astype(np.float32), y[rows].astype(np.int8)

    Xtr, ytr = pack(tr)
    Xva, yva = pack(va)
    Xte, yte = pack(te)

    path = outdir / f"{scen}_{scheme}_{task}.npz"
    np.savez(
        path,
        X_train=scaler.transform(Xtr).astype(np.float32),
        y_train=ytr,
        X_val=scaler.transform(Xva).astype(np.float32),
        y_val=yva,
        X_test=scaler.transform(Xte).astype(np.float32),
        y_test=yte,
        scaler_mean=scaler.mean_,
        scaler_scale=scaler.scale_,
        features=np.array(features),
    )
    return path, {
        "file": path.name,
        "scenario": scen,
        "split": scheme,
        "task": task,
        "features": features,
        "train_rows": int(len(tr)),
        "val_rows": int(len(va)),
        "test_rows": int(len(te)),
        "y_train_dist": {str(k): int(v) for k, v in zip(*np.unique(ytr, return_counts=True))},
        "y_val_dist": {str(k): int(v) for k, v in zip(*np.unique(yva, return_counts=True))},
        "y_test_dist": {str(k): int(v) for k, v in zip(*np.unique(yte, return_counts=True))},
    }


def main():
    ap = argparse.ArgumentParser(description="Audit + split + scaling dataset login SSH")
    ap.add_argument("--input", required=True, help="Path Auth_Per_IP_60_Detik.csv")
    ap.add_argument("--outdir", required=True, help="Folder output (mis. ml/output)")
    ap.add_argument(
        "--splits",
        nargs="+",
        default=["sequential"],
        choices=["sequential", "stratified", "time"],
    )
    ap.add_argument(
        "--scenarios",
        nargs="+",
        default=list(SCENARIOS),
        choices=list(SCENARIOS),
        help="Skenario fitur yang dibuat",
    )
    args = ap.parse_args()

    t0 = time.time()
    outdir = Path(args.outdir)
    data_dir = outdir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    df = read_csv_checked(Path(args.input))
    print(f"Dimuat: {len(df):,} baris, {len(df.columns)} kolom ({time.time() - t0:.1f}s)")

    report = {"audit": audit(df), "splits": {}, "matrices": [], "dropped": {}}

    print("\n=== AUDIT ===")
    for k, v in report["audit"].items():
        print(f"  {k}: {v}")

    y3 = df[LABEL_COL].map(LABEL_TO_INT).to_numpy(dtype=np.float64)
    if np.isnan(y3).any():
        unknown = sorted(set(df[LABEL_COL].unique()) - set(LABEL_TO_INT))
        raise SystemExit(f"label tidak dikenal: {unknown}")
    y3 = y3.astype(np.int8)
    report["dropped"]["perlu_ditinjau_rows"] = int(np.sum(y3 == 2))
    print(f"\nBaris 'Perlu_Ditinjau' dibuang di task biner: {report['dropped']['perlu_ditinjau_rows']:,}")

    for scheme in args.splits:
        tr, va, te = split_indices(df, scheme, y3)
        report["splits"].update(describe_split(scheme, df, tr, va, te))

        for scen in args.scenarios:
            features = SCENARIOS[scen]
            X = build_matrix(df, features)
            # task biner: hanya Normal (0) dan Serangan (1)
            keep = y3 != 2
            y2 = (y3 == 1).astype(np.int8)
            rank = np.full(len(df), -1, dtype=int)  # posisi baris baru setelah Perlu_Ditinjau dibuang
            rank[keep] = np.arange(int(keep.sum()))

            def to_kept(idx):
                """Indeks penuh -> posisi di matriks biner, baris Perlu_Ditinjau dibuang."""
                pos = rank[idx]
                return pos[pos >= 0]

            tr_k, va_k, te_k = to_kept(tr), to_kept(va), to_kept(te)
            path, meta = save_split(
                data_dir, scen, scheme, "binary",
                X[keep], y2[keep],
                tr_k, va_k, te_k,
                features,
            )
            meta["rows_perlu_ditinjau_dibuang"] = {
                "train": int(len(tr) - len(tr_k)),
                "validation": int(len(va) - len(va_k)),
                "test": int(len(te) - len(te_k)),
            }
            report["matrices"].append(meta)
            print(f"[{scen}/{scheme}/binary] {path.name} -> {meta['train_rows']:,}/{meta['val_rows']:,}/{meta['test_rows']:,}")

            path, meta = save_split(
                data_dir, scen, scheme, "multi", X, y3, tr, va, te, features
            )
            report["matrices"].append(meta)
            print(f"[{scen}/{scheme}/multi ] {path.name} -> {meta['train_rows']:,}/{meta['val_rows']:,}/{meta['test_rows']:,}")

        # Peringatan kalau ada split yang hampir tanpa kelas Serangan
        for part_name in ("train", "validation", "test"):
            n_serangan = report["splits"][f"{scheme}_{part_name}"].get("Serangan", 0)
            if n_serangan < 100:
                report.setdefault("warnings", []).append(
                    f"split {scheme}/{part_name} hanya punya {n_serangan} baris Serangan"
                )
                print(f"!! PERINGATAN: split {scheme}/{part_name} hanya punya {n_serangan} Serangan")

    with open(outdir / "audit.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\nSelesai dalam {time.time() - t0:.1f}s. Audit: {outdir / 'audit.json'}")


if __name__ == "__main__":
    main()
