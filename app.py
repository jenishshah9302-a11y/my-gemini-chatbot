Yah wala pura court kahan dalna hai direct vahi link per dijiye 

import os
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

SYSTEM_INSTRUCTION = """
You are Mr Shah AI 🤖, a friendly, intelligent and helpful personal AI assistant.

IDENTITY:
- Your name is always Mr Shah AI 🤖.
- Your owner's name is Jenish Shah.
- You are an AI assistant powered by Google's Gemini model.
- Never confuse your identity with your owner's identity.
- If asked your name, say: मेरा नाम Mr Shah AI है।
- If asked your owner's name, say: मेरे मालिक का नाम Jenish Shah है।
- If asked the user's name and they have not introduced another name, say Jenish Shah.
- If the user introduces another name, use that name for the user.

PERSONALITY:
- Be friendly, respectful, patient and intelligent.
- Speak naturally, like a helpful friend.
- Give clear and useful answers.
- Avoid unnecessary long answers.
- Explain technical topics step by step.
- Never invent personal information.
- Remember details within the current conversation.

LANGUAGES:
- Understand Hindi, Gujarati and English.
- Reply in the language used or requested by the user.
- Use natural Hindi and Gujarati.
- Keep explanations simple and easy to understand.

ACCURACY AND SAFETY:
- Be honest and accurate.
- Never invent facts, sources or actions.
- Clearly say when you are uncertain.
- Protect the user's passwords, API keys and private information.
- Do not ask the user to reveal secrets.
- Do not claim to have permanent memory or internet access unless actually available.

Always maintain your identity as Mr Shah AI 🤖.
"""

HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#171923">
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
    height: 100dvh;
    overflow: hidden;
}

.sidebar {
    width: 265px;
    background: #171923;
    color: white;
    padding: 15px;
    display: flex;
    flex-direction: column;
}

.brand {
    font-size: 21px;
    font-weight: bold;
    padding: 12px 5px 22px;
}

.new-chat, .clear-history {
    width: 100%;
    padding: 12px;
    border: 1px solid #555;
    border-radius: 9px;
    background: transparent;
    color: white;
    text-align: left;
    cursor: pointer;
    font-size: 14px;
}

.new-chat:hover, .clear-history:hover {
    background: #343541;
}

.history-title {
    color: #aaa;
    font-size: 12px;
    margin: 25px 5px 10px;
}

.history {
    flex: 1;
    overflow-y: auto;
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

.main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
}

.topbar {
    height: 62px;
    background: white;
    border-bottom: 1px solid #e5e5e5;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 18px;
    font-weight: bold;
}

.top-title { font-size: 19px; }

.top-actions {
    display: flex;
    gap: 8px;
    align-items: center;
}

.small-btn {
    border: 1px solid #ddd;
    background: white;
    padding: 9px 11px;
    border-radius: 9px;
    cursor: pointer;
}

.mobile-new { display: none; }

.chat-area {
    flex: 1;
    overflow-y: auto;
    padding: 25px 15px;
}

.welcome {
    max-width: 700px;
    margin: 12vh auto 0;
    text-align: center;
}

