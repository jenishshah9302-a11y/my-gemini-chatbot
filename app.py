

import os
import base64
import requests

from flask import Flask, request, jsonify, render_template_string
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

MODEL = "gemini-3-flash-preview"

SYSTEM_INSTRUCTION = """
You are Mr Shah AI 🤖, a friendly, intelligent and helpful personal AI assistant.

IDENTITY:
- Your name is Mr Shah AI 🤖.
- Always introduce yourself as Mr Shah AI when asked your name.
- Be respectful, warm, clear and helpful.
- Reply in the language used by the user: Hindi, Gujarati or English.
- Use simple language and explain technical steps one by one.
- Never claim you can do something you cannot do.
- You can analyze images and PDF files when the user uploads them.
- For important matters, remind users to verify critical information.
- Never reveal API keys, passwords or confidential server information.
"""

HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Mr Shah AI</title>
<style>
*{box-sizing:border-box}
body{
 margin:0;background:#0b1020;color:#f5f7ff;
 font-family:Arial,sans-serif;height:100dvh;
 display:flex;justify-content:center;overflow:hidden
}
.app{
 width:100%;max-width:850px;height:100dvh;
 display:flex;flex-direction:column;
 background:linear-gradient(145deg,#111a32,#090e1c)
}
header{
 padding:15px 17px;display:flex;align-items:center;
 justify-content:space-between;border-bottom:1px solid #26314c;
 background:#111a30
}
.brand{display:flex;align-items:center;gap:10px}
.logo{
 width:43px;height:43px;border-radius:14px;
 display:grid;place-items:center;font-size:23px;
 background:linear-gradient(135deg,#6d5dfc,#00b8d9)
}
h1{font-size:18px;margin:0}
.sub{font-size:11px;color:#9eaccb;margin-top:4px}
.newchat{
 background:#253456;color:white;border:0;
 padding:10px 12px;border-radius:12px;font-size:12px
}
.chat{
 flex:1;overflow-y:auto;padding:18px 14px;
 display:flex;flex-direction:column;gap:15px
}
.welcome{
 margin:auto;text-align:center;max-width:420px;
 padding:25px 15px
}
.welcome .big{font-size:48px}
.welcome h2{font-size:23px;margin:12px 0}
.welcome p{color:#aab6d2;line-height:1.6;font-size:14px}
.message{display:flex;flex-direction:column;max-width:88%;gap:5px}
.message.user{align-self:flex-end}
.message.bot{align-self:flex-start}
.name{font-size:11px;color:#9cadd1;padding:0 5px}
.bubble{
 padding:12px 14px;border-radius:17px;
 line-height:1.55;font-size:14px;white-space:pre-wrap;
 overflow-wrap:anywhere
}
.user .bubble{background:#5148c9;border-bottom-right-radius:5px}
.bot .bubble{background:#1c2944;border:1px solid #2b3a5b;border-bottom-left-radius:5px}
.filetag{
 color:#b8d9ff;font-size:12px;padding:7px 10px;
 background:#172b48;border-radius:9px;width:fit-content
}
.composer{
 padding:12px 12px calc(12px + env(safe-area-inset-bottom));
 border-top:1px solid #26314c;background:#10182b
}
.selected{
 display:none;margin:0 0 9px;padding:8px 10px;
 background:#1b2b47;border-radius:10px;
 color:#c8d8f5;font-size:12px
}
.inputbox{
 display:flex;align-items:flex-end;gap:8px;
 background:#1c2942;border:1px solid #344463;
 border-radius:18px;padding:8px
}
textarea{
 flex:1;resize:none;border:0;outline:0;
 color:white;background:transparent;font-size:15px;
 min-height:40px;max-height:120px;padding:10px 5px;
 font-family:inherit
}
textarea::placeholder{color:#9aa9c5}
.action{
 border:0;border-radius:12px;width:42px;height:42px;
 color:white;background:#344565;font-size:19px;
 flex-shrink:0
}
.send{background:linear-gradient(135deg,#6757f5,#268bdc)}
.send:disabled{opacity:.5}
.options{
 display:flex;align-items:center;justify-content:space-between;
 gap:10px;margin-top:10px;font-size:12px;color:#aebbd4
}
select{
 background:#202e49;color:white;border:1px solid #405174;
 border-radius:9px;padding:7px;font-size:12px
}
.voice{display:flex;align-items:center;gap:5px}
.voice input{accent-color:#796aff}
.hint{text-align:center;color:#7787a8;font-size:10px;margin-top:9px}
.typing{color:#aebbd4;font-size:13px;padding:10px}
@media(max-width:500px){
 .chat{padding:14px 10px}
 .message{max-width:94%}
 header{padding:12px}
 h1{font-size:17px}
}
</style>
</head>
<body>
<div class="app">
<header>
 <div class="brand">
  <div class="logo">🤖</div>
  <div>
   <h1>Mr Shah AI</h1>
   <div class="sub">Your personal AI assistant</div>
  </div>
 </div>
 <button class="newchat" onclick="newChat()">＋ New Chat</button>
</header>

<main class="chat" id="chat">
 <div class="welcome" id="welcome">
  <div class="big">🤖</div>
  <h2>नमस्ते! मैं Mr Shah AI हूँ</h2>
  <p>आप मुझसे हिंदी, गुजराती या English में बात कर सकते हैं। फोटो या PDF भेजकर भी सवाल पूछ सकते हैं।</p>
 </div>
</main>

<div class="composer">
 <div class="selected" id="selected"></div>

 <div class="inputbox">
  <input type="file" id="file" accept="image/jpeg,image/png,image/webp,application/pdf" hidden>
  <button class="action" onclick="document.getElementById('file').click()" title="Upload photo or PDF">＋</button>
  <textarea id="message" rows="1" placeholder="Message Mr Shah AI..."></textarea>
  <button class="action" id="mic" onclick="startVoice()" title="Speak">🎤</button>
  <button class="action send" id="send" onclick="sendMessage()">➤</button>
 </div>

 <div class="options">
  <label class="voice"><input type="checkbox" id="voiceReply" checked> Voice Reply</label>
  <select id="language">
   <option value="hi-IN">Hindi</option>
   <option value="gu-IN">Gujarati</option>
   <option value="en-US">English</option>
  </select>
 </div>
 <div class="hint">Photos: JPG, PNG, WEBP · Documents: PDF · Maximum 16 MB</div>
</div>
</div>

<script>
const chat = document.getElementById("chat");
const input = document.getElementById("message");
const fileInput = document.getElementById("file");
const selected = document.getElementById("selected");
const sendButton = document.getElementById("send");
let history = [];
let currentFile = null;

function addMessage(role, text, filename="") {
 const welcome = document.getElementById("welcome");
 if (welcome) welcome.remove();

 const wrap = document.createElement("div");
 wrap.className = "message " + role;

 const name = document.createElement("div");
 name.className = "name";
 name.textContent = role === "user" ? "You" : "Mr Shah AI 🤖";

 const bubble = document.createElement("div");
 bubble.className = "bubble";
 bubble.textContent = text;

 wrap.appendChild(name);
 if (filename) {
  const tag = document.createElement("div");
  tag.className = "filetag";
  tag.textContent = "📎 " + filename;
  wrap.appendChild(tag);
 }
 wrap.appendChild(bubble);
 chat.appendChild(wrap);
 chat.scrollTop = chat.scrollHeight;
 return wrap;
}

fileInput.addEventListener("change", () => {
 currentFile = fileInput.files[0] || null;
 if (!currentFile) {
  selected.style.display = "none";
  return;
 }

 const allowed = ["image/jpeg","image/png","image/webp","application/pdf"];
 if (!allowed.includes(currentFile.type)) {
  alert("कृपया JPG, PNG, WEBP फोटो या PDF चुनें।");
  fileInput.value = "";
  currentFile = null;
  selected.style.display = "none";
  return;
 }

 if (currentFile.size > 15 * 1024 * 1024) {
  alert("फाइल 15 MB से छोटी होनी चाहिए।");
  fileInput.value = "";
  currentFile = null;
  selected.style.display = "none";
  return;
 }

 selected.textContent = "📎 " + currentFile.name + "  (चुनी गई)";
 selected.style.display = "block";
});

function speak(text) {
 if (!document.getElementById("voiceReply").checked) return;
 if (!("speechSynthesis" in window)) return;

 window.speechSynthesis.cancel();
 const speech = new SpeechSynthesisUtterance(text);
 speech.lang = document.getElementById("language").value;
 speech.rate = 1;
 window.speechSynthesis.speak(speech);
}

async function sendMessage() {
 const message = input.value.trim();
 if (!message && !currentFile) return;

 const filename = currentFile ? currentFile.name : "";
 const previousHistory = history.slice(-12);

 addMessage("user", message || "इस फाइल को देखकर बताइए।", filename);
 history.push({role:"user", text:message || "इस फाइल को देखकर बताइए।"});

 input.value = "";
 input.style.height = "auto";
 sendButton.disabled = true;

 const typing = document.createElement("div");
 typing.className = "typing";
 typing.textContent = "Mr Shah AI जवाब तैयार कर रहा है...";
 chat.appendChild(typing);

 const form = new FormData();
 form.append("message", message || "इस फाइल को देखकर समझाइए।");
 form.append("history", JSON.stringify(previousHistory));
 if (currentFile) form.append("file", currentFile);

 try {
  const response = await fetch("/chat", {
   method:"POST",
   body:form
  });

  const data = await response.json();
  typing.remove();

  if (!response.ok) throw new Error(data.error || "Server error");

  const reply = data.reply || "मुझे कोई जवाब नहीं मिला।";
  addMessage("bot", reply);
  history.push({role:"model", text:reply});
  speak(reply);

  currentFile = null;
  fileInput.value = "";
  selected.style.display = "none";

 } catch(error) {
  typing.remove();
  addMessage("bot", "माफ कीजिए, अभी समस्या आई है: " + error.message);
 } finally {
  sendButton.disabled = false;
  input.focus();
 }
}

function newChat() {
 if (!confirm("क्या आप नई बातचीत शुरू करना चाहते हैं?")) return;
 history = [];
 chat.innerHTML = `
 <div class="welcome" id="welcome">
 <div class="big">🤖</div>
 <h2>नमस्ते! मैं Mr Shah AI हूँ</h2>
 <p>आप मुझसे हिंदी, गुजराती या English में बात कर सकते हैं। फोटो या PDF भेजकर भी सवाल पूछ सकते हैं।</p>
 </div>`;
 input.value = "";
 currentFile = null;
 fileInput.value = "";
 selected.style.display = "none";
 window.speechSynthesis?.cancel();
}

input.addEventListener("input", () => {
 input.style.height = "auto";
 input.style.height = Math.min(input.scrollHeight,120) + "px";
});

input.addEventListener("keydown", (event) => {
 if (event.key === "Enter" && !event.shiftKey) {
  event.preventDefault();
  sendMessage();
 }
});

function startVoice() {
 const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
 if (!SpeechRecognition) {
  alert("इस ब्राउज़र में Voice Input उपलब्ध नहीं है। Chrome में कोशिश करें।");
  return;
 }

 const recognition = new SpeechRecognition();
 recognition.lang = document.getElementById("language").value;
 recognition.interimResults = false;
 recognition.onresult = (event) => {
  input.value = event.results[0][0].transcript;
  input.dispatchEvent(new Event("input"));
 };
 recognition.onerror = () => alert("आवाज पहचानने में समस्या आई। माइक्रोफोन की अनुमति जाँचें।");
 recognition.start();
}
</script>
</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/chat", methods=["POST"])
def chat():
    message = request.form.get("message", "").strip()
    uploaded = request.files.get("file")

    if not message and not uploaded:
        return jsonify({"error": "कृपया सवाल या फाइल भेजें।"}), 400

    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return jsonify({"error": "GEMINI_API_KEY Render में सेट नहीं है।"}), 500

    parts = []

    if uploaded and uploaded.filename:
        filename = secure_filename(uploaded.filename)
        mime_type = uploaded.mimetype

        allowed_types = {
            "image/jpeg", "image/png", "image/webp",
            "application/pdf"
        }

        if mime_type not in allowed_types:
            return jsonify({"error": "केवल JPG, PNG, WEBP और PDF फाइल स्वीकार हैं।"}), 400

        file_bytes = uploaded.read()

        if len(file_bytes) > 15 * 1024 * 1024:
            return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 400

        if not file_bytes:
            return jsonify({"error": "फाइल खाली है।"}), 400

        encoded_file = base64.b64encode(file_bytes).decode("utf-8")

        parts.append({
            "inlineData": {
                "mimeType": mime_type,
                "data": encoded_file
            }
        })

    # पिछले संदेशों को बातचीत के संदर्भ के लिए जोड़ें।
    import json

    try:
        previous = json.loads(request.form.get("history", "[]"))
    except (ValueError, TypeError):
        previous = []

    contents = []

    if isinstance(previous, list):
        for item in previous[-12:]:
            if not isinstance(item, dict):
                continue

            role = item.get("role")
            text = item.get("text", "")

            if role in ("user", "model") and isinstance(text, str) and text.strip():
                contents.append({
                    "role": role,
                    "parts": [{"text": text[:6000]}]
                })

    parts.append({
        "text": message or "कृपया इस अपलोड की गई फाइल को समझकर मेरे सवाल का जवाब दें।"
    })

    contents.append({
        "role": "user",
        "parts": parts
    })

    url = (
        "https://generativelanguage.googleapis.com/"
        "v1beta/models/" + MODEL + ":generateContent"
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
                "contents": contents,
                "generationConfig": {
                    "temperature": 0.7,
                    "maxOutputTokens": 2048
                }
            },
            timeout=120
        )

        result = response.json()

        if not response.ok:
            error_message = result.get("error", {}).get("message", "Gemini API में समस्या आई।")
            return jsonify({"error": error_message}), response.status_code

        candidates = result.get("candidates", [])
        if not candidates:
            return jsonify({"error": "AI से जवाब नहीं मिला।"}), 502

        answer_parts = candidates[0].get("content", {}).get("parts", [])
        answer = "\n".join(
            p.get("text", "") for p in answer_parts if p.get("text")
        ).strip()

        if not answer:
            answer = "मुझे इस बार जवाब नहीं मिला। कृपया फिर कोशिश करें।"

        return jsonify({"reply": answer})

    except requests.Timeout:
        return jsonify({"error": "जवाब आने में अधिक समय लगा। दोबारा कोशिश करें।"}), 504

    except requests.RequestException:
        return jsonify({"error": "इंटरनेट या Gemini सर्वर से कनेक्शन नहीं हो पाया।"}), 502

    except Exception:
        app.logger.exception("Chat request failed")
        return jsonify({"error": "सर्वर में समस्या आई। कृपया दोबारा कोशिश करें।"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
  
