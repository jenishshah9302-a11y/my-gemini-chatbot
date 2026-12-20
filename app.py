
import os
import base64
import json
import io
import time
import logging
import re
import requests
from collections import defaultdict, deque
from flask import Flask, request, jsonify, render_template_string, send_file
from werkzeug.utils import secure_filename
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from xml.sax.saxutils import escape

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
app.config["JSON_SORT_KEYS"] = False
logging.basicConfig(level=logging.INFO)

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3-flash-preview")
MAX_FILE_BYTES = 15 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}

SYSTEM_INSTRUCTION = """You are Mr Shah AI 🤖, a friendly, intelligent and helpful personal AI assistant.
Your name is Mr Shah AI. Reply in the language used by the user: Hindi, Gujarati or English.
Use simple, clear language and explain technical steps one by one. Be respectful and honest.
Analyze uploaded images and PDFs when provided. Never claim to have created or seen a file unless you actually have.
Never reveal API keys, passwords, environment variables or confidential server information.
For medical, legal, financial and other important matters, explain limitations and encourage verification.
"""

_REQUESTS = defaultdict(deque)
RATE_LIMIT = 30
RATE_WINDOW_SECONDS = 60

HTML = r"""<!doctype html>
<html lang="hi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Mr Shah AI</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#0b1020;color:#f5f7ff;font-family:Arial,sans-serif;height:100dvh;overflow:hidden;display:flex;justify-content:center}
.app{width:100%;max-width:850px;height:100dvh;display:flex;flex-direction:column;background:linear-gradient(145deg,#111a32,#090e1c)}
header{padding:13px 15px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #26314c;background:#111a30;gap:8px}
.brand{display:flex;align-items:center;gap:10px}
.logo{width:42px;height:42px;border-radius:14px;display:grid;place-items:center;font-size:23px;background:linear-gradient(135deg,#6d5dfc,#00b8d9)}
h1{font-size:18px;margin:0}
.sub{font-size:11px;color:#9eaccb;margin-top:4px}
.newchat{background:#253456;color:white;border:0;padding:10px 12px;border-radius:11px;font-size:12px}
.chat{flex:1;overflow-y:auto;padding:18px 14px;display:flex;flex-direction:column;gap:15px}
.welcome{margin:auto;text-align:center;max-width:430px;padding:25px 15px}
.big{font-size:48px}
.welcome h2{font-size:23px;margin:12px 0}
.welcome p{color:#aab6d2;line-height:1.6;font-size:14px}
.message{display:flex;flex-direction:column;max-width:90%;gap:5px}
.message.user{align-self:flex-end}
.message.bot{align-self:flex-start}
.name{font-size:11px;color:#9cadd1;padding:0 5px}
.bubble{padding:12px 14px;border-radius:17px;line-height:1.6;font-size:14px;white-space:normal;overflow-wrap:anywhere}
.bubble p{margin:0 0 9px}.bubble p:last-child{margin-bottom:0}.bubble h1,.bubble h2,.bubble h3{margin:10px 0 6px;line-height:1.3}.bubble h1{font-size:18px}.bubble h2{font-size:16px}.bubble h3{font-size:15px}.bubble ul,.bubble ol{margin:5px 0 9px;padding-left:22px}.bubble li{margin:3px 0}.bubble code{background:#10182b;padding:2px 5px;border-radius:5px;font-family:monospace}.bubble strong{font-weight:700;color:#fff}
.user .bubble{background:#5148c9;border-bottom-right-radius:5px}
.bot .bubble{background:#1c2944;border:1px solid #2b3a5b;border-bottom-left-radius:5px}
.filetag{color:#b8d9ff;font-size:12px;padding:7px 10px;background:#172b48;border-radius:9px;width:fit-content}
.composer{padding:10px 12px calc(10px + env(safe-area-inset-bottom));border-top:1px solid #26314c;background:#10182b}
.selected{display:none;margin:0 0 9px;padding:8px 10px;background:#1b2b47;border-radius:10px;color:#c8d8f5;font-size:12px}
.inputbox{display:flex;align-items:flex-end;gap:7px;background:#1c2942;border:1px solid #344463;border-radius:18px;padding:7px}
textarea{flex:1;resize:none;border:0;outline:0;color:white;background:transparent;font-size:15px;min-height:40px;max-height:120px;padding:10px 5px;font-family:inherit}
textarea::placeholder{color:#9aa9c5}
.action{border:0;border-radius:12px;width:40px;height:42px;color:white;background:#344565;font-size:18px;flex-shrink:0}
.send{background:linear-gradient(135deg,#6757f5,#268bdc)}
button:disabled{opacity:.5}
.options{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:9px;font-size:12px;color:#aebbd4;flex-wrap:wrap}
.options select{background:#202e49;color:white;border:1px solid #405174;border-radius:9px;padding:7px;font-size:12px}
.hint{text-align:center;color:#7787a8;font-size:10px;margin-top:8px}
.typing{color:#aebbd4;font-size:13px;padding:10px}
.tools{display:flex;gap:7px;flex-wrap:wrap;margin-top:8px}
.tools button{background:#263858;color:#dce8ff;border:1px solid #405174;border-radius:9px;padding:8px 10px;font-size:12px}
@media(max-width:500px){.chat{padding:14px 10px}.message{max-width:95%}header{padding:10px}h1{font-size:16px}.sub{font-size:10px}.newchat{padding:9px;font-size:11px}}

.video-studio{padding:12px 14px;border-bottom:1px solid #26314c;background:#121d34;max-height:42vh;overflow:auto}
.video-studio summary{cursor:pointer;font-weight:700;color:#dce7ff;font-size:14px}
.video-form{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin-top:12px}
.video-form label{font-size:12px;color:#b7c5e0;display:flex;flex-direction:column;gap:5px}
.video-form input,.video-form select,.video-form textarea{width:100%;background:#202e49;color:white;border:1px solid #405174;border-radius:9px;padding:9px;font:inherit}
.video-form textarea{min-height:64px;max-height:110px}
.video-form .wide{grid-column:1/-1}
.video-form button{background:linear-gradient(135deg,#6757f5,#268bdc);border:0;color:white;padding:11px;border-radius:10px;font-weight:700}
.video-note{font-size:11px;color:#9eaccb;line-height:1.5}
.video-result{font-size:12px;color:#dce7ff;overflow-wrap:anywhere}
.video-result video{width:100%;max-height:260px;border-radius:12px;margin-top:8px;background:#05080f}
@media(max-width:500px){.video-form{grid-template-columns:1fr}.video-form .wide{grid-column:auto}}
</style>
</head>
<body>
<div class="app">
<header>
<div class="brand"><div class="logo">🤖</div><div><h1>Mr Shah AI</h1><div class="sub">Your personal AI assistant</div></div></div>
<button class="newchat" onclick="newChat()">＋ New Chat</button>
</header>
<details class="video-studio" id="videoStudio">
<summary>🎬 Cloud Video Studio — Text / Photo to Video</summary>
<div class="video-form">
<label class="wide">वीडियो का विवरण (Prompt)
<textarea id="videoPrompt" maxlength="12000" placeholder="उदाहरण: एक सुंदर भारतीय कैफे का सिनेमैटिक विज्ञापन, सुबह की सुनहरी रोशनी, कैमरा धीरे-धीरे आगे बढ़े..."></textarea></label>
<label>वीडियो का प्रकार
<select id="videoMode"><option value="text">Text to Video</option><option value="image">Photo to Video (नीचे फोटो चुनें)</option></select></label>
<label>Quality / मॉडल
<select id="videoQuality"><option value="fast">Fast & Budget — 720p</option><option value="high">High Quality — 1080p</option></select></label>
<label>Duration
<select id="videoDuration"><option value="5">5 सेकंड</option><option value="8">8 सेकंड</option><option value="10">10 सेकंड</option></select></label>
<label>Aspect Ratio
<select id="videoRatio"><option value="16:9">Landscape 16:9</option><option value="9:16">Portrait 9:16 (Reels/Shorts)</option><option value="1:1">Square 1:1</option></select></label>
<label class="wide">पहली फोटो (केवल Photo to Video)
<input type="file" id="videoImage" accept="image/jpeg,image/png,image/webp"></label>
<div class="wide video-note" id="videoEstimate">अनुमानित लागत चयन के अनुसार यहाँ दिखाई जाएगी। Generate दबाने से पहले लागत की पुष्टि आवश्यक है।</div>
<label class="wide" style="flex-direction:row;align-items:center"><input type="checkbox" id="videoConfirm" style="width:auto"> मैं अनुमानित लागत देखकर इस वीडियो को बनाने की अनुमति देता/देती हूँ।</label>
<button class="wide" id="videoGenerate" onclick="generateCloudVideo()">✨ Generate Video</button>
<div class="wide video-result" id="videoResult" aria-live="polite"></div>
</div>
</details>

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
<button class="action" onclick="document.getElementById('file').click()" title="फोटो या PDF जोड़ें">＋</button>
<textarea id="message" rows="1" placeholder="Message Mr Shah AI..."></textarea>
<button class="action" onclick="startVoice()" title="बोलकर लिखें">🎤</button>
<button class="action send" id="send" onclick="sendMessage()">➤</button>
</div>
<div class="options">
<label><input type="checkbox" id="voiceReply" checked> Voice Reply</label>
<label>AI Provider
<select id="provider" onchange="toggleModel()">
<option value="gemini">Gemini (फोटो/PDF सहित)</option>
<option value="openrouter" selected>OpenRouter (टेक्स्ट चैट)</option>
</select></label>
<label id="modelWrap" style="display:none">OpenRouter Model
<input id="model" value="openai/gpt-4o-mini" style="width:150px;background:#202e49;color:white;border:1px solid #405174;border-radius:9px;padding:7px">
</label>
<select id="language">
<option value="hi-IN">Hindi</option>
<option value="gu-IN">Gujarati</option>
<option value="en-US">English</option>
</select>
</div>
<div class="tools">
<button onclick="downloadLastPDF()">📄 जवाब का PDF डाउनलोड</button>
<button onclick="clearSavedHistory()">🧹 History साफ करें</button>
</div>
<div class="hint">JPG, PNG, WEBP या PDF · अधिकतम 15 MB · वीडियो generation इस संस्करण में उपलब्ध नहीं</div>
</div>
</div>
<script>
const chat=document.getElementById('chat'),input=document.getElementById('message'),fileInput=document.getElementById('file'),selected=document.getElementById('selected'),sendButton=document.getElementById('send');
let history=[];let currentFile=null;let lastReply='';
try{history=JSON.parse(localStorage.getItem('mrshah_history')||'[]');if(!Array.isArray(history))history=[];history.slice(-30).forEach(m=>addMessage(m.role==='model'?'bot':'user',m.text||''));}catch(e){history=[];}
function saveHistory(){try{localStorage.setItem('mrshah_history',JSON.stringify(history.slice(-30)));}catch(e){}}
function renderInline(parent,value){const parts=value.split(/(\*\*[^*]+\*\*|\*[^*]+\*|\x60[^\x60]+\x60)/g);for(const part of parts){if(!part)continue;let el=null;if(part.startsWith('**')&&part.endsWith('**')){el=document.createElement('strong');el.textContent=part.slice(2,-2);}else if(part.startsWith('*')&&part.endsWith('*')){el=document.createElement('em');el.textContent=part.slice(1,-1);}else if(part.startsWith('\x60')&&part.endsWith('\x60')){el=document.createElement('code');el.textContent=part.slice(1,-1);}if(el)parent.appendChild(el);else parent.appendChild(document.createTextNode(part));}}
function renderFormatted(bubble,value){let list=null,listType='';for(const line of String(value).split(/\r?\n/)){const trimmed=line.trim();if(!trimmed){list=null;listType='';continue;}const heading=trimmed.match(/^(#{1,3})\s+(.+)$/);const bullet=trimmed.match(/^[-*]\s+(.+)$/);const numbered=trimmed.match(/^\d+[.)]\s+(.+)$/);if(heading){list=null;const h=document.createElement('h'+heading[1].length);renderInline(h,heading[2]);bubble.appendChild(h);}else if(bullet||numbered){const type=bullet?'ul':'ol';if(!list||listType!==type){list=document.createElement(type);bubble.appendChild(list);listType=type;}const li=document.createElement('li');renderInline(li,(bullet||numbered)[1]);list.appendChild(li);}else{list=null;listType='';const p=document.createElement('p');renderInline(p,trimmed);bubble.appendChild(p);}}}
function addMessage(role,text,filename='',meta=''){const w=document.getElementById('welcome');if(w)w.remove();const wrap=document.createElement('div');wrap.className='message '+role;const name=document.createElement('div');name.className='name';name.textContent=role==='user'?'You':'Mr Shah AI 🤖';const bubble=document.createElement('div');bubble.className='bubble';if(role==='bot')renderFormatted(bubble,text);else bubble.textContent=text;wrap.appendChild(name);if(filename){const tag=document.createElement('div');tag.className='filetag';tag.textContent='📎 '+filename;wrap.appendChild(tag);}wrap.appendChild(bubble);if(meta){const info=document.createElement('div');info.className='filetag';info.textContent=meta;wrap.appendChild(info);}chat.appendChild(wrap);chat.scrollTop=chat.scrollHeight;return wrap;}
fileInput.addEventListener('change',()=>{currentFile=fileInput.files[0]||null;if(!currentFile){selected.style.display='none';return;}const allowed=['image/jpeg','image/png','image/webp','application/pdf'];if(!allowed.includes(currentFile.type)){alert('केवल JPG, PNG, WEBP या PDF चुनें।');fileInput.value='';currentFile=null;selected.style.display='none';return;}if(currentFile.size>15*1024*1024){alert('फाइल 15 MB से छोटी होनी चाहिए।');fileInput.value='';currentFile=null;selected.style.display='none';return;}selected.textContent='📎 '+currentFile.name+' (चुनी गई)';selected.style.display='block';});
function speak(t){if(!document.getElementById('voiceReply').checked||!('speechSynthesis'in window))return;window.speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(t);u.lang=document.getElementById('language').value;u.rate=1;window.speechSynthesis.speak(u);}
async function sendMessage(){const message=input.value.trim();if(!message&&!currentFile)return;const file=currentFile,filename=file?file.name:'';addMessage('user',message||'इस फाइल को देखकर समझाइए।',filename);history.push({role:'user',text:message||'इस फाइल को देखकर समझाइए।'});saveHistory();input.value='';input.style.height='auto';sendButton.disabled=true;const typing=document.createElement('div');typing.className='typing';typing.textContent='Mr Shah AI जवाब तैयार कर रहा है...';chat.appendChild(typing);const form=new FormData();form.append('message',message||'इस अपलोड की गई फाइल को देखकर समझाइए।');form.append('history',JSON.stringify(history.slice(-12,-1)));form.append('provider',document.getElementById('provider').value);form.append('model',document.getElementById('model').value.trim());if(file)form.append('file',file);try{const r=await fetch('/chat',{method:'POST',body:form});let d={};try{d=await r.json();}catch(e){}typing.remove();if(!r.ok)throw new Error(d.error||'Server error');lastReply=d.reply||'मुझे कोई जवाब नहीं मिला।';addMessage('bot',lastReply,'',d.provider?(d.provider==='openrouter'?'Provider: OpenRouter · Actual model: '+(d.model||'not reported'):'Provider: Gemini · Model: '+(d.model||'configured Gemini model')):'');history.push({role:'model',text:lastReply});saveHistory();speak(lastReply);currentFile=null;fileInput.value='';selected.style.display='none';}catch(e){typing.remove();addMessage('bot','माफ कीजिए, समस्या आई: '+e.message);}finally{sendButton.disabled=false;input.focus();}}
function toggleModel(){document.getElementById('modelWrap').style.display=document.getElementById('provider').value==='openrouter'?'inline-flex':'none';}
toggleModel();
function newChat(){if(!confirm('नई बातचीत शुरू करें?'))return;history=[];lastReply='';saveHistory();chat.innerHTML='<div class="welcome" id="welcome"><div class="big">🤖</div><h2>नमस्ते! मैं Mr Shah AI हूँ</h2><p>आप मुझसे हिंदी, गुजराती या English में बात कर सकते हैं। फोटो या PDF भेजकर भी सवाल पूछ सकते हैं।</p></div>';input.value='';currentFile=null;fileInput.value='';selected.style.display='none';if(window.speechSynthesis)window.speechSynthesis.cancel();}
function clearSavedHistory(){if(!confirm('क्या आप इस ब्राउज़र की सेव की गई बातचीत मिटाना चाहते हैं?'))return;history=[];lastReply='';saveHistory();chat.innerHTML='<div class="welcome" id="welcome"><div class="big">🤖</div><h2>नमस्ते! मैं Mr Shah AI हूँ</h2><p>आप मुझसे हिंदी, गुजराती या English में बात कर सकते हैं। फोटो या PDF भेजकर भी सवाल पूछ सकते हैं।</p></div>';input.value='';currentFile=null;fileInput.value='';selected.style.display='none';if(window.speechSynthesis)window.speechSynthesis.cancel();}
function downloadLastPDF(){if(!lastReply){alert('पहले AI से जवाब प्राप्त करें।');return;}fetch('/make-pdf',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:lastReply})}).then(async r=>{if(!r.ok){let d=await r.json();throw new Error(d.error||'PDF नहीं बन पाया');}return r.blob();}).then(blob=>{const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download='Mr-Shah-AI-Reply.pdf';a.click();URL.revokeObjectURL(u);}).catch(e=>alert(e.message));}
input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.min(input.scrollHeight,120)+'px';});input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();sendMessage();}});
function startVoice(){const SR=window.SpeechRecognition||window.webkitSpeechRecognition;if(!SR){alert('इस ब्राउज़र में Voice Input उपलब्ध नहीं है। Chrome में कोशिश करें।');return;}const rec=new SR();rec.lang=document.getElementById('language').value;rec.interimResults=false;rec.onresult=e=>{input.value=e.results[0][0].transcript;input.dispatchEvent(new Event('input'));};rec.onerror=()=>alert('माइक्रोफोन की अनुमति जाँचें।');rec.start();}

const videoDuration=document.getElementById('videoDuration'),videoQuality=document.getElementById('videoQuality'),videoEstimate=document.getElementById('videoEstimate');
function updateVideoEstimate(){const secs=Number(videoDuration.value);const high=videoQuality.value==='high';const rate=high?0.68:0.20;const amount=secs*rate;videoEstimate.textContent=high?('High Quality Seedance 2.5 · 1080p · अनुमानित 
</body>
</html>"""


