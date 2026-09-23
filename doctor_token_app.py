"""
Doctor Meeting / Appointment Token Generator  —  multi-user edition
--------------------------------------------------------------------
A desktop app built with Tkinter + SQLite.

Roles
  * admin        - full access to every tab (tokens, queue, doctors,
                    medicine panel for any doctor, history, user management)
  * receptionist - Issue Token + Today's Queue only
  * doctor       - Add Medicine panel only, scoped to their own patients

Default demo logins (change the passwords after first run!)
  admin          / admin123
  receptionist   / reception123
  ayesha         / doctor123   (Dr. Ayesha Khan)
  imran          / doctor123   (Dr. Imran Shah)
  sara           / doctor123   (Dr. Sara Malik)

Run:  python doctor_token_app.py
"""

import csv
import hashlib
from html import escape
import os
import secrets
import sqlite3
import tempfile
import tkinter as tk
import webbrowser
from datetime import datetime, date
from tkinter import ttk, messagebox, filedialog

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clinic.db")

STATUS_WAITING = "Waiting"
STATUS_SERVING = "Serving"
STATUS_DONE = "Done"
STATUS_SKIPPED = "Skipped"
STATUSES = [STATUS_WAITING, STATUS_SERVING, STATUS_DONE, STATUS_SKIPPED]

ROLES = ["admin", "doctor", "receptionist"]

# Starter catalog of common medicines (generic names). Admins can add, edit,
# deactivate or remove entries from the Medicines tab; doctors can still type
# any custom name that isn't in the list.
MEDICINE_CATALOG = [
    # Analgesics / Antipyretics
    ("Paracetamol", "Analgesic/Antipyretic"),
    ("Aspirin", "Analgesic/Antipyretic"),
    ("Ibuprofen", "NSAID"),
    ("Diclofenac Sodium", "NSAID"),
    ("Naproxen", "NSAID"),
    ("Mefenamic Acid", "NSAID"),
    ("Ketorolac", "NSAID"),
    ("Tramadol", "Analgesic"),
    ("Diclofenac + Paracetamol", "Analgesic (combo)"),
    # Antibiotics
    ("Amoxicillin", "Antibiotic"),
    ("Amoxicillin + Clavulanic Acid", "Antibiotic"),
    ("Azithromycin", "Antibiotic"),
    ("Ciprofloxacin", "Antibiotic"),
    ("Levofloxacin", "Antibiotic"),
    ("Metronidazole", "Antibiotic"),
    ("Cefixime", "Antibiotic"),
    ("Ceftriaxone", "Antibiotic"),
    ("Cefuroxime", "Antibiotic"),
    ("Cephradine", "Antibiotic"),
    ("Doxycycline", "Antibiotic"),
    ("Clarithromycin", "Antibiotic"),
    ("Erythromycin", "Antibiotic"),
    ("Ampicillin", "Antibiotic"),
    ("Flucloxacillin", "Antibiotic"),
    ("Clindamycin", "Antibiotic"),
    ("Co-trimoxazole", "Antibiotic"),
    ("Nitrofurantoin", "Antibiotic"),
    ("Ofloxacin", "Antibiotic"),
    ("Gentamicin", "Antibiotic"),
    ("Amoxicillin Syrup (Pediatric)", "Antibiotic"),
    # Antihistamines / Allergy
    ("Cetirizine", "Antihistamine"),
    ("Loratadine", "Antihistamine"),
    ("Fexofenadine", "Antihistamine"),
    ("Levocetirizine", "Antihistamine"),
    ("Desloratadine", "Antihistamine"),
    ("Chlorpheniramine", "Antihistamine"),
    ("Diphenhydramine", "Antihistamine"),
    ("Promethazine", "Antihistamine"),
    # Gastrointestinal
    ("Omeprazole", "PPI/Antacid"),
    ("Esomeprazole", "PPI/Antacid"),
    ("Pantoprazole", "PPI/Antacid"),
    ("Ranitidine", "Antacid"),
    ("Famotidine", "Antacid"),
    ("Antacid Suspension (Mg/Al Hydroxide)", "Antacid"),
    ("Domperidone", "Antiemetic"),
    ("Metoclopramide", "Antiemetic"),
    ("Sucralfate", "GI Protectant"),
    ("Simethicone", "Antiflatulent"),
    ("Loperamide", "Antidiarrheal"),
    ("ORS (Oral Rehydration Salts)", "Rehydration"),
    ("Dicyclomine", "Antispasmodic"),
    ("Mebeverine", "Antispasmodic"),
    # Vitamins / Supplements
    ("Vitamin C", "Vitamin/Supplement"),
    ("Vitamin D3", "Vitamin/Supplement"),
    ("Vitamin B Complex", "Vitamin/Supplement"),
    ("Vitamin B12 (Methylcobalamin)", "Vitamin/Supplement"),
    ("Folic Acid", "Vitamin/Supplement"),
    ("Iron (Ferrous Sulfate)", "Vitamin/Supplement"),
    ("Folic Acid + Iron", "Vitamin/Supplement"),
    ("Calcium Carbonate", "Vitamin/Supplement"),
    ("Zinc Sulfate", "Vitamin/Supplement"),
    ("Multivitamin", "Vitamin/Supplement"),
    ("Cod Liver Oil", "Vitamin/Supplement"),
    # Antihypertensives / Diuretics
    ("Amlodipine", "Antihypertensive"),
    ("Losartan", "Antihypertensive"),
    ("Telmisartan", "Antihypertensive"),
    ("Valsartan", "Antihypertensive"),
    ("Atenolol", "Antihypertensive"),
    ("Metoprolol", "Antihypertensive"),
    ("Bisoprolol", "Antihypertensive"),
    ("Enalapril", "Antihypertensive"),
    ("Lisinopril", "Antihypertensive"),
    ("Nifedipine", "Antihypertensive"),
    ("Hydrochlorothiazide", "Diuretic"),
    ("Furosemide", "Diuretic"),
    ("Spironolactone", "Diuretic"),
    # Diabetes
    ("Metformin", "Antidiabetic"),
    ("Glimepiride", "Antidiabetic"),
    ("Gliclazide", "Antidiabetic"),
    ("Sitagliptin", "Antidiabetic"),
    ("Vildagliptin", "Antidiabetic"),
    ("Pioglitazone", "Antidiabetic"),
    ("Insulin (Regular)", "Antidiabetic"),
    ("Insulin (NPH)", "Antidiabetic"),
    # Cardiac / Lipids
    ("Atorvastatin", "Statin"),
    ("Rosuvastatin", "Statin"),
    ("Simvastatin", "Statin"),
    ("Clopidogrel", "Antiplatelet"),
    ("Aspirin (low-dose)", "Antiplatelet"),
    ("Digoxin", "Cardiac"),
    ("Isosorbide Dinitrate", "Cardiac"),
    ("Nitroglycerin", "Cardiac"),
    # Respiratory
    ("Salbutamol", "Bronchodilator"),
    ("Budesonide", "Respiratory/Steroid"),
    ("Fluticasone", "Respiratory/Steroid"),
    ("Formoterol", "Bronchodilator"),
    ("Ipratropium Bromide", "Bronchodilator"),
    ("Montelukast", "Respiratory"),
    ("Theophylline", "Respiratory"),
    ("Ambroxol", "Cough/Mucolytic"),
    ("Bromhexine", "Cough/Mucolytic"),
    ("Guaifenesin", "Cough/Expectorant"),
    ("Dextromethorphan", "Cough Suppressant"),
    ("Paracetamol Syrup (Pediatric)", "Analgesic/Antipyretic"),
    # Steroids
    ("Prednisolone", "Steroid"),
    ("Dexamethasone", "Steroid"),
    ("Hydrocortisone", "Steroid"),
    ("Betamethasone", "Steroid"),
    ("Methylprednisolone", "Steroid"),
    # Antifungal / Antiviral
    ("Fluconazole", "Antifungal"),
    ("Clotrimazole", "Antifungal"),
    ("Ketoconazole", "Antifungal"),
    ("Terbinafine", "Antifungal"),
    ("Nystatin", "Antifungal"),
    ("Miconazole", "Antifungal"),
    ("Acyclovir", "Antiviral"),
    ("Valacyclovir", "Antiviral"),
    ("Oseltamivir", "Antiviral"),
    # Laxatives
    ("Bisacodyl", "Laxative"),
    ("Lactulose", "Laxative"),
    ("Senna", "Laxative"),
    ("Isabgol (Psyllium Husk)", "Laxative"),
    ("Docusate Sodium", "Laxative"),
    # Muscle relaxants
    ("Tizanidine", "Muscle Relaxant"),
    ("Baclofen", "Muscle Relaxant"),
    ("Orphenadrine", "Muscle Relaxant"),
    ("Eperisone", "Muscle Relaxant"),
    # CNS / Psychiatric / Neuro
    ("Sertraline", "Antidepressant"),
    ("Fluoxetine", "Antidepressant"),
    ("Escitalopram", "Antidepressant"),
    ("Amitriptyline", "Antidepressant"),
    ("Alprazolam", "Anxiolytic"),
    ("Diazepam", "Anxiolytic/Sedative"),
    ("Clonazepam", "Anxiolytic"),
    ("Zolpidem", "Sedative"),
    ("Carbamazepine", "Anticonvulsant"),
    ("Sodium Valproate", "Anticonvulsant"),
    ("Phenytoin", "Anticonvulsant"),
    ("Gabapentin", "Anticonvulsant/Neuropathic"),
    ("Pregabalin", "Anticonvulsant/Neuropathic"),
    ("Levetiracetam", "Anticonvulsant"),
    # Thyroid
    ("Levothyroxine", "Thyroid"),
    ("Carbimazole", "Thyroid"),
    ("Methimazole", "Thyroid"),
    # Contraceptives
    ("Combined Oral Contraceptive Pill", "Contraceptive"),
    ("Progesterone-only Pill", "Contraceptive"),
    ("Medroxyprogesterone Injection", "Contraceptive"),
    # Dermatology (topical)
    ("Betamethasone Cream", "Topical/Dermatology"),
    ("Clotrimazole Cream", "Topical/Dermatology"),
    ("Mupirocin Ointment", "Topical/Dermatology"),
    ("Calamine Lotion", "Topical/Dermatology"),
    ("Benzoyl Peroxide", "Topical/Dermatology"),
    ("Hydroquinone Cream", "Topical/Dermatology"),
    ("Permethrin Cream", "Topical/Dermatology"),
    ("Silver Sulfadiazine", "Topical/Dermatology"),
    # Eye / Ear / Nose
    ("Chloramphenicol Eye Drops", "Ophthalmic"),
    ("Ciprofloxacin Eye Drops", "Ophthalmic"),
    ("Timolol Eye Drops", "Ophthalmic"),
    ("Artificial Tears", "Ophthalmic"),
    ("Sodium Chloride Eye Drops", "Ophthalmic"),
    ("Xylometazoline Nasal Drops", "ENT"),
    ("Oxymetazoline Nasal Spray", "ENT"),
    ("Saline Nasal Spray", "ENT"),
    ("Framycetin Ear Drops", "ENT"),
    # Vaccines / Misc
    ("Tetanus Toxoid", "Vaccine"),
    ("Rabies Vaccine", "Vaccine"),
]


def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(8)
    digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return digest, salt


