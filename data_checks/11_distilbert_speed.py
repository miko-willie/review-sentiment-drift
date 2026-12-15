"""Time DistilBERT training and prediction on my GPU, to plan the DistilBERT runs.

Uses made-up token IDs at fixed lengths (128, 256, and 512 tokens), so it reads no
review data. Batch size 32, bf16 autocast, AdamW. Prints reviews per second for
training and prediction, and peak GPU memory. Needs the devcontainer (PyTorch ROCm build,
transformers, and distilbert-base-uncased already in the Hugging Face cache):

    docker exec -i -e HF_HUB_OFFLINE=1 CONTAINER python3 - < 11_distilbert_speed.py

Output from the Dec 14, 2026 run: outputs/11_distilbert_speed.txt
"""
import time

import torch
from transformers import AutoModelForSequenceClassification

BATCH_SIZE = 32
WARMUP_STEPS = 5
TIMED_STEPS = 30

torch.manual_seed(0)
model = AutoModelForSequenceClassification.from_pretrained("distilbert-base-uncased", num_labels=2).to("cuda")
optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)
print("GPU:", torch.cuda.get_device_name(0))


def train_step(token_ids, labels):
    with torch.autocast("cuda", dtype=torch.bfloat16):
        loss = model(input_ids=token_ids, labels=labels).loss
    loss.backward()
    optimizer.step()
    optimizer.zero_grad()


def seconds_per_call(function, *arguments):
    # GPU work runs in the background, so synchronize before reading the clock.
    for _ in range(WARMUP_STEPS):
        function(*arguments)
    torch.cuda.synchronize()
    start = time.perf_counter()
    for _ in range(TIMED_STEPS):
        function(*arguments)
    torch.cuda.synchronize()
    return (time.perf_counter() - start) / TIMED_STEPS


def predict(token_ids):
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        model(input_ids=token_ids)


for length in (128, 256, 512):
    # IDs from the middle of the vocabulary, away from special tokens like [PAD] and [CLS].
    token_ids = torch.randint(1000, 29000, (BATCH_SIZE, length), device="cuda")
    labels = torch.randint(0, 2, (BATCH_SIZE,), device="cuda")
    model.train()
    train_seconds = seconds_per_call(train_step, token_ids, labels)
    model.eval()
    predict_seconds = seconds_per_call(predict, token_ids)
    print(f"length {length}: train {BATCH_SIZE / train_seconds:6.0f} reviews/s | "
          f"predict {BATCH_SIZE / predict_seconds:6.0f} reviews/s | "
          f"peak GPU GB {torch.cuda.max_memory_allocated() / 1e9:.1f}")
