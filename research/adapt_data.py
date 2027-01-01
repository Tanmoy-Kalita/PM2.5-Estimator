"""Separate station-history study with distinct test monitors and publication dates."""

from phase5_data import archive, SITES, CONFIRM, START, END, V
from datetime import timedelta
import sys

CHECK = {
    6943: "Navi Mumbai",
    6978: "Greater Noida",
    7752: "Kalyan",
    233414: "Vrindavan",
    270737: "Manguraha",
    3409322: "Thane",
    3409359: "Dharwad",
    3409396: "Chhal",
    3409397: "Kunjemura",
    3409398: "Milupara",
    3409399: "Tumidih",
    3409426: "Pratapgarh",
    3409435: "Pimpri Chinchwad",
    3409447: "Baran",
    3409455: "Mahad",
    3409470: "Badlapur",
    3409474: "Malegaon",
    3409476: "Belapur",
    3409478: "Mira-Bhayandar",
    3409480: "Virar",
    3409484: "Ulhasnagar",
    3409485: "Bhiwandi",
    3409494: "Dungarpur",
    3409495: "Jalore",
    3410004: "Panchgaon",
    6167988: "Pampore",
    6266792: "Beed",
    6266793: "Hingoli",
    6266794: "Ambernath",
    6266795: "Dombivli",
    6267807: "Machilipatnam",
    6267808: "Eluru",
    6276317: "Nellore",
    6299494: "Khora",
    6314877: "Satara",
    6404322: "Khairthal",
    6418671: "Fatehpur Sikri",
    6425298: "Kurnool",
    6458518: "Srikakulam",
    6458519: "Kakinada",
    6530248: "Paradeep",
}
for group in (archive.CITIES, archive.NEW, archive.ADD, archive.EXTRA, SITES, CONFIRM):
    assert set(group).isdisjoint(CHECK) and set(group.values()).isdisjoint(
        CHECK.values()
    )
if __name__ == "__main__":
    archive.NEW = CHECK
    archive.periods = lambda audit: [(START - timedelta(days=16), END, 1)]
    archive.D = V
    if "--assemble" in sys.argv:
        archive.assemble(True, "local.csv")
    else:
        archive.collect(True)
