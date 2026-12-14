# Review Sentiment Drift
Logistic regression vs. DistilBERT for sentiment on Amazon health product reviews, plus a test of how far each can be trusted as review language shifts over time.

Data: the `Health_and_Personal_Care` category of the [Amazon Reviews 2023](https://amazon-reviews-2023.github.io/) dataset.

Final project for CS 345: Machine Learning Foundations and Practice,
Colorado State University, Fall 2026. Instructor: Prof. Sarath Sreedharan.

## Decisions
- **Category:** `Health_and_Personal_Care` only.
- **Input:** the model uses each review's title + text. Star ratings are never a model input, and neither is product metadata.
- **Labels:** star ratings are used only to create the answer key (labels): 1–2★ → negative, 4–5★ → positive; 3★ reviews are dropped.
