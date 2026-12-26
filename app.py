import os
from flask import Flask, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024
UPLOAD_DIR = os.path.join(os.getcwd(), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.get("/")
def home():
    return send_from_directory(".", "index.html")

@app.get("/health")
def health():
    return jsonify({"status": "ok", "app": "IBR COT AI"})

@app.post("/upload")
def upload():
    video = request.files.get("video")
    if not video or not video.filename:
        return jsonify({"error": "لم يتم اختيار فيديو"}), 400
    filename = secure_filename(video.filename)
    video.save(os.path.join(UPLOAD_DIR, filename))
    return jsonify({
        "message": "تم رفع الفيديو بنجاح",
        "next_step": "تحليل الكلام والمونتاج التلقائي بالذكاء الاصطناعي غير مفعّلين في هذه النسخة."
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
