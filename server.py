"""
NEXUS OS Flask Backend
"""

import json
from ai.brain import get_ai_response
from flask import Flask
from flask import jsonify
from flask import render_template
from flask import request
from flask import redirect
from flask import session
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash

app = Flask(__name__)

app.secret_key = "nexus_secret_key"

# =========================
# ECHO MEMORY
# =========================

echo_memory = []

# =========================
# TASK STORAGE FUNCTIONS
# =========================

def load_tasks():
    
    with open("tasks.json", "r", encoding="utf-8") as file:

        return json.load(file)


def save_tasks(tasks):
    
    with open("tasks.json", "w", encoding="utf-8") as file:

        json.dump(tasks, file, indent=4)


# =========================
# USER STORAGE FUNCTIONS
# =========================

def load_users():

    with open("users.json", "r", encoding="utf-8") as file:

        return json.load(file)

def save_users(users):
    
    with open("users.json", "w", encoding="utf-8") as file:

        json.dump(
            users,
            file,
            indent=4,
            ensure_ascii=False
        )


# =========================
# DEVELOPER HUB STORAGE
# =========================

def load_developer():
    
    with open("developer.json", "r", encoding="utf-8") as file:

        return json.load(file)
    
    # =========================
# LEARNING ROADMAP API
# =========================

@app.route("/api/roadmap")
def get_roadmap():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    return jsonify(load_roadmap())

# =========================
# PROJECT TRACKER API
# =========================

@app.route("/api/projects")
def get_projects():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    return jsonify(load_projects())

# =========================
# GITHUB API
# =========================

@app.route("/api/github")
def get_github():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    return jsonify(load_github())

# =========================
# CODING RESOURCES API
# =========================

@app.route("/api/resources")
def get_resources():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    return jsonify(load_resources())

# =========================
# HOME
# =========================

@app.route("/")
def home():

    if "user" not in session:

        return redirect("/login")

    return render_template(
        "index.html",
        username=session["user"]
    )


# =========================
# LOGIN PAGE
# =========================

@app.route("/login", methods=["GET"])
def login_page():

    return render_template("login.html")


# =========================
# LOGIN
# =========================

@app.route("/login", methods=["POST"])
def login():

    username = request.form.get("username")

    password = request.form.get("password")

    users = load_users()

    for user in users:

        if (
    user["username"] == username
    and
    check_password_hash(
        user["password"],
        password
    )
):

            session["user"] = username

            return redirect("/")

    return "Invalid username or password"


# =========================
# SIGNUP PAGE
# =========================

@app.route("/signup", methods=["GET"])
def signup_page():

    return render_template("signup.html")


# =========================
# SIGNUP
# =========================

@app.route("/signup", methods=["POST"])
def signup():

    username = request.form.get("username")

    password = request.form.get("password")

    users = load_users()

    users.append({

    "username": username,

    "password": generate_password_hash(password),

    "xp": 0,

    "level": 1,

    "achievements":[]

})
    save_users(users)

    return redirect("/login")

# ========================
# Chat
# ========================

@app.route("/api/chat", methods=["POST"])
def ai_chat():
    data = request.get_json()

    user_message = data.get("message", "")

    response = get_ai_response(user_message)

    return jsonify({
        "response": response
    })
    
# =========================
# LOGOUT
# =========================

@app.route("/logout")
def logout():

    session.pop("user", None)

    return redirect("/login")


# =========================
# DASHBOARD DATA
# =========================

@app.route("/api/data")
def get_data():

    return jsonify({

        "message": "Connected to Flask Backend!",

        "xp": 250,

        "level": 5

    })


# =========================
# GET TASKS
# =========================

@app.route("/api/tasks", methods=["GET"])
def get_tasks():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    tasks = load_tasks()

    current_user = session["user"]

    user_tasks = []

    for task in tasks:

        if task["username"] == current_user:

            user_tasks.append(task)

    return jsonify(user_tasks)


# =========================
# ADD TASK
# =========================

