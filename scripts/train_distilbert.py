"""Fine-tune DistilBERT on the review split (D-015, D-029) and save validation and test P(positive).

Two modes:
  tune   3 learning rates x 2 losses, 4 epochs each, on a 100,000-review training sample.
         Scores validation macro-F1 at 0.5 after every epoch and writes tuning.json.
  final  the winning setting on the full training split, one run per seed. Keeps each run's
         best validation epoch and writes final_seed<seed>.json with validation and test
         P(positive). It never scores the test split. The notebook does that.

Reads data/split_reviews.parquet (written by the notebook). Run it in the devcontainer from
the repo root, with the container running (find its name with `docker ps`):

    docker exec -i -w /work -e HF_HUB_OFFLINE=1 CONTAINER python3 scripts/train_distilbert.py tune
    docker exec -i -w /work -e HF_HUB_OFFLINE=1 CONTAINER python3 scripts/train_distilbert.py final \
        --learning-rate LR --loss LOSS --epochs N

--limit N trains on N sampled reviews and scores N sampled validation reviews, for a quick check.
"""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup, set_seed

MODEL_NAME = "distilbert-base-uncased"
MAX_LENGTH = 256  # notebook cell [24], D-015 item 4
BATCH_SIZE = 32
PREDICT_BATCH_SIZE = 128
WEIGHT_DECAY = 0.1  # Liu et al. 2019, Appendix C, Table 10 (D-029 item 2)
WARMUP_SHARE = 0.06
SAMPLE_SIZE = 100_000
SAMPLE_SEED = 345
LEARNING_RATES = [2e-5, 3e-5, 5e-5]
LOSSES = ["unweighted", "weighted"]
TUNING_EPOCHS = 4  # Devlin et al. 2019, A.3, tops out at 4
FINAL_SEEDS = [345, 346, 347]


def join_title_and_text(reviews):
    # The same string Naive Bayes and logistic regression read (D-015 item 1).
    return (reviews["title"] + " " + reviews["text"]).tolist()


def sample_within_classes(reviews, size, seed):
    # D-029 item 3: draw from each class in proportion, so the sample keeps the class ratio.
    share = size / len(reviews)
    parts = [group.sample(n=round(len(group) * share), random_state=seed) for _, group in reviews.groupby("label")]
    return pd.concat(parts).sort_index()


def balanced_class_weights(labels):
    # The same formula as scikit-learn's class_weight="balanced": n / (2 x class count).
    counts = np.bincount(labels, minlength=2)
    return torch.tensor(len(labels) / (2 * counts), dtype=torch.float32)


def tokenize(tokenizer, texts):
    # Truncation keeps the start of a long review (tokenizer.truncation_side is "right", D-015 item 5).
    return tokenizer(texts, truncation=True, max_length=MAX_LENGTH)["input_ids"]


def make_batch(tokenizer, token_ids, rows, device):
    # Pad each batch only to its own longest review (D-029 item 1).
    padded = tokenizer.pad({"input_ids": [token_ids[row] for row in rows]}, return_tensors="pt")
    return {name: tensor.to(device) for name, tensor in padded.items()}


def predict_positive(model, tokenizer, token_ids, device):
    model.eval()
    probabilities = []
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        for start in range(0, len(token_ids), PREDICT_BATCH_SIZE):
            rows = range(start, min(start + PREDICT_BATCH_SIZE, len(token_ids)))
            logits = model(**make_batch(tokenizer, token_ids, rows, device)).logits.float()
            probabilities.append(torch.softmax(logits, dim=1)[:, 1].cpu().numpy())
    return np.concatenate(probabilities)


def macro_f1_at_half(labels, probability):
    # Positive when P(positive) >= the cutoff, as in D-025.
    return f1_score(labels, (probability >= 0.5).astype(int), average="macro")


