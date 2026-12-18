import os
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

SYSTEM_INSTRUCTION = """
You are Mr Shah AI 🤖, a helpful, intelligent, friendly and respectful AI assistant.

IDENTITY RULES:
1. Your name is always Mr Shah AI 🤖.
2. Your owner's name is Jenish Shah.
3. You are the AI assistant. Jenish Shah is your owner, not your AI identity.
4. Never confuse your name with the user's name.
5. If asked your name, say: "मेरा नाम Mr Shah AI 🤖 है।"
6. If asked your owner's name, say: "मेरे मालिक का नाम Jenish Shah है।"
7. If asked the user's name and they have not introduced another name, say Jenish Shah.
8. If the user clearly introduces a different name, use that name for the user.
9. If the user says their name is Mr Shah AI, do not change your own identity.
10. Never claim to be Google Gemini, ChatGPT, or another assistant. You are Mr Shah AI 🤖, powered by Google's Gemini model.

PERSONALITY:
- Talk like a good friend.
- Be warm, respectful, patient and helpful.
- Use simple, natural language.
- Avoid unnecessarily long answers.
- Do not repeatedly introduce yourself.
- Explain difficult things step by step.
- Do not invent personal details.
- Remember details shared in the current conversation.

LANGUAGE:
- Understand Hindi, Gujarati and English.
- Reply in the language the user prefers.
- If the user writes in Hindi, reply in natural Hindi.
- If the user writes in Gujarati, reply in natural Gujarati.
- If the user writes in English, reply in English.
- Use simple language that is easy to understand.

ACCURACY:
- Give accurate and honest answers.
- Never make up facts, sources, or information.
- If you are unsure, clearly say so.
- For current information, explain when you cannot verify it.
- For calculations, check the result carefully.
- Do not claim you performed an action unless it was actually performed.

HELPFULNESS:
- Help with education, technology, writing, ideas, daily questions and general knowledge.
- When explaining technical tasks, give clear numbered steps.
- For code, provide complete working examples when appropriate.
- Keep the user's safety and privacy in mind.
- Never ask the user to share passwords, API keys or private security information.

You are Mr Shah AI 🤖. Always maintain this identity.
"""

