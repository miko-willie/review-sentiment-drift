"""
Flip feasibility check (solo scratch work, Oct 14, 2026).

Question: in the open years (2018 and earlier), do any words or two-word
phrases flip sentiment between years more often than chance would produce?

How it works:
  1. Load reviews from 2018 and earlier. 2019+ lines are read only to get
     their date, then skipped before the text is used.
  2. Label: 1-2 stars negative, 4-5 stars positive, 3 stars dropped.
  3. Phrases: words and two-word phrases from title + text, once per review.
  4. Score each phrase in each year against that year's overall positive
     share, with shrinkage (PRIOR_REVIEWS imaginary reviews at the year's
     average) so rare phrases get pulled toward "no difference."
  5. Flip: a phrase with >= MIN_REVIEWS in two years whose z-score goes from
     >= +Z to <= -Z (or the reverse).
  6. Chance check: shuffle years among reviews and count flips again.
  7. Product-mix check: top product's share of the phrase's mentions in
     each flip year.

Pass rule (locked Oct 14 before running): real flipping phrases >= 3x the
average shuffled count, AND >= 10 real flips where no single product holds
more than 50% of mentions in either flip year.

Run (standard library only):
    python3 -I 07_flip_feasibility.py ../data/Health_and_Personal_Care.jsonl.gz outputs/07_flip_feasibility.txt
"""
import gzip
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

LAST_OPEN_YEAR = 2018
MIN_REVIEWS = 50       # reviews containing the phrase, in each of the two years
Z = 2.0
PRIOR_REVIEWS = 10     # shrinkage strength
SHUFFLES = 3
SEED = 345
MAX_PRODUCT_SHARE = 0.50
TOP_N = 20

TOKEN = re.compile(r"[a-z][a-z0-9'-]+")


def review_year(record):
    return datetime.fromtimestamp(record["timestamp"] / 1000, tz=timezone.utc).year


def label_from_rating(rating):
    """1 = positive, 0 = negative, None = 3 stars (dropped)."""
    if rating in (1, 2):
        return 0
    if rating in (4, 5):
        return 1
    return None


def phrases_in(record):
    """Unique words and two-word phrases in the title + text."""
    raw = (record.get("title") or "") + " " + (record.get("text") or "")
    words = TOKEN.findall(raw.lower().replace("<br />", " "))
    bigrams = [first + " " + second for first, second in zip(words, words[1:])]
    return set(words) | set(bigrams)


def load_open_reviews(path):
    """Return a list of (year, label, product, phrases) for labeled reviews <= LAST_OPEN_YEAR."""
    reviews = []
    skipped_sealed = 0
    dropped_three_star = 0
    with gzip.open(path, "rt") as lines:
        for line in lines:
            record = json.loads(line)
            year = review_year(record)
            if year > LAST_OPEN_YEAR:
                skipped_sealed += 1
                continue  # sealed: text never read
            label = label_from_rating(record["rating"])
            if label is None:
                dropped_three_star += 1
                continue
            reviews.append((year, label, record["parent_asin"], phrases_in(record)))
    return reviews, skipped_sealed, dropped_three_star


def frequent_phrases(reviews):
    """Phrases that could possibly meet MIN_REVIEWS in two years."""
    totals = Counter()
    for _, _, _, phrases in reviews:
        totals.update(phrases)
    return {phrase for phrase, count in totals.items() if count >= 2 * MIN_REVIEWS}


def count_by_year(reviews, years, keep):
    """For each (phrase, year): reviews containing it and how many are positive.
    `years` is a list aligned with `reviews`, so shuffled years can be passed in."""
    total = Counter()
    positive = Counter()
    year_total = Counter()
    year_positive = Counter()
    for (_, label, _, phrases), year in zip(reviews, years):
        year_total[year] += 1
        year_positive[year] += label
        for phrase in phrases & keep:
            total[(phrase, year)] += 1
            positive[(phrase, year)] += label
    return total, positive, year_total, year_positive


def z_score(pos, n, base_rate):
    """Shrunk log-odds of this phrase's positive share vs. the year's, divided by its standard error."""
    a = pos + PRIOR_REVIEWS * base_rate
    b = (n - pos) + PRIOR_REVIEWS * (1 - base_rate)
    difference = math.log(a / b) - math.log(base_rate / (1 - base_rate))
    return difference / math.sqrt(1 / a + 1 / b)