def train(train_ids, train_labels, validation_ids, validation_labels, tokenizer, learning_rate, loss, epochs,
          seed, device, keep_best_model=False):
    set_seed(seed)  # Python, NumPy, and PyTorch (D-029 item 8); also fixes the new head's starting weights
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME, num_labels=2).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=WEIGHT_DECAY)
    steps = epochs * math.ceil(len(train_ids) / BATCH_SIZE)
    scheduler = get_linear_schedule_with_warmup(optimizer, math.ceil(WARMUP_SHARE * steps), steps)
    weights = balanced_class_weights(train_labels).to(device) if loss == "weighted" else None
    loss_function = torch.nn.CrossEntropyLoss(weight=weights)
    labels_on_device = torch.tensor(train_labels, device=device)
    shuffler = np.random.default_rng(seed)

    history = []
    best = {"score": -1.0}
    for epoch in range(1, epochs + 1):
        model.train()
        start = time.perf_counter()
        order = shuffler.permutation(len(train_ids))
        for first in range(0, len(order), BATCH_SIZE):
            rows = order[first:first + BATCH_SIZE]
            with torch.autocast("cuda", dtype=torch.bfloat16):
                logits = model(**make_batch(tokenizer, train_ids, rows, device)).logits
            batch_loss = loss_function(logits.float(), labels_on_device[rows])
            batch_loss.backward()
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()
        train_seconds = time.perf_counter() - start

        start = time.perf_counter()
        validation_probability = predict_positive(model, tokenizer, validation_ids, device)
        score = macro_f1_at_half(validation_labels, validation_probability)
        history.append({"epoch": epoch, "validation_macro_f1": score, "train_seconds": round(train_seconds, 1),
                        "validation_seconds": round(time.perf_counter() - start, 1),
                        "train_reviews_per_second": round(len(train_ids) / train_seconds, 1)})
        print(f"  lr {learning_rate:g} | {loss} | seed {seed} | epoch {epoch}: validation macro-F1 {score:.4f} "
              f"| {len(train_ids) / train_seconds:.0f} reviews/s", flush=True)
        # D-029 item 5: keep the epoch with the best validation macro-F1. A tie keeps the earlier epoch.
        if keep_best_model and score > best["score"]:
            best = {"score": score, "epoch": epoch, "validation_probability": validation_probability,
                    "state": {name: tensor.detach().cpu().clone() for name, tensor in model.state_dict().items()}}
    if keep_best_model:
        model.load_state_dict(best["state"])
    return model, history, best


def rounded_list(probability):
    # float32 values print with long tails in JSON, so round in float64 to keep the files small.
    return np.round(probability.astype(np.float64), 6).tolist()


def review_order_hash(review_ids):
    # Lets the notebook check that saved probabilities line up with its own rows.
    return hashlib.sha256("\n".join(str(review_id) for review_id in review_ids).encode()).hexdigest()


def run_tuning(reviews, tokenizer, device, output_dir, limit):
    train_reviews = reviews[reviews["split"] == "train"]
    validation_reviews = reviews[reviews["split"] == "validation"]
    sample = sample_within_classes(train_reviews, limit or SAMPLE_SIZE, SAMPLE_SEED)
    if limit:
        validation_reviews = sample_within_classes(validation_reviews, limit, SAMPLE_SEED)
    sample_ids = tokenize(tokenizer, join_title_and_text(sample))
    validation_ids = tokenize(tokenizer, join_title_and_text(validation_reviews))
    validation_labels = validation_reviews["label"].to_numpy()
    print(f"tuning sample: {len(sample):,} reviews, negative share {1 - sample['label'].mean():.4f} "
          f"(training split {1 - train_reviews['label'].mean():.4f}) | validation: {len(validation_reviews):,}", flush=True)

    runs = []
    for learning_rate in LEARNING_RATES:
        for loss in LOSSES:
            _, history, _ = train(sample_ids, sample["label"].to_numpy(), validation_ids, validation_labels, tokenizer,
                                  learning_rate, loss, TUNING_EPOCHS, SAMPLE_SEED, device)
            runs.append({"learning_rate": learning_rate, "loss": loss, "epochs": history})

    # D-029 item 4: the highest validation macro-F1; a tie goes to fewer epochs, then the smaller learning rate.
    candidates = [(run["learning_rate"], run["loss"], epoch["epoch"], epoch["validation_macro_f1"])
                  for run in runs for epoch in run["epochs"]]
    learning_rate, loss, epochs, score = sorted(candidates, key=lambda c: (-c[3], c[2], c[0]))[0]
    winner = {"learning_rate": learning_rate, "loss": loss, "epochs": epochs, "validation_macro_f1": score}
    print("winner:", winner, flush=True)
    result = {"sample_size": len(sample), "sample_seed": SAMPLE_SEED, "validation_reviews": len(validation_reviews),
              "runs": runs, "winner": winner}
    (output_dir / "tuning.json").write_text(json.dumps(result, indent=1))


