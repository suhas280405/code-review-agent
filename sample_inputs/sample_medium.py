# medium sample: a few functions, moderate complexity

import math


def compute_stats(values):
    """Compute simple stats: mean and variance."""
    n = len(values)
    if n == 0:
        return {"mean": None, "var": None}
    mean = sum(values) / n
    var = sum((x - mean) ** 2 for x in values) / n
    return {"mean": mean, "var": var}


def process_items(items):
    out = []
    for i, it in enumerate(items):
        if i % 2 == 0:
            out.append(compute_stats(it))
        else:
            out.append(len(it))
    return out

if __name__ == '__main__':
    print(process_items([[1,2,3],[4,5],[6]]))
