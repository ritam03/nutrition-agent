"""Download the INDB recipe data into data/raw/.

The INDB repository has no licence file, so its data is not committed to this public repo;
every build downloads it. USDA values are public domain and live in data/usda_snapshot.csv.
"""

import urllib.request

from .paths import INDB_XLSX, RAW_DIR

INDB_URL = ("https://raw.githubusercontent.com/lindsayjaacks/"
            "Indian-Nutrient-Databank-INDB-/main/INDB.xlsx")


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if INDB_XLSX.exists():
        print(f"already present: {INDB_XLSX}")
        return
    print(f"downloading {INDB_URL}")
    urllib.request.urlretrieve(INDB_URL, INDB_XLSX)  # noqa: S310 - fixed https URL
    print(f"saved {INDB_XLSX} ({INDB_XLSX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
