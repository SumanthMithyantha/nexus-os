import json
from pathlib import Path

from pymongo import ReplaceOne

from db import get_db

BASE_DIR = Path(__file__).resolve().parent

with open(BASE_DIR / "users.json", "r", encoding="utf-8") as f:
    users = json.load(f)

users_col = get_db()["users"]
users_col.create_index("username", unique=True)

ops = [ReplaceOne({"username": u["username"]}, u, upsert=True) for u in users]
if ops:
    users_col.bulk_write(ops)

print(f"Migrated {len(users)} users. Users now in MongoDB: {users_col.count_documents({})}")