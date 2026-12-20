import os
import re
import base64
import hmac
import tempfile
import uuid
from urllib.parse import quote
import requests
from flask import Blueprint, jsonify, request, render_template_string

video_bp = Blueprint("video_studio", __name__)

VIDEO_HTML = r"""<!doctype html>
<html lang="hi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mr Shah AI — Cloud Video Studio</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0b1020;color:#f5f7ff;font-family:Arial,sans-serif;padding:18px}.panel{max-width:680px;margin:20px auto;background:#14213b;border:1px solid #344463;border-radius:18px;padding:18px}h1{font-size:22px}p,.note{color:#aebbd4;line-height:1.5;font-size:13px}label{display:block;margin:13px 0;color:#c9d6ed;font-size:13px}input,select,textarea{display:block;width:100%;margin-top:6px;background:#202e49;color:white;border:1px solid #405174;border-radius:9px;padding:11px;font:inherit}textarea{min-height:100px}button{width:100%;background:linear-gradient(135deg,#6757f5,#268bdc);border:0;color:white;padding:13px;border-radius:10px;font-weight:bold;font-size:15px}a{color:#8fc8ff}.result{margin-top:14px;overflow-wrap:anywhere}.result video{width:100%;margin-top:10px;border-radius:12px}
</style></head><body><main class="panel"><a href="/">← Mr Shah AI पर वापस जाएँ</a><h1>🎬 Cloud Video Studio</h1><p>Text-to-Video और Photo-to-Video. Runway Seedance मॉडल पर वीडियो बनेगा। Generate करने से पहले खर्च की पुष्टि आवश्यक है।</p>
<form id="videoForm">
<label>Private Studio Access Code<input type="password" id="accessCode" autocomplete="current-password" required placeholder="Railway में सेट किया गया access code"></label>
<label>वीडियो का विवरण (अधिकतम 1,000 अक्षर)<textarea id="prompt" maxlength="1000" required placeholder="जैसे: भारतीय कैफे का cinematic promotional video, सुबह की golden light..."></textarea></label>
<label>वीडियो प्रकार<select id="mode"><option value="text">Text to Video</option><option value="image">Photo to Video</option></select></label>
<label>फोटो (Photo to Video के लिए)<input type="file" id="photo" accept="image/jpeg,image/png,image/webp"></label>
<label>Quality<select id="quality"><option value="economy">Lowest Cost — Seedance 2.5 Flash · 480p</option><option value="fast">Fast & Clear — Seedance 2.5 Flash · 720p</option><option value="high">High Quality — Seedance 2.5 · 1080p</option></select></label>
<label>Duration<select id="duration"><option value="5">5 seconds</option><option value="8">8 seconds</option><option value="10">10 seconds</option></select></label>
<label>Aspect ratio<select id="ratio"><option value="16:9">Landscape 16:9</option><option value="9:16">Portrait 9:16 (Reels/Shorts)</option><option value="1:1">Square</option></select></label>
<p id="estimate" class="note"></p>
<label><input type="checkbox" id="confirm" style="display:inline;width:auto"> मैंने अनुमानित खर्च पढ़ लिया है और इस generation की अनुमति देता/देती हूँ।</label>
<button id="submit" type="submit">✨ Generate Video</button></form><section style="border-top:1px solid #344463;margin-top:18px;padding-top:12px"><h2 style="font-size:18px">✂️ Video Edit</h2><p>MP4 वीडियो चुनें और बदलाव लिखें। Runway Seedance 2.5 edit करेगा। यह अलग paid generation है; input और output दोनों की अवधि के अनुसार शुल्क लग सकता है।</p><label>MP4 वीडियो (अधिकतम 4 MB)<input type="file" id="editVideo" accept="video/mp4"></label><label>बदलाव का निर्देश<textarea id="editPrompt" maxlength="1000" placeholder="जैसे: background को sunset beach में बदलें..."></textarea></label><label><input type="checkbox" id="editConfirm" style="display:inline;width:auto"> मैं अलग paid edit की अनुमति देता/देती हूँ।</label><button type="button" id="editButton" onclick="editVideoNow()" style="background:#8a4db8">✂️ Edit Video</button></section><button type="button" id="libraryButton" onclick="loadLibrary()" style="margin-top:12px;background:#263858">☁️ मेरी Cloud Library खोलें</button><div id="library" class="result" aria-live="polite"></div><div class="result" id="result" aria-live="polite"></div></main>
<script>
var form=document.getElementById('videoForm'),result=document.getElementById('result');
function estimate(){var n=Number(document.getElementById('duration').value),q=document.getElementById('quality').value,high=q==='high',economy=q==='economy',rate=high?0.68:(economy?0.13:0.20),min=high?0.80:0.52,cost=Math.max(n*rate,min),model=high?'Seedance 2.5 · 1080p · $0.68/sec':(economy?'Seedance 2.5 Flash · 480p · $0.13/sec':'Seedance 2.5 Flash · 720p · $0.20/sec');document.getElementById('estimate').textContent=model+'. Estimated total: $'+cost.toFixed(2)+' (minimum $'+min.toFixed(2)+' per generation). Actual charge is determined by Runway; failed moderation can still be charged.';document.getElementById('confirm').checked=false;}
document.getElementById('duration').addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library और History लोड हो रही है...';try{var pair=await Promise.all([fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),fetch('/video/history',{headers:{'X-Video-Studio-Code':code}})]),lib=await pair[0].json(),hist=await pair[1].json();if(!pair[0].ok)throw new Error(lib.error||'Library नहीं खुली');box.innerHTML='';var h=document.createElement('h3');h.textContent='📚 Video History';box.appendChild(h);if(pair[1].ok&&hist.items&&hist.items.length){hist.items.forEach(function(job){var p=document.createElement('p');p.textContent=(job.status||'UNKNOWN')+' · '+(job.mode||'video')+' · '+(job.created_at||job.updated_at||'')+' · '+(job.task_id||'');box.appendChild(p);});}else{var p=document.createElement('p');p.textContent=hist.error||'अभी cloud history खाली है।';box.appendChild(p);}var title=document.createElement('h3');title.textContent='☁️ Saved Videos';box.appendChild(title);if(!lib.items||!lib.items.length){var empty=document.createElement('p');empty.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';box.appendChild(empty);}else{lib.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);var share=document.createElement('button');share.type='button';share.textContent='🔗 Share link copy';share.style.marginTop='8px';share.onclick=function(){if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(item.url).then(function(){share.textContent='Copied!';}).catch(function(){prompt('Share link copy करें:',item.url);});}else{prompt('Share link copy करें:',item.url);}};wrap.appendChild(share);box.appendChild(wrap);});}}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function editVideoNow(){var code=document.getElementById('accessCode').value.trim(),file=document.getElementById('editVideo').files[0],promptText=document.getElementById('editPrompt').value.trim();if(!code){alert('पहले Access Code भरें।');return;}if(!file||file.type!=='video/mp4'||file.size>4*1024*1024){alert('4 MB तक की MP4 फ़ाइल चुनें।');return;}if(!promptText){alert('Edit निर्देश लिखें।');return;}if(!document.getElementById('editConfirm').checked){alert('Paid edit की पुष्टि करें।');return;}if(!confirm('Runway video edit paid है। Input और output दोनों पर शुल्क लग सकता है। क्या आप आगे बढ़ना चाहते हैं?'))return;var data=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('editButton');btn.disabled=true;result.textContent='Edit task शुरू हो रहा है...';try{var r=await fetch('/video/edit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({access_code:code,video_data:data,prompt:promptText,confirm_cost:true})}),d=await r.json();if(!r.ok)throw new Error(d.error||'Edit request failed');var h=JSON.parse(localStorage.getItem('mrshah_video_tasks')||'[]');h.unshift({task_id:d.task_id,status:d.status||'PENDING',mode:'edit',created_at:new Date().toISOString()});localStorage.setItem('mrshah_video_tasks',JSON.stringify(h.slice(0,100)));result.textContent='Edit task शुरू हुआ: '+d.task_id+'. Status के लिए Cloud Library खोलें।';}catch(e){result.textContent='Edit समस्या: '+e.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],quality=document.getElementById('quality').value,high=quality==='high',rate=high?0.68:(quality==='economy'?0.13:0.20),minimum=high?0.80:0.52,duration=Number(document.getElementById('duration').value),cost=Math.max(duration*rate,minimum);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:quality,duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');var saved=JSON.parse(localStorage.getItem('mrshah_video_tasks')||'[]');saved.unshift({task_id:d.task_id,status:d.status||'PENDING',mode:mode,created_at:new Date().toISOString()});localStorage.setItem('mrshah_video_tasks',JSON.stringify(saved.slice(0,100)));result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("economy", "fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "economy": {"16:9": "854:480", "9:16": "480:854", "1:1": "640:640"},
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        try:
            _save_job_record(task_id, {"task_id": task_id, "status": result.get("status", "PENDING"), "model": model, "prompt": prompt.strip(), "mode": mode, "quality": quality, "duration": duration, "created_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()})
        except requests.RequestException:
            pass
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/edit", methods=["POST"])
def runway_video_edit():
    data = request.get_json(silent=True) or {}
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    if not studio_code or not hmac.compare_digest(str(data.get("access_code", "")), studio_code):
        return jsonify({"error": "Studio Access Code गलत है या सेट नहीं है।"}), 403
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Paid video edit की पुष्टि जरूरी है।"}), 400
    prompt = data.get("prompt", "")
    video_data = data.get("video_data", "")
    match = re.fullmatch(r"data:video/mp4;base64,([A-Za-z0-9+/=]+)", video_data) if isinstance(video_data, str) else None
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000 or not match or len(video_data) > 6 * 1024 * 1024:
        return jsonify({"error": "1,000 अक्षरों तक edit निर्देश और अधिकतम 4 MB MP4 वीडियो जरूरी है।"}), 400
    try:
        raw = base64.b64decode(match.group(1), validate=True)
    except Exception:
        return jsonify({"error": "MP4 वीडियो पढ़ा नहीं जा सका।"}), 400
    if b"ftyp" not in raw[:32]:
        return jsonify({"error": "यह valid MP4 file नहीं है।"}), 400
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Video editing के लिए SUPABASE_URL और SUPABASE_SECRET_KEY Railway में जोड़ें।"}), 503
    if not api_key:
        return jsonify({"error": "RUNWAYML_API_SECRET सेट नहीं है।"}), 503
    base = project_url + "/storage/v1"
    headers = {"apikey": secret_key, "Authorization": "Bearer " + secret_key, "Content-Type": "application/json"}
    try:
        bucket = "mr-shah-videos"
        created = requests.post(base + "/bucket", headers=headers, json={"id": bucket, "name": bucket, "public": False}, timeout=20)
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket verify नहीं हुआ।"}), 502
        object_path = "inputs/" + uuid.uuid4().hex + ".mp4"
        upload_headers = dict(headers)
        upload_headers["Content-Type"] = "video/mp4"
        uploaded = requests.post(base + "/object/" + bucket + "/" + quote(object_path, safe="/"), headers=upload_headers, data=raw, timeout=60)
        if not uploaded.ok:
            return jsonify({"error": "Source video को सुरक्षित storage में upload नहीं कर पाए।"}), 502
        signed = requests.post(base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"), headers=headers, json={"expiresIn": 3600}, timeout=20)
        if not signed.ok or not (signed.json() or {}).get("signedURL"):
            return jsonify({"error": "Temporary secure video URL नहीं बन सका।"}), 502
        signed_path = signed.json()["signedURL"]
        video_url = signed_path if signed_path.startswith(("https://", "http://")) else project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
        response = requests.post("https://api.dev.runwayml.com/v1/video_to_video", headers={"Authorization": "Bearer " + api_key, "X-Runway-Version": "2024-11-06", "Content-Type": "application/json"}, json={"model": "seedance2_5", "promptVideo": video_url, "promptText": prompt.strip(), "mode": "edit", "duration": "auto", "outputFormat": "mp4"}, timeout=45)
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("message")
            return jsonify({"error": str(detail or "Runway ने edit request स्वीकार नहीं की।")[:400]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में Task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING")}), 202
    except requests.RequestException:
        return jsonify({"error": "Supabase या Runway API से संपर्क नहीं हो पाया।"}), 502

def _save_job_record(task_id, record):
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return False
    base = project_url + "/storage/v1"
    headers = {"apikey": secret_key, "Authorization": "Bearer " + secret_key, "Content-Type": "application/json"}
    bucket = "mr-shah-videos"
    created = requests.post(base + "/bucket", headers=headers, json={"id": bucket, "name": bucket, "public": False}, timeout=15)
    if created.status_code not in (200, 201, 409):
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=10)
        if check.status_code != 200:
            return False
    path = "jobs/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".json"
    upload_headers = dict(headers)
    upload_headers["x-upsert"] = "true"
    response = requests.post(base + "/object/" + bucket + "/" + quote(path, safe="/"), headers=upload_headers, data=__import__("json").dumps(record, ensure_ascii=False).encode("utf-8"), timeout=15)
    return response.ok


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        try:
            _save_job_record(task_id, {"task_id": task_id, "status": status, "output": output, "model": result.get("model"), "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(), "failure": result.get("failure") or result.get("failureCode")})
        except requests.RequestException:
            pass
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


@video_bp.route("/video/history", methods=["GET"])
def runway_video_history():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code or not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है या सेट नहीं है।"}), 403
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Cloud History के लिए SUPABASE_URL और SUPABASE_SECRET_KEY जोड़ें।"}), 503
    base = project_url + "/storage/v1"
    headers = {"apikey": secret_key, "Authorization": "Bearer " + secret_key, "Content-Type": "application/json"}
    try:
        listed = requests.post(base + "/object/list/mr-shah-videos", headers=headers, json={"prefix": "jobs/", "limit": 100, "offset": 0, "sortBy": {"column": "created_at", "order": "desc"}}, timeout=20)
        if not listed.ok:
            return jsonify({"error": "Cloud History list नहीं हो सकी।"}), 502
        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.endswith(".json"):
                continue
            path = "jobs/" + name
            item_response = requests.get(base + "/object/authenticated/mr-shah-videos/" + quote(path, safe="/"), headers=headers, timeout=15)
            if item_response.ok:
                try:
                    item = item_response.json()
                    if isinstance(item, dict):
                        items.append(item)
                except ValueError:
                    pass
        items.sort(key=lambda x: x.get("updated_at") or x.get("created_at") or "", reverse=True)
        return jsonify({"items": items[:100]})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud History से संपर्क नहीं हो पाया।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
+cost.toFixed(2)+' (minimum 
document.getElementById('duration').addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library लोड हो रही है...';try{var r=await fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),d=await r.json();if(!r.ok)throw new Error(d.error||'Library नहीं खुली');box.innerHTML='';if(!d.items||!d.items.length){box.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';return;}d.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);if(item.created_at){var p=document.createElement('p');p.textContent='सेव किया गया: '+new Date(item.created_at).toLocaleString();wrap.appendChild(p);}box.appendChild(wrap);});}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],high=document.getElementById('quality').value==='high',duration=Number(document.getElementById('duration').value),cost=Math.max(duration*(high?0.68:0.20),high?0.80:0.52);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:high?'high':'fast',duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
+min.toFixed(2)+' per generation). Failed input moderation can still be charged. Actual charge is determined by Runway.';document.getElementById('confirm').checked=false;}
document.getElementById('duration').addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library लोड हो रही है...';try{var r=await fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),d=await r.json();if(!r.ok)throw new Error(d.error||'Library नहीं खुली');box.innerHTML='';if(!d.items||!d.items.length){box.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';return;}d.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);if(item.created_at){var p=document.createElement('p');p.textContent='सेव किया गया: '+new Date(item.created_at).toLocaleString();wrap.appendChild(p);}box.appendChild(wrap);});}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],high=document.getElementById('quality').value==='high',duration=Number(document.getElementById('duration').value),cost=Math.max(duration*(high?0.68:0.20),high?0.80:0.52);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:high?'high':'fast',duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
+cost.toFixed(2)+' (minimum .addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library लोड हो रही है...';try{var r=await fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),d=await r.json();if(!r.ok)throw new Error(d.error||'Library नहीं खुली');box.innerHTML='';if(!d.items||!d.items.length){box.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';return;}d.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);if(item.created_at){var p=document.createElement('p');p.textContent='सेव किया गया: '+new Date(item.created_at).toLocaleString();wrap.appendChild(p);}box.appendChild(wrap);});}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],quality=document.getElementById('quality').value,high=quality==='high',rate=high?0.68:(quality==='economy'?0.13:0.20),minimum=high?0.80:0.52,duration=Number(document.getElementById('duration').value),cost=Math.max(duration*rate,minimum);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:quality,duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("economy", "fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "economy": {"16:9": "854:480", "9:16": "480:854", "1:1": "640:640"},
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
+cost.toFixed(2)+' (minimum 
document.getElementById('duration').addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library लोड हो रही है...';try{var r=await fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),d=await r.json();if(!r.ok)throw new Error(d.error||'Library नहीं खुली');box.innerHTML='';if(!d.items||!d.items.length){box.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';return;}d.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);if(item.created_at){var p=document.createElement('p');p.textContent='सेव किया गया: '+new Date(item.created_at).toLocaleString();wrap.appendChild(p);}box.appendChild(wrap);});}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],high=document.getElementById('quality').value==='high',duration=Number(document.getElementById('duration').value),cost=Math.max(duration*(high?0.68:0.20),high?0.80:0.52);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:high?'high':'fast',duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
+min.toFixed(2)+' per generation). Failed input moderation can still be charged. Actual charge is determined by Runway.';document.getElementById('confirm').checked=false;}
document.getElementById('duration').addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library लोड हो रही है...';try{var r=await fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),d=await r.json();if(!r.ok)throw new Error(d.error||'Library नहीं खुली');box.innerHTML='';if(!d.items||!d.items.length){box.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';return;}d.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);if(item.created_at){var p=document.createElement('p');p.textContent='सेव किया गया: '+new Date(item.created_at).toLocaleString();wrap.appendChild(p);}box.appendChild(wrap);});}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],high=document.getElementById('quality').value==='high',duration=Number(document.getElementById('duration').value),cost=Math.max(duration*(high?0.68:0.20),high?0.80:0.52);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:high?'high':'fast',duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
+min.toFixed(2)+' per generation). Failed input moderation can still be charged. Actual charge is determined by Runway.';document.getElementById('confirm').checked=false;}
document.getElementById('duration').addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library लोड हो रही है...';try{var r=await fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),d=await r.json();if(!r.ok)throw new Error(d.error||'Library नहीं खुली');box.innerHTML='';if(!d.items||!d.items.length){box.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';return;}d.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);if(item.created_at){var p=document.createElement('p');p.textContent='सेव किया गया: '+new Date(item.created_at).toLocaleString();wrap.appendChild(p);}box.appendChild(wrap);});}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],quality=document.getElementById('quality').value,high=quality==='high',rate=high?0.68:(quality==='economy'?0.13:0.20),minimum=high?0.80:0.52,duration=Number(document.getElementById('duration').value),cost=Math.max(duration*rate,minimum);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:quality,duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("economy", "fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "economy": {"16:9": "854:480", "9:16": "480:854", "1:1": "640:640"},
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
+cost.toFixed(2)+' (minimum 
document.getElementById('duration').addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library लोड हो रही है...';try{var r=await fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),d=await r.json();if(!r.ok)throw new Error(d.error||'Library नहीं खुली');box.innerHTML='';if(!d.items||!d.items.length){box.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';return;}d.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);if(item.created_at){var p=document.createElement('p');p.textContent='सेव किया गया: '+new Date(item.created_at).toLocaleString();wrap.appendChild(p);}box.appendChild(wrap);});}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],high=document.getElementById('quality').value==='high',duration=Number(document.getElementById('duration').value),cost=Math.max(duration*(high?0.68:0.20),high?0.80:0.52);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:high?'high':'fast',duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
+min.toFixed(2)+' per generation). Failed input moderation can still be charged. Actual charge is determined by Runway.';document.getElementById('confirm').checked=false;}
document.getElementById('duration').addEventListener('change',estimate);document.getElementById('quality').addEventListener('change',estimate);estimate();
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms);});}
async function loadLibrary(){var box=document.getElementById('library'),code=document.getElementById('accessCode').value.trim(),btn=document.getElementById('libraryButton');if(!code){box.textContent='पहले अपना Private Studio Access Code भरें।';return;}btn.disabled=true;box.textContent='Cloud Library लोड हो रही है...';try{var r=await fetch('/video/library',{headers:{'X-Video-Studio-Code':code}}),d=await r.json();if(!r.ok)throw new Error(d.error||'Library नहीं खुली');box.innerHTML='';if(!d.items||!d.items.length){box.textContent='अभी Cloud Library में कोई वीडियो सेव नहीं है।';return;}d.items.forEach(function(item){var wrap=document.createElement('div');wrap.style.cssText='padding:12px;margin:9px 0;background:#202e49;border:1px solid #405174;border-radius:10px';var a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener';a.textContent='▶ '+item.name+' — वीडियो खोलें / डाउनलोड करें';wrap.appendChild(a);if(item.created_at){var p=document.createElement('p');p.textContent='सेव किया गया: '+new Date(item.created_at).toLocaleString();wrap.appendChild(p);}box.appendChild(wrap);});}catch(err){box.textContent='Cloud Library समस्या: '+err.message;}finally{btn.disabled=false;}}
async function poll(id){for(var i=0;i<90;i++){await wait(5000);var r=await fetch('/video/status/'+encodeURIComponent(id),{headers:{'X-Video-Studio-Code':document.getElementById('accessCode').value}});var d=await r.json();if(!r.ok)throw new Error(d.error||'Status check failed');var s=String(d.status||'PROCESSING').toUpperCase();result.textContent='Video status: '+s;if(s==='SUCCEEDED'){var url=d.storage_url||(d.output||[])[0];if(url){result.innerHTML='';var a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';a.textContent='▶ वीडियो खोलें / डाउनलोड करें';result.appendChild(a);var v=document.createElement('video');v.controls=true;v.src=url;result.appendChild(v);var p=document.createElement('p');p.textContent=d.storage_url?'✅ वीडियो आपकी Private Cloud Library में सुरक्षित सेव हो गया है। यह डाउनलोड लिंक 7 दिन तक काम करेगा।':(d.storage_error?'⚠️ वीडियो Runway पर तैयार है, लेकिन Cloud Library में सेव नहीं हो पाया: '+d.storage_error:'वीडियो तैयार है। Cloud Library की सेव स्थिति उपलब्ध नहीं हुई।');result.appendChild(p);}return;}if(s==='FAILED'||s==='CANCELLED')throw new Error(d.failure||'Generation '+s);}result.textContent='वीडियो अभी बन रहा है। Task ID: '+id+'. कुछ देर बाद status फिर जाँचें।';}
form.addEventListener('submit',async function(e){e.preventDefault();var prompt=document.getElementById('prompt').value.trim(),mode=document.getElementById('mode').value,file=document.getElementById('photo').files[0],high=document.getElementById('quality').value==='high',duration=Number(document.getElementById('duration').value),cost=Math.max(duration*(high?0.68:0.20),high?0.80:0.52);if(!prompt){alert('वीडियो का विवरण लिखें।');return;}if(mode==='image'&&!file){alert('Photo to Video के लिए फोटो चुनें।');return;}if(file&&(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>3.3*1024*1024)){alert('JPG, PNG या WEBP फोटो चुनें, अधिकतम 3.3 MB (Runway की सीमा के अनुसार)।');return;}if(!document.getElementById('confirm').checked){alert('पहले खर्च की पुष्टि वाला checkbox चुनें।');return;}if(!window.confirm('Runway का अनुमानित खर्च $'+cost.toFixed(2)+' है। जारी रखने पर Runway credits कटेंगे। क्या आप अनुमति देते हैं?'))return;var imageData='';if(file)imageData=await new Promise(function(resolve,reject){var fr=new FileReader();fr.onload=function(){resolve(fr.result);};fr.onerror=reject;fr.readAsDataURL(file);});var btn=document.getElementById('submit');btn.disabled=true;result.textContent='Runway पर task शुरू हो रहा है...';try{var r=await fetch('/video/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:prompt,mode:mode,quality:high?'high':'fast',duration:duration,ratio:document.getElementById('ratio').value,image_data:imageData,access_code:document.getElementById('accessCode').value,confirm_cost:true})});var d=await r.json();if(!r.ok)throw new Error(d.error||'Generation start failed');result.textContent='Task started: '+d.task_id;await poll(d.task_id);}catch(err){result.textContent='समस्या: '+err.message;}finally{btn.disabled=false;}});
</script></body></html>"""