def is_rate_limited(ip):
    now = time.time()
    q = _REQUESTS[ip]
    while q and now - q[0] > RATE_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 413


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "Mr Shah AI"})


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/chat", methods=["POST"])
def chat():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    if is_rate_limited(ip):
        return jsonify({"error": "बहुत अधिक अनुरोध हुए हैं। कृपया एक मिनट बाद कोशिश करें।"}), 429

    message = request.form.get("message", "").strip()
    uploaded = request.files.get("file")
    if not message and not uploaded:
        return jsonify({"error": "कृपया सवाल या फाइल भेजें।"}), 400

    provider = request.form.get("provider", "gemini").strip().lower()
    if provider not in ("gemini", "openrouter"):
        return jsonify({"error": "चुना गया AI provider मान्य नहीं है।"}), 400

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if provider == "gemini" and not key:
        return jsonify({"error": "GEMINI_API_KEY Railway Variables में सेट नहीं है।"}), 500
    if provider == "openrouter" and not openrouter_key:
        return jsonify({"error": "OpenRouter चालू करने के लिए Railway Variables में OPENROUTER_API_KEY जोड़ें। Gemini अभी भी बिना बदलाव काम करेगा।"}), 400

    parts = []
    if uploaded and uploaded.filename:
        mime_type = uploaded.mimetype or ""
        if mime_type not in ALLOWED_TYPES:
            return jsonify({"error": "केवल JPG, PNG, WEBP और PDF फाइल स्वीकार हैं।"}), 400
        file_bytes = uploaded.read(MAX_FILE_BYTES + 1)
        if len(file_bytes) > MAX_FILE_BYTES:
            return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 413
        if not file_bytes:
            return jsonify({"error": "फाइल खाली है।"}), 400
        signatures = {
            "image/jpeg": file_bytes.startswith(b"\xff\xd8\xff"),
            "image/png": file_bytes.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/webp": len(file_bytes) >= 12 and file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP",
            "application/pdf": file_bytes.startswith(b"%PDF-")
        }
        if not signatures.get(mime_type, False):
            return jsonify({"error": "फाइल का वास्तविक format सही नहीं है। कृपया सही फोटो या PDF चुनें।"}), 400
        parts.append({"inlineData": {"mimeType": mime_type, "data": base64.b64encode(file_bytes).decode("ascii")}})

    try:
        previous = json.loads(request.form.get("history", "[]"))
    except (ValueError, TypeError):
        previous = []

    contents = []
    if isinstance(previous, list):
        for item in previous[-12:]:
            if not isinstance(item, dict):
                continue
            role, old_text = item.get("role"), item.get("text", "")
            if role in ("user", "model") and isinstance(old_text, str) and old_text.strip():
                contents.append({"role": role, "parts": [{"text": old_text[:5000]}]})

    parts.append({"text": message or "कृपया इस अपलोड की गई फाइल को समझकर मेरे सवाल का जवाब दें।"})
    contents.append({"role": "user", "parts": parts})

    if provider == "openrouter":
        if uploaded and uploaded.filename:
            return jsonify({"error": "फोटो/PDF विश्लेषण के लिए Gemini provider चुनें। OpenRouter पर अभी text chat उपलब्ध है।"}), 400
        selected_model = request.form.get("model", "openai/gpt-4o-mini").strip()[:150] or "openai/gpt-4o-mini"
        messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
        if isinstance(previous, list):
            for item in previous[-12:]:
                if isinstance(item, dict) and item.get("role") in ("user", "model") and isinstance(item.get("text"), str):
                    messages.append({"role": "assistant" if item["role"] == "model" else "user", "content": item["text"][:5000]})
        messages.append({"role": "user", "content": message})
        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json", "HTTP-Referer": os.environ.get("APP_URL", "https://my-gemini-chatbot-production.up.railway.app"), "X-Title": "Mr Shah AI"},
                json={"model": selected_model, "messages": messages, "temperature": 0.7, "max_tokens": 2048},
                timeout=120
            )
            result = response.json()
            if not response.ok:
                detail = result.get("error", {}).get("message", "OpenRouter API में समस्या आई।")
                return jsonify({"error": detail}), 502
            answer = result.get("choices", [{}])[0].get("message", {}).get("content", "")
            return jsonify({"reply": answer or "मुझे इस बार जवाब नहीं मिला।", "provider": "openrouter", "model": result.get("model") or selected_model})
        except requests.Timeout:
            return jsonify({"error": "OpenRouter से जवाब आने में अधिक समय लगा।"}), 504
        except requests.RequestException:
            return jsonify({"error": "OpenRouter से कनेक्शन नहीं हो पाया।"}), 502
        except (ValueError, KeyError, IndexError, TypeError):
            return jsonify({"error": "OpenRouter से सही जवाब नहीं मिला।"}), 502

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    try:
        response = requests.post(
            url,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            json={
                "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                "contents": contents,
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}
            },
            timeout=120
        )
        try:
            result = response.json()
        except ValueError:
            result = {}

        if not response.ok:
            api_message = result.get("error", {}).get("message", "Gemini API में समस्या आई।")
            app.logger.warning("Gemini API returned HTTP %s", response.status_code)
            return jsonify({"error": api_message}), 502

        candidates = result.get("candidates", [])
        if not candidates:
            return jsonify({"error": "AI से जवाब नहीं मिला। कृपया दोबारा कोशिश करें।"}), 502

        answer_parts = candidates[0].get("content", {}).get("parts", [])
        answer = "\n".join(p.get("text", "") for p in answer_parts if p.get("text")).strip()
        return jsonify({"reply": answer or "मुझे इस बार जवाब नहीं मिला। कृपया फिर कोशिश करें।", "provider": "gemini", "model": MODEL})

    except requests.Timeout:
        return jsonify({"error": "जवाब आने में अधिक समय लगा। दोबारा कोशिश करें।"}), 504
    except requests.RequestException:
        return jsonify({"error": "इंटरनेट या Gemini सर्वर से कनेक्शन नहीं हो पाया।"}), 502
    except Exception:
        app.logger.exception("Chat request failed")
        return jsonify({"error": "सर्वर में समस्या आई। कृपया दोबारा कोशिश करें।"}), 500



