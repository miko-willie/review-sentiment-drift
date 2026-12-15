# Data checks

Scripts I ran to explore the data and plan the experiments, with their saved outputs. The report cites these outputs. None of them scores a model on held-out data.

Data file: `data/Health_and_Personal_Care.jsonl.gz` (SHA-256 `e2aa4fb0231318feb64e75dab905463414f14b7b4f3c547881782c000e36612c`). Each script's header says how to run it.

| Script | What it does | Output |
| --- | --- | --- |
| `07_flip_feasibility.py` | Finds words and two-word phrases whose link to sentiment flips between years, compared with shuffled years. Standard library only. | `outputs/07_flip_feasibility.txt` |
| `08_fit_timing.py` | Times TF-IDF + logistic regression fits on reviews through 2015, to size the hyperparameter search (D-009). Prints no scores. | `outputs/08_fit_timing.txt` |
| `09_language_handcheck.py` | Runs the GlotLID language detector on cleaned reviews through 2015 and draws a blind sample of 100 flagged and 100 unflagged reviews (D-004, D-011). | `outputs/09_language_handcheck.txt` |
| `10_score_handcheck.py` | Scores my blind hand-check marks against the detector (D-012). | `outputs/10_score_handcheck.txt` (prints detector labels, no review text) |
| `11_distilbert_speed.py` | Times DistilBERT training and prediction on my GPU with made-up token IDs. Reads no review data. | `outputs/11_distilbert_speed.txt` |
| `12_cue_conflict_options.py` | Refits the logistic regression pick on the training split and compares ways to pick cue-conflict words: its strongest weights, review words shared with the product's title, and words common in the other class (D-027). Reads training reviews and product titles only, and prints no scores. | `outputs/12_cue_conflict_options.txt` |
| `13_c_neighbors.py` | Lists the logistic regression search settings that share the pick's features, and those with `C` within a factor of 5 of the pick's, with what else differs (D-026). Reads only the saved cross-validation results. | `outputs/13_c_neighbors.txt` |

Notes:

- `07` ran on Oct 14, 2026 and read labeled reviews through 2018, before I set the rule that exploration reads only through 2015. The report discloses this (D-006).
- The hand-check sheet and key (`09`'s CSV files) aren't included. They quote 200 reviews word for word, and the text outputs summarize them.
