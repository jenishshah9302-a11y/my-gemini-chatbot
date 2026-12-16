
import os
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<title>My Gemini Chatbot</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body {font-family:Arial; background:#f2f2f2; margin:0; padding:20px}
.box {max-width:650px; margin:auto; background:white; padding:20px; border-radius:12px}
h2 {text-align:center}
#chat {height:55vh; overflow:auto; border:1px solid #ddd; padding:12px; margin-bottom:12px}
.msg {padding:10px; margin:8px 0; border-radius:8px; background:#eee}
.user {background:#d9ebff}
input {width:72%; padding:12px; box-sizing:border-box}
button {padding:12px; cursor:pointer}
</style>
</head>
<body>
<div class="box">
<h2>My Gemini AI Chatbot 🤖</h2>
<div id="chat"></div>
<input id="message" placeholder="Apna message likhiye...">
<button onclick="send()">Send</button>
</div>
<script>
let history = [];
async function send() {
  let input = document.getElementById("message");
  let msg = input.value.trim();
  if (!msg) return;
  input.value = "";
  add("You: " + msg, true);
  history.push({role:"user", parts:[{text:msg}]});
  try {
    let r = await fetch("/chat", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({history:history})
    });
    let data = await r.json();
    if (!r.ok) throw new Error(data.error || "Request failed");
    add("Gemini: " + data.reply, false);
    history.push({role:"model", parts:[{text:data.reply}]});
  } catch(e) {
    add("Error: " + e.message, false);
  }
}
function add(text, user) {
  let d = document.createElement("div");
  d.className = "msg" + (user ? " user" : "");
  d.textContent = text;
  document.getElementById("chat").appendChild(d);
  d.scrollIntoView();
}
document.getElementById("message").addEventListener("keydown", e => {
  if(e.key === "Enter") send();
});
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
        return jsonify({"error":"API key is not configured"}), 500

    history = request.json.get("history", [])
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"

    try:
        response = requests.post(
            url,
            headers={
                "Content-Type":"application/json",
                "x-goog-api-key":key
            },
            json={"contents":history},
            timeout=90
        )
        if not response.ok:
            return jsonify({"error":"Gemini API error: " + response.text[:500]}), 502

        data = response.json()
        answer = data["candidates"][0]["content"]["parts"][0]["text"]
        return jsonify({"reply":answer})

    except Exception:
        return jsonify({"error":"Gemini se connection nahi ho paya. Dobara koshish karein."}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
  
