"""How the fictional ad platform records converting paths.

These probabilities are the tracking system, not the sales equation. A
conversion whose true source is CTV is usually logged with paid search as
the last click. The attribution method sees only the paths.
"""

# Integer weights per thousand, so the split of cents is exact.
PATH_WEIGHTS = {
    "baseline": (
        ("paid_search", 420),
        ("paid_social", 70),
        ("display", 30),
        ("ctv", 10),
        ("email", 60),
        ("direct", 250),
        ("ctv > paid_search", 100),
        ("display > paid_search", 60),
    ),
    "paid_search": (
        ("paid_search", 800),
        ("paid_search > direct", 80),
        ("paid_social", 40),
        ("direct", 80),
    ),
    "paid_social": (
        ("paid_social", 450),
        ("paid_social > paid_search", 250),
        ("paid_search", 150),
        ("direct", 150),
    ),
    "display": (
        ("display", 220),
        ("display > paid_search", 400),
        ("paid_search", 180),
        ("direct", 200),
    ),
    "ctv": (
        ("ctv", 80),
        ("ctv > paid_search", 550),
        ("ctv > paid_social", 150),
        ("paid_search", 120),
        ("direct", 100),
    ),
    "email": (
        ("email", 720),
        ("email > paid_search", 100),
        ("paid_search", 80),
        ("direct", 100),
    ),
}


def assert_weights() -> None:
    for source, rows in PATH_WEIGHTS.items():
        total = sum(weight for _, weight in rows)
        if total != 1000:
            raise AssertionError(f"{source} path weights sum to {total}, not 1000")
