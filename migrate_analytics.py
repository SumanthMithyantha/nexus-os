import json
from pathlib import Path

from db import get_db

DATA_DIR = Path(__file__).resolve().parent / "data"
NAMES = ["xp_log.json", "coding_sessions.json", "goals.json", "study_log.json"]

col = get_db()["analytics"]

for name in NAMES:
    path = DATA_DIR / name
    if not path.exists():
        print(f"Skipped {name} (file not found)")
        continue
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    col.replace_one({"_id": name}, {"_id": name, "data": data}, upsert=True)
    print(f"Copied {name}")

print("Documents now in MongoDB:", col.count_documents({}))