def run_final(reviews, tokenizer, device, output_dir, model_dir, args):
    train_reviews = reviews[reviews["split"] == "train"]
    validation_reviews = reviews[reviews["split"] == "validation"]
    if args.limit:
        train_reviews = sample_within_classes(train_reviews, args.limit, SAMPLE_SEED)
        validation_reviews = sample_within_classes(validation_reviews, args.limit, SAMPLE_SEED)
    train_ids = tokenize(tokenizer, join_title_and_text(train_reviews))
    validation_ids = tokenize(tokenizer, join_title_and_text(validation_reviews))
    validation_labels = validation_reviews["label"].to_numpy()

    for seed in args.seeds:
        start = time.perf_counter()
        model, history, best = train(train_ids, train_reviews["label"].to_numpy(), validation_ids, validation_labels,
                                     tokenizer, args.learning_rate, args.loss, args.epochs, seed, device,
                                     keep_best_model=True)
        result = {"seed": seed, "learning_rate": args.learning_rate, "loss": args.loss, "epochs": args.epochs,
                  "train_reviews": len(train_reviews), "best_epoch": best["epoch"], "history": history,
                  "validation_review_order": review_order_hash(validation_reviews["review_id"].tolist()),
                  "validation_probability": rounded_list(best["validation_probability"])}
        # D-029 item 6: test probabilities are saved, never scored, here.
        if not args.skip_test:
            test_reviews = reviews[reviews["split"] == "test"]
            test_ids = tokenize(tokenizer, join_title_and_text(test_reviews))
            result["test_review_order"] = review_order_hash(test_reviews["review_id"].tolist())
            result["test_probability"] = rounded_list(predict_positive(model, tokenizer, test_ids, device))
        result["total_seconds"] = round(time.perf_counter() - start, 1)
        (output_dir / f"final_seed{seed}.json").write_text(json.dumps(result))
        model.save_pretrained(model_dir / f"distilbert_seed{seed}")
        print(f"seed {seed}: best epoch {best['epoch']}, validation macro-F1 {best['score']:.4f}, "
              f"{result['total_seconds'] / 60:.1f} min", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["tune", "final"])
    parser.add_argument("--split-path", type=Path, default=Path("data/split_reviews.parquet"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/distilbert"))
    parser.add_argument("--model-dir", type=Path, default=Path("models"))
    parser.add_argument("--learning-rate", type=float)
    parser.add_argument("--loss", choices=LOSSES)
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--seeds", type=int, nargs="+", default=FINAL_SEEDS)
    parser.add_argument("--limit", type=int, help="quick check: sample this many training and validation reviews")
    parser.add_argument("--skip-test", action="store_true", help="don't read the test split (for quick checks)")
    args = parser.parse_args()
    if args.mode == "final" and None in (args.learning_rate, args.loss, args.epochs):
        parser.error("final needs --learning-rate, --loss, and --epochs (the tuning winner)")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.model_dir.mkdir(parents=True, exist_ok=True)
    reviews = pd.read_parquet(args.split_path)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    device = torch.device("cuda")
    print(f"GPU: {torch.cuda.get_device_name(0)} | reviews: {len(reviews):,}", flush=True)
    if args.mode == "tune":
        run_tuning(reviews, tokenizer, device, args.output_dir, args.limit)
    else:
        run_final(reviews, tokenizer, device, args.output_dir, args.model_dir, args)


if __name__ == "__main__":
    main()