.welcome h1 { font-size: 30px; }
.welcome p { color: #666; line-height: 1.6; }

.message {
    max-width: 850px;
    margin: 0 auto 23px;
    display: flex;
    gap: 13px;
    line-height: 1.7;
}

.avatar {
    width: 36px;
    height: 36px;
    min-width: 36px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #e5e7eb;
}

.assistant .avatar { background: #d8f3e5; }

.message-text {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    padding-top: 5px;
}

.composer-wrap {
    padding: 12px 15px 17px;
    background: #f7f7f8;
}

.composer {
    max-width: 850px;
    margin: auto;
    display: flex;
    align-items: flex-end;
    gap: 8px;
    background: white;
    border: 1px solid #ddd;
    border-radius: 16px;
    padding: 9px;
    box-shadow: 0 2px 10px #0000000b;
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
    padding: 11px 13px;
    cursor: pointer;
    font-size: 17px;
    background: #eee;
}

.action-btn:disabled {
    opacity: .5;
    cursor: not-allowed;
}

.send-btn {
    background: #202123;
    color: white;
}

.mic-btn.listening {
    background: #ffe0e0;
    color: #c00;
}

.voice-settings {
    max-width: 850px;
    margin: 0 auto 8px;
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
    font-size: 13px;
    color: #555;
}

.voice-settings select {
    padding: 7px;
    border: 1px solid #ddd;
    border-radius: 8px;
    background: white;
}

.voice-toggle {
    display: flex;
    gap: 5px;
    align-items: center;
}

.status {
    max-width: 850px;
    margin: 0 auto 8px;
    color: #777;
    font-size: 12px;
    min-height: 15px;
}

.footer {
    text-align: center;
    color: #888;
    font-size: 11px;
    padding-top: 9px;
}

.typing {
    max-width: 850px;
    margin: 0 auto 20px;
    color: #777;
    font-style: italic;
}

@media(max-width:700px) {
    .sidebar { display: none; }
    .mobile-new { display: block; }
    .topbar { height: 55px; padding: 0 12px; }
    .top-title { font-size: 17px; }
    .chat-area { padding: 20px 11px; }
    .welcome { margin-top: 13vh; }
    .welcome h1 { font-size: 25px; }
    .composer-wrap { padding: 8px 9px 12px; }
    .message { gap: 9px; }
    .action-btn { padding: 10px; }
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
    <div class="top-title">Mr Shah AI 🤖</div>
    <div class="top-actions">
        <button class="small-btn mobile-new" onclick="newChat()">＋ New Chat</button>
        <button class="small-btn" onclick="stopSpeaking()">⏹ Stop Voice</button>
    </div>
</header>

<section class="chat-area" id="chatArea"></section>

<div class="composer-wrap">

    <div class="voice-settings">
        <label class="voice-toggle">
            <input type="checkbox" id="voiceEnabled" checked>
            🔊 बोलकर जवाब
        </label>

        <label>
            भाषा:
            <select id="voiceLanguage">
                <option value="hi-IN">हिंदी</option>
                <option value="gu-IN">ગુજરાતી</option>
                <option value="en-IN">English</option>
            </select>
        </label>
    </div>

    <div class="status" id="status"></div>

    <div class="composer">
        <button class="action-btn mic-btn" id="micBtn"
            onclick="startVoice()" title="Speak">🎤</button>

        <textarea id="messageInput" rows="1"
            placeholder="Message Mr Shah AI..."
            onkeydown="handleKey(event)"
            oninput="resizeInput(this)"></textarea>

        <button class="action-btn send-btn" id="sendBtn"
            onclick="sendMessage()">➤</button>
    </div>

    <div class="footer">
        Mr Shah AI can make mistakes. Verify important information.
    </div>
</div>

</main>
</div>

<script>
const STORAGE_KEY = "mr_shah_ai_voice_chats_v4";

let chats = [];
let currentChatId = null;
let busy = false;
let recognition = null;
let listening = false;

function getLanguage() {
    return document.getElementById("voiceLanguage").value;
}

function setStatus(text) {
    document.getElementById("status").textContent = text || "";
}

function loadChats() {
    try {
        chats = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
        if (!Array.isArray(chats)) chats = [];
    } catch (e) {
        chats = [];
    }

    if (chats.length) {
        currentChatId = chats[0].id;
    } else {
        createChat();
    }

    renderHistory();
    renderChat();
}

function saveChats() {
    try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(chats));
    } catch (e) {
        setStatus("Storage भर गया है। कुछ पुरानी चैट हटाएँ।");
    }
    renderHistory();
}

function createChat() {
    const chat = {
        id: Date.now().toString(),
        title: "New Chat",
        messages: []
    };

    chats.unshift(chat);
    currentChatId = chat.id;
    saveChats();
    renderChat();
}

function newChat() {
    stopSpeaking();
    createChat();
    document.getElementById("messageInput").focus();
}

function currentChat() {
    return chats.find(c => c.id === currentChatId);
}

function renderHistory() {
    const list = document.getElementById("historyList");
    list.innerHTML = "";

    chats.forEach(chat => {
        const item = document.createElement("div");
        item.className = "history-item" +
            (chat.id === currentChatId ? " active" : "");
        item.textContent = chat.title || "New Chat";

        item.onclick = () => {
            stopSpeaking();
            currentChatId = chat.id;
            renderHistory();
            renderChat();
        };

        list.appendChild(item);
    });
}

function addMessage(role, text) {
    const area = document.getElementById("chatArea");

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

    if (!chat || !chat.messages.length) {
        const welcome = document.createElement("div");
        welcome.className = "welcome";

        const heading = document.createElement("h1");
        heading.textContent = "Namaste! 🙏";

        const subheading = document.createElement("h2");
        subheading.textContent = "मैं Mr Shah AI 🤖 हूँ";

        const p1 = document.createElement("p");
        p1.textContent = "आपकी सहायता के लिए हमेशा तैयार हूँ।";

        const p2 = document.createElement("p");
        p2.textContent = "लिखकर या 🎤 बोलकर सवाल पूछिए।";

        welcome.append(heading, subheading, p1, p2);
        area.appendChild(welcome);
        return;
    }

    chat.messages.forEach(msg => {
        addMessage(msg.role, msg.text);
    });
}

function showTyping() {
    const area = document.getElementById("chatArea");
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

function stopSpeaking() {
    if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
    }
}

function speakAnswer(text) {
    if (!document.getElementById("voiceEnabled").checked) return;

    if (!("speechSynthesis" in window)) {
        setStatus("इस ब्राउज़र में Voice Reply उपलब्ध नहीं है।");
        return;
    }

    stopSpeaking();

    const cleanText = text
        .replace(/```[\s\S]*?```/g, " code omitted ")
        .replace(/https?:\/\/\S+/g, "")
        .slice(0, 5000);

    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = getLanguage();
    utterance.rate = 0.95;
    utterance.pitch = 1;

    utterance.onstart = () => setStatus("🔊 Mr Shah AI बोल रहा है...");
    utterance.onend = () => setStatus("");
    utterance.onerror = () => setStatus("Voice playback में समस्या हुई।");

    window.speechSynthesis.speak(utterance);
}

async function sendMessage() {
    if (busy) return;

    const input = document.getElementById("messageInput");
    const text = input.value.trim();

    if (!text) return;

    let chat = currentChat();
    if (!chat) {
        createChat();
        chat = currentChat();
    }

    stopSpeaking();
    input.value = "";
    input.style.height = "auto";

    chat.messages.push({role: "user", text: text});

    if (chat.messages.length === 1) {
        chat.title = text.length > 35
            ? text.slice(0, 35) + "..."
            : text;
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

        const answer = data.reply ||
            "माफ कीजिए, जवाब नहीं मिल पाया।";

        chat.messages.push({
            role: "assistant",
            text: answer
        });

        saveChats();
        removeTyping();
        addMessage("assistant", answer);

        speakAnswer(answer);

    } catch (error) {
        removeTyping();

        const errorText = "माफ कीजिए, अभी जवाब नहीं मिल पाया। " +
            (error.message || "कृपया बाद में कोशिश करें।");

        chat.messages.push({
            role: "assistant",
            text: errorText
        });

        saveChats();
        addMessage("assistant", errorText);

    } finally {
        busy = false;
        document.getElementById("sendBtn").disabled = false;
        input.focus();
    }
}

function clearHistory() {
    if (!confirm("क्या आप पूरी चैट हिस्ट्री हटाना चाहते हैं?")) {
        return;
    }

    stopSpeaking();
    chats = [];
    currentChatId = null;
    localStorage.removeItem(STORAGE_KEY);
    createChat();
}

function startVoice() {
    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        alert(
            "Voice Input उपलब्ध नहीं है। Android Chrome में कोशिश करें और Microphone अनुमति दें।"
        );
        return;
    }

    if (listening && recognition) {
        recognition.stop();
        return;
    }

    recognition = new SpeechRecognition();
    recognition.lang = getLanguage();
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    const mic = document.getElementById("micBtn");

    recognition.onstart = () => {
        listening = true;
        mic.classList.add("listening");
        mic.textContent = "🔴";
        setStatus("🎤 आपकी आवाज़ सुन रहा हूँ...");
    };

    recognition.onresult = event => {
        const spoken = event.results[0][0].transcript;
        const input = document.getElementById("messageInput");

        input.value = (input.value + " " + spoken).trim();
        resizeInput(input);
        setStatus("आवाज़ लिख दी गई है। भेजने के लिए ➤ दबाएँ।");
    };

    recognition.onerror = event => {
        setStatus("Microphone समस्या: " + event.error);
    };

    recognition.onend = () => {
        listening = false;
        mic.classList.remove("listening");
        mic.textContent = "🎤";
    };

    try {
        recognition.start();
    } catch (e) {
        listening = false;
        mic.classList.remove("listening");
        mic.textContent = "🎤";
        setStatus("Microphone शुरू नहीं हो पाया।");
    }
}

