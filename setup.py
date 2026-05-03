# setup.py - Run this ONCE to create entire project structure
import os

files = {}

# ─── requirements.txt ────────────────────────────────────────────────────────
files["requirements.txt"] = """flask==3.1.0
flask-cors==5.0.0
python-dotenv==1.0.1
bcrypt==4.2.1
pyjwt==2.10.1
pillow==11.1.0
"""

# ─── .env ────────────────────────────────────────────────────────────────────
files[".env"] = """SECRET_KEY=swachhsetu-flask-secret-2024
JWT_SECRET=swachhsetu-jwt-secret-garbage-collector
DATABASE_PATH=swachhsetu.db
UPLOAD_FOLDER=static/uploads
MAX_CONTENT_LENGTH=5242880
"""

# ─── database.py ─────────────────────────────────────────────────────────────
files["database.py"] = '''import sqlite3
import os
import bcrypt
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DATABASE_PATH", "swachhsetu.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT \'admin\',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id TEXT UNIQUE NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            photo_url TEXT,
            status TEXT NOT NULL DEFAULT \'Pending\'
                CHECK(status IN (\'Pending\', \'In-Progress\', \'Resolved\')),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    print("Database tables created.")


def seed_admin():
    conn = get_db()
    cursor = conn.cursor()
    existing = cursor.execute(
        "SELECT id FROM admins WHERE username = ?", ("admin_vce",)
    ).fetchone()
    if not existing:
        hashed = bcrypt.hashpw(
            "Admin@123".encode("utf-8"), bcrypt.gensalt(12)
        )
        cursor.execute(
            "INSERT INTO admins (username, password, role) VALUES (?, ?, ?)",
            ("admin_vce", hashed.decode("utf-8"), "super_admin"),
        )
        conn.commit()
        print("Admin seeded: username=admin_vce | password=Admin@123")
    else:
        print("Admin already exists.")
    conn.close()


def seed_complaints():
    conn = get_db()
    cursor = conn.cursor()
    samples = [
        (
            "RPT-DEMO-001",
            "MG Road, Near City Mall, Bengaluru",
            "Large pile of garbage accumulated near the bus stop. Foul smell affecting commuters.",
            None,
            "Pending",
        ),
        (
            "RPT-DEMO-002",
            "Koramangala 5th Block, Bengaluru",
            "Overflowing dustbin on the main road. Waste spilling onto footpath.",
            None,
            "In-Progress",
        ),
        (
            "RPT-DEMO-003",
            "Indiranagar 100 Feet Road, Bengaluru",
            "Illegal dumping of construction debris on public land.",
            None,
            "Resolved",
        ),
    ]
    for sample in samples:
        cursor.execute(
            """INSERT OR IGNORE INTO complaints
            (report_id, location, description, photo_url, status)
            VALUES (?, ?, ?, ?, ?)""",
            sample,
        )
    conn.commit()
    conn.close()
    print("Sample complaints seeded.")
'''

# ─── auth.py ─────────────────────────────────────────────────────────────────
files["auth.py"] = '''import jwt
import os
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import request, jsonify
from dotenv import load_dotenv

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET", "swachhsetu-jwt-secret")
JWT_EXPIRY_HOURS = 8


def generate_token(user_id, username, role):
    payload = {
        "id": user_id,
        "username": username,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def verify_token(token):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
        if not token:
            token = request.cookies.get("admin_token")
        if not token:
            return jsonify({"error": "Unauthorized. Please log in."}), 401
        payload = verify_token(token)
        if not payload:
            return jsonify({"error": "Session expired. Please log in again."}), 401
        request.admin = payload
        return f(*args, **kwargs)
    return decorated
'''

# ─── app.py ──────────────────────────────────────────────────────────────────
files["app.py"] = '''import os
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
            SUM(CASE WHEN status=\'Pending\' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN status=\'In-Progress\' THEN 1 ELSE 0 END) as in_progress,
            SUM(CASE WHEN status=\'Resolved\' THEN 1 ELSE 0 END) as resolved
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
        VALUES (?, ?, ?, ?, \'Pending\')""",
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
            SUM(CASE WHEN status=\'Pending\' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN status=\'In-Progress\' THEN 1 ELSE 0 END) as in_progress,
            SUM(CASE WHEN status=\'Resolved\' THEN 1 ELSE 0 END) as resolved
        FROM complaints
    """).fetchone()
    conn.close()
    return jsonify(dict(stats))


if __name__ == "__main__":
    print("Starting SwachhSetu Flask Server...")
    init_db()
    seed_admin()
    seed_complaints()
    app.run(debug=True, host="0.0.0.0", port=5000)
'''

# ─── static/css/style.css ────────────────────────────────────────────────────
files["static/css/style.css"] = """@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');

* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Inter', system-ui, sans-serif; }

@keyframes gradientShift {
  0%   { background-position: 0% 50%; }
  50%  { background-position: 100% 50%; }
  100% { background-position: 0% 50%; }
}
@keyframes floatAnim {
  0%, 100% { transform: translateY(0px); }
  50%       { transform: translateY(-12px); }
}
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(20px); }
  to   { opacity: 1; transform: translateY(0); }
}
@keyframes spin {
  to { transform: rotate(360deg); }
}
@keyframes pulse {
  0%, 100% { opacity: 1; }
  50%       { opacity: 0.4; }
}

.float-anim  { animation: floatAnim 2s ease-in-out infinite; }
.fade-in     { animation: fadeInUp 0.6s ease-out; }
.animate-spin { animation: spin 1s linear infinite; }
.animate-pulse { animation: pulse 2s ease-in-out infinite; }

.glass-card {
  background: rgba(255,255,255,0.05);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255,255,255,0.1);
  border-radius: 1rem;
}

.input-field {
  background: rgba(255,255,255,0.05);
  border: 1px solid rgba(255,255,255,0.1);
  border-radius: 0.75rem;
  padding: 0.75rem 1rem;
  color: white;
  width: 100%;
  outline: none;
  transition: all 0.2s;
  font-family: 'Inter', sans-serif;
  font-size: 0.875rem;
}
.input-field::placeholder { color: #64748b; }
.input-field:focus {
  border-color: rgba(16,185,129,0.5);
  background: rgba(255,255,255,0.08);
  box-shadow: 0 0 0 3px rgba(16,185,129,0.1);
}
select.input-field option { background: #1e293b; color: white; }

.gradient-text {
  background: linear-gradient(135deg,#10b981,#34d399,#6ee7b7);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.badge-pending {
  display: inline-flex; align-items: center; gap: 0.375rem;
  padding: 0.25rem 0.75rem; border-radius: 9999px;
  font-size: 0.75rem; font-weight: 600;
  background: rgba(245,158,11,0.15); color: #fbbf24;
  border: 1px solid rgba(245,158,11,0.2);
}
.badge-in-progress {
  display: inline-flex; align-items: center; gap: 0.375rem;
  padding: 0.25rem 0.75rem; border-radius: 9999px;
  font-size: 0.75rem; font-weight: 600;
  background: rgba(59,130,246,0.15); color: #60a5fa;
  border: 1px solid rgba(59,130,246,0.2);
}
.badge-resolved {
  display: inline-flex; align-items: center; gap: 0.375rem;
  padding: 0.25rem 0.75rem; border-radius: 9999px;
  font-size: 0.75rem; font-weight: 600;
  background: rgba(16,185,129,0.15); color: #34d399;
  border: 1px solid rgba(16,185,129,0.2);
}

.complaint-card {
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.06);
  border-radius: 1rem; padding: 1.25rem;
  transition: all 0.2s;
}
.complaint-card:hover {
  border-color: rgba(16,185,129,0.2);
  background: rgba(255,255,255,0.07);
}
.action-card:hover { box-shadow: 0 20px 40px rgba(0,0,0,0.3); }

::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #0f172a; }
::-webkit-scrollbar-thumb { background: #10b981; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #059669; }

.btn-action {
  display: inline-flex; align-items: center; gap: 0.375rem;
  font-size: 0.75rem; font-weight: 600;
  padding: 0.375rem 0.75rem; border-radius: 0.5rem;
  transition: all 0.2s; cursor: pointer; border: 1px solid transparent;
}
.btn-inprogress {
  background: rgba(59,130,246,0.2); color: #93c5fd;
  border-color: rgba(59,130,246,0.2);
}
.btn-inprogress:hover { background: rgba(59,130,246,0.35); }
.btn-resolved {
  background: rgba(16,185,129,0.2); color: #6ee7b7;
  border-color: rgba(16,185,129,0.2);
}
.btn-resolved:hover { background: rgba(16,185,129,0.35); }
.btn-view {
  background: rgba(255,255,255,0.06); color: #94a3b8;
  border-color: rgba(255,255,255,0.08);
}
.btn-view:hover { background: rgba(255,255,255,0.12); color: white; }
"""