# --------------------------------------------------------------------------
# Database layer
# --------------------------------------------------------------------------
class Database:
    def __init__(self, path=DB_FILE):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.create_tables()
        self.migrate()
        self.seed_doctors()
        self.seed_users()
        self.seed_medicines()

    def create_tables(self):
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS doctors (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                name           TEXT    NOT NULL UNIQUE,
                specialization TEXT    NOT NULL DEFAULT 'General',
                room           TEXT    DEFAULT '',
                active         INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS tokens (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                token_no      INTEGER NOT NULL,
                patient_name  TEXT    NOT NULL,
                age           INTEGER,
                gender        TEXT,
                phone         TEXT,
                doctor_id     INTEGER NOT NULL,
                visit_date    TEXT    NOT NULL,
                issued_at     TEXT    NOT NULL,
                status        TEXT    NOT NULL DEFAULT 'Waiting',
                notes         TEXT    DEFAULT '',
                FOREIGN KEY (doctor_id) REFERENCES doctors (id)
            )
            """
        )
        cur.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_token_unique
            ON tokens (doctor_id, visit_date, token_no)
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                salt          TEXT    NOT NULL,
                full_name     TEXT    NOT NULL DEFAULT '',
                role          TEXT    NOT NULL CHECK (role IN ('admin','doctor','receptionist')),
                doctor_id     INTEGER,
                active        INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (doctor_id) REFERENCES doctors (id)
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS medicines (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                name     TEXT    NOT NULL UNIQUE,
                category TEXT    DEFAULT '',
                active   INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS prescriptions (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                token_id       INTEGER NOT NULL,
                doctor_id      INTEGER NOT NULL,
                medicine_name  TEXT    NOT NULL,
                dosage         TEXT    DEFAULT '',
                frequency      TEXT    DEFAULT '',
                duration       TEXT    DEFAULT '',
                instructions   TEXT    DEFAULT '',
                created_at     TEXT    NOT NULL,
                created_by     TEXT    DEFAULT '',
                FOREIGN KEY (token_id) REFERENCES tokens (id),
                FOREIGN KEY (doctor_id) REFERENCES doctors (id)
            )
            """
        )
        self.conn.commit()

    def migrate(self):
        # Adds columns to databases created by an older version of this app.
        try:
            self.conn.execute("ALTER TABLE tokens ADD COLUMN issued_by TEXT DEFAULT ''")
            self.conn.commit()
        except sqlite3.OperationalError:
            pass

    def seed_doctors(self):
        cur = self.conn.cursor()
        if cur.execute("SELECT COUNT(*) AS c FROM doctors").fetchone()["c"] == 0:
            cur.executemany(
                "INSERT INTO doctors (name, specialization, room) VALUES (?, ?, ?)",
                [
                    ("Dr. Ayesha Khan", "General Physician", "101"),
                    ("Dr. Imran Shah", "Cardiology", "204"),
                    ("Dr. Sara Malik", "Pediatrics", "108"),
                ],
            )
            self.conn.commit()

    def seed_users(self):
        cur = self.conn.cursor()
        if cur.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] == 0:
            h, s = hash_password("admin123")
            cur.execute(
                "INSERT INTO users (username,password_hash,salt,full_name,role,doctor_id) "
                "VALUES (?,?,?,?,?,?)",
                ("admin", h, s, "Administrator", "admin", None),
            )
            h, s = hash_password("reception123")
            cur.execute(
                "INSERT INTO users (username,password_hash,salt,full_name,role,doctor_id) "
                "VALUES (?,?,?,?,?,?)",
                ("receptionist", h, s, "Front Desk", "receptionist", None),
            )
            for d in self.list_doctors(only_active=False):
                parts = d["name"].replace("Dr.", "").strip().split()
                uname = parts[0].lower() if parts else ("doctor%d" % d["id"])
                h, s = hash_password("doctor123")
                try:
                    cur.execute(
                        "INSERT INTO users (username,password_hash,salt,full_name,role,doctor_id) "
                        "VALUES (?,?,?,?,?,?)",
                        (uname, h, s, d["name"], "doctor", d["id"]),
                    )
                except sqlite3.IntegrityError:
                    pass
            self.conn.commit()

    def seed_medicines(self):
        cur = self.conn.cursor()
        if cur.execute("SELECT COUNT(*) AS c FROM medicines").fetchone()["c"] == 0:
            cur.executemany(
                "INSERT OR IGNORE INTO medicines (name, category) VALUES (?, ?)",
                MEDICINE_CATALOG,
            )
            self.conn.commit()

    # ---- authentication -----------------------------------------------------
    def authenticate_user(self, username, password):
        row = self.conn.execute(
            "SELECT * FROM users WHERE username=? AND active=1", (username,)
        ).fetchone()
        if not row:
            return None
        digest, _ = hash_password(password, row["salt"])
        if digest == row["password_hash"]:
            return row
        return None

    # ---- users ----------------------------------------------------------
    def list_users(self):
        return self.conn.execute("SELECT * FROM users ORDER BY role, username").fetchall()

    def get_user(self, user_id):
        return self.conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()

    def _active_admin_count(self, exclude_id=None):
        q = "SELECT COUNT(*) AS c FROM users WHERE role='admin' AND active=1"
        params = []
        if exclude_id:
            q += " AND id != ?"
            params.append(exclude_id)
        return self.conn.execute(q, params).fetchone()["c"]

    def add_user(self, username, password, full_name, role, doctor_id):
        h, s = hash_password(password)
        self.conn.execute(
            "INSERT INTO users (username,password_hash,salt,full_name,role,doctor_id) "
            "VALUES (?,?,?,?,?,?)",
            (username, h, s, full_name, role, doctor_id),
        )
        self.conn.commit()

    def update_user(self, user_id, username, full_name, role, doctor_id, active, new_password=None):
        existing = self.get_user(user_id)
        if existing and existing["role"] == "admin" and (role != "admin" or not active):
            if self._active_admin_count(exclude_id=user_id) == 0:
                raise ValueError("At least one active admin account must remain.")
        if new_password:
            h, s = hash_password(new_password)
            self.conn.execute(
                "UPDATE users SET username=?, full_name=?, role=?, doctor_id=?, active=?, "
                "password_hash=?, salt=? WHERE id=?",
                (username, full_name, role, doctor_id, int(active), h, s, user_id),
            )
        else:
            self.conn.execute(
                "UPDATE users SET username=?, full_name=?, role=?, doctor_id=?, active=? WHERE id=?",
                (username, full_name, role, doctor_id, int(active), user_id),
            )
        self.conn.commit()

    def delete_user(self, user_id):
        existing = self.get_user(user_id)
        if existing and existing["role"] == "admin" and self._active_admin_count(exclude_id=user_id) == 0:
            raise ValueError("At least one active admin account must remain.")
        self.conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        self.conn.commit()

    # ---- doctors ----------------------------------------------------------
    def list_doctors(self, only_active=True):
        q = "SELECT * FROM doctors"
        if only_active:
            q += " WHERE active = 1"
        q += " ORDER BY name"
        return self.conn.execute(q).fetchall()

    def get_doctor(self, doctor_id):
        return self.conn.execute("SELECT * FROM doctors WHERE id=?", (doctor_id,)).fetchone()

    def add_doctor(self, name, spec, room):
        self.conn.execute(
            "INSERT INTO doctors (name, specialization, room) VALUES (?, ?, ?)",
            (name, spec, room),
        )
        self.conn.commit()

    def update_doctor(self, doc_id, name, spec, room, active):
        self.conn.execute(
            "UPDATE doctors SET name=?, specialization=?, room=?, active=? WHERE id=?",
            (name, spec, room, int(active), doc_id),
        )
        self.conn.commit()

    def delete_doctor(self, doc_id):
        used = self.conn.execute(
            "SELECT COUNT(*) AS c FROM tokens WHERE doctor_id=?", (doc_id,)
        ).fetchone()["c"]
        if used:
            raise ValueError(
                "This doctor already has %d token(s) on record. "
                "Mark them inactive instead of deleting." % used
            )
        linked = self.conn.execute(
            "SELECT COUNT(*) AS c FROM users WHERE doctor_id=?", (doc_id,)
        ).fetchone()["c"]
        if linked:
            raise ValueError("A login is linked to this doctor. Remove that user first.")
        self.conn.execute("DELETE FROM doctors WHERE id=?", (doc_id,))
        self.conn.commit()

    # ---- tokens -----------------------------------------------------------
    def next_token_no(self, doctor_id, visit_date):
        row = self.conn.execute(
            "SELECT MAX(token_no) AS m FROM tokens WHERE doctor_id=? AND visit_date=?",
            (doctor_id, visit_date),
        ).fetchone()
        return (row["m"] or 0) + 1

    def create_token(self, patient, age, gender, phone, doctor_id, notes, issued_by=""):
        today = date.today().isoformat()
        # Retry guards against two windows issuing the same number at once.
        for _ in range(5):
            token_no = self.next_token_no(doctor_id, today)
            try:
                cur = self.conn.execute(
                    """INSERT INTO tokens
                       (token_no, patient_name, age, gender, phone, doctor_id,
                        visit_date, issued_at, status, notes, issued_by)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        token_no,
                        patient,
                        age,
                        gender,
                        phone,
                        doctor_id,
                        today,
                        datetime.now().strftime("%H:%M:%S"),
                        STATUS_WAITING,
                        notes,
                        issued_by,
                    ),
                )
                self.conn.commit()
                return token_no, cur.lastrowid
            except sqlite3.IntegrityError:
                continue
        raise RuntimeError("Could not allocate a token number. Please try again.")

    def tokens_for(self, visit_date, doctor_id=None, status=None):
        q = """SELECT t.*, d.name AS doctor_name, d.room
               FROM tokens t JOIN doctors d ON d.id = t.doctor_id
               WHERE t.visit_date = ?"""
        params = [visit_date]
        if doctor_id:
            q += " AND t.doctor_id = ?"
            params.append(doctor_id)
        if status:
            q += " AND t.status = ?"
            params.append(status)
        q += " ORDER BY d.name, t.token_no"
        return self.conn.execute(q, params).fetchall()

    def token_by_id(self, token_id):
        return self.conn.execute(
            """SELECT t.*, d.name AS doctor_name, d.room
               FROM tokens t JOIN doctors d ON d.id = t.doctor_id
               WHERE t.id=?""",
            (token_id,),
        ).fetchone()

    def search_tokens(self, term=None, doctor_id=None, from_date=None, to_date=None):
        q = """SELECT t.*, d.name AS doctor_name, d.room
               FROM tokens t JOIN doctors d ON d.id = t.doctor_id
               WHERE 1=1"""
        params = []
        if term:
            q += " AND (t.patient_name LIKE ? OR t.phone LIKE ?)"
            params += ["%%%s%%" % term, "%%%s%%" % term]
        if doctor_id:
            q += " AND t.doctor_id = ?"
            params.append(doctor_id)
        if from_date:
            q += " AND t.visit_date >= ?"
            params.append(from_date)
        if to_date:
            q += " AND t.visit_date <= ?"
            params.append(to_date)
        q += " ORDER BY t.visit_date DESC, d.name, t.token_no"
        return self.conn.execute(q, params).fetchall()

    def set_status(self, token_id, status):
        self.conn.execute("UPDATE tokens SET status=? WHERE id=?", (status, token_id))
        self.conn.commit()

    def delete_token(self, token_id):
        self.conn.execute("DELETE FROM prescriptions WHERE token_id=?", (token_id,))
        self.conn.execute("DELETE FROM tokens WHERE id=?", (token_id,))
        self.conn.commit()

    def call_next(self, doctor_id, visit_date):
        """Finish whoever is being served, then promote the lowest waiting token."""
        self.conn.execute(
            "UPDATE tokens SET status=? WHERE doctor_id=? AND visit_date=? AND status=?",
            (STATUS_DONE, doctor_id, visit_date, STATUS_SERVING),
        )
        row = self.conn.execute(
            """SELECT id, token_no FROM tokens
               WHERE doctor_id=? AND visit_date=? AND status=?
               ORDER BY token_no LIMIT 1""",
            (doctor_id, visit_date, STATUS_WAITING),
        ).fetchone()
        if row:
            self.conn.execute(
                "UPDATE tokens SET status=? WHERE id=?", (STATUS_SERVING, row["id"])
            )
        self.conn.commit()
        return row["token_no"] if row else None

    def day_stats(self, visit_date, doctor_id=None):
        q = "SELECT status, COUNT(*) AS c FROM tokens WHERE visit_date=?"
        params = [visit_date]
        if doctor_id:
            q += " AND doctor_id=?"
            params.append(doctor_id)
        q += " GROUP BY status"
        counts = {s: 0 for s in STATUSES}
        for r in self.conn.execute(q, params):
            counts[r["status"]] = r["c"]
        return counts

    # ---- prescriptions ------------------------------------------------------
    def add_prescription(self, token_id, doctor_id, medicine_name, dosage, frequency,
                          duration, instructions, created_by):
        self.conn.execute(
            """INSERT INTO prescriptions
               (token_id, doctor_id, medicine_name, dosage, frequency, duration,
                instructions, created_at, created_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                token_id, doctor_id, medicine_name, dosage, frequency, duration,
                instructions, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), created_by,
            ),
        )
        self.conn.commit()

    def prescriptions_for_token(self, token_id):
        return self.conn.execute(
            "SELECT * FROM prescriptions WHERE token_id=? ORDER BY id", (token_id,)
        ).fetchall()

    def delete_prescription(self, prescription_id):
        self.conn.execute("DELETE FROM prescriptions WHERE id=?", (prescription_id,))
        self.conn.commit()

    def distinct_medicines(self):
        return [
            r["medicine_name"]
            for r in self.conn.execute(
                "SELECT DISTINCT medicine_name FROM prescriptions ORDER BY medicine_name"
            )
        ]

    # ---- medicine catalog ---------------------------------------------------
    def list_medicines(self, only_active=True, term=None):
        q = "SELECT * FROM medicines"
        conds, params = [], []
        if only_active:
            conds.append("active = 1")
        if term:
            conds.append("name LIKE ?")
            params.append("%%%s%%" % term)
        if conds:
            q += " WHERE " + " AND ".join(conds)
        q += " ORDER BY name"
        return self.conn.execute(q, params).fetchall()

    def get_medicine(self, med_id):
        return self.conn.execute("SELECT * FROM medicines WHERE id=?", (med_id,)).fetchone()

    def add_medicine(self, name, category=""):
        self.conn.execute(
            "INSERT INTO medicines (name, category) VALUES (?, ?)", (name.strip(), category.strip())
        )
        self.conn.commit()

    def update_medicine(self, med_id, name, category, active):
        self.conn.execute(
            "UPDATE medicines SET name=?, category=?, active=? WHERE id=?",
            (name.strip(), category.strip(), int(active), med_id),
        )
        self.conn.commit()

    def delete_medicine(self, med_id):
        med = self.get_medicine(med_id)
        used = 0
        if med:
            used = self.conn.execute(
                "SELECT COUNT(*) AS c FROM prescriptions WHERE medicine_name = ?", (med["name"],)
            ).fetchone()["c"]
        if used:
            raise ValueError(
                "This medicine has already been prescribed %d time(s). "
                "Mark it inactive instead of deleting." % used
            )
        self.conn.execute("DELETE FROM medicines WHERE id=?", (med_id,))
        self.conn.commit()