@app.route("/video/create", methods=["POST"])
def runway_video_create():
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway → Variables में RUNWAYML_API_SECRET जोड़ने के बाद वीडियो generation चालू होगा।"}), 503
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 12000:
        return jsonify({"error": "वीडियो का विवरण 1 से 12,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले लागत की पुष्टि आवश्यक है।"}), 400
    quality = data.get("quality", "fast")
    if quality not in ("fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400
    ratio_map = {
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_map[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400
    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {"model": model, "promptText": prompt.strip(), "duration": duration, "ratio": ratio, "outputFormat": "mp4", "audio": True}
    endpoint = "text_to_video"
    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 14 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या बहुत बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        valid = {"image/jpeg": raw.startswith(b"\\xff\\xd8\\xff"), "image/png": raw.startswith(b"\\x89PNG\\r\\n\\x1a\\n"), "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"}
        if not valid.get(mime, False):
            return jsonify({"error": "फोटो का file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400
    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={"Authorization": "Bearer " + api_key, "X-Runway-Version": "2024-11-06", "Content-Type": "application/json"},
            json=payload, timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ। कुछ देर बाद task list जाँचें।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


@app.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={"Authorization": "Bearer " + api_key, "X-Runway-Version": "2024-11-06"},
            timeout=20
        )
        result = response.json()
        if not response.ok:
            return jsonify({"error": result.get("message", "Task status नहीं मिल पाया।")}), response.status_code
        return jsonify({"status": result.get("status", "PROCESSING"), "output": result.get("output", []), "failure": result.get("failure") or result.get("failureCode")})
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@app.route("/make-pdf", methods=["POST"])
def make_pdf():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "PDF बनाने के लिए जवाब उपलब्ध नहीं है।"}), 400
    if len(text) > 30000:
        return jsonify({"error": "PDF के लिए टेक्स्ट बहुत लंबा है।"}), 400

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=42, leftMargin=42, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("MrShahTitle", parent=styles["Title"], alignment=TA_LEFT, fontSize=17, leading=22, spaceAfter=18)
    body_style = ParagraphStyle("MrShahBody", parent=styles["BodyText"], fontSize=10, leading=16, spaceAfter=8)
    story = [Paragraph("Mr Shah AI - जवाब", title_style)]

    for line in text.splitlines() or [text]:
        story.append(Paragraph(escape(line) if line.strip() else "&nbsp;", body_style))

    try:
        doc.build(story)
    except Exception:
        app.logger.exception("PDF generation failed")
        return jsonify({"error": "PDF तैयार नहीं हो पाया।"}), 500

    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name="Mr-Shah-AI-Reply.pdf")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
+amount.toFixed(2)+' (लगभग; actual billing/provider minimum अलग हो सकता है)।'):('Seedance 2.5 Flash · 720p · अनुमानित 
</body>
</html>"""


def is_rate_limited(ip):
    now = time.time()
    q = _REQUESTS[ip]
    while q and now - q[0] > RATE_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 413


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "Mr Shah AI"})


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/chat", methods=["POST"])
def chat():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    if is_rate_limited(ip):
        return jsonify({"error": "बहुत अधिक अनुरोध हुए हैं। कृपया एक मिनट बाद कोशिश करें।"}), 429

    message = request.form.get("message", "").strip()
    uploaded = request.files.get("file")
    if not message and not uploaded:
        return jsonify({"error": "कृपया सवाल या फाइल भेजें।"}), 400

    provider = request.form.get("provider", "gemini").strip().lower()
    if provider not in ("gemini", "openrouter"):
        return jsonify({"error": "चुना गया AI provider मान्य नहीं है।"}), 400

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if provider == "gemini" and not key:
        return jsonify({"error": "GEMINI_API_KEY Railway Variables में सेट नहीं है।"}), 500
    if provider == "openrouter" and not openrouter_key:
        return jsonify({"error": "OpenRouter चालू करने के लिए Railway Variables में OPENROUTER_API_KEY जोड़ें। Gemini अभी भी बिना बदलाव काम करेगा।"}), 400

    parts = []
    if uploaded and uploaded.filename:
        mime_type = uploaded.mimetype or ""
        if mime_type not in ALLOWED_TYPES:
            return jsonify({"error": "केवल JPG, PNG, WEBP और PDF फाइल स्वीकार हैं।"}), 400
        file_bytes = uploaded.read(MAX_FILE_BYTES + 1)
        if len(file_bytes) > MAX_FILE_BYTES:
            return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 413
        if not file_bytes:
            return jsonify({"error": "फाइल खाली है।"}), 400
        signatures = {
            "image/jpeg": file_bytes.startswith(b"\xff\xd8\xff"),
            "image/png": file_bytes.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/webp": len(file_bytes) >= 12 and file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP",
            "application/pdf": file_bytes.startswith(b"%PDF-")
        }
        if not signatures.get(mime_type, False):
            return jsonify({"error": "फाइल का वास्तविक format सही नहीं है। कृपया सही फोटो या PDF चुनें।"}), 400
        parts.append({"inlineData": {"mimeType": mime_type, "data": base64.b64encode(file_bytes).decode("ascii")}})

    try:
        previous = json.loads(request.form.get("history", "[]"))
    except (ValueError, TypeError):
        previous = []

    contents = []
    if isinstance(previous, list):
        for item in previous[-12:]:
            if not isinstance(item, dict):
                continue
            role, old_text = item.get("role"), item.get("text", "")
            if role in ("user", "model") and isinstance(old_text, str) and old_text.strip():
                contents.append({"role": role, "parts": [{"text": old_text[:5000]}]})

    parts.append({"text": message or "कृपया इस अपलोड की गई फाइल को समझकर मेरे सवाल का जवाब दें।"})
    contents.append({"role": "user", "parts": parts})

    if provider == "openrouter":
        if uploaded and uploaded.filename:
            return jsonify({"error": "फोटो/PDF विश्लेषण के लिए Gemini provider चुनें। OpenRouter पर अभी text chat उपलब्ध है।"}), 400
        selected_model = request.form.get("model", "openai/gpt-4o-mini").strip()[:150] or "openai/gpt-4o-mini"
        messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
        if isinstance(previous, list):
            for item in previous[-12:]:
                if isinstance(item, dict) and item.get("role") in ("user", "model") and isinstance(item.get("text"), str):
                    messages.append({"role": "assistant" if item["role"] == "model" else "user", "content": item["text"][:5000]})
        messages.append({"role": "user", "content": message})
        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json", "HTTP-Referer": os.environ.get("APP_URL", "https://my-gemini-chatbot-production.up.railway.app"), "X-Title": "Mr Shah AI"},
                json={"model": selected_model, "messages": messages, "temperature": 0.7, "max_tokens": 2048},
                timeout=120
            )
            result = response.json()
            if not response.ok:
                detail = result.get("error", {}).get("message", "OpenRouter API में समस्या आई।")
                return jsonify({"error": detail}), 502
            answer = result.get("choices", [{}])[0].get("message", {}).get("content", "")
            return jsonify({"reply": answer or "मुझे इस बार जवाब नहीं मिला।", "provider": "openrouter", "model": result.get("model") or selected_model})
        except requests.Timeout:
            return jsonify({"error": "OpenRouter से जवाब आने में अधिक समय लगा।"}), 504
        except requests.RequestException:
            return jsonify({"error": "OpenRouter से कनेक्शन नहीं हो पाया।"}), 502
        except (ValueError, KeyError, IndexError, TypeError):
            return jsonify({"error": "OpenRouter से सही जवाब नहीं मिला।"}), 502

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    try:
        response = requests.post(
            url,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            json={
                "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                "contents": contents,
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}
            },
            timeout=120
        )
        try:
            result = response.json()
        except ValueError:
            result = {}

        if not response.ok:
            api_message = result.get("error", {}).get("message", "Gemini API में समस्या आई।")
            app.logger.warning("Gemini API returned HTTP %s", response.status_code)
            return jsonify({"error": api_message}), 502

        candidates = result.get("candidates", [])
        if not candidates:
            return jsonify({"error": "AI से जवाब नहीं मिला। कृपया दोबारा कोशिश करें।"}), 502

        answer_parts = candidates[0].get("content", {}).get("parts", [])
        answer = "\n".join(p.get("text", "") for p in answer_parts if p.get("text")).strip()
        return jsonify({"reply": answer or "मुझे इस बार जवाब नहीं मिला। कृपया फिर कोशिश करें।", "provider": "gemini", "model": MODEL})

    except requests.Timeout:
        return jsonify({"error": "जवाब आने में अधिक समय लगा। दोबारा कोशिश करें।"}), 504
    except requests.RequestException:
        return jsonify({"error": "इंटरनेट या Gemini सर्वर से कनेक्शन नहीं हो पाया।"}), 502
    except Exception:
        app.logger.exception("Chat request failed")
        return jsonify({"error": "सर्वर में समस्या आई। कृपया दोबारा कोशिश करें।"}), 500


@app.route("/make-pdf", methods=["POST"])
def make_pdf():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "PDF बनाने के लिए जवाब उपलब्ध नहीं है।"}), 400
    if len(text) > 30000:
        return jsonify({"error": "PDF के लिए टेक्स्ट बहुत लंबा है।"}), 400

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=42, leftMargin=42, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("MrShahTitle", parent=styles["Title"], alignment=TA_LEFT, fontSize=17, leading=22, spaceAfter=18)
    body_style = ParagraphStyle("MrShahBody", parent=styles["BodyText"], fontSize=10, leading=16, spaceAfter=8)
    story = [Paragraph("Mr Shah AI - जवाब", title_style)]

    for line in text.splitlines() or [text]:
        story.append(Paragraph(escape(line) if line.strip() else "&nbsp;", body_style))

    try:
        doc.build(story)
    except Exception:
        app.logger.exception("PDF generation failed")
        return jsonify({"error": "PDF तैयार नहीं हो पाया।"}), 500

    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name="Mr-Shah-AI-Reply.pdf")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
+amount.toFixed(2)+' (कम-से-कम $0.52 प्रति generation; actual billing provider पर निर्भर)।');document.getElementById('videoConfirm').checked=false;}
videoDuration.addEventListener('change',updateVideoEstimate);videoQuality.addEventListener('change',updateVideoEstimate);updateVideoEstimate();
async function generateCloudVideo(){const prompt=document.getElementById('videoPrompt').value.trim();const mode=document.getElementById('videoMode').value;const file=document.getElementById('videoImage').files[0];const confirmCost=document.getElementById('videoConfirm').checked;const result=document.getElementById('videoResult');const btn=document.getElementById('videoGenerate');if(!prompt){alert('कृपया वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(mode==='text'&&file){alert('फोटो के साथ वीडियो बनाने के लिए Photo to Video चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>10*1024*1024)){alert('JPG/PNG/WEBP फोटो चुनें, अधिकतम 10 MB।');return;}if(!confirmCost){alert('पहले अनुमानित लागत पढ़कर पुष्टि वाला checkbox चुनें।');return;}let imageData='';if(file){imageData=await new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(file);});}const secs=Number(videoDuration.value);const high=videoQuality.value==='high';const estimated=secs*(high?0.68:0.20);if(!window.confirm('अनुमानित लागत लगभग 
</body>
</html>"""


def is_rate_limited(ip):
    now = time.time()
    q = _REQUESTS[ip]
    while q and now - q[0] > RATE_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 413


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "Mr Shah AI"})


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/chat", methods=["POST"])
def chat():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    if is_rate_limited(ip):
        return jsonify({"error": "बहुत अधिक अनुरोध हुए हैं। कृपया एक मिनट बाद कोशिश करें।"}), 429

    message = request.form.get("message", "").strip()
    uploaded = request.files.get("file")
    if not message and not uploaded:
        return jsonify({"error": "कृपया सवाल या फाइल भेजें।"}), 400

    provider = request.form.get("provider", "gemini").strip().lower()
    if provider not in ("gemini", "openrouter"):
        return jsonify({"error": "चुना गया AI provider मान्य नहीं है।"}), 400

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if provider == "gemini" and not key:
        return jsonify({"error": "GEMINI_API_KEY Railway Variables में सेट नहीं है।"}), 500
    if provider == "openrouter" and not openrouter_key:
        return jsonify({"error": "OpenRouter चालू करने के लिए Railway Variables में OPENROUTER_API_KEY जोड़ें। Gemini अभी भी बिना बदलाव काम करेगा।"}), 400

    parts = []
    if uploaded and uploaded.filename:
        mime_type = uploaded.mimetype or ""
        if mime_type not in ALLOWED_TYPES:
            return jsonify({"error": "केवल JPG, PNG, WEBP और PDF फाइल स्वीकार हैं।"}), 400
        file_bytes = uploaded.read(MAX_FILE_BYTES + 1)
        if len(file_bytes) > MAX_FILE_BYTES:
            return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 413
        if not file_bytes:
            return jsonify({"error": "फाइल खाली है।"}), 400
        signatures = {
            "image/jpeg": file_bytes.startswith(b"\xff\xd8\xff"),
            "image/png": file_bytes.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/webp": len(file_bytes) >= 12 and file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP",
            "application/pdf": file_bytes.startswith(b"%PDF-")
        }
        if not signatures.get(mime_type, False):
            return jsonify({"error": "फाइल का वास्तविक format सही नहीं है। कृपया सही फोटो या PDF चुनें।"}), 400
        parts.append({"inlineData": {"mimeType": mime_type, "data": base64.b64encode(file_bytes).decode("ascii")}})

    try:
        previous = json.loads(request.form.get("history", "[]"))
    except (ValueError, TypeError):
        previous = []

    contents = []
    if isinstance(previous, list):
        for item in previous[-12:]:
            if not isinstance(item, dict):
                continue
            role, old_text = item.get("role"), item.get("text", "")
            if role in ("user", "model") and isinstance(old_text, str) and old_text.strip():
                contents.append({"role": role, "parts": [{"text": old_text[:5000]}]})

    parts.append({"text": message or "कृपया इस अपलोड की गई फाइल को समझकर मेरे सवाल का जवाब दें।"})
    contents.append({"role": "user", "parts": parts})

    if provider == "openrouter":
        if uploaded and uploaded.filename:
            return jsonify({"error": "फोटो/PDF विश्लेषण के लिए Gemini provider चुनें। OpenRouter पर अभी text chat उपलब्ध है।"}), 400
        selected_model = request.form.get("model", "openai/gpt-4o-mini").strip()[:150] or "openai/gpt-4o-mini"
        messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
        if isinstance(previous, list):
            for item in previous[-12:]:
                if isinstance(item, dict) and item.get("role") in ("user", "model") and isinstance(item.get("text"), str):
                    messages.append({"role": "assistant" if item["role"] == "model" else "user", "content": item["text"][:5000]})
        messages.append({"role": "user", "content": message})
        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json", "HTTP-Referer": os.environ.get("APP_URL", "https://my-gemini-chatbot-production.up.railway.app"), "X-Title": "Mr Shah AI"},
                json={"model": selected_model, "messages": messages, "temperature": 0.7, "max_tokens": 2048},
                timeout=120
            )
            result = response.json()
            if not response.ok:
                detail = result.get("error", {}).get("message", "OpenRouter API में समस्या आई।")
                return jsonify({"error": detail}), 502
            answer = result.get("choices", [{}])[0].get("message", {}).get("content", "")
            return jsonify({"reply": answer or "मुझे इस बार जवाब नहीं मिला।", "provider": "openrouter", "model": result.get("model") or selected_model})
        except requests.Timeout:
            return jsonify({"error": "OpenRouter से जवाब आने में अधिक समय लगा।"}), 504
        except requests.RequestException:
            return jsonify({"error": "OpenRouter से कनेक्शन नहीं हो पाया।"}), 502
        except (ValueError, KeyError, IndexError, TypeError):
            return jsonify({"error": "OpenRouter से सही जवाब नहीं मिला।"}), 502

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    try:
        response = requests.post(
            url,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            json={
                "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                "contents": contents,
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}
            },
            timeout=120
        )
        try:
            result = response.json()
        except ValueError:
            result = {}

        if not response.ok:
            api_message = result.get("error", {}).get("message", "Gemini API में समस्या आई।")
            app.logger.warning("Gemini API returned HTTP %s", response.status_code)
            return jsonify({"error": api_message}), 502

        candidates = result.get("candidates", [])
        if not candidates:
            return jsonify({"error": "AI से जवाब नहीं मिला। कृपया दोबारा कोशिश करें।"}), 502

        answer_parts = candidates[0].get("content", {}).get("parts", [])
        answer = "\n".join(p.get("text", "") for p in answer_parts if p.get("text")).strip()
        return jsonify({"reply": answer or "मुझे इस बार जवाब नहीं मिला। कृपया फिर कोशिश करें।", "provider": "gemini", "model": MODEL})

    except requests.Timeout:
        return jsonify({"error": "जवाब आने में अधिक समय लगा। दोबारा कोशिश करें।"}), 504
    except requests.RequestException:
        return jsonify({"error": "इंटरनेट या Gemini सर्वर से कनेक्शन नहीं हो पाया।"}), 502
    except Exception:
        app.logger.exception("Chat request failed")
        return jsonify({"error": "सर्वर में समस्या आई। कृपया दोबारा कोशिश करें।"}), 500


