"""
ReuniteAI – Missing Person & Family Reunification Portal
BCA Final Year Project Prototype
Technologies: Python Flask, SQLite, HTML5, CSS3, Bootstrap 5, RapidFuzz
"""

import os
import sqlite3
import uuid
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash
from rapidfuzz import fuzz

# -------------------------------------------------------------
# Configuration & Setup
# -------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, 'database.db')
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

app = Flask(__name__)
app.config['SECRET_KEY'] = 'reuniteai-bca-prototype-secret-key-2026'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB max upload

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# -------------------------------------------------------------
# Database Helper Functions
# -------------------------------------------------------------
def get_db_connection():
    """Returns a SQLite connection with row access by column name."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(seed_samples=False):
    """
    Initializes the database schema.
    Only seeds initial sample records if seed_samples=True.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Users Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'Staff'
        )
    ''')

    # 2. Missing_Persons Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Missing_Persons (
            person_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            age INTEGER NOT NULL,
            gender TEXT NOT NULL,
            photo TEXT,
            location TEXT NOT NULL,
            person_type TEXT NOT NULL,  -- 'Missing' or 'Found'
            reported_by TEXT,
            status TEXT DEFAULT 'Active', -- 'Active', 'Reunited', 'Closed'
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 3. Matches Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Matches (
            match_id INTEGER PRIMARY KEY AUTOINCREMENT,
            missing_person_id INTEGER NOT NULL,
            found_person_id INTEGER NOT NULL,
            similarity_score REAL NOT NULL,
            verification_status TEXT DEFAULT 'Pending', -- 'Pending', 'Verified', 'Rejected'
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (missing_person_id) REFERENCES Missing_Persons(person_id),
            FOREIGN KEY (found_person_id) REFERENCES Missing_Persons(person_id)
        )
    ''')

    conn.commit()

    # Ensure default admin user exists
    cursor.execute('SELECT COUNT(*) FROM Users')
    if cursor.fetchone()[0] == 0:
        admin_pass = generate_password_hash("admin123")
        cursor.execute('''
            INSERT INTO Users (name, email, password, role)
            VALUES (?, ?, ?, ?)
        ''', ("Shelter Admin", "admin@reuniteai.org", admin_pass, "Admin"))
        conn.commit()

    # Pre-seed initial sample data only if explicitly requested
    if seed_samples:
        cursor.execute('SELECT COUNT(*) FROM Missing_Persons')
        count = cursor.fetchone()[0]

        if count == 0:
            sample_records = [
                # Missing 1
                ("Anjali Kumar", 24, "Female", None, "Meppadi, Wayanad, Kerala", "Missing", "Sunil Kumar (Father)", "Active"),
                # Found 1 (Typo: 'Anjaly', Same region)
                ("Anjaly Kumar", 24, "Female", None, "Wayanad Relief Camp #2, Kerala", "Found", "Officer Meera", "Active"),
                # Missing 2
                ("Rahul Sharma", 31, "Male", None, "Chamoli, Uttarakhand", "Missing", "Neha Sharma (Spouse)", "Active"),
                # Found 2 (Middle initial variation: 'Rahul V. Sharma', Same region)
                ("Rahul V. Sharma", 30, "Male", None, "Chamoli Community Center Shelter, Uttarakhand", "Found", "Volunteers Desk", "Active"),
                # Missing 3
                ("Mohammed Irfan", 19, "Male", None, "Silchar, Cachar, Assam", "Missing", "Farooq (Uncle)", "Active"),
                # Found 3 (Short form: 'Mohd Irfan', Same region)
                ("Mohd Irfan", 20, "Male", None, "Silchar Town Hall Camp, Assam", "Found", "Red Cross Desk", "Active"),
                # Found 4 (No match - demonstrates distinct survivor)
                ("Suresh Menon", 52, "Male", None, "Ernakulam District Camp, Kerala", "Found", "Shelter Desk", "Active"),
            ]

            cursor.executemany('''
                INSERT INTO Missing_Persons (name, age, gender, photo, location, person_type, reported_by, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', sample_records)

            conn.commit()

    conn.close()


def clear_all_records():
    """Removes all records from Missing_Persons and Matches tables."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM Matches")
    cursor.execute("DELETE FROM Missing_Persons")
    cursor.execute("DELETE FROM sqlite_sequence WHERE name IN ('Missing_Persons', 'Matches')")
    conn.commit()
    conn.close()

    # Clean up uploaded files (preserving .gitkeep or folder structure)
    if os.path.exists(UPLOAD_FOLDER):
        for f in os.listdir(UPLOAD_FOLDER):
            file_path = os.path.join(UPLOAD_FOLDER, f)
            if os.path.isfile(file_path) and not f.startswith('.'):
                try:
                    os.remove(file_path)
                except Exception:
                    pass


def allowed_file(filename):
    """Validates that uploaded file has an allowed extension."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# -------------------------------------------------------------
# AI Name & Location Matching Engine (RapidFuzz)
# -------------------------------------------------------------
def check_location_similarity(loc1, loc2):
    """
    Simple text-based location comparison.
    Tokenizes location strings (city, state, landmark) and checks
    common substrings or partial match.
    """
    if not loc1 or not loc2:
        return False
    
    # Clean and split into lowercased tokens
    tokens1 = {t.strip().lower() for t in loc1.replace(',', ' ').split() if len(t.strip()) > 3}
    tokens2 = {t.strip().lower() for t in loc2.replace(',', ' ').split() if len(t.strip()) > 3}
    
    common = tokens1.intersection(tokens2)
    if common:
        return True
    
    # RapidFuzz partial ratio for locations
    score = fuzz.partial_ratio(loc1.lower(), loc2.lower())
    return score >= 65


def compute_and_save_matches():
    """
    Uses RapidFuzz to compare all Missing persons against Found persons.
    Matches with similarity score >= 70% are inserted/updated in the Matches table.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Fetch active missing and found individuals
    cursor.execute("SELECT * FROM Missing_Persons WHERE person_type = 'Missing'")
    missing_list = cursor.fetchall()

    cursor.execute("SELECT * FROM Missing_Persons WHERE person_type = 'Found'")
    found_list = cursor.fetchall()

    for m in missing_list:
        for f in found_list:
            # Rule: Avoid matching a person against their own record
            if m['person_id'] == f['person_id']:
                continue

            # RapidFuzz comparison combining token_sort_ratio and WRatio
            # Handles spelling mistakes, token permutations, and single-token names
            # Example: "Anjali Kumar" vs "Anjaly Kumar" -> ~91.7%
            name_score = max(fuzz.token_sort_ratio(m['name'], f['name']),
                             fuzz.WRatio(m['name'], f['name']))

            # Only retain matches with similarity score 70% or higher
            if name_score >= 70.0:
                # Check if this pair is already recorded in Matches
                cursor.execute('''
                    SELECT match_id, verification_status FROM Matches 
                    WHERE missing_person_id = ? AND found_person_id = ?
                ''', (m['person_id'], f['person_id']))
                existing = cursor.fetchone()

                if existing:
                    # Update score if changed, preserving user-set verification_status
                    cursor.execute('''
                        UPDATE Matches 
                        SET similarity_score = ? 
                        WHERE match_id = ?
                    ''', (round(name_score, 1), existing['match_id']))
                else:
                    # Insert new match
                    cursor.execute('''
                        INSERT INTO Matches (missing_person_id, found_person_id, similarity_score, verification_status)
                        VALUES (?, ?, ?, 'Pending')
                    ''', (m['person_id'], f['person_id'], round(name_score, 1)))

    conn.commit()
    conn.close()


# -------------------------------------------------------------
# Routes
# -------------------------------------------------------------

@app.route('/')
def index():
    """Home Page with project dashboard and overview statistics."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM Missing_Persons WHERE person_type = 'Missing'")
    total_missing = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Missing_Persons WHERE person_type = 'Found'")
    total_found = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Matches WHERE similarity_score >= 70")
    potential_matches = cursor.fetchone()[0]

    conn.close()
    return render_template('index.html',
                           total_missing=total_missing,
                           total_found=total_found,
                           potential_matches=potential_matches)


@app.route('/missing', methods=['GET', 'POST'])
def missing():
    """Missing Person Registration Form and Instant Match Handler."""
    if request.method == 'POST':
        action = request.form.get('action', 'save')
        name = request.form.get('name', '').strip()
        age = request.form.get('age', '').strip()
        gender = request.form.get('gender', '').strip()
        location = request.form.get('location', '').strip()
        reported_by = request.form.get('reported_by', '').strip()

        # Validation
        if not name:
            flash('Please enter the person\'s name to continue.', 'error')
            return redirect(url_for('missing'))

        # If user clicked "View Matched Person (Instant Check)" based on entered info
        if action == 'instant_match':
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM Missing_Persons WHERE person_type = 'Found'")
            found_list = cursor.fetchall()
            conn.close()

            instant_matches = []
            for f in found_list:
                name_score = max(fuzz.token_sort_ratio(name, f['name']),
                                 fuzz.WRatio(name, f['name']))
                if name_score >= 70.0:
                    loc_match = check_location_similarity(location, f['location'])
                    instant_matches.append({
                        'found_id': f['person_id'],
                        'found_name': f['name'],
                        'found_age': f['age'],
                        'found_gender': f['gender'],
                        'found_location': f['location'],
                        'found_photo': f['photo'],
                        'similarity_score': round(name_score, 1),
                        'location_match': loc_match,
                        'reported_by': f['reported_by']
                    })

            # Sort highest similarity first
            instant_matches.sort(key=lambda x: x['similarity_score'], reverse=True)

            return render_template('missing.html',
                                   entered_name=name,
                                   entered_age=age,
                                   entered_gender=gender,
                                   entered_location=location,
                                   entered_reported_by=reported_by,
                                   instant_matches=instant_matches,
                                   searched=True)

        # Standard Save Action
        if not age or not gender or not location:
            flash('Please fill in all required fields (Name, Age, Gender, Location) to register.', 'error')
            return render_template('missing.html',
                                   entered_name=name,
                                   entered_age=age,
                                   entered_gender=gender,
                                   entered_location=location,
                                   entered_reported_by=reported_by)

        try:
            age_int = int(age)
            if age_int <= 0 or age_int > 120:
                raise ValueError()
        except ValueError:
            flash('Please enter a valid age between 1 and 120.', 'error')
            return render_template('missing.html',
                                   entered_name=name,
                                   entered_age=age,
                                   entered_gender=gender,
                                   entered_location=location,
                                   entered_reported_by=reported_by)

        # Secure Photo Upload Handling
        photo_filename = None
        if 'photo' in request.files:
            file = request.files['photo']
            if file and file.filename != '' and allowed_file(file.filename):
                safe_name = secure_filename(file.filename)
                unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
                photo_filename = unique_name

        # Save record to SQLite
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO Missing_Persons (name, age, gender, photo, location, person_type, reported_by, status)
            VALUES (?, ?, ?, ?, ?, 'Missing', ?, 'Active')
        ''', (name, age_int, gender, photo_filename, location, reported_by))
        new_person_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Automatically update AI matches in background
        compute_and_save_matches()

        # Check if this newly entered person has any matches
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT COUNT(*) FROM Matches 
            WHERE missing_person_id = ? AND similarity_score >= 70.0
        ''', (new_person_id,))
        match_count = cursor.fetchone()[0]
        conn.close()

        if match_count > 0:
            flash(f'Report for "{name}" registered! A potential AI match was found in the shelter database. Click "View Matched Person" below to see it.', 'success')
            return redirect(url_for('matches', missing_id=new_person_id))
        else:
            flash(f'Missing person report for "{name}" has been registered successfully! No immediate matches were found.', 'info')
            return redirect(url_for('records'))

    return render_template('missing.html')


@app.route('/found', methods=['GET', 'POST'])
def found():
    """Found Person Registration Form and Handler."""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        age = request.form.get('age', '').strip()
        gender = request.form.get('gender', '').strip()
        shelter_name = request.form.get('shelter_name', '').strip()
        shelter_location = request.form.get('shelter_location', '').strip()
        reported_by = request.form.get('reported_by', '').strip()

        # Validation
        if not name or not age or not gender or not shelter_name or not shelter_location:
            flash('Please fill in all required fields (Name, Age, Gender, Shelter Details).', 'error')
            return redirect(url_for('found'))

        try:
            age_int = int(age)
            if age_int <= 0 or age_int > 120:
                raise ValueError()
        except ValueError:
            flash('Please enter a valid age between 1 and 120.', 'error')
            return redirect(url_for('found'))

        combined_location = f"{shelter_name}, {shelter_location}"

        # Secure Photo Upload Handling
        photo_filename = None
        if 'photo' in request.files:
            file = request.files['photo']
            if file and file.filename != '' and allowed_file(file.filename):
                safe_name = secure_filename(file.filename)
                unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
                photo_filename = unique_name

        # Save record to SQLite
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO Missing_Persons (name, age, gender, photo, location, person_type, reported_by, status)
            VALUES (?, ?, ?, ?, ?, 'Found', ?, 'Active')
        ''', (name, age_int, gender, photo_filename, combined_location, reported_by))
        conn.commit()
        conn.close()

        # Automatically update AI matches
        compute_and_save_matches()

        flash(f'Found person record for "{name}" registered successfully at shelter!', 'success')
        return redirect(url_for('records'))

    return render_template('found.html')


