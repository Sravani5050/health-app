from flask import Flask, request, jsonify, render_template
import sqlite3
import os
import re
from datetime import datetime

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), 'health.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS patients (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name   TEXT NOT NULL,
                dob         TEXT NOT NULL,
                email       TEXT NOT NULL UNIQUE,
                glucose     REAL NOT NULL,
                haemoglobin REAL NOT NULL,
                cholesterol REAL NOT NULL,
                remarks     TEXT DEFAULT '',
                created_at  TEXT DEFAULT (datetime('now'))
            )
        ''')
        conn.commit()

def validate_patient(data):
    errors = []
    for f in ['full_name','dob','email','glucose','haemoglobin','cholesterol']:
        if not data.get(f) or str(data[f]).strip() == '':
            errors.append(f'{f} is required')
    if errors:
        return errors
    if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', data['email']):
        errors.append('Invalid email address')
    try:
        dob = datetime.strptime(data['dob'], '%Y-%m-%d')
        if dob >= datetime.now():
            errors.append('Date of birth cannot be a future date')
    except ValueError:
        errors.append('Invalid date of birth')
    for f in ['glucose','haemoglobin','cholesterol']:
        try:
            if float(data[f]) < 0:
                errors.append(f'{f} must be positive')
        except:
            errors.append(f'{f} must be numeric')
    return errors

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/patients', methods=['GET'])
def list_patients():
    with get_db() as conn:
        rows = conn.execute('SELECT * FROM patients ORDER BY created_at DESC').fetchall()
    return jsonify([dict(r) for r in rows])

@app.route('/api/patients', methods=['POST'])
def create_patient():
    data = request.get_json(force=True)
    errors = validate_patient(data)
    if errors:
        return jsonify({'errors': errors}), 400
    try:
        with get_db() as conn:
            cur = conn.execute('''
                INSERT INTO patients (full_name,dob,email,glucose,haemoglobin,cholesterol,remarks)
                VALUES (?,?,?,?,?,?,?)
            ''', (data['full_name'], data['dob'], data['email'],
                  float(data['glucose']), float(data['haemoglobin']),
                  float(data['cholesterol']), data.get('remarks','')))
            conn.commit()
            row = conn.execute('SELECT * FROM patients WHERE id=?', (cur.lastrowid,)).fetchone()
        return jsonify(dict(row)), 201
    except sqlite3.IntegrityError:
        return jsonify({'errors': ['Email already exists']}), 409

@app.route('/api/patients/<int:pid>', methods=['PUT'])
def update_patient(pid):
    data = request.get_json(force=True)
    errors = validate_patient(data)
    if errors:
        return jsonify({'errors': errors}), 400
    with get_db() as conn:
        row = conn.execute('SELECT * FROM patients WHERE id=?', (pid,)).fetchone()
        if not row:
            return jsonify({'error': 'Not found'}), 404
        conn.execute('''
            UPDATE patients SET full_name=?,dob=?,email=?,glucose=?,
            haemoglobin=?,cholesterol=?,remarks=? WHERE id=?
        ''', (data['full_name'], data['dob'], data['email'],
              float(data['glucose']), float(data['haemoglobin']),
              float(data['cholesterol']), data.get('remarks',''), pid))
        conn.commit()
        updated = conn.execute('SELECT * FROM patients WHERE id=?', (pid,)).fetchone()
    return jsonify(dict(updated))

@app.route('/api/patients/<int:pid>', methods=['DELETE'])
def delete_patient(pid):
    with get_db() as conn:
        row = conn.execute('SELECT * FROM patients WHERE id=?', (pid,)).fetchone()
        if not row:
            return jsonify({'error': 'Not found'}), 404
        conn.execute('DELETE FROM patients WHERE id=?', (pid,))
        conn.commit()
    return jsonify({'message': 'Deleted'})

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)