@video_bp.route("/video-studio")
def video_studio():
    return render_template_string(VIDEO_HTML)


@video_bp.route("/video/create", methods=["POST"])
def runway_video_create():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = str((request.get_json(silent=True) or {}).get("access_code", ""))
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है। Railway Variables में RUNWAYML_API_SECRET जोड़ें।"}), 503

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
        return jsonify({"error": "वीडियो का विवरण 1 से 1,000 characters के बीच लिखें।"}), 400
    if data.get("confirm_cost") is not True:
        return jsonify({"error": "Generation से पहले खर्च की पुष्टि आवश्यक है।"}), 400

    quality = data.get("quality", "fast")
    if quality not in ("fast", "high"):
        return jsonify({"error": "Quality विकल्प मान्य नहीं है।"}), 400
    try:
        duration = int(data.get("duration", 5))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration सही नहीं है।"}), 400
    if duration not in (5, 8, 10):
        return jsonify({"error": "अभी 5, 8 या 10 सेकंड चुनें।"}), 400

    ratio_options = {
        "fast": {"16:9": "1280:720", "9:16": "720:1280", "1:1": "960:960"},
        "high": {"16:9": "1920:1080", "9:16": "1080:1920", "1:1": "1440:1440"}
    }
    ratio = ratio_options[quality].get(data.get("ratio", "16:9"))
    if not ratio:
        return jsonify({"error": "Aspect ratio मान्य नहीं है।"}), 400

    model = "seedance2_5" if quality == "high" else "seedance2_5_flash"
    mode = data.get("mode", "text")
    payload = {
        "model": model,
        "promptText": prompt.strip(),
        "duration": duration,
        "ratio": ratio,
        "outputFormat": "mp4",
        "audio": True
    }
    endpoint = "text_to_video"

    if mode == "image":
        image_data = data.get("image_data", "")
        if not isinstance(image_data, str) or len(image_data) > 5 * 1024 * 1024:
            return jsonify({"error": "फोटो data उपलब्ध नहीं है या Runway की 5 MB data URI सीमा से बड़ी है।"}), 400
        match = re.fullmatch(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)", image_data)
        if not match:
            return jsonify({"error": "सही JPG, PNG या WEBP फोटो चुनें।"}), 400
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except Exception:
            return jsonify({"error": "फोटो पढ़ी नहीं जा सकी।"}), 400
        mime = match.group(1)
        signatures = {
            "image/jpeg": raw.startswith(bytes([255, 216, 255])),
            "image/png": raw.startswith(bytes([137]) + b"PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        }
        if not signatures.get(mime, False):
            return jsonify({"error": "फोटो का वास्तविक file format सही नहीं है।"}), 400
        payload["promptImage"] = image_data
        endpoint = "image_to_video"
    elif mode != "text":
        return jsonify({"error": "Video mode मान्य नहीं है।"}), 400

    try:
        response = requests.post(
            "https://api.dev.runwayml.com/v1/" + endpoint,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=45
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            detail = detail or result.get("message") or "Runway ने request स्वीकार नहीं की।"
            return jsonify({"error": str(detail)[:500]}), 502
        task_id = result.get("id")
        if not task_id:
            return jsonify({"error": "Runway response में task ID नहीं मिला।"}), 502
        return jsonify({"task_id": task_id, "status": result.get("status", "PENDING"), "model": model}), 202
    except requests.Timeout:
        return jsonify({"error": "Runway request timeout हुआ।"}), 504
    except requests.RequestException:
        return jsonify({"error": "Runway API से कनेक्शन नहीं हो पाया।"}), 502
    except ValueError:
        return jsonify({"error": "Runway से मान्य JSON response नहीं मिला।"}), 502


def _save_video_to_supabase(source_url, task_id):
    """Save a completed Runway video in a private Supabase Storage bucket."""
    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return None, "Supabase storage variables are not configured."

    bucket = "mr-shah-videos"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    base = project_url + "/storage/v1"

    # Ensure a private bucket exists. The secret key is used only server-side.
    created = requests.post(
        base + "/bucket",
        headers=headers,
        json={"id": bucket, "name": bucket, "public": False},
        timeout=20
    )
    if created.status_code not in (200, 201, 409):
        # Some Storage versions report an existing bucket as HTTP 400.
        check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
        if check.status_code != 200:
            return None, "Could not create or verify the private Supabase bucket."

    # Download only the trusted HTTPS output URL returned by Runway.
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None, "Runway did not return a valid HTTPS video URL."

    with requests.get(source_url, stream=True, timeout=(20, 180)) as video_response:
        video_response.raise_for_status()
        length = int(video_response.headers.get("Content-Length") or 0)
        max_bytes = 200 * 1024 * 1024
        if length and length > max_bytes:
            return None, "Video exceeds the 200 MB Cloud Library upload limit."
        total = 0
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temp_file:
            for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    return None, "Video exceeds the 200 MB Cloud Library upload limit."
                temp_file.write(chunk)
            temp_file.flush()
            object_path = "generated/" + re.sub(r"[^A-Za-z0-9_-]", "", task_id) + ".mp4"
            upload_url = base + "/object/" + bucket + "/" + quote(object_path, safe="/")
            upload_headers = dict(headers)
            upload_headers["Content-Type"] = "video/mp4"
            upload_headers["x-upsert"] = "true"
            with open(temp_file.name, "rb") as video_file:
                uploaded = requests.post(
                    upload_url,
                    headers=upload_headers,
                    data=video_file,
                    timeout=(20, 240)
                )
            if not uploaded.ok:
                return None, "Supabase Storage upload failed: " + uploaded.text[:300]

    # Private bucket: return a time-limited signed URL, not a public URL.
    signed = requests.post(
        base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
        headers=headers,
        json={"expiresIn": 604800},
        timeout=20
    )
    if not signed.ok:
        return None, "Video was uploaded, but a signed download link could not be created."
    signed_path = (signed.json() or {}).get("signedURL")
    if not signed_path:
        return None, "Video was uploaded, but Supabase returned no signed URL."
    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path, None
    return project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path), None


@video_bp.route("/video/status/<task_id>", methods=["GET"])
def runway_video_status(task_id):
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "सुरक्षा के लिए Railway Variables में VIDEO_STUDIO_ACCESS_CODE सेट करना जरूरी है।"}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403
    api_key = os.environ.get("RUNWAYML_API_SECRET", "").strip()
    if not api_key:
        return jsonify({"error": "Cloud Video API अभी कनेक्ट नहीं है।"}), 503
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", task_id):
        return jsonify({"error": "Task ID मान्य नहीं है।"}), 400
    try:
        response = requests.get(
            "https://api.dev.runwayml.com/v1/tasks/" + task_id,
            headers={
                "Authorization": "Bearer " + api_key,
                "X-Runway-Version": "2024-11-06"
            },
            timeout=20
        )
        result = response.json()
        if not response.ok:
            detail = result.get("error", {}).get("message") if isinstance(result.get("error"), dict) else result.get("error")
            return jsonify({"error": detail or result.get("message") or "Task status नहीं मिल पाया।"}), response.status_code
        output = result.get("output", []) or []
        storage_url = None
        storage_error = None
        status = str(result.get("status", "PROCESSING")).upper()
        if status == "SUCCEEDED" and output:
            try:
                storage_url, storage_error = _save_video_to_supabase(output[0], task_id)
            except requests.RequestException:
                storage_error = "Could not connect to Supabase Storage or download the video."
            except (ValueError, OSError):
                storage_error = "Could not process the completed video for Cloud Storage."
        return jsonify({
            "status": status,
            "output": output,
            "storage_url": storage_url,
            "storage_error": storage_error,
            "failure": result.get("failure") or result.get("failureCode")
        })
    except requests.RequestException:
        return jsonify({"error": "Runway status check में network समस्या आई।"}), 502
    except ValueError:
        return jsonify({"error": "Runway status response पढ़ा नहीं जा सका।"}), 502


@video_bp.route("/video/library", methods=["GET"])
def runway_video_library():
    studio_code = os.environ.get("VIDEO_STUDIO_ACCESS_CODE", "").strip()
    supplied_code = request.headers.get("X-Video-Studio-Code", "")
    if not studio_code:
        return jsonify({"error": "Studio access code is not configured."}), 503
    if not hmac.compare_digest(supplied_code, studio_code):
        return jsonify({"error": "Access code गलत है।"}), 403

    project_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not project_url or not secret_key:
        return jsonify({"error": "Supabase Cloud Library अभी configure नहीं है।"}), 503

    bucket = "mr-shah-videos"
    base = project_url + "/storage/v1"
    headers = {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
        "Content-Type": "application/json"
    }
    try:
        created = requests.post(
            base + "/bucket",
            headers=headers,
            json={"id": bucket, "name": bucket, "public": False},
            timeout=20
        )
        if created.status_code not in (200, 201, 409):
            check = requests.get(base + "/bucket/" + bucket, headers=headers, timeout=15)
            if check.status_code != 200:
                return jsonify({"error": "Private Supabase bucket बन या verify नहीं हो सका।"}), 502

        listed = requests.post(
            base + "/object/list/" + bucket,
            headers=headers,
            json={
                "prefix": "generated/",
                "limit": 100,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"}
            },
            timeout=25
        )
        if not listed.ok:
            return jsonify({"error": "Supabase Library list नहीं हो सकी।"}), 502

        items = []
        for entry in listed.json() or []:
            name = entry.get("name", "")
            if not isinstance(name, str) or not name.lower().endswith(".mp4"):
                continue
            object_path = "generated/" + name
            signed = requests.post(
                base + "/object/sign/" + bucket + "/" + quote(object_path, safe="/"),
                headers=headers,
                json={"expiresIn": 604800},
                timeout=15
            )
            if not signed.ok:
                continue
            signed_path = (signed.json() or {}).get("signedURL")
            if not signed_path:
                continue
            url = signed_path if signed_path.startswith(("http://", "https://")) else (
                project_url + "/storage/v1" + (signed_path if signed_path.startswith("/") else "/" + signed_path)
            )
            items.append({
                "name": name,
                "created_at": entry.get("created_at") or entry.get("updated_at"),
                "url": url
            })
        return jsonify({"items": items})
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Cloud Library से संपर्क या response पढ़ने में समस्या आई।"}), 502


def register_video_routes(app):
    app.register_blueprint(video_bp)