# --------------------------------------------------------------------------
# Login window
# --------------------------------------------------------------------------
class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Clinic Login")
        self.geometry("380x340")
        self.resizable(False, False)
        self.configure(bg="#eef2f8")

        card = tk.Frame(self, bg="white", bd=1, relief="solid")
        card.place(relx=0.5, rely=0.5, anchor="center", width=320, height=300)

        tk.Label(card, text="Clinic Token Generator", bg="white",
                 font=("Segoe UI", 15, "bold"), fg="#1d4e89").pack(pady=(22, 2))
        tk.Label(card, text="Sign in to continue", bg="white", fg="#6b7a8c").pack(pady=(0, 16))

        self.var_user = tk.StringVar()
        self.var_pass = tk.StringVar()

        tk.Label(card, text="Username", bg="white", anchor="w").pack(fill="x", padx=30)
        e1 = ttk.Entry(card, textvariable=self.var_user)
        e1.pack(fill="x", padx=30, pady=(2, 10))
        tk.Label(card, text="Password", bg="white", anchor="w").pack(fill="x", padx=30)
        e2 = ttk.Entry(card, textvariable=self.var_pass, show="*")
        e2.pack(fill="x", padx=30, pady=(2, 14))

        self.err = tk.Label(card, text="", bg="white", fg="#c0392b", font=("Segoe UI", 9))
        self.err.pack()

        ttk.Button(card, text="Login", command=self.try_login).pack(pady=(6, 10))

        e1.focus_set()
        e1.bind("<Return>", lambda e: e2.focus_set())
        e2.bind("<Return>", lambda e: self.try_login())

    def try_login(self):
        username = self.var_user.get().strip()
        password = self.var_pass.get()
        if not username or not password:
            self.err.config(text="Enter both username and password.")
            return
        db = Database()
        user = db.authenticate_user(username, password)
        db.conn.close()
        if not user:
            self.err.config(text="Invalid username or password.")
            self.var_pass.set("")
            return
        self.destroy()
        TokenApp(dict(user)).mainloop()


