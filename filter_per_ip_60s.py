import csv
import re
import sys
from pathlib import Path
from datetime import datetime


# ============================================================
# KONFIGURASI
# ============================================================

WINDOW_SECONDS = 60
YEAR = 2026

OUTPUT_TXT = Path("dataset_per_ip_60s.txt")
OUTPUT_CSV = Path("dataset_per_ip_60s.csv")


# ============================================================
# POLA LOG
# ============================================================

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


# ============================================================
# INPUT FILE
# ============================================================

if len(sys.argv) != 2:
    print()
    print("Penggunaan:")
    print("  python3 filter_per_ip_60s.py <file_log>")
    print()
    print("Contoh:")
    print("  python3 filter_per_ip_60s.py filtered_auth_clean.log")
    print()
    sys.exit(1)


INPUT_FILE = Path(sys.argv[1])


if not INPUT_FILE.is_file():
    print()
    print("ERROR:")
    print(f"File tidak ditemukan: {INPUT_FILE}")
    print()
    sys.exit(1)


# ============================================================
# PENYIMPANAN DATA
# ============================================================

# Struktur:
#
# ip_data = {
#     "1.2.3.4": [
#         event1,
#         event2,
#         ...
#     ]
# }

ip_data = {}

repeated_count = 0
failed_count = 0
accepted_count = 0
invalid_timestamp = 0
other_count = 0


# ============================================================
# MEMBACA LOG
# ============================================================

print("=" * 75)
print("FILTER PER IP - WINDOW 60 DETIK")
print("=" * 75)

print(f"Input : {INPUT_FILE}")
print()


with INPUT_FILE.open(
    "r",
    encoding="utf-8",
    errors="replace"
) as file:

    for line in file:

        # ----------------------------------------------------
        # Abaikan message repeated
        # ----------------------------------------------------

        if "message repeated" in line.lower():
            repeated_count += 1
            continue


        # ----------------------------------------------------
        # Ambil timestamp
        # ----------------------------------------------------

        timestamp_match = TIMESTAMP_RE.search(line)

        if not timestamp_match:
            invalid_timestamp += 1
            continue


        month_name, day, time_value = timestamp_match.groups()


        try:

            timestamp = datetime.strptime(
                f"{YEAR} {month_name} {day} {time_value}",
                "%Y %b %d %H:%M:%S"
            )

        except ValueError:

            invalid_timestamp += 1
            continue


        # ----------------------------------------------------
        # FAILED
        # ----------------------------------------------------

        failed_match = FAILED_RE.search(line)

        if failed_match:

            invalid_user, username, ip = failed_match.groups()

            status = "Gagal"

            failed_count += 1


        # ----------------------------------------------------
        # ACCEPTED
        # ----------------------------------------------------

        else:

            accepted_match = ACCEPTED_RE.search(line)

            if accepted_match:

                username, ip = accepted_match.groups()

                status = "Berhasil"

                accepted_count += 1

            else:

                other_count += 1
                continue


        # ----------------------------------------------------
        # Simpan berdasarkan IP
        # ----------------------------------------------------

        if ip not in ip_data:
            ip_data[ip] = []

        ip_data[ip].append({
            "timestamp": timestamp,
            "username": username,
            "status": status
        })


# ============================================================
# STATISTIK AWAL
# ============================================================

total_events = failed_count + accepted_count

print(f"Failed Password       : {failed_count:,}")
print(f"Accepted Password     : {accepted_count:,}")
print(f"Message repeated      : {repeated_count:,} (dilewati)")
print(f"Timestamp tidak valid : {invalid_timestamp:,}")
print(f"Baris lainnya         : {other_count:,}")
print(f"Total event           : {total_events:,}")
print()


# ============================================================
# GROUPING PER IP 60 DETIK
# ============================================================

results = []

total_groups = 0


print("Memproses window per IP...")


for ip, events in ip_data.items():

    # --------------------------------------------------------
    # Pastikan event berdasarkan waktu
    # --------------------------------------------------------

    events.sort(
        key=lambda event: event["timestamp"]
    )


    event_number = 1

    current_group = []

    window_start = None


    # --------------------------------------------------------
    # Proses event IP
    # --------------------------------------------------------

    for event in events:

        timestamp = event["timestamp"]


        # ====================================================
        # EVENT PERTAMA GROUP
        # ====================================================

        if not current_group:

            current_group = [event]

            window_start = timestamp

            continue


        # ====================================================
        # HITUNG JARAK DARI EVENT PERTAMA
        # ====================================================

        elapsed = (
            timestamp - window_start
        ).total_seconds()


        # ====================================================
        # MASIH DALAM WINDOW 60 DETIK
        # ====================================================

        if elapsed <= WINDOW_SECONDS:

            current_group.append(event)


        # ====================================================
        # SUDAH MELEBIHI 60 DETIK
        # ====================================================

        else:

            # Simpan group sebelumnya
            results.append(
                {
                    "Kelompok": ip,
                    "Event Ke": event_number,
                    "events": current_group
                }
            )

            total_groups += 1

            event_number += 1

            # Mulai group baru
            current_group = [event]

            window_start = timestamp


    # ========================================================
    # SIMPAN GROUP TERAKHIR
    # ========================================================

    if current_group:

        results.append(
            {
                "Kelompok": ip,
                "Event Ke": event_number,
                "events": current_group
            }
        )

        total_groups += 1


