from db import get_db

db = get_db()
db.command("ping")
print("MongoDB connected. Database:", db.name)