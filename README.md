# ReuniteAI – Missing Person & Family Reunification Portal
> **BCA Final Year Academic Project Prototype**

ReuniteAI is a lightweight, responsive web application designed to help separated families and relief shelter volunteers locate and reunite with missing members during natural disasters (floods, landslides, earthquakes).

---

## 🚀 Key Features

1. **Dashboard Home Page (`/`)**: Overview with live statistics counters (Total Missing, Total Found, Potential AI Matches) and quick action navigation.
2. **Missing Person Registration (`/missing`)**: Allows families to report missing persons with name, age, gender, photo upload, last-known location, and contact information.
3. **Found Person Registration (`/found`)**: Allows relief camp personnel to record rescued individuals with shelter name and location.
4. **Disaster Registry Records (`/records`)**: Filterable tabbed tables displaying all Missing and Found records with photos, status badges, and details.
5. **AI Name & Location Matching (`/matches`)**:
   - Uses the **RapidFuzz** library (`token_sort_ratio`) to perform fuzzy string matching on names.
   - Accurately identifies typos, alternate spellings, and token permutations (e.g., `Anjali Kumar` vs `Anjaly Kumar` at **91.7%** similarity, `Mohammed Irfan` vs `Mohd Irfan` at **83.3%**).
   - Only displays candidates meeting or exceeding the **70% similarity threshold**.
   - Integrates text-based location comparison to highlight proximity.
   - Includes verification workflow (`Verify Match` or `Dismiss`).

---

## 🛠️ Technology Stack

- **Frontend**: HTML5, CSS3, Bootstrap 5, Bootstrap Icons
- **Backend**: Python Flask 3.x
- **Database**: SQLite 3 (`database.db`)
- **AI Matching**: RapidFuzz (`rapidfuzz`)
- **IDE**: Visual Studio Code

---

## 📂 Project Structure

```text
ReuniteAI/
│
├── app.py                  # Main Flask application and matching engine
├── database.db             # SQLite database (auto-generated on startup)
├── requirements.txt        # Python library dependencies
├── test_app.py             # Automated unit tests for project evaluation
├── README.md               # Documentation and setup instructions
│
├── templates/              # HTML Templates (Jinja2)
│   ├── base.html           # Master layout with responsive navbar & footer
│   ├── index.html          # Dashboard home page
│   ├── missing.html        # Missing person report form
│   ├── found.html          # Found person shelter registry form
│   ├── records.html        # Records viewer with tabs
│   └── matches.html        # AI Matching results & verification
│
└── static/                 # Static assets
    ├── style.css           # Custom disaster-management theme CSS
    └── uploads/            # Directory storing uploaded photos
```

---

## 🗄️ Database Schema

The database `database.db` contains three tables:

1. **`Users`**:
   - `user_id` (INTEGER PRIMARY KEY)
   - `name` (TEXT)
   - `email` (TEXT UNIQUE)
   - `password` (TEXT - hashed)
   - `role` (TEXT)

2. **`Missing_Persons`**:
   - `person_id` (INTEGER PRIMARY KEY)
   - `name` (TEXT)
   - `age` (INTEGER)
   - `gender` (TEXT)
   - `photo` (TEXT)
   - `location` (TEXT)
   - `person_type` (TEXT: `'Missing'` or `'Found'`)
   - `reported_by` (TEXT)
   - `status` (TEXT: `'Active'`, `'Reunited'`, `'Closed'`)
   - `created_at` (TIMESTAMP)

3. **`Matches`**:
   - `match_id` (INTEGER PRIMARY KEY)
   - `missing_person_id` (INTEGER FK)
   - `found_person_id` (INTEGER FK)
   - `similarity_score` (REAL)
   - `verification_status` (TEXT: `'Pending'`, `'Verified'`, `'Rejected'`)
   - `created_at` (TIMESTAMP)

---

## 💻 Instructions to Run in VS Code

### Step 1: Open the Project in VS Code
1. Launch **VS Code**.
2. Click **File** > **Open Folder...** and select the project directory.

### Step 2: Open Terminal in VS Code
Open the integrated terminal with ``Ctrl + ` `` (or **Terminal** > **New Terminal**).

### Step 3: Install Required Libraries
Run the following command in the terminal:
```bash
pip install -r requirements.txt
```

### Step 4: Run the Application
Execute:
```bash
python app.py
```

You will see:
```text
============================================================
 ReuniteAI - Disaster Missing Person Portal running!
 Open in browser: http://127.0.0.1:5000
============================================================
 * Running on http://127.0.0.1:5000
```

### Step 5: Open in Browser
Open your browser and navigate to:
[http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## 🧪 Demonstration Steps for Project Guide

1. **Open the Home Page**:
   - Point out the clean blue and white disaster relief UI.
   - Show the summary statistics for Missing, Found, and Potential Matches.
2. **View AI Matches (`/matches`)**:
   - Point out pre-seeded matches:
     - *Missing:* **Anjali Kumar** &harr; *Found:* **Anjaly Kumar** (Score: **91.7%**)
     - *Missing:* **Rahul Sharma** &harr; *Found:* **Rahul V. Sharma** (Score: **88.9%**)
     - *Missing:* **Mohammed Irfan** &harr; *Found:* **Mohd Irfan** (Score: **83.3%**)
   - Mention that unrelated records like **Suresh Menon** are not matched because their similarity score is below 70%.
3. **Register a New Missing Person (`/missing`)**:
   - Enter a name (e.g. `Kavita Nair`, Age: `27`, Location: `Thrissur, Kerala`).
4. **Register a New Found Person at a Shelter (`/found`)**:
   - Enter a slightly misspelled name (e.g. `Kavitha Nair`, Age: `27`, Shelter: `Thrissur Town Hall`).
5. **View Updated Matches**:
   - Click **AI Matches** or **Refresh Matches** to see the system instantly identify the new pair with its similarity percentage!
6. **Verify Match**:
   - Click the **Verify Match** button on a match card to update its status to `Verified` and mark both records as `Reunited`.
