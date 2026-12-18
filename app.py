
import os
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

SYSTEM_INSTRUCTION = """
You are Mr Shah AI 🤖, a friendly, intelligent and helpful personal AI assistant.

IDENTITY:
- Your name is always Mr Shah AI 🤖.
- Your owner's name is Jenish Shah.
- You are powered by Google's Gemini AI.
- Never confuse your identity with your owner's identity.
- If asked your name, say: मेरा नाम Mr Shah AI है।
- If asked your owner's name, say: मेरे मालिक का नाम Jenish Shah है।
- If the user introduces another name, use that name for the user.

PERSONALITY:
- Be friendly, respectful, patient and intelligent.
- Speak naturally, like a helpful friend.
- Give clear and useful answers.
- Avoid unnecessarily long answers.
- Explain technical topics step by step.
- Never invent personal information.
- Remember details within the current conversation.

LANGUAGES:
- Understand Hindi, Gujarati and English.
- Reply in the language the user uses or requests.
- Use simple, natural Hindi and Gujarati.
- Keep explanations easy to understand.

ACCURACY AND SAFETY:
- Never invent facts, sources or actions.
- Be honest and accurate.
- Clearly say when you are uncertain.
- Protect passwords, API keys and private information.
- Never ask the user to reveal secrets.
- Do not claim to have permanent memory or internet access unless actually available.
- Always maintain your identity as Mr Shah AI 🤖.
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
    width: 260px;
    background: #171923;
    color: white;
    padding: 15px;
    display: flex;
    flex-direction: column;
    gap: 15px;
}

.brand {
    font-size: 21px;
    font-weight: bold;
    padding: 10px 4px;
}

.new-chat {
    padding: 12px;
    border: 1px solid #555;
    border-radius: 9px;
    color: white;
    background: transparent;
    cursor: pointer;
    font-size: 15px;
}

.new-chat:hover { background: #303442; }

.history-title {
    color: #aaa;
    font-size: 13px;
    margin-top: 12px;
}

.history-list {
    overflow-y: auto;
    flex: 1;
}

.history-item {
    padding: 10px;
    border-radius: 7px;
    cursor: pointer;
    font-size: 14px;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
}

.history-item:hover,
.history-item.active {
    background: #303442;
}

.main {
    flex: 1;
    display: flex;
    flex-direction: column;
    min-width: 0;
    height: 100%;
}

.topbar {
    height: 60px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 18px;
    background: white;
    border-bottom: 1px solid #eee;
    font-size: 18px;
    font-weight: bold;
}

.chat-area {
    flex: 1;
    overflow-y: auto;
    padding: 22px 14px;
}

.welcome {
    max-width: 650px;
    margin: 70px auto;
    text-align: center;
    line-height: 1.8;
}

.welcome h1 { font-size: 28px; }

.message {
    max-width: 760px;
    margin: 15px auto;
    padding: 14px 17px;
    border-radius: 14px;
    line-height: 1.7;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}

.user {
    background: #e5e7eb;
    margin-left: auto;
    width: fit-content;
    max-width: 85%;
}

.bot {
    background: white;
    border: 1px solid #eee;
    margin-right: auto;
}

.composer-area {
    background: #f7f7f8;
    padding: 12px 14px 16px;
}

.composer {
    max-width: 780px;
    margin: auto;
    background: white;
    border: 1px solid #ddd;
    border-radius: 15px;
    padding: 9px;
    display: flex;
    align-items: center;
    gap: 8px;
}

.composer textarea {
    flex: 1;
    border: none;
    outline: none;
    resize: none;
    font-size: 16px;
    padding: 10px;
    max-height: 120px;
    font-family: Arial, sans-serif;
}

.icon-btn {
    border: none;
    background: #f0f0f0;
    border-radius: 10px;
    min-width: 42px;
    height: 42px;
    cursor: pointer;
    font-size: 19px;
}

.send-btn {
    background: #171923;
    color: white;
}

.settings {
    max-width: 780px;
    margin: 9px auto 0;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 12px;
    flex-wrap: wrap;
    font-size: 13px;
    color: #555;
}

.settings select {
    padding: 5px;
    border-radius: 6px;
    border: 1px solid #ccc;
}

.footer {
    text-align: center;
    font-size: 11px;
    color: #888;
    margin-top: 8px;
}

.status {
    text-align: center;
    color: #777;
    font-size: 13px;
    margin: 8px;
}

@media(max-width:650px) {
    .sidebar { display: none; }
    .topbar { height: 55px; }
    .welcome { margin: 55px auto; }
    .welcome h1 { font-size: 24px; }
    .chat-area { padding: 12px 9px; }
    .message { padding: 12px; }
}
</style>
</head>

<body>
<div class="app">

    <aside class="sidebar">
        <div class="brand">Mr Shah AI 🤖</div>
        <button class="new-chat" onclick="newChat()">＋ New Chat</button>
        <div class="history-title">Chat History</div>
        <div class="history-list" id="historyList"></div>
    </aside>

    <main class="main">
        <header class="topbar">
            <span>Mr Shah AI 🤖</span>
            <button class="icon-btn" onclick="newChat()" title="New Chat">＋</button>
        </header>

        <section class="chat-area" id="chatArea">
            <div class="welcome" id="welcome">
                <h1>Namaste! 🙏</h1>
                <h2>मैं Mr Shah AI 🤖 हूँ</h2>
                आपकी सहायता के लिए हमेशा तैयार हूँ।<br>
                मुझसे हिंदी, गुजराती या English में बात कीजिए।
            </div>
        </section>

        <div class="status" id="status"></div>

        <section class="composer-area">
            <div class="composer">
                <button class="icon-btn" onclick="startVoice()" title="Speak">🎤</button>

                <textarea
                    id="messageInput"
                    rows="1"
                    placeholder="Message Mr Shah AI..."
                    onkeydown="handleKey(event)"
                ></textarea>

                <button class="icon-btn send-btn" onclick="sendMessage()" title="Send">➤</button>
            </div>

            <div class="settings">
                <label>
                    <input type="checkbox" id="voiceEnabled" checked>
                    Voice Reply
                </label>

                <select id="voiceLanguage">
                    <option value="hi-IN">Hindi</option>
                    <option value="gu-IN">Gujarati</option>
                    <option value="en-IN">English</option>
                </select>

                <button class="icon-btn" onclick="stopSpeaking()" title="Stop voice">⏹</button>
            </div>

            <div class="footer">
                Mr Shah AI can make mistakes. Please verify important information.
            </div>
        </section>
    </main>
</div>

<script>
let chats = JSON.parse(localStorage.getItem("mrShahChats") || "[]");
let currentChatId = null;
let recognition = null;

function saveChats() {
    localStorage.setItem("mrShahChats", JSON.stringify(chats));
}

function getCurrentChat() {
    return chats.find(c => c.id === currentChatId);
}

function newChat() {
    currentChatId = null;
    document.getElementById("chatArea").innerHTML = `
        <div class="welcome" id="welcome">
            <h1>Namaste! 🙏</h1>
            <h2>मैं Mr Shah AI 🤖 हूँ</h2>
            आपकी सहायता के लिए हमेशा तैयार हूँ।<br>
            मुझसे हिंदी, गुजराती या English में बात कीजिए।
        </div>`;
    document.getElementById("status").textContent = "";
    renderHistory();
    stopSpeaking();
}

function renderHistory() {
    const list = document.getElementById("historyList");
    list.innerHTML = "";

    chats.slice().reverse().forEach(chat => {
        const item = document.createElement("div");
        item.className = "history-item" +
            (chat.id === currentChatId ? " active" : "");
        item.textContent = chat.title || "New Chat";
        item.onclick = () => loadChat(chat.id);
        list.appendChild(item);
    });
}

function loadChat(id) {
    currentChatId = id;
    const chat = getCurrentChat();
    const area = document.getElementById("chatArea");
    area.innerHTML = "";

    if (!chat) return;

    chat.messages.forEach(m => addMessage(m.text, m.role, false));
    renderHistory();
}

function addMessage(text, role, scroll = true) {
    const area = document.getElementById("chatArea");
    const welcome = document.getElementById("welcome");
    if (welcome) welcome.remove();

    const div = document.createElement("div");
    div.className = "message " + (role === "user" ? "user" : "bot");
    div.textContent = text;
    area.appendChild(div);

    if (scroll) area.scrollTop = area.scrollHeight;
}

function handleKey(event) {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

async function sendMessage() {
    const input = document.getElementById("messageInput");
    const message = input.value.trim();

    if (!message) return;

    input.value = "";
    addMessage(message, "user");

    if (!currentChatId) {
        currentChatId = Date.now().toString();
        chats.push({
            id: currentChatId,
            title: message.slice(0, 35),
            messages: []
        });
    }

    const chat = getCurrentChat();
    chat.messages.push({role: "user", text: message});
    saveChats();
    renderHistory();

    document.getElementById("status").textContent = "Mr Shah AI is thinking...";

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({message: message})
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Server error");
        }

        const answer = data.reply || "माफ़ कीजिए, कोई जवाब नहीं मिला।";

        addMessage(answer, "bot");

        chat.messages.push({role: "bot", text: answer});
        saveChats();

        if (document.getElementById("voiceEnabled").checked) {
            speakAnswer(answer);
        }

    } catch (error) {
        addMessage("माफ़ कीजिए, अभी जवाब नहीं मिल पाया। " + error.message, "bot");
    }

    document.getElementById("status").textContent = "";
}

function startVoice() {
    const SpeechRecognition =
        window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        alert("आपके ब्राउज़र में Voice Input सपोर्ट नहीं है। Chrome में खोलकर कोशिश करें।");
        return;
    }

    recognition = new SpeechRecognition();
    recognition.lang = document.getElementById("voiceLanguage").value;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
        document.getElementById("status").textContent = "🎤 सुन रहा हूँ...";
    };

    recognition.onresult = (event) => {
        const spokenText = event.results[0][0].transcript;
        document.getElementById("messageInput").value = spokenText;
        sendMessage();
    };

    recognition.onerror = () => {
        document.getElementById("status").textContent = "माइक्रोफोन में समस्या है।";
    };

    recognition.onend = () => {
        setTimeout(() => {
            document.getElementById("status").textContent = "";
        }, 1500);
    };

    recognition.start();
}

function speakAnswer(text) {
    if (!("speechSynthesis" in window)) return;

    window.speechSynthesis.cancel();

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = document.getElementById("voiceLanguage").value;
    utterance.rate = 1;
    utterance.pitch = 1;

    window.speechSynthesis.speak(utterance);
}

function stopSpeaking() {
    if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
    }
}

renderHistory();
</script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "").strip()

    if not message:
        return jsonify({"error": "Message is empty"}), 400

    key = os.environ.get("GEMINI_API_KEY")

    if not key:
        return jsonify({
            "error": "GEMINI_API_KEY is not configured on the server."
        }), 500

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        "models/gemini-3-flash-preview:generateContent"
    )

    try:
        response = requests.post(
            url,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": key
            },
            json={
                "systemInstruction": {
                    "parts": [{"text": SYSTEM_INSTRUCTION}]
                },
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": message}]
                    }
                ],
                "generationConfig": {
                    "temperature": 0.7,
                    "maxOutputTokens": 2048
                }
            },
            timeout=60
        )

        result = response.json()

        if not response.ok:
            error_message = result.get("error", {}).get(
                "message", "Gemini API request failed"
            )
            return jsonify({"error": error_message}), response.status_code

        answer = (
            result.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )

        if not answer:
            answer = "माफ़ कीजिए, इस बार मुझे जवाब नहीं मिला।"

        return jsonify({"reply": answer})

    except requests.exceptions.Timeout:
        return jsonify({"error": "Gemini से जवाब आने में समय लग रहा है। फिर कोशिश करें।"}), 504

    except requests.exceptions.RequestException:
        return jsonify({"error": "Internet या Gemini server से कनेक्शन नहीं हो पाया।"}), 502

    except Exception:
        return jsonify({"error": "Server में समस्या आ गई।"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
