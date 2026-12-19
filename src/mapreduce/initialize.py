"""Select initial observations without using the question labels."""
import numpy as np


def choose(points, k, method, seed):
    x = np.asarray(points, dtype=float)
    if (x.ndim != 2 or not 2 <= k < len(x) or x.shape[1] == 0
            or not np.isfinite(x).all() or method not in ("random", "plus")):
        raise ValueError("Invalid input, K or initialization")
    rng = np.random.default_rng(seed)
    # Use the same first draw for paired runs. Duplicate coordinates cannot be
    # selected twice, but all observations retain their weight in later draws.
    indices = [int(rng.integers(len(x)))]
    best = np.full(len(x), np.inf)
    while len(indices) < k:
        delta = x - x[indices[-1]]
        best = np.minimum(best, np.einsum("ij,ij->i", delta, delta))
        available = np.flatnonzero(best > 0)
        if not available.size:
            raise ValueError("Fewer than K distinct points")
        if method == "random":
            index = rng.choice(available)
        else:
            weights = best[available]  # already squared distances
            index = rng.choice(available, p=weights / weights.sum())
        indices.append(int(index))
    return x[indices].copy(), indices
