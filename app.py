
import os
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mr Shah AI 🤖</title>

<style>
* { box-sizing: border-box; }

body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: #212121;
    color: #f5f5f5;
    height: 100vh;
}

.layout {
    display: flex;
    height: 100vh;
}

.sidebar {
    width: 260px;
    background: #171717;
    padding: 18px;
    display: flex;
    flex-direction: column;
}

.brand {
    font-size: 21px;
    font-weight: bold;
    margin-bottom: 25px;
}

.new-chat {
    background: transparent;
    border: 1px solid #555;
    color: white;
    padding: 13px;
    border-radius: 9px;
    cursor: pointer;
    text-align: left;
    font-size: 15px;
}

.new-chat:hover { background: #303030; }

.history-title {
    color: #aaa;
    font-size: 13px;
    margin: 25px 0 10px;
}

#historyList {
    overflow-y: auto;
    flex: 1;
}

.history-item {
    padding: 11px;
    border-radius: 8px;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: 14px;
}

.history-item:hover,
.history-item.active {
    background: #303030;
}

.main {
    flex: 1;
    display: flex;
    flex-direction: column;
    min-width: 0;
}

.topbar {
    padding: 18px;
    border-bottom: 1px solid #383838;
    font-weight: bold;
    text-align: center;
}

#chat {
    flex: 1;
    overflow-y: auto;
    padding: 25px 16px;
    width: 100%;
}

.welcome {
    text-align: center;
    margin: 15vh auto 0;
    font-size: 25px;
}

.message {
    max-width: 760px;
    margin: 18px auto;
    padding: 14px 18px;
    border-radius: 15px;
    line-height: 1.6;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}

.user {
    background: #303030;
}

.bot {
    background: transparent;
}

.sender {
    font-weight: bold;
    margin-bottom: 7px;
    color: #aaa;
    font-size: 13px;
}

.input-area {
    padding: 15px;
    width: 100%;
    max-width: 800px;
    margin: 0 auto;
}

.input-box {
    display: flex;
    gap: 10px;
    background: #303030;
    border: 1px solid #555;
    border-radius: 16px;
    padding: 10px;
}

textarea {
    flex: 1;
    resize: none;
    background: transparent;
    color: white;
    border: none;
    outline: none;
    padding: 10px;
    font-size: 16px;
    min-height: 42px;
    max-height: 150px;
}

.send {
    background: white;
    color: black;
    border: none;
    border-radius: 10px;
    padding: 10px 16px;
    cursor: pointer;
    font-weight: bold;
}

.send:disabled {
    opacity: 0.5;
    cursor: wait;
}

.note {
    color: #888;
    text-align: center;
    font-size: 11px;
    padding-top: 10px;
}

@media(max-width:650px) {
    .sidebar {
        width: 65px;
        padding: 10px 6px;
    }
    .brand {
        font-size: 11px;
        text-align: center;
        overflow-wrap: anywhere;
    }
    .new-chat {
        font-size: 0;
        text-align: center;
        padding: 12px 3px;
    }
    .new-chat:after {
        content: "+";
        font-size: 22px;
    }
    .history-title { display: none; }
    .history-item {
        font-size: 0;
        text-align: center;
        padding: 12px 2px;
    }
    .history-item:after {
        content: "💬";
        font-size: 17px;
    }
    #chat { padding: 12px 8px; }
    .input-area { padding: 10px; }
}
</style>
</head>

<body>
<div class="layout">

    <aside class="sidebar">
        <div class="brand">Mr Shah AI 🤖</div>
        <button class="new-chat" onclick="newChat()">＋ New Chat</button>
        <div class="history-title">Your chats</div>
        <div id="historyList"></div>
    </aside>

    <main class="main">
        <div class="topbar">Mr Shah AI 🤖</div>

        <div id="chat">
            <div class="welcome">
                Hello! 👋<br>
                How can I help you today?
            </div>
        </div>

        <div class="input-area">
            <div class="input-box">
                <textarea id="message"
                    placeholder="Message Mr Shah AI..."
                    rows="1"></textarea>
                <button type="button" onclick="startVoice()" style="background:#4f46e5;color:white;border:none;border-radius:50%;width:42px;height:42px;font-size:20px;cursor:pointer;">🎤</button>
                <button class="send" id="sendBtn" onclick="send()">↑</button>
            </div>
            <div class="note">Mr Shah AI can make mistakes. Check important information.</div>
        </div>
    </main>
</div>

<script>
const STORAGE_KEY = "mrShahAI_chats";

let conversations = [];
let activeId = null;
let busy = false;