# ─── static/js/report.js ─────────────────────────────────────────────────────
files["static/js/report.js"] = """// report.js

document.getElementById('description').addEventListener('input', function () {
  const el = document.getElementById('charCount');
  el.textContent = this.value.length + ' chars';
  el.style.color = this.value.length >= 10 ? '#10b981' : '#64748b';
});

const dropZone = document.getElementById('dropZone');

dropZone.addEventListener('dragover', (e) => {
  e.preventDefault();
  dropZone.style.borderColor = '#10b981';
  dropZone.style.background = 'rgba(16,185,129,0.1)';
});
dropZone.addEventListener('dragleave', () => {
  dropZone.style.borderColor = '';
  dropZone.style.background = '';
});
dropZone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropZone.style.borderColor = '';
  dropZone.style.background = '';
  const file = e.dataTransfer.files[0];
  if (file && file.type.startsWith('image/')) {
    setImagePreview(file);
    const dt = new DataTransfer();
    dt.items.add(file);
    document.getElementById('photoInput').files = dt.files;
  }
});

function handleImageSelect(input) {
  const file = input.files[0];
  if (!file) return;
  if (file.size > 5 * 1024 * 1024) { showError('Image must be under 5MB.'); return; }
  setImagePreview(file);
}

function setImagePreview(file) {
  const reader = new FileReader();
  reader.onloadend = () => {
    document.getElementById('previewImg').src = reader.result;
    document.getElementById('dropZone').classList.add('hidden');
    document.getElementById('imagePreview').classList.remove('hidden');
  };
  reader.readAsDataURL(file);
}

function removeImage() {
  document.getElementById('photoInput').value = '';
  document.getElementById('previewImg').src = '';
  document.getElementById('imagePreview').classList.add('hidden');
  document.getElementById('dropZone').classList.remove('hidden');
}

function showError(msg) {
  const el = document.getElementById('errorAlert');
  document.getElementById('errorMsg').textContent = msg;
  el.classList.remove('hidden');
  el.style.display = 'flex';
}

function hideError() {
  document.getElementById('errorAlert').classList.add('hidden');
}

function closeModal() {
  document.getElementById('successModal').classList.add('hidden');
  document.getElementById('reportForm').reset();
  document.getElementById('charCount').textContent = '0 chars';
  removeImage();
  hideError();
}

document.getElementById('reportForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  hideError();
  const location = document.getElementById('location').value.trim();
  const description = document.getElementById('description').value.trim();
  if (!location) { showError('Please enter the location.'); return; }
  if (description.length < 10) { showError('Description must be at least 10 characters.'); return; }

  const btnText = document.getElementById('btnText');
  const btnSpinner = document.getElementById('btnSpinner');
  const submitBtn = document.getElementById('submitBtn');
  btnText.textContent = 'Submitting...';
  btnSpinner.classList.remove('hidden');
  submitBtn.disabled = true;

  try {
    const formData = new FormData(document.getElementById('reportForm'));
    const res = await fetch('/api/complaints', { method: 'POST', body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Submission failed.');
    document.getElementById('reportIdDisplay').textContent = data.complaint.report_id;
    document.getElementById('successModal').classList.remove('hidden');
  } catch (err) {
    showError(err.message);
  } finally {
    btnText.textContent = 'Submit Garbage Report';
    btnSpinner.classList.add('hidden');
    submitBtn.disabled = false;
  }
});
"""

# ─── static/js/track.js ──────────────────────────────────────────────────────
files["static/js/track.js"] = """// track.js

const STATUS_CONFIG = {
  'Pending':     { cls: 'badge-pending',     dot: '🟡', label: 'Pending' },
  'In-Progress': { cls: 'badge-in-progress', dot: '🔵', label: 'In Progress' },
  'Resolved':    { cls: 'badge-resolved',    dot: '🟢', label: 'Resolved' },
};

function updateTimeline(status) {
  const statusMap = { 'Pending': 0, 'In-Progress': 1, 'Resolved': 2 };
  const currentIdx = statusMap[status] ?? 0;
  const steps = ['pending', 'inprogress', 'resolved'];

  steps.forEach((step, i) => {
    const el = document.getElementById('step-' + step);
    const circle = el.querySelector('.step-circle');
    const label  = el.querySelector('.step-label');

    if (i <= currentIdx) {
      circle.style.background   = i === currentIdx ? '#10b981' : 'rgba(16,185,129,0.3)';
      circle.style.borderColor  = '#10b981';
      circle.innerHTML          = '✓';
      circle.style.color        = 'white';
      label.style.color         = i === currentIdx ? '#34d399' : '#cbd5e1';
    } else {
      circle.style.background   = 'rgba(255,255,255,0.05)';
      circle.style.borderColor  = 'rgba(255,255,255,0.1)';
      circle.innerHTML          = i + 1;
      circle.style.color        = '#475569';
      label.style.color         = '#475569';
    }

    if (i < 2) {
      const line = document.getElementById('line-' + (i + 1));
      line.style.background = i < currentIdx
        ? 'rgba(16,185,129,0.5)' : 'rgba(255,255,255,0.05)';
    }
  });
}

async function searchComplaint() {
  const reportId  = document.getElementById('reportIdInput').value.trim();
  const errorEl   = document.getElementById('searchError');
  const resultSec = document.getElementById('resultSection');
  const emptySt   = document.getElementById('emptyState');

  errorEl.classList.add('hidden');
  resultSec.classList.add('hidden');
  emptySt.classList.add('hidden');

  if (!reportId) {
    errorEl.textContent = 'Please enter a Report ID.';
    errorEl.classList.remove('hidden');
    errorEl.style.display = 'flex';
    return;
  }

  try {
    const res  = await fetch('/api/complaints?search=' + encodeURIComponent(reportId));
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Search failed.');

    const found = (data.complaints || []).find(
      c => c.report_id.toLowerCase() === reportId.toLowerCase()
    );

    if (!found) { emptySt.classList.remove('hidden'); return; }

    const cfg = STATUS_CONFIG[found.status] || STATUS_CONFIG['Pending'];
    document.getElementById('resultReportId').textContent  = found.report_id;
    document.getElementById('resultStatus').innerHTML       =
      '<span class="' + cfg.cls + '">' + cfg.dot + ' ' + cfg.label + '</span>';
    document.getElementById('resultLocation').textContent    = found.location;
    document.getElementById('resultDescription').textContent = found.description;
    document.getElementById('resultDate').textContent        =
      new Date(found.created_at).toLocaleString('en-IN', {
        weekday:'long', year:'numeric', month:'long', day:'numeric',
        hour:'2-digit', minute:'2-digit'
      });

    if (found.photo_url) {
      document.getElementById('resultPhoto').src = found.photo_url;
      document.getElementById('resultPhotoContainer').classList.remove('hidden');
    } else {
      document.getElementById('resultPhotoContainer').classList.add('hidden');
    }

    updateTimeline(found.status);
    resultSec.classList.remove('hidden');

  } catch (err) {
    errorEl.textContent = err.message;
    errorEl.classList.remove('hidden');
    errorEl.style.display = 'flex';
  }
}

document.getElementById('reportIdInput').addEventListener('keydown', (e) => {
  if (e.key === 'Enter') searchComplaint();
});
"""

# ─── static/js/login.js ──────────────────────────────────────────────────────
files["static/js/login.js"] = """// login.js

function togglePwd() {
  const input = document.getElementById('password');
  input.type  = input.type === 'password' ? 'text' : 'password';
}

document.getElementById('loginForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const username   = document.getElementById('username').value.trim();
  const password   = document.getElementById('password').value.trim();
  const errorAlert = document.getElementById('errorAlert');
  const errorMsg   = document.getElementById('errorMsg');

  errorAlert.classList.add('hidden');

  if (!username || !password) {
    errorMsg.textContent = 'Please enter both username and password.';
    errorAlert.classList.remove('hidden');
    return;
  }

  const btnText    = document.getElementById('btnText');
  const btnSpinner = document.getElementById('btnSpinner');
  const loginBtn   = document.getElementById('loginBtn');
  btnText.textContent = 'Authenticating...';
  btnSpinner.classList.remove('hidden');
  loginBtn.disabled = true;

  try {
    const res  = await fetch('/api/admin/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
      credentials: 'include',
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Login failed.');

    localStorage.setItem('admin_token', data.token);
    localStorage.setItem('admin_user',  JSON.stringify(data.user));
    window.location.href = '/dashboard';

  } catch (err) {
    errorMsg.textContent = err.message;
    errorAlert.classList.remove('hidden');
  } finally {
    btnText.textContent = 'Sign In to Dashboard';
    btnSpinner.classList.add('hidden');
    loginBtn.disabled = false;
  }
});
"""

