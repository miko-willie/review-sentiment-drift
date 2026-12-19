# Review Sentiment Drift
Logistic regression vs. DistilBERT for sentiment on Amazon health product reviews, plus a test of how far each can be trusted as review language shifts over time.

Data: the `Health_and_Personal_Care` category of the [Amazon Reviews 2023](https://amazon-reviews-2023.github.io/) dataset.

Final project for CS 345: Machine Learning Foundations and Practice,
Colorado State University, Fall 2026. Instructor: Prof. Sarath Sreedharan.

## Decisions
- **Category:** `Health_and_Personal_Care` only.
- **Input:** the model uses each review's title + text. Star ratings are never a model input, and neither is product metadata.
- **Labels:** star ratings are used only to create the answer key (labels): 1–2★ → negative, 4–5★ → positive; 3★ reviews are dropped.

## Setup

### Data
The dataset isn't in this repo, because it's too large for GitHub.

1. Go to [Amazon Reviews 2023](https://amazon-reviews-2023.github.io/) and download the reviews file for the `Health_and_Personal_Care` category.
2. Unzip it and put `Health_and_Personal_Care.jsonl` in `data/`.
3. From the same page, download the metadata file for the same category. Put `meta_Health_and_Personal_Care.jsonl.gz` in `data/` without unzipping it.

No model reads the metadata. The notebook uses product titles only to sort reviews into groups for the cue-conflict analysis (D-027).

### Environment
Python 3.12, with exact versions pinned in `requirements.txt`.

**AMD GPU (ROCm):** use the devcontainer.
1. Open this folder in VS Code with the Dev Containers extension.
2. Run **Dev Containers: Reopen in Container**.
3. The first build installs `requirements.txt` without replacing the image's ROCm build of PyTorch 2.14.0. Then it checks that PyTorch can see the GPU.

`devcontainer.json` adds the container to group `992`, which is the `render` group's ID on my machine. Check yours with `getent group render`.

**Other machines:** install PyTorch 2.14.0 for your hardware from [pytorch.org](https://pytorch.org/), then run `pip install -r requirements.txt`.

### Run
Open `notebooks/report.ipynb` and run it top to bottom.

Most of the notebook reads DistilBERT's saved predictions in `results/distilbert/`, so it runs without retraining. Sections 11, 13 (the stress test), and 14 also load the trained model from `models/`, which is too large for this repo. To rebuild it, run the notebook through the split first, then run `python3 scripts/train_distilbert.py final --learning-rate 3e-5 --loss unweighted --epochs 2` from the repo root in the devcontainer.
