#!/usr/bin/env python3

import re
import csv
import argparse


PATTERNS = {
    "ACCEPTED_PASSWORD": re.compile(r"Accepted password", re.IGNORECASE),
    "FAILED_PASSWORD": re.compile(r"Failed password", re.IGNORECASE),
    "FAILED_INVALID_USER": re.compile(r"Failed invalid user", re.IGNORECASE),
}


def classify_line(line):
    if PATTERNS["ACCEPTED_PASSWORD"].search(line):
        return "ACCEPTED_PASSWORD"

    if PATTERNS["FAILED_INVALID_USER"].search(line):
        return "FAILED_INVALID_USER"

    if PATTERNS["FAILED_PASSWORD"].search(line):
        return "FAILED_PASSWORD"

    return None


def filter_auth_log(input_file):
    output_txt = "filtered_auth.log"
    output_csv = "filtered_auth.csv"

    counts = {
        "ACCEPTED_PASSWORD": 0,
        "FAILED_INVALID_USER": 0,
        "FAILED_PASSWORD": 0
    }

    with open(input_file, "r", encoding="utf-8", errors="replace") as infile, \
         open(output_txt, "w", encoding="utf-8") as txtfile, \
         open(output_csv, "w", newline="", encoding="utf-8") as csvfile:

        writer = csv.writer(csvfile)
        writer.writerow(["category", "log"])

        for line in infile:
            line = line.rstrip("\n")

            category = classify_line(line)

            if category:
                counts[category] += 1

                # Gabungkan semua event ke satu TXT
                txtfile.write(line + "\n")

                # Gabungkan semua event ke satu CSV
                writer.writerow([category, line])

    print("\n=== HASIL FILTER AUTH.LOG ===")
    print(f"Accepted password : {counts['ACCEPTED_PASSWORD']}")
    print(f"Failed invalid    : {counts['FAILED_INVALID_USER']}")
    print(f"Failed password   : {counts['FAILED_PASSWORD']}")
    print(f"Total              : {sum(counts.values())}")

    print("\nOutput:")
    print(f"  TXT : {output_txt}")
    print(f"  CSV : {output_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Filter Accepted password, Failed invalid user, dan Failed password"
    )

    parser.add_argument(
        "input",
        help="Path ke Auth.log"
    )

    args = parser.parse_args()

    filter_auth_log(args.input)