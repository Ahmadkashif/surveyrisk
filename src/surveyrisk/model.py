"""A logistic model stored as readable JSON and scored with plain Python."""

import json
import math
from importlib.resources import files
from pathlib import Path

DATA = Path(str(files("surveyrisk") / "data"))


def sigmoid(z):
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def score(model, values):
    """(probability, [push of each input in log-odds]) for one home.

    A missing value takes the training median. Each push is measured against
    the average training home, so the pushes add up to the whole difference.
    """
    pushes = []
    for v, fill, mean, scale, weight in zip(
        values, model["fill"], model["mean"], model["scale"], model["weight"], strict=True
    ):
        v = fill if v is None or math.isnan(v) else v
        pushes.append(weight * (v - mean) / scale)
    return sigmoid(model["bias"] + sum(pushes)), pushes


def load(path=DATA / "model.json"):
    return json.loads(Path(path).read_text())


def fit(rows, labels, alpha):
    """Fit on lists of values, where None marks a missing number (needs scikit-learn)."""
    import numpy as np
    from sklearn.linear_model import LogisticRegression

    x = np.array([[np.nan if v is None else v for v in r] for r in rows], float)
    fill = np.nanmedian(x, axis=0)
    x = np.where(np.isnan(x), fill, x)
    mean, scale = x.mean(0), x.std(0)
    scale[scale == 0] = 1
    lr = LogisticRegression(alpha=alpha, max_iter=1000).fit((x - mean) / scale, labels)
    return {
        "bias": float(lr.intercept_[0]), "weight": lr.coef_[0].tolist(),
        "fill": fill.tolist(), "mean": mean.tolist(), "scale": scale.tolist(),
    }  # fmt: skip
