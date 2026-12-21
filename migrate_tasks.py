import json
from pathlib import Path

from db import get_db

BASE_DIR = Path(__file__).resolve().parent

with open(BASE_DIR / "tasks.json", "r", encoding="utf-8") as f:
    tasks = json.load(f)

col = get_db()["tasks"]
col.delete_many({})
if tasks:
    col.insert_many(tasks)

print(f"Copied {len(tasks)} tasks. Tasks now in MongoDB: {col.count_documents({})}")