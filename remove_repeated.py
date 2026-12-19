#!/usr/bin/env python3

import re
import argparse


# Mendeteksi berbagai format:
# "message repeated 5 times"
# "message repeated 12 times"
# "message repeated 1 time"
REPEATED_PATTERN = re.compile(
    r"message repeated \d+ times?",
    re.IGNORECASE
)


def remove_repeated(input_file, output_file):
    total_lines = 0
    removed_lines = 0
    kept_lines = 0

    with open(input_file, "r", encoding="utf-8", errors="replace") as infile, \
         open(output_file, "w", encoding="utf-8") as outfile:

        for line in infile:
            total_lines += 1

            if REPEATED_PATTERN.search(line):
                removed_lines += 1
                continue

            outfile.write(line)
            kept_lines += 1

    print("=" * 55)
    print("REMOVE MESSAGE REPEATED SELESAI")
    print("=" * 55)
    print(f"Total baris     : {total_lines}")
    print(f"Dihapus         : {removed_lines}")
    print(f"Disimpan        : {kept_lines}")
    print()
    print(f"Output          : {output_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Menghapus baris 'message repeated X times' dari filtered auth log"
    )

    parser.add_argument(
        "input",
        help="File filtered auth log"
    )

    parser.add_argument(
        "-o",
        "--output",
        default="filtered_auth_clean.log",
        help="Nama file output"
    )

    args = parser.parse_args()

    remove_repeated(args.input, args.output)