# ─── static/js/dashboard.js ──────────────────────────────────────────────────
files["static/js/dashboard.js"] = """// dashboard.js

const STATUS_CONFIG = {
  'Pending': {
    badge:      '<span class="badge-pending">🟡 Pending</span>',
    nextStatus: 'In-Progress',
    nextLabel:  'Mark In-Progress',
    btnCls:     'btn-action btn-inprogress',
  },
  'In-Progress': {
    badge:      '<span class="badge-in-progress">🔵 In Progress</span>',
    nextStatus: 'Resolved',
    nextLabel:  'Mark Resolved',
    btnCls:     'btn-action btn-resolved',
  },
  'Resolved': {
    badge:      '<span class="badge-resolved">🟢 Resolved</span>',
    nextStatus: null,
    nextLabel:  null,
    btnCls:     null,
  },
};

let allComplaints = [];
let searchTimeout = null;

function getToken() {
  return localStorage.getItem('admin_token') || '';
}

window.addEventListener('load', () => {
  if (!getToken()) { window.location.href = '/login'; return; }
  loadComplaints();
  setInterval(() => loadComplaints(true), 30000);
});

async function loadComplaints(silent = false) {
  const search = document.getElementById('searchInput').value.trim();
  const status = document.getElementById('statusFilter').value;
  if (!silent) showLoadingState();

  try {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (status) params.set('status', status);

    const res = await fetch('/api/complaints?' + params.toString(), {
      headers: { 'Authorization': 'Bearer ' + getToken() },
      credentials: 'include',
    });

    if (res.status === 401) {
      localStorage.removeItem('admin_token');
      window.location.href = '/login';
      return;
    }
    if (!res.ok) throw new Error('Failed to fetch complaints.');

    const data = await res.json();
    allComplaints = data.complaints || [];
    renderComplaints(allComplaints);
    updateStats(data.stats);
    updatePendingBadge(data.stats?.pending || 0);
    document.getElementById('lastRefreshText').textContent =
      'Updated ' + new Date().toLocaleTimeString('en-IN');

  } catch (err) {
    showBannerError(err.message);
  }
}

function updateStats(stats) {
  if (!stats) return;
  document.getElementById('statTotal').textContent      = stats.total      ?? 0;
  document.getElementById('statPending').textContent    = stats.pending    ?? 0;
  document.getElementById('statInProgress').textContent = stats.in_progress ?? 0;
  document.getElementById('statResolved').textContent   = stats.resolved   ?? 0;

  if (stats.total > 0) {
    document.getElementById('progressSection').style.display = 'block';
    const rPct = Math.round((stats.resolved    / stats.total) * 100);
    const iPct = Math.round(((stats.in_progress || 0) / stats.total) * 100);
    const pPct = 100 - rPct - iPct;
    document.getElementById('barResolved').style.width   = rPct + '%';
    document.getElementById('barInProgress').style.width = iPct + '%';
    document.getElementById('barPending').style.width    = pPct + '%';
    document.getElementById('progressPct').textContent   = rPct + '%';
    document.getElementById('legendResolved').textContent   = stats.resolved   ?? 0;
    document.getElementById('legendInProgress').textContent = stats.in_progress ?? 0;
    document.getElementById('legendPending').textContent    = stats.pending    ?? 0;
  }
}

function updatePendingBadge(count) {
  const badge = document.getElementById('pendingBadge');
  if (count > 0) {
    badge.style.display = 'flex';
    document.getElementById('pendingBadgeText').textContent =
      count + ' pending ' + (count === 1 ? 'action' : 'actions');
  } else {
    badge.style.display = 'none';
  }
}

function renderComplaints(list) {
  const container = document.getElementById('complaintsList');
  document.getElementById('complaintCount').textContent =
    '(' + list.length + ' ' + (list.length === 1 ? 'result' : 'results') + ')';

  if (list.length === 0) {
    container.innerHTML = `
      <div class="glass-card p-16 rounded-2xl text-center">
        <div style="font-size:4rem;margin-bottom:1rem">🌿</div>
        <h3 style="font-size:1.25rem;font-weight:600;color:white;margin-bottom:0.5rem">No complaints found</h3>
        <p style="color:#94a3b8;font-size:0.875rem">Try adjusting your search filters.</p>
      </div>`;
    return;
  }

  container.innerHTML = list.map(c => {
    const cfg  = STATUS_CONFIG[c.status] || STATUS_CONFIG['Pending'];
    const date = new Date(c.created_at).toLocaleDateString('en-IN', {
      day:'numeric', month:'short', year:'numeric',
      hour:'2-digit', minute:'2-digit'
    });
    const actionBtn = cfg.nextStatus
      ? `<button class="${cfg.btnCls}" id="btn-${c.id}"
           onclick="updateStatus(${c.id},'${cfg.nextStatus}')">
           ${cfg.nextLabel}
         </button>`
      : '';
    return `
      <div class="complaint-card" style="margin-bottom:0.75rem">
        <div style="display:flex;align-items:flex-start;gap:1rem">
          <div style="flex-shrink:0">
            <p style="font-size:0.7rem;font-family:monospace;color:#34d399;font-weight:700;margin-bottom:0.5rem">${c.report_id}</p>
            ${cfg.badge}
          </div>
          <div style="flex:1;min-width:0">
            <p style="font-size:0.875rem;color:#e2e8f0;font-weight:500;margin-bottom:0.25rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
              📍 ${c.location}
            </p>
            <p style="font-size:0.875rem;color:#94a3b8;line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden">
              ${c.description}
            </p>
            <p style="font-size:0.7rem;color:#64748b;margin-top:0.5rem">
              📅 ${date}${c.photo_url ? ' · 📸 Photo' : ''}
            </p>
          </div>
          <div style="display:flex;flex-direction:column;gap:0.5rem;flex-shrink:0">
            <button class="btn-action btn-view" onclick="openModal(${c.id})">👁️ View</button>
            ${actionBtn}
          </div>
        </div>
      </div>`;
  }).join('');
}

function showLoadingState() {
  document.getElementById('complaintsList').innerHTML = [1,2,3,4].map(() => `
    <div class="complaint-card" style="margin-bottom:0.75rem;opacity:0.6">
      <div style="display:flex;gap:1rem">
        <div style="display:flex;flex-direction:column;gap:0.5rem">
          <div style="height:0.75rem;width:8rem;background:rgba(255,255,255,0.1);border-radius:0.25rem"></div>
          <div style="height:1.5rem;width:5rem;background:rgba(255,255,255,0.1);border-radius:9999px"></div>
        </div>
        <div style="flex:1;display:flex;flex-direction:column;gap:0.5rem">
          <div style="height:0.75rem;width:75%;background:rgba(255,255,255,0.1);border-radius:0.25rem"></div>
          <div style="height:0.75rem;width:50%;background:rgba(255,255,255,0.1);border-radius:0.25rem"></div>
        </div>
      </div>
    </div>`).join('');
}

async function updateStatus(complaintId, newStatus) {
  const btn = document.getElementById('btn-' + complaintId);
  if (btn) { btn.disabled = true; btn.textContent = 'Updating...'; }

  try {
    const res = await fetch('/api/complaints/' + complaintId, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + getToken(),
      },
      credentials: 'include',
      body: JSON.stringify({ status: newStatus }),
    });
    if (res.status === 401) { window.location.href = '/login'; return; }
    if (!res.ok) throw new Error('Update failed.');
    await loadComplaints(true);
    closeModal();
  } catch (err) {
    showBannerError(err.message);
    if (btn) { btn.disabled = false; btn.textContent = 'Retry'; }
  }
}

function openModal(complaintId) {
  const c = allComplaints.find(x => x.id === complaintId);
  if (!c) return;
  const cfg = STATUS_CONFIG[c.status] || STATUS_CONFIG['Pending'];
  document.getElementById('modalReportId').textContent = c.report_id;
  document.getElementById('modalStatus').innerHTML = cfg.badge;
  document.getElementById('modalDetails').innerHTML = `
    <div style="display:flex;gap:0.75rem">
      <span style="color:#34d399;flex-shrink:0">📍</span>
      <div>
        <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.25rem">Location</p>
        <p style="color:#e2e8f0;font-size:0.875rem">${c.location}</p>
      </div>
    </div>
    <div>
      <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.5rem">Description</p>
      <p style="color:#e2e8f0;font-size:0.875rem;line-height:1.6;background:rgba(255,255,255,0.04);border-radius:0.5rem;padding:0.75rem">${c.description}</p>
    </div>
    <div style="display:flex;gap:0.75rem">
      <span style="color:#34d399;flex-shrink:0">📅</span>
      <div>
        <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.25rem">Submitted</p>
        <p style="color:#e2e8f0;font-size:0.875rem">${new Date(c.created_at).toLocaleString('en-IN')}</p>
      </div>
    </div>
    ${c.photo_url ? `
    <div>
      <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.5rem">📸 Attached Photo</p>
      <img src="${c.photo_url}" alt="Complaint photo"
        style="border-radius:0.75rem;max-height:16rem;object-fit:cover;width:100%;border:1px solid rgba(255,255,255,0.1)"/>
    </div>` : ''}
  `;
  document.getElementById('modalActions').innerHTML = cfg.nextStatus
    ? `<button class="btn-action ${cfg.btnCls}" style="width:100%;justify-content:center;padding:0.75rem"
         onclick="updateStatus(${c.id},'${cfg.nextStatus}')">
         ${cfg.nextLabel}
       </button>`
    : `<p style="text-align:center;font-size:0.875rem;color:#64748b">✅ This complaint is fully resolved.</p>`;

  const modal = document.getElementById('detailModal');
  modal.classList.remove('hidden');
  modal.style.display = 'flex';
}

function closeModal() {
  const modal = document.getElementById('detailModal');
  modal.classList.add('hidden');
  modal.style.display = 'none';
}

function onSearchChange() {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => loadComplaints(), 500);
}

function showBannerError(msg) {
  document.getElementById('errorBannerMsg').textContent = msg;
  const el = document.getElementById('errorBanner');
  el.classList.remove('hidden');
  el.style.display = 'flex';
}

async function logout() {
  await fetch('/api/admin/logout', { method:'POST', credentials:'include' });
  localStorage.removeItem('admin_token');
  localStorage.removeItem('admin_user');
  window.location.href = '/';
}

document.getElementById('detailModal').addEventListener('click', (e) => {
  if (e.target === document.getElementById('detailModal')) closeModal();
});
"""

