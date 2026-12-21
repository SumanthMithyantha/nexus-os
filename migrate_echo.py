import json
from pathlib import Path

from db import get_db

USERNAME = "Sumantha"

path = Path(__file__).resolve().parent / "data" / "echo_memory.json"
with open(path, "r", encoding="utf-8") as f:
    memory = json.load(f)

if USERNAME not in memory:
    raise SystemExit(f"{USERNAME} not found in echo_memory.json")

col = get_db()["echo_memory"]
col.replace_one({"_id": USERNAME}, {"_id": USERNAME, **memory[USERNAME]}, upsert=True)

print(f"Copied {USERNAME}. Users now in MongoDB: {col.count_documents({})}")