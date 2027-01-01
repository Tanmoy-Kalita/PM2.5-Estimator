"""Previous audit sites, using only days preceding the new forecast origin."""

from phase5_data import archive, V, START, CONFIRM
from datetime import timedelta

archive.D = V
archive.ADD = {**archive.NEW, **CONFIRM}
archive.CUT = START
archive.periods = lambda audit: [
    (START.replace(month=10, day=2), START - timedelta(days=5), 4)
]
if __name__ == "__main__":
    archive.collect(False)
    archive.assemble(False)
