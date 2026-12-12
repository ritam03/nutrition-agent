from pathlib import Path

PACKAGE_DIR = Path(__file__).parent
CURATED_DIR = PACKAGE_DIR / "data"
REPO_ROOT = PACKAGE_DIR.parents[3]
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"

INDB_XLSX = RAW_DIR / "INDB.xlsx"
USDA_SR_DIR = RAW_DIR / "usda" / "FoodData_Central_sr_legacy_food_csv_2018-04"
USDA_SNAPSHOT = CURATED_DIR / "usda_snapshot.csv"
FOODS_JSON = PROCESSED_DIR / "foods.json"