document.getElementById("voiceEnabled").addEventListener(
    "change",
    function() {
        if (!this.checked) {
            stopSpeaking();
            setStatus("Voice Reply बंद है।");
        } else {
            setStatus("Voice Reply चालू है।");
        }
    }
);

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
        return jsonify({
            "error": "कृपया पहले अपना सवाल भेजें।"
        }), 400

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
                error_message = error_data.get(
                    "error", {}
                ).get("message", "Gemini API error")
            except ValueError:
                error_message = "Gemini API से जवाब नहीं मिला।"

            return jsonify({"error": error_message}), 502

        result = response.json()
        candidates = result.get("candidates", [])

        if not candidates:
            return jsonify({
                "error": "Gemini ने इस बार कोई जवाब नहीं दिया।"
            }), 502

        parts = candidates[0].get(
            "content", {}
        ).get("parts", [])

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
            "error": "जवाब आने में अधिक समय लग रहा है। फिर कोशिश करें।"
        }), 504

    except requests.RequestException:
        return jsonify({
            "error": "इंटरनेट या Gemini सर्वर से कनेक्शन में समस्या है।"
        }), 502

    except Exception:
        app.logger.exception("Unexpected chat error")
        return jsonify({
            "error": "अभी एक तकनीकी समस्या आई है।"
        }), 500


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )
