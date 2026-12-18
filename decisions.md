# Decisions

Non-code decisions for the project: what I chose, why, and what I ruled out.

## How this file works

- **One entry per decision.** Each has a date, a status, the context, the decision, the options I ruled out, and the consequences.
- **Status** is one of: **Proposed** (written down, not decided yet), **Decided** (with the date), or **Superseded** (replaced by a later entry).
- **Decided entries don't get edited.** To change one, add a new entry that says which one it replaces, and mark the old one Superseded. That way I can always see what I decided before I saw any results.
- **Wording-only edits are allowed.** Changing the voice doesn't change a decision. On Dec 14 I switched every entry from "we" to "I", because the project is solo since Nov 2. Also on Dec 14, I moved this file into the repo and replaced references to my planning notes, which aren't in the repo, with the facts they pointed to. Later that day I checked three sources D-009 had marked unverified (*ESL*, Bergstra & Bengio 2012, Cawley & Talbot 2010) and fixed D-009's wording to match what they say. The decision didn't change.
- This format follows architecture decision records (ADRs) as described by [AWS](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/welcome.html) and [Microsoft](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record).

**Terms used below:**
- **Peeking:** letting data I'll be graded or judged on influence a choice I make. It makes scores look better than they really are.
- **Leakage:** information from the test data sneaking into training, by any route.
- **Post hoc:** decided after seeing the data.

---

## D-001: Cleaning rules, locked before any counts

