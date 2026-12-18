"""Train an offline challenger. Never deploy synthetic weights."""

import csv
import random
import sys
from pathlib import Path

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split


def sample(path):
    r = random.Random(21)
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["resume", "test", "interview", "label"])
        for _ in range(500):
            x = [r.randint(40, 100) for _ in range(3)]
            writer.writerow(x + [int(sum(x) + r.gauss(0, 22) > 220)])


def train(path):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    x = [[float(row[k]) for k in ("resume", "test", "interview")] for row in rows]
    y = [int(row["label"]) for row in rows]
    a, b, c, d = train_test_split(x, y, test_size=0.25, random_state=42, stratify=y)
    model = LogisticRegression().fit(a, c)
    pred = model.predict(b)
    joblib.dump(model, str(path) + ".joblib")
    return dict(
        precision=precision_score(d, pred),
        recall=recall_score(d, pred),
        f1=f1_score(d, pred),
        auc=roc_auc_score(d, model.predict_proba(b)[:, 1]),
    )


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "ml/synthetic.csv")
    if len(sys.argv) == 1:
        sample(path)
    print({k: round(float(v), 3) for k, v in train(path).items()})
