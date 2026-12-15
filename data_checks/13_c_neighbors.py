"""List the logistic regression search settings that could show how macro-F1 changes with C near the pick.

Reads only the saved cross-validation results of the D-009 search (no reviews). Prints the
settings that share the pick's features and class weight, and every setting whose C is within
a factor of 5 of the pick's, with what else differs (D-026 context).
Needs pandas and scikit-learn, so run it in the devcontainer. From the host, with the container
running (find its name with `docker ps`):

    docker exec -i CONTAINER python3 - /work/data/logistic_search_results.pkl < 13_c_neighbors.py

Output from the Dec 15, 2026 run: outputs/13_c_neighbors.txt
"""
import sys

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", None)
search_path = sys.argv[1]
PICK = 48  # the one-standard-error pick (notebook cell [27], D-016)


def join_title_and_text(reviews):
    # The saved search results refer to this function, so it has to exist to load them.
    return reviews["title"] + " " + reviews["text"]


def describe_features(features):
    # Same reading as notebook cell [27].
    layout = "joined" if isinstance(features, Pipeline) else "separate"
    vectorizer = features[-1] if layout == "joined" else features.transformers[0][1]
    if isinstance(vectorizer, TfidfVectorizer):
        representation = "tfidf_sublinear" if vectorizer.sublinear_tf else "tfidf"
    else:
        representation = "counts"
    return {"layout": layout, "representation": representation,
            "max_ngram": vectorizer.ngram_range[1], "min_df": vectorizer.min_df}


results = pd.read_pickle(search_path)
settings = pd.DataFrame(list(results["param_features"].map(describe_features)), index=results.index).assign(
    C=results["param_classifier__C"].astype(float),
    class_weight=results["param_classifier__class_weight"].fillna("none"),
    f1_macro=results["mean_test_f1_macro"],
)
feature_columns = ["layout", "representation", "max_ngram", "min_df"]
pick = settings.loc[PICK]
print(f"settings: {len(settings)} | pick #{PICK}: {pick[feature_columns + ['class_weight']].to_dict()}, "
      f"C {pick['C']:.4f}, CV macro-F1 {pick['f1_macro']:.4f}")

same_features = settings[(settings[feature_columns + ["class_weight"]] == pick[feature_columns + ["class_weight"]]).all(axis=1)]
print(f"\nsame features and class weight as the pick: {len(same_features)}")
print(same_features.sort_values("C").round(4))

near = settings[(settings["C"] > pick["C"] / 5) & (settings["C"] < pick["C"] * 5)].sort_values("C")
near = near.assign(differs_from_pick=[
    "the pick" if index == PICK
    else ", ".join(column for column in feature_columns + ["class_weight"] if row[column] != pick[column]) or "only C"
    for index, row in near.iterrows()
])
print(f"\nC within a factor of 5 of the pick's ({pick['C'] / 5:.4f} to {pick['C'] * 5:.4f}): {len(near)}")
print(near.round(4))