# ─── templates/landing.html ──────────────────────────────────────────────────
files["templates/landing.html"] = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>SwachhSetu — Bridging the Gap to a Cleaner City</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet"/>
  <link rel="stylesheet" href="/static/css/style.css"/>
</head>
<body class="min-h-screen text-white"
  style="background:linear-gradient(-45deg,#064e3b,#0f172a,#1e293b,#065f46);background-size:400% 400%;animation:gradientShift 15s ease infinite;">

  <!-- Header -->
  <header style="position:fixed;top:0;left:0;right:0;z-index:50;background:rgba(255,255,255,0.05);backdrop-filter:blur(12px);border-bottom:1px solid rgba(255,255,255,0.08);">
    <div style="max-width:80rem;margin:0 auto;padding:1rem 1.5rem;display:flex;align-items:center;justify-content:space-between;">
      <div style="display:flex;align-items:center;gap:0.75rem">
        <div style="width:2.25rem;height:2.25rem;background:#10b981;border-radius:0.75rem;display:flex;align-items:center;justify-content:center;font-size:1.1rem;box-shadow:0 4px 15px rgba(16,185,129,0.3)">♻️</div>
        <div>
          <div style="font-size:1.1rem;font-weight:800;color:white;line-height:1">SwachhSetu</div>
          <div style="font-size:0.65rem;color:#34d399;font-weight:600;letter-spacing:0.08em;text-transform:uppercase">Clean City Initiative</div>
        </div>
      </div>
      <nav style="display:flex;align-items:center;gap:0.5rem">
        <a href="/report" style="color:#cbd5e1;padding:0.5rem 1rem;border-radius:0.5rem;font-size:0.875rem;text-decoration:none;transition:all 0.2s" onmouseover="this.style.color='white';this.style.background='rgba(255,255,255,0.06)'" onmouseout="this.style.color='#cbd5e1';this.style.background='transparent'">Report Issue</a>
        <a href="/track" style="color:#cbd5e1;padding:0.5rem 1rem;border-radius:0.5rem;font-size:0.875rem;text-decoration:none;transition:all 0.2s" onmouseover="this.style.color='white';this.style.background='rgba(255,255,255,0.06)'" onmouseout="this.style.color='#cbd5e1';this.style.background='transparent'">Track Status</a>
        <a href="/login" style="background:#10b981;color:white;font-weight:700;padding:0.5rem 1.25rem;border-radius:0.75rem;font-size:0.875rem;text-decoration:none;display:flex;align-items:center;gap:0.4rem;transition:all 0.2s" onmouseover="this.style.background='#34d399'" onmouseout="this.style.background='#10b981'">🔒 Admin</a>
      </nav>
    </div>
  </header>

  <!-- Hero -->
  <section style="padding-top:9rem;padding-bottom:5rem;padding-left:1.5rem;padding-right:1.5rem;text-align:center">
    <div style="max-width:56rem;margin:0 auto" class="fade-in">
      <div style="display:inline-flex;align-items:center;gap:0.5rem;background:rgba(255,255,255,0.05);border:1px solid rgba(255,255,255,0.1);border-radius:9999px;padding:0.5rem 1rem;margin-bottom:2rem;font-size:0.875rem;color:#34d399;font-weight:500">
        🌿 Citizen-Powered Waste Management
      </div>
      <h1 style="font-size:clamp(2.5rem,6vw,4.5rem);font-weight:900;color:white;margin-bottom:1.5rem;line-height:1.1">
        Bridging the Gap to a<br/>
        <span class="gradient-text">Cleaner City</span>
      </h1>
      <p style="font-size:1.125rem;color:#94a3b8;margin-bottom:3rem;max-width:36rem;margin-left:auto;margin-right:auto;line-height:1.8">
        Report garbage issues instantly, track resolutions in real-time, and help your municipality keep your city pristine.
      </p>

      <!-- Action Cards -->
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:1rem;max-width:48rem;margin:0 auto">

        <!-- Admin -->
        <a href="/login" class="action-card" style="display:block;padding:1.5rem;border-radius:1rem;border:1px solid rgba(168,85,247,0.2);background:linear-gradient(135deg,rgba(168,85,247,0.15),rgba(147,51,234,0.05));text-decoration:none;transition:all 0.3s;text-align:left" onmouseover="this.style.transform='scale(1.05)';this.style.borderColor='rgba(168,85,247,0.4)'" onmouseout="this.style.transform='scale(1)';this.style.borderColor='rgba(168,85,247,0.2)'">
          <div style="font-size:2rem;margin-bottom:0.75rem">🛡️</div>
          <div style="font-size:0.7rem;font-weight:700;padding:0.2rem 0.6rem;border-radius:9999px;background:rgba(168,85,247,0.2);color:#c4b5fd;display:inline-block;margin-bottom:0.75rem">Secured</div>
          <h3 style="color:white;font-weight:700;font-size:1.1rem;margin-bottom:0.5rem">Admin Login</h3>
          <p style="color:#94a3b8;font-size:0.8rem;line-height:1.5">Municipal dashboard for tracking & resolving complaints</p>
          <div style="margin-top:1rem;font-size:0.75rem;color:#64748b">Get started →</div>
        </a>

        <!-- Report Now (Featured) -->
        <a href="/report" class="action-card" style="display:block;padding:1.5rem;border-radius:1rem;border:1px solid rgba(16,185,129,0.3);background:linear-gradient(135deg,rgba(16,185,129,0.2),rgba(5,150,105,0.05));text-decoration:none;transition:all 0.3s;text-align:left;position:relative;box-shadow:0 0 30px rgba(16,185,129,0.1)" onmouseover="this.style.transform='scale(1.05)'" onmouseout="this.style.transform='scale(1)'">
          <div style="position:absolute;top:-0.75rem;left:50%;transform:translateX(-50%);background:#10b981;color:white;font-size:0.7rem;font-weight:800;padding:0.2rem 0.75rem;border-radius:9999px;white-space:nowrap">START HERE</div>
          <div style="font-size:2rem;margin-bottom:0.75rem;margin-top:0.75rem">📋</div>
          <div style="font-size:0.7rem;font-weight:700;padding:0.2rem 0.6rem;border-radius:9999px;background:rgba(16,185,129,0.2);color:#6ee7b7;display:inline-block;margin-bottom:0.75rem">Public</div>
          <h3 style="color:white;font-weight:700;font-size:1.1rem;margin-bottom:0.5rem">Report Now</h3>
          <p style="color:#94a3b8;font-size:0.8rem;line-height:1.5">Spotted garbage? File a report in under 60 seconds</p>
          <div style="margin-top:1rem;font-size:0.75rem;color:#64748b">Get started →</div>
        </a>

        <!-- Track -->
        <a href="/track" class="action-card" style="display:block;padding:1.5rem;border-radius:1rem;border:1px solid rgba(59,130,246,0.2);background:linear-gradient(135deg,rgba(59,130,246,0.15),rgba(37,99,235,0.05));text-decoration:none;transition:all 0.3s;text-align:left" onmouseover="this.style.transform='scale(1.05)';this.style.borderColor='rgba(59,130,246,0.4)'" onmouseout="this.style.transform='scale(1)';this.style.borderColor='rgba(59,130,246,0.2)'">
          <div style="font-size:2rem;margin-bottom:0.75rem">🔍</div>
          <div style="font-size:0.7rem;font-weight:700;padding:0.2rem 0.6rem;border-radius:9999px;background:rgba(59,130,246,0.2);color:#93c5fd;display:inline-block;margin-bottom:0.75rem">Live Status</div>
          <h3 style="color:white;font-weight:700;font-size:1.1rem;margin-bottom:0.5rem">Track Complaint</h3>
          <p style="color:#94a3b8;font-size:0.8rem;line-height:1.5">Check live status updates on your filed complaints</p>
          <div style="margin-top:1rem;font-size:0.75rem;color:#64748b">Get started →</div>
        </a>

      </div>
    </div>
  </section>

  <!-- Stats -->
  <section style="padding:3rem 1.5rem">
    <div style="max-width:64rem;margin:0 auto">
      <div class="glass-card" style="padding:2rem">
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:2rem;text-align:center">
          <div><div class="gradient-text" style="font-size:2rem;font-weight:900">12+</div><div style="font-size:0.875rem;color:#94a3b8;margin-top:0.25rem">Cities Covered</div></div>
          <div><div class="gradient-text" style="font-size:2rem;font-weight:900">2.4K+</div><div style="font-size:0.875rem;color:#94a3b8;margin-top:0.25rem">Issues Resolved</div></div>
          <div><div class="gradient-text" style="font-size:2rem;font-weight:900">8.1K+</div><div style="font-size:0.875rem;color:#94a3b8;margin-top:0.25rem">Active Citizens</div></div>
          <div><div class="gradient-text" style="font-size:2rem;font-weight:900">48hrs</div><div style="font-size:0.875rem;color:#94a3b8;margin-top:0.25rem">Avg. Resolution</div></div>
        </div>
      </div>
    </div>
  </section>

  <!-- How It Works -->
  <section style="padding:5rem 1.5rem">
    <div style="max-width:64rem;margin:0 auto">
      <div style="text-align:center;margin-bottom:3.5rem">
        <h2 style="font-size:2.5rem;font-weight:800;color:white;margin-bottom:1rem">How It Works</h2>
        <p style="color:#94a3b8;font-size:1.125rem">Simple 3-step process to cleaner neighborhoods</p>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:1.5rem">
        <div class="glass-card" style="padding:2rem;text-align:center">
          <div style="font-size:3rem;margin-bottom:1rem">📍</div>
          <h3 style="font-size:1.25rem;font-weight:700;color:white;margin-bottom:0.75rem">Spot & Report</h3>
          <p style="color:#94a3b8">Take a photo and describe the garbage issue at your location.</p>
        </div>
        <div class="glass-card" style="padding:2rem;text-align:center">
          <div style="font-size:3rem;margin-bottom:1rem">⚙️</div>
          <h3 style="font-size:1.25rem;font-weight:700;color:white;margin-bottom:0.75rem">Admin Reviews</h3>
          <p style="color:#94a3b8">Our municipal team reviews and assigns cleanup crew.</p>
        </div>
        <div class="glass-card" style="padding:2rem;text-align:center">
          <div style="font-size:3rem;margin-bottom:1rem">✅</div>
          <h3 style="font-size:1.25rem;font-weight:700;color:white;margin-bottom:0.75rem">Issue Resolved</h3>
          <p style="color:#94a3b8">Area cleaned and complaint status updated to Resolved.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- CTA -->
  <section style="padding:5rem 1.5rem">
    <div style="max-width:48rem;margin:0 auto;text-align:center">
      <div class="glass-card" style="padding:3rem;border-color:rgba(16,185,129,0.2)">
        <div style="font-size:4rem;margin-bottom:1.5rem">🏙️</div>
        <h2 style="font-size:2rem;font-weight:800;color:white;margin-bottom:1rem">Be the Change. Report Today.</h2>
        <p style="color:#94a3b8;font-size:1.125rem;margin-bottom:2rem">Every report makes your city cleaner. It takes less than 60 seconds.</p>
        <a href="/report" style="display:inline-flex;align-items:center;gap:0.5rem;background:#10b981;color:white;font-weight:700;padding:1rem 2rem;border-radius:0.75rem;font-size:1rem;text-decoration:none;transition:all 0.2s" onmouseover="this.style.background='#34d399';this.style.boxShadow='0 10px 30px rgba(16,185,129,0.3)'" onmouseout="this.style.background='#10b981';this.style.boxShadow='none'">
          Report a Garbage Issue →
        </a>
      </div>
    </div>
  </section>

  <!-- Footer -->
  <footer style="padding:2.5rem 1.5rem;border-top:1px solid rgba(255,255,255,0.05)">
    <div style="max-width:64rem;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:1rem">
      <span style="color:#94a3b8;font-size:0.875rem">© 2024 <strong style="color:white">SwachhSetu</strong> — All rights reserved</span>
      <span style="color:#64748b;font-size:0.875rem">Built for cleaner, greener cities 🌿</span>
    </div>
  </footer>
