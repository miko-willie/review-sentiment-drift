"""Compare ways to pick cue words for the cue-conflict check (D-027), on training reviews only.

Refits the logistic regression pick on the training split, as notebook cell [35] does, then prints:
1. its strongest unigram weights in the text vectorizer (the plan's original word list),
2. how many training reviews share a word with their product's title that the model weights
   against the review's label, at weight cutoffs 1, 2, and 3 (the rule D-027 uses, with 2),
3. words common in one class that the model weights toward the other (a ruled-out option).
It reads no validation or test reviews and prints no scores.
Needs pandas and scikit-learn, so run it in the devcontainer. From the host, with the container
running (find its name with `docker ps`):

    docker exec -i CONTAINER python3 - /work/data/split_reviews.parquet \
        /work/data/logistic_search_results.pkl /work/data/meta_Health_and_Personal_Care.jsonl.gz \
        < 12_cue_conflict_options.py

Output from the Dec 15, 2026 run: outputs/12_cue_conflict_options.txt
"""
import gzip
import json
import sys
from collections import Counter

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

split_path, search_path, metadata_path = sys.argv[1:4]
PICK = 48  # the one-standard-error pick (notebook cell [27], D-016)
MAX_ITER = 1000


def join_title_and_text(reviews):
    # The saved search results refer to this function, so it has to exist to load them.
    return reviews["title"] + " " + reviews["text"]


reviews = pd.read_parquet(split_path)
train = reviews[reviews["split"] == "train"].reset_index(drop=True)
labels = train["label"].to_numpy()
pick = pd.read_pickle(search_path).loc[PICK, "params"]
model = Pipeline([
    ("features", clone(pick["features"])),
    ("classifier", LogisticRegression(
        C=pick["classifier__C"], class_weight=pick["classifier__class_weight"], max_iter=MAX_ITER
    )),
])
model.fit(train[["title", "text"]], train["label"])
title_vectorizer = model[0].named_transformers_["title"]
text_vectorizer = model[0].named_transformers_["text"]
print(f"training reviews: {len(train):,} | vocabulary: title {len(title_vectorizer.vocabulary_):,}, "
      f"text {len(text_vectorizer.vocabulary_):,} | iterations: {model[-1].n_iter_[0]} (cell [35]: 77)")

# The text vectorizer's weights come after the title's in the coefficient vector.
all_text_weights = pd.Series(
    model[-1].coef_[0][len(title_vectorizer.vocabulary_):], index=text_vectorizer.get_feature_names_out()
)
weights = all_text_weights[[" " not in term for term in all_text_weights.index]].sort_values()
analyzer = text_vectorizer.build_analyzer()


def unigrams(text):
    return {token for token in analyzer(text) if " " not in token}


print("\n1. Strongest unigram weights in the text vectorizer")
print("most negative:", ", ".join(f"{word} {weight:.2f}" for word, weight in weights.head(30).items()))
print("most positive:", ", ".join(f"{word} {weight:.2f}" for word, weight in weights.tail(30)[::-1].items()))
print(f"'pain' (section 1's example): weight {weights['pain']:.2f}, "
      f"rank {weights.index.get_loc('pain') + 1:,} of {len(weights):,} from most negative")

product_titles = {}
with gzip.open(metadata_path, "rt") as metadata:
    for line in metadata:
        product = json.loads(line)
        product_titles[product["parent_asin"]] = product.get("title") or ""
text_words = train["text"].map(unigrams)
title_words = train["parent_asin"].map(lambda asin: unigrams(product_titles.get(asin, "")) - ENGLISH_STOP_WORDS)
shared_words = [review & title for review, title in zip(text_words, title_words)]

print("\n2. Review words also in the product's title, weighted against the review's label")
print(f"training products with a metadata title: "
      f"{train['parent_asin'].map(lambda asin: bool(product_titles.get(asin))).groupby(train['parent_asin']).first().sum():,}"
      f" of {train['parent_asin'].nunique():,}")
print(f"training reviews sharing at least one title word: {np.mean([len(words) > 0 for words in shared_words]):.4f}")
for cutoff in (1, 2, 3):
    conflict_words = Counter()
    in_conflict = np.zeros(len(train), dtype=bool)
    for row, (words, label) in enumerate(zip(shared_words, labels)):
        against = [word for word in words if word in weights.index
                   and (weights[word] <= -cutoff if label == 1 else weights[word] >= cutoff)]
        if against:
            in_conflict[row] = True
            conflict_words.update(against)
    print(f"weight at least {cutoff}: conflict reviews {in_conflict.sum():,} ({in_conflict.mean():.4f}) | "
          f"positive {(in_conflict & (labels == 1)).sum():,} | negative {(in_conflict & (labels == 0)).sum():,}")
    print("  most frequent conflict words (weight, reviews):",
          ", ".join(f"{word} ({weights[word]:.2f}, {count:,})" for word, count in conflict_words.most_common(25)))

print("\n3. Words common in one class, weighted at least 1 toward the other (stop words removed)")
for label, sign, description in [(1, -1, "in positive reviews, negative weight"),
                                 (0, 1, "in negative reviews, positive weight")]:
    class_words = text_words[labels == label]
    share = pd.Series(Counter(word for words in class_words for word in words)) / len(class_words)
    share = share[[word for word in share.index if word in weights.index and word not in ENGLISH_STOP_WORDS]]
    toward_other = (np.sign(weights[share.index]) == sign) & (weights[share.index].abs() >= 1)
    print(description, "(share of those reviews, weight):")
    print("  " + ", ".join(f"{word} {s:.3f} ({weights[word]:.2f})"
                           for word, s in share[toward_other].sort_values(ascending=False).head(30).items()))