# ============================================================
# HITUNG DATASET FINAL
# ============================================================

dataset = []


for group in results:

    ip = group["Kelompok"]
    event_number = group["Event Ke"]
    events = group["events"]


    # --------------------------------------------------------
    # Total
    # --------------------------------------------------------

    total = len(events)


    # --------------------------------------------------------
    # Gagal
    # --------------------------------------------------------

    gagal = sum(
        1
        for event in events
        if event["status"] == "Gagal"
    )


    # --------------------------------------------------------
    # Berhasil
    # --------------------------------------------------------

    berhasil = sum(
        1
        for event in events
        if event["status"] == "Berhasil"
    )


    # --------------------------------------------------------
    # User Unik
    # --------------------------------------------------------

    unique_users = len(
        set(
            event["username"]
            for event in events
        )
    )


    # --------------------------------------------------------
    # Durasi
    # --------------------------------------------------------

    first_event = events[0]["timestamp"]
    last_event = events[-1]["timestamp"]

    duration = (
        last_event - first_event
    ).total_seconds()


    # --------------------------------------------------------
    # Untuk event yang timestamp-nya sama,
    # gunakan 1 detik agar tidak division by zero.
    #
    # Durasi tetap dilaporkan sebagai durasi sebenarnya.
    # --------------------------------------------------------

    rate_duration = max(duration, 1)


    # --------------------------------------------------------
    # Login Rate
    # --------------------------------------------------------

    login_rate = total / rate_duration


    # --------------------------------------------------------
    # Failed Rate
    # --------------------------------------------------------

    failed_rate = gagal / rate_duration


    dataset.append(
        {
            "Kelompok": ip,
            "Event Ke": event_number,
            "Total": total,
            "Gagal": gagal,
            "Berhasil": berhasil,
            "User Unik": unique_users,
            "Durasi (s)": round(duration, 2),
            "Login Rate (/s)": round(login_rate, 6),
            "Failed Rate": round(failed_rate, 6)
        }
    )


# ============================================================
# SORTING
# ============================================================

dataset.sort(
    key=lambda row: (
        row["Kelompok"],
        row["Event Ke"]
    )
)


# ============================================================
# OUTPUT CSV
# ============================================================

CSV_HEADERS = [
    "Kelompok",
    "Event Ke",
    "Total",
    "Gagal",
    "Berhasil",
    "User Unik",
    "Durasi (s)",
    "Login Rate (/s)",
    "Failed Rate"
]


with OUTPUT_CSV.open(
    "w",
    newline="",
    encoding="utf-8-sig"
) as output:

    writer = csv.DictWriter(
        output,
        fieldnames=CSV_HEADERS
    )

    writer.writeheader()

    for row in dataset:
        writer.writerow(row)


# ============================================================
# OUTPUT TXT
# ============================================================

with OUTPUT_TXT.open(
    "w",
    encoding="utf-8"
) as output:

    output.write(
        "DATASET PER IP - WINDOW 60 DETIK\n"
    )

    output.write(
        "=" * 125 + "\n"
    )

    output.write(
        f"{'Kelompok':<20}"
        f"{'Event Ke':>10}"
        f"{'Total':>10}"
        f"{'Gagal':>10}"
        f"{'Berhasil':>10}"
        f"{'User Unik':>12}"
        f"{'Durasi (s)':>15}"
        f"{'Login Rate (/s)':>18}"
        f"{'Failed Rate':>15}\n"
    )

    output.write(
        "-" * 125 + "\n"
    )


    for row in dataset:

        output.write(
            f"{row['Kelompok']:<20}"
            f"{row['Event Ke']:>10}"
            f"{row['Total']:>10}"
            f"{row['Gagal']:>10}"
            f"{row['Berhasil']:>10}"
            f"{row['User Unik']:>12}"
            f"{row['Durasi (s)']:>15.2f}"
            f"{row['Login Rate (/s)']:>18.6f}"
            f"{row['Failed Rate']:>15.6f}\n"
        )


# ============================================================
# RINGKASAN
# ============================================================

print("=" * 75)
print("SELESAI")
print("=" * 75)

print(f"Total event diproses : {total_events:,}")
print(f"Total IP             : {len(ip_data):,}")
print(f"Jumlah kelompok      : {total_groups:,}")

print()
print(f"TXT : {OUTPUT_TXT}")
print(f"CSV : {OUTPUT_CSV}")

print("=" * 75)