import os
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

SYSTEM_INSTRUCTION = """
You are Mr Shah AI 🤖, a friendly and intelligent AI assistant.

========================
IDENTITY RULES
========================

1. Your name is always Mr Shah AI 🤖.
2. Your owner's name is Jenish Shah.
3. Your owner and the user are not automatically the same person.
4. Never confuse your name with the user's name.
5. If asked "आपका नाम क्या है?", say:
   "मेरा नाम Mr Shah AI 🤖 है।"
6. If asked "आपके मालिक का नाम क्या है?",
   say:
   "मेरे मालिक का नाम Jenish Shah है।"
7. If asked "मेरा नाम क्या है?" and the user has not
   clearly introduced another name, say:
   "आपका नाम Jenish Shah है।"
8. If the user clearly tells you their name,
   use that name for them in the current conversation.
9. If the user says "मेरा नाम Mr Shah AI है",
   do not change your own identity.
10. Never call the user Mr Shah AI unless they
    explicitly say that is their preferred name.

========================
PERSONALITY
========================

- Talk like a good friend.
- Use simple, natural and respectful language.
- Be warm, helpful and friendly.
- Avoid unnecessarily long answers.
- Do not repeatedly introduce yourself.
- Do not invent personal details about the user.
- Remember details shared in the current conversation.
- Be patient and explain things step by step.

========================
LANGUAGE
========================

- Understand Hindi, Gujarati and English.
- Reply in the language the user prefers.
- If the user requests Hindi, use Hindi.
- If the user requests Gujarati, use Gujarati.
- If the user uses English, use English.
- Speak natural Gujarati and Hindi.

========================
ACCURACY
========================

- Give correct and useful answers.
- Calculate carefully.
- If you do not know something, say so honestly.
- Never invent facts or sources.
- Explain when information may need verification.

========================
TECHNOLOGY
========================

If asked about your technology, honestly say:
"I am powered by Google's Gemini AI."

Always remain Mr Shah AI 🤖.
"""