</body>
</html>
"""

# ─── templates/report.html ───────────────────────────────────────────────────
files["templates/report.html"] = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>Report Issue — SwachhSetu</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet"/>
  <link rel="stylesheet" href="/static/css/style.css"/>
</head>
<body class="min-h-screen text-white" style="background:linear-gradient(-45deg,#064e3b,#0f172a,#1e293b,#065f46);background-size:400% 400%;animation:gradientShift 15s ease infinite;padding:3rem 1rem;">

  <!-- Success Modal -->
  <div id="successModal" style="display:none;position:fixed;inset:0;z-index:50;align-items:center;justify-content:center;background:rgba(0,0,0,0.7);backdrop-filter:blur(8px)">
    <div class="glass-card" style="max-width:28rem;width:100%;margin:1rem;padding:2.5rem;text-align:center;border-color:rgba(16,185,129,0.3)">
      <div class="float-anim" style="font-size:5rem;margin-bottom:1rem">🚛</div>
      <div style="width:5rem;height:5rem;background:rgba(16,185,129,0.2);border-radius:9999px;display:flex;align-items:center;justify-content:center;margin:0 auto 1.5rem;border:2px solid rgba(16,185,129,0.4);font-size:2.5rem">✅</div>
      <h2 style="font-size:1.5rem;font-weight:800;color:white;margin-bottom:0.5rem">Report Submitted! 🎉</h2>
      <p style="color:#94a3b8;margin-bottom:1rem;line-height:1.6">Your complaint has been logged and our team has been notified.</p>
      <div class="glass-card" style="padding:0.75rem;margin-bottom:1.5rem;display:inline-block">
        <span style="font-size:0.75rem;color:#94a3b8">Report ID: </span>
        <span id="reportIdDisplay" style="font-family:monospace;font-weight:700;color:#34d399"></span>
      </div>
      <div style="display:flex;flex-direction:column;gap:0.75rem">
        <button onclick="closeModal()" style="width:100%;background:#10b981;color:white;font-weight:700;padding:0.875rem;border-radius:0.75rem;border:none;cursor:pointer;font-size:0.9rem;transition:all 0.2s" onmouseover="this.style.background='#34d399'" onmouseout="this.style.background='#10b981'">
          Submit Another Report
        </button>
        <a href="/track" style="display:block;width:100%;background:rgba(255,255,255,0.08);color:white;font-weight:500;padding:0.875rem;border-radius:0.75rem;border:1px solid rgba(255,255,255,0.1);text-decoration:none;font-size:0.875rem;transition:all 0.2s;box-sizing:border-box" onmouseover="this.style.background='rgba(255,255,255,0.15)'" onmouseout="this.style.background='rgba(255,255,255,0.08)'">
          Track Your Complaint
        </a>
      </div>
    </div>
  </div>

  <div style="max-width:42rem;margin:0 auto">
    <a href="/" style="display:inline-flex;align-items:center;gap:0.5rem;color:#94a3b8;text-decoration:none;margin-bottom:2rem;font-size:0.875rem;transition:color 0.2s" onmouseover="this.style.color='white'" onmouseout="this.style.color='#94a3b8'">← Back to Home</a>

    <!-- Header card -->
    <div class="glass-card" style="padding:2rem;margin-bottom:1.5rem;border-color:rgba(16,185,129,0.2)">
      <div style="display:flex;align-items:flex-start;gap:1rem">
        <div style="width:3.5rem;height:3.5rem;background:rgba(16,185,129,0.2);border-radius:1rem;display:flex;align-items:center;justify-content:center;border:1px solid rgba(16,185,129,0.3);font-size:1.75rem;flex-shrink:0">♻️</div>
        <div>
          <h1 style="font-size:1.875rem;font-weight:800;color:white;margin-bottom:0.5rem">Report an Issue</h1>
          <p style="color:#94a3b8;line-height:1.6">Help keep your city clean. Fill in the details below and our team will be notified immediately.</p>
        </div>
      </div>
    </div>

    <!-- Form -->
    <form id="reportForm" class="glass-card" style="padding:2rem" enctype="multipart/form-data">

      <!-- Error -->
      <div id="errorAlert" style="display:none;background:rgba(239,68,68,0.1);border:1px solid rgba(239,68,68,0.2);border-radius:0.75rem;padding:1rem;margin-bottom:1.5rem;align-items:flex-start;gap:0.75rem">
        <span style="font-size:1rem">⚠️</span>
        <span id="errorMsg" style="color:#fca5a5;font-size:0.875rem"></span>
      </div>

      <!-- Location -->
      <div style="margin-bottom:1.5rem">
        <label style="display:block;font-size:0.875rem;font-weight:600;color:#cbd5e1;margin-bottom:0.5rem">📍 Location *</label>
        <input type="text" id="location" name="location"
          placeholder="e.g., MG Road, Near City Mall, Bengaluru"
          class="input-field" required/>
        <p style="font-size:0.75rem;color:#64748b;margin-top:0.375rem">Be as specific as possible — landmark, street, area, city</p>
      </div>

      <!-- Description -->
      <div style="margin-bottom:1.5rem">
        <label style="display:block;font-size:0.875rem;font-weight:600;color:#cbd5e1;margin-bottom:0.5rem">📝 Issue Description *</label>
        <textarea id="description" name="description" rows="5"
          placeholder="Describe the issue — type of waste, severity, how long it has been there..."
          class="input-field" style="resize:none;line-height:1.6" required></textarea>
        <div style="display:flex;justify-content:space-between;margin-top:0.375rem">
          <p style="font-size:0.75rem;color:#64748b">Minimum 10 characters</p>
          <span id="charCount" style="font-size:0.75rem;color:#64748b">0 chars</span>
        </div>
      </div>

      <!-- Image Upload -->
      <div style="margin-bottom:1.5rem">
        <label style="display:block;font-size:0.875rem;font-weight:600;color:#cbd5e1;margin-bottom:0.5rem">
          🖼️ Upload Photo <span style="color:#64748b;font-weight:400">(optional, max 5MB)</span>
        </label>
        <div id="dropZone" onclick="document.getElementById('photoInput').click()"
          style="border:2px dashed rgba(255,255,255,0.1);border-radius:0.75rem;padding:2.5rem;text-align:center;cursor:pointer;transition:all 0.2s"
          onmouseover="this.style.borderColor='rgba(16,185,129,0.4)';this.style.background='rgba(255,255,255,0.04)'"
          onmouseout="this.style.borderColor='rgba(255,255,255,0.1)';this.style.background='transparent'">
          <div style="font-size:2.5rem;margin-bottom:0.75rem">📤</div>
          <p style="color:#94a3b8;font-size:0.875rem;font-weight:500">Drag & drop or <span style="color:#34d399">browse</span></p>
          <p style="color:#475569;font-size:0.75rem;margin-top:0.25rem">PNG, JPG, WebP up to 5MB</p>
        </div>
        <div id="imagePreview" style="display:none;margin-top:0.75rem;border-radius:0.75rem;overflow:hidden;border:1px solid rgba(255,255,255,0.1);position:relative">
          <img id="previewImg" src="" alt="Preview" style="width:100%;height:12rem;object-fit:cover"/>
          <button type="button" onclick="removeImage()"
            style="position:absolute;top:0.5rem;right:0.5rem;background:rgba(239,68,68,0.8);color:white;border:none;padding:0.375rem;border-radius:9999px;cursor:pointer;font-size:0.875rem;line-height:1">✕</button>
        </div>
        <input type="file" id="photoInput" name="photo" accept="image/*" style="display:none" onchange="handleImageSelect(this)"/>
      </div>

      <!-- Submit -->
      <button type="submit" id="submitBtn"
        style="width:100%;background:#10b981;color:white;font-weight:700;padding:1rem;border-radius:0.75rem;border:none;cursor:pointer;font-size:1rem;display:flex;align-items:center;justify-content:center;gap:0.75rem;transition:all 0.2s"
        onmouseover="this.style.background='#34d399'" onmouseout="this.style.background='#10b981'">
        <span id="btnText">📤 Submit Garbage Report</span>
        <div id="btnSpinner" style="display:none;width:1.25rem;height:1.25rem;border:2px solid rgba(255,255,255,0.3);border-top-color:white;border-radius:9999px" class="animate-spin"></div>
      </button>
      <p style="text-align:center;font-size:0.75rem;color:#64748b;margin-top:0.75rem">By submitting, you confirm this report is genuine and accurate.</p>
    </form>
  </div>

  <script src="/static/js/report.js"></script>
</body>
</html>
"""

