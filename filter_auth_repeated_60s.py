
import csv
import re
from pathlib import Path
from datetime import datetime, timedelta

# ==========================================
# KONFIGURASI
# ==========================================

INPUT_FILE = Path("filtered_auth_clean.log")

OUTPUT_DIR = Path("hasil_auth_per_ip_60_detik")

YEAR = 2026
WINDOW_SECONDS = 60

# Folder output
ATTACK_DIR = OUTPUT_DIR / "Label_Serangan"
NORMAL_DIR = OUTPUT_DIR / "Label_Normal"
REVIEW_DIR = OUTPUT_DIR / "Label_Perlu_Ditinjau"

# Buat folder otomatis
for folder in [OUTPUT_DIR, ATTACK_DIR, NORMAL_DIR, REVIEW_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# ==========================================
# POLA LOG
# ==========================================

TIMESTAMP_RE = re.compile(
    r"^([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{2}:\d{2}:\d{2})"
)

FAILED_RE = re.compile(
    r"Failed password for (?:(invalid user)\s+)?(\S+)\s+from\s+(\S+)",
    re.IGNORECASE
)

ACCEPTED_RE = re.compile(
    r"Accepted password for (\S+)\s+from\s+(\S+)",
    re.IGNORECASE
)

# ==========================================
# PENYIMPANAN DATA
# ==========================================

groups = {}

repeated_count = 0
failed_count = 0
accepted_count = 0
invalid_timestamp = 0
other_count = 0

current_year = YEAR
previous_month = None

# ==========================================
# VALIDASI INPUT
# ==========================================

if not INPUT_FILE.is_file():
    raise FileNotFoundError(
        f"File tidak ditemukan: {INPUT_FILE}"
    )

# ==========================================
# MEMBACA DAN MEMPROSES LOG
# ==========================================

with INPUT_FILE.open(
    "r",
    encoding="utf-8",
    errors="replace"
) as file:

    for line in file:

        # Abaikan message repeated
        if "message repeated" in line.lower():
            repeated_count += 1
            continue

        # Ambil timestamp
        timestamp_match = TIMESTAMP_RE.search(line)

        if not timestamp_match:
            invalid_timestamp += 1
            continue

        month_name, day, time_value = timestamp_match.groups()

        try:
            month_number = datetime.strptime(
                month_name, "%b"
            ).month

            # Pergantian tahun
            if (
                previous_month == 12
                and month_number == 1
            ):
                current_year += 1

            previous_month = month_number

            timestamp = datetime.strptime(
                f"{current_year} {month_name} {day} {time_value}",
                "%Y %b %d %H:%M:%S"
            )

        except ValueError:
            invalid_timestamp += 1
            continue

        # Identifikasi Failed / Accepted
        failed_match = FAILED_RE.search(line)
        accepted_match = ACCEPTED_RE.search(line)

        if failed_match:

            invalid_user, username, ip = failed_match.groups()

            status = "Failed"
            failed_count += 1
            is_invalid = invalid_user is not None

        elif accepted_match:

            username, ip = accepted_match.groups()

            status = "Accepted"
            accepted_count += 1
            is_invalid = False

        else:
            other_count += 1
            continue

        # ======================================
        # GROUPING PER IP DAN MENIT KALENDER
        # ======================================

        window_start = timestamp.replace(
            second=0,
            microsecond=0
        )

        window_key = (ip, window_start)

        if window_key not in groups:

            groups[window_key] = {
                "total": 0,
                "failed": 0,
                "accepted": 0,
                "usernames": set(),
                "invalid_user": 0,
                "current_consecutive": 0,
                "max_consecutive": 0
            }

        data = groups[window_key]

        data["total"] += 1
        data["usernames"].add(username)

        if status == "Failed":

            data["failed"] += 1

            if is_invalid:
                data["invalid_user"] += 1

            data["current_consecutive"] += 1

            data["max_consecutive"] = max(
                data["max_consecutive"],
                data["current_consecutive"]
            )

        else:

            data["accepted"] += 1

            # Berhasil memutus rangkaian gagal
            data["current_consecutive"] = 0

# ==========================================
# HEADER DATASET
# ==========================================

HEADERS = [
    "IP Address",
    "Interval Mulai",
    "Interval Selesai",
    "Total Login",
    "Jumlah Gagal",
    "Jumlah Berhasil",
    "Unique Username",
    "Invalid User Count",
    "Durasi Window (detik)",
    "Login Rate (/s)",
    "Failed Ratio",
    "Max Consecutive Failed",
    "Label"
]

# ==========================================
# PEMROSESAN DAN PEMBERIAN LABEL
# ==========================================

dataset = []

attack_data = []
normal_data = []
review_data = []

sorted_groups = sorted(
    groups.items(),
    key=lambda item: (
        item[0][0],
        item[0][1]
    )
)

for (ip, window_start), data in sorted_groups:

    window_end = window_start + timedelta(
        seconds=WINDOW_SECONDS
    )

    total = data["total"]
    failed = data["failed"]
    accepted = data["accepted"]

    login_rate = total / WINDOW_SECONDS

    failed_ratio = (
        failed / total
        if total else 0
    )

    # ======================================
    # LABEL
    # ======================================

    if accepted == 0 and failed >= 5:

        label = "Serangan"

    elif failed < 3:

        label = "Normal"

    else:

        label = "Perlu Ditinjau"

    # ======================================
    # DATASET ROW
    # ======================================

    row = {
        "IP Address": ip,
        "Interval Mulai": window_start.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "Interval Selesai": window_end.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "Total Login": total,
        "Jumlah Gagal": failed,
        "Jumlah Berhasil": accepted,
        "Unique Username": len(data["usernames"]),
        "Invalid User Count": data["invalid_user"],
        "Durasi Window (detik)": WINDOW_SECONDS,
        "Login Rate (/s)": round(login_rate, 6),
        "Failed Ratio": round(failed_ratio, 4),
        "Max Consecutive Failed": data["max_consecutive"],
        "Label": label
    }

    dataset.append(row)

    # Pisahkan berdasarkan label
    if label == "Serangan":
        attack_data.append(row)

    elif label == "Normal":
        normal_data.append(row)

    else:
        review_data.append(row)

# ==========================================
# FUNGSI SIMPAN CSV
# ==========================================

def save_csv(filename, rows):

    with filename.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as output:

        writer = csv.DictWriter(
            output,
            fieldnames=HEADERS
        )

        writer.writeheader()
        writer.writerows(rows)

# ==========================================
# FUNGSI SIMPAN TXT
# ==========================================

def save_txt(filename, rows, title):

    with filename.open(
        "w",
        encoding="utf-8"
    ) as output:

        output.write(title + "\n")
        output.write("=" * 155 + "\n\n")

        output.write(
            f"{'IP Address':<20}"
            f"{'Total':>9}"
            f"{'Gagal':>9}"
            f"{'Berhasil':>10}"
            f"{'User Unik':>12}"
            f"{'Durasi':>10}"
            f"{'Login Rate':>14}"
            f"{'Failed Rate':>14}"
            f"{'Max Consecutive':>18}"
            f"{'Label':>18}\n"
        )

        output.write("-" * 155 + "\n")

        for row in rows:

            output.write(
                f"{row['IP Address']:<20}"
                f"{row['Total Login']:>9}"
                f"{row['Jumlah Gagal']:>9}"
                f"{row['Jumlah Berhasil']:>10}"
                f"{row['Unique Username']:>12}"
                f"{row['Durasi Window (detik)']:>10}"
                f"{row['Login Rate (/s)']:>14.6f}"
                f"{row['Failed Ratio']:>14.4f}"
                f"{row['Max Consecutive Failed']:>18}"
                f"{row['Label']:>18}\n"
            )

        output.write("\n")
        output.write(f"Total kelompok: {len(rows):,}\n")

# ==========================================
# SIMPAN DATASET UTAMA
# ==========================================

save_csv(
    OUTPUT_DIR / "Auth_Per_IP_60_Detik.csv",
    dataset
)

# ==========================================
# SIMPAN LABEL SERANGAN
# ==========================================

save_csv(
    ATTACK_DIR / "Label_Serangan.csv",
    attack_data
)

save_txt(
    ATTACK_DIR / "Label_Serangan.txt",
    attack_data,
    "DATASET LABEL SERANGAN"
)

# ==========================================
# SIMPAN LABEL NORMAL
# ==========================================

save_csv(
    NORMAL_DIR / "Label_Normal.csv",
    normal_data
)

save_txt(
    NORMAL_DIR / "Label_Normal.txt",
    normal_data,
    "DATASET LABEL NORMAL"
)

# ==========================================
# SIMPAN LABEL PERLU DITINJAU
# ==========================================

save_csv(
    REVIEW_DIR / "Label_Perlu_Ditinjau.csv",
    review_data
)

save_txt(
    REVIEW_DIR / "Label_Perlu_Ditinjau.txt",
    review_data,
    "DATASET LABEL PERLU DITINJAU"
)

# ==========================================
# RINGKASAN
# ==========================================

print()
print("=" * 65)
print("          HASIL PEMROSESAN AUTH LOG")
print("=" * 65)

print(f"Input                 : {INPUT_FILE}")
print(f"Failed Password       : {failed_count:,}")
print(f"Accepted Password     : {accepted_count:,}")
print(f"Message repeated      : {repeated_count:,}")
print(f"Timestamp tidak valid : {invalid_timestamp:,}")
print(f"Baris lainnya         : {other_count:,}")

print("-" * 65)

print(f"Total event diproses  : {failed_count + accepted_count:,}")
print(f"Total IP              : {len(set(ip for ip, _ in groups)):,}")
print(f"Jumlah kelompok       : {len(dataset):,}")

print("-" * 65)

print(f"Label Serangan        : {len(attack_data):,}")
print(f"Label Normal          : {len(normal_data):,}")
print(f"Perlu Ditinjau        : {len(review_data):,}")

print("-" * 65)

print("OUTPUT:")
print(f"Dataset utama : {OUTPUT_DIR}")
print(f"Serangan      : {ATTACK_DIR}")
print(f"Normal        : {NORMAL_DIR}")
print(f"Ditinjau      : {REVIEW_DIR}")

print("=" * 65)
print("PEMROSESAN SELESAI")
print("=" * 65)
