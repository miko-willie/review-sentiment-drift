# Data checks

Scripts I ran to explore the data and plan the experiments, with their saved outputs. The report cites these outputs. None of them scores a model on held-out data.

Data file: `data/Health_and_Personal_Care.jsonl.gz` (SHA-256 `e2aa4fb0231318feb64e75dab905463414f14b7b4f3c547881782c000e36612c`). Each script's header says how to run it.

| Script | What it does | Output |
| --- | --- | --- |
| `07_flip_feasibility.py` | Finds words and two-word phrases whose link to sentiment flips between years, compared with shuffled years. Standard library only. | `outputs/07_flip_feasibility.txt` |
| `08_fit_timing.py` | Times TF-IDF + logistic regression fits on reviews through 2015, to size the hyperparameter search (D-009). Prints no scores. | `outputs/08_fit_timing.txt` |
| `09_language_handcheck.py` | Runs the GlotLID language detector on cleaned reviews through 2015 and draws a blind sample of 100 flagged and 100 unflagged reviews (D-004, D-011). | `outputs/09_language_handcheck.txt` |
| `10_score_handcheck.py` | Scores my blind hand-check marks against the detector (D-012). | Not included (see the notes) |
| `11_distilbert_speed.py` | Times DistilBERT training and prediction on my GPU with made-up token IDs. Reads no review data. | `outputs/11_distilbert_speed.txt` |

Notes:

- `07` ran on Oct 14, 2026 and read labeled reviews through 2018, before I set the rule that exploration reads only through 2015. The report discloses this (D-006).
- The hand-check sheet and key (`09`'s CSV files) aren't included. They quote 200 reviews word for word, and the text outputs summarize them.
- `10`'s output isn't included for the same reason: it quotes the start of 20 reviews.