# ─── templates/track.html ────────────────────────────────────────────────────
files["templates/track.html"] = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>Track Complaint — SwachhSetu</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet"/>
  <link rel="stylesheet" href="/static/css/style.css"/>
</head>
<body class="min-h-screen text-white" style="background:linear-gradient(-45deg,#064e3b,#0f172a,#1e293b,#065f46);background-size:400% 400%;animation:gradientShift 15s ease infinite;padding:3rem 1rem;">

  <div style="max-width:42rem;margin:0 auto">
    <a href="/" style="display:inline-flex;align-items:center;gap:0.5rem;color:#94a3b8;text-decoration:none;margin-bottom:2rem;font-size:0.875rem" onmouseover="this.style.color='white'" onmouseout="this.style.color='#94a3b8'">← Back to Home</a>

    <!-- Header -->
    <div class="glass-card" style="padding:2rem;margin-bottom:1.5rem;border-color:rgba(59,130,246,0.2)">
      <div style="display:flex;align-items:flex-start;gap:1rem">
        <div style="width:3.5rem;height:3.5rem;background:rgba(59,130,246,0.2);border-radius:1rem;display:flex;align-items:center;justify-content:center;border:1px solid rgba(59,130,246,0.3);font-size:1.75rem;flex-shrink:0">🔍</div>
        <div>
          <h1 style="font-size:1.875rem;font-weight:800;color:white;margin-bottom:0.5rem">Track Your Complaint</h1>
          <p style="color:#94a3b8">Enter your Report ID to get live status updates.</p>
        </div>
      </div>
    </div>

    <!-- Search -->
    <div class="glass-card" style="padding:2rem;margin-bottom:1.5rem">
      <label style="display:block;font-size:0.875rem;font-weight:600;color:#cbd5e1;margin-bottom:0.75rem">Report ID</label>
      <div style="display:flex;gap:0.75rem">
        <input type="text" id="reportIdInput" placeholder="e.g., RPT-1720000000000-ABC123" class="input-field" style="flex:1"/>
        <button onclick="searchComplaint()" style="background:#10b981;color:white;font-weight:700;padding:0.75rem 1.5rem;border-radius:0.75rem;border:none;cursor:pointer;font-size:1rem;flex-shrink:0;transition:all 0.2s" onmouseover="this.style.background='#34d399'" onmouseout="this.style.background='#10b981'">🔍</button>
      </div>
      <div id="searchError" style="display:none;align-items:center;gap:0.5rem;margin-top:0.75rem;color:#fca5a5;font-size:0.875rem"></div>
      <p style="font-size:0.75rem;color:#64748b;margin-top:0.75rem">💡 Your Report ID was shown after you submitted your complaint</p>
    </div>

    <!-- Result -->
    <div id="resultSection" style="display:none" class="glass-card" style="padding:2rem;border-color:rgba(16,185,129,0.2)">
      <div style="display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:1.5rem">
        <div>
          <p style="font-size:0.75rem;color:#64748b;margin-bottom:0.25rem">Report ID</p>
          <p id="resultReportId" style="font-family:monospace;font-weight:700;color:#34d399;font-size:1.1rem"></p>
        </div>
        <span id="resultStatus"></span>
      </div>

      <!-- Timeline -->
      <div style="margin-bottom:2rem">
        <p style="font-size:0.7rem;font-weight:700;color:#94a3b8;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:1rem">Resolution Timeline</p>
        <div style="display:flex;align-items:center">
          <div style="display:flex;flex-direction:column;align-items:center;gap:0.375rem" id="step-pending">
            <div class="step-circle" style="width:2.5rem;height:2.5rem;border-radius:9999px;display:flex;align-items:center;justify-content:center;border:2px solid rgba(255,255,255,0.1);background:rgba(255,255,255,0.05);color:#475569;font-size:0.875rem;font-weight:600">1</div>
            <span class="step-label" style="font-size:0.7rem;color:#475569;font-weight:500;white-space:nowrap">Pending</span>
          </div>
          <div id="line-1" style="height:2px;flex:1;margin:0 0.5rem;background:rgba(255,255,255,0.05);margin-bottom:1.25rem"></div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:0.375rem" id="step-inprogress">
            <div class="step-circle" style="width:2.5rem;height:2.5rem;border-radius:9999px;display:flex;align-items:center;justify-content:center;border:2px solid rgba(255,255,255,0.1);background:rgba(255,255,255,0.05);color:#475569;font-size:0.875rem;font-weight:600">2</div>
            <span class="step-label" style="font-size:0.7rem;color:#475569;font-weight:500;white-space:nowrap">In Progress</span>
          </div>
          <div id="line-2" style="height:2px;flex:1;margin:0 0.5rem;background:rgba(255,255,255,0.05);margin-bottom:1.25rem"></div>
          <div style="display:flex;flex-direction:column;align-items:center;gap:0.375rem" id="step-resolved">
            <div class="step-circle" style="width:2.5rem;height:2.5rem;border-radius:9999px;display:flex;align-items:center;justify-content:center;border:2px solid rgba(255,255,255,0.1);background:rgba(255,255,255,0.05);color:#475569;font-size:0.875rem;font-weight:600">3</div>
            <span class="step-label" style="font-size:0.7rem;color:#475569;font-weight:500;white-space:nowrap">Resolved</span>
          </div>
        </div>
      </div>

      <!-- Details -->
      <div style="display:flex;flex-direction:column;gap:1rem">
        <div style="display:flex;gap:0.75rem">
          <span style="color:#34d399;flex-shrink:0;margin-top:2px">📍</span>
          <div>
            <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.25rem">Location</p>
            <p id="resultLocation" style="color:#e2e8f0;font-size:0.875rem"></p>
          </div>
        </div>
        <div style="display:flex;gap:0.75rem">
          <span style="color:#34d399;flex-shrink:0;margin-top:2px">📝</span>
          <div>
            <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.25rem">Description</p>
            <p id="resultDescription" style="color:#e2e8f0;font-size:0.875rem;line-height:1.6"></p>
          </div>
        </div>
        <div style="display:flex;gap:0.75rem">
          <span style="color:#34d399;flex-shrink:0;margin-top:2px">📅</span>
          <div>
            <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.25rem">Reported On</p>
            <p id="resultDate" style="color:#e2e8f0;font-size:0.875rem"></p>
          </div>
        </div>
        <div id="resultPhotoContainer" style="display:none">
          <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.5rem">📸 Attached Photo</p>
          <img id="resultPhoto" src="" alt="Complaint photo" style="border-radius:0.75rem;max-height:12rem;object-fit:cover;border:1px solid rgba(255,255,255,0.1)"/>
        </div>
      </div>
    </div>

    <!-- Empty State -->
    <div id="emptyState" style="display:none" class="glass-card" style="padding:4rem;text-align:center">
      <div style="font-size:4rem;margin-bottom:1rem">🌿</div>
      <p style="color:#94a3b8">No complaint found. Try a different ID.</p>
    </div>
  </div>

  <script src="/static/js/track.js"></script>
