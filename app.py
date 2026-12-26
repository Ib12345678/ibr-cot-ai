import json
import os
import secrets
import uuid
import urllib.error
import urllib.request
from pathlib import Path

from flask import Flask, jsonify, request
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", "/tmp/ibr-cot-ai-uploads"))


def allowed_origins():
    return {
        origin.strip().rstrip("/")
        for origin in os.environ.get("ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    }


def has_valid_api_token():
    app_token = os.environ.get("APP_API_TOKEN")
    supplied_token = request.headers.get("Authorization", "")
    return bool(app_token) and secrets.compare_digest(
        supplied_token, f"Bearer {app_token}"
    )


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin", "").rstrip("/")
    origins = allowed_origins()
    if origin and (origin in origins or "*" in origins):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.get("/health")
def health():
    return jsonify({"status": "ok", "app": "IBR COT AI"})


@app.post("/upload")
def upload():
    if not os.environ.get("APP_API_TOKEN"):
        return jsonify({"error": "رفع الملفات غير مُعدّ على الخادم."}), 503
    if not has_valid_api_token():
        return jsonify({"error": "يلزم رمز وصول صالح لرفع الملفات."}), 401
    video = request.files.get("video")
    if not video or not video.filename:
        return jsonify({"error": "لم يتم اختيار فيديو"}), 400
    if not video.mimetype.startswith("video/"):
        return jsonify({"error": "الملف المحدد ليس فيديو"}), 400

    safe_name = secure_filename(video.filename)
    if not safe_name:
        safe_name = "video"
    saved_name = f"{uuid.uuid4().hex}-{safe_name}"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    video.save(UPLOAD_DIR / saved_name)
    return jsonify(
        {
            "message": "تم رفع الفيديو بنجاح",
            "filename": saved_name,
            "next_step": "استخدم واجهة المتصفح لتحرير الفيديو محليًا.",
        }
    )


@app.route("/api/scenes", methods=["POST", "OPTIONS"])
def scenes():
    if request.method == "OPTIONS":
        return "", 204
    if request.content_length and request.content_length > 256 * 1024:
        return jsonify({"error": "حجم الطلب أكبر من الحد المسموح."}), 413

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return jsonify({"error": "الذكاء الاصطناعي غير مُعدّ على الخادم. أضف OPENAI_API_KEY."}), 503
    if not has_valid_api_token():
        return jsonify({"error": "يلزم رمز وصول صالح لاستخدام خدمة الذكاء الاصطناعي."}), 401

    body = request.get_json(silent=True) or {}
    transcript = body.get("transcript", "")
    if not isinstance(transcript, str) or not transcript.strip():
        return jsonify({"error": "أدخل النص المراد تقسيمه إلى مشاهد."}), 400
    if len(transcript) > 20_000:
        return jsonify({"error": "النص طويل جدًا؛ الحد الأقصى 20,000 حرف."}), 413

    prompt = (
        "قسّم النص التالي إلى مشاهد فيديو تعليمية متسلسلة. أعد JSON فقط بالشكل "
        '{"scenes":[{"title":"عنوان قصير","text":"نص المشهد"}]}. '
        "حافظ على لغة النص ولا تضف معلومات غير موجودة.\n\n"
        + transcript
    )
    payload = json.dumps(
        {
            "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            "messages": [
                {"role": "system", "content": "أنت محرر فيديو تعليمي. أخرج JSON صالحًا فقط."},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.3,
        }
    ).encode()
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            result = json.load(response)
        content = result["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        result_scenes = parsed.get("scenes")
        if not isinstance(result_scenes, list) or not result_scenes:
            raise ValueError("The model returned no scenes")
        scenes_list = [
            {
                "title": str(item.get("title", "")).strip()[:160],
                "text": str(item.get("text", "")).strip()[:2000],
            }
            for item in result_scenes[:50]
            if isinstance(item, dict) and item.get("text")
        ]
        if not scenes_list:
            raise ValueError("The model returned no usable scenes")
        return jsonify({"scenes": scenes_list})
    except urllib.error.HTTPError as error:
        detail = error.read(1000).decode("utf-8", errors="replace")
        app.logger.error("AI provider returned HTTP %s: %s", error.code, detail)
        return jsonify({"error": "تعذّر على خدمة الذكاء الاصطناعي معالجة الطلب. تحقق من إعدادات الخدمة."}), 502
    except (urllib.error.URLError, TimeoutError):
        app.logger.exception("AI provider request failed")
        return jsonify({"error": "تعذّر الاتصال بخدمة الذكاء الاصطناعي. حاول مرة أخرى."}), 502
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        app.logger.exception("AI provider returned an invalid response")
        return jsonify({"error": "أعادت خدمة الذكاء الاصطناعي استجابة غير صالحة."}), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
