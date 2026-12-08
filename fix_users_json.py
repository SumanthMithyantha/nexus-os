"""
Repairs users.json after a git merge conflict left <<<<<<< / ======= / >>>>>>> lines in it.

Usage (run from the 'NEXUS OS' project folder, with the server stopped):
    python fix_users_json.py
"""
import json, re, shutil, sys
from collections import Counter

PATH = "users.json"
MARKER = re.compile(r"^(<<<<<<<|=======|>>>>>>>)")

with open(PATH, "r", encoding="utf-8") as f:
    original = f.read()

lines = original.splitlines()
cleaned = [l for l in lines if not MARKER.match(l)]
removed = len(lines) - len(cleaned)

try:
    users = json.loads("\n".join(cleaned))
except json.JSONDecodeError as e:
    sys.exit(f"Still not valid JSON after removing markers ({e}). Nothing was changed.")

shutil.copy(PATH, PATH + ".bak")
with open(PATH, "w", encoding="utf-8") as f:
    json.dump(users, f, indent=4, ensure_ascii=False)

print(f"Removed {removed} conflict marker line(s). {len(users)} user(s) kept.")
print(f"Backup saved as {PATH}.bak")

dupes = [n for n, c in Counter(u.get("username") for u in users).items() if c > 1]
if dupes:
    print("\nWarning: duplicate usernames found:", ", ".join(dupes))
    print("Both merge sides kept an entry. Open users.json and delete the one you don't want.")
