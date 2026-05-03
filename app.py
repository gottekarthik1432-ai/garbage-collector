import os
import uuid
import bcrypt
from datetime import datetime
from flask import (
    Flask,
    request,
    jsonify,
    render_template,
)
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from database import get_db, init_db, seed_admin, seed_complaints
from auth import generate_token, admin_required

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "swachhsetu-secret")
CORS(app, supports_credentials=True)

UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "static/uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
app.config["MAX_CONTENT_LENGTH"] = int(
    os.getenv("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)
)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def generate_report_id():
    timestamp = int(datetime.now().timestamp() * 1000)
    short_uuid = str(uuid.uuid4()).replace("-", "")[:6].upper()
    return f"RPT-{timestamp}-{short_uuid}"


# ── Page Routes ───────────────────────────────────────────────────────────────

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/report")
def report():
    return render_template("report.html")


@app.route("/track")
def track():
    return render_template("track.html")


@app.route("/login")
def login_page():
    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


# ── Auth API ──────────────────────────────────────────────────────────────────

@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json()
    if not data:
        return jsonify({"error": "Invalid request body."}), 400
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400
    conn = get_db()
    admin = conn.execute(
        "SELECT * FROM admins WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    if not admin:
        return jsonify({"error": "Invalid credentials."}), 401
    is_valid = bcrypt.checkpw(
        password.encode("utf-8"), admin["password"].encode("utf-8")
    )
    if not is_valid:
        return jsonify({"error": "Invalid credentials."}), 401
    token = generate_token(admin["id"], admin["username"], admin["role"])
    response = jsonify({
        "success": True,
        "token": token,
        "user": {
            "id": admin["id"],
            "username": admin["username"],
            "role": admin["role"],
        },
    })
    response.set_cookie(
        "admin_token", token,
        httponly=True, samesite="Lax",
        max_age=60 * 60 * 8, secure=False,
    )
    return response


@app.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    response = jsonify({"success": True})
    response.delete_cookie("admin_token")
    return response


# ── Complaints API ────────────────────────────────────────────────────────────

@app.route("/api/complaints", methods=["GET"])
def get_complaints():
    search = request.args.get("search", "").strip()
    status_filter = request.args.get("status", "").strip()
    conn = get_db()
    query = "SELECT * FROM complaints WHERE 1=1"
    params = []
    if search:
        query += " AND (location LIKE ? OR description LIKE ? OR report_id LIKE ?)"
        term = f"%{search}%"
        params.extend([term, term, term])
    if status_filter in ["Pending", "In-Progress", "Resolved"]:
        query += " AND status = ?"
        params.append(status_filter)
    query += " ORDER BY created_at DESC"
    complaints = conn.execute(query, params).fetchall()
    stats = conn.execute("""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN status='Pending' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN status='In-Progress' THEN 1 ELSE 0 END) as in_progress,
            SUM(CASE WHEN status='Resolved' THEN 1 ELSE 0 END) as resolved
        FROM complaints
    """).fetchone()
    conn.close()
    return jsonify({
        "complaints": [dict(c) for c in complaints],
        "stats": dict(stats),
    })


@app.route("/api/complaints", methods=["POST"])
def create_complaint():
    location = request.form.get("location", "").strip()
    description = request.form.get("description", "").strip()
    photo_url = None
    if not location or not description:
        return jsonify({"error": "Location and description are required."}), 400
    if len(description) < 10:
        return jsonify({"error": "Description must be at least 10 characters."}), 400
    if "photo" in request.files:
        file = request.files["photo"]
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(f"{uuid.uuid4().hex}_{file.filename}")
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)
            photo_url = f"/static/uploads/{filename}"
    report_id = generate_report_id()
    conn = get_db()
    conn.execute(
        """INSERT INTO complaints
        (report_id, location, description, photo_url, status)
        VALUES (?, ?, ?, ?, 'Pending')""",
        (report_id, location, description, photo_url),
    )
    conn.commit()
    complaint = conn.execute(
        "SELECT * FROM complaints WHERE report_id = ?", (report_id,)
    ).fetchone()
    conn.close()
    return jsonify({"success": True, "complaint": dict(complaint)}), 201


@app.route("/api/complaints/<int:complaint_id>", methods=["PATCH"])
@admin_required
def update_complaint(complaint_id):
    data = request.get_json()
    new_status = data.get("status", "").strip()
    if new_status not in ["Pending", "In-Progress", "Resolved"]:
        return jsonify({"error": "Invalid status value."}), 400
    conn = get_db()
    existing = conn.execute(
        "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
    ).fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "Complaint not found."}), 404
    conn.execute(
        """UPDATE complaints
        SET status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?""",
        (new_status, complaint_id),
    )
    conn.commit()
    updated = conn.execute(
        "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
    ).fetchone()
    conn.close()
    return jsonify({"success": True, "complaint": dict(updated)})


@app.route("/api/stats", methods=["GET"])
@admin_required
def get_stats():
    conn = get_db()
    stats = conn.execute("""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN status='Pending' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN status='In-Progress' THEN 1 ELSE 0 END) as in_progress,
            SUM(CASE WHEN status='Resolved' THEN 1 ELSE 0 END) as resolved
        FROM complaints
    """).fetchone()
    conn.close()
    return jsonify(dict(stats))


if __name__ == "__main__":
    print("Starting SwachhSetu Flask Server...")
    init_db()
    seed_admin()
    seed_complaints()

    import os
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