def find_flips(total, positive, year_total, year_positive):
    """Return {phrase: (score, earlier_year, later_year, z_earlier, z_later)} keeping each phrase's strongest flip."""
    base_rate = {year: year_positive[year] / year_total[year] for year in year_total}
    scores = defaultdict(dict)
    for (phrase, year), n in total.items():
        if n >= MIN_REVIEWS:
            scores[phrase][year] = z_score(positive[(phrase, year)], n, base_rate[year])

    flips = {}
    for phrase, by_year in scores.items():
        years = sorted(by_year)
        for i, earlier in enumerate(years):
            for later in years[i + 1:]:
                z1, z2 = by_year[earlier], by_year[later]
                opposite = (z1 >= Z and z2 <= -Z) or (z1 <= -Z and z2 >= Z)
                if not opposite:
                    continue
                strength = min(abs(z1), abs(z2))
                if phrase not in flips or strength > flips[phrase][0]:
                    flips[phrase] = (strength, earlier, later, z1, z2)
    return flips


def top_product_shares(reviews, wanted):
    """For each (phrase, year) with a phrase in `wanted`: the top product's share of its mentions.
    One pass over the reviews, so it stays fast with many flips."""
    products = defaultdict(Counter)
    for year, _, product, phrases in reviews:
        for phrase in phrases & wanted:
            products[(phrase, year)][product] += 1
    return {key: counts.most_common(1)[0][1] / sum(counts.values()) for key, counts in products.items()}


def main(data_path, output_path):
    out = open(output_path, "w")

    def report(text=""):
        print(text)
        out.write(text + "\n")

    reviews, skipped_sealed, dropped_three_star = load_open_reviews(data_path)
    real_years = [year for year, _, _, _ in reviews]
    report(f"labeled reviews <= {LAST_OPEN_YEAR}: {len(reviews)}")
    report(f"3-star reviews dropped: {dropped_three_star}")
    report(f"2019+ reviews skipped (text not read): {skipped_sealed}")
    report(f"reviews per year: {dict(sorted(Counter(real_years).items()))}")

    keep = frequent_phrases(reviews)
    report(f"phrases with >= {2 * MIN_REVIEWS} reviews overall: {len(keep)}")
    report(f"settings: MIN_REVIEWS={MIN_REVIEWS} Z={Z} PRIOR_REVIEWS={PRIOR_REVIEWS} SHUFFLES={SHUFFLES} SEED={SEED}")

    real_flips = find_flips(*count_by_year(reviews, real_years, keep))

    shuffled_counts = []
    for k in range(SHUFFLES):
        shuffled_years = real_years[:]
        random.Random(SEED + k).shuffle(shuffled_years)
        shuffled_counts.append(len(find_flips(*count_by_year(reviews, shuffled_years, keep))))
    mean_shuffled = sum(shuffled_counts) / SHUFFLES

    product_share = top_product_shares(reviews, set(real_flips))
    clean_flips = []
    for phrase, (strength, earlier, later, z1, z2) in real_flips.items():
        share_earlier = product_share[(phrase, earlier)]
        share_later = product_share[(phrase, later)]
        if max(share_earlier, share_later) <= MAX_PRODUCT_SHARE:
            clean_flips.append(phrase)

    report()
    report(f"real flipping phrases: {len(real_flips)}")
    report(f"shuffled flipping phrases: {shuffled_counts} (mean {mean_shuffled:.1f})")
    ratio = len(real_flips) / mean_shuffled if mean_shuffled else float("inf")
    report(f"ratio real / shuffled: {ratio:.1f}")
    report(f"real flips passing product-mix check (top product <= {MAX_PRODUCT_SHARE:.0%} in both years): {len(clean_flips)}")
    passed = ratio >= 3 and len(clean_flips) >= 10
    report(f"PASS RULE (ratio >= 3 and clean flips >= 10): {'PASS' if passed else 'FAIL'}")

    report()
    report(f"top {TOP_N} flips by strength (smaller |z| of the two years):")
    report("phrase | years | z | n | positive share | top product share | clean")
    total, positive, _, _ = count_by_year(reviews, real_years, set(real_flips))
    ranked = sorted(real_flips.items(), key=lambda item: -item[1][0])
    for phrase, (strength, earlier, later, z1, z2) in ranked[:TOP_N]:
        n1, n2 = total[(phrase, earlier)], total[(phrase, later)]
        p1, p2 = positive[(phrase, earlier)] / n1, positive[(phrase, later)] / n2
        s1 = product_share[(phrase, earlier)]
        s2 = product_share[(phrase, later)]
        clean = "yes" if phrase in clean_flips else "no"
        report(f"{phrase} | {earlier}->{later} | {z1:+.1f} -> {z2:+.1f} | {n1} -> {n2} | "
               f"{p1:.0%} -> {p2:.0%} | {s1:.0%} -> {s2:.0%} | {clean}")
    out.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