@app.route("/make-pdf", methods=["POST"])
def make_pdf():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "PDF बनाने के लिए जवाब उपलब्ध नहीं है।"}), 400
    if len(text) > 30000:
        return jsonify({"error": "PDF के लिए टेक्स्ट बहुत लंबा है।"}), 400

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=42, leftMargin=42, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("MrShahTitle", parent=styles["Title"], alignment=TA_LEFT, fontSize=17, leading=22, spaceAfter=18)
    body_style = ParagraphStyle("MrShahBody", parent=styles["BodyText"], fontSize=10, leading=16, spaceAfter=8)
    story = [Paragraph("Mr Shah AI - जवाब", title_style)]

    for line in text.splitlines() or [text]:
        story.append(Paragraph(escape(line) if line.strip() else "&nbsp;", body_style))

    try:
        doc.build(story)
    except Exception:
        app.logger.exception("PDF generation failed")
        return jsonify({"error": "PDF तैयार नहीं हो पाया।"}), 500

    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name="Mr-Shah-AI-Reply.pdf")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
+estimated.toFixed(2)+' है. Provider की minimum billing/actual charge अलग हो सकती है. क्या आप अभी generation शुरू करना चाहते हैं?'))return;btn.disabled=true;result.textContent='Runway पर आपका video task भेजा जा रहा है...';try{const response=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt,mode,quality:high?'high':'fast',duration:secs,ratio:document.getElementById('videoRatio').value,image_data:imageData,confirm_cost:true})});const data=await response.json();if(!response.ok)throw new Error(data.error||'Video task शुरू नहीं हो पाया।');result.textContent='Task शुरू हो गया: '+data.task_id+' · Status check हो रहा है...';await pollCloudVideo(data.task_id);}catch(e){result.textContent='समस्या: '+e.message;}finally{btn.disabled=false;}}
async function pollCloudVideo(taskId){const result=document.getElementById('videoResult');for(let i=0;i<90;i++){await new Promise(r=>setTimeout(r,5000));const response=await fetch('/video/status/'+encodeURIComponent(taskId));const data=await response.json();if(!response.ok)throw new Error(data.error||'Status प्राप्त नहीं हुआ।');const status=String(data.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+status+' · '+(i+1)+' check';if(status==='SUCCEEDED'){const url=(data.output||[])[0];if(url){result.innerHTML='';const link=document.createElement('a');link.href=url;link.target='_blank';link.rel='noopener';link.textContent='▶ वीडियो खोलें / डाउनलोड करें';link.style.color='#8fc8ff';result.appendChild(link);const video=document.createElement('video');video.controls=true;video.src=url;video.playsInline=true;result.appendChild(video);const note=document.createElement('div');note.className='video-note';note.textContent='ध्यान दें: Runway output link अस्थायी है। अभी यह आपकी स्थायी Cloud Video Library में सेव नहीं होता।';result.appendChild(note);}else result.textContent='वीडियो तैयार हुआ, लेकिन provider ने output link नहीं दिया।';return;}if(['FAILED','CANCELLED'].includes(status)){throw new Error(data.failure||('Generation '+status));}}result.textContent='वीडियो अभी बन रहा है। यह पेज खुला रखें और कुछ देर बाद status फिर जाँचें। Task ID: '+taskId;}
</script>
</body>
</html>"""


def is_rate_limited(ip):
    now = time.time()
    q = _REQUESTS[ip]
    while q and now - q[0] > RATE_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 413


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "Mr Shah AI"})


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/chat", methods=["POST"])
def chat():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    if is_rate_limited(ip):
        return jsonify({"error": "बहुत अधिक अनुरोध हुए हैं। कृपया एक मिनट बाद कोशिश करें।"}), 429

    message = request.form.get("message", "").strip()
    uploaded = request.files.get("file")
    if not message and not uploaded:
        return jsonify({"error": "कृपया सवाल या फाइल भेजें।"}), 400

    provider = request.form.get("provider", "gemini").strip().lower()
    if provider not in ("gemini", "openrouter"):
        return jsonify({"error": "चुना गया AI provider मान्य नहीं है।"}), 400

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if provider == "gemini" and not key:
        return jsonify({"error": "GEMINI_API_KEY Railway Variables में सेट नहीं है।"}), 500
    if provider == "openrouter" and not openrouter_key:
        return jsonify({"error": "OpenRouter चालू करने के लिए Railway Variables में OPENROUTER_API_KEY जोड़ें। Gemini अभी भी बिना बदलाव काम करेगा।"}), 400

    parts = []
    if uploaded and uploaded.filename:
        mime_type = uploaded.mimetype or ""
        if mime_type not in ALLOWED_TYPES:
            return jsonify({"error": "केवल JPG, PNG, WEBP और PDF फाइल स्वीकार हैं।"}), 400
        file_bytes = uploaded.read(MAX_FILE_BYTES + 1)
        if len(file_bytes) > MAX_FILE_BYTES:
            return jsonify({"error": "फाइल 15 MB से छोटी होनी चाहिए।"}), 413
        if not file_bytes:
            return jsonify({"error": "फाइल खाली है।"}), 400
        signatures = {
            "image/jpeg": file_bytes.startswith(b"\xff\xd8\xff"),
            "image/png": file_bytes.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/webp": len(file_bytes) >= 12 and file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP",
            "application/pdf": file_bytes.startswith(b"%PDF-")
        }
        if not signatures.get(mime_type, False):
            return jsonify({"error": "फाइल का वास्तविक format सही नहीं है। कृपया सही फोटो या PDF चुनें।"}), 400
        parts.append({"inlineData": {"mimeType": mime_type, "data": base64.b64encode(file_bytes).decode("ascii")}})

    try:
        previous = json.loads(request.form.get("history", "[]"))
    except (ValueError, TypeError):
        previous = []

    contents = []
    if isinstance(previous, list):
        for item in previous[-12:]:
            if not isinstance(item, dict):
                continue
            role, old_text = item.get("role"), item.get("text", "")
            if role in ("user", "model") and isinstance(old_text, str) and old_text.strip():
                contents.append({"role": role, "parts": [{"text": old_text[:5000]}]})

    parts.append({"text": message or "कृपया इस अपलोड की गई फाइल को समझकर मेरे सवाल का जवाब दें।"})
    contents.append({"role": "user", "parts": parts})

    if provider == "openrouter":
        if uploaded and uploaded.filename:
            return jsonify({"error": "फोटो/PDF विश्लेषण के लिए Gemini provider चुनें। OpenRouter पर अभी text chat उपलब्ध है।"}), 400
        selected_model = request.form.get("model", "openai/gpt-4o-mini").strip()[:150] or "openai/gpt-4o-mini"
        messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
        if isinstance(previous, list):
            for item in previous[-12:]:
                if isinstance(item, dict) and item.get("role") in ("user", "model") and isinstance(item.get("text"), str):
                    messages.append({"role": "assistant" if item["role"] == "model" else "user", "content": item["text"][:5000]})
        messages.append({"role": "user", "content": message})
        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json", "HTTP-Referer": os.environ.get("APP_URL", "https://my-gemini-chatbot-production.up.railway.app"), "X-Title": "Mr Shah AI"},
                json={"model": selected_model, "messages": messages, "temperature": 0.7, "max_tokens": 2048},
                timeout=120
            )
            result = response.json()
            if not response.ok:
                detail = result.get("error", {}).get("message", "OpenRouter API में समस्या आई।")
                return jsonify({"error": detail}), 502
            answer = result.get("choices", [{}])[0].get("message", {}).get("content", "")
            return jsonify({"reply": answer or "मुझे इस बार जवाब नहीं मिला।", "provider": "openrouter", "model": result.get("model") or selected_model})
        except requests.Timeout:
            return jsonify({"error": "OpenRouter से जवाब आने में अधिक समय लगा।"}), 504
        except requests.RequestException:
            return jsonify({"error": "OpenRouter से कनेक्शन नहीं हो पाया।"}), 502
        except (ValueError, KeyError, IndexError, TypeError):
            return jsonify({"error": "OpenRouter से सही जवाब नहीं मिला।"}), 502

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    try:
        response = requests.post(
            url,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            json={
                "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                "contents": contents,
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}
            },
            timeout=120
        )
        try:
            result = response.json()
        except ValueError:
            result = {}

        if not response.ok:
            api_message = result.get("error", {}).get("message", "Gemini API में समस्या आई।")
            app.logger.warning("Gemini API returned HTTP %s", response.status_code)
            return jsonify({"error": api_message}), 502

        candidates = result.get("candidates", [])
        if not candidates:
            return jsonify({"error": "AI से जवाब नहीं मिला। कृपया दोबारा कोशिश करें।"}), 502

        answer_parts = candidates[0].get("content", {}).get("parts", [])
        answer = "\n".join(p.get("text", "") for p in answer_parts if p.get("text")).strip()
        return jsonify({"reply": answer or "मुझे इस बार जवाब नहीं मिला। कृपया फिर कोशिश करें।", "provider": "gemini", "model": MODEL})

    except requests.Timeout:
        return jsonify({"error": "जवाब आने में अधिक समय लगा। दोबारा कोशिश करें।"}), 504
    except requests.RequestException:
        return jsonify({"error": "इंटरनेट या Gemini सर्वर से कनेक्शन नहीं हो पाया।"}), 502
    except Exception:
        app.logger.exception("Chat request failed")
        return jsonify({"error": "सर्वर में समस्या आई। कृपया दोबारा कोशिश करें।"}), 500


@app.route("/make-pdf", methods=["POST"])
def make_pdf():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "PDF बनाने के लिए जवाब उपलब्ध नहीं है।"}), 400
    if len(text) > 30000:
        return jsonify({"error": "PDF के लिए टेक्स्ट बहुत लंबा है।"}), 400

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=42, leftMargin=42, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("MrShahTitle", parent=styles["Title"], alignment=TA_LEFT, fontSize=17, leading=22, spaceAfter=18)
    body_style = ParagraphStyle("MrShahBody", parent=styles["BodyText"], fontSize=10, leading=16, spaceAfter=8)
    story = [Paragraph("Mr Shah AI - जवाब", title_style)]

    for line in text.splitlines() or [text]:
        story.append(Paragraph(escape(line) if line.strip() else "&nbsp;", body_style))

    try:
        doc.build(story)
    except Exception:
        app.logger.exception("PDF generation failed")
        return jsonify({"error": "PDF तैयार नहीं हो पाया।"}), 500

    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name="Mr-Shah-AI-Reply.pdf")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