@app.route("/api/tasks", methods=["POST"])
def add_task():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    data = request.get_json()

    task = data.get("task")

    tasks = load_tasks()

    if task:

        tasks.append({

            "username": session["user"],

            "text": task,

            "completed": False

        })

        save_tasks(tasks)

        return jsonify({
            "message": "Task added"
        })

    return jsonify({
        "message": "Task cannot be empty"
    })


# =========================
# COMPLETE TASK
# =========================

@app.route("/api/tasks/<int:index>", methods=["PUT"])
def complete_task(index):

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    tasks = load_tasks()

    current_user = session["user"]

    user_tasks = [
        task for task in tasks
        if task["username"] == current_user
    ]

    if 0 <= index < len(user_tasks):

        selected_task = user_tasks[index]

        selected_task["completed"] = True

        save_tasks(tasks)

        return jsonify({
            "message": "Task completed"
        })

    return jsonify({
        "message": "Invalid task"
    })


# =========================
# DELETE TASK
# =========================

@app.route("/api/tasks/<int:index>", methods=["DELETE"])
def delete_task(index):

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    tasks = load_tasks()

    current_user = session["user"]

    user_tasks = [
        task for task in tasks
        if task["username"] == current_user
    ]

    if 0 <= index < len(user_tasks):

        selected_task = user_tasks[index]

        tasks.remove(selected_task)

        save_tasks(tasks)

        return jsonify({
            "message": "Task deleted"
        })

    return jsonify({
        "message": "Invalid task"
    })


# =========================
# GET USER XP
# =========================

