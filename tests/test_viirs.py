import numpy as np
from research.viirs import cells


def test_quality_and_minimum_support():
    aod = np.array([0.0, 0.1, 0.2, 0.3, 0.4, 1.0, -999, np.nan, 2.0, 5.1, 1.0])
    f = dict(
        AOD550=aod,
        Latitude=np.full_like(aod, 26.01),
        Longitude=np.full_like(aod, 91.01),
        QCAll=np.zeros_like(aod),
    )
    f["QCAll"][5] = 1
    f["Longitude"][8] = 90.0
    f["Latitude"][10] = -999
    assert cells(f) == [[200 * 330 + 250, 5, 0.2]]
    f["QCAll"][1] = 2
    assert cells(f) == []
