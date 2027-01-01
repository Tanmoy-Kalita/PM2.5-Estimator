"""Paired release decisions. No threshold is estimated here."""


def passes_detection(baseline, challenger):
    return (
        challenger["hits"] > baseline["hits"]
        and challenger["falseAlarms"] <= baseline["falseAlarms"]
        and challenger["falsePositiveRate"] <= 0.1226
    )


def approve(before, after, flag):
    old = before["severe"]
    new = after["severe"]
    # A concentration improvement must not purchase more false alarms.
    reg = (
        after["all"]["mae"] < before["all"]["mae"]
        and after["severe"]["mae"] <= before["severe"]["mae"]
        and after["ordinary"]["mae"] <= 1.05 * before["ordinary"]["mae"]
        and new["falseAlarms"] <= old["falseAlarms"]
        and (new["hits"] >= old["hits"] or passes_detection(old, flag))
    )
    # Only keep a separate detector if it beats the served threshold.
    signal = passes_detection(old, flag) and (not reg or flag["hits"] > new["hits"])
    return dict(regression=reg, detector=signal)
