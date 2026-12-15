"""Draw the D-004 hand-check sample: 100 reviews GlotLID flags as not English, 100 it doesn't.

Reads labeled reviews through 2015 only, cleans them the same way as the report
notebook (HTML, no-word drops, repeat posts), runs GlotLID v1 on title + text,
and writes two files into OUT_DIR:
  handcheck_sheet.csv  the 200 reviews in random order, with the detector's answer
                       hidden, so the check is blind. Fill in the is_english column.
  handcheck_key.csv    review_id -> group (flagged / not flagged), label, confidence.
Also prints the detector's label counts through 2015.

Needs pandas, fasttext-predict, and huggingface_hub, so run it in the devcontainer
(find the container's name with `docker ps`):

    docker exec -i CONTAINER python3 - /work/data/Health_and_Personal_Care.jsonl /work/data/handcheck < 09_language_handcheck.py
"""
import html
import os
import sys

import fasttext
import pandas as pd
from huggingface_hub import hf_hub_download

reviews_path, out_dir = sys.argv[1], sys.argv[2]

# GlotLID v1 at the last commit before v4 was added (Dec 10, 2026). The file's SHA-256
# is 8624f1d95916209e6f0973757f8ab704570bd7f589d9ec454d76187bb6035c41.
GLOTLID_REVISION = "85cd6716494360367b75f642b5bc78667605d0b4"
# D-004: any English variety counts. GlotLID confuses standard and Liberian English.
ENGLISH_LABELS = {"__label__eng", "__label__lir"}
SAMPLE_SEED = 345

KNOWN_HTML_TAG = r"</?(?:a|img|span|br|p|div|b|i|u|font)\b[^>]*>"


def count_letter_words(text):
    return sum(any(character.isalpha() for character in token) for token in text.split())


def clean_html(column):
    without_tags = column.str.replace(KNOWN_HTML_TAG, " ", regex=True)
    return without_tags.map(html.unescape).str.replace(KNOWN_HTML_TAG, " ", regex=True)


reviews = pd.read_json(reviews_path, lines=True, convert_dates=False)
reviews = reviews[reviews["rating"] != 3]
dates = pd.to_datetime(reviews["timestamp"], unit="ms", utc=True)
reviews = reviews[dates < pd.Timestamp("2016-01-01", tz="UTC")]
reviews = reviews.assign(review_id=reviews.index, title=clean_html(reviews["title"]), text=clean_html(reviews["text"]))

title_and_text = reviews["title"] + " " + reviews["text"]
reviews = reviews.assign(words=title_and_text.map(count_letter_words))
reviews = reviews[reviews["words"] > 0]
by_time = reviews.sort_values("timestamp", kind="stable")
repeat = by_time.duplicated(subset=["user_id", "text"], keep="first") & (by_time["text"].str.strip() != "")
reviews = reviews[~repeat.reindex(reviews.index)]
print("cleaned reviews through 2015:", len(reviews))

# D-004: reviews under 3 words skip the detector and are kept.
long_enough = reviews[reviews["words"] >= 3]
print("checked by the detector (3+ words):", len(long_enough))

model = fasttext.load_model(hf_hub_download("cis-lmu/glotlid", "model_v1.bin", revision=GLOTLID_REVISION))
# fastText predicts one line at a time, so newlines become spaces. fasttext-predict 0.9.2.4
# crashes when predict() gets a list, so each review goes in on its own.
detector_input = (long_enough["title"] + " " + long_enough["text"]).str.replace("\n", " ")
predictions = [model.predict(text, k=1) for text in detector_input]
detected = long_enough.assign(
    label=[labels[0] for labels, _ in predictions],
    confidence=[float(confidences[0]) for _, confidences in predictions],
)
detected = detected.assign(flagged=~detected["label"].isin(ENGLISH_LABELS))
print("flagged as not English:", int(detected["flagged"].sum()))
print("top labels among flagged:", detected.loc[detected["flagged"], "label"].value_counts().head(15).to_dict())

# Length bands, so short reviews (where detectors fail most) get their own share of the sample.
detected = detected.assign(length_band=pd.cut(detected["words"], [2, 5, 20, 100000], labels=["3-5", "6-20", "21+"]))


def sample_by_length(group, size):
    # Equal numbers per length band where possible; a band with too few reviews gives all it has.
    per_band = size // 3
    picked = [band.sample(min(per_band, len(band)), random_state=SAMPLE_SEED)
              for _, band in group.groupby("length_band", observed=True)]
    picked = pd.concat(picked)
    rest = group.drop(picked.index)
    top_up = rest.sample(min(size - len(picked), len(rest)), random_state=SAMPLE_SEED)
    return pd.concat([picked, top_up])


flagged_sample = sample_by_length(detected[detected["flagged"]], 100)
unflagged_sample = sample_by_length(detected[~detected["flagged"]], 100)
sample = pd.concat([flagged_sample, unflagged_sample]).sample(frac=1, random_state=SAMPLE_SEED)
sample = sample.assign(group=sample["flagged"].map({True: "flagged", False: "not flagged"}))
print("sample by group and length band:")
print(sample.groupby(["group", "length_band"], observed=True).size().unstack(fill_value=0))

os.makedirs(out_dir, exist_ok=True)
sheet = sample[["review_id", "words", "title", "text"]].assign(is_english="", notes="")
sheet.to_csv(os.path.join(out_dir, "handcheck_sheet.csv"), index=False)
sample[["review_id", "group", "length_band", "label", "confidence"]].to_csv(
    os.path.join(out_dir, "handcheck_key.csv"), index=False)
print("wrote", len(sheet), "rows to", out_dir)