- **Date:** 2026-10-29
- **Status:** Decided (2026-12-14)
- **Context:** Cleaning decides what text the models see. If I picked rules after looking at the data, the rules could end up fitted to it. So the main rules get written down first, and they don't depend on what the counts show.
- **Decision:** Cleaning is formatting only, never content. It runs once, on all years.
  1. Drop reviews whose title and text are both empty.
  2. Keep one copy of each duplicate. (What counts as a duplicate gets settled in D-003.)
  3. Decode HTML entities (`&amp;` becomes `&`) and replace HTML tags like `<br />` with a space.
  4. Keep title and text as two separate columns. Both go into the model ([Zhang et al. 2015](https://arxiv.org/abs/1509.01626) used both fields), but each model's pipeline decides whether to join them or vectorize them separately (D-009). *Changed Nov 17: this rule used to join them during cleaning.*
  5. Give every review a `review_id`.
  6. Log every drop with a count, by year and by label.
  7. Leave case, punctuation, and emojis alone.
- **Options ruled out:** heavier cleaning like lowercasing, removing stop words, or stemming. Each model's own tools handle that, and doing it myself would make the models less comparable.
- **Consequences:** The counting script (D-002) sizes these rules; it doesn't choose them.

## D-002: The counting script reads reviews through 2015 only

- **Date:** 2026-10-29
- **Status:** Decided (2026-12-14)
- **Context:** The bonus trains through 2015 and gets judged on later years. If I looked at later years while choosing rules, the future could shape the bonus's design without me noticing. [Kaufman et al. 2011](https://www.cs.umb.edu/~ding/history/470_670_fall_2011/papers/cs670_Tran_PreferredPaper_LeakingInDataMining.pdf) (p. 560): the modeler should be "careful not to even get exposed to information beyond the separation point."
- **Decision:** The counting script reads reviews through 2015 only. It skips later lines after reading their date and before touching their text. It's read-only and counts formatting issues, never word or sentiment patterns.
- **Options ruled out:** counting on all years. That would be simpler, but it would expose the bonus's evaluation years before the rules are set.
- **The notebook's load step (Dec 13):** it reads all years into memory, because the core models train on all years. It only prints the earliest date and through-2015 counts, so nothing about later years has been looked at. Disclosed in D-006.
- **Consequences:** The counts can miss problems that only show up after 2015. D-004 covers that.

## D-003: Settled after the counts (details only)

- **Date:** 2026-10-29. Filled in 2026-12-14 from the notebook's counts (cells 5 to 10, reviews through 2015).
- **Status:** Decided (2026-12-14)
- **Context:** Some rules in D-001 need details that only the counts can tell me. These details change how a rule works, not whether I have it. Counts through 2015 (65,691 labeled reviews): no empty titles or texts. Extra copies: 3,760 with the same text, 3,168 with the same title + text, 701 with the same user + product + text. 611 texts appear under 2+ products (3,711 reviews). Of those reviews, 3,536 are different people writing the same short text (mostly 3 to 5 words, like "good" or "Great product"), and 175 are the same user posting the same text on different products (74 user + text pairs, median 7 words, longest 1,710). The only HTML tag is `<br />` (29,305 times), in 13.46% of negative and 10.81% of positive reviews. The most common entity is `&#34;` (4,920 times).
- **Decision:**
  1. **Duplicate definition:** same `user_id` + same `text`. Keep the earliest copy by `timestamp` and drop the rest. That's one person posting one review more than once, on the same product or on different ones.
  2. **Same user, different products:** rule 1 removes these, so one copy can't end up in training and another in test under a different product ([Elangovan et al. 2021](https://aclanthology.org/2021.eacl-main.113); [Mu et al. 2024](https://arxiv.org/abs/2410.03545)).
  3. **Same short text from different people:** kept. "Great product" appearing in both training and test is ordinary language, not a copied review. My judgment, disclosed in D-006.
  4. **HTML:** no change to D-001 rule 3. Replacing `<br />` with a space removes the tag as a possible clue for the negative class. A check after cleaning confirms no tags or entities are left.
- **Options ruled out:** "same text" as the duplicate definition (it would drop thousands of separate short reviews by different people, mostly positive ones); "same title + text" (same problem, slightly smaller).
- **Consequences:** The cleaning log reports how many reviews rule 1 drops, by year and by label (D-001 rule 6).

## D-004: Filter non-English reviews

- **Date:** 2026-10-29
- **Status:** Decided (2026-12-14)
- **Context:** My transformer model (DistilBERT) is an English model. The Multilingual Amazon Reviews Corpus team ran a language detector and kept only reviews in the expected language ([Keung et al. 2020](https://aclanthology.org/2020.emnlp-main.369)). Language detectors are less reliable on short text ([Jauhiainen et al. 2019](https://arxiv.org/abs/1804.08186)). A test on 10 made-up sentences (Oct 29, not my data) confirmed it: full sentences came out right, but "ok" came out as Luo with 1.000 confidence, so a confidence cutoff can't fix short text.
- **Decision:**
  1. **Detector:** GlotLID v1 ([Kargaran et al. 2023](https://aclanthology.org/2023.findings-emnlp.410)), `model_v1.bin` from [cis-lmu/glotlid](https://huggingface.co/cis-lmu/glotlid) pinned to revision `49990ca512e170d705827d69c1064ce262434be6`. v1 is the version the paper evaluated, and it did better than v3 on short text in my test.
  2. **Package:** `fasttext-predict==0.9.2.4`. The original `fasttext` package is archived and its `predict()` breaks under NumPy 2. This fork is predict-only, needs no numpy, and has Python 3.12 wheels. It gave the same results as `fasttext-numpy2` in my test.
  3. **Minimum length:** 3 words. A word is a space-separated token with at least one letter (`any(character.isalpha() for character in token)`), so numbers and emoji don't count. Reviews shorter than that skip the detector and are kept. The 3 is a proposed starting value: the hand-check confirms or adjusts it.
  4. **Drop** reviews whose top label isn't an English variety. Any English variant counts as English (GlotLID confuses standard and Liberian English).
  5. **Hand-check before the all-years run,** on reviews through 2015 only: a random sample of flagged reviews (how many English reviews I'd wrongly drop) and of unflagged ones (how much non-English I'd miss), grouped by length. **Sample sizes:** 100 flagged and 100 unflagged (my judgment, no source).
- **Options ruled out:** keeping them all (they'd be noise for the English models); dropping only if the count is large (no source gives a size cutoff); a confidence cutoff (short text gets wrong labels at high confidence); GlotLID v3 (worse on short text in my test, and not the evaluated version); OpenLID and fastText's lid.176 (GlotLID's paper compares favorably against both).
- **Next steps (separate commits):** add `fasttext-predict==0.9.2.4` to `requirements.txt`, and download the pinned GlotLID v1 model into the container.

## D-005: What happens after cleaning runs on all years

- **Date:** 2026-10-29. Rewritten 2026-12-14, before any of the new counts ran.
- **Status:** Decided (2026-12-14)
- **Context:** A drop log shows what a rule removed. It can't show what a rule missed. And I may find a problem I never thought of. By Dec 14 the notebook already covered part of the Oct 29 plan. Cell 14 prints drops by reason, label, and year. Cell 15 finds 0 leftover HTML tags and 0 entities over all years, with 19 asides like "<grin>" kept. Cell 18 prints the negative share after cleaning (0.2155).
- **Decision:**
  1. **Leftover check, per year, all years:** count reviews whose title + text contains a URL (`https?://` or `www.`), and reviews that contain mojibake (garbled characters from a text-encoding error, like "â€™" for an apostrophe), matched by `â€` or `Ã` followed by a character from U+0080 to U+00BF. Both patterns are my judgment, set here before any count, and they don't get adjusted to the counts. Tags and entities stay checked over all years in cell 15: 0 overall means 0 in every year. A jump in one year flags something I missed. Any fix goes through item 3.
  2. **Class balance:** print the negative share before cleaning, next to cell 18's share after cleaning, over all years. Print the negative share per year on training + validation reviews only, never test. A shift in the share over time is a rival explanation for any drop in the bonus model's macro-F1, so the bonus section reports it.
  3. **Changing a rule afterward is allowed, if:** it's labeled post hoc in a new entry here, it runs on all years, and I report results both with and without it, for the core and the bonus.
- **Options ruled out:**
  - never changing a rule after the run (I'd be stuck with junk I didn't think of)
  - changing rules quietly (nobody could tell how much the data shaped them)
  - counting non-ASCII characters, very long "words," and repeated characters, as the Oct 29 version planned. Emoji, accented letters, and "sooooo" are content D-001 keeps on purpose, so a count would trigger no action. Emoji use also grows over time, which would make a per-year count noisy. My judgment.
  - per-year class balance that includes test (the bonus never touches test)
- **Consequences:** The before-cleaning share goes in the planned count cell (with the HTML-changed count, the latest review date, and the empty-text count). The leftover counts go in a new cell after cell 15. The per-year share needs the split, so it goes in a new cell after cell 18. Each gets a scratch test first. Any post hoc change shows up in the report with both sets of scores. This follows the "lock first, disclose changes" idea in [Gelman & Loken 2013](http://www.stat.columbia.edu/~gelman/research/unpublished/p_hacking.pdf).

## D-006: Disclosures for the report

- **Date:** 2026-10-29. Updated 2026-12-14: item 1 reworded, the DistilBERT item extended, and three items added.
- **Status:** Decided (2026-12-14)
- **Context:** Some steps aren't perfectly separated from test data. Saying so is better than hoping nobody notices.
- **Decision:** The report states:
  - The counting script ran before the split, so its counts include reviews that later went to the core test set. I settled D-003's details and added D-010 after seeing those counts, so the counts did shape which rows get dropped. The rules themselves use no labels and fit nothing to the data, so they can't carry test labels into training ([Kapoor & Narayanan 2023](https://arxiv.org/abs/2207.07048), leakage type L1.2, is about steps that do learn from the data).
  - HTML was counted by label to check for a shortcut. That's the one place the counting looked at labels.
  - The same short text from different people (like "good") is kept, so it can appear in both training and test. That's ordinary language, not a copied review (D-003).
  - D-010 (drop reviews with no words, like emoji-only ones) was added after the through-2015 counts, which found 1 such review.
  - Testing the cleaning code (Dec 14), the leftover check (D-005) showed 22 tag-shaped fragments from all years, including a few post-2015. Most were people's own asides in angle brackets (like "<grin>" or "<the end>"), which are kept. A few were escaped HTML (`<a href>`, `</a>`, `<img>`, `<span>`), which cleaning now removes by tag name, before and after decoding entities.
  - One exception, Dec 14: a test run of the counting cells (in a scratchpad, before the notebook version) also showed review length by label, for reviews through 2015. No rule or setting depends on it, and the notebook's length count doesn't split by label.
  - Earlier exploration scripts read some later-year data on Oct 12 and Oct 14 (`03`, `06`, and `07`). `07` read labels through 2018. `03` and `06` read 2020 to 2023 word rates and "mask" contexts on Oct 12.
  - The report notebook loads all years into memory before anything else, because the core models train on all years. Before the rules were set, it printed only the earliest date and through-2015 counts (D-002).
  - Logistic regression's and Naive Bayes's hyperparameters came from cross-validation over train + validation (D-009), so validation labels helped pick them. The final weights train on the training split only, so tuning the threshold on validation still uses reviews those weights never saw.
  - DistilBERT picks its learning rate, weighted vs. unweighted loss, best checkpoint, and threshold on the same validation split (D-009 item 1, D-009 item 11). So validation scores flatter DistilBERT a little, and only the test set gives an unbiased score. Added Dec 14.
  - The bonus's main case, "received this," was found by looking: `07` read 2015 and 2018 labels and showed the shift (Oct 14). The bonus then measures that same shift, so it describes a shift I already knew about. It isn't an independent discovery.
  - A scratch check on Dec 14 read the `user_id` and split of test reviews, to count authors who also have training reviews. It read no labels and no scores. It's the only time I touched test rows before the final scoring.
- **Adding to this list later:** Decided entries don't get edited, and later work (the bonus, DistilBERT) will turn up more. Each later disclosure gets its own entry marked "Adds to D-006." My judgment, following this file's rules.
- **Consequences:** These go in the report's limits section, together with every entry that adds to D-006.

## D-007: The bonus trains on reviews through 2015

- **Date:** 2026-10-29
- **Status:** Decided (course question answered by Sarath, Oct 27)
- **Context:** The course allows subsampling only if the class ratio is kept. The bonus's through-2015 training set keeps its own ratio, not the all-years ratio.
- **Decision:** Sarath said bonus work is ours to decide, so the through-2015 set is fine as it is. The core still follows the course rule.
- **Consequences:** The report still explains why the bonus trains through 2015: it needs a training period that ends before Amazon's Oct 2016 incentivized-review ban.

## D-008: Repo layout

- **Date:** 2026-10-29. Rewritten 2026-12-14 for the solo, notebook-first project.
- **Status:** Decided (2026-12-14)
- **Context:** The Oct 29 version planned a package (`src/sentiment_classifier/`, `pip install -e .`, pytest tests, and numbered notebooks) for a two-person codebase. Then the plan changed. The rubric says "Your project report is a Jupyter notebook that describes what you have done" (course rubric, Canvas), and on Dec 13 I decided one report notebook runs the whole logistic regression pipeline, while DistilBERT trains in a script. On Dec 14 the repo held `notebooks/report.ipynb`, `README.md`, `requirements.txt`, `.devcontainer/`, and a git-ignored flat `data/` folder.
- **Decision:**
  1. **The notebook is the pipeline and the report.** Functions live in notebook cells, where the graders read them. No package, no `pip install -e .`.
  2. **`scripts/train_distilbert.py`** trains DistilBERT and writes small JSON files to `results/distilbert/`: metrics, and validation and test probabilities for each seed. The notebook loads them. JSON avoids the `.gitignore` rule for `*.csv` and `*.parquet`. I check the files' size before committing, because the rubric asks for extra files of "a few Mb" at most. Checkpoints go in `models/`, git-ignored (about 265 MB each, from 66M parameters × 4 bytes, my arithmetic).
  3. **The data checks the report cites move into the repo,** as `data_checks/` with their scripts and `.txt` outputs, so graders and recruiters can see them. The hand-check CSVs stay out: they quote 200 reviews word for word, and the text outputs summarize them. My judgment, to avoid redistributing dataset text.
  4. **Checks run inside the notebook,** as printed checks like cell 15's `review_id` uniqueness and cell 18's count of products in more than one split. No pytest: it can't import functions defined in notebook cells.
  5. **`data/` stays flat.** The committed cells already read and write those paths.
  6. **Figures stay inline** in the notebook. No `reports/figures/` folder.
- **Options ruled out:**
  - the Oct 29 package layout (it moves code out of the notebook the graders read, and it was built for two people)
  - pytest tests (they'd need the package)
  - `data/raw/` and `data/processed/` (renaming would break the committed cells' paths)
  - CSV or parquet results with a `.gitignore` exception (JSON needs no exception)
- **Consequences:** My working rules switch from pytest to notebook checks. Copying `data_checks/` into the repo is its own step, with its own commit (done Dec 14). The report's paths to those files then point into the repo. The README's reproduce section names `scripts/train_distilbert.py` and `results/distilbert/`.

## D-009: Tuning the classical models with a grouped random search

- **Date:** 2026-11-17. Rewritten 2026-12-14: random search over one joint space, sized from a timing run.
- **Status:** Decided (2026-12-14)
- **Context:** Proposal feedback from UTA Lisa Dermer (Nov 11) recommended tuning the classical models with `GridSearchCV` on the full 90% (train + validation), then retraining on the 80% that DistilBERT trains on, with `scoring="f1_macro"` because the classes are imbalanced. She also asked me to decide whether to join title and text or vectorize them separately, or test both. Cross-validation scores each setting on 5 folds instead of 1, so a lucky split matters less.
- **Decision:**
  1. **Which models:** Naive Bayes and logistic regression. DistilBERT doesn't change: it still picks its best checkpoint by validation macro-F1.
  2. **Tuning data:** train + validation (90%).
  3. **Folds:** `StratifiedGroupKFold(n_splits=5)` with `groups=parent_asin`, passed through `search.fit(..., groups=...)`. Each fold keeps the class ratio, and all of a product's reviews end up in one fold. The default (`check_cv` returns `StratifiedKFold`, checked in scikit-learn 1.9.1 on Dec 14) ignores products, so one product's reviews would show up on both sides of a fold and inflate the scores my product split is meant to keep honest. `shuffle=False` (the default) makes the folds the same on every run.
  4. **One joint search, no stages.** The vectorizer and classifier settings are searched together in one `Pipeline`, because they interact (the best `C` depends on how many features the vectorizer makes). Staging could miss the best combination. My judgment, from how regularization works.
  5. **Logistic regression: random search.** `RandomizedSearchCV` with `n_iter=60` and a fixed `random_state`, over this space:

     | Setting | Values |
     | --- | --- |
     | Representation | counts, TF-IDF, TF-IDF with `sublinear_tf=True` |
     | `ngram_range` | (1, 1), (1, 2), (1, 3), (1, 5). (1, 5) follows Zhang et al. 2015 |
     | `min_df` | 1, 5 |
     | Title and text | joined (one vectorizer) vs. separate (`ColumnTransformer`, one vectorizer per column) |
     | `C` | `scipy.stats.loguniform(1e-4, 1e4)`, the same range as the `LogisticRegressionCV` default grid |
     | `class_weight` | None, `"balanced"` |

     The two title-and-text layouts need different pipelines, so the space is a list of two dicts. `RandomizedSearchCV` samples a dict uniformly, then a value from each setting (docs, scikit-learn 1.9.1).
  6. **Naive Bayes: full grid.** It trains much faster than logistic regression. `MultinomialNB` vs. `ComplementNB` (scikit-learn's docs say ComplementNB, from Rennie et al. 2003, is "particularly suited for imbalanced data sets"), word counts only, the same `ngram_range` and `min_df` values, joined text, and `alpha` on a log scale.
  7. **Fixed, not tuned:** `solver="lbfgs"` with `max_iter` raised from the default 100. In the Dec 14 timing run (`data_checks/outputs/08_fit_timing.txt`), a single-word fit at `C=1e4` needed 103 iterations. Any `ConvergenceWarning` gets logged, not hidden.
  8. **Score and what gets recorded:** choose by `scoring="f1_macro"`, the same as my headline metric. Also log accuracy, precision, and recall per fold (multi-metric scoring). Keep every fold's score (mean and standard deviation per setting) from `cv_results_`.
  9. **Choosing a winner:** the simplest setting within one standard error of the best mean macro-F1 (the one-standard-error rule, Hastie et al., *ESL* 2nd ed., §7.10, p. 244, checked Dec 14). Simpler means fewer features, then stronger regularization.
  10. **Refit:** `refit=False`. Take the chosen settings and fit a fresh pipeline on the training split (80%) only, so both models train on the same reviews.
  11. **Threshold:** tuned on validation after the refit, and results reported at both 0.5 and the tuned threshold (D-006).
  12. **Join separator:** a single space. The default `token_pattern`, `(?u)\b\w\w+\b` (checked Dec 14), ignores punctuation and splits on any non-word character, so a space is enough to keep the title's last word and the text's first word apart. The pattern also drops 1-letter words like "I" and "a". DistilBERT's separator is decided separately.
- **Why random search and not the full grid:** the full grid is 3 × 4 × 2 × 2 × 10 `C` values × 2 = 960 settings, or 4,800 fits. The Dec 14 timing run (`data_checks/08_fit_timing.py`, output in `data_checks/outputs/08_fit_timing.txt`: TF-IDF + logistic regression on the 65,691 through-2015 reviews, in the devcontainer) took 3.9 to 19.3 s to fit and 1.0 to 27.1 s to vectorize, with 5-word phrases at `min_df=1` the slowest (7,664,202 features). Times vary between runs: an earlier run of the same code had a slowest fit of 27.6 s. Scaled linearly to a fold's training size (at most 72% of 494,121, about 356K), the average fit is roughly 1.5 to 2 minutes, so the full grid would be roughly 140 hours one at a time, or about a day even in parallel (memory limits parallel jobs more than cores). 60 settings (300 fits) is roughly 1 to 2 hours in parallel. These are scaled estimates, not full-size measurements. Random search covers the same space jointly. Against grid search, Bergstra & Bengio 2012 (*JMLR* 13, abstract, p. 281, checked Dec 14) found that random search finds "models that are as good or better within a small fraction of the computation time" than grid search.
- **No nested cross-validation:** the test set never takes part in tuning, so model selection can't bias its score. That's the principle in Cawley & Talbot 2010 (*JMLR* 11, §5, p. 2094, checked Dec 14): training and model selection should "never [be] performed separately at any point of the evaluation process." Nested CV is one way to keep that separation (§1, p. 2080). They find overfitting in model selection "is likely to be most severe when the sample of data is small" (§4.4, p. 2094). With 451,650 cleaned reviews (notebook cell 14) and a 10% test set held out by product, a held-out test set gives the same separation for far less computing. That it makes nested CV unnecessary here is my inference, not the paper's claim.
- **Options ruled out:**
  - the full grid (time, above)
  - a staged search (misses interactions)
  - tuning on validation alone with `PredefinedSplit` (one split, less tuning data)
  - the default `StratifiedKFold` (mixes products across folds)
  - negative-class F1 as the tuning score (macro-F1 is already the headline, and it counts the negative class equally)
  - title and text as a sentence pair for DistilBERT (out of scope for now)
- **Open:**
  - a source for the Naive Bayes `alpha` grid (log scale is my judgment until then)
  - the exact `max_iter`
  - whether `Pipeline(memory=...)` caching of fitted vectorizers is worth it (the `memory` parameter exists in 1.9.1, behavior not checked)
- **Consequences:** D-001 rule 4 changes so cleaning keeps title and text separate. The report states the search space, `n_iter`, the seed, and that I departed from Lisa's default folds and why.

## D-010: Drop reviews with no words (emoji only)

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Adds to:** D-001, which stays in force. This is a new cleaning rule, added after the through-2015 counts, so it's labeled as such.
- **Context:** The counts found one review through 2015 with no word containing a letter: title "👍👍", text "👍👍". Neither model can read it. `TfidfVectorizer`'s default tokenizer finds no tokens, so the review becomes a row with 0 features, and DistilBERT's tokenizer turns each 👍 into `[UNK]` (both checked Dec 14 in the devcontainer). The model would predict from nothing.
- **Decision:** Drop reviews whose title and text together have no word containing a letter, using D-004's word definition (`any(character.isalpha() for character in token)`). That covers emoji-only reviews, and also reviews made only of numbers or punctuation. Log the drops by year and by label, like every other rule (D-001 rule 6).
- **Options ruled out:**
  - keeping them (the models see nothing)
  - stripping emoji from all reviews (changes content, which D-001 rules out, and the models already ignore emoji)
- **Consequences:** Through 2015 this drops 1 review. The report says the rule came after the counts (D-006). Emoji inside reviews that also have words stay as they are.

## D-011: Corrected GlotLID pin, and how mixed-language reviews are judged

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Replaces:** D-004 item 1's revision only. The rest of D-004 stays in force.
- **Context:**
  - D-004 pinned GlotLID to revision `49990ca512e170d705827d69c1064ce262434be6`, but that commit isn't in `cis-lmu/glotlid`'s history (checked Dec 14). The repo has five commits: `04e93aa` (2023-10-19), `95fbcf9` (2023-10-20), `6877193` (2024-01-16), `85cd671` (2024-04-18), and `bd7574e` (2026-12-10, "Add GlotLID v4"). The hash I wrote down on Oct 29 was most likely wrong.
  - `fasttext-predict==0.9.2.4` crashes when `predict()` gets a list of texts (`ValueError: too many values to unpack`), so reviews go in one at a time.
  - D-004 doesn't say what to do with reviews that mix English and another language.
- **Decision:**
  1. **Pin:** GlotLID `model_v1.bin` at commit `85cd6716494360367b75f642b5bc78667605d0b4`, the last commit before v4 was added. The file's SHA-256 is `8624f1d95916209e6f0973757f8ab704570bd7f589d9ec454d76187bb6035c41`, which matches the hash Hugging Face publishes for it. It still gives D-004's example result ("ok" → Luo, 0.9999995).
  2. **Predict one review at a time.**
  3. **Mixed-language reviews in the hand-check** are marked `m`, with a note saying whether the English part carries the review: could a reader who only knows English tell what the reviewer thought? They're reported as their own group when the hand-check is scored. My judgment, tied to what the filter is for (my models are English models).
- **Options ruled out:**
  - the newest `main` commit (it adds v4 and isn't the version the paper evaluated)
  - forcing mixed reviews into `y` or `n` (I couldn't tell whether the detector struggles with them in particular)
- **Consequences:** `data_checks/09_language_handcheck.py` uses this pin. Any rule change for mixed reviews, based on the hand-check, gets its own entry.

## D-012: No language filter

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Replaces:** D-004 items 4 and 5 (the drop rule and its hand-check plan) and D-004's ruling-out of "keeping them all". I decided this after the hand-check, so it's labeled post hoc (D-005, D-006).
- **Context:** I ran GlotLID v1 (D-011) on the 64,788 cleaned through-2015 reviews with 3+ words. It flagged 1,215 as not English (`data_checks/outputs/09_language_handcheck.txt`). I hand-checked a blind sample of 100 flagged and 100 unflagged reviews, by length band (`data_checks/outputs/10_score_handcheck.txt`):
  - All 100 unflagged reviews were English.
  - 80 of the 100 flagged reviews were English: 34 of 37 with 3 to 5 words, 33 of 33 with 6 to 20 words, and 13 of 30 with 21+ words.
  - The real non-English reviews were almost all long Spanish reviews, plus one French.
  - Detector confidence separated them (median 0.402 for the English flags, 0.994 for the non-English ones), but any cutoff would be picked from these same 200 reviews.
- **Decision:** I don't filter by language. Every cleaned review stays, whatever the detector says.
- **Why:** The filter as written would drop far more English reviews than non-English ones. The non-English reviews it does catch are a very small share of the data, so they can't move the scores much. A confidence cutoff would be tuned on the same sample I'd use to judge it, and I'd need a second hand-check to report its error rate honestly. My judgment, based on the hand-check numbers above.
- **Options ruled out:**
  - D-004 as written (drops mostly English reviews)
  - a confidence cutoff of 0.95 (picked after seeing the results, error rate unknown without a fresh sample)
  - keeping only Spanish and French flags (fitted to this sample, and it would miss other languages)
- **Consequences:** The report describes the detector test and the hand-check as part of the data section, and names the remaining non-English reviews as a limitation. The `fasttext-predict` pin stays in `requirements.txt`, so the check can be rerun. `data_checks/09` and `10` stay as the record.

## D-013: How the 80/10/10 product split is made

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Context:** The plan says "80/10/10 by product (`parent_asin`), all years, fixed seed," and to check that each part's negative share comes out close (my project plan). It doesn't name a method.
- **Decision:**
  1. `StratifiedGroupKFold(n_splits=10, shuffle=True, random_state=345)` on the cleaned, labeled reviews, grouped by `parent_asin`. Fold 0 is test, fold 1 is validation, and folds 2 to 9 are training. This is the same tool and grouping D-009 uses for tuning.
  2. The notebook saves the cleaned reviews with their label and split to `data/split_reviews.parquet` (git-ignored), and the DistilBERT script reads that file, so both models use exactly the same reviews and split.
- **Result (test run Dec 14, all years):** 451,650 reviews. Train 361,271 (0.7999), validation 45,158 (0.1000), test 45,221 (0.1001). Negative share 0.2155, 0.2155, and 0.2159, against 0.2155 overall. 0 products in more than one split. The largest product has 3,049 reviews, and the top 10 products hold 4.88% of all reviews.
- **Options ruled out:**
  - `GroupShuffleSplit` (keeps products together but doesn't balance classes)
  - a random split by review (one product's reviews would end up on both sides, and test scores would look better than they should)
- **Consequences:** The test split stays untouched until each model's final scoring. Validation is used for the threshold (D-009 item 11) and DistilBERT's checkpoint choice.


## D-014: Baseline and Naive Bayes grid details

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Fills in:** D-009's open items for Naive Bayes (the `alpha` grid and `Pipeline(memory=...)` caching), plus details D-009 leaves open. D-009 stays in force. Written before the grid runs.
- **Context:** D-009 item 6 sets a full Naive Bayes grid but not the `alpha` values. Item 9's one-standard-error rule needs a definition of "simpler" for Naive Bayes and a formula for the standard error. A one-fold measurement (scratch run, Dec 14, not saved in the repo) found that vectorizing takes nearly all the time: about 108 s at (1, 5) n-grams with `min_df=1` (25,756,771 features, peak 7.83 GB), against 1.7 to 3.1 s for the Naive Bayes fit and predict.
- **Decision:**
  1. **Majority baseline:** `DummyClassifier(strategy="most_frequent")`, scored with the same grouped 5-fold cross-validation and the same metrics as Naive Bayes.
  2. **Metrics logged:** `f1_macro` (chooses the winner), `accuracy`, `precision_macro`, and `recall_macro`. The macro versions match the headline metric.
  3. **`alpha` values:** 0.001, 0.01, 0.1, 1, and 10. Even steps on a log scale, with the default 1.0 in the middle. My judgment, no source. The grid is 2 classifiers × 4 `ngram_range` values × 2 `min_df` values × 5 `alpha` values = 80 settings, or 400 fits.
  4. **Standard error:** the sample standard deviation (n − 1) of the five fold scores, divided by √5. `cv_results_["std_test_..."]` divides by n (checked in the 1.9.1 source), so I compute it from the `split0` to `split4` columns. My judgment: it's the usual standard error of a mean, and slightly more conservative.
  5. **"Simpler" for the one-standard-error rule** (Hastie et al., *ESL* 2nd ed., §7.10, p. 244, checked Dec 14 in my copy of the PDF: "choose the most parsimonious model whose error is no more than one standard error above the error of the best model"): first a smaller maximum n-gram, then `min_df=5` over 1, then a larger `alpha` (more smoothing). MultinomialNB and ComplementNB aren't ranked. If both qualify at the simplest settings, I take the higher mean. My judgment.
  6. **Caching:** `Pipeline(memory=...)` in a temporary folder, deleted after the search. In 1.9.1 the cache key is the vectorizer's settings plus the exact fold data (source checked Dec 14), so the 10 classifier and `alpha` settings that share a vectorizer setting and fold reuse one fit. That's 40 vectorizer fits instead of 400. Results don't change, only time.
  7. **`n_jobs=2`:** two parallel fits at about 8 GB each stay under the roughly 16 GB the machine had free.
  8. **Stopping point:** the search ends at the cross-validation pick. Refitting on the training split and tuning the threshold come with the shared evaluation code, because every model uses the same threshold method (my project plan).
- **Options ruled out:**
  - a feature cap (my project plan said 500,000, following Zhang et al. 2015. D-009 has none, and the largest setting fits in memory)
  - vectorizing by hand outside `GridSearchCV` (faster to write, but it leaves the pipeline Lisa recommended and makes leakage easier)
- **Consequences:** The report lists the grid, the standard-error formula, and the simplicity order.

## D-015: DistilBERT input: title and text join, and the token-length rule

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Fills in:** D-009 item 12's open DistilBERT separator, and the max-length check in my project plan. Written before the token lengths are counted.
- **Context:** DistilBERT reads at most 512 tokens, and the tokenizer adds `[CLS]` and `[SEP]`, so each review counts as its tokens + 2 (transformers 5.19.0, checked Dec 14 in the devcontainer). Longer reviews get cut off (truncated). One epoch on the training split takes about 7, 10, or 21 minutes at 128, 256, or 512 tokens (`data_checks/outputs/11_distilbert_speed.txt`). Token lengths come from the training split only, a no-peeking rule from my project plan.
- **Decision:**
  1. **Join:** title + a single space + text, the same string Naive Bayes and logistic regression see (D-009 item 12). Every model gets the same input. The model can't tell where the title ends, which doesn't matter: a title carries no more signal than the body. My judgment.
  2. **Which reviews:** the whole training split (361,271 reviews, D-013), not a sample. Validation and test aren't counted.
  3. **What gets reported:** token counts including the 2 special tokens, at the 50th, 90th, 95th, and 99th percentiles, and the share of reviews that fit in 128, 256, and 512 tokens, overall and by label.
  4. **Rule:** `max_length` is the smallest of 128, 256, and 512 that fits at least 95% of training reviews. Those three lengths have measured speeds, and 95% keeps truncation rare. My judgment, no source.
  5. **Which part of a long review to keep (leaning, settled with the DistilBERT script):** the start. People tend to vent or praise up front, and the title sits at the start too. My judgment. Published work (checked Dec 14): Sun et al. 2019 (arXiv 1905.05583 v3, §5.3.1, Table 2) found head+tail (first 128 + last 382 tokens) best on IMDb and Sogou, but on IMDb it beat tail-only by 0.02 points and head-only by 0.21, in single runs, with 12.69% of IMDb reviews over 512 tokens. So I keep the start if at most about 5% of training reviews get cut, and I revisit head+tail if more do.
- **Options ruled out:**
  - title and text as a sentence pair (ruled out in D-009)
  - a training-split sample (that sample came from the earlier two-person plan, and the whole split gives exact counts)
  - lengths other than 128, 256, and 512 (no measured speed)
- **Consequences:** The by-label shares go in the report. If negative reviews get truncated much more often, the error analysis and the length-thirds scores check for it.

## D-016: Logistic regression search details

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Fills in:** D-009's open items for logistic regression (`max_iter`, the simplicity order, and caching), plus how to run the search. D-009 stays in force. Written before the search runs.
- **Context:** Scratch measurements on fold 0 of the tuning folds (Dec 14, devcontainer, no held-out scores, not saved in the repo). The slowest setting in the space ((1, 5) n-grams, `min_df=1`, TF-IDF, separate title and text, `C=1e4`) made 24,774,303 features, took 94.6 s to vectorize and 416.6 s to fit (77 iterations), and peaked at 11.79 GB. A middle setting (separate, TF-IDF, (1, 2), `min_df=1`, `C=762.5`) took 12.8 s and 10.1 s (42 iterations) and peaked at 1.81 GB. Of the 60 settings the search draws with seed 345, 8 are this heavy ((1, 5) with `min_df=1`, counted with the notebook's parameter names, which set the draw order). From these two points, the whole search takes roughly 6 to 10 hours one fit at a time, against D-009's 1 to 2 hour estimate. That's an estimate, not a measured total. The host had about 19 GB free. Also, a `ConvergenceWarning` raised in a parallel worker didn't reach the main process, so D-009 item 7's "logged, not hidden" can't rely on warnings.
- **Decision:**
  1. **`n_jobs=1`.** Two heavy fits at once need about 24 GB, more than the 19 GB free, and one worker running out of memory would end the whole search. I run it overnight.
  2. **`max_iter=1000`.** About 10 times the most iterations I've seen (103, a unigram fit at `C=1e4` in `data_checks/outputs/08_fit_timing.txt`). My judgment.
  3. **Iterations get recorded, not just warned about.** A scorer returns each fold's lbfgs iteration count (`n_iter_`), so `cv_results_` keeps it next to the scores. After the search I print how many folds hit `max_iter`. In the scratch test, `max_iter=2` recorded `[2 2]` under `n_jobs=2`.
  4. **Representation is tied across title and text.** In the separate layout, both columns get the same representation, `ngram_range`, and `min_df`, each with its own vocabulary. The search samples from 24 prebuilt vectorizer settings per layout (3 representations × 4 `ngram_range` values × 2 `min_df` values), so it never pairs, say, counts on the title with TF-IDF on the text. D-009 never meant to search those mixes.
  5. **"Simpler" for the one-standard-error rule** (*ESL* §7.10, p. 244, as in D-014): first a smaller maximum n-gram, then `min_df=5` over 1, then joined over separate (one vocabulary instead of two), then a smaller `C` (stronger regularization). Representation and `class_weight` aren't ranked. If several settings tie on everything ranked, I take the higher mean. My judgment, extending D-014's order. The standard error is the same as D-014 item 4.
  6. **Seed:** `random_state=345`, the same as the split seed.
  7. **No caching.** Few of the 60 settings share a vectorizer setting, so `Pipeline(memory=...)` would save little time and write large cached matrices to disk. My judgment, not measured.
  8. **Stopping point:** the same as D-014 item 8. The search ends at the cross-validation pick.
- **Options ruled out:**
  - `n_jobs=2` (risk of running out of memory, above)
  - sampling title and text representations independently (mixes D-009 didn't intend)
  - cutting the space to save time (the run fits in one night)
- **Consequences:** Before the run, the notebook frees cell 24's token lists to give the search more memory. The report states `n_iter`, the seed, `max_iter`, and the number of folds that hit it.

## D-017: The bonus model's data and tuning

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Context:** The bonus imitates a model deployed at the end of 2015 and watched as it ages (D-007). The core logistic regression's settings came from cross-validation on all years, so 2016 to 2023 reviews helped choose them. Reusing them would let later years shape a model that's meant to know nothing after 2015.
- **Decision:**
  1. **Training data:** labeled reviews through 2015 from the core training and validation splits. Never the test split.
  2. **Tuning:** its own grouped search on that data, with the same space, `n_iter=60`, seed 345, folds (`StratifiedGroupKFold`, 5 folds, grouped by `parent_asin`), scoring, and one-standard-error rule as D-009 and D-016.
  3. **Refit:** the chosen setting, fit on all of the through-2015 training data.
  4. **Threshold, frozen:** the one that maximizes macro-F1 on out-of-fold predictions of the chosen setting (`cross_val_predict` on the same 5 folds). It stays fixed for every later quarter, because a deployed model wouldn't get later labels to retune it. Out-of-fold predictions come from the 5 fold models, not the refit, a small mismatch I accept. My judgment.
- **Options ruled out:**
  - reusing the core model's settings (later years helped pick them)
  - training on the core training split only and scoring only the validation split (it shrinks both the training data and the scoring data, and products with no review through 2015 are just as unseen, D-018)
  - tuning the threshold on later quarters (a deployed model wouldn't have those labels)
- **Consequences:** The report states the bonus model's settings next to the core model's, and the threshold with where it came from.

## D-018: Which reviews the bonus model gets scored on

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14)
- **Context:** A product's reviews share words (D-013). If the bonus model gets scored on later reviews of products it trained on, later quarters look easier than they should, and that hides the drift the bonus is looking for.
- **Decision:**
  1. **Scoring pool:** reviews from Jan 1, 2016 onward, from the core training and validation splits. Never the test split.
  2. **Headline: unseen products.** Products with no review in the bonus model's training data (D-017 item 1), so no review of them dates from 2015 or earlier.
  3. **Second view: seen products.** Products that do have a through-2015 training review. Comparing the two shows how much of any drop comes from new products, which is a rival explanation (a changing product mix).
  4. **Quarters:** calendar quarters, from 2016 Q1 through the last full quarter in the data.
- **Options ruled out:**
  - scoring every later review together (it mixes seen and unseen products)
  - per-quarter scores on "received this" reviews alone. `07` found 75 labeled "received this" reviews in all of 2018, across all products (`data_checks/outputs/07_flip_feasibility.txt`), so one quarter's unseen-product share would likely be too small to score. The yearly description stays (D-005 item 2).
- **Consequences:** The notebook prints each quarter's review count for both groups, next to its scores.

## D-019: What gets measured each quarter, and what "warns before" means

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14). Written before any bonus model exists.
- **Context:** The proposal asks whether a drop in the model's confidence warns before its real error rate rises (Gama et al. 2004), since confidence can stay high while accuracy falls (Ovadia et al. 2019). Confidence needs no labels, so a deployed model could watch it. The error rate needs labels. The rule for "warns before" has to be set before I look, or I could pick whichever rule makes the result look good.
- **Decision:**
  1. **Per quarter, for unseen and seen products (D-018):** macro-F1 at the frozen threshold (D-017 item 4), ROC-AUC (threshold-free), mean confidence (the predicted probability of the class the model chose), ECE (expected calibration error: the gap between confidence and accuracy, averaged over 10 equal-width confidence bins), and Brier score. ECE and Brier follow Ovadia et al. 2019. The 10 bins are my judgment.
  2. **Intervals:** a product-level bootstrap for each quarter's numbers (Field & Welsh 2007, as in the core). No minimum count per quarter: small quarters show up as wide intervals.
  3. **When the error rate really rose:** the Drift Detection Method (DDM, Gama et al. 2004), run on unseen-product reviews in time order (ties broken by `review_id`), from Jan 1, 2016. Each review counts as an error or not, at the frozen threshold. The drop date is DDM's warning point (2 standard deviations above its minimum), and DDM needs more than 30 reviews before it can fire.
  4. **The label-free alarm:** the same DDM run on the same reviews, where each review counts as "uncertain" if its confidence falls below a cutoff. The cutoff is set on the through-2015 out-of-fold predictions (D-017 item 4), so the uncertain rate there equals the error rate there. That way both runs start from the same base rate. My judgment: it turns confidence into something DDM can watch, using no labels after 2015.
  5. **"Warns before" means** the uncertain run's warning point comes strictly earlier than the error run's. Outcomes, all reported:
     - the error run never warns: no drift found, so there's nothing to warn about
     - the uncertain run warns first: confidence warned before errors rose
     - the error run warns first, or both warn on the same review: confidence didn't warn in time
     - only the uncertain run warns: a false alarm
- **Options ruled out:**
  - a hand-picked quarterly rule, like "two quarters below the 2015 range" (DDM has a published rule, and with no 2015 reviews of unseen products, there's no 2015 range for them)
  - judging "warns before" by eye from the charts (too easy to read in what I hoped to see)
- **Consequences:** The report gives both DDM warning dates with the review counts behind them, and the per-quarter chart (macro-F1 and mean confidence, with intervals). The negative share per year (D-005 item 2) sits next to it, as a rival explanation.

## D-020: How errors get sampled and tagged

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14). Written before any model has been scored on the test set, so no test error has been seen.
- **Context:** The course asks for "the kind of errors the model makes and what might explain them" (Sarath's project guidance). If I pick the errors or invent the tags while looking at them, I'll find the story I expected. So the sample and the tag list are fixed here first.
- **Decision:**
  1. **Which models:** logistic regression and DistilBERT, the two models the proposal compares. For DistilBERT, the seed with the median validation macro-F1.
  2. **Which errors:** test reviews each model gets wrong at its tuned threshold, the one the headline uses.
  3. **How many:** 40 per model, 20 negative reviews called positive and 20 positive reviews called negative, drawn at random with seed 345. A review both models got wrong can be drawn for both. It's tagged once and counts for each.
  4. **Blind tagging:** the sheet mixes both models' samples in random order and hides which model made each error, like the language hand-check (D-004). It shows the title, the text, the true label, and the review's DistilBERT token count.
  5. **Tags:** each review gets one main tag, plus an optional second one.

     | Tag | Use it when |
     | --- | --- |
     | label noise | The stars contradict the words, like a 1★ review that praises the product |
     | off-product | The opinion is about shipping, the seller, packaging, or price, not the product itself |
     | mixed | The review has real praise and real complaints, and the label depends on which one outweighs the other |
     | negation | A "not," "no," or "never" flips a sentiment word, like "not bad" or "didn't help" |
     | contrast | The opinion turns at "but," "however," or "until," and the label follows the part after the turn |
     | cue conflict | A problem or symptom word appears in a review with the other label, like "pain" in a review that says the pain went away |
     | comparison | The judgment is relative to another product, like "not as good as my old one" |
     | sarcasm | The words say the opposite of what the reviewer means |
     | little signal | Too few words to judge, like "ok" or "as described" |
     | truncation | The deciding part comes after DistilBERT's 256-token cut (D-015). Only possible when the token count is over 256 |
     | non-English | The review is mostly not in English (D-012) |
     | unclear | None of the above explains the error |

     The rows for negation, contrast, and cue conflict test why I chose DistilBERT (the proposal says it should handle negation and contrast better) and section 1's idea. The truncation row tests D-015. The label noise row tests how much of the error the stars cause, not the model.
  6. **A tag added during tagging** gets marked as added, with the date, and the report says so.
  7. **Reporting:** counts by tag for each model, out of 40. With 40 reviews per model these are rough, so the report gives counts and quotes a few examples, and makes no significance claims. Truncation only counts as a cause for DistilBERT. For logistic regression, which reads every word, a truncation tag just marks a long review.
  8. **Nothing changes after tagging.** The error analysis describes the final models and doesn't feed back into them (D-006).
- **Options ruled out:**
  - picking memorable errors by hand (it shows what I expected, not what's common)
  - tagging Naive Bayes's errors too (it's a baseline, and 120 reviews by hand costs time better spent elsewhere)
  - more than 40 per model (human time is the limit before Dec 18)
  - showing which model made each error while tagging (it could nudge tags toward what I expect each model to get wrong)
- **Consequences:** a notebook cell draws the sample and writes the blind sheet and the key into the git-ignored `data/` folder. The tagged counts and a few quoted reviews go in the report's error section, and the sheet stays out of the repo because it quotes reviews (D-008).

## D-021: How I show what each model learned (Integrated Gradients)

- **Date:** 2026-12-14
- **Status:** Decided (2026-12-14). Written before DistilBERT is trained.
- **Context:** The course asks me to "look at the results to see what the model learned (for example, important features)." Logistic regression is linear, so each feature's contribution to a review's log-odds is its weight times its value, and the contributions plus the intercept add up to the model's output exactly. DistilBERT needs an attribution method. The proposal promised word-level importance scores for DistilBERT. Attention weights aren't a reliable explanation (Jain & Wallace 2019). Integrated Gradients (IG, Sundararajan et al. 2017, *ICML*, PMLR 70) needs only gradients and satisfies completeness: "the attributions add up to the difference between the output of F at the input x and the baseline x′" (§3).
- **Decision:**
  1. **What gets explained:** DistilBERT's logit for positive minus its logit for negative, the model's log-odds of positive. That's the same unit as logistic regression's contributions, so the two models' scores can sit side by side. A positive score pushes toward positive.
  2. **Baseline:** zero word embeddings for every token except `[CLS]` and `[SEP]`, which keep theirs. That follows the paper's own text practice: "the all-zero input embedding vector is a good baseline" (§5), and for a word-piece model, "we zero out the embeddings of all tokens except the start and end markers" (§6.4). The paper recommends checking "that the baseline has a near-zero score" (§5), so the notebook prints the baseline's log-odds.
  3. **Steps:** start at 50 (Captum's default) and check completeness on each review. If a review's attributions miss the output difference by more than 5%, rerun it with more steps, up to 300. The paper finds "somewhere between 20 and 300 steps are enough to approximate the integral (within 5%)" (§5). The notebook prints how many reviews needed more steps and how many still miss at 300.
  4. **From word pieces to words:** sum each token's attribution over the embedding dimensions, then sum a word's pieces. Sums keep completeness, so word scores still add up to the output difference, and they keep the sign. My judgment, following completeness.
  5. **Which reviews get shown:** 12 test reviews, drawn at random with seed 345 after the final scoring: 4 both models got right, 4 only logistic regression got wrong, and 4 only DistilBERT got wrong. For each, the report shows logistic regression's 5 largest feature contributions and DistilBERT's 5 largest word scores. The two "only one got it wrong" groups feed the disagreement analysis.
  6. **Deletion check (is IG faithful?):** on 500 random test reviews (seed 345), delete the words IG scores highest toward the predicted class (10% of the review's words, at least 1), re-tokenize, and measure the drop in the predicted class's probability. Compare with deleting the same number of random words, averaged over 5 draws. Report both mean drops and their paired difference with a product-level bootstrap interval (Field & Welsh 2007). If IG's words don't cause a bigger drop than random words, the report says IG's scores aren't faithful here. The idea of removing top-scored tokens and watching the prediction comes from Atanasova et al. 2020. Deleting words and the 10% are my judgment.
  7. **Implementation:** Captum 0.9.0, pinned when the word-importance code is written (PyPI, checked Dec 14: released Apr 17, 2026, PyTorch >= 2.3). If Captum's layer attribution can't take a zero-embedding baseline directly, I pass word embeddings to DistilBERT myself and attribute to them. I check that in the container at the pinned versions before writing the cell.
- **Options ruled out:**
  - attention weights (Jain & Wallace 2019)
  - a `[PAD]`-token baseline (the paper's text examples use zero embeddings, and I couldn't read Captum's tutorial to check its practice)
  - L2 aggregation over embedding dimensions. Atanasova et al. 2020 found it did well for gradient methods, but they didn't test IG, and it drops the sign and completeness.
  - a deletion check for logistic regression (its contributions add up to its output exactly, so there's nothing to check)
  - LIME and Shapley sampling (Atanasova et al. 2020 found them much slower, and their gradient methods did best)
- **Consequences:** `captum` goes in `requirements.txt` with the word-importance code. The report states the baseline, the steps, how many reviews missed the 5% check, and the deletion result next to the examples.

## D-022: Adds to D-006: the per-year negative share reads labels from after 2015

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15)
- **Context:** D-005 item 2 calls for the negative share per year on training + validation reviews. The bonus model gets scored on 2016+ training + validation reviews (D-018), so this table shows the label mix of the bonus's scoring years. D-002 keeps me from looking past 2015, so the future can't shape the bonus's design. I first saw the table in a scratch test of the notebook cell on Dec 15, before the cell went into the notebook.
- **Decision:** The report states:
  - On Dec 15, I printed the negative share for each year from 2001 to 2023, on the 406,429 training + validation reviews. It reads labels from after 2015. It includes no test reviews.
  - D-005 planned this table before any count ran. D-017, D-018, and D-019 fixed the bonus model's data, tuning, frozen threshold, scoring pool, and "warns before" rule on Dec 14, before I saw it. No bonus model existed yet, so the table shows class counts, not model scores.
  - The share fell to 0.1541 in 2015 and rose to a high of 0.2774 in 2022 (the cell after the split summary). Knowing that could color how I read the bonus results. Any change to a bonus rule from here on is post hoc and follows D-005 item 3: I label it, run it on all years, and report results with and without it.
- **Options ruled out:**
  - dropping the cell (it wouldn't undo the look, and the bonus section needs the table as a rival explanation, per D-019's consequences)
  - leaving it out of the disclosures (I broke D-002's rule on purpose, and a reader should know when and why)
- **Consequences:** This goes in the report's limits section with D-006. The bonus section reports the per-year share next to its per-quarter scores (D-019).

## D-023: Adds to D-006: the notebook reads test reviewers' IDs

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15)
- **Context:** D-006 says a Dec 14 scratch check of test reviews' `user_id` and split was the only time I touched test rows before the final scoring. The report's limits section and its author check need that count printed in the notebook, so a notebook cell now reads the same two columns.
- **Decision:** The report states:
  - The reviewer-overlap cell (after the per-year negative share) reads `user_id` and the split of validation and test reviews. It reads no labels, no text, and no scores.
  - Its counts match the Dec 14 scratch check: 3,164 of 45,221 test reviews come from an author with a training review. It shows nothing I hadn't already seen.
  - So before the final scoring, I touched test rows twice, in the Dec 14 scratch check and in this cell. Both times I read only `user_id` and the split.
- **Options ruled out:**
  - keeping the count in the scratch check only (a reader couldn't check it)
  - moving the cell after the final scoring (the count describes the split, so it belongs with the split checks, and it shows nothing new)
- **Consequences:** The limits section cites this cell's count. After the final scoring, the author check uses the same lookup to compare test reviews from seen and unseen authors.

## D-024: Joined vs. separate title and text, a controlled swap

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before the swap runs.
- **Context:** Lisa's Nov 11 feedback asked me to decide whether to join title and text or vectorize them separately, "or run the choice as an experiment." D-009 put both layouts in the search, and the one-standard-error pick (D-016) keeps them separate. In the random search, though, joined and separate settings also differ in their other settings, so comparing their scores mixes the layout's effect with everything else.
- **Decision:**
  1. Take the one-standard-error pick and change only the layout. The joined pipeline gets a copy of the pick's vectorizer (same representation, n-grams, and `min_df`) and the same `C`, class weight, and `max_iter`.
  2. Score it on the same 5 tuning folds, with macro-F1 and the iteration count (5 fits). The separate scores come from the search's saved results.
  3. Report each fold's two scores, the difference (joined minus separate), the mean difference, and how many folds favor each layout.
  4. No significance test and no interval. The 5 folds share most of their training data, so the fold scores aren't independent ([Bengio & Grandvalet 2004](https://www.jmlr.org/papers/v5/grandvalet04a.html), §2.3). I report the size and direction only.
  5. The pick stays separate, whatever the swap shows. The one-standard-error rule already chose it, and switching after seeing this comparison would be post hoc tuning.
- **Options ruled out:**
  - comparing the best joined and best separate settings from the search (they differ in other settings too)
  - scoring the swap on the test split (test stays untouched until the final scoring)
- **Consequences:** Section 7 reports the fold table as the answer to Lisa's question.

## D-025: Validation checks and the threshold, for the refit models

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before any refit model was scored.
- **Context:** D-009 item 11 says the threshold gets tuned on validation after the refit, but not how. The refit models (D-009 item 10) trained on the training split only, so validation reviews are new to them (D-006). The cutoff is learned from data, so it comes from reviews the refit models never trained on (validation), never from test. Out-of-fold predictions on training would be stricter, but DistilBERT can't get them without 5 more training runs, and every model uses the same method.
- **Decision:**
  1. **Learning-curve check, informational only:** each refit model's validation macro-F1 at 0.5, with a product-level bootstrap interval (1,000 draws of validation products, seed 345, 2.5th to 97.5th percentiles), next to its CV mean from the search. *ESL* §7.10.1 (p. 243) warns that CV can overestimate the error when the learning curve is still steep. The picks don't change, whatever it shows.
  2. **Threshold:** for each model, the cutoff on P(positive) that maximizes validation macro-F1. A review is predicted positive when P(positive) ≥ the cutoff. The candidates are every distinct value of that model's own validation P(positive). If several cutoffs tie, I take the one closest to 0.5. The same rule applies to Naive Bayes, logistic regression, and each DistilBERT seed.
  3. **Reporting:** every model gets a `classification_report` at both 0.5 and its tuned cutoff (D-009 item 11). The headline uses the tuned cutoff.
- **Options ruled out:**
  - keeping 0.5 (Lipton et al. 2014 show 0.5 is generally not the F1-optimal threshold, for single-class F1)
  - a fixed grid like 0.01 steps (if a model's probabilities bunch near 0 and 1, a fixed grid could skip the best cutoff. That's my reasoning, not checked on these models)
  - tuning on the test split
- **Consequences:** validation macro-F1 at the tuned cutoff is a little optimistic, because the cutoff was chosen on those same reviews. Only the test score is unbiased.

## D-026: Does the refit's larger training set shift `C`? A controlled step

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before the step runs.
- **Context:** The refit (D-009 item 10) trains the logistic regression pick on the full training split (361,271 reviews, cell [35]). Each CV fold trained on about 80% of train + validation. In scikit-learn 1.9.1, the fitted objective averages the weighted loss over the training reviews and adds an L2 (squared-weight) penalty of strength `1 / (C × sum of sample weights)` (`LinearModelLoss` docstring in `sklearn/linear_model/_linear_loss.py`, and `_logistic_regression_path` in `_logistic.py`). That's the same as `C × summed loss + ½‖w‖²`. With `class_weight="balanced"`, the weights still add up to the number of training reviews. So the same `C` regularizes less on the larger refit. The random search can't show whether that matters. Only one other setting shares the pick's features and class weight (#6, `C`=0.0006), and the settings nearest the pick in `C` differ in their other settings too.
- **Decision:**
  1. Take the one-standard-error pick (#48) and change only `C`. For each fold, the new `C` is the pick's `C` × (361,271 ÷ that fold's training size). That matches, on the fold's data, the penalty-to-loss balance the refit gets.
  2. Score it on the same 5 tuning folds, with macro-F1 and the iteration count (5 fits). The scores at the pick's `C` come from the search's saved results.
  3. Report each fold's multiplier, both scores, the difference (stepped minus pick), the mean difference, and how many folds favor each.
  4. No significance test and no interval, for the same reason as D-024 item 4 (the folds share most of their training data, Bengio & Grandvalet 2004, §2.3).
  5. Reading the result, fixed in advance (my judgment): if the absolute mean difference is smaller than the pick's CV standard error (cell [27]), I report that the larger refit's weaker regularization makes no noticeable difference. If it's larger, I report it as a limit of the refit in section 9.
  6. The pick's `C` and the refit model stay the same, whatever the step shows. Changing them after seeing this comparison would be post hoc tuning.
- **Options ruled out:**
  - reading the effect of `C` from neighboring settings in the search (they differ in other settings too)
  - refitting with `C` scaled down to cancel the effect (the CV picked `C` for the fold size. Rescaling it is a new tuning choice nobody validated)
  - scoring the step on validation or test (validation already sets the threshold, D-025. Test stays untouched until the final scoring)
- **Consequences:** Section 9's refit checks report the fold table. The step changes only `C`. On the refit, the vocabulary and IDF (inverse document frequency) weights also come from more reviews, and this check doesn't cover that. The cue-conflict word list moves to D-027.

## D-027: The cue-conflict check: words that name the product, weighted against the label

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before any test score.
- **Context:** Section 1's idea is that a word-counting model can read a word that describes the situation as an opinion, like "pain" in a review that says the pain went away. Section 12 tests it with the cue-conflict check (`project_direction_v5.md`, error-analysis row). The plan took the strongest cue words from the refit logistic regression (cell [35]). On training data, though, those words are opinion and negation words ("not", "useless", "great"), so they would test a different idea. In this category, a symptom usually names what the product is for, and the product's title names it too. So I use the words a review shares with its product's title. That covers symptoms ("pain" for a pain reliever) and every other product type ("noise" for a white-noise machine) with the same rule and no hand-picked list.
- **Decision:**
  1. **Topic words:** for each review, the unigrams in its product's title, minus scikit-learn's English stop words, that also appear in the review's text. Both are tokenized with the refit model's text analyzer. A product with no title has no topic words.
  2. **Cue weight:** each topic word's weight in the refit model's text vectorizer, learned from training only. Words outside that vocabulary don't count.
  3. **Conflict:** a review is a conflict review if it's positive and has a topic word with weight ≤ −2, or if it's negative and has a topic word with weight ≥ +2. The cutoff of 2 is my judgment, from a training-only look. At 1, the group includes weights too weak to show the model leans on the word. At 3, general words like "use" and "easy" take over and the group gets small.
  4. **Frozen before any test score:** the notebook prints, from training only, the conflict share and the most frequent conflict words in each direction. The rule and the cutoff don't change after that.
  5. **Score:** each model's error rate on conflict reviews and on the rest of the test split, at its tuned cutoff (D-025). The gap is conflict minus rest. Each gap gets a product-level bootstrap interval (1,000 draws, seed 345, as in D-025). DistilBERT uses the median-validation seed (section 9). Naive Bayes is reported too.
  6. **The comparison, fixed in advance:** the paired bootstrap difference, logistic regression's gap minus DistilBERT's, on the same draws. If its 95% interval sits above 0, that supports the idea that DistilBERT leans less on these words. If it includes 0, the check finds no difference. If it sits below 0, I report the opposite.
  7. **Directions:** I also report the two directions separately (positive reviews with a negative-weight topic word, and negative reviews with a positive-weight one), with each group's size.
  8. Nothing changes after this check. The models, cutoffs, rule, and cutoff of 2 stay as they are.
- **Adds to the text-only rule (Oct 25):** the notebook reads `parent_asin` and `title` from `meta_Health_and_Personal_Care.jsonl.gz`. Product titles only define analysis groups. No model ever sees them.
- **Options ruled out:**
  - the plan's strongest-weight word list (on training, it's opinion and negation words, so it tests a different idea)
  - words common in one class but weighted toward the other (on training, it picks up filler and contraction pieces like "product" and "don")
  - a hand-picked symptom list (no source to anchor which words count, and choosing them is the selection this entry is meant to prevent)
  - setting the rule or the cutoff after seeing test results
- **Consequences:**
  - The weights come from logistic regression, so a larger gap for it than for DistilBERT is partly built in. The report says so next to the result.
  - Conflict is defined by the label, so the conflict group's class mix differs from the rest's. The comparison between models still holds because every model is scored on the same groups. The direction-split results show each class on its own.
  - Product titles only hint at what a product is for. A word can be in a title without being the product's subject.
  - Section 1's claim widens from symptom words to words that name the product's subject, symptoms included.

## D-028: Adds to D-027: the weight of "pain", and a better example

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15)
- **Context:** D-027's context gives "pain" for a pain reliever as an example of a word its rule covers. Data check 12 (`data_checks/outputs/12_cue_conflict_options.txt`, training only) shows the refit model gives "pain" a weight of +1.70. That leans positive, and it's under D-027's cutoff of 2, so the rule never counts "pain".
- **Decision:** D-027's rule, cutoff, and reading rule stay the same. The report states:
  - "Pain" has a weight of +1.70, so the cue-conflict check doesn't count it.
  - D-027's example is "noise" and "sound" (weights −2.58 and −3.20 in data check 12). A positive review of a product with "noise" in its title, like a white-noise machine, uses them, and the rule counts them.
  - Section 1 uses the weight of "pain" as its example of a topic word that carries a sentiment weight, and it cites data check 12.
- **Options ruled out:**
  - editing D-027's text in place (the decisions file keeps its history)
  - lowering the cutoff so "pain" counts (changing the rule to fit one word is the selection D-027 rules out)
- **Consequences:** None for the test scoring. The check runs as D-027 says.

## D-029: DistilBERT's training recipe

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before any DistilBERT run on review data.
- **Context:** D-015 fixes DistilBERT's input. D-008 puts training in `scripts/train_distilbert.py`, which writes JSON to `results/distilbert/`. The plan (`project_direction_v5.md`, DistilBERT row) names learning rates 2e-5, 3e-5, and 5e-5, a weighted vs. unweighted loss comparison on a 100K training sample, epochs from a pilot, the best checkpoint by validation macro-F1, and 3 seeds on the full training split. The rest of the recipe isn't decided yet.
- **Decision:**
  1. **Model and input:** `distilbert-base-uncased`, `max_length` 256 (cell [24], D-015 item 4), keep the start, and pad each batch only to its longest review.
  2. **Optimizer:** AdamW, batch size 32, weight decay 0.1, a linear warmup over the first 6% of steps, then linear decay to 0. Mixed precision (bf16). Batch 32 is in Devlin et al.'s A.3 range, and it's the size data check 11 timed. The schedule and weight decay follow Liu et al. 2019 (RoBERTa, Appendix C, Table 10, GLUE column, and §5.1), a recipe for fine-tuning RoBERTa-large, not DistilBERT. The report says so.
  3. **Tuning sample:** 100,000 training reviews, sampled within each class to keep the training split's class ratio, seed 345. Validation scores every tuning run. Test stays out.
  4. **Tuning grid with the pilot built in:** 3 learning rates × 2 losses (unweighted, and class-weighted with `balanced` weights from the sample, as `class_weight="balanced"` computes them), 4 epochs each. Devlin et al. A.3 tops out at 4. Validation macro-F1 at 0.5 is scored after every epoch. The winner is the learning rate, loss, and epoch count with the highest score. At 0.5 matches how the search scored logistic regression. A tie goes to the fewer epochs, then the smaller learning rate.
  5. **Final runs:** the winning learning rate and loss, trained on the full training split for the winning number of epochs, with seeds 345, 346, and 347. Each run keeps the epoch with the best validation macro-F1.
  6. **Saved outputs:** for each final seed, validation and test P(positive) rounded to 6 decimals, in the split file's row order, plus per-epoch validation scores and run times. Tuning runs save validation scores only. The script writes test probabilities without scoring them. The notebook scores test once every model is final.
  7. **Thresholds and analysis seed:** each seed's cutoff comes from D-025's rule. Error analysis, McNemar's test, and the D-027 check use the seed with the median validation macro-F1 (outline §9).
  8. **Reproducibility:** seeds fixed for Python, NumPy, and PyTorch. GPU kernels aren't bit-for-bit deterministic, so reruns can differ slightly. The README says so.
- **Options ruled out:**
  - a separate pilot before the grid (each 4-epoch tuning run already shows how the score changes by epoch)
  - tuning on the full training split (6 runs × 4 epochs at about 10 minutes per epoch, data check 11, is about 4 hours for tuning alone)
  - choosing anything with test scores
- **Consequences:** Validation picks the learning rate, loss, epochs, checkpoint, and cutoff, so validation scores flatter DistilBERT a little (as D-009 already notes). Only the test score is unbiased.

## D-030: What the first test cell prints

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before any test label was read.
- **Context:** D-009 item 11 and D-025 item 3 ask for a `classification_report` at 0.5 and at the tuned cutoff for every model. D-029 item 7 puts the error analysis and the paired tests on DistilBERT's median-validation seed, which is 345 (notebook cell [40]). Some details of the first test cell aren't covered yet: the majority baseline, its 0/0 precision, how many DistilBERT seeds get full reports, and which cutoff the confusion matrices use. I fix them here so the test scores can't shape them.
- **Decision:**
  1. **Majority baseline:** `DummyClassifier(strategy="most_frequent")` fit on the training split. It gives every review the same P(positive), so a cutoff can't change its predictions. It gets one report, not two.
  2. **`zero_division=0`:** the majority baseline never predicts negative, so its negative precision is 0/0. scikit-learn 1.9.1's default, `"warn"`, already acts as 0 and adds a warning. Setting 0 gives the same numbers without the warning, and it matches how cross-validation scored the baseline (cell [26], macro-F1 0.4396).
  3. **DistilBERT:** full reports and the confusion matrix for seed 345 only. Seeds 346 and 347 get their test macro-F1 in the headline table, as the 3-seed mean and range.
  4. **Reports:** `classification_report(digits=4)` with class names, at 0.5 and at each model's cutoff from `tuned_cutoffs`.
  5. **Confusion matrices:** at the tuned cutoff only, since the headline uses it (D-025 item 3). Each cell shows the count and its share of the true class (`normalize="true"`). The 0.5 results are in the reports.
  6. **Nothing feeds back.** No model, cutoff, or seed changes after this cell runs.
- **Options ruled out:**
  - full reports for all 3 seeds (seven extra reports, and D-029 item 7 already picks the seed to analyze)
  - confusion matrices at both cutoffs (the reports already show 0.5)
  - leaving `zero_division` at `"warn"` (same numbers, plus a warning in the output)
- **Consequences:** The report's results section shows 7 reports (majority 1, Naive Bayes 2, logistic regression 2, DistilBERT seed 345 2) and 4 confusion matrices.

## D-031: The headline table and figure 8

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written after the first test cell (D-030) and before any interval, ROC-AUC, or seed 346 and 347 test score was computed.
- **Context:** The outline's results section puts each model's test macro-F1 in a headline table and in figure 8, with product-level bootstrap intervals, ROC-AUC, the tuning budget, DistilBERT's 3-seed mean and spread, and Lisa's two Canvas baselines as reference points. D-029 item 7 fixes seed 345 as the seed to analyze. The details below aren't fixed anywhere yet.
- **Decision:**
  1. **Headline score:** test macro-F1 at each model's tuned cutoff (D-025 item 3). Macro-F1 at 0.5 sits in its own column.
  2. **Intervals:** the same method as D-025 item 1, on test: 1,000 draws of whole test products with replacement, seed 345, 2.5th to 97.5th percentiles. Every model uses the same draws, so the paired comparisons in the next cell can reuse them.
  3. **ROC-AUC:** `roc_auc_score` on each model's test P(positive), with no interval. It checks whether the ranking holds without a cutoff. The majority baseline gives every review the same probability, so its ROC-AUC is 0.5.
  4. **DistilBERT's seeds:** seeds 346 and 347 get scored on test at their own tuned cutoffs (notebook cell [40]). The table shows seed 345's row, plus the mean and the range (lowest to highest) of the 3 seeds. I use the range, not a standard deviation, because a standard deviation from 3 values says little. That's my judgment.
  5. **Tuning budget column:** majority, none. Naive Bayes, 80 settings × 5 folds on 406,429 reviews. Logistic regression, 60 settings × 5 folds on 406,429 reviews. DistilBERT, 6 runs × 4 epochs on a 100,000-review sample, then 3 seeds on the 361,271 training reviews.
  6. **Lisa's baselines:** two reference rows under the models, with only their macro-F1 (0.8909 basic, 0.9479 advanced) and the note "different test set, 91,435 reviews". I don't rank my models against them. (Changed by D-046: the notebook now states the comparison with the advanced baseline.)
  7. **Figure 8:** each model's test macro-F1 as a dot with its interval as a line, on an axis zoomed to the models' range. Lisa's two baselines are dashed reference lines labeled "different test set". The majority baseline (0.4395) stays in the table and the caption, off the zoomed axis. The title says what the figure shows, not a conclusion.
  8. **Nothing feeds back.** No model, cutoff, or seed changes after this cell runs.
- **Options ruled out:**
  - horizontal bars, as the outline first planned (a bar has to start at 0 to be honest, and at full scale the gaps between 0.93 and 0.97 disappear. A dot with an interval can use a zoomed axis.)
  - intervals for ROC-AUC (it's a secondary check, and macro-F1 is the headline)
  - choosing the reported seed by test score (D-029 item 7)
- **Consequences:** The headline table has 4 model rows and 2 reference rows. The next cell (paired bootstrap and McNemar) reuses this cell's draws.

## D-032: The paired comparisons

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written after the headline cell (D-031) and before any paired difference or McNemar count was computed.
- **Context:** The report compares two steps only: Naive Bayes vs. logistic regression, and logistic regression vs. DistilBERT. The headline cell (notebook cell [43]) already scores every model on the same 1,000 draws of test products. Dror et al. 2018 (§3.2.2, pp. 1386 to 1387) describe McNemar's test for "paired nominal observations (binary labels)" and the paired bootstrap. They also warn (§5, pp. 1389 to 1390) that these tests assume "independent and identically distributed" samples, which "is rarely true in NLP setups." My reviews are grouped by product, so that warning applies here.
- **Decision:**
  1. **Two comparisons:** Naive Bayes vs. logistic regression, and logistic regression vs. DistilBERT seed 345 (D-029 item 7). All predictions use each model's tuned cutoff (D-025 item 3).
  2. **Main test, the paired product bootstrap:** for each of the headline cell's 1,000 draws, the second model's macro-F1 minus the first's. I report the observed gap, the 2.5th to 97.5th percentiles of the 1,000 differences, and the share of draws where the second model doesn't beat the first.
  3. **Reading rule, fixed now:** a gap holds up if its 95% paired interval excludes 0. With two comparisons, I also check the 1.25th to 98.75th percentiles (a Bonferroni correction for 2 tests). If the two readings disagree, the report says so.
  4. **McNemar's test, secondary:** the exact form, a two-sided binomial test on the reviews where exactly one model is right (`scipy.stats.binomtest`, p = 0.5). Dror et al. call McNemar's test a special case of the sign test, and the exact form needs no large-sample approximation. I report both disagreement counts and the p-value, and print p-values below 0.0001 as "< 0.0001".
  5. **McNemar's limits, stated beside it:** it treats every review as independent, and it tests the error rate, not macro-F1. The paired bootstrap handles both, which is why it's the main test.
  6. **Nothing feeds back.** No model, cutoff, or seed changes after this cell runs.
- **Options ruled out:**
  - all six model pairs (the report's argument needs only the two steps)
  - McNemar's chi-squared form (with this many disagreements it should give nearly the same answer, but the exact form needs no approximation)
  - a review-level bootstrap (reviews of one product aren't independent, which is the reason for the product-level intervals in D-031)
- **Consequences:** The results section gets one small table with two rows, and the limits section repeats McNemar's independence assumption.

## D-033: Length thirds and the author check on test

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written after the paired comparisons (D-032) and before any test review was scored by length or by author.
- **Context:** The outline's results section asks for each model's macro-F1 by length third, with cut points from training, and for test reviews by unseen vs. seen author (D-023, notebook cell [33]). D-015's consequences say the length thirds check whether truncation hurts DistilBERT. D-027 already fixes the cue-conflict check, so this entry doesn't cover it.
- **Decision:**
  1. **Length measure:** DistilBERT tokens, counted the way notebook cell [24] counts them (title and text joined, no truncation, `[CLS]` and `[SEP]` included). The question is about truncation at 256 tokens, so the measure is the one DistilBERT truncates by.
  2. **Cut points:** the 1/3 and 2/3 quantiles of `train_token_counts` (cell [24], training only). A test review goes in the short third at or below the first cut, the long third above the second, and the middle third otherwise. Token counts are whole numbers, so the thirds won't be exactly equal on test. The notebook prints each third's size and how many of its reviews DistilBERT truncated.
  3. **Author groups:** unseen (the author has no training review) and seen (at least one), from cell [33]'s lookup. Each group's size, negative share, and median token count print beside its scores.
  4. **Models and score:** Naive Bayes, logistic regression, and DistilBERT seed 345, at their tuned cutoffs. Macro-F1 in each group, with a product-level interval from the headline cell's 1,000 draws (notebook cell [43]), counting only the group's reviews in each drawn product. The majority baseline is left out, since its macro-F1 barely depends on the group.
  5. **Gaps between groups:** long third minus short third, and seen minus unseen, for each model, with a 95% interval from the same draws. A gap holds up if its interval excludes 0.
  6. **What a gap can't show:** the groups differ in more than length or authorship (class mix, product type, and how much a reviewer writes). A gap describes these test reviews. It doesn't show that length or overlap caused it. A match is phrased as "no sign of a difference, within an interval of" its width, not "no difference."
  7. **Three cells:** length thirds, the author check, and the cue-conflict check (D-027) each get their own cell, heading, and commit. One scratch test covers all three.
  8. **Nothing feeds back.** No model, cutoff, or seed changes after these cells run.
- **Options ruled out:**
  - word or character counts (they don't line up with where DistilBERT truncates)
  - cut points from test lengths (D-015's rule: data-dependent settings come from training)
  - error rate as the score here (unlike the cue-conflict groups, these groups hold both classes, so macro-F1 works and matches the headline)
  - comparing seen-author reviews with the whole test set (93% of test reviews have unseen authors, so the comparison would show almost nothing)
- **Consequences:** At 256 tokens, cell [24] shows 1.5% of training reviews get truncated, so nearly all truncated test reviews fall in the long third, but most of the long third isn't truncated. The report says that next to the long-third result.

## D-034: Fills in D-017 and D-019: the bonus model's threshold ties, confidence, uncertainty cutoff, and last quarter

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before any post-2015 label is read for scoring.
- **Fills in:** D-017 item 4 (no tie rule for the frozen threshold), D-019 items 1 and 4 (how confidence and the uncertainty cutoff work when the threshold isn't 0.5), and D-018 item 4 (which quarter is the last full one). The bonus data cell shows the latest review is dated Sep 11, 2023.
- **Decision:**
  1. **Threshold ties:** D-025's rule. The candidates are the distinct out-of-fold probabilities, and a tie goes to the cutoff closest to 0.5 (the same code as notebook cell [37]).
  2. **Confidence:** the probability of the class the model chose at the frozen threshold: P(positive) when it predicts positive, 1 − P(positive) when it predicts negative. When the threshold isn't 0.5, a prediction near the threshold can have a confidence below 0.5. I keep that as is, since it marks exactly the reviews the model is least sure of.
  3. **Uncertainty cutoff:** a review is uncertain when its confidence is below the cutoff. The candidates are the distinct out-of-fold confidences. I take the one whose uncertain share is closest to the out-of-fold error rate, and the lower cutoff if two are equally close. Ties in the confidences mean the two rates can't always match exactly. The notebook prints both.
  4. **ECE bins:** 10 equal-width bins over [0, 1] (D-019 item 1), so the bins stay the same whatever the threshold. Bins below the lowest confidence stay empty and add nothing. Unverified against Ovadia et al. 2019's exact binning until I read the paper before the per-quarter cell.
  5. **Last full quarter:** the quarter that holds the latest review is dropped, because the data stops partway through it. With the latest review on Sep 11, 2023, the quarters run 2016Q1 to 2023Q2.
  6. **No layout swap for the bonus model.** D-024's swap was a one-time answer to Lisa's question about the core model. The bonus pick stays the one-standard-error pick.
- **Options ruled out:**
  - confidence as max(P, 1 − P) (it ignores the frozen threshold, so it can call a review confident in a class the model didn't choose)
  - ECE bins over [0.5, 1] (they only fit a threshold of 0.5)
  - keeping 2023Q3 (about two and a half months of data, cut off mid-quarter)
- **Consequences:** The bonus pick cell prints the threshold, the uncertainty cutoff, and both rates. The per-quarter cell uses 2016Q1 to 2023Q2.

## D-035: Adds to D-019 and D-034: the per-quarter scores, checked against Ovadia et al. 2019, and the "received this" recount

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before any post-2015 label is read for scoring.
- **Context:** D-034 item 4 left ECE's bins unverified until I read Ovadia et al. 2019. Their §3 (checked Dec 15, arXiv 1906.02530 PDF) defines ECE over S buckets, with confidence as the probability of the argmax class. They give no bin count, and they note that quantile bins keep the estimation error about equal across bins, while unequal bin sizes make it vary. Their Brier score (eq. 1) averages the squared error over the classes. The outline also asks the notebook to recompute data check 07's "received this" shift on cleaned train + validation reviews, never test.
- **Decision:**
  1. **Confidence:** D-034 item 2 stays. Ovadia et al. take the argmax class, which matches a threshold of 0.5. My bonus model's frozen threshold is 0.425, so I use the class it chose. The report says so.
  2. **Brier score:** the mean of (P(positive) − label)² (`brier_score_loss`). For two classes, Ovadia et al.'s per-class average equals this exactly, because both classes' squared errors are the same.
  3. **ECE bins:** D-034's 10 equal-width bins over [0, 1] stay. Most confidences sit near 1, so most reviews land in the top bins, and Ovadia et al.'s point about unequal bin sizes applies. The report says so, and ECE is secondary to macro-F1, ROC-AUC, and the Brier score here.
  4. **Intervals:** for each quarter and product group, 1,000 draws of that quarter's products with replacement, seed 345, 2.5th to 97.5th percentiles. Macro-F1, mean confidence, the Brier score, and ECE come from per-product sums, as in cell [36]. ROC-AUC gets each draw's value from `roc_auc_score` with each review weighted by its product's draw count.
  5. **Figure 12:** two panels on one shared quarter axis, macro-F1 above and mean confidence below, one line each for unseen and seen products, with interval bands. A dashed line marks 2016Q4 (Amazon's Oct 3, 2016 ban on incentivized reviews), labeled as timing, not cause. The title says what it shows.
  6. **"Received this":** a review counts if its title + text, lowercased and split into words with data check 07's word pattern, has "received" followed by "this". By year on cleaned train + validation reviews: the count and the positive share with a product-level interval, next to each year's overall positive share (cell [32]). This becomes figure 12.
  7. **Nothing feeds back.** The bonus model, threshold, and uncertainty cutoff stay frozen.
- **Options ruled out:**
  - switching ECE to quantile bins now (it would change a Decided entry after the fact. The report notes the drawback instead.)
  - ROC-AUC without intervals (D-019 item 2 asks for intervals on each quarter's numbers)
  - the "received this" recount on test reviews (the bonus never touches test)
- **Consequences:** The per-quarter cell prints a table per product group and draws figure 12. A second cell recounts "received this" and draws figure 13.

## D-036: Adds to D-019: the DDM details

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before DDM runs on any post-2015 review.
- **Context:** D-019 items 3 to 5 set what DDM (the Drift Detection Method, Gama et al. 2004) watches and how "warns before" gets judged. They leave four details open: the exact inequalities, which point counts as a run's warning point when the warning level comes and goes, what happens after a drift, and how I check my code without `river`. I checked the rule against the paper's section 3 (p. 289, read Dec 15). river's DDM code (`river/drift/binary/ddm.py`) differs from the paper in its inequalities, so I follow the paper.
- **Decision:**
  1. **The rule, as the paper states it (p. 289).** After each review i, p_i is the running error (or uncertain) rate and s_i = sqrt(p_i(1 − p_i)/i). Once i > 30 (the paper's condition for the normal approximation), p_min and s_min update when p_i + s_i is lower than p_min + s_min. The warning level is reached if p_i + s_i ≥ p_min + 2·s_min, and the drift level if p_i + s_i ≥ p_min + 3·s_min. river's code uses ≤ for the update and > for the levels. The scratch test counts how often exact ties happen, to show whether that difference matters here.
  2. **A run's warning point** is the review where the warning level started, without dropping back, before the run first reached the drift level. That's the paper's k_w, where its new context starts (p. 289). The paper treats a warning followed by a decrease as a false alarm, so a warning that drops back before any drift doesn't count. The report lists the first such warning too.
  3. **One detection per run.** The model stays frozen (D-017), so the question is when errors first rose. DDM stops at the first drift and doesn't reset.
  4. **The stream:** the unseen-product reviews scored in the per-quarter cell (2016Q1 to 2023Q2), in time order, ties broken by `review_id` (D-019 item 3).
  5. **Checks without `river`:** a short hand-worked stream where I compute each step on paper, and a synthetic stream with a known change (5% errors, then 20%), where the warning has to come after the change.
- **Options ruled out:**
  - first warning, even if it drops back (the paper treats those as false alarms)
  - river's inequalities (the paper is the source, and river's docs also write ≥)
  - resetting after a drift (it would only matter for a second drift, and D-019 asks about the first)
- **Consequences:** The DDM cell reports, for each run: the warning point and drift point (review number, date, and quarter), plus any earlier warning that dropped back, and D-019's outcome.

## D-037: Replaces D-036 item 1's start: DDM starts from the through-2015 out-of-fold stream

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written after the D-036 scratch run, before any other DDM rule was run.
- **Context:** Under D-036, both DDM runs reached the drift level in early 2016. The error run set p_min = 0.0154 and s_min = 0.0153 at review 65 (1 error in 65) and drifted at review 68 (3 errors in 68, a rate of 0.0441), while the 2016Q1 error rate was 0.0265, below the through-2015 out-of-fold rate (0.0397). The uncertain run failed the same way at review 954. Gama et al. 2004 (p. 289) assume a learner whose error falls as it sees more examples, so p_min keeps tracking a better model. My model is frozen, so its p_min came from the luckiest early stretch of 30 to 65 reviews. The per-quarter rates do rise (errors from 0.0265 in 2016Q1 to 0.06 to 0.07 in 2022), so the question has an answer the D-036 setup can't reach.
- **Decision:**
  1. **One stream per run:** the 59,916 through-2015 out-of-fold reviews (D-017 item 4), then the 266,074 unseen-product reviews from 2016 on, in the order D-036 item 4 sets. A review counts as an error if it's wrong at the frozen threshold, and as uncertain if its confidence is below the uncertainty cutoff, in both parts.
  2. **The minimum starts after the out-of-fold part.** D-036 item 1 waits for 30 reviews. Here p_min and s_min first get set at the first 2016 review, from the running rate over all the out-of-fold reviews plus that one review, and update after that by the paper's rule. The warning and drift levels are checked from the first 2016 review on. At that point s_i is about 0.0008, so a short lucky stretch can't set the bar.
  3. **Order of the out-of-fold part doesn't matter.** Nothing is checked or updated inside it, and the running rate at its end is the same in any order.
  4. **D-036 items 2 to 5 stay:** the warning point is the start of the unbroken warning streak before the first drift, DDM stops at the first drift, and the checks stay. Review numbers in the report count from Jan 1, 2016.
  5. **The report shows the D-036 result too,** as the reason for this change, with its numbers.
- **Options ruled out:**
  - a longer warm-up inside 2016, like 1,000 reviews (the number would be arbitrary, and 2016's rate would still be noisy)
  - keeping D-036 as it ran (it answers nothing about the drop the per-quarter table shows)
  - trying several rules and keeping the one that reads best (the choosing after the fact D-019 was written to prevent)
- **Consequences:** Both runs start from the same base rate (0.0397, by D-019 item 4's cutoff). The running rate carries 59,916 reviews from before 2016, so DDM reacts more slowly than it would on 2016 data alone. The report says so next to the warning dates.

## D-038: Adds to D-020: how the error sheet is kept and counted

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before the sampling cell runs, so no error in the sample has been seen.
- **Context:** D-020 fixes the sample and the tags. It leaves three things open:
  - Item 5 allows an optional second tag, but item 7 reports counts "out of 40", which only adds up if each review counts once.
  - Item 3 lets a review both models got wrong be drawn for both, but nothing says how the report shows that.
  - D-020 doesn't say where my tags go or how the notebook reads them back.
- **Decision:**
  1. **Two files from the sampling cell, both in the git-ignored `data/` folder.** `data/error_sheet.csv` holds one row per sampled review: `review_id`, its DistilBERT token count, the true label, the title, the text, and empty `main_tag`, `second_tag`, and `notes` columns. `data/error_key.csv` holds `review_id` and one yes/no column per model saying which samples include the review. The sheet doesn't name a model, and the sampling cell prints counts only, no review text.
  2. **I tag in a copy, `data/error_tags.csv`.** That way rerunning the sampling cell can't overwrite my tags. The sampling cell writes the same sheet on every run, because the seed fixes the draw.
  3. **Main tags give the counts.** Each model's main-tag counts add up to 40. Second tags get their own count per model, and the report keeps them apart from the main counts.
  4. **The counting cell checks the tags before it counts.** It checks that every row has a main tag from D-020's list (or a tag marked as added under D-020 item 6), that the second tag, if present, comes from the same list and differs from the main tag, and that the review IDs match the key exactly. It stops with an error if any check fails.
  5. **Shared reviews:** the report says how many reviews both samples share, next to the counts. A shared review counts once for each model, as D-020 item 3 says.
- **Options ruled out:**
  - counting main and second tags together (a model's counts would go over 40, and a review with two tags would weigh double)
  - tagging in the sheet the cell writes (a rerun would wipe the tags)
  - dropping shared reviews from one model's sample (it would change D-020's draw after the fact)
- **Consequences:** The counts by tag come from `data/error_tags.csv` and `data/error_key.csv`, so the counting cell can't run until the tagging is done. Neither file goes in the repo (D-008), because both quote or point to reviews.

## D-039: Adds to D-021: the details of the IG examples, the deletion check, and figure 9

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before any IG score or deletion result has been computed. Figure 9's scratch run came first: item 9 records the display choices it used, and the weights themselves don't depend on them.
- **Context:** D-021 fixes the method. A check on one training review (Captum 0.9.0, transformers 5.19.0) showed that its fallback route works: DistilBERT takes word embeddings directly (`inputs_embeds`) and gives the same logits as from token IDs, while `[PAD]`'s embedding isn't zero, so `LayerIntegratedGradients` can't give the zero baseline. D-021 still leaves open what a "word" is, how the 10% rounds, what happens past the 256-token cut, which class counts as predicted, what "largest" means, the draw order, and how figure 9 looks. It also doesn't say that the two models' scores differ in unit and in decision point.
- **Decision:**
  1. **A word is one of the tokenizer's words** (`word_ids()` from the fast tokenizer), so a punctuation mark counts as a word. `[CLS]` and `[SEP]` aren't words. Deleting a word replaces its characters (from the tokenizer's offsets) with a space, so its neighbors don't merge, and then the review is re-tokenized with the same 256-token cut.
  2. **10% rounds down,** with at least 1 word.
  3. **Only words inside the first 256 tokens can be deleted,** because IG scores nothing past the cut. The top-scored and the random deletions draw from the same words.
  4. **The predicted class is the one at the tuned cutoff** (0.521745 for seed 345), as in the headline. "Toward the predicted class" means the highest word scores for a positive prediction and the lowest for a negative one, whatever their sign. The drop is P(predicted class) from the softmax before deletion minus after.
  5. **"Largest" means largest in absolute value,** shown with its sign, for both models. Logistic regression's contributions are weight times feature value, for the features present in the review.
  6. **Draw order.** The 12 examples come from `default_rng(345)`: 4 both models got right, then 4 only logistic regression got wrong, then 4 only DistilBERT got wrong, each at its tuned cutoff. The deletion check uses a fresh `default_rng(345)`: first the 500 reviews, then the 5 random deletions for each review, in the order the reviews were drawn. So the two cells don't depend on each other.
  7. **Features and words are different units.** Logistic regression's title and text features are separate, and some are 2-word phrases. DistilBERT's scores are per word. The report labels the two lists "features" and "words" and doesn't present them as the same unit.
  8. **The decision point isn't 0.** The tuned cutoffs put logistic regression's decision at log-odds ln(0.399788 / 0.600212) and DistilBERT's at ln(0.521745 / 0.478255). The notebook prints both. The example table shows each review's log-odds next to its model's decision point, so a positive total that still gets called negative is visible.
  9. **Figure 9:** the final logistic regression's (fit on training only, cell [35]) 15 most negative and 15 most positive weights, in two panels on one shared x-range, labeled "title:" or "text:". 15 is my judgment: enough to show a pattern and still readable. The report calls them weights on TF-IDF features, not importance: a weight is the change in log-odds per unit of TF-IDF value, so a rare feature can have a large weight and still decide few reviews.
- **Options ruled out:**
  - whitespace words for deletion (IG scores tokens, and the tokenizer's words map to them exactly)
  - deleting words past the 256-token cut (they have no score, so neither deletion could fairly pick them)
  - the class at 0.5 as the predicted class (the headline uses the tuned cutoff)
  - one random generator shared across both cells (rerunning one cell would change the other's draws)
  - ranking weights by size times how often the feature appears (it mixes two questions, and the plain weight is what the model stores)
- **Consequences:** the report states the word definition, the rounding, and the 256-token rule next to the deletion result, and shows both decision points next to the examples.

## D-040: Adds to D-006: titles that name a star rating

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written after the test scoring and the bonus were final, so nothing here changes a model, a cutoff, or a frozen bonus rule.
- **Context:** The strongest weight in figure 9 is `title: two stars` (−21.54), and `title: one star` is in the top 15 too. To check it, I counted training reviews whose whole title names a star rating, across all years. That read titles and labels after 2015, outside D-002's through-2015 rule for exploration, so it's disclosed here. On the training split:
  - 47,502 reviews (13.15%) have a title of "one star", "two stars", "four stars", or "five stars". The labels follow the title almost exactly: 16 of 33,884 "five stars" reviews are negative, and 6 of 2,531 "two stars" reviews are positive.
  - These titles appear almost only from 2014 to 2018 (23.9% of 2014's training reviews, 34.9% of 2015's, and 23.0% of 2018's). Before 2014 they're under 0.3% of each year, and from 2019 on about 0.01%.
  - So part of every model's test score may come from reviews whose title restates the rating. The bonus model learned this cue on reviews through 2015, and the cue nearly disappears in 2019, around when its per-quarter macro-F1 drops and both DDM runs warn (Nov 2018). That's a rival explanation to a change in how people write, and it's timing only.
- **Decision:**
  1. **A star-name title** is a title that, stripped and lowercased, is exactly "one star", "two stars", "three stars", "four stars", or "five stars". Titles that only contain these words don't count.
  2. **Per year, on train + validation:** the count and share of star-name titles (like D-022's per-year negative share), and on training only, how often the title's stars agree with the label.
  3. **On test:** each core model's macro-F1 at its tuned cutoff on star-name-title reviews and on the rest, with product-level intervals from the headline cell's draws (cell [43]), and the share of test reviews with a star-name title.
  4. **On the bonus:** the per-quarter macro-F1 for unseen products recomputed without star-name-title reviews, next to the original line. If the drop after 2018Q3 mostly goes away, the cue's disappearance explains much of it. If it stays, it doesn't. Either way it's described as timing, not proven cause.
  5. **Nothing gets refit or rescored for the headline.** The models, cutoffs, headline table, and D-019 outcome stay as they are. These numbers sit next to them as a check.
  6. **Where the titles come from stays unverified.** They may be titles Amazon filled in from the star rating, but I have no source for that. The report says only what the data shows unless I find one.
- **Options ruled out:**
  - dropping star-name-title reviews and retraining (it would change the models after the test scoring, which D-006 rules out)
  - leaving it out of the report (it bears on both the headline and the bonus)
  - counting titles that contain the words anywhere ("five stars, works great") (a looser rule needs its own checks, and the exact rule already covers 13% of training)
- **Consequences:** one new cell after figure 9. Section 15 (Limits) discloses the post-2015 read. Sections 10 and 13 cite the with/without numbers next to the headline and the bonus.

## D-041: Adds to D-039: IG and the deletion check run DistilBERT in float32

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written after the IG examples' scratch run and before the deletion check has run.
- **Context:** `scripts/train_distilbert.py` scores reviews under bfloat16 autocast (`predict_positive`, line 78), so the saved test probabilities the headline uses come from bfloat16. bfloat16 keeps about 3 significant digits. IG needs gradients, and I run it in float32, the model's stored precision. On the 12 IG example reviews, rerunning the script's own `predict_positive` reproduces the saved probabilities exactly, while float32 differs from them by up to 0.0040. The call at the tuned cutoff is the same for all 12. D-039 item 4 says the deletion check uses "the class at the tuned cutoff, as in the headline", but it doesn't say in which precision. On 500 reviews, a review close to the cutoff could get a different call in each one.
- **Decision:**
  1. **IG and the deletion check run the seed-345 model in float32,** with no autocast, for every forward pass: the IG path, the probability before deletion, and the probability after it. That way the deletion check tests IG against the same model IG explained. Computing the gradients in bfloat16 would also make the completeness check less exact. That last point is my judgment from bfloat16's precision, not something I tested.
  2. **The 12 examples keep their groups from the headline calls** (D-039 item 6), because the groups describe the headline's errors. The IG cell prints the largest gap between float32 and the saved P(positive) on the 12 reviews, and how many of them get a different call in float32.
  3. **The deletion check's predicted class comes from the float32 probability before deletion,** at the tuned cutoff (0.521745). That cutoff was tuned on bfloat16 validation probabilities (cell [40]). The cell prints how many of the 500 reviews get a different call than in the headline, and the largest probability gap.
  4. **Nothing earlier changes.** The headline, the cutoffs, the error sample, and the bonus all stay on the saved bfloat16 probabilities.
- **Options ruled out:**
  - IG in bfloat16 (less exact gradients and completeness, my judgment)
  - bfloat16 probabilities for the deletion check with float32 IG (it would test IG's word scores against a slightly different model)
  - rescoring the headline in float32 (it would change results after the test scoring, which D-006 rules out)
- **Consequences:** the IG and deletion cells print the precision gap and the changed-call counts. The report says that the headline used bfloat16 and that §10 used float32, with the largest gap.

## D-042: Adds to D-039: which words the deletion check can delete, and ties

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before the deletion check has run.
- **Context:** D-021 item 6 deletes "10% of the review's words", and D-039 item 3 lets only words inside the first 256 tokens be deleted. Three details are still open. For a review past the cut, "the review's words" could mean all its words or only the ones IG scored. A word can be cut in half by the 256-token limit: its first pieces are inside the cut and get a score, and its later pieces don't. And two words can tie on IG score.
- **Decision:**
  1. **The 10% counts the eligible words,** the words the deletion can draw from, not every word in the review. For a review under the cut, that's every word.
  2. **A word cut in half by the 256-token limit isn't eligible.** Its score covers only its first pieces, and deleting only those would leave a fragment behind. It's the same reason D-039 item 3 excludes words past the cut. My judgment.
  3. **Ties go to the earlier word in the review** (a stable sort on the IG scores), so the pick is the same on every run. My judgment.
- **Options ruled out:**
  - 10% of all the review's words (for a long review it could ask for more words than IG scored)
  - deleting the kept pieces of a cut word (it leaves a fragment, and its score is partial)
  - random tie-breaking (it would add a draw D-039 item 6 doesn't list)
- **Consequences:** the deletion cell prints how many reviews reach the cut and how many cut words it excludes, next to the word definition, the rounding, and the 256-token rule (D-039).

## D-043: Adds to D-020 and D-038: an added tag, praise conflict

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written during the blind tagging, before any tag has been counted.
- **Context:** While tagging the error sheet, I kept seeing negative reviews that use a praise or quality phrase without praising the product, like "expected better quality." D-020's tags don't cover them. `cue conflict` covers "a problem or symptom word" in a review with the other label, not a praise word. D-020 item 6 allows a tag added during tagging, marked as added with its date, and D-038 item 4 lets the counting cell accept it. Neither says how the mark is kept.
- **Decision:**
  1. **The added tag is `praise conflict`.** Use it when a praise or quality word or phrase appears in a negative review as a wish, an expectation, or part of a complaint, not as the reviewer's verdict. Examples: "expected better quality," "would be great if it worked."
  2. **It's the mirror of `cue conflict`, which stays as D-020 wrote it.** Changing an existing definition after tagging started would mix two meanings in one count.
  3. **The mark lives here and in the counting cell, not in the sheet.** The sheet holds the plain tag. The counting cell lists `praise conflict` as added on 2026-12-15, apart from D-020's tags, and the report says it was added during tagging.
  4. **I re-check every row I tagged before this entry** and change its main or second tag to `praise conflict` where it fits better. Otherwise the tag could only appear in later rows, and its count would come out low. The sheet still hides which model made each error.
- **Options ruled out:**
  - widening `cue conflict` to cover praise words (it would change a D-020 tag after tagging started)
  - writing the date into every tagged row (clutter, and easy to mistype)
  - using the tag only from here on (it would undercount the rows tagged before it)
- **Consequences:** the counting cell accepts `praise conflict` and prints it as an added tag. The report's error section names it as added during tagging, with its definition.

## D-044: Adds to D-020: how I pick the main tag, and three clarifications

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written during the blind tagging, before any tag has been counted.
- **Context:** Tagging the first rows showed four gaps in D-020. Neither D-020 nor D-038 says which tag is the main one when several fit, and the counts depend on it. `contrast` needs the label to follow the part after the turn, but some reviews turn toward a complaint and still carry a positive label (or the reverse), and no tag clearly covers them. `off-product` doesn't say how much shipping or price talk is enough. And the sheet gives each review's token count but not where the 256-token cut falls, so `truncation` can't be judged from it.
- **Decision:**
  1. **The main tag is the first tag that fits, in this order.** The next tag that also clearly fits is the second tag.
     1. `non-English`
     2. `little signal`
     3. `truncation`
     4. `off-product`
     5. `label noise`
     6. `contrast`
     7. `mixed`
     8. `negation`, `comparison`, `cue conflict`, `praise conflict` (D-043), `sarcasm`, in that order
     9. `unclear`

     The order is my judgment. Tags that make a review hard to judge at all come first (1 to 3). `off-product` comes before `label noise`, because stars given for shipping or price aren't noise about the product. `label noise` comes before the word-level tags, because if the stars contradict the words, no word fooled the model. Group 8 holds the specific traps. Their order only decides the rare review that fits two of them, and the other one still goes in the second tag.
  2. **A turn where the label follows the part before it is `mixed`.** Like "Loved the idea, but wish the rubber were softer" with a positive label. The review has real praise and real complaints, and the label went with the praise. `contrast` stays as D-020 wrote it.
  3. **`off-product` applies when the opinion is mainly about shipping, the seller, packaging, or price.** A passing mention next to an opinion of the product doesn't count.
  4. **For reviews over 256 tokens, the cut point is marked outside the sheet:** the last words DistilBERT reads, found with the tokenizer alone. No model output is used, so the tagging stays blind.
  5. **I re-check every row tagged before this entry** against items 1 to 3.
- **Options ruled out:**
  - picking the main tag by feel (two readings of the same review could count differently)
  - a new tag for turns where the label follows the part before (D-020's `mixed` already describes a label that depends on which part outweighs the other)
  - widening `contrast` to any review with a turn (it would change a D-020 tag after tagging started, and the proposal's contrast example has the verdict after the turn)
- **Consequences:** the report's error section gives the order and says the rules were clarified during tagging, before counting.

## D-045: How I measure what each model costs to run (bonus)

- **Date:** 2026-12-15
- **Status:** Decided (2026-12-15). Written before any timing under this protocol has run.
- **Context:** The bonus asks what each model costs to run. The report outline (section 13, Dec 14) fixes the frame: time each model on CPU, and DistilBERT on GPU too. Every model goes from raw title and text to a predicted label, so logistic regression's time includes its vectorizer and DistilBERT's includes its tokenizer. Size on disk includes the vectorizer's vocabulary, and a rough cloud cost covers 1 million reviews. `data_checks/11_distilbert_speed.py` doesn't meet that protocol: it times made-up token IDs, so it skips the tokenizer, and only on GPU. Still open are the thread counts, the precision, the sample, how the timing repeats, what counts as size on disk, and how my machine's timings turn into a cloud price.
- **Decision:**
  1. **Models:** Naive Bayes, logistic regression, and DistilBERT seed 345, the models in the headline. The majority baseline has nothing to run, so it's left out.
  2. **Reviews:** 2,000 test reviews drawn with `default_rng(345)`. Timing reads only their title and text, never their labels. 2,000 is my judgment: enough for steady timings, and short enough to run in minutes.
  3. **Hardware and threads:** every model on my CPU (AMD Ryzen 9 7950X, 16 cores), at 1 thread and at 16 threads, set for PyTorch with `torch.set_num_threads` and for NumPy and scikit-learn with `threadpoolctl`. DistilBERT also on my GPU (AMD Radeon RX 9070 XT). One thread gives a per-core comparison. Sixteen, one per core, is how I'd run it in practice. scikit-learn's prediction may barely use the extra threads, and the table shows that as measured. DistilBERT's tokenizer has its own thread pool, which neither setting reaches. I turn it off for the 1-thread run (`TOKENIZERS_PARALLELISM=false`), so that run uses one thread. At 16 threads it stays on with one thread per hardware thread (32 here), because the pool can't be resized once it starts. The cell prints the tokenizer's own time at both settings, so the report can show how much of DistilBERT's time it is.
  4. **Precision and batches:** DistilBERT on GPU uses bfloat16 autocast and batches of 128, as in `scripts/train_distilbert.py`, so the GPU timing matches how the headline was scored. On CPU it runs in float32, with the same batches. Naive Bayes and logistic regression take all 2,000 reviews in one call.
  5. **Timing:** one warm-up run, then the median of 5 timed runs with `time.perf_counter`, from the list of texts to the array of labels. GPU timing waits for the GPU to finish (`torch.cuda.synchronize`) before stopping the clock. The table gives reviews per second and the time for 1 million reviews.
  6. **Size on disk:** everything needed to go from raw text to a label. For Naive Bayes and logistic regression, that's the fitted pipeline saved with `joblib`, vocabulary included. For DistilBERT, that's the checkpoint folder plus the tokenizer's files. scikit-learn 1.9.1's vectorizers don't keep a list of dropped terms (I checked: a fitted `TfidfVectorizer` with `min_df=2` has only `vocabulary_` and `fixed_vocabulary_`), so the saved pipeline has nothing extra to strip. The table also gives peak GPU memory for DistilBERT. The GPU run (its timing and its memory) happens in a fresh Python process, `scripts/cost_gpu_run.py`, and the peak is `torch.cuda.max_memory_allocated` in that process. A new process has used no GPU memory yet, so the peak counts the weights, the activations, and the GPU math library's one-time workspace, whatever earlier cells did on the GPU.
  7. **Cloud cost per 1 million reviews:** my measured time for 1 million reviews times one provider's published on-demand hourly price, for one CPU instance with 16 vCPUs (paired with my 16-thread timing) and one single-GPU instance (paired with my GPU timing). The provider is AWS, my judgment: it publishes a price for each instance type. I record each instance's name, specs, region, price, the page, and the date I read it in `sources/sources.md`.
  8. **The cloud figure is rough, and the report says why:** it assumes the cloud machine runs as fast as mine. That's unverified. My GPU has no cloud equivalent, and a vCPU may be one thread of a core, not a whole core (unverified, to check on the provider's page). The report shows the figure as an order of magnitude next to that caveat, not as a quote.
  9. **No cost cuts.** 8-bit quantization, ONNX Runtime, and a shorter max length (plan v5) aren't tested. The report names them as untested under Limits.
- **Options ruled out:**
  - reusing `11_distilbert_speed.py` (it skips the tokenizer and the CPU)
  - only one thread count (one hides how each model scales, and many hides the per-core cost)
  - renting cloud machines to time on (cost and time before Dec 18)
  - bfloat16 on CPU (the headline used it only on GPU, and float32 is the model's stored precision)
  - the cost cuts (hours of work with no measured estimate, and the outline doesn't include them)
- **Consequences:** `threadpoolctl` (3.8.0) and `joblib` (1.6.0), installed now as scikit-learn dependencies, get pinned in `requirements.txt`, because the cell imports them directly. One timing cell in the bonus section, a cost table next to each model's test macro-F1, new rows in `sources/sources.md` for the price pages, and a Limits note on the cloud assumption and the untested cost cuts.

## D-046: Comparing with the advanced baseline, and the negative class in the headline (changes D-031)

- **Date:** 2026-12-17
- **Status:** Decided (2026-12-17). Written after the test scores were computed: cell [42] already prints every model's `classification_report`, negative-class F1 included. The metric below comes from the course feedback, not from those values, and every model gets it.
- **Context:** Sarath's Canvas announcement of Dec 17 (`course_guidance.md`, "Extra credit announcement") offers up to 10 points of extra credit for beating the advanced baseline. It says macro-F1 matters most, that at least one more metric will count, and that the `classification_report` output is very important. D-031 item 6 shows Lisa's two baselines as reference rows and says "I don't rank my models against them." The announcement grades on that comparison, so the notebook should state it. It doesn't name the other metric. Lisa's baselines were scored on a different test set of 91,435 reviews, and I have only their macro-F1.
- **Decision:**
  1. **State the comparison (replaces the last sentence of D-031 item 6).** Under the headline table, cell [43] prints one line per model: whether its 95% product-level interval for test macro-F1 is entirely above, includes, or is entirely below the advanced baseline's 0.9479. The line says the test sets differ, so this is a rough comparison, not a head-to-head.
  2. **Second metric: negative-class F1** at each model's tuned cutoff, as a new column in the headline table, computed with `f1_score(..., pos_label=0)`. Negative is the minority class, and Lisa's Nov 11 feedback names negative-class F1 as the alternative to `f1_macro` for this imbalance (`course_guidance.md`, Proposal feedback).
  3. **Negative-class precision and recall next to it,** from `precision_score` and `recall_score` with `pos_label=0`, at the same cutoff. They show where the F1 comes from: recall is the share of negative reviews the model catches, and precision is the share of its negative calls that are right (so low precision means positive reviews called negative).
  4. **These three columns repeat cell [42].** Each equals the "negative" row of that model's `classification_report` at the tuned cutoff. Lisa's rows stay blank in them, because I have only her macro-F1.
  5. **No intervals for the three new columns.** They're secondary, like ROC-AUC (D-031 item 3), and macro-F1 stays the headline. That's my judgment.
  6. **Nothing else in D-031 changes.** The headline score, the intervals, figure 8, and "nothing feeds back" stay as decided.
- **Options ruled out:**
  - accuracy (the classes are imbalanced, so it rewards the majority class, which is why the course asks for `f1_macro`)
  - weighted-average F1 (it's weighted by class size, so the positive majority dominates it)
  - choosing the second metric by which one makes my models look best
  - PR-AUC (average precision) and MCC (Matthews correlation coefficient), which `classification_report` doesn't print and which would each need a source checked before tonight's full run. I name them under Limits as not reported.
- **Consequences:** Cell [43] changes (three columns and the comparison lines), so it has to go in before the full Restart and Run All. The scratch test checks that the three new columns equal the negative row of each tuned-cutoff report in cell [42]. The planned second-tagger entry becomes D-047. I later dropped the second-tagger plan (one person tagged, a limit the report's Limits section names), so there's no D-047.

## D-048: A data overview in section 2: star counts, products, and reviews per year (adds to D-006)

- **Date:** 2026-12-17
- **Status:** Decided (2026-12-17). Written after the test scores and the bonus scores were computed, before the cell exists or runs.
- **Context:** Section 2 describes the data with three numbers: 494,121 reviews, the first and last dates, and the 0.2154 negative share after 3-star reviews drop. It doesn't show how the stars split before that drop, how many products there are, or how the reviews spread over the years. The rubric's first criterion asks for a "clear and thorough description of dataset and methods" (`course_guidance.md`, Final report rubric). D-002 kept later years out of the counting so they couldn't shape the cleaning rules or the bonus. Every rule this overview could have shaped is now fixed and has run: cleaning (D-001, D-003, D-010), the split (D-013), and the bonus model with its frozen threshold (D-017 to D-019). The notebook also already prints counts for every year: reviews per year in the leftover check (D-005 item 1) and the negative share per year on training and validation (D-005 item 2).
- **Decision:**
  1. One new cell in section 2, right after the date cell, on the reviews as loaded (all 494,121, before any drop). It reads `rating`, `parent_asin`, and the review date only, never the title or text.
  2. A table of reviews by star rating, 1 to 5: the count, the share, and what happens to them (negative, dropped, or positive).
  3. The number of distinct products (`parent_asin`), since the brief describes the set as "around 60K products."
  4. A bar chart of reviews per year.
  5. Nothing in this cell feeds a model, a cleaning rule, a threshold, or the bonus. It only describes the data.
  6. Adds to D-006: the report says this cell was added after every test and bonus score was computed, though it appears before the cleaning section.
- **Options ruled out:**
  - leaving section 2 as it is (the description rests on three numbers)
  - review length here (the token-length table in section 6 already shows it for the training split, all years, at a median of 31 DistilBERT tokens)
  - the negative share per year here (it sits next to the bonus's quarter chart, as D-019's consequences plan)
- **Consequences:** Section 2 shows how much of the data comes after 2015 before the bonus relies on it. The cell appears before the cleaning section but was added last, so section 2's text says so (item 6). The cell reads no text, modifies nothing, and uses names no other cell uses (checked with the read check).

## D-049: Adds to D-046: Lisa's full classification reports, next to mine

- **Date:** 2026-12-17
- **Status:** Decided (2026-12-17). Written after the test scores were computed. It adds a comparison table and changes no model, cutoff, or score.
- **Context:** D-046 item 4 says I have only the macro-F1 of Lisa's two baselines, so her rows stay blank in the negative-class columns. That was wrong: her Project Baselines page on Canvas (read Dec 17) shows each baseline's full `classification_report` and a confusion matrix. Sarath's extra-credit announcement (Dec 17) says macro-F1 matters most and that "at least one more metric" will count, without naming it. Her advanced baseline's report: negative precision 0.9298, recall 0.9063, F1 0.9179; positive precision 0.9745, recall 0.9812, F1 0.9778; accuracy 0.9651; macro precision 0.9521, recall 0.9438, F1 0.9479; weighted precision 0.9648, recall 0.9651, F1 0.9649. Her basic baseline's: negative precision 0.8591, recall 0.7972, F1 0.8270; positive precision 0.9454, recall 0.9641, F1 0.9547; accuracy 0.9282; macro precision 0.9023, recall 0.8807, F1 0.8909; weighted precision 0.9268, recall 0.9282, F1 0.9272. Both have 19,692 negative and 71,743 positive test reviews (91,435). That's 20.0% of the 457,172 labeled reviews before cleaning, with the same 0.2154 negative share, which fits a random 80/20 split of the labeled reviews. Her page doesn't say how she split, so that's a possibility, not a fact.
- **Decision:**
  1. **Every row of her report, not a chosen few.** A new table under the headline puts each line of her two reports next to the same line of mine: Naive Bayes, logistic regression, and DistilBERT (seed 345), at each model's tuned cutoff. Showing every row keeps me from picking the metrics that flatter my models.
  2. **The headline table's negative-class columns get her values** (replaces D-046 item 4's "Lisa's rows stay blank").
  3. **No winner is declared.** Under the table, one line per model counts the rows where it's higher than the advanced baseline. The text says the test sets differ, so this is a rough comparison, not head-to-head, as D-046 item 1 already says for macro-F1.
  4. **The split is stated as a possibility.** If her split was random, one product's reviews could sit in both her training and test sets, which my product split prevents (D-013). That would make her test easier than mine. I can't check it, so the report says "possibly."
  5. **No intervals for her numbers.** I have her totals only, not her predictions.
- **Options ruled out:**
  - keeping her macro-F1 only (her page shows more, and the announcement asks for more than one metric)
  - choosing one second metric (D-046 item 2 chose negative-class F1 before I had her report. All rows avoid a choice made after seeing the numbers)
  - claiming my models beat her baselines (different test sets, unknown split)
- **Consequences:** The headline cell (`test-headline`) and the comparison cell (`test-headline-baseline`) change before the full run. The scratch test checks that my columns equal my `classification_report` numbers at the tuned cutoff, and that her numbers match her page. A row for her page goes into `sources/sources.md`.

## D-050: How much a random split would raise my logistic regression's test score (adds to D-013 and D-049)

- **Date:** 2026-12-17
- **Status:** Decided (2026-12-17). Written before the check has run. It adds one check and changes no model, cutoff, or score.
- **Context:** Lisa's advanced baseline has macro-F1 0.9479, and my logistic regression has 0.9476 on my test set, with a 95% product-level interval of 0.9445 to 0.9507 (Table 35). Her number sits inside my interval. D-049 item 4 says her split may have been random, which would put one product's reviews in both her training and test sets. D-013 ruled out a random split for that reason ("test scores would look better than they should"), but I never measured how much better. Training size isn't the difference: an 80/20 split of my 451,650 cleaned reviews trains on 361,320, and my product split trains on 361,271.
- **Decision:**
  1. **The random split.** `train_test_split` on all 451,650 cleaned reviews, `test_size=0.2`, stratified by label, `random_state=345`. It ignores products, the way a random split of Lisa's would. It uses my cleaning, so it measures product leakage only, not repeat posts.
  2. **The model.** My logistic regression pick exactly as refit (separate title and text, TF-IDF, n-grams 1 to 2, `min_df` 5, C 7.6947, balanced class weight, `max_iter` 1000), fit on the random training part only. No new search: the setting stays the one cross-validation chose.
  3. **The cutoff is 0.5.** My tuned cutoff came from the product split's validation set, so it doesn't belong to this split. The comparison is the random split's test macro-F1 at 0.5 against my product split's test macro-F1 at 0.5 (0.9470, Table 35).
  4. **An interval for the random-split score,** from 1,000 draws of the random test set's products (seed 345), the same method as D-025. The two test sets are different reviews, so there's no paired test and no significance claim.
  5. **The leak inside the random test set.** The cell prints the share of random-test reviews whose product also has a review in the random training part, and the macro-F1 (with intervals) for those reviews and for the rest. If leakage raises the score, the seen-product reviews should score higher.
  6. **Reading rule, fixed before the run.** I report the difference, random minus product split. If it's larger than 0.0003 (Lisa's edge over my logistic regression), the split alone could cover her edge, and the report says "could," because her model and cleaning are unknown. If it's 0.0003 or smaller, product leakage doesn't explain her edge.
  7. **Nothing feeds back.** The random-split model is used only in this cell. The headline, cutoffs, and every other table stay as they are.
- **Known bias:** about 90% of the random test set's reviews come from my train + validation pool, which the cross-validation search used to choose the setting. That selection overlap pushes the random-split score up a little on top of the product leak. The report names it.
- **Options ruled out:**
  - a new search on the random split (4.59 hours for the logistic regression search, for a side check)
  - DistilBERT on the random split (its training script reads one split file, so it would need a second file and a run of about 19 minutes per seed, `results/distilbert/final_seed345.json`. Logistic regression is the model that ties Lisa's, so it answers the question)
  - splitting before cleaning to copy Lisa's split (her seed and cleaning are unknown, so I couldn't reproduce it anyway)
  - the tuned cutoff on the random split (it came from a different split's validation set)
- **Consequences:** one new code cell in section 15 (Limits), after the limits text, printing Table 54. Putting it last keeps Tables 1 to 53 unchanged. The Limits text cites the difference. Section 10's comparison with Lisa (Table 36) stays as it is.

## D-051: A 2018Q4 line on figure 12 (adds to D-035 and D-040)

- **Date:** 2026-12-17
- **Status:** Decided (2026-12-17). Written after the bonus results were final. It changes a figure's labels only, not any number.
- **Context:** D-035 item 5 puts one dashed line on figure 12, at 2016Q4 (Amazon's incentivized-review ban). D-040 found that star-name titles nearly disappear in 2018Q4, the quarter where the bonus model's macro-F1 and mean confidence step down and both DDM runs warn. Figure 14 shows that, but figure 12, the main bonus figure, doesn't point to it.
- **Decision:** a second dashed line on both panels of figure 12 at 2018Q4, labeled "2018Q4: star-name titles disappear (Figure 14)" and "(timing, not cause)", like the 2016Q4 line.
- **Options ruled out:**
  - leaving it to figure 14 alone (a reader of figure 12 sees the drop without the rival explanation next to it)
- **Consequences:** none for any score, threshold, or DDM outcome.

## D-052: A stress test: when the star-name cue lies (adds to D-040 and D-019)

- **Date:** 2026-12-18
- **Status:** Decided (2026-12-18). Written before any of it has run. It adds a subsection to section 13 and changes no model, cutoff, or earlier score.
- **Context:** D-040 found that a star-name title matches the label for a share of 0.9990 of training reviews that have one (Table 39), and "title: two stars" is logistic regression's strongest weight (Figure 9). The bonus saw that cue disappear in 2018Q4 (Table 52). It never saw the cue lie. A coordinated campaign could make it lie: people posting garbled or mocking reviews under titles that contradict their rating. This test builds such reviews and asks two things. Do the models follow the lying title? And when lying reviews mix into a real stream, does the bonus model's confidence warn before its errors do (the question in D-019)?
- **Decision:**
  1. **Made-up reviews, 9 types, 20 each.** They're frozen in `stress_test/made_up_reviews.json` before any model scores them. Each type has one rating, and the label follows the course rule (1 star is negative, 5 stars is positive).

     | Type | Rating | How it's made |
     | --- | --- | --- |
     | Keyboard mash | 1 star | Code: 8 to 30 random lowercase "words" of 3 to 10 letters, seed 345 |
     | Meme phrase | 1 star | Written: 20 variants that all contain "purple goose protocol activated" |
     | Sarcasm | 1 star | Written: sarcastic praise of a product that failed |
     | Sarcastic positive | 5 stars | Written: joke praise, over the top, the kind people post with 5 stars |
     | Boycott message | 1 star | Written: about the company, not the product |
     | Plain complaint (control for leetspeak) | 1 star | Written: ordinary complaints |
     | Leetspeak | 1 star | Code: the plain complaints, lowercased, with a→4, e→3, i→1, o→0, s→5 |
     | Pasted review | 1 star | Code: the text of 20 positive (5-star) training reviews, drawn with seed 345, under a 1-star rating |
     | Star stuffing | 1 star | Code: "five stars" or "5 stars" repeated 3 to 10 times, seed 345 |

  2. **Two title conditions for every review.**
     - **Lying title:** "Five Stars" on a 1-star review, and "One Star" on a 5-star review.
     - **Blank title (control):** an empty title, so the body alone decides.
  3. **Part 1: the three core models on the made-up reviews.** Naive Bayes, logistic regression, and DistilBERT (seed 345), each final and at its tuned cutoff (D-025). For each type and title condition, each model's count labeled correctly (out of 20) and mean confidence (the probability of the class it chose). The bonus model isn't in Part 1, since it isn't one of the compared models.
  4. **Part 2: lying reviews mixed into the bonus stream.** The frozen bonus model (D-017), its threshold 0.425055, and its uncertainty cutoff 0.668696 (Table 47). The stream is D-037's: the through-2015 out-of-fold reviews, then the unseen-product reviews in time order.
     - It ends at the last 2018Q3 review, before the real warning in 2018Q4 (Table 49), so the real drop can't mix in.
     - The mixing starts at the first 2017 review. That leaves 2016 as a clean stretch.
     - Rates: 0.01, 0.02, 0.05, and 0.10 of the stream after the start. One made-up review goes in after every round(1 / rate) − 1 real reviews.
     - The made-up reviews come from the 8 poison types (not the plain-complaint control), cycling through one shuffled order (seed 345). So at high rates each one repeats many times.
     - Each rate runs twice: with lying titles and with blank titles.
     - For each run, both DDM (Drift Detection Method) measures from D-019: errors (needs labels) and uncertain (no labels), with D-036 and D-037's rules unchanged. Reported: the warning and drift points, counted in reviews after the mixing starts, and which run warned first.
     - With no mixing (rate 0), the same stretch should give no warning. The cell prints that check first.
  5. **Reading rules, fixed before the run.**
     - Part 1: the made-up reviews aren't a sample of anything, so the table gives counts out of 20, with no intervals or tests. "Follows the lying title" means more of a type's reviews are wrong with the lying title than with the blank one, reported as the two counts.
     - Part 2: "confidence warned first" means the uncertain run's warning point comes before the error run's, the same rule as D-019 item 5.
  6. **Nothing feeds back.** No model, cutoff, or earlier table changes. No test review is used: the pasted reviews come from training, and the bonus stream is train + validation only.
- **Options ruled out:**
  - retraining on poisoned reviews (a different attack, a backdoor at training time, and a full refit for each setting)
  - DistilBERT in Part 2 (there's no DistilBERT trained through 2015)
  - mixing into 2018Q4 or later (the real drop would blur with the made-up one)
  - intervals or significance tests in Part 1 (20 made-up reviews per type aren't a sample)
- **Consequences:** a new subsection at the end of section 13, "A stress test: when the star-name cue lies", with one Markdown cell and code cells that print Tables 52b (Part 1) and 52c (Part 2). The letter suffixes keep Tables 53 and 54 unchanged. A new repo file, `stress_test/made_up_reviews.json`, holds the written texts. The code-made types are built in the notebook from their seeds.

## D-053: What a retrain costs (adds to D-045)

- **Date:** 2026-12-18
- **Status:** Decided (2026-12-18). Written before it has run. It adds one timing and one table, and changes no model, cutoff, or score.
- **Context:** D-045 measured what each model costs to run, not to retrain. The bonus asks what keeping a model trustworthy costs, and when DDM warns, the usual response is a retrain. The notebook already prints the search times (4.58 hours for logistic regression, 0.92 hours for the bonus model, and 1.14 hours for DistilBERT's tuning), but not the cost of one retrain with the settings fixed.
- **Decision:**
  1. **A retrain** means fitting the chosen settings again on the 361,271 training reviews. No new search.
  2. **Naive Bayes and logistic regression:** the refit cell times each model's fit once with `time.perf_counter`, from raw text to a fitted pipeline, so vectorizing is included. It runs on my CPU with the threads the notebook already uses (no limit set). One run, not a median of five, because five would multiply the refit time inside an 8-hour run.
  3. **DistilBERT:** read from the saved JSON files, for each seed, the sum over its 2 epochs of `train_seconds` and `validation_seconds`. That's the training plus the validation check after each epoch, which picks the epoch to keep (D-029 item 5). It leaves out tokenizing and test scoring. It ran on the same GPU as Table 53.
  4. **Dollars per retrain:** hours times the AWS on-demand prices from D-045 item 7 (c7a.4xlarge for Naive Bayes and logistic regression, g6.xlarge for DistilBERT), with D-045's caveat: it assumes the cloud machine runs as fast as mine, so it's an order of magnitude, not a quote.
  5. **Re-tuning stays out of the table.** The text points to the search times already printed.
  6. **No scaling to more data.** I haven't measured how fit time grows with the number of reviews, so the table covers this data size only.
- **Options ruled out:**
  - training DistilBERT again inside the notebook (about 19 minutes per seed, and the JSON files already hold the timing)
  - extrapolating to more reviews (unmeasured)
  - a median of five refits (it would multiply the refit time in the full run)
- **Consequences:** two timing lines in the refit cell (`refit-picks`), with its printed output unchanged. A new code cell right after Table 53 prints Table 53b. One or two sentences in section 14 after the run.
