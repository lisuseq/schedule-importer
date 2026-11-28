import json
from pathlib import Path

CONF_DIR = Path(__file__).resolve().parent.parent / "conf"


def load_colors():
    with open(CONF_DIR / "colors.json", encoding="utf-8") as f:
        return json.load(f)