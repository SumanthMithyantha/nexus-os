# NEXUS OS

### Your Personal Developer Workspace

NEXUS OS is a personal developer dashboard designed to bring productivity, AI assistance, and development tools together in one place.

It features **ECHO AI**, an intelligent programming assistant that helps developers learn, understand code, debug errors, and improve their development workflow.

The project is built using Python and Flask, with a focus on creating a personalized and interactive developer experience.



## Features

### ECHO AI
- AI-powered programming assistant.
- Helps explain programming concepts.
- Assists with debugging and problem-solving.
- Designed to act as a programming mentor.
- Maintains conversation history.

###  Developer Dashboard
- Personalized developer dashboard.
- Live clock.
- Daily XP tracking.
- Developer statistics.
- Interactive dashboard interface.

### Task Management
- Create and manage tasks.
- Mark tasks as completed.
- Delete tasks.
- Track daily productivity.

### XP & Achievement System
- Earn XP by completing tasks.
- Level-based progression.
- Achievement tracking.
- Monitor your development progress.

### User Authentication
- User registration.
- Secure password hashing.
- Login and logout functionality.
- User-specific data.

---

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Flask | Web framework |
| HTML5 | Frontend structure |
| CSS3 | Styling and animations |
| JavaScript | Frontend functionality |
| JSON | Data storage |
| Google Gemini API | ECHO AI integration |
| Git & GitHub | Version control |

---

## Project Structure

```text
NEXUS-OS/
│
├── ai/
│   ├── gemini.py
│   ├── brain.py
│   ├── debugger.py
│   ├── explainer.py
│   └── study.py
│
├── data/
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
├── templates/
│
├── server.py
├── developer.json
├── projects.json
├── users.json
├── .env
└── README.md
```

---

##  Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/SumanthMithyantha/nexus-os.git
```

### 2. Navigate to the Project

```bash
cd nexus-os
```

### 3. Install Dependencies

```bash
pip install flask python-dotenv google-genai
```

### 4. Configure Environment Variables

Create a `.env` file in the root directory.

```env
GEMINI_API_KEY=your_api_key_here
```

Replace `your_api_key_here` with your Google Gemini API key.

**Important:** Never upload your actual API key or `.env` file to GitHub.

### 5. Run the Application

```bash
python server.py
```

### 6. Open in Browser

```text
http://127.0.0.1:5000
```

---

## About ECHO AI

ECHO is the AI assistant integrated into NEXUS OS.

Its goal is to serve as a personal programming mentor rather than just a chatbot.

ECHO is designed to help developers:

- Learn new programming concepts.
- Understand unfamiliar code.
- Identify and fix programming errors.
- Improve problem-solving skills.
- Explore new technologies.

---

## Project Goals

- Build an all-in-one personal developer workspace.
- Integrate AI into everyday development.
- Encourage consistent learning and productivity.
- Make programming more interactive and engaging.
- Explore practical applications of AI and web development.

---

## Development Status

**NEXUS OS is currently under active development.**

New features, improvements, and AI capabilities are being developed and integrated.

---

## Future Plans

- [ ] Improve ECHO AI personality and intelligence.
- [ ] Persistent AI conversation memory.
- [ ] Advanced developer analytics.
- [ ] More productivity tools.
- [ ] Code editor integration.
- [ ] Additional AI-powered developer features.
- [ ] Enhanced user interface.

---

##  Developer

**Sumantha Mithyantha**

Developer and creator of NEXUS OS.

GitHub: [@SumanthMithyantha](https://github.com/SumanthMithyantha)

---

## 📜 License

This project is currently developed for learning and educational purposes.

---

**NEXUS OS — Build. Learn. Develop. Evolve. 🚀**
