"""Independent, aggregated audit of voluntary, separately collected data."""

import csv
import statistics
import sys
from collections import defaultdict


def compare(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(float(row["score"]))
    return {
        k: dict(
            n=len(v),
            mean=statistics.mean(v),
            median=statistics.median(v),
            quartiles=statistics.quantiles(v),
            share_at_75=sum(i >= 75 for i in v) / len(v),
        )
        for k, v in groups.items()
        if len(v) >= 10
    }


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        print(compare(csv.DictReader(f)))
