"""Time TF-IDF + logistic regression fits, to size the D-009 search.

Reads only labeled reviews through 2015 (no peeking at later years) and prints
fit times, vocabulary sizes, and iteration counts. It prints no scores.
Needs pandas and scikit-learn, so run it in the devcontainer. From the host,
with the container running (find its name with `docker ps`):

    docker exec -i CONTAINER python3 - /work/data/Health_and_Personal_Care.jsonl < 08_fit_timing.py

Output from the Dec 14, 2026 run: outputs/08_fit_timing.txt
"""
import resource
import sys
import time

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

reviews_path = sys.argv[1]

reviews = pd.read_json(reviews_path, lines=True, convert_dates=False)
reviews = reviews[reviews["rating"] != 3]
dates = pd.to_datetime(reviews["timestamp"], unit="ms", utc=True)
reviews = reviews[dates < pd.Timestamp("2016-01-01", tz="UTC")]
text = (reviews["title"] + " " + reviews["text"]).tolist()
label = (reviews["rating"] >= 4).astype(int).to_numpy()
print("through-2015 labeled reviews:", len(text), flush=True)

# Two sizes, to see how time grows with the number of reviews.
for n in (20000, len(text)):
    for ngram, min_df in [((1, 1), 1), ((1, 3), 1), ((1, 5), 1), ((1, 5), 5)]:
        start = time.perf_counter()
        X = TfidfVectorizer(ngram_range=ngram, min_df=min_df).fit_transform(text[:n])
        vectorize_seconds = time.perf_counter() - start
        # The ends of the C range. Weak regularization (large C) can need more iterations.
        for C in (1.0, 1e4):
            start = time.perf_counter()
            model = LogisticRegression(C=C, max_iter=5000).fit(X, label[:n])
            fit_seconds = time.perf_counter() - start
            print(f"n={n:>6} ngram={ngram} min_df={min_df} features={X.shape[1]:>9,} "
                  f"vectorize={vectorize_seconds:6.1f}s  C={C:<7g} fit={fit_seconds:6.1f}s "
                  f"iters={model.n_iter_[0]}", flush=True)

# ru_maxrss is in kilobytes on Linux.
print("peak memory GB:", round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1))
