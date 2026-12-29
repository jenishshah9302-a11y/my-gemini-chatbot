import os
import hmac
import requests
from flask import Blueprint, jsonify, request, render_template_string

json2video_bp = Blueprint("json2video", __name__)
BASE = "https://api.json2video.com/v2"

PAGE = r"""<!doctype html>
<html lang="hi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mr Shah AI — JSON2Video</title>
<style>
*{box-sizing:border-box}body{margin:0;padding:16px;background:#0b1020;color:#f5f7ff;font-family:Arial,sans-serif}.panel{max-width:680px;margin:18px auto;padding:20px;background:#14213b;border:1px solid #344463;border-radius:16px}h1{font-size:22px}p,.note{color:#b5c2dc;line-height:1.55;font-size:14px}label{display:block;margin:14px 0;color:#dce7ff;font-size:14px}input,select,textarea{display:block;width:100%;margin-top:7px;padding:12px;background:#202e49;color:white;border:1px solid #405174;border-radius:9px;font:inherit}textarea{min-height:110px}button{width:100%;padding:13px;border:0;border-radius:10px;background:linear-gradient(135deg,#6757f5,#268bdc);color:white;font-weight:bold;font-size:15px;margin-top:8px}button:disabled{opacity:.55}a{color:#8fc8ff}.result{margin-top:15px;white-space:pre-wrap;overflow-wrap:anywhere}.result video{width:100%;margin-top:10px;border-radius:10px}
</style></head><body><main class="panel"><a href="/">← Mr Shah AI पर वापस जाएँ</a><h1>🎞️ JSON2Video Studio</h1><p>JSON2Video Photo Reel से हिंदी voice-over, तस्वीरें, music और subtitles वाला वीडियो बनाएँ। पहले मुफ्त में कीमत जाँची जाएगी। वीडियो आपकी स्पष्ट अनुमति के बिना शुरू नहीं होगा।</p>
<label>Private Studio Access Code<input id="accessCode" type="password" autocomplete="current-password" required placeholder="अपना Studio Access Code भरें"></label>
<label>वीडियो का विषय या script<textarea id="idea" maxlength="4000" placeholder="जैसे: Mr Shah AI आपका स्मार्ट असिस्टेंट है..." required></textarea></label>
<label>वीडियो का आकार<select id="format"><option value="vertical">Vertical 9:16 — Reels / Shorts</option><option value="horizontal">Horizontal 16:9</option><option value="square">Square 1:1</option></select></label>
<label>वीडियो भाषा<select id="language"><option value="hi">Hindi</option><option value="gu">Gujarati</option><option value="en">English</option></select></label>
<label>Voice<select id="voice"><option value="Mark">Mark</option></select></label>
<button id="estimate" type="button">पहले मुफ्त कीमत जाँचें</button>
<div id="quote" class="result" aria-live="polite"></div>
<button id="create" type="button" disabled>कीमत देखकर वीडियो बनाएँ</button>
<div id="status" class="result" aria-live="polite"></div>
</main>
<script>
const accessCode=document.getElementById('accessCode'),idea=document.getElementById('idea'),format=document.getElementById('format'),language=document.getElementById('language'),voice=document.getElementById('voice'),quote=document.getElementById('quote'),statusBox=document.getElementById('status'),estimateBtn=document.getElementById('estimate'),createBtn=document.getElementById('create');
let lastQuote=null;
[idea,format,language,voice].forEach(el=>el.addEventListener('input',()=>{lastQuote=null;createBtn.disabled=true;quote.textContent='बदलाव हुआ है। नई कीमत जाँचें।';}));
function body(dry){return {access_code:accessCode.value.trim(),type:'photo',idea:idea.value.trim(),format:format.value,language:language.value,voice:voice.value,pictures:'auto',style:'auto',music:'auto',subtitles:'classic',emojis:'some',dry_run:dry};}
estimateBtn.onclick=async()=>{if(!accessCode.value.trim()){alert('पहले Private Studio Access Code भरें।');return;}if(!idea.value.trim()){alert('पहले विषय या script लिखें।');return;}estimateBtn.disabled=true;createBtn.disabled=true;quote.textContent='फ्री कीमत जाँची जा रही है...';statusBox.textContent='';try{const r=await fetch('/json2video/estimate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body(true))});const d=await r.json();if(!r.ok||!d.success)throw new Error(d.error||d.message||'कीमत जाँची नहीं जा सकी');lastQuote={credits:d.credits,balance:d.balance,seconds:d.estimated_seconds,idea:idea.value.trim(),format:format.value,language:language.value,voice:voice.value};quote.textContent='अनुमानित खर्च: '+d.credits+' credits\nआपका balance: '+d.balance+' credits\nवीडियो अवधि: लगभग '+d.estimated_seconds+' सेकंड\n\nFree plan के वीडियो पर JSON2Video watermark हो सकता है। कीमत बदलने पर फिर पुष्टि ली जाएगी।';createBtn.disabled=false;}catch(e){lastQuote=null;quote.textContent='जाँच में समस्या: '+e.message;}finally{estimateBtn.disabled=false;}};
createBtn.onclick=async()=>{if(!lastQuote)return;if(!confirm('यह वीडियो बनाने में '+lastQuote.credits+' credits लगेंगे। क्या आप स्पष्ट अनुमति देते हैं?'))return;createBtn.disabled=true;statusBox.textContent='वीडियो बनाने का अनुरोध भेजा जा रहा है...';try{const r=await fetch('/json2video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body(false),confirm_cost:true,expected_credits:lastQuote.credits})});const d=await r.json();if(!r.ok||!d.success)throw new Error(d.error||d.message||'वीडियो शुरू नहीं हुआ');statusBox.textContent='वीडियो बन रहा है। Reel ID: '+d.id+'\nस्थिति जाँची जा रही है...';for(let i=0;i<60;i++){await new Promise(resolve=>setTimeout(resolve,7000));const sr=await fetch('/json2video/status/'+encodeURIComponent(d.id),{headers:{'X-Video-Studio-Code':accessCode.value.trim()}});const sd=await sr.json();if(!sr.ok)throw new Error(sd.error||'Status नहीं मिला');if(sd.status==='done'){statusBox.textContent='✅ वीडियो तैयार है!';if(sd.video&&sd.video.url){const a=document.createElement('a');a.href=sd.video.download_url||sd.video.url;a.target='_blank';a.rel='noopener';a.textContent='वीडियो खोलें / डाउनलोड करें';statusBox.appendChild(document.createElement('br'));statusBox.appendChild(a);const v=document.createElement('video');v.controls=true;v.src=sd.video.url;statusBox.appendChild(v);}break;}if(sd.status==='error'){throw new Error((sd.error&&sd.error.message)||sd.error||'वीडियो नहीं बन पाया');}statusBox.textContent='वीडियो बन रहा है: '+sd.status+' · '+(sd.stage||'');} }catch(e){statusBox.textContent='समस्या: '+e.message;}finally{createBtn.disabled=false;}};
</script></body></html>"""

