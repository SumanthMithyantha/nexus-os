// ==========================
// GLOBAL STATE
// ==========================

let xpAlreadyAwarded = false;

// ==========================
// LIVE CLOCK
// ==========================

const liveTime = document.getElementById("live-clock");

if (liveTime) {
    function updateClock() {
        const now = new Date();
        liveTime.textContent = now.toLocaleTimeString();
    }

    setInterval(updateClock, 1000);
    updateClock();
}

// ==========================
// THEME TOGGLE
// ==========================

const themeToggle = document.getElementById("theme-toggle");

if (themeToggle) {
    themeToggle.addEventListener("click", () => {
        document.body.classList.toggle("light-mode");
    });
}

// ==========================
// XP SYSTEM (BACKEND)
// ==========================

const xpText = document.getElementById("xp-text");
const levelText = document.getElementById("level-text");
const xpFill = document.getElementById("xp-fill");

async function loadXP() {

    const response = await fetch("/api/xp");

    const data = await response.json();

    const xp = data.xp;

    const level = data.level;

    levelText.textContent = `LEVEL ${level}`;

    // Current level starts at
    const levelStart = (level - 1) * 100;

    // Current level ends at
    const levelEnd = level * 100;

    xpText.textContent = `${xp} / ${levelEnd} XP`;

    // Progress within current level
    const currentXP = xp - levelStart;

    const percent = (currentXP / 100) * 100;

animateProgressBar(xpFill, percent);}


// ==========================
// ACHIEVEMENTS
// ==========================

async function loadAchievements() {

    const response = await fetch("/api/xp");

    const data = await response.json();

    const achievementList =
    document.getElementById("achievement-list");

    achievementList.innerHTML = "";

    data.achievements.forEach(item => {

        const li = document.createElement("li");

        li.textContent = item;

        achievementList.appendChild(li);

    });

}


// ==========================
// NOTES SYSTEM
// ==========================

const notesInput = document.getElementById("notes-input");

if (notesInput) {
    notesInput.value = localStorage.getItem("nexusNotes") || "";

    notesInput.addEventListener("input", () => {
        localStorage.setItem("nexusNotes", notesInput.value);
    });
}

// ==========================
// TODO SYSTEM
// ==========================

const todoInput = document.getElementById("todo-input");
const addTaskBtn = document.getElementById("add-task-btn");
const taskList = document.getElementById("task-list");

async function loadTasks() {
    const response = await fetch("/api/tasks");
    const tasks = await response.json();

    taskList.innerHTML = "";

    tasks.forEach((task, index) => {
        const li = document.createElement("li");

        li.classList.add("task-item");

        if (task.completed) {
            li.classList.add("completed");
        }

        li.innerHTML = `
            <span>${task.text}</span>
            <div class="task-buttons">
                <button onclick="completeTask(${index})">✅</button>
                <button onclick="deleteTask(${index})">❌</button>
            </div>
        `;

        taskList.appendChild(li);
    });
}

async function addTask() {
    const task = todoInput.value.trim();
    if (!task) return;

    await fetch("/api/tasks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task })
    });

    todoInput.value = "";

    loadTasks();
    loadXP();
    loadAchievements();
}

async function completeTask(index) {
    await fetch(`/api/tasks/${index}`, { method: "PUT" });

    await fetch("/api/xp", { method: "POST" });

    loadTasks();
    loadXP();
    loadAchievements();
}

async function deleteTask(index) {
    await fetch(`/api/tasks/${index}`, { method: "DELETE" });
    loadTasks();
}

if (addTaskBtn) {
    addTaskBtn.addEventListener("click", addTask);
}

// ==========================
// DEVELOPER HUB
// ==========================

async function loadDeveloper() {
    const response = await fetch("/api/developer");
    const skills = await response.json();

    const developerList = document.getElementById("developer-list");
    developerList.innerHTML = "";

    skills.forEach(skill => {
        const div = document.createElement("div");

        div.className = "skill";

        div.innerHTML = `
            <div class="skill-name">
                <span>${skill.skill}</span>
                <span>${skill.progress}%</span>
            </div>

            <div class="skill-bar">
                <div class="skill-fill" style="width:${skill.progress}%"></div>
            </div>
        `;

        developerList.appendChild(div);
    });
}

// =========================
// LEARNING ROADMAP
// =========================

