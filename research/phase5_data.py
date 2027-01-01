"""Fixed new-city test. Reuse the Phase 4 validators without changing its cache."""

from datetime import date
import extreme_data as archive
from extreme_confirm import CONFIRM
from download import CACHE
import sys

V = CACHE / "phase5"
V.mkdir(exist_ok=True)
START = date(2026, 12, 17)
END = date(2026, 12, 28)
SITES = {
    10921: "Gurugram",
    3409459: "Amaravati",
    6452644: "Alwar",
    3409530: "Howrah",
    6458520: "Ghaziabad",
    3409336: "Gandhinagar",
    6947: "Mandikhera",
    6988: "Noida",
    10920: "Faridabad",
    11582: "Madikeri",
    60656: "Kolar",
    223146: "Naharlagun",
    229985: "Bihar Sharif",
    270727: "Kishanganj",
    270729: "Chhapra",
    270730: "Rajgir",
    270774: "Arrah",
    270775: "Araria",
    301670: "Yadgir",
    3409334: "Haveri",
    6290075: "Byrnihat",
    3409379: "Rairangpur",
    3409381: "Nayagarh",
    3409383: "Suakati",
    3409384: "Tensa",
    3409386: "Kalaburgi",
    3409389: "Tumakuru",
    3409400: "Kadapa",
    3409402: "Bharatpur",
    3409404: "Churu",
    3409405: "Dholpur",
    3409407: "Tonk",
    3409408: "Rishikesh",
    3409409: "Kashipur",
    3409410: "Sirohi",
    3409416: "Banswara",
    3409417: "Chittorgarh",
    3409421: "Sawai Madhopur",
    3409422: "Jhunjhunu",
    3409423: "Rajsamand",
    3409428: "Karauli",
    3409429: "Jhalawar",
    3409444: "Jaisalmer",
    3409446: "Sangli",
    3409450: "Nagaur",
    3409452: "Latur",
    3409457: "Ahmednagar",
    3409458: "Amravati",
    3409463: "Jalna",
    3409473: "Dhule",
    3409497: "Karwar",
    3409509: "Barrackpore",
    6194938: "Ujjain",
    6267806: "Guntur",
    6299603: "Modinagar",
    6404323: "Mathura",
    6434209: "Raebareli",
    6435505: "Shamli",
    6458521: "Gajraula",
    6487074: "Baraut",
}
for prior in (archive.CITIES, archive.ADD, archive.NEW, CONFIRM, archive.EXTRA):
    assert set(prior).isdisjoint(SITES) and set(prior.values()).isdisjoint(
        SITES.values()
    )
if __name__ == "__main__":
    archive.D = V
    archive.NEW = SITES
    archive.periods = lambda audit: [(START, END, 1)]
    if "--assemble" in sys.argv:
        archive.assemble(True)
    else:
        archive.collect(True)