def _authorized(supplied):
    expected = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    return bool(expected and hmac.compare_digest(str(supplied or ""), expected))

def _api_key():
    return os.environ.get("JSON2VIDEO_API_KEY", "").strip()

def _headers():
    return {"x-api-key": _api_key(), "Content-Type": "application/json"}

@json2video_bp.route("/json2video")
def page():
    return render_template_string(PAGE)

@json2video_bp.route("/json2video/estimate", methods=["POST"])
def estimate():
    data = request.get_json(silent=True) or {}
    if not _authorized(data.get("access_code")):
        return jsonify({"error": "Private Studio Access Code गलत है या सेट नहीं है।"}), 403
    key = _api_key()
    if not key:
        return jsonify({"error": "Railway में JSON2VIDEO_API_KEY नहीं मिली।"}), 503
    idea = data.get("idea")
    if not isinstance(idea, str) or not idea.strip() or len(idea) > 4000:
        return jsonify({"error": "विषय या script 1 से 4,000 अक्षरों के बीच लिखें।"}), 400
    payload = {"type": "photo", "idea": idea.strip(), "format": data.get("format", "vertical"),
               "language": data.get("language", "hi"), "voice": data.get("voice", "Mark"),
               "pictures": "auto", "style": "auto", "music": "auto", "subtitles": "classic",
               "emojis": "some", "dry_run": True}
    if payload["format"] not in ("vertical", "horizontal", "square") or payload["language"] not in ("hi", "gu", "en"):
        return jsonify({"error": "वीडियो format या भाषा सही नहीं है।"}), 400
    try:
        r = requests.post(BASE + "/reels", headers=_headers(), json=payload, timeout=30)
        result = r.json()
        if not r.ok or not result.get("success"):
            return jsonify({"error": result.get("message") or result.get("error") or "JSON2Video कीमत नहीं बता पाया।"}), 502
        return jsonify({"success": True, "credits": result.get("credits"), "balance": result.get("balance"),
                        "estimated_seconds": result.get("estimated_seconds"), "max_seconds": result.get("max_seconds"),
                        "warnings": result.get("warnings", [])})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "JSON2Video से संपर्क नहीं हो पाया।"}), 502

