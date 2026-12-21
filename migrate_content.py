import json
from pathlib import Path

from db import get_db

BASE_DIR = Path(__file__).resolve().parent
NAMES = ["developer", "roadmap", "projects", "github", "resources"]

col = get_db()["content"]

for name in NAMES:
    path = BASE_DIR / f"{name}.json"
    if not path.exists():
        print(f"Skipped {name} (file not found)")
        continue
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    col.replace_one({"_id": name}, {"_id": name, "data": data}, upsert=True)
    print(f"Copied {name}")

print("Documents now in MongoDB:", col.count_documents({}))