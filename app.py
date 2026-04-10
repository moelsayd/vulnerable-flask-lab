import os
import sqlite3
import pickle
import subprocess
import datetime
import json
import jwt
import hashlib
import logging

from flask import (
    Flask, request, render_template, session, redirect, url_for,
    make_response, send_from_directory, jsonify
)
from werkzeug.utils import secure_filename
from functools import wraps

app = Flask(__name__)
app.secret_key = 'hardcoded_secret_key_do_not_use_in_production'
app.config['DEBUG'] = True
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('database', exist_ok=True)
os.makedirs('logs', exist_ok=True)
os.makedirs('scripts', exist_ok=True)
os.makedirs('static/css', exist_ok=True)

logging.basicConfig(
    filename='logs/attack.log',
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)

JWT_SECRET = "weak_secret_key"
JWT_ALGORITHM = "HS256"


# =========================
# Optional bootstrap modules
# =========================
def safe_call_init_module(module_name, func_names=("init_db", "init_shop", "main", "setup")):
    try:
        mod = __import__(module_name)
        for fn_name in func_names:
            fn = getattr(mod, fn_name, None)
            if callable(fn):
                try:
                    fn()
                    logging.info(f"Bootstrap module executed: {module_name}.{fn_name}()")
                    return True
                except Exception as e:
                    logging.info(f"Bootstrap module error in {module_name}.{fn_name}: {e}")
                    return False
        return True
    except ImportError:
        return False
    except Exception as e:
        logging.info(f"Bootstrap module import error {module_name}: {e}")
        return False


# =========================
# Database initialization
# =========================
def init_users_db():
    conn = sqlite3.connect('database/users.db')
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT,
            password TEXT,
            email TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            comment TEXT
        )
    """)
    c.execute("INSERT OR IGNORE INTO users (id, username, password, email) VALUES (1, 'admin', 'admin', 'admin@example.com')")
    c.execute("INSERT OR IGNORE INTO users (id, username, password, email) VALUES (2, 'user', 'user', 'user@example.com')")
    c.execute("INSERT INTO comments (username, comment) SELECT 'admin', 'Hello world' WHERE NOT EXISTS (SELECT 1 FROM comments)")
    conn.commit()
    conn.close()


def init_flags_db():
    conn = sqlite3.connect('database/flags.db')
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS flags (
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE,
            flag TEXT UNIQUE,
            points INTEGER
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS user_flags (
            user_id INTEGER,
            flag_id INTEGER,
            timestamp TEXT,
            UNIQUE(user_id, flag_id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS user_progress (
            user_id INTEGER PRIMARY KEY,
            points INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1
        )
    """)

    flags = [
        ('SQL Injection', 'FLAG{SQLi_1s_3asy}', 50),
        ('XSS Stored', 'FLAG{XSS_St0red}', 40),
        ('Command Injection', 'FLAG{CMD_1nj3ct}', 60),
        ('Path Traversal', 'FLAG{P4th_Tr4v}', 30),
        ('IDOR', 'FLAG{ID0R_br0k3n}', 35),
        ('File Upload', 'FLAG{UpL04d_Sh3ll}', 70),
        ('CSRF', 'FLAG{CSRF_4tt4ck}', 45),
        ('Insecure Deserialization', 'FLAG{Pick1e_RCE}', 80),
        ('JWT Misconfig', 'FLAG{JWT_Non3}', 55),
        ('Mass Assignment', 'FLAG{M4ss_4ssign}', 50),
        ('SSRF', 'FLAG{SSRF_4tt4ck}', 65),
    ]

    for name, flag, points in flags:
        c.execute(
            "INSERT OR IGNORE INTO flags (name, flag, points) VALUES (?, ?, ?)",
            (name, flag, points)
        )

    conn.commit()
    conn.close()


