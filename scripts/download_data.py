"""Downloads the full OSFI returns (~1.1 GB) and the macro series, then rebuilds the extract.
Only needed to refresh the data, the extract is already in the repo.

    python scripts/download_data.py          # into data/raw/osfi and data/raw/macro
    python run.py --osfi-raw data/raw/osfi   # rebuilds data/processed/osfi_big6_extract.csv.gz and runs
"""

import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (research project; big-six-bank-stress-test)"}
OSFI = "https://open.canada.ca/data/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de/resource"
OSFI_FILES = {
    "banks_quarterly_p3.csv": f"{OSFI}/027ee7f8-4b87-45cd-a10f-f95d3a5d4e09/download/banks_quarterly_p3.csv",
    "banks_quarterly_ba.csv": f"{OSFI}/fe7617f7-a676-4966-aae3-c4cfbab4b935/download/banks_quarterly_ba.csv",
    "banks_monthly_m4.csv": f"{OSFI}/d0f6040e-671c-4301-a235-e9e7ba164604/download/banks_monthly_m4.csv",
}
MACRO = {
    "boc_rates.csv": "https://www.bankofcanada.ca/valet/observations/V122514,V122521/csv?start_date=1995-01-01",
    "statcan_unemployment_nhpi.json": ("https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange"
                                       "?vectorIds=%222062815%22,%22111955442%22&startRefPeriod=1995-01-01"
                                       "&endReferencePeriod=2026-12-01"),
    "bis_house_prices_QCAN628BIS.csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=QCAN628BIS",
}


def fetch(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        print(f"skip  {dest.name} (already there)")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with requests.get(url, headers=UA, timeout=600, stream=True) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    except requests.RequestException as e:
        print(f"FAIL  {dest.name}: {e}")
        if dest.exists():
            dest.unlink()
        return False
    print(f"ok    {dest.name} ({dest.stat().st_size / 1e6:,.1f} MB)")
    return True


def fred_table_fallback(dest):
    """FRED sometimes blocks scripted CSV downloads, the plain-text table page has the same data."""
    try:
        r = requests.get("https://fred.stlouisfed.org/data/QCAN628BIS.txt", headers=UA, timeout=60)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"FAIL  FRED table fallback: {e}")
        return False
    rows = re.findall(r"(\d{4}-\d{2}-\d{2})\s+(\d+\.\d+)", re.sub(r"<[^>]+>", " ", r.text))
    dest.write_text("observation_date,QCAN628BIS\n" + "\n".join(f"{d},{v}" for d, v in rows) + "\n",
                    encoding="utf-8")
    print(f"ok    {dest.name} via FRED table page ({len(rows)} quarters)")
    return bool(rows)


def main():
    ok = True
    for name, url in OSFI_FILES.items():
        ok &= fetch(url, ROOT / "data" / "raw" / "osfi" / name)
    for name, url in MACRO.items():
        dest = ROOT / "data" / "raw" / "macro" / name
        if dest.exists():
            dest.unlink()                      # always refresh the macro series
        good = fetch(url, dest)
        if not good and name.startswith("bis_"):
            good = fred_table_fallback(dest)
        ok &= good
    print("\nNext: python run.py --osfi-raw data/raw/osfi" if ok else "\nSome downloads failed; rerun.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
