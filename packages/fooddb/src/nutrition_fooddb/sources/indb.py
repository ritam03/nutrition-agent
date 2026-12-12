"""Read INDB.xlsx (1,014 Indian recipes, values per 100 g)."""

import re
from pathlib import Path

import openpyxl
from nutrition_engine import Nutrients

from ..models import Food
from ..quality import check_dish

_PAREN = re.compile(r"\(([^()]*)\)")


def _num(value: object) -> float:
    try:
        return max(0.0, float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def name_aliases(name: str) -> tuple[str, ...]:
    """'Washed moong dal (Dhuli moong ki dal)' -> ('Washed moong dal', 'Dhuli moong ki dal').

    Slash alternatives are split too: 'Chapati/Roti' -> 'Chapati', 'Roti'.
    """
    parts = [_PAREN.sub("", name).strip(), *_PAREN.findall(name)]
    aliases: list[str] = []
    for part in parts:
        for alt in part.split("/"):
            alt = alt.strip(" ;,")
            if alt and alt.lower() not in (a.lower() for a in aliases):
                aliases.append(alt)
    return tuple(aliases)


def load_indb(path: Path) -> list[Food]:
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = next(rows)
    foods: list[Food] = []
    for values in rows:
        r = dict(zip(header, values, strict=False))
        if not r.get("food_code"):
            continue
        n = Nutrients(
            kcal=_num(r["energy_kcal"]),
            protein_g=_num(r["protein_g"]),
            carbs_g=_num(r["carb_g"]),
            fat_g=_num(r["fat_g"]),
            fibre_g=_num(r["fibre_g"]),
            sugar_g=_num(r["freesugar_g"]),
            sodium_mg=_num(r["sodium_mg"]),
        )
        code = str(r["food_code"]).strip()
        name = str(r["food_name"]).strip()
        foods.append(Food(id=f"indb:{code}", name=name, source="indb", source_ref=code,
                          per_100g=n, aliases=name_aliases(name), flags=check_dish(n)))
    return foods
