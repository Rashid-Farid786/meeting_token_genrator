import sqlite3
import os
from doctor_token_app import hash_password, Database

# SQLite database location
DB_FOLDER = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "MeetingToken"
)
os.makedirs(DB_FOLDER, exist_ok=True)

DB_FILE = os.path.join(DB_FOLDER, "meeting_token.db")

OLES = ["admin", "doctor", "receptionist"]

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
class data:
    def __init__(self, path=DB_FILE):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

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
                doctor_name    TEXT    NOT NULL DEFAULT '',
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
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_license (
                id            INTEGER PRIMARY KEY CHECK (id = 1),
                plan_key      TEXT    NOT NULL DEFAULT '',
                code          TEXT    NOT NULL DEFAULT '',
                activated_at  TEXT    NOT NULL DEFAULT '',
                expires_at    TEXT    NOT NULL DEFAULT '',
                active        INTEGER NOT NULL DEFAULT 0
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
        try:
            self.conn.execute("ALTER TABLE prescriptions ADD COLUMN doctor_name TEXT DEFAULT ''")
            self.conn.commit()
        except sqlite3.OperationalError:
            pass
        self.conn.execute(
            "UPDATE prescriptions SET doctor_name = ("
            "SELECT name FROM doctors WHERE doctors.id = prescriptions.doctor_id) "
            "WHERE doctor_name IS NULL OR doctor_name = '' "
            "AND doctor_id IS NOT NULL"
        )
        self.conn.commit()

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
    # ---- doctors ----------------------------------------------------------
    def list_doctors(self, only_active=True):
        q = "SELECT * FROM doctors"
        if only_active:
            q += " WHERE active = 1"
        q += " ORDER BY name"
        return self.conn.execute(q).fetchall()

    def seed_medicines(self):
        cur = self.conn.cursor()
        if cur.execute("SELECT COUNT(*) AS c FROM medicines").fetchone()["c"] == 0:
            cur.executemany(
                "INSERT OR IGNORE INTO medicines (name, category) VALUES (?, ?)",
                MEDICINE_CATALOG,
            )
            self.conn.commit()
        print("Insert Data Successfully")

if __name__ == "__main__":
    obj = data()
    obj.create_tables()
    obj.migrate()
    obj.seed_doctors()
    obj.seed_users()
    obj.seed_medicines()