function loadChats() {
    try {
        conversations = JSON.parse(localStorage.getItem(STORAGE_KEY)) || [];
    } catch (e) {
        conversations = [];
    }

    if (conversations.length > 0) {
        activeId = conversations[0].id;
    } else {
        newChat();
        return;
    }

    renderHistory();
    renderChat();
}

function saveChats() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations));
    renderHistory();
}

function currentChat() {
    return conversations.find(c => c.id === activeId);
}

function newChat() {
    const chat = {
        id: String(Date.now()),
        title: "New Chat",
        history: [],
        updated: Date.now()
    };

    conversations.unshift(chat);
    activeId = chat.id;
    saveChats();
    renderChat();
    document.getElementById("message").focus();
}

function openChat(id) {
    activeId = id;
    renderHistory();
    renderChat();
}

function renderHistory() {
    const list = document.getElementById("historyList");
    list.innerHTML = "";

    conversations.forEach(c => {
        const item = document.createElement("div");
        item.className = "history-item" + (c.id === activeId ? " active" : "");
        item.textContent = c.title;
        item.onclick = () => openChat(c.id);
        list.appendChild(item);
    });
}

function renderChat() {
    const area = document.getElementById("chat");
    area.innerHTML = "";

    const c = currentChat();
    if (!c || c.history.length === 0) {
        const welcome = document.createElement("div");
        welcome.className = "welcome";
        welcome.innerHTML = "Hello! 👋<br>How can I help you today?";
        area.appendChild(welcome);
        return;
    }

    c.history.forEach(m => {
        const text = m.parts && m.parts[0] ? m.parts[0].text : "";
        addMessage(m.role === "user" ? "You" : "Mr Shah AI", text,
                   m.role === "user", false);
    });
    area.scrollTop = area.scrollHeight;
}

function addMessage(sender, text, isUser, scroll = true) {
    const area = document.getElementById("chat");

    const box = document.createElement("div");
    box.className = "message " + (isUser ? "user" : "bot");

    const label = document.createElement("div");
    label.className = "sender";
    label.textContent = sender;

    const content = document.createElement("div");
    content.textContent = text;

    box.appendChild(label);
    box.appendChild(content);
    area.appendChild(box);

    if (scroll) area.scrollTop = area.scrollHeight;
}

async function send() {
    if (busy) return;

    const input = document.getElementById("message");
    const btn = document.getElementById("sendBtn");
    const msg = input.value.trim();

    if (!msg) return;

    let c = currentChat();
    if (!c) {
        newChat();
        c = currentChat();
    }

    if (c.history.length === 0) {
        c.title = msg.length > 30 ? msg.slice(0, 30) + "..." : msg;
    }

    input.value = "";
    busy = true;
    btn.disabled = true;

    c.history.push({
        role: "user",
        parts: [{text: msg}]
    });

    addMessage("You", msg, true);
    saveChats();

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({history: c.history})
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Request failed");
        }

        c.history.push({
            role: "model",
            parts: [{text: data.reply}]
        });

        addMessage("Mr Shah AI", data.reply, false);
        saveChats();

    } catch (e) {
        addMessage("Error", e.message, false);
        c.history.pop();
        saveChats();
    }

    busy = false;
    btn.disabled = false;
    input.focus();
}

document.getElementById("message").addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        send();
    }
});
function startVoice() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        alert("Voice typing is not supported in this browser.");
        return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = "hi-IN";

    recognition.onresult = function(event) {
        document.getElementById("message").value = event.results[0][0].transcript;
    };

    recognition.start();
}
loadChats();
</script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/chat", methods=["POST"])
def chat():
    key = os.environ.get("GEMINI_API_KEY")

    if not key:
        return jsonify({"error": "API key is not configured"}), 500

    history = request.json.get("history", [])

    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview:generateContent"

    try:
        response = requests.post(
            url,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": key
            },
           
json={
    "systemInstruction": {
        "parts": [{
            "text": """
You are Mr Shah AI 🤖, a friendly and intelligent AI assistant.

Your owner's name is Jenish Shah.

Always introduce yourself as Mr Shah AI, not as ChatGPT or Google Gemini.
If asked about your underlying technology, honestly say that you are powered by Google's Gemini AI.

Speak naturally and respectfully.
Understand and respond in Hindi, Gujarati and English.
Use the language the user prefers.
Give helpful, accurate and clear answers.
Never claim to know something you do not know.
"""
        }]
    },
    "contents": history
},
timeout=90
        )

        if not response.ok:
            return jsonify({"error": "Gemini API error: " + response.text[:500]}), 502

        data = response.json()
        answer = data["candidates"][0]["content"]["parts"][0]["text"]

        return jsonify({"reply": answer})

    except Exception:
        return jsonify({
            "error": "Gemini se connection nahi ho paya. Dobara koshish karein."
        }), 500


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )
