# D-045: the cost cell's GPU run, in a fresh Python process. A new process has used no GPU
# memory yet, so its peak counts everything DistilBERT needs: weights, activations, and the
# math library's one-time workspace. Earlier notebook cells can't change the number.
# The steps match distilbert_labels and time_runs in the cost cell: tokenize every review,
# pad each batch to its longest review, bfloat16 autocast, a warm-up, then the timed runs.
# Run by the cost cell. It reads the 2,000 reviews and settings it writes, and writes back
# the seconds, the labels, and the peak.
import argparse
import json
import time

import numpy as np
import pandas as pd
import torch
import transformers
from transformers import AutoModelForSequenceClassification, AutoTokenizer

# A new process doesn't get the notebook's setting, so the weight-loading bar would print in the cost cell.
transformers.logging.disable_progress_bar()

parser = argparse.ArgumentParser()
parser.add_argument("--checkpoint", required=True)
parser.add_argument("--tokenizer", required=True)
parser.add_argument("--reviews", required=True)
parser.add_argument("--cutoff", type=float, required=True)
parser.add_argument("--max-length", type=int, required=True)
parser.add_argument("--batch-size", type=int, required=True)
parser.add_argument("--timed-runs", type=int, required=True)
parser.add_argument("--threads", type=int, required=True)
parser.add_argument("--out", required=True)
args = parser.parse_args()

torch.set_num_threads(args.threads)
tokenizer = AutoTokenizer.from_pretrained(args.tokenizer)
reviews = pd.read_parquet(args.reviews)
memory_at_start = torch.cuda.memory_allocated()
model = AutoModelForSequenceClassification.from_pretrained(args.checkpoint).to("cuda").eval()


def labels_for(reviews):
    texts = (reviews["title"] + " " + reviews["text"]).tolist()
    token_ids = tokenizer(texts, truncation=True, max_length=args.max_length)["input_ids"]
    probabilities = []
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        for start in range(0, len(token_ids), args.batch_size):
            batch = tokenizer.pad({"input_ids": token_ids[start:start + args.batch_size]}, return_tensors="pt")
            logits = model(**{name: tensor.to("cuda") for name, tensor in batch.items()}).logits.float()
            probabilities.append(torch.softmax(logits, dim=1)[:, 1].cpu().numpy())
    return (np.concatenate(probabilities) >= args.cutoff).astype(int)


labels_for(reviews)   # warm-up
seconds = []
for _ in range(args.timed_runs):
    start = time.perf_counter()
    labels = labels_for(reviews)
    torch.cuda.synchronize()
    seconds.append(time.perf_counter() - start)

with open(args.out, "w") as file:
    json.dump({"seconds": seconds, "labels": labels.tolist(),
               "peak_gpu_mb": torch.cuda.max_memory_allocated() / 2**20,
               "memory_at_start_mb": memory_at_start / 2**20,
               "torch_threads": torch.get_num_threads()}, file)