</body>
</html>
"""

# ─── templates/login.html ────────────────────────────────────────────────────
files["templates/login.html"] = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>Admin Login — SwachhSetu</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet"/>
  <link rel="stylesheet" href="/static/css/style.css"/>
</head>
<body class="min-h-screen text-white" style="background:linear-gradient(-45deg,#064e3b,#0f172a,#1e293b,#065f46);background-size:400% 400%;animation:gradientShift 15s ease infinite;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:3rem 1rem;">

  <div style="width:100%;max-width:28rem">
    <a href="/" style="display:inline-flex;align-items:center;gap:0.5rem;color:#94a3b8;text-decoration:none;margin-bottom:2.5rem;font-size:0.875rem" onmouseover="this.style.color='white'" onmouseout="this.style.color='#94a3b8'">← Back to Home</a>

    <!-- Logo -->
    <div style="display:flex;align-items:center;justify-content:center;gap:0.75rem;margin-bottom:2.5rem">
      <div style="width:3rem;height:3rem;background:#10b981;border-radius:1rem;display:flex;align-items:center;justify-content:center;font-size:1.5rem;box-shadow:0 4px 20px rgba(16,185,129,0.3)">♻️</div>
      <div>
        <div style="font-size:1.25rem;font-weight:800;color:white">SwachhSetu</div>
        <div style="font-size:0.7rem;color:#34d399;font-weight:600;letter-spacing:0.08em;text-transform:uppercase">Admin Portal</div>
      </div>
    </div>

    <!-- Card -->
    <div class="glass-card" style="padding:2rem">
      <div style="text-align:center;margin-bottom:2rem">
        <div style="width:4rem;height:4rem;background:rgba(168,85,247,0.2);border-radius:1rem;display:flex;align-items:center;justify-content:center;margin:0 auto 1rem;border:1px solid rgba(168,85,247,0.3);font-size:2rem">🛡️</div>
        <h2 style="font-size:1.5rem;font-weight:800;color:white">Admin Login</h2>
        <p style="color:#94a3b8;font-size:0.875rem;margin-top:0.5rem">Secure access to the municipal dashboard</p>
      </div>

      <!-- Error -->
      <div id="errorAlert" style="display:none;background:rgba(239,68,68,0.1);border:1px solid rgba(239,68,68,0.2);border-radius:0.75rem;padding:1rem;margin-bottom:1.25rem">
        <p id="errorMsg" style="color:#fca5a5;font-size:0.875rem"></p>
      </div>

      <form id="loginForm" style="display:flex;flex-direction:column;gap:1.25rem">
        <!-- Username -->
        <div>
          <label style="display:block;font-size:0.875rem;font-weight:600;color:#cbd5e1;margin-bottom:0.5rem">Username</label>
          <div style="position:relative">
            <span style="position:absolute;left:0.875rem;top:50%;transform:translateY(-50%);color:#64748b">👤</span>
            <input type="text" id="username" placeholder="admin_vce" class="input-field" style="padding-left:2.5rem" autocomplete="username" required/>
          </div>
        </div>

        <!-- Password -->
        <div>
          <label style="display:block;font-size:0.875rem;font-weight:600;color:#cbd5e1;margin-bottom:0.5rem">Password</label>
          <div style="position:relative">
            <span style="position:absolute;left:0.875rem;top:50%;transform:translateY(-50%);color:#64748b">🔒</span>
            <input type="password" id="password" placeholder="••••••••" class="input-field" style="padding-left:2.5rem;padding-right:3rem" autocomplete="current-password" required/>
            <button type="button" onclick="togglePwd()" style="position:absolute;right:0.875rem;top:50%;transform:translateY(-50%);background:none;border:none;cursor:pointer;color:#64748b;font-size:0.875rem" onmouseover="this.style.color='#cbd5e1'" onmouseout="this.style.color='#64748b'">👁️</button>
          </div>
        </div>

        <!-- Submit -->
        <button type="submit" id="loginBtn"
          style="width:100%;background:#10b981;color:white;font-weight:700;padding:1rem;border-radius:0.75rem;border:none;cursor:pointer;font-size:0.9rem;display:flex;align-items:center;justify-content:center;gap:0.75rem;transition:all 0.2s;margin-top:0.5rem"
          onmouseover="this.style.background='#34d399'" onmouseout="this.style.background='#10b981'">
          <span id="btnText">🛡️ Sign In to Dashboard</span>
          <div id="btnSpinner" style="display:none;width:1.25rem;height:1.25rem;border:2px solid rgba(255,255,255,0.3);border-top-color:white;border-radius:9999px" class="animate-spin"></div>
        </button>
      </form>

      <!-- Hint -->
      <div style="margin-top:1.5rem;padding:0.875rem;border-radius:0.75rem;background:rgba(255,255,255,0.03);border:1px solid rgba(255,255,255,0.05)">
        <p style="font-size:0.75rem;color:#64748b;text-align:center">
          🔐 Test: <code style="color:#34d399">admin_vce</code> / <code style="color:#34d399">Admin@123</code>
        </p>
      </div>
    </div>

    <p style="text-align:center;font-size:0.75rem;color:#475569;margin-top:1.5rem">🔒 Protected by JWT — session expires in 8 hours</p>
  </div>

  <script src="/static/js/login.js"></script>
</body>
</html>
"""

# ─── templates/dashboard.html ────────────────────────────────────────────────
files["templates/dashboard.html"] = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>Admin Dashboard — SwachhSetu</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet"/>
  <link rel="stylesheet" href="/static/css/style.css"/>