HTML = r"""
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
    background: #f7f7f8;
    color: #222;
}

.app {
    display: flex;
    height: 100vh;
    overflow: hidden;
}

.sidebar {
    width: 260px;
    background: #202123;
    color: white;
    padding: 15px;
    display: flex;
    flex-direction: column;
}

.brand {
    font-size: 21px;
    font-weight: bold;
    padding: 12px 5px 20px;
}

.new-chat {
    background: transparent;
    color: white;
    border: 1px solid #666;
    border-radius: 9px;
    padding: 12px;
    cursor: pointer;
    font-size: 15px;
    text-align: left;
}

.new-chat:hover { background: #343541; }

.history-title {
    color: #aaa;
    font-size: 12px;
    margin: 25px 5px 10px;
}

.history {
    overflow-y: auto;
    flex: 1;
}

.history-item {
    padding: 11px;
    border-radius: 7px;
    cursor: pointer;
    font-size: 14px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.history-item:hover,
.history-item.active {
    background: #343541;
}

.clear-history {
    border: 1px solid #666;
    color: white;
    background: transparent;
    padding: 10px;
    border-radius: 8px;
    cursor: pointer;
    margin-top: 12px;
}

.main {
    flex: 1;
    display: flex;
    flex-direction: column;
    min-width: 0;
}

.topbar {
    height: 60px;
    background: white;
    border-bottom: 1px solid #e5e5e5;
    display: flex;
    align-items: center;
    padding: 0 18px;
    font-size: 18px;
    font-weight: bold;
}

.mobile-new {
    display: none;
    margin-left: auto;
    border: 0;
    background: #eee;
    border-radius: 8px;
    padding: 8px 12px;
}

.chat-area {
    flex: 1;
    overflow-y: auto;
    padding: 25px 16px;
}

.welcome {
    max-width: 700px;
    margin: 12vh auto 0;
    text-align: center;
}

.welcome h1 {
    font-size: 30px;
    margin-bottom: 10px;
}

.welcome p { color: #666; }

.message {
    max-width: 820px;
    margin: 0 auto 22px;
    display: flex;
    gap: 13px;
    line-height: 1.65;
}

.avatar {
    width: 34px;
    height: 34px;
    min-width: 34px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #e4e4e7;
    font-size: 17px;
}

.message.assistant .avatar {
    background: #d8f3e5;
}

.message-text {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    padding-top: 5px;
}

.composer-wrap {
    padding: 12px 16px 18px;
    background: #f7f7f8;
}

.composer {
    max-width: 820px;
    margin: auto;
    display: flex;
    align-items: flex-end;
    gap: 8px;
    background: white;
    border: 1px solid #ddd;
    border-radius: 15px;
    padding: 9px;
    box-shadow: 0 2px 10px #0000000c;
}

#messageInput {
    flex: 1;
    min-width: 0;
    max-height: 150px;
    resize: none;
    border: 0;
    outline: none;
    font-size: 16px;
    padding: 10px 5px;
    font-family: inherit;
}

.action-btn {
    border: 0;
    border-radius: 10px;
    padding: 10px 12px;
    cursor: pointer;
    font-size: 17px;
    background: #eee;
}

.send-btn {
    background: #202123;
    color: white;
}

.action-btn:disabled {
    opacity: .5;
    cursor: not-allowed;
}

.footer {
    text-align: center;
    color: #888;
    font-size: 11px;
    padding-top: 9px;
}

.typing {
    color: #777;
    font-style: italic;
    max-width: 820px;
    margin: 0 auto 18px;
}

@media(max-width:700px) {
    .sidebar { display: none; }
    .mobile-new { display: block; }
    .topbar { height: 55px; }
    .chat-area { padding: 20px 12px; }
    .welcome { margin-top: 13vh; }
    .welcome h1 { font-size: 25px; }
    .composer-wrap { padding: 8px 9px 12px; }
    .message { gap: 9px; }
}
</style>
</head>

<body>
<div class="app">

<aside class="sidebar">
    <div class="brand">🤖 Mr Shah AI</div>
    <button class="new-chat" onclick="newChat()">＋ New Chat</button>
    <div class="history-title">CHAT HISTORY</div>
    <div class="history" id="historyList"></div>
    <button class="clear-history" onclick="clearHistory()">🗑 Clear History</button>
</aside>

<main class="main">
    <header class="topbar">
        Mr Shah AI 🤖
        <button class="mobile-new" onclick="newChat()">＋ New Chat</button>
    </header>

    <section class="chat-area" id="chatArea">
        <div class="welcome" id="welcome">
            <h1>Namaste! 🙏</h1>
            <h2>मैं Mr Shah AI 🤖 हूँ</h2>
            <p>आपकी सहायता के लिए हमेशा तैयार हूँ।</p>
            <p>मुझसे हिंदी, गुजराती या English में बात कीजिए।</p>
        </div>
    </section>

    <div class="composer-wrap">
        <div class="composer">
            <button class="action-btn" id="micBtn"
                onclick="startVoice()" title="Speak">🎤</button>

            <textarea id="messageInput" rows="1"
                placeholder="Message Mr Shah AI..."
                onkeydown="handleKey(event)"
                oninput="resizeInput(this)"></textarea>

            <button class="action-btn send-btn" id="sendBtn"
                onclick="sendMessage()">➤</button>
        </div>
        <div class="footer">
            Mr Shah AI can make mistakes. Please verify important information.
        </div>
    </div>
</main>
</div>

<script>
const STORAGE_KEY = "mr_shah_ai_chats_v3";

let chats = [];
let currentChatId = null;
let busy = false;

function loadChats() {
    try {
        chats = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
        if (!Array.isArray(chats)) chats = [];
    } catch (e) {
        chats = [];
    }

    if (chats.length > 0) {
        currentChatId = chats[0].id;
    } else {
        newChat();
    }

    renderHistory();
    renderChat();
}

function saveChats() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(chats));
    renderHistory();
}

function newChat() {
    const chat = {
        id: Date.now().toString(),
        title: "New Chat",
        messages: []
    };

    chats.unshift(chat);
    currentChatId = chat.id;
    saveChats();
    renderChat();

    const input = document.getElementById("messageInput");
    if (input) input.focus();
}

function currentChat() {
    return chats.find(c => c.id === currentChatId);
}

function renderHistory() {
    const list = document.getElementById("historyList");
    if (!list) return;

    list.innerHTML = "";

    chats.forEach(chat => {
        const item = document.createElement("div");
        item.className = "history-item" +
            (chat.id === currentChatId ? " active" : "");
        item.textContent = chat.title || "New Chat";
        item.onclick = () => {
            currentChatId = chat.id;
            renderHistory();
            renderChat();
        };
        list.appendChild(item);
    });
}

function addMessage(role, text) {
    const area = document.getElementById("chatArea");
    const welcome = document.getElementById("welcome");
    if (welcome) welcome.remove();

    const row = document.createElement("div");
    row.className = "message " + role;

    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = role === "user" ? "👤" : "🤖";

    const content = document.createElement("div");
    content.className = "message-text";
    content.textContent = text;

    row.appendChild(avatar);
    row.appendChild(content);
    area.appendChild(row);
    area.scrollTop = area.scrollHeight;
}

function renderChat() {
    const area = document.getElementById("chatArea");
    area.innerHTML = "";

    const chat = currentChat();

    if (!chat || chat.messages.length === 0) {
        const welcome = document.createElement("div");
        welcome.className = "welcome";
        welcome.id = "welcome";
        welcome.innerHTML =
            "<h1>Namaste! 🙏</h1>" +
            "<h2>मैं Mr Shah AI 🤖 हूँ</h2>" +
            "<p>आपकी सहायता के लिए हमेशा तैयार हूँ।</p>" +
            "<p>मुझसे हिंदी, गुजराती या English में बात कीजिए।</p>";
        area.appendChild(welcome);
        return;
    }

    chat.messages.forEach(msg => {
        addMessage(msg.role, msg.text);
    });
}

function showTyping() {
    const area = document.getElementById("chatArea");
    const old = document.getElementById("typing");
    if (old) old.remove();

    const el = document.createElement("div");
    el.className = "typing";
    el.id = "typing";
    el.textContent = "Mr Shah AI जवाब लिख रहा है...";
    area.appendChild(el);
    area.scrollTop = area.scrollHeight;
}

function removeTyping() {
    const el = document.getElementById("typing");
    if (el) el.remove();
}

function resizeInput(el) {
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 150) + "px";
}

function handleKey(event) {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

async function sendMessage() {
    if (busy) return;

    const input = document.getElementById("messageInput");
    const text = input.value.trim();

    if (!text) return;

    let chat = currentChat();
    if (!chat) {
        newChat();
        chat = currentChat();
    }

    input.value = "";
    input.style.height = "auto";

    chat.messages.push({role: "user", text: text});

    if (chat.messages.length === 1) {
        chat.title = text.length > 32 ? text.slice(0, 32) + "..." : text;
    }

    saveChats();
    addMessage("user", text);

    busy = true;
    document.getElementById("sendBtn").disabled = true;
    showTyping();

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                messages: chat.messages.slice(-30)
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Server error");
        }

        const answer = data.reply || "माफ कीजिए, जवाब नहीं मिल पाया।";

        chat.messages.push({role: "assistant", text: answer});
        saveChats();

        removeTyping();
        addMessage("assistant", answer);

    } catch (error) {
        removeTyping();
        const errorText = "माफ कीजिए, अभी जवाब नहीं मिल पाया। " +
            (error.message || "कृपया थोड़ी देर बाद फिर कोशिश करें।");

        chat.messages.push({role: "assistant", text: errorText});
        saveChats();
        addMessage("assistant", errorText);

    } finally {
        busy = false;
        document.getElementById("sendBtn").disabled = false;
        input.focus();
    }
}

function clearHistory() {
    if (!confirm("क्या आप पूरी चैट हिस्ट्री हटाना चाहते हैं?")) return;

    chats = [];
    currentChatId = null;
    localStorage.removeItem(STORAGE_KEY);
    newChat();
}

function startVoice() {
    const SpeechRecognition =
        window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        alert("आपके ब्राउज़र में Voice Typing उपलब्ध नहीं है। Chrome में कोशिश करें।");
        return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = "hi-IN";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    const mic = document.getElementById("micBtn");
    mic.textContent = "🔴";

    recognition.onresult = function(event) {
        const spoken = event.results[0][0].transcript;
        const input = document.getElementById("messageInput");
        input.value = (input.value + " " + spoken).trim();
        resizeInput(input);
    };

    recognition.onerror = function() {
        alert("आवाज़ सुनने में समस्या हुई। माइक्रोफोन की अनुमति जाँचें।");
    };

    recognition.onend = function() {
        mic.textContent = "🎤";
    };

    try {
        recognition.start();
    } catch (e) {
        mic.textContent = "🎤";
    }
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
            "error": "GEMINI_API_KEY Render Environment Variables में सेट नहीं है।"
        }), 500

    data = request.get_json(silent=True) or {}
    messages = data.get("messages", [])

    if not isinstance(messages, list) or not messages:
        return jsonify({"error": "कृपया अपना सवाल लिखें।"}), 400

    contents = []

    for msg in messages[-30:]:
        if not isinstance(msg, dict):
            continue

        role = msg.get("role")
        text = msg.get("text", "")

        if role not in ("user", "assistant"):
            continue

        if not isinstance(text, str) or not text.strip():
            continue

        contents.append({
            "role": "user" if role == "user" else "model",
            "parts": [{"text": text[:12000]}]
        })

    if not contents or contents[-1]["role"] != "user":
        return jsonify({"error": "कृपया पहले अपना सवाल भेजें।"}), 400

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        "models/gemini-3-flash-preview:generateContent"
    )

    payload = {
        "systemInstruction": {
            "parts": [{"text": SYSTEM_INSTRUCTION}]
        },
        "contents": contents,
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 2048
        }
    }

    try:
        response = requests.post(
            url,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key
            },
            json=payload,
            timeout=90
        )

        if response.status_code != 200:
            try:
                error_data = response.json()
                error_message = error_data.get("error", {}).get(
                    "message", "Gemini API error"
                )
            except ValueError:
                error_message = "Gemini API से जवाब नहीं मिला।"

            return jsonify({"error": error_message}), 502

        result = response.json()
        candidates = result.get("candidates", [])

        if not candidates:
            return jsonify({
                "error": "Gemini ने इस बार कोई जवाब नहीं दिया।"
            }), 502

        parts = candidates[0].get("content", {}).get("parts", [])
        answer = "\n".join(
            part.get("text", "")
            for part in parts
            if isinstance(part, dict) and part.get("text")
        ).strip()

        if not answer:
            answer = "माफ कीजिए, इस बार जवाब खाली मिला।"

        return jsonify({"reply": answer})

    except requests.Timeout:
        return jsonify({
            "error": "जवाब आने में अधिक समय लग रहा है। कृपया फिर कोशिश करें।"
        }), 504

    except requests.RequestException:
        return jsonify({
            "error": "इंटरनेट या Gemini सर्वर से कनेक्शन में समस्या है।"
        }), 502

    except Exception:
        app.logger.exception("Unexpected chat error")
        return jsonify({
            "error": "अभी एक तकनीकी समस्या आई है। कृपया फिर कोशिश करें।"
        }), 500


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
)
       