# --------------------------------------------------------------------------
# Main application
# --------------------------------------------------------------------------
class TokenApp(tk.Tk):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.role = user["role"]
        self._clock_job = None
        self.title("Clinic Token Generator")
        self.geometry("1050x660")
        self.minsize(900, 580)
        self.db = Database()

        self._setup_style()
        self.build_header()

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=10, pady=10)

        if self.role in ("admin", "receptionist"):
            self.tab_new = ttk.Frame(self.nb)
            self.tab_queue = ttk.Frame(self.nb)
            self.tab_prescription_print = ttk.Frame(self.nb)
            self.nb.add(self.tab_new, text="  Issue Token  ")
            self.nb.add(self.tab_queue, text="  Today's Queue  ")
            self.nb.add(self.tab_prescription_print, text="  Prescription Print  ")
        if self.role in ("admin", "doctor"):
            self.tab_meds = ttk.Frame(self.nb)
            self.nb.add(self.tab_meds, text="  Add Medicine  ")
        if self.role == "admin":
            self.tab_doctors = ttk.Frame(self.nb)
            self.tab_catalog = ttk.Frame(self.nb)
            self.tab_history = ttk.Frame(self.nb)
            self.tab_users = ttk.Frame(self.nb)
            self.nb.add(self.tab_doctors, text="  Doctors  ")
            self.nb.add(self.tab_catalog, text="  Medicines  ")
            self.nb.add(self.tab_history, text="  History  ")
            self.nb.add(self.tab_users, text="  Users  ")

        if hasattr(self, "tab_new"):
            self.build_new_tab()
        if hasattr(self, "tab_queue"):
            self.build_queue_tab()
        if hasattr(self, "tab_prescription_print"):
            self.build_prescription_print_tab()
        if hasattr(self, "tab_meds"):
            self.build_medicine_tab()
        if hasattr(self, "tab_doctors"):
            self.build_doctors_tab()
        if hasattr(self, "tab_catalog"):
            self.build_catalog_tab()
        if hasattr(self, "tab_history"):
            self.build_history_tab()
        if hasattr(self, "tab_users"):
            self.build_users_tab()

        self.status_bar = tk.Label(
            self, text="Ready", anchor="w", bd=1, relief="sunken", padx=8
        )
        self.status_bar.pack(fill="x", side="bottom")

        self.refresh_doctor_lists()
        if hasattr(self, "tab_queue"):
            self.refresh_queue()
        if hasattr(self, "tab_prescription_print"):
            self.refresh_prescription_print()
        if hasattr(self, "tab_meds"):
            self.refresh_med_patients()
            self.refresh_medicine_combo()

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---- chrome -------------------------------------------------------------
    def _setup_style(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("TNotebook.Tab", padding=(14, 8))

    def build_header(self):
        header = tk.Frame(self, bg="#1d4e89", height=60)
        header.pack(fill="x")
        tk.Label(
            header, text="Clinic Token Generator", bg="#1d4e89", fg="white",
            font=("Segoe UI", 16, "bold"),
        ).pack(side="left", padx=18, pady=12)

        user_frame = tk.Frame(header, bg="#1d4e89")
        user_frame.pack(side="right", padx=18)
        ttk.Button(user_frame, text="Logout", command=self.logout).pack(side="right")
        who = self.user["full_name"] or self.user["username"]
        tk.Label(
            user_frame, text="%s  ·  %s" % (who, self.role.title()),
            bg="#1d4e89", fg="white", font=("Segoe UI", 10, "bold"),
        ).pack(side="right", padx=12)

        self.clock = tk.Label(header, bg="#1d4e89", fg="#d7e3f4", font=("Segoe UI", 11))
        self.clock.pack(side="right", padx=18)
        self._tick()

    def _tick(self):
        if not self.winfo_exists():
            return
        self.clock.config(text=datetime.now().strftime("%A, %d %b %Y   %H:%M:%S"))
        self._clock_job = self.after(1000, self._tick)

    def _stop_clock(self):
        if self._clock_job is not None:
            try:
                self.after_cancel(self._clock_job)
            except tk.TclError:
                pass
            self._clock_job = None

    def say(self, msg):
        self.status_bar.config(text=msg)

    def logout(self):
        if not messagebox.askyesno("Logout", "Log out of the current session?"):
            return
        self._stop_clock()
        self.db.conn.close()
        self.destroy()
        LoginWindow().mainloop()

    def doctor_id_from_combo(self, combo, mapping):
        label = combo.get()
        return mapping.get(label)

    # ---- tab: issue token ----------------------------------------------
    def build_new_tab(self):
        wrap = ttk.Frame(self.tab_new, padding=20)
        wrap.pack(fill="both", expand=True)

        form = ttk.LabelFrame(wrap, text="Patient details", padding=16)
        form.pack(side="left", fill="both", expand=True)

        self.var_name = tk.StringVar()
        self.var_age = tk.StringVar()
        self.var_gender = tk.StringVar(value="Male")
        self.var_phone = tk.StringVar()
        self.var_doctor = tk.StringVar()

        def row(r, label, widget):
            ttk.Label(form, text=label).grid(row=r, column=0, sticky="w", pady=7, padx=(0, 12))
            widget.grid(row=r, column=1, sticky="ew", pady=7)

        form.columnconfigure(1, weight=1)

        self.e_name = ttk.Entry(form, textvariable=self.var_name, font=("Segoe UI", 11))
        row(0, "Patient name *", self.e_name)
        row(1, "Age", ttk.Entry(form, textvariable=self.var_age))
        row(
            2, "Gender",
            ttk.Combobox(form, textvariable=self.var_gender,
                         values=["Male", "Female", "Other"], state="readonly"),
        )
        row(3, "Phone", ttk.Entry(form, textvariable=self.var_phone))
        self.cmb_doctor = ttk.Combobox(form, textvariable=self.var_doctor, state="readonly")
        row(4, "Doctor *", self.cmb_doctor)

        ttk.Label(form, text="Notes").grid(row=5, column=0, sticky="nw", pady=7)
        self.txt_notes = tk.Text(form, height=4, width=30, font=("Segoe UI", 10))
        self.txt_notes.grid(row=5, column=1, sticky="ew", pady=7)

        btns = ttk.Frame(form)
        btns.grid(row=6, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(btns, text="Clear", command=self.clear_form).pack(side="left", padx=6)
        ttk.Button(btns, text="Generate Token", command=self.generate_token).pack(side="left")

        self.e_name.bind("<Return>", lambda e: self.generate_token())

        card = tk.Frame(wrap, bg="#f3f6fb", bd=1, relief="solid", width=320)
        card.pack(side="right", fill="y", padx=(20, 0))
        card.pack_propagate(False)
        tk.Label(
            card, text="LAST ISSUED TOKEN", bg="#f3f6fb", fg="#5b6b80",
            font=("Segoe UI", 10, "bold"),
        ).pack(pady=(24, 6))
        self.lbl_token = tk.Label(
            card, text="--", bg="#f3f6fb", fg="#1d4e89", font=("Segoe UI", 64, "bold")
        )
        self.lbl_token.pack()
        self.lbl_slip = tk.Label(
            card, text="No token issued yet", bg="#f3f6fb", fg="#33475b",
            font=("Segoe UI", 10), justify="center", wraplength=280,
        )
        self.lbl_slip.pack(pady=14)
        ttk.Button(card, text="Print Token", command=self.print_last_token).pack(pady=6)
        ttk.Button(card, text="Save slip as text file", command=self.save_slip).pack(pady=6)
        self.last_slip_text = None
        self.last_token_id = None

    def clear_form(self):
        self.var_name.set("")
        self.var_age.set("")
        self.var_gender.set("Male")
        self.var_phone.set("")
        self.txt_notes.delete("1.0", "end")
        self.e_name.focus_set()

    def generate_token(self):
        name = self.var_name.get().strip()
        if not name:
            messagebox.showwarning("Missing name", "Please enter the patient's name.")
            self.e_name.focus_set()
            return

        doc_id = self.doctor_id_from_combo(self.cmb_doctor, self.doctor_map)
        if not doc_id:
            messagebox.showwarning("Missing doctor", "Please select a doctor.")
            return

        age_text = self.var_age.get().strip()
        age = None
        if age_text:
            if not age_text.isdigit() or not (0 < int(age_text) < 130):
                messagebox.showwarning("Invalid age", "Age must be a number between 1 and 129.")
                return
            age = int(age_text)

        phone = self.var_phone.get().strip()
        notes = self.txt_notes.get("1.0", "end").strip()

        try:
            token_no, token_id = self.db.create_token(
                name, age, self.var_gender.get(), phone, doc_id, notes, self.user["username"]
            )
        except Exception as exc:
            messagebox.showerror("Database error", str(exc))
            return

        doctor = self.var_doctor.get()
        self.last_token_id = token_id
        self.lbl_token.config(text=str(token_no))
        waiting = self.db.day_stats(date.today().isoformat(), doc_id)[STATUS_WAITING]
        self.lbl_slip.config(
            text="%s\n%s\n%s\nPatients ahead: %d"
            % (name, doctor, datetime.now().strftime("%d %b %Y  %H:%M"), max(waiting - 1, 0))
        )
        self.last_slip_text = (
            "================================\n"
            "        CLINIC TOKEN SLIP       \n"
            "================================\n"
            "Token No : %d\n"
            "Patient  : %s\n"
            "Age/Sex  : %s / %s\n"
            "Phone    : %s\n"
            "Doctor   : %s\n"
            "Date     : %s\n"
            "Time     : %s\n"
            "Ahead    : %d patient(s)\n"
            "================================\n"
            % (
                token_no, name, age or "-", self.var_gender.get(), phone or "-",
                doctor, date.today().isoformat(),
                datetime.now().strftime("%H:%M"), max(waiting - 1, 0),
            )
        )
        self.say("Token %d issued to %s for %s" % (token_no, name, doctor))
        self.clear_form()
        self.refresh_queue()
        if hasattr(self, "tab_prescription_print"):
            self.refresh_prescription_print()
        if hasattr(self, "tab_meds"):
            self.refresh_med_patients()

    def save_slip(self):
        if not self.last_slip_text:
            messagebox.showinfo("Nothing to save", "Generate a token first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text file", "*.txt")],
            initialfile="token_slip.txt",
        )
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.last_slip_text)
            self.say("Slip saved to %s" % path)

    def print_last_token(self):
        if not self.last_token_id:
            messagebox.showinfo("Nothing to print", "Generate a token first.")
            return
        self.print_token(self.last_token_id)

    def print_selected_token(self):
        token_id = self.selected_token_id()
        if token_id:
            self.print_token(token_id)

    def print_token(self, token_id):
        token = self.db.token_by_id(token_id)
        if not token:
            messagebox.showerror("Print failed", "The selected token no longer exists.")
            return

        html = """<!doctype html>
<html><head><meta charset="utf-8"><title>Token #%s</title>
<style>
@page { margin: 14mm; }
body { font-family: Segoe UI, Arial, sans-serif; color: #263746; text-align: center; }
.slip { border: 3px solid #1d4e89; border-radius: 12px; margin: auto; max-width: 520px; padding: 24px; }
.clinic { color: #1d4e89; font-size: 22px; font-weight: bold; }
.caption { color: #6b7a8c; font-size: 12px; margin-top: 4px; }
.token { color: #c0392b; font-size: 76px; font-weight: bold; margin: 20px 0 8px; }
.patient { background: #f2f6fa; border-left: 5px solid #1d4e89; font-size: 18px; padding: 12px; text-align: left; }
table { border-collapse: collapse; margin-top: 18px; width: 100%%; }
td { border-bottom: 1px solid #d7e3f0; padding: 8px; text-align: left; }
td:first-child { color: #6b7a8c; font-weight: bold; width: 38%%; }
.footer { color: #6b7a8c; font-size: 11px; margin-top: 20px; }
</style></head><body>
<div class="slip">
<div class="clinic">CLINIC TOKEN SLIP</div>
<div class="caption">Doctor Meeting / Appointment Token Generator</div>
<div class="token">#%s</div>
<div class="patient"><strong>Patient:</strong> %s</div>
<table>
<tr><td>Doctor</td><td>%s</td></tr>
<tr><td>Visit date</td><td>%s</td></tr>
<tr><td>Issued time</td><td>%s</td></tr>
<tr><td>Status</td><td>%s</td></tr>
</table>
<div class="footer">Please wait for your token number to be called.</div>
</div>
</body></html>""" % (
            escape(str(token["token_no"])), escape(str(token["token_no"])),
            escape(token["patient_name"]), escape(token["doctor_name"]),
            escape(token["visit_date"]), escape(token["issued_at"]),
            escape(token["status"]),
        )

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".html", prefix="token_", delete=False, encoding="utf-8"
        ) as fh:
            fh.write(html)
            path = fh.name

        try:
            os.startfile(path, "print")
            self.say("Token #%s sent to the default printer" % token["token_no"])
        except (OSError, AttributeError) as exc:
            try:
                webbrowser.open("file:///" + os.path.abspath(path).replace("\\", "/"))
                messagebox.showinfo(
                    "Print Preview",
                    "Direct printing is unavailable. The token opened in your browser; "
                    "press Ctrl+P to print."
                )
            except Exception as preview_exc:
                messagebox.showerror(
                    "Print failed",
                    "Could not open the printer or print preview:\n%s\n%s"
                    % (exc, preview_exc)
                )

    # ---- tab: queue -----------------------------------------------------
    def build_queue_tab(self):
        top = ttk.Frame(self.tab_queue, padding=(14, 12))
        top.pack(fill="x")

        ttk.Label(top, text="Doctor:").pack(side="left")
        self.var_qdoctor = tk.StringVar()
        self.cmb_qdoctor = ttk.Combobox(
            top, textvariable=self.var_qdoctor, state="readonly", width=32
        )
        self.cmb_qdoctor.pack(side="left", padx=8)
        self.cmb_qdoctor.bind("<<ComboboxSelected>>", lambda e: self.refresh_queue())

        ttk.Button(top, text="Call Next", command=self.call_next).pack(side="left", padx=4)
        ttk.Button(top, text="Print Token", command=self.print_selected_token).pack(side="left", padx=4)
        ttk.Button(top, text="Mark Done", command=lambda: self.change_status(STATUS_DONE)).pack(side="left", padx=4)
        ttk.Button(top, text="Skip", command=lambda: self.change_status(STATUS_SKIPPED)).pack(side="left", padx=4)
        ttk.Button(top, text="Re-queue", command=lambda: self.change_status(STATUS_WAITING)).pack(side="left", padx=4)
        ttk.Button(top, text="Delete", command=self.delete_selected).pack(side="left", padx=4)
        ttk.Button(top, text="Export CSV", command=self.export_today).pack(side="right")
        ttk.Button(top, text="Refresh", command=self.refresh_queue).pack(side="right", padx=6)

        self.lbl_stats = ttk.Label(self.tab_queue, text="", font=("Segoe UI", 10, "bold"))
        self.lbl_stats.pack(anchor="w", padx=16)

        cols = ("token", "patient", "age", "gender", "phone", "doctor", "time", "status")
        self.tree = self._make_tree(self.tab_queue, cols)

    def _make_tree(self, parent, cols):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, padx=14, pady=10)
        tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        headings = {
            "token": ("Token", 70), "patient": ("Patient", 200), "age": ("Age", 55),
            "gender": ("Gender", 80), "phone": ("Phone", 130), "doctor": ("Doctor", 190),
            "time": ("Issued", 90), "date": ("Date", 100), "status": ("Status", 100),
        }
        for c in cols:
            text, width = headings[c]
            tree.heading(c, text=text)
            tree.column(c, width=width, anchor="center" if c != "patient" else "w")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        tree.tag_configure(STATUS_SERVING, background="#d6f5d6")
        tree.tag_configure(STATUS_DONE, foreground="#8a8a8a")
        tree.tag_configure(STATUS_SKIPPED, foreground="#c0392b")
        return tree

    def refresh_doctor_lists(self):
        docs = self.db.list_doctors()
        self.doctor_map = {}
        labels = []
        for d in docs:
            label = "%s (%s)" % (d["name"], d["specialization"])
            self.doctor_map[label] = d["id"]
            labels.append(label)

        if hasattr(self, "cmb_doctor"):
            self.cmb_doctor["values"] = labels
            if labels and self.var_doctor.get() not in labels:
                self.var_doctor.set(labels[0])

        if hasattr(self, "cmb_qdoctor"):
            q_labels = ["All doctors"] + labels
            self.cmb_qdoctor["values"] = q_labels
            if self.var_qdoctor.get() not in q_labels:
                self.var_qdoctor.set("All doctors")

        if hasattr(self, "cmb_hdoctor"):
            h_labels = ["All doctors"] + labels
            self.cmb_hdoctor["values"] = h_labels
            if self.var_hdoctor.get() not in h_labels:
                self.var_hdoctor.set("All doctors")

        if hasattr(self, "cmb_mdoctor"):
            self.cmb_mdoctor["values"] = labels
            if labels and self.var_mdoctor.get() not in labels:
                self.var_mdoctor.set(labels[0])

        if hasattr(self, "cmb_udoctor"):
            self.cmb_udoctor["values"] = labels

    def current_queue_doctor(self):
        return self.doctor_map.get(self.var_qdoctor.get())

    def refresh_queue(self):
        if not hasattr(self, "tree"):
            return
        today = date.today().isoformat()
        doc_id = self.current_queue_doctor()
        rows = self.db.tokens_for(today, doc_id)
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            self.tree.insert(
                "", "end", iid=str(r["id"]),
                values=(
                    r["token_no"], r["patient_name"], r["age"] or "-", r["gender"] or "-",
                    r["phone"] or "-", r["doctor_name"], r["issued_at"][:5], r["status"],
                ),
                tags=(r["status"],),
            )
        s = self.db.day_stats(today, doc_id)
        self.lbl_stats.config(
            text="Today  —  Total: %d    Waiting: %d    Serving: %d    Done: %d    Skipped: %d"
            % (sum(s.values()), s[STATUS_WAITING], s[STATUS_SERVING], s[STATUS_DONE], s[STATUS_SKIPPED])
        )

    def selected_token_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Select a token from the list first.")
            return None
        return int(sel[0])

    def change_status(self, status):
        tid = self.selected_token_id()
        if tid:
            self.db.set_status(tid, status)
            self.refresh_queue()
            self.say("Token marked %s" % status)

    def delete_selected(self):
        tid = self.selected_token_id()
        if tid and messagebox.askyesno("Delete token", "Delete this token permanently?"):
            self.db.delete_token(tid)
            self.refresh_queue()
            self.say("Token deleted")

    def call_next(self):
        doc_id = self.current_queue_doctor()
        if not doc_id:
            messagebox.showinfo(
                "Pick a doctor", "Select a specific doctor before calling the next token."
            )
            return
        nxt = self.db.call_next(doc_id, date.today().isoformat())
        self.refresh_queue()
        if nxt:
            messagebox.showinfo("Now serving", "Now serving token number %d" % nxt)
            self.say("Now serving token %d" % nxt)
        else:
            messagebox.showinfo("Queue empty", "No patients are waiting for this doctor.")

    def export_today(self):
        rows = self.db.tokens_for(date.today().isoformat(), self.current_queue_doctor())
        if not rows:
            messagebox.showinfo("Nothing to export", "There are no tokens for today.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV file", "*.csv")],
            initialfile="tokens_%s.csv" % date.today().isoformat(),
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["Token", "Patient", "Age", "Gender", "Phone", "Doctor", "Date", "Issued", "Status", "Notes"])
            for r in rows:
                w.writerow([
                    r["token_no"], r["patient_name"], r["age"], r["gender"], r["phone"],
                    r["doctor_name"], r["visit_date"], r["issued_at"], r["status"], r["notes"],
                ])
        self.say("Exported %d rows to %s" % (len(rows), path))

    # ---- tab: prescription print (receptionist/admin) ---------------------
    def build_prescription_print_tab(self):
        wrap = ttk.Frame(self.tab_prescription_print, padding=14)
        wrap.pack(fill="both", expand=True)

        top = ttk.Frame(wrap)
        top.pack(fill="x")
        ttk.Label(
            top, text="Today's prescriptions", font=("Segoe UI", 11, "bold")
        ).pack(side="left")
        ttk.Button(top, text="Refresh", command=self.refresh_prescription_print).pack(side="right")
        ttk.Button(top, text="Save as text", command=self.save_print_prescription).pack(
            side="right", padx=6
        )
        ttk.Button(top, text="Print Prescription", command=self.print_prescription).pack(
            side="right", padx=6
        )

        content = ttk.Frame(wrap)
        content.pack(fill="both", expand=True, pady=(10, 0))
        left = ttk.Frame(content)
        left.pack(side="left", fill="both", expand=True)
        self.prescription_print_tree = ttk.Treeview(
            left, columns=("token", "patient", "doctor", "status", "saved"),
            show="headings", selectmode="browse",
        )
        for column, heading, width in (
            ("token", "Token", 65), ("patient", "Patient", 180),
            ("doctor", "Doctor", 180), ("status", "Status", 90),
            ("saved", "Prescription", 100),
        ):
            self.prescription_print_tree.heading(column, text=heading)
            self.prescription_print_tree.column(column, width=width, anchor="center")
        self.prescription_print_tree.column("patient", anchor="w")
        self.prescription_print_tree.pack(fill="both", expand=True)
        self.prescription_print_tree.bind(
            "<<TreeviewSelect>>", self.load_print_prescription
        )

        preview_frame = ttk.LabelFrame(content, text="Prescription preview", padding=10)
        preview_frame.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.prescription_preview = tk.Frame(
            preview_frame, bg="white", bd=1, relief="solid"
        )
        self.prescription_preview.pack(fill="both", expand=True)
        self.preview_title = tk.Label(
            self.prescription_preview, text="PRESCRIPTION", bg="#1d4e89", fg="white",
            font=("Segoe UI", 16, "bold"), pady=10,
        )
        self.preview_title.pack(fill="x")
        self.preview_subtitle = tk.Label(
            self.prescription_preview, text="Select a patient to preview the prescription",
            bg="white", fg="#6b7a8c", font=("Segoe UI", 10), pady=14,
        )
        self.preview_subtitle.pack()
        self.preview_details = tk.Label(
            self.prescription_preview, text="", bg="white", fg="#263746",
            font=("Segoe UI", 10), justify="left", anchor="w",
        )
        self.preview_details.pack(fill="x", padx=18)
        self.preview_medicine_tree = ttk.Treeview(
            self.prescription_preview,
            columns=("medicine", "dosage", "frequency", "duration"),
            show="headings", height=8,
        )
        for column, heading, width in (
            ("medicine", "Medicine", 190), ("dosage", "Dosage", 85),
            ("frequency", "Frequency", 105), ("duration", "Duration", 85),
        ):
            self.preview_medicine_tree.heading(column, text=heading)
            self.preview_medicine_tree.column(column, width=width, anchor="w")
        self.preview_medicine_tree.pack(fill="x", padx=18, pady=(16, 6))
        self.preview_notes = tk.Label(
            self.prescription_preview, text="", bg="white", fg="#4d5d6c",
            font=("Segoe UI", 9), justify="left", anchor="w", wraplength=480,
        )
        self.preview_notes.pack(fill="x", padx=18, pady=6)
        self.preview_footer = tk.Label(
            self.prescription_preview, text="Doctor signature: __________________________",
            bg="white", fg="#263746", font=("Segoe UI", 9), anchor="e",
        )
        self.preview_footer.pack(fill="x", padx=18, pady=(18, 12))
        self._print_token_rows = {}

    def refresh_prescription_print(self):
        if not hasattr(self, "prescription_print_tree"):
            return
        self.prescription_print_tree.delete(*self.prescription_print_tree.get_children())
        self._print_token_rows = {}
        for row in self.db.tokens_for(date.today().isoformat()):
            prescriptions = self.db.prescriptions_for_token(row["id"])
            self._print_token_rows[str(row["id"])] = (row, prescriptions)
            self.prescription_print_tree.insert(
                "", "end", iid=str(row["id"]),
                values=(
                    row["token_no"], row["patient_name"], row["doctor_name"],
                    row["status"], "Yes" if prescriptions else "No",
                ),
            )

    def selected_print_prescription(self):
        selection = self.prescription_print_tree.selection()
        if not selection:
            messagebox.showinfo("No selection", "Select a patient first.")
            return None, None
        return self._print_token_rows.get(selection[0], (None, None))

    def load_print_prescription(self, _event=None):
        row, prescriptions = self.selected_print_prescription()
        if not row:
            return
        self.preview_medicine_tree.delete(*self.preview_medicine_tree.get_children())
        if not prescriptions:
            self.preview_subtitle.config(text="No prescription has been saved for this patient yet.")
            self.preview_details.config(text="")
            self.preview_notes.config(text="")
            return
        self.preview_subtitle.config(text="Clinic Prescription")
        self.preview_details.config(
            text="Patient: %s    Token: #%s\nDoctor: %s    Visit date: %s"
            % (row["patient_name"], row["token_no"], row["doctor_name"], row["visit_date"])
        )
        notes = []
        for prescription in prescriptions:
            self.preview_medicine_tree.insert(
                "", "end",
                values=(
                    prescription["medicine_name"], prescription["dosage"] or "-",
                    prescription["frequency"] or "-", prescription["duration"] or "-",
                ),
            )
            if prescription["instructions"]:
                notes.append("%s: %s" % (prescription["medicine_name"], prescription["instructions"]))
        self.preview_notes.config(text="Instructions\n" + "\n".join(notes) if notes else "")

    def save_print_prescription(self):
        row, prescriptions = self.selected_print_prescription()
        if not row or not prescriptions:
            messagebox.showinfo("Nothing to save", "This patient has no saved prescription.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text file", "*.txt")],
            initialfile="prescription_token_%d.txt" % row["token_no"],
        )
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.prescription_slip_text(row, prescriptions))
            self.say("Prescription slip saved to %s" % path)

    def print_prescription(self):
        row, prescriptions = self.selected_print_prescription()
        if not row or not prescriptions:
            messagebox.showinfo("Nothing to print", "This patient has no saved prescription.")
            return
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".html", prefix="prescription_", delete=False, encoding="utf-8"
        ) as fh:
            fh.write(self.prescription_html(row, prescriptions))
            path = fh.name
        try:
            os.startfile(path, "print")
            self.say("Prescription sent to the default printer")
        except (OSError, AttributeError) as exc:
            # Some Windows installations do not register a "print" action for HTML files.
            # Open the same generated prescription in the default browser as a reliable fallback.
            try:
                webbrowser.open("file:///" + os.path.abspath(path).replace("\\", "/"))
                messagebox.showinfo(
                    "Print Preview",
                    "Direct printing is unavailable on this computer. "
                    "The prescription was opened in your browser; press Ctrl+P to print."
                )
            except Exception as preview_exc:
                messagebox.showerror(
                    "Print failed",
                    "Could not open the printer or print preview:\n%s\n%s"
                    % (exc, preview_exc)
                )

    def prescription_html(self, token, rows):
        medicine_rows = []
        notes = []
        for row in rows:
            medicine_rows.append(
                "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                % (
                    escape(row["medicine_name"]), escape(row["dosage"] or "-"),
                    escape(row["frequency"] or "-"), escape(row["duration"] or "-"),
                )
            )
            if row["instructions"]:
                notes.append(
                    "<li><strong>%s:</strong> %s</li>"
                    % (escape(row["medicine_name"]), escape(row["instructions"]))
                )
        notes_html = "<ul>%s</ul>" % "".join(notes) if notes else "<p>No special instructions.</p>"
        return """<!doctype html>
<html><head><meta charset="utf-8"><title>Prescription - %s</title>
<style>
@page { margin: 18mm; }
body { color: #263746; font-family: Segoe UI, Arial, sans-serif; margin: 0; }
.header { border-bottom: 3px solid #1d4e89; padding-bottom: 12px; }
h1 { color: #1d4e89; font-size: 24px; letter-spacing: 1px; margin: 0; }
.subtitle { color: #6b7a8c; font-size: 12px; margin-top: 4px; }
.details { background: #f2f6fa; border-left: 4px solid #1d4e89; margin: 22px 0; padding: 12px 16px; }
.details strong { color: #1d4e89; }
table { border-collapse: collapse; font-size: 12px; width: 100%%; }
th { background: #1d4e89; color: white; text-align: left; }
th, td { border: 1px solid #cbd5df; padding: 9px 8px; }
tr:nth-child(even) { background: #f7f9fb; }
.instructions { font-size: 12px; margin-top: 22px; }
.signature { border-top: 1px solid #263746; float: right; margin-top: 70px; padding-top: 7px; text-align: center; width: 210px; }
.footer { clear: both; color: #6b7a8c; font-size: 10px; padding-top: 42px; }
</style></head><body>
<div class="header"><h1>CLINIC PRESCRIPTION</h1><div class="subtitle">Doctor Meeting / Appointment Token Generator</div></div>
<div class="details"><strong>Patient:</strong> %s<br>
<strong>Token:</strong> #%s &nbsp;&nbsp; <strong>Doctor:</strong> %s<br>
<strong>Visit date:</strong> %s</div>
<table><thead><tr><th>Medicine</th><th>Dosage</th><th>Frequency</th><th>Duration</th></tr></thead>
<tbody>%s</tbody></table>
<div class="instructions"><strong>Instructions</strong>%s</div>
<div class="signature">Doctor signature</div>
<div class="footer">Generated on %s</div>
</body></html>""" % (
            escape(token["patient_name"]), escape(token["patient_name"]),
            escape(str(token["token_no"])), escape(token["doctor_name"]),
            escape(token["visit_date"]), "".join(medicine_rows), notes_html,
            escape(datetime.now().strftime("%Y-%m-%d %H:%M")),
        )

    def prescription_slip_text(self, token, rows):
        lines = [
            "================================",
            "          PRESCRIPTION          ",
            "================================",
            "Patient : %s" % token["patient_name"],
            "Token   : %d" % token["token_no"],
            "Doctor  : %s" % token["doctor_name"],
            "Date    : %s" % token["visit_date"],
            "--------------------------------",
        ]
        for row in rows:
            lines.append(
                "%s - %s, %s, %s" % (
                    row["medicine_name"], row["dosage"] or "-",
                    row["frequency"] or "-", row["duration"] or "-",
                )
            )
            if row["instructions"]:
                lines.append("   Note: %s" % row["instructions"])
        lines.append("================================")
        return "\n".join(lines)

    # ---- tab: add medicine (doctor panel) ----------------------------------
    def build_medicine_tab(self):
        wrap = ttk.Frame(self.tab_meds, padding=14)
        wrap.pack(fill="both", expand=True)

        left = ttk.Frame(wrap)
        left.pack(side="left", fill="y")

        if self.role == "admin":
            sel = ttk.Frame(left)
            sel.pack(fill="x", pady=(0, 8))
            ttk.Label(sel, text="Doctor:").pack(side="left")
            self.var_mdoctor = tk.StringVar()
            self.cmb_mdoctor = ttk.Combobox(
                sel, textvariable=self.var_mdoctor, state="readonly", width=26
            )
            self.cmb_mdoctor.pack(side="left", padx=6)
            self.cmb_mdoctor.bind("<<ComboboxSelected>>", lambda e: self.refresh_med_patients())
        else:
            doc = self.db.get_doctor(self.user["doctor_id"]) if self.user["doctor_id"] else None
            tk.Label(
                left, text="Dr. %s" % (doc["name"].replace("Dr.", "").strip() if doc else "Unknown"),
                font=("Segoe UI", 12, "bold"),
            ).pack(anchor="w", pady=(0, 8))
            if not doc:
                ttk.Label(
                    left, text="No doctor profile is linked to your login.\nAsk an admin to link one.",
                    foreground="#c0392b",
                ).pack(anchor="w")

        ttk.Label(left, text="Today's patients", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.med_patient_tree = ttk.Treeview(
            left, columns=("token", "patient", "status"), show="headings",
            height=18, selectmode="browse",
        )
        for c, t, w in (("token", "Token", 55), ("patient", "Patient", 150), ("status", "Status", 80)):
            self.med_patient_tree.heading(c, text=t)
            self.med_patient_tree.column(c, width=w, anchor="center" if c != "patient" else "w")
        self.med_patient_tree.pack(fill="y", pady=6)
        self.med_patient_tree.bind("<<TreeviewSelect>>", self.load_patient_for_meds)
        ttk.Button(left, text="Refresh list", command=self.refresh_med_patients).pack(fill="x")

        right = ttk.LabelFrame(wrap, text="Prescription", padding=12)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))

        self.lbl_med_patient = ttk.Label(
            right, text="Select a patient from the list", font=("Segoe UI", 11, "bold")
        )
        self.lbl_med_patient.pack(anchor="w", pady=(0, 10))

        if self.role == "doctor":
            srow = ttk.Frame(right)
            srow.pack(fill="x", pady=(0, 12))
            ttk.Label(srow, text="Patient status:").pack(side="left")
            self.var_med_status = tk.StringVar()
            self.cmb_med_status = ttk.Combobox(
                srow, textvariable=self.var_med_status, state="readonly", values=STATUSES, width=14
            )
            self.cmb_med_status.pack(side="left", padx=6)
            ttk.Button(srow, text="Update Status", command=self.update_patient_status).pack(side="left")

        ttk.Label(right, text="Medicine — search and select").pack(anchor="w")
        self.var_med_search = tk.StringVar()
        e_search = ttk.Entry(right, textvariable=self.var_med_search)
        e_search.pack(fill="x", pady=(2, 2))
        e_search.bind("<KeyRelease>", self.filter_medicines)

        list_frame = ttk.Frame(right)
        list_frame.pack(fill="x")
        self.lst_med = tk.Listbox(list_frame, height=5, exportselection=False)
        med_vsb = ttk.Scrollbar(list_frame, orient="vertical", command=self.lst_med.yview)
        self.lst_med.configure(yscrollcommand=med_vsb.set)
        self.lst_med.pack(side="left", fill="x", expand=True)
        med_vsb.pack(side="left", fill="y")
        self.lst_med.bind("<<ListboxSelect>>", self.select_medicine)
        self.lst_med.bind("<Double-Button-1>", self.select_medicine)

        self.var_med_name = tk.StringVar()
        self.lbl_selected_med = ttk.Label(right, text="No medicine selected", foreground="#6b7a8c")
        self.lbl_selected_med.pack(anchor="w", pady=(4, 10))

        form = ttk.Frame(right)
        form.pack(fill="x")
        self.var_med_dose = tk.StringVar()
        self.var_med_freq = tk.StringVar()
        self.var_med_dur = tk.StringVar()
        self.var_med_inst = tk.StringVar()

        ttk.Label(form, text="Dosage").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(form, textvariable=self.var_med_dose, width=16).grid(row=0, column=1, pady=4)
        ttk.Label(form, text="Frequency").grid(row=0, column=2, sticky="w", padx=(12, 6))
        ttk.Combobox(
            form, textvariable=self.var_med_freq, width=18,
            values=["Once daily", "Twice daily", "1-0-1", "1-1-1", "Every 8 hours",
                    "Every 6 hours", "As needed"],
        ).grid(row=0, column=3, pady=4)

        ttk.Label(form, text="Duration").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(form, textvariable=self.var_med_dur, width=16).grid(row=1, column=1, pady=4)
        ttk.Label(form, text="Instructions").grid(row=1, column=2, sticky="w", padx=(12, 6))
        ttk.Entry(form, textvariable=self.var_med_inst, width=26).grid(
            row=1, column=3, sticky="ew", pady=4
        )

        ttk.Button(right, text="+ Add to prescription", command=self.add_pending_medicine).pack(
            anchor="w", pady=(6, 10)
        )

        ttk.Label(right, text="Pending items (not yet saved)").pack(anchor="w")
        self.pending_tree = ttk.Treeview(
            right, columns=("med", "dose", "freq", "dur", "inst"), show="headings", height=4
        )
        for c, t, w in (("med", "Medicine", 130), ("dose", "Dosage", 80), ("freq", "Frequency", 110),
                        ("dur", "Duration", 80), ("inst", "Instructions", 160)):
            self.pending_tree.heading(c, text=t)
            self.pending_tree.column(c, width=w)
        self.pending_tree.pack(fill="x", pady=4)
        pbtns = ttk.Frame(right)
        pbtns.pack(fill="x")
        ttk.Button(pbtns, text="Remove selected", command=self.remove_pending_medicine).pack(side="left")
        ttk.Button(pbtns, text="Save Prescription", command=self.save_prescription).pack(side="right")

        ttk.Separator(right).pack(fill="x", pady=12)
        ttk.Label(right, text="Saved prescription for this visit").pack(anchor="w")
        self.saved_tree = ttk.Treeview(
            right, columns=("med", "dose", "freq", "dur", "inst", "by"), show="headings", height=6
        )
        for c, t, w in (("med", "Medicine", 130), ("dose", "Dosage", 80), ("freq", "Frequency", 110),
                        ("dur", "Duration", 80), ("inst", "Instructions", 140), ("by", "By", 80)):
            self.saved_tree.heading(c, text=t)
            self.saved_tree.column(c, width=w)
        self.saved_tree.pack(fill="both", expand=True, pady=4)
        sbtns = ttk.Frame(right)
        sbtns.pack(fill="x")
        ttk.Button(sbtns, text="Delete selected", command=self.delete_saved_prescription).pack(side="left")
        ttk.Button(sbtns, text="Save slip as text", command=self.save_prescription_slip).pack(side="right")

        self.pending_meds = []
        self.selected_med_token = None
        self._med_rows = {}

    def current_med_doctor_id(self):
        if self.role == "admin":
            return self.doctor_map.get(self.var_mdoctor.get())
        return self.user["doctor_id"]

    def refresh_med_patients(self):
        doc_id = self.current_med_doctor_id()
        self.med_patient_tree.delete(*self.med_patient_tree.get_children())
        self._med_rows = {}
        if not doc_id:
            return
        rows = self.db.tokens_for(date.today().isoformat(), doc_id)
        for r in rows:
            self._med_rows[str(r["id"])] = r
            self.med_patient_tree.insert(
                "", "end", iid=str(r["id"]), values=(r["token_no"], r["patient_name"], r["status"])
            )

    def load_patient_for_meds(self, _event=None):
        sel = self.med_patient_tree.selection()
        if not sel:
            return
        row = self._med_rows.get(sel[0])
        if not row:
            return
        self.selected_med_token = row
        self.lbl_med_patient.config(
            text="Token #%d — %s (%s, %s)  ·  %s"
            % (row["token_no"], row["patient_name"], row["age"] or "-", row["gender"] or "-", row["status"])
        )
        if hasattr(self, "var_med_status"):
            self.var_med_status.set(row["status"])
        self.pending_meds = []
        self.pending_tree.delete(*self.pending_tree.get_children())
        self.var_med_search.set("")
        self.var_med_name.set("")
        self.lbl_selected_med.config(text="No medicine selected", foreground="#6b7a8c")
        self.refresh_medicine_combo()
        self.load_saved_prescriptions()

    def update_patient_status(self):
        if not self.selected_med_token:
            messagebox.showinfo("No patient selected", "Select a patient first.")
            return
        new_status = self.var_med_status.get()
        if not new_status:
            return
        self.db.set_status(self.selected_med_token["id"], new_status)
        self.say("%s marked as %s" % (self.selected_med_token["patient_name"], new_status))
        tid = str(self.selected_med_token["id"])
        self.refresh_med_patients()
        if tid in self._med_rows:
            self.med_patient_tree.selection_set(tid)
            self.load_patient_for_meds()

    def refresh_medicine_combo(self):
        if not hasattr(self, "lst_med"):
            return
        names = {m["name"] for m in self.db.list_medicines()}
        names.update(self.db.distinct_medicines())
        self._all_medicine_names = sorted(names)
        self.filter_medicines()

    def filter_medicines(self, _event=None):
        if not hasattr(self, "lst_med"):
            return
        term = self.var_med_search.get().strip().lower()
        names = getattr(self, "_all_medicine_names", [])
        matches = [n for n in names if term in n.lower()] if term else names
        self.lst_med.delete(0, "end")
        for n in matches[:60]:
            self.lst_med.insert("end", n)

    def select_medicine(self, _event=None):
        sel = self.lst_med.curselection()
        if not sel:
            return
        name = self.lst_med.get(sel[0])
        self.var_med_name.set(name)
        self.lbl_selected_med.config(text="Selected: %s" % name, foreground="#1d4e89")

    def add_pending_medicine(self):
        if not self.selected_med_token:
            messagebox.showinfo("No patient selected", "Select a patient from the list first.")
            return
        name = self.var_med_name.get().strip() or self.var_med_search.get().strip()
        if not name:
            messagebox.showwarning(
                "Missing medicine", "Search and select a medicine, or type a custom name."
            )
            return
        item = (
            name, self.var_med_dose.get().strip(), self.var_med_freq.get().strip(),
            self.var_med_dur.get().strip(), self.var_med_inst.get().strip(),
        )
        self.pending_meds.append(item)
        self.pending_tree.insert("", "end", values=item)
        self.var_med_name.set("")
        self.var_med_search.set("")
        self.lbl_selected_med.config(text="No medicine selected", foreground="#6b7a8c")
        self.var_med_dose.set("")
        self.var_med_freq.set("")
        self.var_med_dur.set("")
        self.var_med_inst.set("")
        self.filter_medicines()

    def remove_pending_medicine(self):
        sel = self.pending_tree.selection()
        if not sel:
            return
        idx = self.pending_tree.index(sel[0])
        self.pending_tree.delete(sel[0])
        del self.pending_meds[idx]

    def save_prescription(self):
        if not self.selected_med_token:
            messagebox.showinfo("No patient selected", "Select a patient first.")
            return
        if not self.pending_meds:
            messagebox.showinfo("Nothing to save", "Add at least one medicine first.")
            return
        doc_id = self.selected_med_token["doctor_id"]
        for name, dose, freq, dur, inst in self.pending_meds:
            self.db.add_prescription(
                self.selected_med_token["id"], doc_id, name, dose, freq, dur, inst,
                self.user["username"],
            )
        self.pending_meds = []
        self.pending_tree.delete(*self.pending_tree.get_children())
        self.load_saved_prescriptions()
        self.say("Prescription saved for %s" % self.selected_med_token["patient_name"])

    def load_saved_prescriptions(self):
        self.saved_tree.delete(*self.saved_tree.get_children())
        if not self.selected_med_token:
            return
        rows = self.db.prescriptions_for_token(self.selected_med_token["id"])
        for r in rows:
            self.saved_tree.insert(
                "", "end", iid=str(r["id"]),
                values=(r["medicine_name"], r["dosage"], r["frequency"], r["duration"],
                        r["instructions"], r["created_by"]),
            )

    def delete_saved_prescription(self):
        sel = self.saved_tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Select a saved medicine line to delete.")
            return
        if messagebox.askyesno("Delete", "Remove this medicine from the prescription?"):
            self.db.delete_prescription(int(sel[0]))
            self.load_saved_prescriptions()

    def save_prescription_slip(self):
        if not self.selected_med_token:
            return
        rows = self.db.prescriptions_for_token(self.selected_med_token["id"])
        if not rows:
            messagebox.showinfo("Nothing to save", "No saved medicines for this patient yet.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text file", "*.txt")],
            initialfile="prescription_token_%d.txt" % self.selected_med_token["token_no"],
        )
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.prescription_slip_text(self.selected_med_token, rows))
            self.say("Prescription slip saved to %s" % path)

    # ---- tab: doctors (admin only) -----------------------------------------
    def build_doctors_tab(self):
        wrap = ttk.Frame(self.tab_doctors, padding=16)
        wrap.pack(fill="both", expand=True)

        form = ttk.LabelFrame(wrap, text="Add / edit doctor", padding=14)
        form.pack(side="left", fill="y")

        self.var_dname = tk.StringVar()
        self.var_dspec = tk.StringVar(value="General Physician")
        self.var_droom = tk.StringVar()
        self.var_dactive = tk.IntVar(value=1)
        self.editing_doctor_id = None

        ttk.Label(form, text="Name").grid(row=0, column=0, sticky="w", pady=6)
        ttk.Entry(form, textvariable=self.var_dname, width=26).grid(row=0, column=1, pady=6)
        ttk.Label(form, text="Specialization").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Entry(form, textvariable=self.var_dspec, width=26).grid(row=1, column=1, pady=6)
        ttk.Label(form, text="Room").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Entry(form, textvariable=self.var_droom, width=26).grid(row=2, column=1, pady=6)
        ttk.Checkbutton(form, text="Active", variable=self.var_dactive).grid(
            row=3, column=1, sticky="w", pady=6
        )

        bar = ttk.Frame(form)
        bar.grid(row=4, column=0, columnspan=2, pady=(12, 0))
        ttk.Button(bar, text="Save", command=self.save_doctor).pack(side="left", padx=4)
        ttk.Button(bar, text="New", command=self.reset_doctor_form).pack(side="left", padx=4)
        ttk.Button(bar, text="Delete", command=self.remove_doctor).pack(side="left", padx=4)

        right = ttk.Frame(wrap)
        right.pack(side="left", fill="both", expand=True, padx=(18, 0))
        self.doc_tree = ttk.Treeview(
            right, columns=("name", "spec", "room", "active"), show="headings"
        )
        for c, t, w in (
            ("name", "Name", 200), ("spec", "Specialization", 170),
            ("room", "Room", 80), ("active", "Active", 70),
        ):
            self.doc_tree.heading(c, text=t)
            self.doc_tree.column(c, width=w, anchor="w" if c != "active" else "center")
        self.doc_tree.pack(fill="both", expand=True)
        self.doc_tree.bind("<<TreeviewSelect>>", self.load_doctor_into_form)
        self.refresh_doctor_table()

    def refresh_doctor_table(self):
        self.doc_tree.delete(*self.doc_tree.get_children())
        for d in self.db.list_doctors(only_active=False):
            self.doc_tree.insert(
                "", "end", iid=str(d["id"]),
                values=(d["name"], d["specialization"], d["room"] or "-",
                        "Yes" if d["active"] else "No"),
            )

    def reset_doctor_form(self):
        self.editing_doctor_id = None
        self.var_dname.set("")
        self.var_dspec.set("General Physician")
        self.var_droom.set("")
        self.var_dactive.set(1)

    def load_doctor_into_form(self, _event=None):
        sel = self.doc_tree.selection()
        if not sel:
            return
        vals = self.doc_tree.item(sel[0], "values")
        self.editing_doctor_id = int(sel[0])
        self.var_dname.set(vals[0])
        self.var_dspec.set(vals[1])
        self.var_droom.set("" if vals[2] == "-" else vals[2])
        self.var_dactive.set(1 if vals[3] == "Yes" else 0)

    def save_doctor(self):
        name = self.var_dname.get().strip()
        if not name:
            messagebox.showwarning("Missing name", "Enter the doctor's name.")
            return
        try:
            if self.editing_doctor_id:
                self.db.update_doctor(
                    self.editing_doctor_id, name, self.var_dspec.get().strip() or "General",
                    self.var_droom.get().strip(), self.var_dactive.get(),
                )
            else:
                self.db.add_doctor(
                    name, self.var_dspec.get().strip() or "General", self.var_droom.get().strip(),
                )
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate", "A doctor with that name already exists.")
            return
        self.reset_doctor_form()
        self.refresh_doctor_table()
        self.refresh_doctor_lists()
        if hasattr(self, "tab_queue"):
            self.refresh_queue()
        self.say("Doctor saved")

    def remove_doctor(self):
        if not self.editing_doctor_id:
            messagebox.showinfo("No selection", "Select a doctor from the list.")
            return
        if not messagebox.askyesno("Delete doctor", "Remove this doctor?"):
            return
        try:
            self.db.delete_doctor(self.editing_doctor_id)
        except ValueError as exc:
            messagebox.showwarning("Cannot delete", str(exc))
            return
        self.reset_doctor_form()
        self.refresh_doctor_table()
        self.refresh_doctor_lists()
        self.say("Doctor removed")

    # ---- tab: medicine catalog (admin only) --------------------------------
    def build_catalog_tab(self):
        wrap = ttk.Frame(self.tab_catalog, padding=16)
        wrap.pack(fill="both", expand=True)

        form = ttk.LabelFrame(wrap, text="Add / edit medicine", padding=14)
        form.pack(side="left", fill="y")

        self.var_medname = tk.StringVar()
        self.var_medcat = tk.StringVar()
        self.var_medactive = tk.IntVar(value=1)
        self.editing_medicine_id = None

        ttk.Label(form, text="Name").grid(row=0, column=0, sticky="w", pady=6)
        ttk.Entry(form, textvariable=self.var_medname, width=26).grid(row=0, column=1, pady=6)
        ttk.Label(form, text="Category").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Entry(form, textvariable=self.var_medcat, width=26).grid(row=1, column=1, pady=6)
        ttk.Checkbutton(form, text="Active", variable=self.var_medactive).grid(
            row=2, column=1, sticky="w", pady=6
        )

        bar = ttk.Frame(form)
        bar.grid(row=3, column=0, columnspan=2, pady=(12, 0))
        ttk.Button(bar, text="Save", command=self.save_medicine).pack(side="left", padx=4)
        ttk.Button(bar, text="New", command=self.reset_medicine_form).pack(side="left", padx=4)
        ttk.Button(bar, text="Delete", command=self.remove_medicine).pack(side="left", padx=4)

        right = ttk.Frame(wrap)
        right.pack(side="left", fill="both", expand=True, padx=(18, 0))

        search_row = ttk.Frame(right)
        search_row.pack(fill="x", pady=(0, 8))
        ttk.Label(search_row, text="Search:").pack(side="left")
        self.var_medsearch = tk.StringVar()
        se = ttk.Entry(search_row, textvariable=self.var_medsearch, width=30)
        se.pack(side="left", padx=6)
        se.bind("<KeyRelease>", lambda e: self.refresh_medicine_table())
        self.lbl_med_count = ttk.Label(search_row, text="")
        self.lbl_med_count.pack(side="right")

        self.med_tree = ttk.Treeview(right, columns=("name", "category", "active"), show="headings")
        for c, t, w in (("name", "Name", 220), ("category", "Category", 170), ("active", "Active", 70)):
            self.med_tree.heading(c, text=t)
            self.med_tree.column(c, width=w, anchor="w" if c != "active" else "center")
        self.med_tree.pack(fill="both", expand=True)
        self.med_tree.bind("<<TreeviewSelect>>", self.load_medicine_into_form)

        self.refresh_medicine_table()

    def refresh_medicine_table(self):
        term = self.var_medsearch.get().strip() if hasattr(self, "var_medsearch") else None
        self.med_tree.delete(*self.med_tree.get_children())
        rows = self.db.list_medicines(only_active=False, term=term or None)
        for m in rows:
            self.med_tree.insert(
                "", "end", iid=str(m["id"]),
                values=(m["name"], m["category"] or "-", "Yes" if m["active"] else "No"),
            )
        self.lbl_med_count.config(text="%d medicine(s)" % len(rows))

    def reset_medicine_form(self):
        self.editing_medicine_id = None
        self.var_medname.set("")
        self.var_medcat.set("")
        self.var_medactive.set(1)

    def load_medicine_into_form(self, _event=None):
        sel = self.med_tree.selection()
        if not sel:
            return
        vals = self.med_tree.item(sel[0], "values")
        self.editing_medicine_id = int(sel[0])
        self.var_medname.set(vals[0])
        self.var_medcat.set("" if vals[1] == "-" else vals[1])
        self.var_medactive.set(1 if vals[2] == "Yes" else 0)

    def save_medicine(self):
        name = self.var_medname.get().strip()
        if not name:
            messagebox.showwarning("Missing name", "Enter the medicine name.")
            return
        try:
            if self.editing_medicine_id:
                self.db.update_medicine(
                    self.editing_medicine_id, name, self.var_medcat.get().strip(), self.var_medactive.get()
                )
            else:
                self.db.add_medicine(name, self.var_medcat.get().strip())
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate", "That medicine is already in the catalog.")
            return
        self.reset_medicine_form()
        self.refresh_medicine_table()
        self.refresh_medicine_combo()
        self.say("Medicine saved")

    def remove_medicine(self):
        if not self.editing_medicine_id:
            messagebox.showinfo("No selection", "Select a medicine from the list.")
            return
        if not messagebox.askyesno("Delete medicine", "Remove this medicine from the catalog?"):
            return
        try:
            self.db.delete_medicine(self.editing_medicine_id)
        except ValueError as exc:
            messagebox.showwarning("Cannot delete", str(exc))
            return
        self.reset_medicine_form()
        self.refresh_medicine_table()
        self.refresh_medicine_combo()
        self.say("Medicine removed")

    # ---- tab: history (admin only) -----------------------------------------
    def build_history_tab(self):
        top = ttk.Frame(self.tab_history, padding=(14, 12))
        top.pack(fill="x")

        self.var_hterm = tk.StringVar()
        self.var_hdoctor = tk.StringVar()
        self.var_hfrom = tk.StringVar(value=date.today().isoformat())
        self.var_hto = tk.StringVar(value=date.today().isoformat())

        ttk.Label(top, text="Name / phone:").pack(side="left")
        ttk.Entry(top, textvariable=self.var_hterm, width=20).pack(side="left", padx=6)
        ttk.Label(top, text="From:").pack(side="left")
        ttk.Entry(top, textvariable=self.var_hfrom, width=12).pack(side="left", padx=6)
        ttk.Label(top, text="To:").pack(side="left")
        ttk.Entry(top, textvariable=self.var_hto, width=12).pack(side="left", padx=6)
        self.cmb_hdoctor = ttk.Combobox(
            top, textvariable=self.var_hdoctor, state="readonly", width=28
        )
        self.cmb_hdoctor.pack(side="left", padx=6)
        ttk.Button(top, text="Search", command=self.run_search).pack(side="left", padx=6)

        ttk.Label(
            self.tab_history,
            text="Dates use YYYY-MM-DD. Leave the name box empty to list everything in range.",
            foreground="#6b7a8c",
        ).pack(anchor="w", padx=16)

        cols = ("token", "patient", "age", "gender", "phone", "doctor", "date", "status")
        self.hist_tree = self._make_tree(self.tab_history, cols)

    def run_search(self):
        for v, label in ((self.var_hfrom, "From"), (self.var_hto, "To")):
            val = v.get().strip()
            if val:
                try:
                    datetime.strptime(val, "%Y-%m-%d")
                except ValueError:
                    messagebox.showwarning("Bad date", "%s date must look like 2026-09-20." % label)
                    return
        rows = self.db.search_tokens(
            term=self.var_hterm.get().strip() or None,
            doctor_id=self.doctor_map.get(self.var_hdoctor.get()),
            from_date=self.var_hfrom.get().strip() or None,
            to_date=self.var_hto.get().strip() or None,
        )
        self.hist_tree.delete(*self.hist_tree.get_children())
        for r in rows:
            self.hist_tree.insert(
                "", "end", iid=str(r["id"]),
                values=(
                    r["token_no"], r["patient_name"], r["age"] or "-", r["gender"] or "-",
                    r["phone"] or "-", r["doctor_name"], r["visit_date"], r["status"],
                ),
                tags=(r["status"],),
            )
        self.say("Found %d record(s)" % len(rows))

    # ---- tab: users (admin only) -------------------------------------------
    def build_users_tab(self):
        wrap = ttk.Frame(self.tab_users, padding=16)
        wrap.pack(fill="both", expand=True)

        form = ttk.LabelFrame(wrap, text="Add / edit user", padding=14)
        form.pack(side="left", fill="y")

        self.var_uname = tk.StringVar()
        self.var_ufull = tk.StringVar()
        self.var_upass = tk.StringVar()
        self.var_urole = tk.StringVar(value="receptionist")
        self.var_udoctor = tk.StringVar()
        self.var_uactive = tk.IntVar(value=1)
        self.editing_user_id = None

        ttk.Label(form, text="Username").grid(row=0, column=0, sticky="w", pady=6)
        ttk.Entry(form, textvariable=self.var_uname, width=24).grid(row=0, column=1, pady=6)
        ttk.Label(form, text="Full name").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Entry(form, textvariable=self.var_ufull, width=24).grid(row=1, column=1, pady=6)
        ttk.Label(form, text="Password").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Entry(form, textvariable=self.var_upass, width=24, show="*").grid(row=2, column=1, pady=6)
        ttk.Label(
            form, text="(leave blank to keep the current password when editing)",
            foreground="#6b7a8c", wraplength=210,
        ).grid(row=3, column=1, sticky="w")
        ttk.Label(form, text="Role").grid(row=4, column=0, sticky="w", pady=6)
        role_combo = ttk.Combobox(
            form, textvariable=self.var_urole, state="readonly", values=ROLES, width=21
        )
        role_combo.grid(row=4, column=1, pady=6)
        role_combo.bind("<<ComboboxSelected>>", lambda e: self.toggle_udoctor())
        ttk.Label(form, text="Linked doctor").grid(row=5, column=0, sticky="w", pady=6)
        self.cmb_udoctor = ttk.Combobox(form, textvariable=self.var_udoctor, state="readonly", width=21)
        self.cmb_udoctor.grid(row=5, column=1, pady=6)
        ttk.Checkbutton(form, text="Active", variable=self.var_uactive).grid(
            row=6, column=1, sticky="w", pady=6
        )

        bar = ttk.Frame(form)
        bar.grid(row=7, column=0, columnspan=2, pady=(12, 0))
        ttk.Button(bar, text="Save", command=self.save_user).pack(side="left", padx=4)
        ttk.Button(bar, text="New", command=self.reset_user_form).pack(side="left", padx=4)
        ttk.Button(bar, text="Delete", command=self.remove_user).pack(side="left", padx=4)

        right = ttk.Frame(wrap)
        right.pack(side="left", fill="both", expand=True, padx=(18, 0))
        self.user_tree = ttk.Treeview(
            right, columns=("username", "full", "role", "doctor", "active"), show="headings"
        )
        for c, t, w in (
            ("username", "Username", 120), ("full", "Full name", 150), ("role", "Role", 100),
            ("doctor", "Doctor", 170), ("active", "Active", 70),
        ):
            self.user_tree.heading(c, text=t)
            self.user_tree.column(c, width=w, anchor="w" if c in ("username", "full", "doctor") else "center")
        self.user_tree.pack(fill="both", expand=True)
        self.user_tree.bind("<<TreeviewSelect>>", self.load_user_into_form)

        self.toggle_udoctor()
        self.refresh_user_table()

    def toggle_udoctor(self):
        if self.var_urole.get() == "doctor":
            self.cmb_udoctor.config(state="readonly")
        else:
            self.var_udoctor.set("")
            self.cmb_udoctor.config(state="disabled")

    def refresh_user_table(self):
        self.user_tree.delete(*self.user_tree.get_children())
        for u in self.db.list_users():
            doc_name = "-"
            if u["doctor_id"]:
                d = self.db.get_doctor(u["doctor_id"])
                doc_name = d["name"] if d else "-"
            self.user_tree.insert(
                "", "end", iid=str(u["id"]),
                values=(u["username"], u["full_name"], u["role"], doc_name,
                        "Yes" if u["active"] else "No"),
            )

    def reset_user_form(self):
        self.editing_user_id = None
        self.var_uname.set("")
        self.var_ufull.set("")
        self.var_upass.set("")
        self.var_urole.set("receptionist")
        self.var_udoctor.set("")
        self.var_uactive.set(1)
        self.toggle_udoctor()

    def load_user_into_form(self, _event=None):
        sel = self.user_tree.selection()
        if not sel:
            return
        u = self.db.get_user(int(sel[0]))
        if not u:
            return
        self.editing_user_id = u["id"]
        self.var_uname.set(u["username"])
        self.var_ufull.set(u["full_name"])
        self.var_upass.set("")
        self.var_urole.set(u["role"])
        self.var_uactive.set(u["active"])
        self.toggle_udoctor()
        self.var_udoctor.set("")
        if u["doctor_id"]:
            for label, did in self.doctor_map.items():
                if did == u["doctor_id"]:
                    self.var_udoctor.set(label)
                    break

    def save_user(self):
        username = self.var_uname.get().strip()
        if not username:
            messagebox.showwarning("Missing username", "Enter a username.")
            return
        role = self.var_urole.get()
        doctor_id = self.doctor_map.get(self.var_udoctor.get()) if role == "doctor" else None
        if role == "doctor" and not doctor_id:
            messagebox.showwarning("Missing doctor", "Select which doctor this login belongs to.")
            return
        password = self.var_upass.get()
        full_name = self.var_ufull.get().strip()
        active = self.var_uactive.get()
        try:
            if self.editing_user_id:
                self.db.update_user(
                    self.editing_user_id, username, full_name, role, doctor_id, active,
                    password or None,
                )
            else:
                if not password:
                    messagebox.showwarning("Missing password", "Enter a password for the new user.")
                    return
                self.db.add_user(username, password, full_name, role, doctor_id)
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate", "That username already exists.")
            return
        except ValueError as exc:
            messagebox.showwarning("Cannot save", str(exc))
            return
        self.reset_user_form()
        self.refresh_user_table()
        self.say("User saved")

    def remove_user(self):
        if not self.editing_user_id:
            messagebox.showinfo("No selection", "Select a user from the list.")
            return
        if self.editing_user_id == self.user["id"]:
            messagebox.showwarning("Not allowed", "You cannot delete the account you're logged in as.")
            return
        if not messagebox.askyesno("Delete user", "Remove this login?"):
            return
        try:
            self.db.delete_user(self.editing_user_id)
        except ValueError as exc:
            messagebox.showwarning("Cannot delete", str(exc))
            return
        self.reset_user_form()
        self.refresh_user_table()
        self.say("User removed")

    # ---- shutdown ---------------------------------------------------------
    def on_close(self):
        self._stop_clock()
        try:
            self.db.conn.close()
        finally:
            self.destroy()


if __name__ == "__main__":
    LoginWindow().mainloop()