@json2video_bp.route("/json2video/create", methods=["POST"])
def create():
    data = request.get_json(silent=True) or {}
    if not _authorized(data.get("access_code")):
        return jsonify({"error": "Private Studio Access Code गलत है या सेट नहीं है।"}), 403
    key = _api_key()
    if not key:
        return jsonify({"error": "Railway में JSON2VIDEO_API_KEY नहीं मिली।"}), 503
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "वीडियो बनाने की स्पष्ट अनुमति जरूरी है।"}), 400
    idea = data.get("idea")
    if not isinstance(idea, str) or not idea.strip() or len(idea) > 4000:
        return jsonify({"error": "विषय या script 1 से 4,000 अक्षरों के बीच लिखें।"}), 400
    payload = {"type": "photo", "idea": idea.strip(), "format": data.get("format", "vertical"),
               "language": data.get("language", "hi"), "voice": data.get("voice", "Mark"),
               "pictures": "auto", "style": "auto", "music": "auto", "subtitles": "classic",
               "emojis": "some", "dry_run": True}
    try:
        check = requests.post(BASE + "/reels", headers=_headers(), json=payload, timeout=30)
        estimate_data = check.json()
        if not check.ok or not estimate_data.get("success"):
            return jsonify({"error": estimate_data.get("message") or "खर्च दोबारा जाँचा नहीं जा सका; कोई वीडियो नहीं बनाया।"}), 502
        credits = estimate_data.get("credits")
        if credits is None or credits != data.get("expected_credits"):
            return jsonify({"error": "कीमत बदल गई है। कृपया फिर से मुफ्त कीमत जाँचें।", "new_credits": credits}), 409
        payload["dry_run"] = False
        r = requests.post(BASE + "/reels", headers=_headers(), json=payload, timeout=45)
        result = r.json()
        if not r.ok or not result.get("success"):
            return jsonify({"error": result.get("message") or result.get("error") or "JSON2Video ने वीडियो स्वीकार नहीं किया।"}), 502
        reel = result.get("reel") or {}
        return jsonify({"success": True, "id": reel.get("id"), "status": reel.get("status", "running")}), 202
    except (requests.RequestException, ValueError):
        return jsonify({"error": "JSON2Video से संपर्क नहीं हो पाया।"}), 502

@json2video_bp.route("/json2video/status/<reel_id>", methods=["GET"])
def reel_status(reel_id):
    if not _authorized(request.headers.get("X-Video-Studio-Code")):
        return jsonify({"error": "Private Studio Access Code गलत है या सेट नहीं है।"}), 403
    if not _api_key():
        return jsonify({"error": "JSON2VIDEO_API_KEY नहीं मिली।"}), 503
    if not isinstance(reel_id, str) or len(reel_id) > 64 or not reel_id.startswith("r_"):
        return jsonify({"error": "Reel ID सही नहीं है।"}), 400
    try:
        r = requests.get(BASE + "/reels/" + reel_id, headers=_headers(), timeout=25)
        result = r.json()
        if not r.ok or not result.get("success"):
            return jsonify({"error": result.get("message") or "Status नहीं मिला।"}), 502
        reel = result.get("reel") or {}
        return jsonify({"status": reel.get("status"), "stage": reel.get("stage"),
                        "video": reel.get("video"), "error": reel.get("error"),
                        "credits": reel.get("credits")})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "JSON2Video status से संपर्क नहीं हो पाया।"}), 502

def register_json2video_routes(app):
    app.register_blueprint(json2video_bp)