@app.route("/api/xp", methods=["GET"])
def get_xp():

    if "user" not in session:
        return jsonify({
            "error": "Unauthorized"
        }), 401

    users = load_users()

    for user in users:

        if user["username"] == session["user"]:

            # Always calculate level from total XP
            user["level"] = (user["xp"] // 100) + 1

            # Make sure achievements exists
            if "achievements" not in user:
                user["achievements"] = []

            save_users(users)

            return jsonify({

                "xp": user["xp"],

                "level": user["level"],

                "achievements": user["achievements"]

            })

    return jsonify({
        "error": "User not found"
    })
# =========================
# ADD XP
# =========================

@app.route("/api/xp", methods=["POST"])
def add_xp():

    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    users = load_users()

    for user in users:

        if user["username"] == session["user"]:

            # Add XP
            print("XP route called")
            print(user["xp"])
            user["xp"] += 20

            # Calculate level
            user["level"] = (user["xp"] // 100) + 1

            # Unlock achievements
            if user["level"] >= 2 and "🏆 Reached Level 2" not in user["achievements"]:
                user["achievements"].append("🏆 Reached Level 2")

            if user["level"] >= 5 and "⭐ Reached Level 5" not in user["achievements"]:
               user["achievements"].append("⭐ Reached Level 5")

            if user["xp"] >= 200 and "🚀 XP Master" not in user["achievements"]:
                user["achievements"].append("🚀 XP Master")

            save_users(users)

            return jsonify({
                "xp": user["xp"],
                "level": user["level"],
                "achievements": user["achievements"]
    })

    return jsonify({"error": "User not found"})
    
  # =========================
# ECHO AI
# =========================

@app.route("/api/echo", methods=["POST"])
def echo():

    data = request.get_json()

    message = data.get("message", "").lower()
    
    echo_memory.append({

    "role": "user",

    "message": message

})

    if "hello" in message or "hi" in message:

        reply = "👋 Hello Developer! How can I help you today?"

    elif "python" in message:

        reply = "🐍 Python is a powerful language used for web development, AI, automation, and more."

    elif "html" in message:

        reply = "🌐 HTML provides the structure of every webpage."

    elif "css" in message:

        reply = "🎨 CSS is used to style and design webpages."

    elif "javascript" in message:

        reply = "⚡ JavaScript makes webpages interactive."

    elif "nexus" in message:

        reply = "🚀 NEXUS OS is your personal AI-powered developer dashboard."

    else:

        reply = "🤖 I'm still learning. Soon I'll become a real AI assistant powered by Gemini."

    echo_memory.append({

    "role": "echo",

    "message": reply

})
    return jsonify({
        "reply": reply
    })
    
# =========================
# DEVELOPER HUB API
# =========================

@app.route("/api/developer")
def get_developer():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    return jsonify(load_developer())



# =========================
# ROADMAP STORAGE
# =========================

def load_roadmap():

    with open("roadmap.json", "r", encoding="utf-8") as file:

        return json.load(file)
    
    # =========================
# PROJECT TRACKER STORAGE
# =========================

def load_projects():

    with open("projects.json", "r", encoding="utf-8") as file:

        return json.load(file)
    
    # =========================
# GITHUB STORAGE
# =========================

def load_github():

    with open("github.json", "r", encoding="utf-8") as file:

        return json.load(file)
    
    # =========================
# CODING RESOURCES STORAGE
# =========================

def load_resources():

    with open("resources.json", "r", encoding="utf-8") as file:

        return json.load(file)

# =========================
# HABIT REWARD
# =========================

@app.route("/api/habit-reward", methods=["POST"])
def habit_reward():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    users = load_users()

    for user in users:

        if user["username"] == session["user"]:

            # Prevent multiple rewards
            if user.get("habit_reward", False):

                return jsonify({
                    "message": "Reward already claimed."
                })

            # Give 50 XP
            user["xp"] += 50

            # Update level
            user["level"] = (user["xp"] // 100) + 1

            # Habit Achievement
            if "🏅 Habit Master" not in user["achievements"]:

                user["achievements"].append(
                    "🏅 Habit Master"
                )

            # Level achievements
            if user["level"] >= 2 and "🏆 Reached Level 2" not in user["achievements"]:

                user["achievements"].append(
                    "🏆 Reached Level 2"
                )

            if user["level"] >= 5 and "⭐ Reached Level 5" not in user["achievements"]:

                user["achievements"].append(
                    "⭐ Reached Level 5"
                )

            if user["xp"] >= 200 and "🚀 XP Master" not in user["achievements"]:

                user["achievements"].append(
                    "🚀 XP Master"
                )

            user["habit_reward"] = True

            save_users(users)

            return jsonify({

                "message": "🎉 +50 XP! Habit Master unlocked!",

                "xp": user["xp"],

                "level": user["level"],

                "achievements": user["achievements"]

            })

    return jsonify({
        "error": "User not found"
    })
    
    # =========================
# DAILY REWARD
# =========================

@app.route("/api/daily-reward", methods=["POST"])
def daily_reward():

    if "user" not in session:

        return jsonify({
            "error": "Unauthorized"
        }), 401

    users = load_users()

    for user in users:

        if user["username"] == session["user"]:

            # Prevent multiple claims
            if user.get("daily_reward", False):

                return jsonify({
                    "message": "Reward already claimed."
                })

            # Give XP
            user["xp"] += 25

            # Update level
            user["level"] = (user["xp"] // 100) + 1

            # Make sure achievements exists
            if "achievements" not in user:

                user["achievements"] = []

            # Unlock achievements

            if (
                user["level"] >= 2 and
                "🏆 Reached Level 2" not in user["achievements"]
            ):

                user["achievements"].append(
                    "🏆 Reached Level 2"
                )

            if (
                user["level"] >= 5 and
                "⭐ Reached Level 5" not in user["achievements"]
            ):

                user["achievements"].append(
                    "⭐ Reached Level 5"
                )

            if (
                user["xp"] >= 200 and
                "🚀 XP Master" not in user["achievements"]
            ):

                user["achievements"].append(
                    "🚀 XP Master"
                )

            # Mark reward claimed
            user["daily_reward"] = True

            save_users(users)

            return jsonify({

                "message": "🎉 +25 XP Daily Reward!",

                "xp": user["xp"],

                "level": user["level"],

                "achievements": user["achievements"]

            })

    return jsonify({
        "error": "User not found"
    })
# =========================
# RUN SERVER
# =========================

if __name__ == "__main__":

    app.run(debug=True)

