"""Scores for a ranked list of homes. Plain Python."""

import random


def order(scores):
    return sorted(range(len(scores)), key=lambda i: (-scores[i], i))


def share_found(scores, labels, budget):
    """Share of all harm-level homes inside the top `budget` share of the ranking."""
    top = order(scores)[: max(1, round(len(scores) * budget))]
    return sum(labels[i] for i in top) / sum(labels)


def average_precision(scores, labels):
    """Area under the precision-recall curve. Ties are scored as one group."""
    ranked = order(scores)
    hits = seen = 0
    total, area, i = sum(labels), 0.0, 0
    while i < len(ranked):
        j, new = i, 0
        while j < len(ranked) and scores[ranked[j]] == scores[ranked[i]]:
            new += labels[ranked[j]]
            j += 1
        hits, seen = hits + new, j
        area += (new / total) * (hits / seen)
        i = j
    return area


def auc(scores, labels):
    """Chance that a random harm-level home ranks above a random other home."""
    ranked = sorted(range(len(scores)), key=lambda i: scores[i])
    rank_sum, i = 0.0, 0
    while i < len(ranked):
        j = i
        while j < len(ranked) and scores[ranked[j]] == scores[ranked[i]]:
            j += 1
        rank_sum += (i + j + 1) / 2 * sum(labels[ranked[k]] for k in range(i, j))
        i = j
    good = sum(labels)
    return (rank_sum - good * (good + 1) / 2) / (good * (len(labels) - good))


def within_group_auc(scores, labels, groups):
    """AUC inside each group, weighted by its number of comparable pairs."""
    by = {}
    for s, y, g in zip(scores, labels, groups, strict=True):
        by.setdefault(g, ([], []))
        by[g][0].append(s)
        by[g][1].append(y)
    total = weight = 0
    for s, y in by.values():
        pairs = sum(y) * (len(y) - sum(y))
        if pairs:
            total += auc(s, y) * pairs
            weight += pairs
    return total / weight


def brier(probabilities, labels):
    return sum((p - y) ** 2 for p, y in zip(probabilities, labels, strict=True)) / len(labels)


def calibration(probabilities, labels, bands=10):
    """Mean forecast and observed rate in equal-sized bands, lowest risk first."""
    ranked = order(probabilities)[::-1]
    out = []
    for b in range(bands):
        part = ranked[len(ranked) * b // bands : len(ranked) * (b + 1) // bands]
        out.append(
            [sum(probabilities[i] for i in part) / len(part), sum(labels[i] for i in part) / len(part)]
        )
    return out


def bootstrap(measure, labels, *scores, groups, rounds=200, seed=7):
    """95% interval for measure(a) - measure(b), resampling whole states.

    Homes in one state share inspectors, so they are not independent evidence.
    """
    by = {}
    for i, g in enumerate(groups):
        by.setdefault(g, []).append(i)
    names, rng, gaps = sorted(by), random.Random(seed), []
    a, b = scores
    for _ in range(rounds):
        pick = [i for _ in names for i in by[rng.choice(names)]]
        y = [labels[i] for i in pick]
        gaps.append(measure([a[i] for i in pick], y) - measure([b[i] for i in pick], y))
    gaps.sort()
    return gaps[int(0.025 * rounds)], gaps[int(0.975 * rounds)]
