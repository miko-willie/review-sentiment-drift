"""Score my D-004 hand-check against the detector's answers.

Reads the sheet I filled in (is_english: y / n / m / ?) and the key that 09 wrote,
then prints my marks by group and length band, the detector's confidence for the
English and non-English flags, and the detector's label for every review I didn't
mark as English. It prints no review text, so the output can go in the repo.
Standard library only:

    python3 -I 10_score_handcheck.py outputs/handcheck/handcheck_sheet.csv outputs/handcheck/handcheck_key.csv
"""
import csv
import sys
from collections import Counter
from statistics import median

sheet_path, key_path = sys.argv[1], sys.argv[2]

# utf-8-sig: LibreOffice may add a byte-order mark when it saves the sheet.
with open(sheet_path, encoding="utf-8-sig") as sheet_file:
    sheet = {row["review_id"]: row for row in csv.DictReader(sheet_file)}
with open(key_path, encoding="utf-8") as key_file:
    key = {row["review_id"]: row for row in csv.DictReader(key_file)}
print("rows in sheet:", len(sheet), "| rows in key:", len(key), "| same reviews:", set(sheet) == set(key))


def my_mark(review_id):
    return sheet[review_id]["is_english"].strip().lower()


print("\nmy marks by group and length band:")
counts = Counter((row["group"], row["length_band"], my_mark(review_id)) for review_id, row in key.items())
for group in ["flagged", "not flagged"]:
    for band in ["3-5", "6-20", "21+"]:
        marks = {mark: counts[(group, band, mark)] for mark in ["y", "n", "m", "?"]}
        print(f"  {group:<11} {band:<5} {marks}  total {sum(marks.values())}")

print("\ndetector confidence on the flagged reviews:")
flagged = [(review_id, row) for review_id, row in key.items() if row["group"] == "flagged"]
for mark, name in [("y", "English"), ("n", "not English")]:
    confidences = [float(row["confidence"]) for review_id, row in flagged if my_mark(review_id) == mark]
    at_least_095 = sum(confidence >= 0.95 for confidence in confidences)
    print(f"  {name:<11} n={len(confidences):<3} median {median(confidences):.3f}  at 0.95 or above: {at_least_095}")

print("\nflagged reviews I marked English, by detector label:")
english_labels = Counter(row["label"] for review_id, row in flagged if my_mark(review_id) == "y")
print(" ", dict(english_labels.most_common(10)))

print("\nreviews I didn't mark as English (detector label, no review text):")
for review_id, row in key.items():
    if my_mark(review_id) != "y":
        print(f"  {row['group']:<11} {row['length_band']:<5} {row['label']:<14} {float(row['confidence']):.2f} "
              f"mark={my_mark(review_id)} notes={sheet[review_id]['notes']!r}")