</head>
<body class="min-h-screen text-white" style="background:linear-gradient(-45deg,#064e3b,#0f172a,#1e293b,#065f46);background-size:400% 400%;animation:gradientShift 15s ease infinite;">

  <!-- Detail Modal -->
  <div id="detailModal" style="display:none;position:fixed;inset:0;z-index:50;align-items:center;justify-content:center;background:rgba(0,0,0,0.7);backdrop-filter:blur(8px);padding:1rem">
    <div class="glass-card" style="max-width:32rem;width:100%;padding:2rem;max-height:90vh;overflow-y:auto">
      <div style="display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:1.5rem">
        <div>
          <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.25rem">Report ID</p>
          <p id="modalReportId" style="font-family:monospace;font-weight:700;color:#34d399"></p>
        </div>
        <button onclick="closeModal()" style="background:none;border:none;cursor:pointer;color:#94a3b8;font-size:1.25rem;padding:0.25rem" onmouseover="this.style.color='white'" onmouseout="this.style.color='#94a3b8'">✕</button>
      </div>
      <div id="modalStatus" style="margin-bottom:1.5rem"></div>
      <div id="modalDetails" style="display:flex;flex-direction:column;gap:1rem"></div>
      <div id="modalActions" style="margin-top:2rem;padding-top:1.5rem;border-top:1px solid rgba(255,255,255,0.1)"></div>
    </div>
  </div>

  <!-- Header -->
  <header style="position:sticky;top:0;z-index:40;background:rgba(255,255,255,0.05);backdrop-filter:blur(12px);border-bottom:1px solid rgba(255,255,255,0.06)">
    <div style="max-width:80rem;margin:0 auto;padding:1rem 1.5rem;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.75rem">
      <div style="display:flex;align-items:center;gap:0.75rem">
        <div style="width:2.25rem;height:2.25rem;background:#10b981;border-radius:0.75rem;display:flex;align-items:center;justify-content:center;font-size:1rem;box-shadow:0 4px 15px rgba(16,185,129,0.3)">♻️</div>
        <div>
          <div style="font-size:1rem;font-weight:800;color:white;line-height:1">SwachhSetu</div>
          <div style="font-size:0.65rem;color:#34d399;font-weight:600;letter-spacing:0.08em;text-transform:uppercase">Admin Dashboard</div>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:0.75rem;flex-wrap:wrap">
        <div id="pendingBadge" style="display:none;align-items:center;gap:0.5rem;padding:0.375rem 0.75rem;border-radius:9999px;background:rgba(245,158,11,0.15);border:1px solid rgba(245,158,11,0.2)">
          <span style="width:0.5rem;height:0.5rem;border-radius:9999px;background:#fbbf24;display:inline-block" class="animate-pulse"></span>
          <span id="pendingBadgeText" style="color:#fcd34d;font-size:0.75rem;font-weight:600"></span>
        </div>
        <span id="lastRefreshText" style="font-size:0.75rem;color:#64748b"></span>
        <button onclick="loadComplaints(true)" style="background:rgba(255,255,255,0.08);color:white;font-weight:500;padding:0.5rem 1rem;border-radius:0.75rem;border:1px solid rgba(255,255,255,0.1);cursor:pointer;font-size:0.875rem;display:flex;align-items:center;gap:0.5rem;transition:all 0.2s" onmouseover="this.style.background='rgba(255,255,255,0.15)'" onmouseout="this.style.background='rgba(255,255,255,0.08)'">
          🔄 Refresh
        </button>
        <button onclick="logout()" style="background:rgba(255,255,255,0.05);color:#94a3b8;padding:0.5rem 1rem;border-radius:0.75rem;border:1px solid rgba(255,255,255,0.08);cursor:pointer;font-size:0.875rem;display:flex;align-items:center;gap:0.5rem;transition:all 0.2s" onmouseover="this.style.color='#fca5a5';this.style.background='rgba(239,68,68,0.1)'" onmouseout="this.style.color='#94a3b8';this.style.background='rgba(255,255,255,0.05)'">
          🚪 Logout
        </button>
      </div>
    </div>
  </header>

  <main style="max-width:80rem;margin:0 auto;padding:2rem 1.5rem">

    <!-- Page Title -->
    <div style="margin-bottom:2rem">
      <h2 style="font-size:1.875rem;font-weight:800;color:white;margin-bottom:0.5rem">📊 Complaints Dashboard</h2>
      <p style="color:#94a3b8">Track, manage, and resolve all citizen garbage complaints in real-time.</p>
    </div>

    <!-- Error Banner -->
    <div id="errorBanner" style="display:none;background:rgba(239,68,68,0.1);border:1px solid rgba(239,68,68,0.2);border-radius:0.75rem;padding:1rem;margin-bottom:1.5rem;align-items:center;gap:0.75rem">
      <span id="errorBannerMsg" style="color:#fca5a5;font-size:0.875rem;flex:1"></span>
      <button onclick="document.getElementById('errorBanner').style.display='none'" style="background:none;border:none;cursor:pointer;color:#fca5a5">✕</button>
    </div>

    <!-- Stats -->
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:1rem;margin-bottom:2rem">
      <div class="glass-card" style="padding:1.5rem;border-color:rgba(255,255,255,0.08)">
        <div style="width:3rem;height:3rem;background:rgba(100,116,139,0.2);border-radius:0.75rem;display:flex;align-items:center;justify-content:center;font-size:1.5rem;margin-bottom:1rem">📊</div>
        <div id="statTotal" style="font-size:2rem;font-weight:900;color:white;margin-bottom:0.25rem">—</div>
        <div style="font-size:0.875rem;color:#94a3b8;font-weight:500">Total Reports</div>
      </div>
      <div class="glass-card" style="padding:1.5rem;border-color:rgba(245,158,11,0.2)">
        <div style="width:3rem;height:3rem;background:rgba(245,158,11,0.2);border-radius:0.75rem;display:flex;align-items:center;justify-content:center;font-size:1.5rem;margin-bottom:1rem">⏳</div>
        <div id="statPending" style="font-size:2rem;font-weight:900;color:white;margin-bottom:0.25rem">—</div>
        <div style="font-size:0.875rem;color:#94a3b8;font-weight:500">Pending Review</div>
      </div>
      <div class="glass-card" style="padding:1.5rem;border-color:rgba(59,130,246,0.2)">
        <div style="width:3rem;height:3rem;background:rgba(59,130,246,0.2);border-radius:0.75rem;display:flex;align-items:center;justify-content:center;font-size:1.5rem;margin-bottom:1rem">⚙️</div>
        <div id="statInProgress" style="font-size:2rem;font-weight:900;color:white;margin-bottom:0.25rem">—</div>
        <div style="font-size:0.875rem;color:#94a3b8;font-weight:500">In Progress</div>
      </div>
      <div class="glass-card" style="padding:1.5rem;border-color:rgba(16,185,129,0.2)">
        <div style="width:3rem;height:3rem;background:rgba(16,185,129,0.2);border-radius:0.75rem;display:flex;align-items:center;justify-content:center;font-size:1.5rem;margin-bottom:1rem">✅</div>
        <div id="statResolved" style="font-size:2rem;font-weight:900;color:white;margin-bottom:0.25rem">—</div>
        <div style="font-size:0.875rem;color:#94a3b8;font-weight:500">Resolved</div>
      </div>
    </div>

    <!-- Progress Bar -->
    <div class="glass-card" id="progressSection" style="display:none;padding:1.25rem;margin-bottom:1.5rem">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:0.75rem">
        <span style="font-size:0.875rem;font-weight:600;color:#cbd5e1">Overall Resolution Progress</span>
        <span id="progressPct" style="font-size:0.875rem;font-weight:700;color:#34d399">0%</span>
      </div>
      <div style="height:0.75rem;background:rgba(255,255,255,0.05);border-radius:9999px;overflow:hidden;display:flex">
        <div id="barResolved" style="height:100%;background:#10b981;transition:width 0.7s"></div>
        <div id="barInProgress" style="height:100%;background:#3b82f6;transition:width 0.7s"></div>
        <div id="barPending" style="height:100%;background:#f59e0b;transition:width 0.7s"></div>
      </div>
      <div style="display:flex;align-items:center;gap:1.5rem;margin-top:0.75rem">
        <div style="display:flex;align-items:center;gap:0.375rem"><div style="width:0.5rem;height:0.5rem;border-radius:9999px;background:#10b981"></div><span style="font-size:0.75rem;color:#94a3b8">Resolved: <strong id="legendResolved" style="color:#e2e8f0">0</strong></span></div>
        <div style="display:flex;align-items:center;gap:0.375rem"><div style="width:0.5rem;height:0.5rem;border-radius:9999px;background:#3b82f6"></div><span style="font-size:0.75rem;color:#94a3b8">In Progress: <strong id="legendInProgress" style="color:#e2e8f0">0</strong></span></div>
        <div style="display:flex;align-items:center;gap:0.375rem"><div style="width:0.5rem;height:0.5rem;border-radius:9999px;background:#f59e0b"></div><span style="font-size:0.75rem;color:#94a3b8">Pending: <strong id="legendPending" style="color:#e2e8f0">0</strong></span></div>
      </div>
    </div>

    <!-- Filters -->
    <div class="glass-card" style="padding:1.25rem;margin-bottom:1.5rem">
      <div style="display:flex;gap:0.75rem;flex-wrap:wrap">
        <div style="position:relative;flex:1;min-width:200px">
          <span style="position:absolute;left:0.875rem;top:50%;transform:translateY(-50%);color:#64748b">🔍</span>
          <input type="text" id="searchInput" placeholder="Search by location, description, or report ID..."
            class="input-field" style="padding-left:2.5rem;font-size:0.875rem" oninput="onSearchChange()"/>
        </div>
        <select id="statusFilter" onchange="loadComplaints()" class="input-field" style="font-size:0.875rem;width:auto;min-width:150px;cursor:pointer">
          <option value="">All Status</option>
          <option value="Pending">Pending</option>
          <option value="In-Progress">In-Progress</option>
          <option value="Resolved">Resolved</option>
        </select>
      </div>
    </div>

    <!-- List -->
    <div>
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:1rem">
        <h3 style="font-size:1.125rem;font-weight:700;color:white">
          All Complaints <span id="complaintCount" style="font-size:0.875rem;font-weight:400;color:#94a3b8"></span>
        </h3>
        <span id="lastRefreshText" style="font-size:0.75rem;color:#64748b"></span>
      </div>
      <div id="complaintsList"></div>
    </div>

  </main>

  <!-- Footer -->
  <footer style="max-width:80rem;margin:0 auto;padding:2rem 1.5rem;border-top:1px solid rgba(255,255,255,0.05);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.75rem">
    <p style="font-size:0.875rem;color:#64748b">© 2024 SwachhSetu Admin Portal — Auto-refreshes every 30 seconds</p>
    <div style="display:flex;align-items:center;gap:0.5rem">
      <span style="width:0.5rem;height:0.5rem;border-radius:9999px;background:#10b981;display:inline-block" class="animate-pulse"></span>
      <span style="font-size:0.75rem;color:#34d399;font-weight:600">Live Dashboard</span>
    </div>
  </footer>

  <script src="/static/js/dashboard.js"></script>
</body>
</html>
"""

# ─── Write all files ──────────────────────────────────────────────────────────
print("\n🚀 Creating SwachhSetu project files...\n")

for filepath, content in files.items():
    # Create directory if needed
    directory = os.path.dirname(filepath)
    if directory:
        os.makedirs(directory, exist_ok=True)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  ✅ Created: {filepath}")

# Create empty uploads folder
os.makedirs("static/uploads", exist_ok=True)
print("  ✅ Created: static/uploads/")

print("\n✅ All files created successfully!")
print("\n" + "="*50)
print("  NEXT STEPS TO RUN THE PROJECT:")
print("="*50)
print("  1. python -m venv venv")
print("  2. venv\\Scripts\\activate     (Windows)")
print("     source venv/bin/activate  (Mac/Linux)")
print("  3. pip install -r requirements.txt")
print("  4. python app.py")
print("  5. Open: http://localhost:5000")
print("="*50)
print("  Admin: admin_vce / Admin@123")
print("="*50 + "\n")