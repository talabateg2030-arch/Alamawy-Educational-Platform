import os, sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get('DATABASE_PATH', os.path.join(BASE_DIR, 'almawy.db'))
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-secret-before-production')


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'owner'
        );
        CREATE TABLE IF NOT EXISTS stages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stage_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            FOREIGN KEY(stage_id) REFERENCES stages(id)
        );
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            a TEXT NOT NULL, b TEXT NOT NULL, c TEXT NOT NULL, d TEXT NOT NULL,
            correct TEXT NOT NULL,
            difficulty TEXT NOT NULL DEFAULT 'متوسط',
            FOREIGN KEY(subject_id) REFERENCES subjects(id)
        );
        ''')


def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapped


@app.route('/')
def home():
    with db() as con:
        counts = {
            'stages': con.execute('SELECT COUNT(*) FROM stages').fetchone()[0],
            'subjects': con.execute('SELECT COUNT(*) FROM subjects').fetchone()[0],
            'questions': con.execute('SELECT COUNT(*) FROM questions').fetchone()[0],
        }
    return render_template('home.html', counts=counts)


@app.route('/setup', methods=['GET', 'POST'])
def setup():
    with db() as con:
        exists = con.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if exists:
        return redirect(url_for('login'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or len(password) < 8:
            flash('اكتب اسم مستخدم وكلمة مرور لا تقل عن 8 أحرف.')
        else:
            with db() as con:
                con.execute('INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',
                            (username, generate_password_hash(password), 'owner'))
            return redirect(url_for('login'))
    return render_template('setup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        with db() as con:
            user = con.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('admin'))
        flash('بيانات الدخول غير صحيحة.')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


@app.route('/admin')
@login_required
def admin():
    with db() as con:
        stages = con.execute('SELECT * FROM stages ORDER BY id DESC').fetchall()
        subjects = con.execute('SELECT subjects.*, stages.name AS stage_name FROM subjects JOIN stages ON stages.id=subjects.stage_id ORDER BY subjects.id DESC').fetchall()
        questions_count = con.execute('SELECT COUNT(*) FROM questions').fetchone()[0]
    return render_template('admin.html', stages=stages, subjects=subjects, questions_count=questions_count)


@app.route('/stages/add', methods=['POST'])
@login_required
def add_stage():
    name = request.form.get('name', '').strip()
    if name:
        with db() as con:
            con.execute('INSERT INTO stages(name) VALUES(?)', (name,))
        flash('تمت إضافة المرحلة التعليمية.')
    return redirect(url_for('admin'))


@app.route('/subjects/add', methods=['POST'])
@login_required
def add_subject():
    name = request.form.get('name', '').strip()
    stage_id = request.form.get('stage_id', type=int)
    if name and stage_id:
        with db() as con:
            con.execute('INSERT INTO subjects(stage_id,name) VALUES(?,?)', (stage_id, name))
        flash('تمت إضافة المادة.')
    return redirect(url_for('admin'))


@app.route('/questions', methods=['GET', 'POST'])
@login_required
def questions():
    with db() as con:
        subjects = con.execute('SELECT * FROM subjects ORDER BY name').fetchall()
        if request.method == 'POST':
            data = [request.form.get(k, '').strip() for k in ['question','a','b','c','d','correct','difficulty']]
            subject_id = request.form.get('subject_id', type=int)
            if subject_id and all(data[:6]):
                con.execute('INSERT INTO questions(subject_id,question,a,b,c,d,correct,difficulty) VALUES(?,?,?,?,?,?,?,?)',
                            (subject_id, *data))
                flash('تم حفظ السؤال في بنك الأسئلة.')
                return redirect(url_for('questions'))
            flash('أكمل بيانات السؤال والاختيارات والإجابة الصحيحة.')
        rows = con.execute('SELECT questions.*, subjects.name AS subject_name FROM questions JOIN subjects ON subjects.id=questions.subject_id ORDER BY questions.id DESC').fetchall()
    return render_template('questions.html', subjects=subjects, questions=rows)


@app.route('/health')
def health():
    return {'status': 'ok', 'application': 'منصة العماوى التعليمية'}


init_db()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