@app.route('/records')
def records():
    """Displays all missing and found person records in clean tables with match indicators."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT 
            mp.*,
            m.match_id,
            m.similarity_score,
            m.verification_status,
            fp.name AS matched_found_name
        FROM Missing_Persons mp
        LEFT JOIN Matches m ON mp.person_id = m.missing_person_id AND m.similarity_score >= 70.0
        LEFT JOIN Missing_Persons fp ON m.found_person_id = fp.person_id
        WHERE mp.person_type = 'Missing'
        GROUP BY mp.person_id
        ORDER BY mp.created_at DESC
    ''')
    missing_records = cursor.fetchall()

    cursor.execute("SELECT * FROM Missing_Persons WHERE person_type = 'Found' ORDER BY created_at DESC")
    found_records = cursor.fetchall()

    conn.close()
    return render_template('records.html', missing_records=missing_records, found_records=found_records)


@app.route('/matches')
def matches():
    """
    Displays AI name matches with similarity score >= 70%,
    combining missing person and found person details side by side.
    Supports viewing matches based on user-entered information or specific person ID.
    """
    # Ensure fresh matches
    compute_and_save_matches()

    missing_id_filter = request.args.get('missing_id', type=int)
    search_query = request.args.get('search_name', '').strip()

    conn = get_db_connection()
    cursor = conn.cursor()

    query = '''
        SELECT 
            m.match_id,
            m.similarity_score,
            m.verification_status,
            mp.person_id AS missing_id,
            mp.name AS missing_name,
            mp.age AS missing_age,
            mp.gender AS missing_gender,
            mp.photo AS missing_photo,
            mp.location AS missing_location,
            fp.person_id AS found_id,
            fp.name AS found_name,
            fp.age AS found_age,
            fp.gender AS found_gender,
            fp.photo AS found_photo,
            fp.location AS found_location
        FROM Matches m
        JOIN Missing_Persons mp ON m.missing_person_id = mp.person_id
        JOIN Missing_Persons fp ON m.found_person_id = fp.person_id
        WHERE m.similarity_score >= 70.0
    '''
    params = []
    filtered_person_name = None

    if missing_id_filter:
        query += ' AND mp.person_id = ?'
        params.append(missing_id_filter)
        cursor.execute("SELECT name FROM Missing_Persons WHERE person_id = ?", (missing_id_filter,))
        row = cursor.fetchone()
        if row:
            filtered_person_name = row['name']
    elif search_query:
        query += ' AND (mp.name LIKE ? OR fp.name LIKE ?)'
        params.extend([f"%{search_query}%", f"%{search_query}%"])
        filtered_person_name = search_query

    query += ' ORDER BY m.similarity_score DESC, m.created_at DESC'

    cursor.execute(query, params)
    raw_matches = cursor.fetchall()
    conn.close()

    # Prepare structured match list with location similarity check
    match_items = []
    for row in raw_matches:
        has_location_match = check_location_similarity(row['missing_location'], row['found_location'])
        match_items.append({
            'match_id': row['match_id'],
            'similarity_score': row['similarity_score'],
            'verification_status': row['verification_status'],
            'location_match': has_location_match,
            'missing': {
                'id': row['missing_id'],
                'name': row['missing_name'],
                'age': row['missing_age'],
                'gender': row['missing_gender'],
                'photo': row['missing_photo'],
                'location': row['missing_location']
            },
            'found': {
                'id': row['found_id'],
                'name': row['found_name'],
                'age': row['found_age'],
                'gender': row['found_gender'],
                'photo': row['found_photo'],
                'location': row['found_location']
            }
        })

    return render_template('matches.html',
                           matches=match_items,
                           filtered_person_name=filtered_person_name,
                           missing_id_filter=missing_id_filter,
                           search_query=search_query)


@app.route('/matches/run')
def run_matching_route():
    """Manual trigger to re-compute matches."""
    compute_and_save_matches()
    flash('RapidFuzz AI Matching re-calculated across all records.', 'info')
    return redirect(url_for('matches'))


@app.route('/matches/verify/<int:match_id>', methods=['POST'])
def update_verification(match_id):
    """Updates verification status of a match (Pending, Verified, Rejected)."""
    new_status = request.form.get('status', 'Pending')
    if new_status in ['Pending', 'Verified', 'Rejected']:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE Matches SET verification_status = ? WHERE match_id = ?', (new_status, match_id))
        
        # If verified, optionally update person status to Reunited
        if new_status == 'Verified':
            cursor.execute('''
                SELECT missing_person_id, found_person_id FROM Matches WHERE match_id = ?
            ''', (match_id,))
            match_row = cursor.fetchone()
            if match_row:
                cursor.execute('UPDATE Missing_Persons SET status = ? WHERE person_id IN (?, ?)',
                               ('Reunited', match_row['missing_person_id'], match_row['found_person_id']))

        conn.commit()
        conn.close()
        flash(f'Match #M-{match_id} status updated to {new_status}.', 'success')

    return redirect(url_for('matches'))


@app.route('/clear_dataset', methods=['GET', 'POST'])
def clear_dataset_route():
    """Clears all records from Missing_Persons and Matches."""
    clear_all_records()
    flash('Dataset cleared successfully! All missing reports, shelter records, and matches have been removed.', 'success')
    return redirect(url_for('records'))


@app.route('/seed_dataset')
def seed_dataset_route():
    """Loads the pre-configured sample records for project evaluation."""
    init_db(seed_samples=True)
    compute_and_save_matches()
    flash('Demonstration sample records have been reloaded successfully!', 'info')
    return redirect(url_for('records'))


# -------------------------------------------------------------
# Application Entry Point
# -------------------------------------------------------------
if __name__ == '__main__':
    # Initialize database tables & seed data on startup
    init_db()
    # Compute initial matches
    compute_and_save_matches()
    print("=" * 60)
    print(" ReuniteAI - Disaster Missing Person Portal running!")
    print(" Open in browser: http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, port=5000)