async function loadRoadmap() {

    const response = await fetch("/api/roadmap");

    const roadmap = await response.json();

    const roadmapList =
        document.getElementById("roadmap-list");

    roadmapList.innerHTML = "";

    roadmap.forEach(section => {

        const sectionDiv = document.createElement("div");

        sectionDiv.className = "roadmap-section";

        sectionDiv.innerHTML = `
            <h4>${section.category}</h4>
        `;

        section.topics.forEach(topic => {

            const topicDiv = document.createElement("div");

            topicDiv.className = "roadmap-topic";

            let icon = "⬜";

            if (topic.status === "Completed") {

                icon = "✅";

            } else if (topic.status === "In Progress") {

                icon = "🟡";

            }

            topicDiv.innerHTML = `
                ${icon} ${topic.name}
            `;

            sectionDiv.appendChild(topicDiv);

        });

        roadmapList.appendChild(sectionDiv);

    });

}

// =========================
// CODING RESOURCES
// =========================

async function loadResources() {

    const response = await fetch("/api/resources");

    const resources = await response.json();

    const resourcesList =
        document.getElementById("resources-list");

    resourcesList.innerHTML = "";

    resources.forEach(resource => {

        const a = document.createElement("a");

        a.className = "resource-item";

        a.href = resource.url;

        a.target = "_blank";

        a.innerHTML = `
            <span>${resource.icon}</span>
            <span>${resource.name}</span>
        `;

        resourcesList.appendChild(a);

    });

}
// =========================
// PROJECT TRACKER
// =========================

async function loadProjects() {

    const response = await fetch("/api/projects");

    const projects = await response.json();

    const projectList =
        document.getElementById("project-list");

    projectList.innerHTML = "";

    projects.forEach(project => {

        const div = document.createElement("div");

        div.className = "project";

        div.innerHTML = `

            <div class="project-name">

                <span>${project.name}</span>

                <span>${project.progress}%</span>

            </div>

            <div class="project-bar">

                <div
                    class="project-fill"
                    style="width:${project.progress}%"
                ></div>

            </div>

        `;

        projectList.appendChild(div);

    });

}
// ==========================
// GITHUB PROGRESS
// ==========================

async function loadGithub() {

    const response = await fetch("/api/github");

    const github = await response.json();

    const githubInfo =
        document.getElementById("github-info");

    githubInfo.innerHTML = `

        <div class="github-stat">
            📂 Repositories
            <span>${github.repositories}</span>
        </div>

        <div class="github-stat">
            💾 Commits
            <span>${github.commits}</span>
        </div>

        <div class="github-stat">
            🔀 Pull Requests
            <span>${github.pull_requests}</span>
        </div>

        <div class="github-stat">
            👥 Followers
            <span>${github.followers}</span>
        </div>

        <div class="github-progress">

            <div
                class="github-fill"
                style="width:${github.progress}%">
            </div>

        </div>

        <p class="github-text">
            Contribution Level : ${github.progress}%
        </p>

    `;

}
// ==========================
// ECHO CHAT
// ==========================

const sendBtn = document.getElementById("send-btn");
const voiceBtn = document.getElementById("voice-btn");
const echoInput = document.getElementById("echo-input");
const chatMessages = document.getElementById("chat-messages");

let chatHistory = [];

// --------------------------
// Load Chat History
// --------------------------

window.addEventListener("load", loadChatHistory);

function loadChatHistory() {

    const savedHistory =
        JSON.parse(localStorage.getItem("echoHistory"));

    if (!savedHistory) return;

    chatHistory = savedHistory;

    chatMessages.innerHTML = "";

    chatHistory.forEach(chat => {

        addMessage(chat.message, chat.sender);

    });

}

// --------------------------
// Display Message
// --------------------------

function addMessage(message, sender) {

    const div = document.createElement("div");

    div.textContent = message;

    div.className =
        sender === "user"
            ? "user-message"
            : "echo-message";

    chatMessages.appendChild(div);

    chatMessages.scrollTop =
        chatMessages.scrollHeight;

}

// --------------------------
// Send Message
// --------------------------