def init_shop_db():
    conn = sqlite3.connect('database/shop.db')
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY,
            name TEXT,
            category TEXT,
            price REAL,
            description TEXT
        )
    """)

    products = [
        (1, 'Keyboard', 'electronics', 25.0, 'Mechanical keyboard'),
        (2, 'Mouse', 'electronics', 15.0, 'Gaming mouse'),
        (3, 'Notebook', 'stationery', 3.5, 'Paper notebook'),
        (4, 'Pen', 'stationery', 1.2, 'Blue pen'),
    ]

    for p in products:
        c.execute(
            "INSERT OR IGNORE INTO products (id, name, category, price, description) VALUES (?, ?, ?, ?, ?)",
            p
        )

    conn.commit()
    conn.close()


# Initialize local DBs and optional helper scripts
init_users_db()
init_flags_db()
init_shop_db()

safe_call_init_module("init_db")
safe_call_init_module("init_shop")


# =========================
# Helpers
# =========================
def current_user_id(default=1):
    return session.get('user_id', default)


def get_user_by_id(user_id):
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return None

    conn = sqlite3.connect('database/users.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ?", (uid,))
    user = c.fetchone()
    conn.close()
    return user


def record_exploit(user_id, flag_name):
    conn = sqlite3.connect('database/flags.db')
    c = conn.cursor()
    c.execute("SELECT id, points FROM flags WHERE name = ?", (flag_name,))
    flag = c.fetchone()

    if flag:
        flag_id, points = flag
        c.execute(
            "INSERT OR IGNORE INTO user_flags (user_id, flag_id, timestamp) VALUES (?, ?, ?)",
            (user_id, flag_id, datetime.datetime.now().isoformat())
        )
        c.execute("""
            INSERT INTO user_progress (user_id, points, level)
            VALUES (?, ?, 1)
            ON CONFLICT(user_id) DO UPDATE SET points = points + excluded.points
        """, (user_id, points))
        conn.commit()
        logging.info(f"User {user_id} captured flag: {flag_name}")

    conn.close()


def get_user_progress(user_id):
    conn = sqlite3.connect('database/flags.db')
    c = conn.cursor()
    c.execute("SELECT points, level FROM user_progress WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return row[0], row[1]
    return 0, 1


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get('is_admin'):
            return "Unauthorized", 403
        return view_func(*args, **kwargs)
    return wrapper


# =========================
# Main pages
# =========================
@app.route('/')
def index():
    return render_template('index.html', user=session.get('user'))


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


# =========================
# Login / Dashboard
# =========================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')

        conn = sqlite3.connect('database/users.db')
        c = conn.cursor()

        # Intentional SQL Injection vulnerability
        query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
        user = c.execute(query).fetchone()
        conn.close()

        if user:
            session['user'] = user[1]
            session['user_id'] = user[0]

            if any(x in username.lower() for x in ["' or", "--", "1=1"]):
                record_exploit(user[0], 'SQL Injection')

            return redirect(url_for('dashboard'))

        return render_template('login.html', error='Invalid credentials')

    return render_template('login.html')


@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))

    user_id = request.args.get('user_id', session.get('user_id'))
    user = get_user_by_id(user_id)

    if not user:
        user = ('', 'Unknown', '', '')

    try:
        if int(user_id) != int(session.get('user_id', 0)):
            record_exploit(session['user_id'], 'IDOR')
    except Exception:
        pass

    points, level = get_user_progress(session.get('user_id', 1))
    return render_template(
        'dashboard.html',
        user=user,
        logged_user=session.get('user'),
        points=points,
        level=level
    )


# =========================
# SQLi Lab
# =========================
@app.route('/sqli')
def sqli_lab():
    return render_template('sqli_lab.html')


@app.route('/search_user')
def search_user():
    name = request.args.get('name', '')
    conn = sqlite3.connect('database/users.db')
    c = conn.cursor()

    # Intentional SQL Injection vulnerability
    query = f"SELECT * FROM users WHERE username LIKE '%{name}%'"
    results = c.execute(query).fetchall()

    conn.close()
    return render_template('sqli_results.html', results=results, query=query)


# =========================
# XSS Lab
# =========================
@app.route('/xss')
def xss_lab():
    return render_template('xss_lab.html')


@app.route('/xss/reflected')
def xss_reflected():
    q = request.args.get('q', '')
    return render_template('xss_reflected.html', q=q)


@app.route('/xss/stored', methods=['GET', 'POST'])
def xss_stored():
    if request.method == 'POST':
        comment = request.form.get('comment', '')
        username = session.get('user', 'anonymous')

        conn = sqlite3.connect('database/users.db')
        c = conn.cursor()
        c.execute("INSERT INTO comments (username, comment) VALUES (?, ?)", (username, comment))
        conn.commit()
        conn.close()

        if any(x in comment.lower() for x in ['<script>', 'onerror', 'onload']):
            if 'user_id' in session:
                record_exploit(session['user_id'], 'XSS Stored')

        return redirect(url_for('xss_stored'))

    conn = sqlite3.connect('database/users.db')
    c = conn.cursor()
    c.execute("SELECT username, comment FROM comments ORDER BY id DESC")
    comments = c.fetchall()
    conn.close()

    return render_template('xss_stored.html', comments=comments)


@app.route('/xss/dom')
def xss_dom():
    return render_template('xss_dom.html')


# =========================
# Command Injection
# =========================
@app.route('/ping')
def ping():
    return render_template('cmd_injection.html')


@app.route('/exec_ping')
def exec_ping():
    ip = request.args.get('ip', '')

    # Intentional command injection vulnerability
    result = subprocess.getoutput(f"ping -c 4 {ip}")

    if any(x in ip for x in [';', '&&', '|', '`', '$(']):
        if 'user_id' in session:
            record_exploit(session['user_id'], 'Command Injection')

    return f"<pre>{result}</pre>"


# =========================
# Path Traversal
# =========================
@app.route('/view')
def view_file():
    file = request.args.get('file', '')

    try:
        with open(file, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        if 'etc/passwd' in file.replace('\\', '/'):
            if 'user_id' in session:
                record_exploit(session['user_id'], 'Path Traversal')

        return f"<pre>{content}</pre>"
    except Exception as e:
        return str(e)


# =========================
# File Upload
# =========================
@app.route('/upload', methods=['GET', 'POST'])
def upload_file():
    if request.method == 'POST':
        file = request.files.get('file')
        if file:
            filename = file.filename
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(save_path)

            if filename.endswith(('.php', '.py', '.sh', '.pl')):
                if 'user_id' in session:
                    record_exploit(session['user_id'], 'File Upload')

            return f"File uploaded to <a href='/uploads/{filename}'>/uploads/{filename}</a>"

    return render_template('file_upload.html')


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# =========================
# CSRF Lab
# =========================
@app.route('/change_email', methods=['GET', 'POST'])
def change_email():
    if 'user' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        new_email = request.form.get('email', '')
        user_id = session.get('user_id')

        conn = sqlite3.connect('database/users.db')
        c = conn.cursor()
        c.execute("UPDATE users SET email = ? WHERE id = ?", (new_email, user_id))
        conn.commit()
        conn.close()

        referer = request.headers.get('Referer', '')
        if 'evil.com' in referer and 'user_id' in session:
            record_exploit(session['user_id'], 'CSRF')

        return "Email updated successfully"

    return render_template('csrf_lab.html')


# =========================
# Insecure Deserialization
# =========================
@app.route('/deserialize', methods=['POST'])
def deserialize():
    try:
        data = pickle.loads(request.data)

        if "os.system" in str(data) or "subprocess" in str(data):
            if 'user_id' in session:
                record_exploit(session['user_id'], 'Insecure Deserialization')

        return f"Deserialized: {data}"
    except Exception:
        return "Error"


# =========================
# Information Disclosure
# =========================
@app.route('/debug')
def debug_info():
    return render_template('debug_info.html', config=dict(app.config), env=dict(os.environ))


# =========================
# SSRF Lab
# =========================
@app.route('/ssrf')
def ssrf():
    url = request.args.get('url', '')
    if url:
        try:
            import requests
            r = requests.get(url, timeout=2)

            if '127.0.0.1' in url or '169.254.169.254' in url or 'localhost' in url:
                if 'user_id' in session:
                    record_exploit(session['user_id'], 'SSRF')

            return f"Response: {r.text[:500]}"
        except Exception:
            return "Error fetching URL"

    return render_template('ssrf_lab.html')


# =========================
# Shop scenario
# =========================
@app.route('/shop')
def shop():
    category = request.args.get('category', 'all')

    conn = sqlite3.connect('database/shop.db')
    c = conn.cursor()

    # Intentional SQL injection vulnerability
    query = f"SELECT * FROM products WHERE category = '{category}'"
    products = c.execute(query).fetchall()

    conn.close()
    return render_template('shop.html', products=products, query=query)


@app.route('/product/<int:product_id>')
def product(product_id):
    conn = sqlite3.connect('database/shop.db')
    c = conn.cursor()
    c.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    product_row = c.fetchone()
    conn.close()
    return render_template('product.html', product=product_row)


# =========================
# API endpoints
# =========================
@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json(silent=True) or {}
    username = data.get('username', '')
    password = data.get('password', '')

    conn = sqlite3.connect('database/users.db')
    c = conn.cursor()

    # Intentional SQL injection vulnerability
    query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
    user = c.execute(query).fetchone()
    conn.close()

    if user:
        token = jwt.encode(
            {
                'user_id': user[0],
                'username': user[1],
                'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=1)
            },
            JWT_SECRET,
            algorithm=JWT_ALGORITHM
        )
        return jsonify({"token": token})

    return jsonify({"error": "Invalid credentials"}), 401


@app.route('/api/user', methods=['GET'])
def api_get_user():
    auth_header = request.headers.get('Authorization', '')
    if not auth_header:
        return jsonify({"error": "Missing token"}), 401

    token = auth_header.split(' ')[1] if ' ' in auth_header else auth_header

    try:
        decoded = jwt.decode(token, options={"verify_signature": False})
        user_id = decoded.get('user_id')
        user = get_user_by_id(user_id)

        if not user:
            return jsonify({"error": "User not found"}), 404

        if jwt.get_unverified_header(token).get('alg') == 'none':
            if 'user_id' in session:
                record_exploit(session['user_id'], 'JWT Misconfig')

        return jsonify({"id": user[0], "username": user[1], "email": user[3]})
    except Exception as e:
        return jsonify({"error": str(e)}), 401


@app.route('/api/user/update', methods=['PUT'])
def api_update_user():
    auth_header = request.headers.get('Authorization', '')
    if not auth_header:
        return jsonify({"error": "Missing token"}), 401

    token = auth_header.split(' ')[1] if ' ' in auth_header else auth_header

    try:
        decoded = jwt.decode(token, options={"verify_signature": False})
        user_id = decoded.get('user_id')
        data = request.get_json(silent=True) or {}

        conn = sqlite3.connect('database/users.db')
        c = conn.cursor()

        set_clause = []
        values = []

        for key, value in data.items():
            if key in ['username', 'email', 'password']:
                set_clause.append(f"{key} = ?")
                values.append(value)

        if 'is_admin' in data and 'user_id' in session:
            record_exploit(session['user_id'], 'Mass Assignment')

        if not set_clause:
            conn.close()
            return jsonify({"error": "No fields to update"}), 400

        values.append(user_id)
        query = f"UPDATE users SET {', '.join(set_clause)} WHERE id = ?"
        c.execute(query, values)
        conn.commit()
        conn.close()

        return jsonify({"status": "updated"})
    except Exception as e:
        return jsonify({"error": str(e)}), 401


# =========================
# Admin panel
# =========================
@app.route('/admin')
@admin_required
def admin_panel():
    return render_template('admin.html')


@app.route('/admin/users')
@admin_required
def admin_users():
    conn = sqlite3.connect('database/users.db')
    c = conn.cursor()
    c.execute("SELECT id, username, email FROM users")
    users = c.fetchall()
    conn.close()
    return render_template('admin_users.html', users=users)


# =========================
# Scanner / logs / flags
# =========================
@app.route('/scanner')
def scanner_ui():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('scanner.html')


@app.route('/api/scan', methods=['POST'])
def scan():
    payload = request.get_json(silent=True) or {}
    target = payload.get('target', '/')

    results = {
        "target": target,
        "sqli": "Possible SQLi at /search_user and /shop",
        "xss": "Reflected XSS at /xss/reflected, Stored XSS at /xss/stored",
        "idor": "IDOR at /dashboard?user_id=",
        "cmd_inj": "Command injection at /exec_ping",
        "path_traversal": "Path traversal at /view",
        "file_upload": "Unrestricted file upload at /upload",
        "csrf": "CSRF at /change_email",
        "deserialization": "Insecure deserialization at /deserialize",
        "jwt": "JWT misconfiguration at /api/user",
        "mass_assignment": "Mass assignment at /api/user/update",
        "ssrf": "SSRF at /ssrf",
    }
    return jsonify(results)


@app.route('/logs')
@admin_required
def logs_viewer():
    try:
        with open('logs/attack.log', 'r', encoding='utf-8', errors='ignore') as f:
            logs = f.readlines()
    except Exception:
        logs = []
    return render_template('logs.html', logs=logs)


@app.route('/exploits')
def exploit_history():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = sqlite3.connect('database/flags.db')
    c = conn.cursor()
    c.execute("""
        SELECT f.name, uf.timestamp, f.points
        FROM user_flags uf
        JOIN flags f ON uf.flag_id = f.id
        WHERE uf.user_id = ?
        ORDER BY uf.timestamp DESC
    """, (session['user_id'],))
    exploits = c.fetchall()
    conn.close()

    points, level = get_user_progress(session['user_id'])
    return render_template('exploits.html', exploits=exploits, points=points, level=level)


@app.route('/submit_flag', methods=['POST'])
def submit_flag():
    if 'user' not in session:
        return redirect(url_for('login'))

    flag_text = request.form.get('flag', '')

    conn = sqlite3.connect('database/flags.db')
    c = conn.cursor()
    c.execute("SELECT id, name, points FROM flags WHERE flag = ?", (flag_text,))
    flag = c.fetchone()

    if flag:
        flag_id, name, points = flag
        c.execute("SELECT 1 FROM user_flags WHERE user_id = ? AND flag_id = ?", (session['user_id'], flag_id))
        if not c.fetchone():
            c.execute(
                "INSERT INTO user_flags (user_id, flag_id, timestamp) VALUES (?, ?, ?)",
                (session['user_id'], flag_id, datetime.datetime.now().isoformat())
            )
            c.execute("""
                INSERT INTO user_progress (user_id, points, level)
                VALUES (?, ?, 1)
                ON CONFLICT(user_id) DO UPDATE SET points = points + excluded.points
            """, (session['user_id'], points))
            conn.commit()
            conn.close()
            return f"Correct! You earned {points} points."
        conn.close()
        return "Flag already submitted."

    conn.close()
    return "Incorrect flag."


# =========================
# Extra utility routes
# =========================
@app.route('/robots.txt')
def robots():
    response = make_response("User-agent: *\nDisallow: /backup\nDisallow: /debug\n")
    response.headers["Content-Type"] = "text/plain"
    return response


@app.route('/backup/')
def backup():
    return "This is a backup directory with source code: <a href='/backup/app.py.bak'>app.py.bak</a>"


@app.route('/backup/app.py.bak')
def backup_file():
    return send_from_directory('.', 'app.py')


@app.route('/scripts/<filename>')
def serve_script(filename):
    return send_from_directory('scripts', filename)


# =========================
# Main
# =========================
#if __name__ == '__main__':
#    app.run(host='0.0.0.0', port=5000)


if __name__ == "__main__":
    print("[+] Starting vulnerable lab server...")
    print("[+] Open: http://127.0.0.1:5000")
    app.run(debug=False, host="0.0.0.0", port=5000)