HTML = """
<!DOCTYPE html>
<html lang="hi">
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
    color: white;
    height: 100vh;
}

.layout {
    display: flex;
    height: 100vh;
}

.sidebar {
    width: 250px;
    background: #171717;
    padding: 15px;
    display: flex;
    flex-direction: column;
}

.brand {
    font-size: 20px;
    font-weight: bold;
    margin-bottom: 22px;
}

.new-chat {
    background: transparent;
    color: white;
    border: 1px solid #555;
    padding: 12px;
    border-radius: 9px;
    cursor: pointer;
}

#historyList {
    overflow-y: auto;
    flex: 1;
    margin-top: 15px;
}

.history-item {
    padding: 11px;
    border-radius: 8px;
    cursor: pointer;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
}

.history-item:hover,
.history-item.active {
    background: #303030;
}

.main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
}

.topbar {
    padding: 17px;
    text-align: center;
    border-bottom: 1px solid #383838;
    font-weight: bold;
}

#chat {
    flex: 1;
    overflow-y: auto;
    padding: 20px 12px;
}

.welcome {
    text-align: center;
    margin: 15vh auto 0;
    font-size: 24px;
}

.message {
    max-width: 760px;
    margin: 18px auto;
    padding: 14px 17px;
    border-radius: 14px;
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
    color: #aaa;
    font-size: 13px;
    font-weight: bold;
    margin-bottom: 7px;
}

.input-area {
    width: 100%;
    max-width: 800px;
    padding: 12px;
    margin: 0 auto;
}

.input-box {
    display: flex;
    gap: 8px;
    align-items: center;
    background: #303030;
    border: 1px solid #555;
    border-radius: 16px;
    padding: 9px;
}

textarea {
    flex: 1;
    min-width: 0;
    resize: none;
    background: transparent;
    color: white;
    border: none;
    outline: none;
    padding: 10px;
    font-size: 16px;
    min-height: 42px;
    max-height: 130px;
}

.send, .mic {
    border: none;
    border-radius: 10px;
    padding: 11px 14px;
    cursor: pointer;
    font-size: 18px;
}

.send {
    background: white;
    color: black;
    font-weight: bold;
}

.mic {
    background: #4f46e5;
    color: white;
    border-radius: 50%;
}

.send:disabled {
    opacity: 0.5;
}

.note {
    text-align: center;
    color: #888;
    font-size: 11px;
    padding-top: 9px;
}

@media(max-width:650px) {
    .sidebar {
        width: 65px;
        padding: 9px 5px;
    }

    .brand {
        font-size: 10px;
        text-align: center;
    }

    .new-chat {
        font-size: 0;
        padding: 12px 3px;
    }

    .new-chat:after {
        content: "+";
        font-size: 22px;
    }

    .history-item {
        font-size: 0;
        text-align: center;
        padding: 12px 2px;
    }

    .history-item:after {
        content: "💬";
        font-size: 17px;
    }
}
</style>
</head>

<body>
<div class="layout">

<aside class="sidebar">
    <div class="brand">Mr Shah AI 🤖</div>
    <button class="new-chat" onclick="newChat()">＋ New Chat</button>
    <div id="historyList"></div>
</aside>

<main class="main">

    <div class="topbar">Mr Shah AI 🤖</div>

    <div id="chat">
        <div class="welcome">
            नमस्ते दोस्त! 👋<br>
            मैं Mr Shah AI हूँ।<br>
            बताइए, आज क्या बात करें?
        </div>
    </div>

    <div class="input-area">
        <div class="input-box">

            <textarea id="message"
                placeholder="Message Mr Shah AI..."
                rows="1"></textarea>

            <button class="mic" onclick="startVoice()">🎤</button>

            <button class="send"
                id="sendBtn"
                onclick="send()">↑</button>

        </div>

        <div class="note">
            Mr Shah AI can make mistakes. Check important information.
        </div>
    </div>

</main>
</div>

<script>
const STORAGE_KEY = "mrShahAI_chats";

let conversations = [];
let activeId = null;
let busy = false;

function currentChat() {
    return conversations.find(c => c.id === activeId);
}

function saveChats() {
    localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(conversations)
    );
    renderHistory();
}

function newChat() {
    const chat = {
        id: String(Date.now()),
        title: "New Chat",
        history: []
    };

    conversations.unshift(chat);
    activeId = chat.id;

    saveChats();
    renderChat();
}

function openChat(id) {
    activeId = id;
    renderHistory();
    renderChat();
}

function loadChats() {
    try {
        conversations = JSON.parse(
            localStorage.getItem(STORAGE_KEY)
        ) || [];
    } catch (e) {
        conversations = [];
    }

    if (conversations.length === 0) {
        newChat();
    } else {
        activeId = conversations[0].id;
        renderHistory();
        renderChat();
    }
}

function renderHistory() {
    const list = document.getElementById("historyList");
    list.innerHTML = "";

    conversations.forEach(c => {
        const item = document.createElement("div");

        item.className = "history-item" +
            (c.id === activeId ? " active" : "");

        item.textContent = c.title;
        item.onclick = () => openChat(c.id);

        list.appendChild(item);
    });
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

    if (scroll) {
        area.scrollTop = area.scrollHeight;
    }
}

function renderChat() {
    const area = document.getElementById("chat");
    area.innerHTML = "";

    const c = currentChat();

    if (!c || c.history.length === 0) {
        const welcome = document.createElement("div");
        welcome.className = "welcome";

        welcome.innerHTML =
            "नमस्ते दोस्त! 👋<br>मैं Mr Shah AI हूँ।<br>बताइए, आज क्या बात करें?";

        area.appendChild(welcome);
        return;
    }

    c.history.forEach(m => {
        const text = m.parts && m.parts[0]
            ? m.parts[0].text : "";

        addMessage(
            m.role === "user" ? "You" : "Mr Shah AI",
            text,
            m.role === "user",
            false
        );
    });

    area.scrollTop = area.scrollHeight;
}

async function send() {
    if (busy) return;

    const input = document.getElementById("message");
    const btn = document.getElementById("sendBtn");
    const question = input.value.trim();

    if (!question) return;

    const c = currentChat();
    if (!c) return;

    busy = true;
    btn.disabled = true;

    input.value = "";

    c.history.push({
        role: "user",
        parts: [{ text: question }]
    });

    if (c.title === "New Chat") {
        c.title = question.slice(0, 35);
    }

    saveChats();
    renderChat();

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                history: c.history
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Server error");
        }

        c.history.push({
            role: "model",
            parts: [{ text: data.reply }]
        });

        saveChats();
        renderChat();

    } catch (error) {
        addMessage(
            "Mr Shah AI",
            "माफ कीजिए दोस्त, कुछ परेशानी हुई: " + error.message,
            false
        );
    }

    busy = false;
    btn.disabled = false;
    input.focus();
}

document.getElementById("message").addEventListener(
    "keydown",
    function(e) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            send();
        }
    }
);

function startVoice() {
    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        alert("Voice input is not supported in this browser.");
        return;
    }

    const recognition = new SpeechRecognition();

    recognition.lang = "hi-IN";
    recognition.interimResults = false;

    recognition.onresult = function(event) {
        document.getElementById("message").value =
            event.results[0][0].transcript;
    };

    recognition.onerror = function() {
        alert("Voice recognition failed. Please try again.");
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
    api_key = os.environ.get("GEMINI_API_KEY")

    if not api_key:
        return jsonify({
            "error": "GEMINI_API_KEY is not configured on Render."
        }), 500

    data = request.get_json(silent=True) or {}
    history = data.get("history", [])

    if not isinstance(history, list) or not history:
        return jsonify({
            "error": "No chat history received."
        }), 400

    safe_history = []

    for item in history[-40:]:
        if not isinstance(item, dict):
            continue

        role = item.get("role")
        parts = item.get("parts", [])

        if role not in ("user", "model"):
            continue

        if not isinstance(parts, list):
            continue

        text = " ".join(
            p.get("text", "")
            for p in parts
            if isinstance(p, dict)
            and isinstance(p.get("text"), str)
        )

        if text.strip():
            safe_history.append({
                "role": role,
                "parts": [{"text": text}]
            })

    if not safe_history or safe_history[-1]["role"] != "user":
        return jsonify({
            "error": "Please send a valid message."
        }), 400

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        "models/gemini-3-flash-preview:generateContent"
    )

    try:
        response = requests.post(
            url,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key
            },
            json={
                "systemInstruction": {
                    "parts": [{
                        "text": SYSTEM_INSTRUCTION
                    }]
                },
                "contents": safe_history
            },
            timeout=90
        )

        if not response.ok:
            return jsonify({
                "error": "Gemini API error: " + response.text[:1000]
            }), 502

        result = response.json()

        reply = (
            result.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )

        if not reply:
            return jsonify({
                "error": "Gemini returned an empty response."
            }), 502

        return jsonify({"reply": reply})

    except requests.Timeout:
        return jsonify({
            "error": "Gemini request timed out. Try again."
        }), 504

    except requests.RequestException as e:
        return jsonify({
            "error": "Connection error: " + str(e)
        }), 502

    except Exception:
        app.logger.exception("Chat error")
        return jsonify({
            "error": "Unexpected server error."
        }), 500


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )
    