async function sendMessage() {

    const message = echoInput.value.trim();

    if (!message) return;

    // Show user message
    addMessage(message, "user");

    chatHistory.push({

        sender: "user",

        message: message

    });

    localStorage.setItem(

        "echoHistory",

        JSON.stringify(chatHistory)

    );

    echoInput.value = "";

    // Typing animation

    const typing =
        document.createElement("div");

    typing.className = "echo-message";

    typing.textContent =
        "🤖 ECHO is thinking...";

    chatMessages.appendChild(typing);

    chatMessages.scrollTop =
        chatMessages.scrollHeight;

    try {

        const response =
            await fetch("/api/chat", {

                method: "POST",

                headers: {

                    "Content-Type": "application/json"

                },

                body: JSON.stringify({

                    message: message

                })

            });

        const data =
            await response.json();

        await new Promise(resolve =>
            setTimeout(resolve, 800)
        );

        typing.remove();

        addMessage(data.response, "echo");

chatHistory.push({
    sender: "echo",
    message: data.response
});

        localStorage.setItem(

            "echoHistory",

            JSON.stringify(chatHistory)

        );

    }

    catch (error) {

        typing.remove();

        addMessage(
            "⚠ Unable to contact ECHO.",
            "echo"
        );

        console.error(error);

    }

}

// --------------------------
// Events
// --------------------------

if (sendBtn) {

    sendBtn.addEventListener(
        "click",
        sendMessage
    );

}

if (echoInput) {

    echoInput.addEventListener(
        "keypress",
        function (e) {

            if (e.key === "Enter") {

                sendMessage();

            }

        }
    );

}
// ==========================
// DAILY GOALS + XP CONNECTION
// ==========================

const goalChecks = document.querySelectorAll(".goal-check");
const goalFill = document.getElementById("goal-fill");
const goalText = document.getElementById("goal-text");

function updateGoals() {
    let completed = 0;

    goalChecks.forEach(goal => {
        if (goal.checked) completed++;
    });

    const total = goalChecks.length;
    const percentage = (completed / total) * 100;

    goalFill.style.width = percentage + "%";
    goalText.textContent = `${completed} / ${total} Goals Completed`;

    // ==========================
    // XP TRIGGER
    // ==========================

    if (completed === total && !xpAlreadyAwarded) {
        awardGoalXP();
        xpAlreadyAwarded = true;
    }

    if (completed < total) {
        xpAlreadyAwarded = false;
    }
}

async function awardGoalXP() {
    await fetch("/api/xp", { method: "POST" });

    loadXP();
    loadAchievements();

    console.log("🏆 +XP awarded for completing all goals");
}

goalChecks.forEach(goal => {
    goal.addEventListener("change", updateGoals);
});

updateGoals();

// ==========================
// INITIAL LOAD (ONLY ONCE)
// ==========================

loadTasks();
loadXP();
loadAchievements();
loadDeveloper();
loadRoadmap();
loadResources();
loadProjects();
loadGithub();

// ==========================
// CALENDAR
// ==========================

const monthYear =
document.getElementById("month-year");

const calendarGrid =
document.getElementById("calendar-grid");

const prevMonth =
document.getElementById("prev-month");

const nextMonth =
document.getElementById("next-month");

let currentDate =
new Date();

function loadCalendar(){

    calendarGrid.innerHTML = "";

    const year =
    currentDate.getFullYear();

    const month =
    currentDate.getMonth();

    const firstDay =
    new Date(year, month, 1).getDay();

    const totalDays =
    new Date(year, month + 1, 0).getDate();

    const months = [

        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December"

    ];

    monthYear.textContent =
    `${months[month]} ${year}`;

    // Empty boxes before the 1st day

    for(let i = 0; i < firstDay; i++){

        const empty =
        document.createElement("div");

        calendarGrid.appendChild(empty);

    }

    // Days

    for(let day = 1; day <= totalDays; day++){

        const cell =
        document.createElement("div");

        cell.className =
        "calendar-day";

        cell.textContent =
        day;

        const today =
        new Date();

        if(

            day === today.getDate() &&

            month === today.getMonth() &&

            year === today.getFullYear()

        ){

            cell.classList.add("today");

        }

        calendarGrid.appendChild(cell);

    }

}

// Previous Month

prevMonth.addEventListener("click", () => {

    currentDate.setMonth(

        currentDate.getMonth() - 1

    );

    loadCalendar();

});

// Next Month

nextMonth.addEventListener("click", () => {

    currentDate.setMonth(

        currentDate.getMonth() + 1

    );

    loadCalendar();

});

// Initial Load

loadCalendar();

// ==========================
// HABIT REWARD
// ==========================

async function giveHabitReward() {

    const response = await fetch("/api/habit-reward", {

        method: "POST"

    });

    const data = await response.json();

    if (data.message) {

        alert(data.message);

    }

    loadXP();

    loadAchievements();

}

// ==========================
// HABIT TRACKER
// ==========================

const habitChecks =
document.querySelectorAll(".habit-check");

const habitFill =
document.getElementById("habit-fill");

const habitText =
document.getElementById("habit-text");

function updateHabits(){

    let completed = 0;

    habitChecks.forEach((habit, index) => {

        if(habit.checked){

            completed++;

        }

        localStorage.setItem(
            "habit" + index,
            habit.checked
        );

    });

    const percent =
    (completed / habitChecks.length) * 100;

    habitFill.style.width =
    percent + "%";

    habitText.textContent =
    `${completed} / ${habitChecks.length} Habits Completed`;
    // Give reward when all habits are completed

if(completed === habitChecks.length){

    giveHabitReward();

}

}
async function giveHabitReward() {

    const response = await fetch("/api/habit-reward", {

        method: "POST"

    });

    const data = await response.json();

    alert(data.message);

    loadXP();

    loadAchievements();

}


// Restore saved habits

habitChecks.forEach((habit, index) => {

    const saved =
    localStorage.getItem("habit" + index);

    if(saved === "true"){

        habit.checked = true;

    }

    habit.addEventListener(
        "change",
        updateHabits
    );

});

updateHabits();

// ==========================
// PASSWORD GENERATOR
// ==========================

const generateBtn =
document.getElementById("generate-password");

const copyBtn =
document.getElementById("copy-password");

const passwordOutput =
document.getElementById("generated-password");

generateBtn.addEventListener("click", generatePassword);

copyBtn.addEventListener("click", copyPassword);

function generatePassword() {

    const length =
    parseInt(
        document.getElementById("password-length").value
    );

    const useUpper =
    document.getElementById("uppercase").checked;

    const useLower =
    document.getElementById("lowercase").checked;

    const useNumbers =
    document.getElementById("numbers").checked;

    const useSymbols =
    document.getElementById("symbols").checked;

    const upper =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

    const lower =
    "abcdefghijklmnopqrstuvwxyz";

    const numbers =
    "0123456789";

    const symbols =
    "!@#$%^&*()_-+=<>?/{}[]";

    let characters = "";

    if (useUpper) characters += upper;

    if (useLower) characters += lower;

    if (useNumbers) characters += numbers;

    if (useSymbols) characters += symbols;

    if (characters === "") {

        alert("Select at least one option.");

        return;

    }

    let password = "";

    for (let i = 0; i < length; i++) {

        const randomIndex =
        Math.floor(Math.random() * characters.length);

        password += characters[randomIndex];

    }

    passwordOutput.value = password;

}

function copyPassword() {

    if (passwordOutput.value === "") {

        alert("Generate a password first.");

        return;

    }

    navigator.clipboard.writeText(
        passwordOutput.value
    );

    alert("Password copied!");
}
// ==========================
// PASSWORD STRENGTH CHECKER
// ==========================

const checkStrengthBtn =
document.getElementById("check-strength");

const strengthInput =
document.getElementById("strength-input");

const strengthResult =
document.getElementById("strength-result");

checkStrengthBtn.addEventListener(
    "click",
    checkPasswordStrength
);

function checkPasswordStrength(){

    const password = strengthInput.value;

    let score = 0;

    // Length
    if(password.length >= 8){
        score++;
    }

    // Uppercase
    if(/[A-Z]/.test(password)){
        score++;
    }

    // Lowercase
    if(/[a-z]/.test(password)){
        score++;
    }

    // Numbers
    if(/[0-9]/.test(password)){
        score++;
    }

    // Symbols
    if(/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password)){
        score++;
    }

    if(score <= 2){

        strengthResult.textContent = "🔴 Strength: Weak";
        strengthResult.style.color = "#ff4d4d";

    }

    else if(score <= 4){

        strengthResult.textContent = "🟡 Strength: Medium";
        strengthResult.style.color = "#ffd54f";

    }

    else{

        strengthResult.textContent = "🟢 Strength: Strong";
        strengthResult.style.color = "#32d74b";

    }

}
// ==========================
// CYBER LEARNING TRACKER
// ==========================

const cyberChecks =
document.querySelectorAll(".cyber-check");

const cyberProgressFill =
document.getElementById("cyber-progress-fill");

const cyberProgressText =
document.getElementById("cyber-progress-text");

function updateCyberProgress(){

    let completed = 0;

    cyberChecks.forEach((check, index)=>{

        if(check.checked){

            completed++;

        }

        localStorage.setItem(
            "cyber" + index,
            check.checked
        );

    });

    const percent =
    (completed / cyberChecks.length) * 100;

    cyberProgressFill.style.width =
    percent + "%";

    cyberProgressText.textContent =
    completed + " / " +
    cyberChecks.length +
    " Completed";

}

// Restore saved progress

cyberChecks.forEach((check, index)=>{

    const saved =
    localStorage.getItem("cyber" + index);

    if(saved === "true"){

        check.checked = true;

    }

    check.addEventListener(
        "change",
        updateCyberProgress
    );

});

updateCyberProgress();

// ==========================
// SECURITY TIPS
// ==========================

const securityTips = [

    "🔒 Never reuse the same password on multiple websites.",

    "🛡 Enable Two-Factor Authentication (2FA) whenever possible.",

    "📧 Never click suspicious email links or attachments.",

    "🌐 Always check that a website uses HTTPS.",

    "💻 Keep your operating system and software updated.",

    "🔑 Use a password manager for strong passwords.",

    "📱 Lock your devices with a PIN or biometric authentication.",

    "☁ Back up important files regularly.",

    "🚫 Never share your passwords with anyone.",

    "🕵 Be careful when using public Wi-Fi networks."

];

const securityTip =
document.getElementById("security-tip");

const nextSecurityTip =
document.getElementById("next-security-tip");

nextSecurityTip.addEventListener(
    "click",
    showSecurityTip
);

function showSecurityTip(){

    const randomIndex =
    Math.floor(
        Math.random() * securityTips.length
    );

    securityTip.textContent =
    securityTips[randomIndex];

}

// Show one tip when the page loads
showSecurityTip();

// ==========================
// BADGES
// ==========================

const badgesContainer =
document.getElementById("badges-container");

async function loadBadges(){

    try{

        const response =
        await fetch("/api/xp");

        const data =
        await response.json();

        badgesContainer.innerHTML = "";

        if(data.achievements.length === 0){

            badgesContainer.innerHTML = `

                <div class="badge locked">

                    🔒 No Badges Yet

                </div>

            `;

            return;

        }

        data.achievements.forEach((badge)=>{

            const badgeElement =
            document.createElement("div");

            badgeElement.className =
            "badge";

            badgeElement.textContent =
            badge;

            badgesContainer.appendChild(
                badgeElement
            );

        });

    }

    catch(error){

        console.error(error);

    }

}

loadBadges();

// ==========================
// DAILY REWARD
// ==========================

const claimRewardBtn =
document.getElementById("claim-daily-reward");

const rewardText =
document.getElementById("daily-reward-text");

claimRewardBtn.addEventListener(
    "click",
    claimDailyReward
);

async function claimDailyReward(){

    const response =
    await fetch("/api/daily-reward",{

        method:"POST"

    });

    const data =
    await response.json();

    if(data.message === "Reward already claimed."){

        rewardText.innerHTML =
        "✅ Reward already claimed.<br>Come back tomorrow.";

        claimRewardBtn.disabled = true;

        claimRewardBtn.textContent =
        "Claimed";

        return;

    }

    rewardText.innerHTML =
    "🎉 Daily Reward Claimed!<br><strong>+25 XP</strong>";

    claimRewardBtn.disabled = true;

    claimRewardBtn.textContent =
    "Claimed";

    // Refresh dashboard

    loadXP();

    loadBadges();

}
// ==========================
// PROGRESS BAR ANIMATION
// ==========================

function animateProgressBar(bar, targetWidth){

    let currentWidth = 0;

    bar.style.width = "0%";

    const animation = setInterval(() => {

        if(currentWidth >= targetWidth){

            clearInterval(animation);

        }else{

            currentWidth++;

            bar.style.width = currentWidth + "%";

        }

    }, 10);

}