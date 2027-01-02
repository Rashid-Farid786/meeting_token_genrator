# """
# Clinic Token Generator  -  desktop app (Tkinter + SQLite), single file
# ----------------------------------------------------------------------
# Patient tokens and live queue, doctors, prescriptions, medicine catalog,
# staff with pictures, monthly salary, date-range reports, receipt printing
# (colourful or simple, 58 mm to A4 and custom sizes, portrait / landscape,
# terms & conditions), user logins with roles, licence activation and an
# automatic Google Drive database backup.  See README.md for details.
#
# Roles
#   superadmin   - everything an admin has, plus Users, Upgrade License,
#                  Change Password and Import Data (Word / Excel / CSV into
#                  any table; errors are printed in the terminal)
#                  and Archive & Clean-up (move old receipts / customers to
#                  old_receipts / old_customers, with an automatic backup)
#   admin        - all clinic, staff, report and Google Drive panels
#   receptionist - Issue Token, Today's Queue, Prescription Print, Print Settings,
#                  Receipts & Customers (search / print live and archived)
#                  (Cancel Order / Return Order asks for a reason)
#   doctor       - Add Medicine for their own patients only
#
# Demo logins created on the first run (change the passwords after first login!)
#   admin / admin123      receptionist / reception123
#   ayesha, imran, sara / doctor123  (the three demo doctors)
#
# Optional libraries:  pip install -r requirements.txt
# Run:  python doctor_token_app_colorfull.py
# """

import calendar
import base64
import csv
import hashlib
from html import escape
import json
import os
import queue
import re
import secrets
import math
import shutil
import sqlite3
import sys
from string import Template
import tempfile
import threading
import tkinter as tk
import webbrowser
from datetime import datetime, date, timedelta
from datetime import time as dt_time
from tkinter import ttk, messagebox, filedialog

try:                                    # optional: lets staff photos be JPG/PNG/GIF/BMP
    from PIL import Image, ImageTk
    import io
    PIL_OK = True
except ImportError:                     # without Pillow only PNG/GIF photos work
    PIL_OK = False

# SQLite database location
DB_FOLDER = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "MeetingToken"
)

DB_FILE = os.path.join(DB_FOLDER, "meeting_token.db")
DRIVE_SETTINGS_PATH = os.path.join(DB_FOLDER, "google_drive_settings.json")
DRIVE_TOKEN_PATH = os.path.join(DB_FOLDER, "google_drive_token.json")

LICENSE_FOLDER = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "MTokenGenerator"
)
LICENSE_PATH = os.path.join(LICENSE_FOLDER, "license.ini")
LICENSE_TEMP_PATH = os.path.join(LICENSE_FOLDER, "license.tmp")
LICENSE_SECRET_KEY = "MTokenGenerator"

STATUS_WAITING = "Waiting"
STATUS_SERVING = "Serving"
STATUS_DONE = "Done"
STATUS_SKIPPED = "Skipped"
STATUS_CANCELLED = "Cancelled"      # cancel order: token / prescription cancelled, with a reason
STATUS_RETURNED = "Returned"        # return order: token / prescription returned, with a reason
STATUSES = [STATUS_WAITING, STATUS_SERVING, STATUS_DONE, STATUS_SKIPPED,
            STATUS_CANCELLED, STATUS_RETURNED]
RX_ACTIVE = "Active"
CANCEL_TOKEN_REASONS = ["Patient left / did not wait", "Patient asked to cancel", "Doctor not available",
                        "Token issued by mistake", "Duplicate token", "Wrong doctor selected"]
RETURN_TOKEN_REASONS = ["Patient returned the token", "Visit was not completed", "Refund requested",
                        "Wrong patient", "Doctor could not see the patient"]
CANCEL_RX_REASONS = ["Written by mistake", "Wrong medicine", "Wrong patient",
                     "Doctor changed the prescription", "Patient did not take the medicines"]
RETURN_RX_REASONS = ["Medicines returned by the patient", "Wrong medicine given", "Patient did not need them",
                     "Medicine damaged / expired", "Doctor changed the treatment"]

LICENSE_CODES = {
    "1_day": {
        "label": "1 Day",
        "code": "CLINIC-1DAY-2026",
        "days": 1,
    },
    "7_days": {
        "label": "7 Days",
        "code": "CLINIC-7DAYS-2026",
        "days": 7,
    },
    "30_days": {
        "label": "30 Days",
        "code": "CLINIC-30DAYS-2026",
        "days": 30,
    },
    "Lifetime": {
        "label": "Lifetime",
        "code": "CLINIC-LIFETIME-2026",
        "days": None,
    },
}

ROLES = ["superadmin", "admin", "doctor", "receptionist"]

FOOTER_TEXT = "Created By Rashid Technology   |   Any Issue In App Contact us 0308-0651705"
FOOTER_TEXT_2LINES = "Created By Rashid Technology\nAny Issue In App Contact us 0308-0651705"
SUPERADMIN_USERNAME = "superadmin"
SUPERADMIN_DEFAULT_PASSWORD = "Rashid@Admin786"   # change it after the first login!

# --------------------------------------------------------------------------
# Page theme: every page gets its own menu colour and icon (emoji, so no image
# files are needed).
# --------------------------------------------------------------------------
MENU_BG = "#16375f"
PAGE_THEME = {
    "new":      {"icon": "\U0001F3AB", "label": "Issue Token",        "color": "#2e86de",
                 "title": "Issue Token", "subtitle": "Register a patient and generate a queue token"},
    "queue":    {"icon": "\U0001F4CB", "label": "Today's Queue",      "color": "#27ae60",
                 "title": "Today's Queue", "subtitle": "Call, skip and manage today's patients"},
    "print":    {"icon": "\U0001F5A8", "label": "Prescription Print", "color": "#8e44ad",
                 "title": "Prescription Print", "subtitle": "Preview, print or save patient prescriptions"},
    "printset": {"icon": "\U0001F9FE", "label": "Print Settings",     "color": "#2d3436",
                 "title": "Print Settings", "subtitle": "Receipt style, paper size and orientation for printing"},
    "meds":     {"icon": "\U0001F48A", "label": "Add Medicine",       "color": "#e67e22",
                 "title": "Add Medicine", "subtitle": "Write prescriptions for today's patients"},
    "doctors":  {"icon": "\U0001FA7A", "label": "Doctors",            "color": "#16a085",
                 "title": "Doctors", "subtitle": "Add and manage doctors and rooms"},
    "catalog":  {"icon": "\U0001F9EA", "label": "Medicines",          "color": "#c0392b",
                 "title": "Medicines", "subtitle": "Maintain the medicine catalog"},
    "history":  {"icon": "\U0001F551", "label": "History",            "color": "#5d6d7e",
                 "title": "History", "subtitle": "Search past visits by name, phone, date or doctor"},
    "staff":    {"icon": "\U0001F477", "label": "Staff",              "color": "#0984e3",
                 "title": "Staff", "subtitle": "Staff details with picture"},
    "salary":   {"icon": "\U0001F4B0", "label": "Staff Salary",       "color": "#00a37a",
                 "title": "Staff Salary", "subtitle": "Monthly salary sheet, bonuses, deductions and payments"},
    "reports":  {"icon": "\U0001F4C5", "label": "Date Reports",       "color": "#6c5ce7",
                 "title": "Date Reports", "subtitle": "List any table's records between two dates"},
    "users":    {"icon": "\U0001F465", "label": "Users",              "color": "#e84393",
                 "title": "Users", "subtitle": "Manage logins and roles"},
    "upgrade":  {"icon": "\U0001F511", "label": "Upgrade License",    "color": "#a67c00",
                 "title": "Upgrade License", "subtitle": "Check your package and enter a new registration code"},
    "password": {"icon": "\U0001F512", "label": "Change Password",    "color": "#d63031",
                 "title": "Change Password", "subtitle": "Superadmin only - set a new password for any login"},
    "import":   {"icon": "\U0001F4E5", "label": "Import Data",        "color": "#e17055",
                 "title": "Import Data", "subtitle": "Superadmin only - load Word, Excel or CSV data into any table"},
    "rcsearch": {"icon": "\U0001F50E", "label": "Receipts & Customers", "color": "#00b894",
                 "title": "Receipts & Customers", "subtitle": "Search live and archived receipts and customers, print colorful or simple"},
    "archive":  {"icon": "\U0001F5C4", "label": "Archive & Clean-up",  "color": "#6c5ce7",
                 "title": "Archive & Clean-up", "subtitle": "Superadmin only - keep recent receipts and customers, move older data to old_receipts / old_customers"},
    "drive":    {"icon": "\U0001F4BE", "label": "Google Drive",       "color": "#4285f4",
                 "title": "Google Drive Backup", "subtitle": "Connect Google Drive to keep a live database backup"},
}


def shade_color(hex_color, factor):
    """factor < 1 darkens, factor > 1 lightens (towards white)."""
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    if factor <= 1:
        r, g, b = (int(c * factor) for c in (r, g, b))
    else:
        t = factor - 1
        r, g, b = (int(c + (255 - c) * t) for c in (r, g, b))
    return "#%02x%02x%02x" % (min(r, 255), min(g, 255), min(b, 255))


def add_footer(window, bg, fg, two_lines=False):
    """Footer shown at the bottom of a window (login, license and main app)."""
    footer = tk.Frame(window, bg=bg)
    footer.pack(side="bottom", fill="x")
    tk.Label(
        footer, text=FOOTER_TEXT_2LINES if two_lines else FOOTER_TEXT,
        bg=bg, fg=fg, justify="center", font=("Segoe UI", 9, "bold"),
    ).pack(pady=5)
    return footer


def safe_iconbitmap(window):
    """Use icon/icon.ico next to this script if it exists; never crash if missing."""
    ico = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon", "icon.ico")
    if os.path.exists(ico):
        try:
            window.wm_iconbitmap(ico)
        except tk.TclError:
            pass


def set_app_icon(window):
    """Draw a small medical-cross icon and use it as the window icon."""
    try:
        img = tk.PhotoImage(width=64, height=64)
        img.put("#1d4e89", to=(0, 0, 64, 64))
        img.put("#ffffff", to=(25, 10, 39, 54))
        img.put("#ffffff", to=(10, 25, 54, 39))
        window.iconphoto(True, img)
        window._app_icon = img  # keep a reference so it isn't garbage-collected
    except tk.TclError:
        pass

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

MEDICINE_CATEGORIES = sorted({c for _n, c in MEDICINE_CATALOG if c})
SPECIALIZATIONS = [
    "General Physician", "Cardiology", "Pediatrics", "Gynecology", "Orthopedics", "Dermatology",
    "ENT", "Eye Specialist", "Neurology", "Psychiatry", "Urology", "Dentist", "Surgeon",
    "Pulmonology", "Gastroenterology", "Diabetes / Endocrinology",
]


def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(8)
    digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return digest, salt


def encrypt_license_data(data):
    payload = json.dumps(data, separators=(",", ":")).encode("utf-8")
    key = LICENSE_SECRET_KEY.encode("utf-8")
    cipher = bytearray()
    for i, byte in enumerate(payload):
        cipher.append(byte ^ key[i % len(key)])
    return base64.b64encode(bytes(cipher)).decode("ascii")


def decrypt_license_data(enc):
    if not enc:
        raise ValueError("Missing encrypted license data.")
    payload = base64.b64decode(enc.encode("ascii"))
    key = LICENSE_SECRET_KEY.encode("utf-8")
    plain = bytearray()
    for i, byte in enumerate(payload):
        plain.append(byte ^ key[i % len(key)])
    return json.loads(bytes(plain).decode("utf-8"))


class DatePickerEntry(ttk.Entry):
    def __init__(self, master=None, textvariable=None, **kwargs):
        super().__init__(master, textvariable=textvariable, **kwargs)
        self._popup = None
        self._calendar_date = date.today()
        self.bind("<Button-1>", self.open_calendar)
        self.bind("<FocusIn>", self.open_calendar)

    def open_calendar(self, _event=None):
        if self._popup and self._popup.winfo_exists():
            self._popup.focus_set()
            return

        try:
            self._calendar_date = datetime.strptime(self.get().strip(), "%Y-%m-%d").date()
        except ValueError:
            self._calendar_date = date.today()

        self._popup = tk.Toplevel(self)
        self._popup.withdraw()
        self._popup.overrideredirect(True)
        self._popup.geometry(
            "+%d+%d" % (self.winfo_rootx() + 10, self.winfo_rooty() + self.winfo_height() + 10)
        )
        self._popup.configure(bg="#f4f7fb")

        frame = tk.Frame(self._popup, bg="#f4f7fb", bd=1, relief="solid")
        frame.pack(padx=4, pady=4)

        header = tk.Frame(frame, bg="#1d4e89")
        header.pack(fill="x")
        tk.Button(header, text="<", command=self._prev_month, bg="#1d4e89", fg="white",
                  bd=0, padx=10, pady=4, activebackground="#173f6d").pack(side="left")
        month_label = tk.Label(header, text="", bg="#1d4e89", fg="white",
                               font=("Segoe UI", 10, "bold"), width=16)
        month_label.pack(side="left", padx=10)
        tk.Button(header, text=">", command=self._next_month, bg="#1d4e89", fg="white",
                  bd=0, padx=10, pady=4, activebackground="#173f6d").pack(side="right")

        days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        for name in days:
            tk.Label(frame, text=name, width=4, bg="#edf2fa", fg="#32475d",
                     font=("Segoe UI", 8, "bold")).grid(row=1, column=days.index(name), padx=2, pady=(6, 2))

        cal = calendar.monthcalendar(self._calendar_date.year, self._calendar_date.month)
        for week_index, week in enumerate(cal):
            for day_index, day in enumerate(week):
                if day == 0:
                    tk.Label(frame, text="", width=4, height=2, bg="#f4f7fb").grid(
                        row=week_index + 2, column=day_index, padx=1, pady=1
                    )
                    continue
                btn = tk.Button(
                    frame,
                    text=str(day),
                    width=4,
                    height=1,
                    bd=1,
                    bg="#ffffff" if day != self._calendar_date.day else "#dfeaf9",
                    fg="#263746",
                    activebackground="#cfe3ff",
                    command=lambda d=day: self._select_date(d),
                )
                btn.grid(row=week_index + 2, column=day_index, padx=1, pady=1)

        month_label.config(text=self._calendar_date.strftime("%B %Y"))
        self._popup.deiconify()
        self._popup.focus_set()

    def _select_date(self, day):
        selected = self._calendar_date.replace(day=day)
        self.delete(0, "end")
        self.insert(0, selected.strftime("%Y-%m-%d"))
        if self._popup and self._popup.winfo_exists():
            self._popup.destroy()
            self._popup = None

    def _prev_month(self):
        year = self._calendar_date.year
        month = self._calendar_date.month - 1
        if month == 0:
            year -= 1
            month = 12
        self._calendar_date = self._calendar_date.replace(year=year, month=month, day=1)
        self._refresh_popup()

    def _next_month(self):
        year = self._calendar_date.year
        month = self._calendar_date.month + 1
        if month == 13:
            year += 1
            month = 1
        self._calendar_date = self._calendar_date.replace(year=year, month=month, day=1)
        self._refresh_popup()

    def _refresh_popup(self):
        if self._popup and self._popup.winfo_exists():
            for child in self._popup.winfo_children():
                child.destroy()
            self.open_calendar()


# --------------------------------------------------------------------------
# Searchable drop-down: type to filter, then pick from the popup list
# --------------------------------------------------------------------------
class SearchCombobox(ttk.Combobox):
    """A ttk.Combobox whose drop-down is a searchable result popup.

    * Click the arrow (or the box, or press Down) to see every value.
    * Type to filter - the popup shows only the matching results.
    * Pick a result with the mouse, or Up/Down + Enter.
    * state="readonly" boxes only keep values that exist in the list; any other text
      is reverted when the box loses focus.  Editable boxes accept free text too.
    Fires <<ComboboxSelected>> exactly like a normal Combobox.
    """

    MAX_ROWS = 8
    _IGNORED_KEYS = {
        "Return", "KP_Enter", "Escape", "Up", "Down", "Left", "Right", "Home", "End",
        "Tab", "ISO_Left_Tab", "Shift_L", "Shift_R", "Control_L", "Control_R",
        "Alt_L", "Alt_R", "Caps_Lock", "Prior", "Next",
    }
    _active = None            # the instance whose popup is currently open
    _bound_roots = []         # Tk roots that already have the click-outside handler

    def __init__(self, master=None, **kwargs):
        self._strict = kwargs.get("state") == "readonly"
        if self._strict:
            kwargs["state"] = "normal"      # we need a typeable entry for searching
        super().__init__(master, **kwargs)
        self._popup = None
        self._listbox = None
        self._shown = []
        self._mouse_in_popup = False
        self._last_valid = self.get()

        self.bind("<Button-1>", self._on_click)
        self.bind("<KeyRelease>", self._on_key)
        self.bind("<Down>", self._on_down)
        self.bind("<Up>", self._on_up)
        self.bind("<Return>", self._on_return)
        self.bind("<KP_Enter>", self._on_return)
        self.bind("<Escape>", lambda e: self._close())
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self.bind("<MouseWheel>", lambda e: "break")   # no accidental value changes
        self.bind("<Destroy>", lambda e: self._close(), add="+")

        # bind_all belongs to one Tk interpreter; the app opens several Tk roots in turn
        # (licence / login window, then the main window), so bind once per root.
        root = self._root()
        if not any(root is r for r in SearchCombobox._bound_roots):
            SearchCombobox._bound_roots.append(root)
            self.bind_all("<Button-1>", SearchCombobox._on_any_click, add="+")

    # ---- keep readonly semantics while the real widget stays editable ---------
    def configure(self, cnf=None, **kw):
        if isinstance(cnf, str) or (cnf is None and not kw):
            return super().configure(cnf)                    # option query
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
        if kw.get("state") == "readonly":
            self._strict = True
            kw["state"] = "normal"
        return super().configure(**kw)

    config = configure

    # ---- helpers ------------------------------------------------------------
    def _values(self):
        return [str(v) for v in self.tk.splitlist(self.cget("values"))]

    def _disabled(self):
        return str(self.cget("state")) == "disabled"

    @staticmethod
    def _filter(values, term):
        term = term.strip().lower()
        if not term:
            return list(values)
        starts = [v for v in values if v.lower().startswith(term)]
        inside = [v for v in values if term in v.lower() and v not in starts]
        return starts + inside

    # ---- events -------------------------------------------------------------
    def _on_click(self, event):
        if self._disabled():
            return None
        if "arrow" in str(self.identify(event.x, event.y)).lower():
            if self._popup is not None:
                self._close()
            else:
                self.focus_set()
                self._open("")
            return "break"                                    # no native drop-down
        if self._popup is None:
            self._open("")
        return None

    def _on_key(self, event):
        if self._disabled() or event.keysym in self._IGNORED_KEYS:
            return
        self._open(self.get())

    def _on_down(self, _event):
        if self._disabled():
            return "break"
        if self._popup is None:
            self._open("" if self._strict and self.get() in self._values() else self.get())
        else:
            self._move(1)
        return "break"

    def _on_up(self, _event):
        if self._popup is not None:
            self._move(-1)
        return "break"

    def _on_return(self, _event):
        if self._popup is None:
            return None
        sel = self._listbox.curselection()
        if self._shown and sel:
            self._choose(sel[0])
        else:
            self._close()
        return "break"

    def _on_focus_in(self, _event):
        if self.get() in self._values():
            self._last_valid = self.get()

    def _on_focus_out(self, _event):
        if self._mouse_in_popup:           # the click is landing on our own list
            return
        self._close()
        self._validate()

    @staticmethod
    def _on_any_click(event):
        active = SearchCombobox._active
        if active is None:
            return
        try:
            widget = event.widget
            if widget is active:
                return
            popup = active._popup
            if popup is not None and not isinstance(widget, str) \
                    and widget.winfo_toplevel() is popup:
                return                  # click inside the result list or its scrollbar
        except (tk.TclError, KeyError, AttributeError):
            pass
        active._close()
        active._validate()

    def _validate(self):
        if not self._strict:
            return
        values = self._values()
        text = self.get()
        if text in values:
            self._last_valid = text
        elif self._last_valid in values:
            self.set(self._last_valid)
        elif not values:
            self.set("")

    # ---- the popup ------------------------------------------------------------
    def _open(self, term):
        matches = self._filter(self._values(), term)
        self._shown = matches
        if self._popup is None:
            self._build_popup()
        lb = self._listbox
        lb.delete(0, "end")
        if matches:
            for item in matches:
                lb.insert("end", item)
            current = self.get()
            idx = matches.index(current) if current in matches else 0
            lb.selection_set(idx)
            lb.activate(idx)
            lb.see(idx)
            lb.configure(fg="#1f2d3d")
        else:
            lb.insert("end", "No matching results")
            lb.configure(fg="#8a97a6")
        rows = max(1, min(len(matches), self.MAX_ROWS))
        lb.configure(height=rows, width=max([len(m) for m in matches] + [len(self.get()), 12]))
        if len(matches) > self.MAX_ROWS:
            self._scroll.pack(side="right", fill="y")
        else:
            self._scroll.pack_forget()
        self._place_popup()
        SearchCombobox._active = self

    def _build_popup(self):
        pop = tk.Toplevel(self)
        pop.withdraw()
        pop.overrideredirect(True)
        try:
            pop.attributes("-topmost", True)
        except tk.TclError:
            pass
        frame = tk.Frame(pop, bd=1, relief="solid", bg="#7f8fa6")
        frame.pack(fill="both", expand=True)
        self._listbox = tk.Listbox(
            frame, activestyle="none", exportselection=False, bd=0, highlightthickness=0,
            font=("Segoe UI", 10), selectbackground="#2e86de", selectforeground="white",
        )
        self._scroll = ttk.Scrollbar(frame, orient="vertical", command=self._listbox.yview)
        self._listbox.configure(yscrollcommand=self._scroll.set)
        self._listbox.pack(side="left", fill="both", expand=True)
        self._listbox.bind("<ButtonRelease-1>", self._on_list_click)
        self._listbox.bind("<Motion>", self._on_list_hover)
        self._listbox.bind("<Enter>", lambda e: setattr(self, "_mouse_in_popup", True))
        self._listbox.bind("<Leave>", lambda e: setattr(self, "_mouse_in_popup", False))
        self._popup = pop

    def _place_popup(self):
        pop = self._popup
        pop.update_idletasks()
        width = max(self.winfo_width(), pop.winfo_reqwidth())
        height = pop.winfo_reqheight()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        if y + height > self.winfo_screenheight() and self.winfo_rooty() - height > 0:
            y = self.winfo_rooty() - height                    # flip above the box
        pop.geometry("%dx%d+%d+%d" % (width, height, x, y))
        pop.deiconify()
        pop.lift()

    def _close(self):
        if SearchCombobox._active is self:
            SearchCombobox._active = None
        self._mouse_in_popup = False
        if self._popup is not None:
            try:
                self._popup.destroy()
            except tk.TclError:
                pass
        self._popup = None
        self._listbox = None

    def _move(self, step):
        lb = self._listbox
        if lb is None or not self._shown:
            return
        sel = lb.curselection()
        idx = (sel[0] if sel else -1) + step
        idx = max(0, min(len(self._shown) - 1, idx))
        lb.selection_clear(0, "end")
        lb.selection_set(idx)
        lb.activate(idx)
        lb.see(idx)

    def _on_list_hover(self, event):
        lb = self._listbox
        if lb is None or not self._shown:
            return
        idx = lb.nearest(event.y)
        lb.selection_clear(0, "end")
        lb.selection_set(idx)

    def _on_list_click(self, event):
        lb = self._listbox
        if lb is None:
            return
        self._choose(lb.nearest(event.y))

    def _choose(self, index):
        if not self._shown or index >= len(self._shown):
            self._close()
            return
        value = self._shown[index]
        self._close()
        self.set(value)
        self._last_valid = value
        self.selection_clear()
        self.icursor("end")
        self.focus_set()
        self.event_generate("<<ComboboxSelected>>")


# --------------------------------------------------------------------------
# "Please wait" window shown while the database is being updated
# --------------------------------------------------------------------------
class ReasonDialog(tk.Toplevel):
    """Asks for the reason of a cancel order / return order. The answer is required."""

    def __init__(self, parent, title, heading, suggestions, ok_text):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        box = ttk.Frame(self, padding=16)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text=heading, font=("Segoe UI", 10, "bold"), wraplength=440,
                  justify="left").pack(anchor="w")
        ttk.Label(box, text="Common reasons (optional - pick one or type your own below)").pack(
            anchor="w", pady=(12, 2))
        self.var_pick = tk.StringVar()
        pick = SearchCombobox(box, textvariable=self.var_pick, state="readonly", width=52,
                              values=list(suggestions))
        pick.pack(anchor="w")
        pick.bind("<<ComboboxSelected>>", self._picked)
        ttk.Label(box, text="Reason *").pack(anchor="w", pady=(10, 2))
        self.txt = tk.Text(box, width=56, height=4, wrap="word", font=("Segoe UI", 10),
                           relief="solid", borderwidth=1)
        self.txt.pack(anchor="w")
        self.lbl_error = ttk.Label(box, foreground="#c0392b")
        self.lbl_error.pack(anchor="w", pady=(4, 0))
        buttons = ttk.Frame(box)
        buttons.pack(anchor="e", pady=(10, 0))
        ttk.Button(buttons, text=ok_text, command=self._ok).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Back", command=self._cancel).pack(side="left")
        self.bind("<Escape>", lambda e: self._cancel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
            self.geometry("+%d+%d" % (max(x, 0), max(y, 0)))
        except tk.TclError:
            pass
        self.deiconify()
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.txt.focus_set()

    def _picked(self, _event=None):
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", self.var_pick.get())

    def _ok(self):
        reason = " ".join(self.txt.get("1.0", "end").split())
        if len(reason) < 3:
            self.lbl_error.config(text="Please enter a reason (at least 3 characters).")
            return
        self.result = reason[:300]
        self.destroy()

    def _cancel(self):
        self.result = None
        self.destroy()

    @classmethod
    def ask(cls, parent, title, heading, suggestions, ok_text):
        dialog = cls(parent, title, heading, suggestions, ok_text)
        parent.wait_window(dialog)
        return dialog.result


class WaitingWindow(tk.Toplevel):
    def __init__(self, parent, text="Updating database...\nPlease wait."):
        super().__init__(parent)
        self.withdraw()
        self.title("Please wait")
        self.resizable(False, False)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", lambda: None)      # cannot be closed by hand
        self._parent = parent
        box = tk.Frame(self, bg="#ffffff", padx=28, pady=20, bd=2, relief="groove")
        box.pack(fill="both", expand=True)
        tk.Label(box, text="⏳", bg="#ffffff", font=("Segoe UI Emoji", 26)).pack()
        self.var_text = tk.StringVar(value=text)
        tk.Label(box, textvariable=self.var_text, bg="#ffffff", fg="#16375f",
                 font=("Segoe UI", 11, "bold"), justify="center").pack(pady=(4, 12))
        self.progress = ttk.Progressbar(box, mode="indeterminate", length=280)
        self.progress.pack()
        self.progress.start(12)
        self.update_idletasks()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 2
            self.geometry("+%d+%d" % (max(x, 0), max(y, 0)))
        except tk.TclError:
            pass
        self.deiconify()
        self.update()
        try:
            self.grab_set()                    # blocks clicks on the app until it is removed
        except tk.TclError:
            pass

    def set_text(self, text):
        self.var_text.set(text)

    def close(self):
        try:
            self.progress.stop()
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass


# --------------------------------------------------------------------------
# Staff photo helpers (photos are stored inside the database, so they are backed
# up to Google Drive together with everything else)
# --------------------------------------------------------------------------
def prepare_photo_bytes(path, max_side=400):
    """Read an image file and return PNG/GIF bytes (shrunk when Pillow is installed)."""
    if PIL_OK:
        with Image.open(path) as img:
            img = img.convert("RGBA")
            img.thumbnail((max_side, max_side))
            buf = io.BytesIO()
            img.save(buf, "PNG")
            return buf.getvalue()
    with open(path, "rb") as fh:
        data = fh.read()
    if not (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:6] in (b"GIF87a", b"GIF89a")):
        raise ValueError(
            "Only PNG or GIF pictures can be used until Pillow is installed.\n"
            "Install it with:  pip install pillow   (then JPG works too)."
        )
    if len(data) > 2 * 1024 * 1024:
        raise ValueError("This picture is larger than 2 MB. Choose a smaller one.")
    return data


def photo_from_bytes(data, size=150):
    """Return a Tk image fitted into size x size (caller must keep a reference), or None."""
    if not data:
        return None
    try:
        if PIL_OK:
            with Image.open(io.BytesIO(data)) as img:
                img = img.convert("RGBA")
                img.thumbnail((size, size))
                return ImageTk.PhotoImage(img)
        img = tk.PhotoImage(data=base64.b64encode(data))
        factor = max(1, -(-max(img.width(), img.height()) // size))
        return img.subsample(factor) if factor > 1 else img
    except Exception:
        return None


# --------------------------------------------------------------------------
# Database layer
# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# Receipt printing: paper sizes, colourful / simple receipt styles, orientation
# --------------------------------------------------------------------------
PRINT_SETTINGS_PATH = os.path.join(DB_FOLDER, "print_settings.json")

# key, label, width mm, height mm (None = roll paper: the length follows the content)
PRINT_SIZES = [
    ("w58", "57-58 mm (2 inch) - small shops, kiosks, mobile / Bluetooth, token slips", 58, None),
    ("w76", "76 mm (3 inch) - dot matrix, kitchen printers (ribbon, carbon copies)", 76, None),
    ("w80", "79.5-80 mm (3 inch) - restaurants, pharmacies, general stores, supermarkets", 80, None),
    ("w104", "104-112 mm (4 inch) - courier labels, airway bills, wide receipts", 104, None),
    ("a4", "210 mm (A4) - portable mobile printers, invoices, documents", 210, 297),
    ("custom", "Custom size - enter width and height in mm", None, None),
]
PRINT_SIZE_BY_KEY = {k: (label, w, h) for k, label, w, h in PRINT_SIZES}
PRINT_SIZE_BY_LABEL = {label: k for k, label, _w, _h in PRINT_SIZES}
RECEIPT_STYLES = {"colorful": "Colorful table view receipt", "simple": "Simple receipt (black & white)"}

DEFAULT_PRINT_SETTINGS = {
    "style": "colorful", "size_key": "w80", "custom_w": 80.0, "custom_h": 200.0,
    "orientation": "portrait", "browser_preview": False,
    "show_terms": True,
    "terms_token": ("This token is valid only for the visit date printed on it.\n"
                    "Please be present when your number is called; a missed number may be skipped.\n"
                    "Keep this slip until your consultation is complete."),
    "terms_rx": ("Take the medicines exactly as prescribed.\n"
                 "Complete the full course unless the doctor advises otherwise.\n"
                 "Keep all medicines out of reach of children.\n"
                 "Consult the doctor if symptoms persist or get worse."),
}


def load_print_settings():
    cfg = dict(DEFAULT_PRINT_SETTINGS)
    try:
        with open(PRINT_SETTINGS_PATH, "r", encoding="utf-8") as fh:
            saved = json.load(fh)
        if saved.get("style") in RECEIPT_STYLES:
            cfg["style"] = saved["style"]
        if saved.get("size_key") in PRINT_SIZE_BY_KEY:
            cfg["size_key"] = saved["size_key"]
        if saved.get("orientation") in ("portrait", "landscape"):
            cfg["orientation"] = saved["orientation"]
        for key in ("custom_w", "custom_h"):
            value = float(saved.get(key, cfg[key]))
            if 20 <= value <= 1000:
                cfg[key] = value
        cfg["browser_preview"] = bool(saved.get("browser_preview", False))
        cfg["show_terms"] = bool(saved.get("show_terms", True))
        for key in ("terms_token", "terms_rx"):
            if isinstance(saved.get(key), str):
                cfg[key] = saved[key][:2000]
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return cfg


def save_print_settings(cfg):
    try:
        os.makedirs(os.path.dirname(PRINT_SETTINGS_PATH), exist_ok=True)
        with open(PRINT_SETTINGS_PATH, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2)
        return True
    except OSError:
        return False


def print_page_size(cfg, content_height=100.0):
    """(width, height) of one printed page in mm for the chosen size and orientation.
    Roll paper (58/76/80/104 mm) has a fixed width and a length that follows the content;
    landscape makes the slip wider and shorter."""
    _label, w, h = PRINT_SIZE_BY_KEY.get(cfg["size_key"], PRINT_SIZE_BY_KEY["w80"])
    if cfg["size_key"] == "custom":
        w, h = float(cfg["custom_w"]), float(cfg["custom_h"])
    portrait = cfg["orientation"] != "landscape"
    if h is None:                                   # roll paper
        length = max(float(content_height), 40.0)
        if portrait:
            return float(w), length
        return max(w * 2.0, 100.0), max(length * 1.1, 40.0)
    short, long_ = sorted((float(w), float(h)))
    return (short, long_) if portrait else (long_, short)


def _row_value(row, key, default=""):
    """Value of a column from a sqlite3.Row or dict; the default when the column does not exist."""
    try:
        value = row[key]
    except (KeyError, IndexError):
        return default
    return default if value is None else value


def _stamp_html(title, reason):
    return ('<div class="stamp">%s%s</div>' % (
        escape(title), ("<small>Reason: %s</small>" % escape(reason)) if reason else ""))


_RECEIPT_CSS = Template("""
@page { size: ${w}mm ${h}mm; margin: ${m}mm; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
html, body { margin: 0; padding: 0; }
body { font-family: ${font}; font-size: ${base}px; color: ${ink}; line-height: 1.35; }
.head { text-align: center; padding: ${pad}px; ${head_style} }
.clinic { font-size: ${big}px; font-weight: bold; letter-spacing: 1px; }
.caption { font-size: ${small}px; margin-top: 2px; ${caption_style} }
.token { text-align: center; font-size: ${huge}px; font-weight: bold; margin: ${pad}px 0; color: ${accent}; }
.patient { padding: ${pad}px; margin-bottom: ${pad}px; ${patient_style} }
table { width: 100%; border-collapse: collapse; }
table.kv td { padding: ${cell}px; ${kv_cell} }
table.kv td:first-child { font-weight: bold; width: 38%; ${kv_label} }
table.med { font-size: ${small_table}px; }
table.med th { text-align: left; padding: ${cell}px; ${th_style} }
table.med td { padding: ${cell}px; ${td_style} }
${zebra}
.notes { margin-top: ${pad}px; font-size: ${small_table}px; }
.notes ul { margin: 3px 0 0 16px; padding: 0; }
.sign { margin-top: ${sign_gap}px; margin-left: auto; width: 55%; text-align: center; padding-top: 4px; border-top: 1px ${rule} ${ink}; }
.page { display: flex; flex-direction: column; min-height: ${inner_h}mm; }
.top { flex: 1 1 auto; }
.bottom { flex: 0 0 auto; margin-top: ${pad}px; }
.terms { margin-top: ${pad}px; padding: ${cell}px ${pad}px; font-size: ${small}px; ${terms_style} }
.terms b { text-transform: uppercase; letter-spacing: .5px; }
.terms ol { margin: 3px 0 0 ${indent}px; padding: 0; }
.terms li { margin: 1px 0; }
.stamp { text-align: center; font-weight: bold; font-size: ${big}px; letter-spacing: 3px; color: ${stamp_color};
         border: 3px double ${stamp_color}; padding: ${cell}px; margin-bottom: ${pad}px; }
.stamp small { display: block; font-size: ${small}px; letter-spacing: 0; font-weight: normal; margin-top: 2px; }
.footer { margin-top: ${pad}px; text-align: center; font-size: ${small}px; ${caption_style} }
""")


def _terms_lines(text):
    lines = []
    for raw in (text or "").splitlines():
        line = re.sub(r"^\s*(?:\d+[.)]|[-*\u2022])\s*", "", raw).strip()
        if line:
            lines.append(line)
    return lines


def _terms_html(cfg, text):
    lines = _terms_lines(text)
    if not cfg.get("show_terms") or not lines:
        return ""
    return ('<div class="terms"><b>Terms &amp; Conditions</b><ol>%s</ol></div>'
            % "".join("<li>%s</li>" % escape(line) for line in lines))


def _terms_height(cfg, text):
    """Rough extra length (mm) the terms block adds, so roll paper is cut long enough."""
    lines = _terms_lines(text)
    if not cfg.get("show_terms") or not lines:
        return 0.0
    w = print_page_size(cfg, 100)[0]
    base = max(9.0, min(14.0, w * 0.16))
    char_mm = base * (0.62 if cfg["style"] == "simple" else 0.55) * 0.2646 * 0.82
    per_line = max(14, int((w - 8) / char_mm))
    rows = sum(-(-len(line) // per_line) for line in lines)
    return 9 + rows * base * 0.30


def _receipt_document(cfg, title, top, bottom, content_height):
    w, h = print_page_size(cfg, content_height)
    colorful = cfg["style"] == "colorful"
    is_roll = cfg["size_key"] != "custom" and PRINT_SIZE_BY_KEY.get(cfg["size_key"], ("", 0, 0))[2] is None
    sheet = (not is_roll) and min(w, h) >= 120    # a real sheet (A4...) rather than a slip
    if sheet:
        base = max(13.0, min(20.0, min(w, h) * 0.08))     # bigger type on big paper
    else:
        base = max(9.0, min(14.0, w * 0.16))
    margin = 12 if sheet else 2.5
    if not is_roll:
        # fixed-size page: grow the type to use spare room, shrink it so nothing spills over
        fit = (h - 2 * margin) / max(content_height, 1.0) * 0.92
        base = max(6.5, base * (min(1.0, fit) if sheet else max(0.6, min(1.3, fit))))
    pad_k = cell_k = 1.0
    if sheet:        # big sheet with little content: open up rows and spacing to fill it
        spare = (h - 2 * margin) / max(content_height, 1.0)
        cell_k = min(3.2, max(1.0, spare * 0.85))
        pad_k = min(2.0, max(1.0, spare * 0.6))
    values = dict(
        w="%.1f" % w, h="%.1f" % h, m=margin, base="%.1f" % base,
        inner_h="%.1f" % max(h - 2 * margin - 1.5, 20),
        small="%.1f" % (base * 0.82), small_table="%.1f" % (base * 0.9),
        big="%.1f" % (base * 1.6), huge="%.1f" % (base * (5.5 if sheet else 4.6)),
        pad=int(max(4, base * 0.6) * pad_k), cell=int(max(3, base * 0.4) * cell_k),
        sign_gap=int(base * 4), rule="solid", indent=int(max(12, base * 1.2)),
    )
    if colorful:
        values.update(
            font="'Segoe UI', Arial, sans-serif", ink="#263746", accent="#c0392b", stamp_color="#c0392b",
            head_style="background:#1d4e89;color:#ffffff;border-radius:6px;",
            caption_style="color:#6b7a8c;",
            patient_style="background:#eef4fb;border-left:4px solid #1d4e89;",
            kv_cell="border-bottom:1px solid #d7e3f0;", kv_label="color:#1d4e89;",
            th_style="background:#1d4e89;color:#ffffff;border:1px solid #1d4e89;",
            td_style="border:1px solid #cbd5df;",
            terms_style="background:#f8fbfe;border:1px solid #cbd5df;border-top:3px solid #1d4e89;"
                        "border-radius:4px;color:#44566a;",
            zebra="table.med tbody tr:nth-child(even) td { background:#f2f7fc; }\n"
                  "table.kv tr:nth-child(odd) td { background:#f8fbfe; }",
        )
    else:
        values.update(
            font="'Courier New', Consolas, monospace", ink="#000000", accent="#000000", stamp_color="#000000",
            head_style="border-top:2px solid #000;border-bottom:2px solid #000;",
            caption_style="color:#000000;",
            patient_style="border-bottom:1px dashed #000;",
            kv_cell="border-bottom:1px dotted #000;", kv_label="",
            th_style="border-top:1px solid #000;border-bottom:1px solid #000;",
            td_style="border-bottom:1px dotted #000;",
            terms_style="border-top:1px dashed #000;border-bottom:1px dashed #000;", zebra="",
        )
    css = _RECEIPT_CSS.substitute(**values)
    if colorful:
        css += ".head .caption { color: #dbe8f7; }\n"
    return ("<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>%s</title>"
            "<meta name=\"viewport\" content=\"width=device-width\">\n<style>%s</style>"
            "</head><body><div class=\"page\"><div class=\"top\">%s</div>"
            "<div class=\"bottom\">%s</div></div></body></html>"
            % (escape(title), css, top, bottom))


def token_receipt_html(token, cfg):
    rows = (("Doctor", token["doctor_name"]), ("Visit date", token["visit_date"]),
            ("Issued time", token["issued_at"]), ("Status", token["status"]))
    stamp = ""
    if _row_value(token, "status") in (STATUS_CANCELLED, STATUS_RETURNED):
        stamp = _stamp_html("ORDER " + token["status"].upper(), _row_value(token, "status_reason"))
    top = stamp + (
        '<div class="head"><div class="clinic">CLINIC TOKEN SLIP</div>'
        '<div class="caption">Doctor Meeting / Appointment Token Generator</div></div>'
        '<div class="token">#%s</div>'
        '<div class="patient"><b>Patient:</b> %s</div>'
        '<table class="kv">%s</table>'
    ) % (escape(str(token["token_no"])), escape(str(token["patient_name"])),
         "".join("<tr><td>%s</td><td>%s</td></tr>" % (escape(k), escape(str(v))) for k, v in rows))
    bottom = (_terms_html(cfg, cfg.get("terms_token"))
              + '<div class="footer">Please wait for your token number to be called.</div>')
    est = 105 * (1.1 if cfg["style"] == "simple" else 1)
    est *= 1 + max(0.0, 80 - print_page_size(cfg, 100)[0]) / 100.0
    est += _terms_height(cfg, cfg.get("terms_token")) + (32 if stamp else 0)
    return _receipt_document(cfg, "Token #%s" % token["token_no"], top, bottom, est)


def prescription_receipt_html(token, rows, cfg, stamp=None):
    med_rows, notes = [], []
    for row in rows:
        med_rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            escape(row["medicine_name"]), escape(row["dosage"] or "-"),
            escape(row["frequency"] or "-"), escape(row["duration"] or "-")))
        if row["instructions"]:
            notes.append("<li><b>%s:</b> %s</li>" % (
                escape(row["medicine_name"]), escape(row["instructions"])))
    notes_html = "<ul>%s</ul>" % "".join(notes) if notes else "<div>No special instructions.</div>"
    top = (_stamp_html("ORDER " + stamp[0], stamp[1]) if stamp else "") + (
        '<div class="head"><div class="clinic">CLINIC PRESCRIPTION</div>'
        '<div class="caption">Doctor Meeting / Appointment Token Generator</div></div>'
        '<div class="patient" style="margin-top:6px"><b>Patient:</b> %s<br>'
        '<b>Token:</b> #%s &nbsp; <b>Doctor:</b> %s<br><b>Visit date:</b> %s</div>'
        '<table class="med"><thead><tr><th>Medicine</th><th>Dosage</th><th>Frequency</th>'
        '<th>Duration</th></tr></thead><tbody>%s</tbody></table>'
        '<div class="notes"><b>Instructions</b>%s</div>'
    ) % (escape(str(token["patient_name"])), escape(str(token["token_no"])),
         escape(str(token["doctor_name"])), escape(str(token["visit_date"])),
         "".join(med_rows), notes_html)
    bottom = ('<div class="sign">Doctor signature</div>' + _terms_html(cfg, cfg.get("terms_rx"))
              + '<div class="footer">Generated on %s</div>'
              % escape(datetime.now().strftime("%Y-%m-%d %H:%M")))
    est = 75 + 12 * len(rows) + 6 * len(notes)
    if cfg["style"] == "simple":
        est *= 1.25                                  # the monospace font wraps more
    est *= 1 + max(0.0, 80 - print_page_size(cfg, 100)[0]) / 100.0     # narrow paper wraps more
    est += _terms_height(cfg, cfg.get("terms_rx")) + (32 if stamp else 0)
    return _receipt_document(cfg, "Prescription - %s" % token["patient_name"], top, bottom, est)


SAMPLE_TOKEN = {"token_no": 12, "patient_name": "Sample Patient", "doctor_name": "Dr. Ayesha Khan",
                "visit_date": date.today().isoformat(), "issued_at": "10:45",
                "status": "Waiting"}
SAMPLE_PRESCRIPTION_ROWS = [
    {"medicine_name": "Paracetamol 500 mg", "dosage": "1 tablet", "frequency": "3 times a day",
     "duration": "5 days", "instructions": "After meals"},
    {"medicine_name": "Amoxicillin 250 mg", "dosage": "1 capsule", "frequency": "2 times a day",
     "duration": "7 days", "instructions": ""},
    {"medicine_name": "ORS sachet", "dosage": "1 sachet", "frequency": "As needed",
     "duration": "3 days", "instructions": "Mix in 1 litre of water"},
]


# --------------------------------------------------------------------------
# Data import: Word / Excel / CSV files into any table (superadmin only)
# --------------------------------------------------------------------------
MAX_IMPORT_ROWS = 50000
MAX_IMPORT_FILE_MB = 25
IMPORT_ROLES = ("admin", "doctor", "receptionist")


class ImportFileError(Exception):
    """The file cannot be read as a table (wrong type, missing library, no usable header)."""


def import_log(message):
    """Import problems are written to the terminal (stderr) the program was started from."""
    try:
        print(message, file=sys.stderr, flush=True)
    except Exception:
        pass


def _c(header, key, kind="text", required=False, aliases=(), example=""):
    return {"header": header, "key": key, "kind": kind, "required": required,
            "aliases": tuple(aliases), "example": example}


IMPORT_SPECS = {
    "Doctors": {"table": "doctors", "columns": [
        _c("Name", "name", required=True, example="Dr. Ali Raza"),
        _c("Specialization", "specialization", aliases=("speciality",), example="General Physician"),
        _c("Room", "room", example="105"),
        _c("Active", "active", "bool", example="Yes"),
    ]},
    "Medicines": {"table": "medicines", "columns": [
        _c("Name", "name", required=True, aliases=("medicine", "medicinename"), example="Paracetamol 500 mg"),
        _c("Category", "category", example="Pain relief"),
        _c("Active", "active", "bool", example="Yes"),
    ]},
    "Tokens": {"table": "tokens", "columns": [
        _c("Token No", "token_no", "int", True, ("token", "tokennumber"), "1"),
        _c("Patient Name", "patient_name", "text", True, ("patient", "name"), "Sample Patient"),
        _c("Age", "age", "int", example="35"),
        _c("Gender", "gender", "gender", example="Male"),
        _c("Phone", "phone", example="0300-1234567"),
        _c("Doctor", "doctor", "text", True, ("doctorname",), "Dr. Ayesha Khan"),
        _c("Visit Date", "visit_date", "date", True, ("date",), "2026-01-15"),
        _c("Issued At", "issued_at", "time", example="09:30"),
        _c("Status", "status", "status", example="Waiting"),
        _c("Notes", "notes", example=""),
        _c("Reason", "status_reason", aliases=("cancelreason", "returnreason", "statusreason"), example=""),
    ]},
    "Prescriptions": {"table": "prescriptions", "columns": [
        _c("Token No", "token_no", "int", True, ("token", "tokennumber"), "1"),
        _c("Visit Date", "visit_date", "date", True, ("date",), "2026-01-15"),
        _c("Doctor", "doctor", "text", True, ("doctorname",), "Dr. Ayesha Khan"),
        _c("Medicine", "medicine", "text", True, ("medicinename",), "Paracetamol 500 mg"),
        _c("Dosage", "dosage", example="1 tablet"),
        _c("Frequency", "frequency", example="3 times a day"),
        _c("Duration", "duration", example="5 days"),
        _c("Instructions", "instructions", example="After meals"),
    ]},
    "Staff": {"table": "staff", "columns": [
        _c("Name", "name", required=True, example="Bilal Ahmed"),
        _c("Designation", "designation", example="Nurse"),
        _c("Phone", "phone", example="0300-1234567"),
        _c("CNIC", "cnic", example="35202-1234567-1"),
        _c("Address", "address", example="Lahore"),
        _c("Join Date", "join_date", "date", aliases=("joined", "joiningdate"), example="2026-01-01"),
        _c("Base Salary", "base_salary", "float", aliases=("salary",), example="30000"),
        _c("Active", "active", "bool", example="Yes"),
    ]},
    "Staff Salary": {"table": "staff_salary", "columns": [
        _c("Staff", "staff", "text", True, ("staffname", "name"), "Bilal Ahmed"),
        _c("Month", "month", "month", True, (), "2026-01"),
        _c("Base Salary", "base_salary", "float", aliases=("salary", "base"), example="30000"),
        _c("Allowances", "allowances", "float", example="2000"),
        _c("Bonus", "bonus", "float", example="1000"),
        _c("Deductions", "deductions", "float", example="500"),
        _c("Paid", "paid", "bool", example="No"),
        _c("Paid Date", "paid_date", "date", example=""),
        _c("Notes", "notes", example=""),
    ]},
    "Users": {"table": "users", "columns": [
        _c("Username", "username", required=True, example="newuser"),
        _c("Full Name", "full_name", aliases=("name",), example="New User"),
        _c("Password", "password", example="ChangeMe123"),
        _c("Role", "role", "role", True, (), "receptionist"),
        _c("Linked Doctor", "linked_doctor", "text", aliases=("doctor",), example=""),
        _c("Active", "active", "bool", example="Yes"),
    ]},
}


def _norm_header(text):
    return re.sub(r"[^a-z0-9]", "", str(text if text is not None else "").lower())


def _norm_name(text):
    return re.sub(r"\s+", " ", re.sub(r"^dr\.?\s+", "", str(text).strip().lower()))


def _cell_text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        if value.hour or value.minute or value.second:
            return value.strftime("%Y-%m-%d %H:%M:%S")
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dt_time):
        return value.strftime("%H:%M:%S")
    return str(value).strip()


def _guard_text(text):
    """A text cell that starts like a spreadsheet formula is stored with a leading apostrophe,
    so it can never run as a formula when the data is exported and opened in Excel again.
    Phone numbers and plain numbers are left alone."""
    if text[:1] in ("=", "+", "-", "@") and not re.fullmatch(r"[+\-]?[\d\s()\-.]+", text):
        return "'" + text
    return text


_DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%d %b %Y", "%d %B %Y",
                 "%b %d, %Y", "%B %d, %Y")
_MONTH_FORMATS = ("%Y-%m", "%m-%Y", "%m/%Y", "%Y/%m", "%b %Y", "%B %Y", "%b-%Y", "%B-%Y")


def _parse_with(text, formats):
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _coerce(kind, value, header):
    """Turn one cell into a clean value (None when the cell is empty); ValueError when invalid."""
    text = _cell_text(value)
    if text == "":
        return None
    if kind == "text":
        return _guard_text(text)
    if kind == "int":
        try:
            number = float(text.replace(",", ""))
        except ValueError:
            number = float("nan")
        if not math.isfinite(number) or not number.is_integer() or number < 0:
            raise ValueError("%s: '%s' is not a whole number" % (header, text))
        return int(number)
    if kind == "float":
        cleaned = re.sub(r"(?i)\b(?:rs|pkr)\b\.?|,|\s", "", text)
        try:
            number = float(cleaned)
        except ValueError:
            number = float("nan")
        if not math.isfinite(number) or number < 0:
            raise ValueError("%s: '%s' is not a valid amount" % (header, text))
        return number
    if kind == "bool":
        low = text.lower()
        if low in ("1", "yes", "y", "true", "t", "active", "paid"):
            return True
        if low in ("0", "no", "n", "false", "f", "inactive", "unpaid"):
            return False
        raise ValueError("%s: '%s' must be Yes or No" % (header, text))
    if kind == "date":
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        parsed = _parse_with(text[:10] if re.match(r"\d{4}-\d{2}-\d{2}", text) else text, _DATE_FORMATS)
        if not parsed:
            raise ValueError("%s: '%s' is not a date (use YYYY-MM-DD)" % (header, text))
        return parsed.date().isoformat()
    if kind == "month":
        if isinstance(value, (datetime, date)):
            return value.strftime("%Y-%m")
        parsed = _parse_with(text, _MONTH_FORMATS) or _parse_with(text[:10], ("%Y-%m-%d",))
        if not parsed:
            raise ValueError("%s: '%s' is not a month (use YYYY-MM)" % (header, text))
        return parsed.strftime("%Y-%m")
    if kind == "time":
        if isinstance(value, (datetime, dt_time)):
            return value.strftime("%H:%M")
        match = re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?", text)
        if not match or int(match.group(1)) > 23 or int(match.group(2)) > 59:
            raise ValueError("%s: '%s' is not a time (use HH:MM)" % (header, text))
        return "%02d:%s" % (int(match.group(1)), match.group(2))
    if kind == "status":
        for status in STATUSES:
            if status.lower() == text.lower():
                return status
        raise ValueError("%s: '%s' must be one of %s" % (header, text, ", ".join(STATUSES)))
    if kind == "gender":
        for gender in ("Male", "Female", "Other"):
            if gender.lower() == text.lower():
                return gender
        raise ValueError("%s: '%s' must be Male, Female or Other" % (header, text))
    if kind == "role":
        low = text.lower()
        if low == "superadmin":
            raise ValueError("%s: the superadmin role cannot be imported" % header)
        if low not in IMPORT_ROLES:
            raise ValueError("%s: '%s' must be one of %s" % (header, text, ", ".join(IMPORT_ROLES)))
        return low
    raise ValueError("Unknown column type %s" % kind)


def _header_map(header_cells, columns):
    lookup = {}
    for col in columns:
        for name in (col["header"], col["key"]) + col["aliases"]:
            lookup.setdefault(_norm_header(name), col)
    mapping, seen = {}, set()
    for index, cell in enumerate(header_cells):
        col = lookup.get(_norm_header(cell))
        if col and col["key"] not in seen:
            mapping[index] = col
            seen.add(col["key"])
    missing = [c["header"] for c in columns if c["required"] and c["key"] not in seen]
    return mapping, missing


def _read_xlsx(path):
    try:
        import openpyxl
    except ImportError:
        raise ImportFileError("Reading Excel files needs the openpyxl library.  Install it with:  "
                              "pip install openpyxl")
    try:
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise ImportFileError("The Excel file cannot be opened: %s" % exc)
    tables = []
    try:
        for sheet in workbook.worksheets:
            rows = []
            for number, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                rows.append((number, list(row)))
                if number > MAX_IMPORT_ROWS + 20:
                    break
            tables.append(("sheet '%s'" % sheet.title, rows))
    finally:
        workbook.close()
    return tables


def _read_docx(path):
    try:
        import docx
    except ImportError:
        raise ImportFileError("Reading Word files needs the python-docx library.  Install it with:  "
                              "pip install python-docx")
    try:
        document = docx.Document(path)
    except Exception as exc:
        raise ImportFileError("The Word file cannot be opened: %s" % exc)
    tables = []
    for index, table in enumerate(document.tables, start=1):
        rows = []
        for number, row in enumerate(table.rows, start=1):
            rows.append((number, [cell.text for cell in row.cells]))
            if number > MAX_IMPORT_ROWS + 20:
                break
        tables.append(("table %d" % index, rows))
    return tables


def _read_csv(path):
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as fh:
            sample = fh.read(4096)
            fh.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            rows = []
            for number, row in enumerate(csv.reader(fh, dialect), start=1):
                rows.append((number, row))
                if number > MAX_IMPORT_ROWS + 20:
                    break
    except (OSError, UnicodeDecodeError) as exc:
        raise ImportFileError("The CSV file cannot be read: %s" % exc)
    return [("the CSV file", rows)]


def read_import_file(path, columns):
    """Read a Word / Excel / CSV file and return (blocks, notes).
    blocks = [(source, [(row_number, {column_key: raw_value})])]  - only tables whose header row
    contains every required column; notes explain the tables that were skipped."""
    if not path or not os.path.isfile(path):
        raise ImportFileError("File not found: %s" % path)
    if os.path.getsize(path) > MAX_IMPORT_FILE_MB * 1024 * 1024:
        raise ImportFileError("The file is larger than %d MB." % MAX_IMPORT_FILE_MB)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        tables = _read_xlsx(path)
    elif ext == ".docx":
        tables = _read_docx(path)
    elif ext == ".csv":
        tables = _read_csv(path)
    elif ext in (".xls", ".doc"):
        raise ImportFileError("Old %s files are not supported. Open the file and save it as %s."
                              % (ext, ".xlsx" if ext == ".xls" else ".docx"))
    else:
        raise ImportFileError("Unsupported file type '%s'. Use .xlsx, .docx or .csv." % ext)
    if not tables:
        raise ImportFileError("The file contains no table or sheet.")

    blocks, notes = [], []
    for source, rows in tables:
        found = None
        best_missing = None
        for index in range(min(len(rows), 15)):
            mapping, missing = _header_map(rows[index][1], columns)
            if mapping and not missing:
                found = (index, mapping)
                break
            if mapping and (best_missing is None or len(missing) < len(best_missing)):
                best_missing = missing
        if not found:
            if best_missing:
                notes.append("Skipped %s: required column(s) missing: %s." % (source, ", ".join(best_missing)))
            else:
                notes.append("Skipped %s: no header row with the expected column names." % source)
            continue
        header_at, mapping = found
        data = []
        for number, cells in rows[header_at + 1:]:
            record, blank = {}, True
            for index, col in mapping.items():
                value = cells[index] if index < len(cells) else None
                if _cell_text(value) != "":
                    blank = False
                record[col["key"]] = value
            if not blank:
                data.append((number, record))
        if data:
            blocks.append((source, data))
        else:
            notes.append("Skipped %s: the header was found but there are no data rows." % source)
    if not blocks:
        expected = ", ".join(c["header"] + ("*" if c["required"] else "") for c in columns)
        raise ImportFileError("No table in the file matches this import.\n%s\nExpected columns "
                              "(* = required): %s" % ("\n".join(notes), expected))
    if sum(len(data) for _s, data in blocks) > MAX_IMPORT_ROWS:
        raise ImportFileError("The file has more than %d rows. Split it into smaller files." % MAX_IMPORT_ROWS)
    return blocks, notes


def write_import_template(path, label):
    """Create an empty Excel (.xlsx) or Word (.docx) file with the right header row and one example row."""
    columns = IMPORT_SPECS[label]["columns"]
    headers = [c["header"] for c in columns]
    example = [c["example"] for c in columns]
    if path.lower().endswith(".docx"):
        try:
            import docx
        except ImportError:
            raise ImportFileError("Word templates need python-docx:  pip install python-docx")
        document = docx.Document()
        document.add_heading("Import template - %s" % label, level=1)
        document.add_paragraph("Keep the header row. Required columns are: %s." % ", ".join(
            c["header"] for c in columns if c["required"]))
        table = document.add_table(rows=2, cols=len(headers))
        table.style = "Table Grid"
        for i, (head, sample) in enumerate(zip(headers, example)):
            table.cell(0, i).text = head
            table.cell(1, i).text = str(sample)
        document.save(path)
        return
    try:
        import openpyxl
        from openpyxl.styles import Font
    except ImportError:
        raise ImportFileError("Excel templates need openpyxl:  pip install openpyxl")
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = label[:31]
    sheet.append(headers)
    sheet.append(example)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for index, head in enumerate(headers, start=1):
        sheet.column_dimensions[openpyxl.utils.get_column_letter(index)].width = max(14, len(head) + 4)
    workbook.save(path)


# --------------------------------------------------------------------------
# Archive: keep recent receipts / customers, move older data to old_receipts / old_customers
# --------------------------------------------------------------------------
ARCHIVE_SETTINGS_PATH = os.path.join(DB_FOLDER, "archive_settings.json")
BACKUP_FOLDER = os.path.join(DB_FOLDER, "backups")
KEEP_BACKUPS = 10
DEFAULT_ARCHIVE_SETTINGS = {
    "receipts": {"enabled": False, "years": 1, "months": 0, "days": 0},
    "customers": {"enabled": False, "years": 2, "months": 0, "days": 0},
}


def load_archive_settings():
    cfg = json.loads(json.dumps(DEFAULT_ARCHIVE_SETTINGS))
    try:
        with open(ARCHIVE_SETTINGS_PATH, "r", encoding="utf-8") as fh:
            saved = json.load(fh)
        for part, limits in (("receipts", (200, 2400, 73000)), ("customers", (200, 2400, 73000))):
            block = saved.get(part, {})
            cfg[part]["enabled"] = bool(block.get("enabled", False))
            for key, top in zip(("years", "months", "days"), limits):
                value = int(block.get(key, cfg[part][key]))
                if 0 <= value <= top:
                    cfg[part][key] = value
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return cfg


def save_archive_settings(cfg):
    try:
        os.makedirs(os.path.dirname(ARCHIVE_SETTINGS_PATH), exist_ok=True)
        with open(ARCHIVE_SETTINGS_PATH, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2)
        return True
    except OSError:
        return False


def archive_cutoff(years, months, days, today=None):
    """The date YYYY-MM-DD that lies <years, months, days> before today. Records dated before it
    are older than the keep period."""
    years, months, days = int(years), int(months), int(days)
    if min(years, months, days) < 0 or years + months + days <= 0:
        raise ValueError("Keep at least 1 day (set the years, months or days to more than 0).")
    today = today or date.today()
    total = today.year * 12 + (today.month - 1) - years * 12 - months
    year, month = divmod(total, 12)
    month += 1
    if year < 1:
        raise ValueError("That period reaches back before year 1.")
    day = min(today.day, calendar.monthrange(year, month)[1])
    try:
        return (date(year, month, day) - timedelta(days=days)).isoformat()
    except OverflowError:
        raise ValueError("That period reaches back before year 1.")


def customer_key(name, phone):
    """Customers are patients grouped by name + phone digits (same person = same key)."""
    name = re.sub(r"\s+", " ", str(name or "").strip().lower())
    return "%s|%s" % (name, re.sub(r"\D", "", str(phone or "")))


def customer_card_html(customer, visits, cfg):
    """Printable customer card: details and the visit history (colorful or simple)."""
    rows = (("Name", customer["name"]), ("Phone", customer["phone"] or "-"),
            ("Age", customer["age"] if customer["age"] is not None else "-"),
            ("Gender", customer["gender"] or "-"), ("First visit", customer["first_visit"]),
            ("Last visit", customer["last_visit"]), ("Total visits", customer["visits"]),
            ("Status", customer["status"]))
    shown = list(visits)[:300]
    history = "".join("<tr><td>%s</td><td>#%s</td><td>%s</td><td>%s</td></tr>" % (
        escape(str(v["visit_date"])), escape(str(v["token_no"])), escape(str(v["doctor_name"])),
        escape(str(v["status"]))) for v in shown)
    more = ('<div class="notes">Showing the latest %d of %d visits.</div>' % (len(shown), len(visits))
            if len(visits) > len(shown) else "")
    top = (
        '<div class="head"><div class="clinic">CUSTOMER CARD</div>'
        '<div class="caption">Doctor Meeting / Appointment Token Generator</div></div>'
        '<div class="patient" style="margin-top:6px"><b>%s</b></div>'
        '<table class="kv">%s</table>'
        '<div class="notes"><b>Visit history</b></div>'
        '<table class="med"><thead><tr><th>Date</th><th>Token</th><th>Doctor</th><th>Status</th></tr></thead>'
        '<tbody>%s</tbody></table>%s'
    ) % (escape(str(customer["name"])),
         "".join("<tr><td>%s</td><td>%s</td></tr>" % (escape(k), escape(str(v))) for k, v in rows),
         history, more)
    bottom = '<div class="footer">Printed on %s</div>' % escape(datetime.now().strftime("%Y-%m-%d %H:%M"))
    est = 120 + 9 * len(shown)
    est *= 1 + max(0.0, 80 - print_page_size(cfg, 100)[0]) / 60.0
    if cfg["style"] == "simple":
        est *= 1.15
    return _receipt_document(cfg, "Customer card - %s" % customer["name"], top, bottom, est)


class Database:
    def __init__(self, path=DB_FILE):
        self.path = os.path.abspath(path)
        self.on_change = None
        # The folder must exist before SQLite can create the .db file inside it.
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        os.makedirs(LICENSE_FOLDER, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.create_function("custkey", 2, customer_key, deterministic=True)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS used_license_keys ("
            "code_hash TEXT PRIMARY KEY)"
        )
        self.create_tables()
        self.migrate()
        self.create_archive_tables()
        self.seed_doctors()
        self.seed_users()
        self.seed_medicines()
        self._ensure_superadmin()
        self._commit()

    def _commit(self):
        self.conn.commit()
        if self.on_change:
            self.on_change()

    def _ensure_superadmin(self):
        """Make sure the hidden superadmin login exists. The users table only allows the
        roles admin/doctor/receptionist, so the superadmin is stored as role 'admin' with
        the reserved username 'superadmin' (authenticate_user turns that into the
        superadmin role, and list_users never shows it in the Users panel)."""
        has_table = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'"
        ).fetchone()
        if not has_table:
            return
        exists = self.conn.execute(
            "SELECT 1 FROM users WHERE lower(username) = ?", (SUPERADMIN_USERNAME,)
        ).fetchone()
        if exists:
            return
        h, s = hash_password(SUPERADMIN_DEFAULT_PASSWORD)
        self.conn.execute(
            "INSERT INTO users (username, password_hash, salt, full_name, role, doctor_id) "
            "VALUES (?, ?, ?, ?, 'admin', NULL)",
            (SUPERADMIN_USERNAME, h, s, "Super Admin"),
        )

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
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS staff (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                name         TEXT    NOT NULL,
                designation  TEXT    NOT NULL DEFAULT '',
                phone        TEXT    DEFAULT '',
                cnic         TEXT    DEFAULT '',
                address      TEXT    DEFAULT '',
                join_date    TEXT    NOT NULL DEFAULT '',
                base_salary  REAL    NOT NULL DEFAULT 0,
                photo        BLOB,
                active       INTEGER NOT NULL DEFAULT 1,
                created_at   TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS staff_salary (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                staff_id     INTEGER NOT NULL,
                month        TEXT    NOT NULL,
                base_salary  REAL    NOT NULL DEFAULT 0,
                allowances   REAL    NOT NULL DEFAULT 0,
                bonus        REAL    NOT NULL DEFAULT 0,
                deductions   REAL    NOT NULL DEFAULT 0,
                net_salary   REAL    NOT NULL DEFAULT 0,
                paid         INTEGER NOT NULL DEFAULT 0,
                paid_date    TEXT    DEFAULT '',
                notes        TEXT    DEFAULT '',
                created_at   TEXT,
                UNIQUE (staff_id, month),
                FOREIGN KEY (staff_id) REFERENCES staff (id)
            )
            """
        )
        self.conn.commit()

    # Tables that get an automatic "created_at" date, so that every table can be
    # filtered between two dates (Date Reports panel).
    DATED_TABLES = ("doctors", "medicines", "users", "staff", "staff_salary")

    def migrate(self):
        # created_at on every table + a trigger that stamps new rows with today's date
        for table in self.DATED_TABLES:
            cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(%s)" % table)]
            if "created_at" not in cols:
                self.conn.execute("ALTER TABLE %s ADD COLUMN created_at TEXT" % table)
            self.conn.execute(
                "UPDATE %s SET created_at = ? WHERE created_at IS NULL OR created_at = ''" % table,
                (date.today().isoformat(),),
            )
            self.conn.execute(
                "CREATE TRIGGER IF NOT EXISTS trg_%s_created AFTER INSERT ON %s "
                "WHEN NEW.created_at IS NULL OR NEW.created_at = '' "
                "BEGIN UPDATE %s SET created_at = date('now','localtime') WHERE id = NEW.id; END"
                % (table, table, table)
            )
        self.conn.commit()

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

        # cancel order / return order: who, when and why (tokens and prescriptions)
        for table, extra in (("tokens", ()), ("prescriptions", (("status", "'%s'" % RX_ACTIVE),))):
            cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(%s)" % table)]
            for column, default in extra + (("status_reason", "''"), ("status_at", "''"), ("status_by", "''")):
                if column not in cols:
                    self.conn.execute("ALTER TABLE %s ADD COLUMN %s TEXT DEFAULT %s" % (table, column, default))
        self.conn.commit()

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

    def seed_medicines(self):
        cur = self.conn.cursor()
        if cur.execute("SELECT COUNT(*) AS c FROM medicines").fetchone()["c"] == 0:
            cur.executemany(
                "INSERT OR IGNORE INTO medicines (name, category) VALUES (?, ?)",
                MEDICINE_CATALOG,
            )
            self.conn.commit()

    def activate_license(self, plan_key, registration_code):
        plan = LICENSE_CODES.get(plan_key)
        if not plan:
            return False, "Invalid license option."

        def normalize(code):
            return re.sub(r"[^A-Z0-9]", "", (code or "").upper())

        if normalize(registration_code) != normalize(plan["code"]):
            return False, "Invalid registration code for the selected license."

        def code_hash(code):
            return hashlib.sha256(normalize(code).encode("ascii")).hexdigest()

        current_row = self.conn.execute(
            "SELECT code FROM app_license WHERE id = 1"
        ).fetchone()
        if current_row and current_row["code"]:
            self.conn.execute(
                "INSERT OR IGNORE INTO used_license_keys (code_hash) VALUES (?)",
                (code_hash(current_row["code"]),),
            )

        used_code_hashes = {
            row["code_hash"]
            for row in self.conn.execute("SELECT code_hash FROM used_license_keys")
        }
        if os.path.exists(LICENSE_PATH):
            try:
                with open(LICENSE_PATH, "r", encoding="utf-8") as fh:
                    stored_license = decrypt_license_data(fh.read().strip())
                stored_code = stored_license.get("code")
                if stored_code:
                    stored_hash = code_hash(stored_code)
                    used_code_hashes.add(stored_hash)
                    self.conn.execute(
                        "INSERT OR IGNORE INTO used_license_keys (code_hash) VALUES (?)",
                        (stored_hash,),
                    )
                used_code_hashes.update(stored_license.get("used_code_hashes", []))
            except (OSError, ValueError, TypeError, json.JSONDecodeError, base64.binascii.Error):
                pass

        candidate_hash = code_hash(plan["code"])
        if candidate_hash in used_code_hashes:
            self._commit()
            return False, "This registration code has already been used."

        activated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if plan["days"] is None:
            expires_at = "Lifetime"
        else:
            expires_at = (datetime.now() + timedelta(days=plan["days"])).strftime("%Y-%m-%d %H:%M:%S")

        self.conn.execute(
            """
            INSERT INTO app_license (id, plan_key, code, activated_at, expires_at, active)
            VALUES (1, ?, ?, ?, ?, 1)
            ON CONFLICT(id) DO UPDATE SET
                plan_key = excluded.plan_key,
                code = excluded.code,
                activated_at = excluded.activated_at,
                expires_at = excluded.expires_at,
                active = 1
            """,
            (plan_key, plan["code"], activated_at, expires_at),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO used_license_keys (code_hash) VALUES (?)",
            (candidate_hash,),
        )
        self._commit()

        used_code_hashes.add(candidate_hash)

        os.makedirs(os.path.dirname(LICENSE_PATH), exist_ok=True)
        payload = {
            "plan_key": plan_key,
            "code": plan["code"],
            "activated_at": activated_at,
            "expires_at": expires_at,
            "active": 1,
            "used_code_hashes": sorted(used_code_hashes),
        }
        with open(LICENSE_TEMP_PATH, "w", encoding="utf-8") as fh:
            fh.write(encrypt_license_data(payload))
        replacement_path = LICENSE_PATH + ".tmp"
        shutil.copyfile(LICENSE_TEMP_PATH, replacement_path)
        os.replace(replacement_path, LICENSE_PATH)
        return True, "%s license activated successfully." % plan["label"]

    def get_license_status(self):
        if os.path.exists(LICENSE_PATH):
            try:
                with open(LICENSE_PATH, "r", encoding="utf-8") as fh:
                    encrypted = fh.read().strip()
                if encrypted:
                    item = decrypt_license_data(encrypted)
                    if item.get("active") == 1 and item.get("code"):
                        plan_key = item.get("plan_key", "")
                        if plan_key == "Lifetime":
                            return {"status": "active", "label": "Lifetime", "expires_at": None, "days_remaining": None}
                        expires_at = item.get("expires_at")
                        if not expires_at:
                            return {"status": "inactive", "label": "No license", "expires_at": None, "days_remaining": None}
                        try:
                            dt = datetime.strptime(expires_at, "%Y-%m-%d %H:%M:%S")
                        except ValueError:
                            return {"status": "inactive", "label": "No license", "expires_at": None, "days_remaining": None}
                        if datetime.now() > dt:
                            return {"status": "expired", "label": plan_key, "expires_at": expires_at, "days_remaining": 0}
                        days_remaining = max(0, (dt.date() - date.today()).days)
                        return {"status": "active", "label": LICENSE_CODES.get(plan_key, {}).get("label", plan_key), "expires_at": expires_at, "days_remaining": days_remaining}
            except Exception:
                pass

        row = self.conn.execute(
            "SELECT * FROM app_license WHERE id = 1"
        ).fetchone()
        if not row or not row["active"]:
            return {"status": "inactive", "label": "No license", "expires_at": None, "days_remaining": None}

        if row["plan_key"] == "Lifetime":
            return {"status": "active", "label": "Lifetime", "expires_at": None, "days_remaining": None}

        try:
            expires_at = datetime.strptime(row["expires_at"], "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            return {"status": "inactive", "label": "No license", "expires_at": None, "days_remaining": None}

        if datetime.now() > expires_at:
            return {"status": "expired", "label": row["plan_key"], "expires_at": row["expires_at"], "days_remaining": 0}

        days_remaining = max(0, (expires_at.date() - date.today()).days)
        return {
            "status": "active",
            "label": LICENSE_CODES.get(row["plan_key"], {}).get("label", row["plan_key"]),
            "expires_at": row["expires_at"],
            "days_remaining": days_remaining,
        }

    def is_license_valid(self):
        return self.get_license_status()["status"] == "active"

    def current_license_plan(self):
        return self.get_license_status()

    # ---- authentication -----------------------------------------------------
    def authenticate_user(self, username, password):
        row = self.conn.execute(
            "SELECT * FROM users WHERE username=? AND active=1", (username,)
        ).fetchone()
        if not row:
            return None
        digest, _ = hash_password(password, row["salt"])
        if digest == row["password_hash"]:
            user = dict(row)
            if user["role"] == "admin" and username == "superadmin":
                user["role"] = "superadmin"
            return user
        return None

    # ---- users ----------------------------------------------------------
    def list_users(self):
        return self.conn.execute(
            "SELECT * FROM users WHERE lower(username) != 'superadmin' ORDER BY role, username"
        ).fetchall()

    MIN_PASSWORD_LENGTH = 6

    # ---- archive: old_receipts / old_customers -----------------------------------------
    def create_archive_tables(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS old_receipts (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                original_id   INTEGER,
                token_no      INTEGER NOT NULL,
                patient_name  TEXT    NOT NULL,
                age           INTEGER,
                gender        TEXT,
                phone         TEXT,
                doctor_id     INTEGER,
                doctor_name   TEXT    DEFAULT '',
                visit_date    TEXT    NOT NULL,
                issued_at     TEXT    DEFAULT '',
                status        TEXT    DEFAULT '',
                notes         TEXT    DEFAULT '',
                status_reason TEXT    DEFAULT '',
                status_at     TEXT    DEFAULT '',
                status_by     TEXT    DEFAULT '',
                issued_by     TEXT    DEFAULT '',
                items         TEXT    DEFAULT '[]',
                archived_at   TEXT    NOT NULL,
                archived_by   TEXT    DEFAULT '',
                batch         TEXT    DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_old_receipts_date ON old_receipts (visit_date);
            CREATE INDEX IF NOT EXISTS idx_old_receipts_name ON old_receipts (patient_name);
            CREATE TABLE IF NOT EXISTS old_customers (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_key  TEXT NOT NULL UNIQUE,
                name          TEXT NOT NULL,
                phone         TEXT DEFAULT '',
                age           INTEGER,
                gender        TEXT DEFAULT '',
                first_visit   TEXT DEFAULT '',
                last_visit    TEXT DEFAULT '',
                visits        INTEGER DEFAULT 0,
                last_doctor   TEXT DEFAULT '',
                archived_at   TEXT NOT NULL,
                archived_by   TEXT DEFAULT '',
                batch         TEXT DEFAULT ''
            );
            """
        )
        self.conn.commit()

    _CUSTOMER_ROWS = """
        SELECT custkey(t.patient_name, t.phone) AS k, t.patient_name AS name, t.phone AS phone,
               t.age AS age, t.gender AS gender, t.visit_date AS visit_date, d.name AS doctor, 1 AS live
        FROM tokens t JOIN doctors d ON d.id = t.doctor_id
        UNION ALL
        SELECT custkey(o.patient_name, o.phone), o.patient_name, o.phone, o.age, o.gender,
               o.visit_date, o.doctor_name, 0 FROM old_receipts o"""

    def _customers(self, where="", params=()):
        """Customers = patients grouped by name + phone, from live tokens and old_receipts."""
        agg = {}
        sql = "SELECT * FROM (%s)%s" % (self._CUSTOMER_ROWS, (" WHERE " + where) if where else "")
        for key, name, phone, age, gender, visit_date, doctor, live in self.conn.execute(sql, params):
            item = agg.get(key)
            if item is None:
                item = agg[key] = {"customer_key": key, "name": name, "phone": phone or "", "age": age,
                                   "gender": gender or "", "first_visit": visit_date,
                                   "last_visit": visit_date, "visits": 0, "live_visits": 0,
                                   "last_doctor": doctor or ""}
            item["visits"] += 1
            item["live_visits"] += live
            if visit_date < item["first_visit"]:
                item["first_visit"] = visit_date
            if visit_date >= item["last_visit"]:
                item.update(last_visit=visit_date, last_doctor=doctor or "", name=name)
                if phone:
                    item["phone"] = phone
                if age is not None:
                    item["age"] = age
                if gender:
                    item["gender"] = gender
        for item in agg.values():
            item["status"] = "Active" if item["live_visits"] else "Archived"
        return agg

    def search_customers(self, term="", status="All", limit=2000):
        if term:
            like = "%%%s%%" % term
            agg = self._customers("name LIKE ? OR phone LIKE ? OR k LIKE ?", (like, like, like.lower()))
        else:
            agg = self._customers()
        rows = [c for c in agg.values() if status == "All" or c["status"] == status]
        rows.sort(key=lambda c: (c["last_visit"], c["name"].lower()), reverse=True)
        return rows[:limit], len(rows)

    def customer_visits(self, key):
        return self.conn.execute(
            """SELECT * FROM (
                 SELECT 'Live' AS source, t.id AS rid, t.token_no, t.visit_date, d.name AS doctor_name,
                        t.status, t.status_reason, custkey(t.patient_name, t.phone) AS k
                 FROM tokens t JOIN doctors d ON d.id = t.doctor_id
                 UNION ALL
                 SELECT 'Archived', o.id, o.token_no, o.visit_date, o.doctor_name, o.status,
                        o.status_reason, custkey(o.patient_name, o.phone) FROM old_receipts o)
               WHERE k = ? ORDER BY visit_date DESC, token_no DESC""", (key,)).fetchall()

    def search_receipts(self, term="", source="Live + Archived", from_date=None, to_date=None, limit=1000):
        parts = []
        if source in ("Live + Archived", "Live only"):
            parts.append("""SELECT 'Live' AS source, t.id AS rid, t.token_no, t.patient_name, t.phone,
                                   d.name AS doctor_name, t.visit_date, t.status, t.status_reason
                            FROM tokens t JOIN doctors d ON d.id = t.doctor_id""")
        if source in ("Live + Archived", "Archived only"):
            parts.append("""SELECT 'Archived' AS source, o.id AS rid, o.token_no, o.patient_name, o.phone,
                                   o.doctor_name, o.visit_date, o.status, o.status_reason FROM old_receipts o""")
        conds, params = [], []
        if term:
            like = "%%%s%%" % term
            conds.append("(patient_name LIKE ? OR phone LIKE ? OR doctor_name LIKE ? OR CAST(token_no AS TEXT) = ?)")
            params += [like, like, like, term.strip().lstrip("#")]
        if from_date:
            conds.append("visit_date >= ?")
            params.append(from_date)
        if to_date:
            conds.append("visit_date <= ?")
            params.append(to_date)
        sql = "SELECT * FROM (%s)" % " UNION ALL ".join(parts)
        if conds:
            sql += " WHERE " + " AND ".join(conds)
        sql += " ORDER BY visit_date DESC, doctor_name, token_no DESC LIMIT ?"
        return self.conn.execute(sql, params + [limit]).fetchall()

    def receipt_for_print(self, source, receipt_id):
        """(token, prescription rows) of a live or archived receipt, ready for the receipt printers."""
        if source == "Live":
            token = self.token_by_id(receipt_id)
            return token, (self.prescriptions_for_token(receipt_id) if token else [])
        row = self.conn.execute("SELECT * FROM old_receipts WHERE id=?", (receipt_id,)).fetchone()
        if not row:
            return None, []
        try:
            items = json.loads(row["items"] or "[]")
        except ValueError:
            items = []
        return dict(row), [dict(item) for item in items]

    def archive_counts(self):
        one = lambda sql: self.conn.execute(sql).fetchone()[0]
        return {"live_receipts": one("SELECT COUNT(*) FROM tokens"),
                "old_receipts": one("SELECT COUNT(*) FROM old_receipts"),
                "old_customers": one("SELECT COUNT(*) FROM old_customers")}

    def archive_plan(self, cfg):
        """What the saved patterns would move right now (nothing is changed)."""
        plan = {"cutoff_receipts": None, "cutoff_customers": None, "token_ids": set(),
                "receipt_rule_ids": 0, "customers": [], "customer_extra_ids": 0}
        rule = cfg["receipts"]
        if rule["enabled"]:
            plan["cutoff_receipts"] = archive_cutoff(rule["years"], rule["months"], rule["days"])
            ids = [r[0] for r in self.conn.execute("SELECT id FROM tokens WHERE visit_date < ?",
                                                    (plan["cutoff_receipts"],))]
            plan["token_ids"].update(ids)
            plan["receipt_rule_ids"] = len(ids)
        rule = cfg["customers"]
        if rule["enabled"]:
            cutoff = plan["cutoff_customers"] = archive_cutoff(rule["years"], rule["months"], rule["days"])
            known = {r[0] for r in self.conn.execute("SELECT customer_key FROM old_customers")}
            due = {k: c for k, c in self._customers().items() if c["last_visit"] < cutoff}
            plan["customers"] = [c for k, c in due.items() if k not in known or c["live_visits"]]
            keys = {c["customer_key"] for c in plan["customers"]}
            before = len(plan["token_ids"])
            for row in self.conn.execute("SELECT id, patient_name, phone FROM tokens WHERE visit_date < ?",
                                         (cutoff,)):
                if customer_key(row["patient_name"], row["phone"]) in keys:
                    plan["token_ids"].add(row["id"])
            plan["customer_extra_ids"] = len(plan["token_ids"]) - before
        ids = list(plan["token_ids"])
        plan["prescription_rows"] = 0
        for start in range(0, len(ids), 500):
            chunk = ids[start:start + 500]
            plan["prescription_rows"] += self.conn.execute(
                "SELECT COUNT(*) FROM prescriptions WHERE token_id IN (%s)" % ",".join("?" * len(chunk)),
                chunk).fetchone()[0]
        return plan

    def backup_database(self):
        """Copy the whole database to backups/ with SQLite's own backup API; keep the newest ones."""
        os.makedirs(BACKUP_FOLDER, exist_ok=True)
        self.conn.commit()
        path = os.path.join(BACKUP_FOLDER, "meeting_token_before_cleanup_%s.db"
                            % datetime.now().strftime("%Y%m%d_%H%M%S"))
        target = sqlite3.connect(path)
        try:
            self.conn.backup(target)
        finally:
            target.close()
        old = sorted(f for f in os.listdir(BACKUP_FOLDER) if f.startswith("meeting_token_before_cleanup_"))
        for name in old[:-KEEP_BACKUPS]:
            try:
                os.remove(os.path.join(BACKUP_FOLDER, name))
            except OSError:
                pass
        return path

    def archive_run(self, cfg, user):
        """Back up, then move the planned receipts and customers to old_receipts / old_customers in
        one transaction. Returns a summary dict; raises on any problem (nothing is changed then)."""
        plan = self.archive_plan(cfg)
        if not plan["token_ids"] and not plan["customers"]:
            return {"moved_receipts": 0, "moved_prescriptions": 0, "customers": 0, "backup": None}
        backup = self.backup_database()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        batch = datetime.now().strftime("%Y%m%d-%H%M%S")
        moved = lines = 0
        try:
            if not self.conn.in_transaction:
                self.conn.execute("BEGIN")
            ids = sorted(plan["token_ids"])
            for start in range(0, len(ids), 400):
                chunk = ids[start:start + 400]
                marks = ",".join("?" * len(chunk))
                tokens = self.conn.execute(
                    "SELECT t.*, d.name AS doctor_name_full FROM tokens t JOIN doctors d ON d.id = t.doctor_id "
                    "WHERE t.id IN (%s)" % marks, chunk).fetchall()
                items = {}
                for p in self.conn.execute(
                        "SELECT * FROM prescriptions WHERE token_id IN (%s) ORDER BY id" % marks, chunk):
                    items.setdefault(p["token_id"], []).append(dict(p))
                    lines += 1
                records = [(
                    t["id"], t["token_no"], t["patient_name"], t["age"], t["gender"], t["phone"],
                    t["doctor_id"], t["doctor_name_full"], t["visit_date"], t["issued_at"], t["status"],
                    t["notes"], t["status_reason"], t["status_at"], t["status_by"], _row_value(t, "issued_by"),
                    json.dumps(items.get(t["id"], []), ensure_ascii=False), now, user, batch)
                    for t in tokens]
                if len(records) != len(chunk):
                    raise RuntimeError("Archive check failed: %d receipts expected, %d read." % (len(chunk), len(records)))
                self.conn.executemany(
                    """INSERT INTO old_receipts (original_id, token_no, patient_name, age, gender, phone,
                       doctor_id, doctor_name, visit_date, issued_at, status, notes, status_reason, status_at,
                       status_by, issued_by, items, archived_at, archived_by, batch)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", records)
                self.conn.execute("DELETE FROM prescriptions WHERE token_id IN (%s)" % marks, chunk)
                if self.conn.execute("DELETE FROM tokens WHERE id IN (%s)" % marks, chunk).rowcount != len(chunk):
                    raise RuntimeError("Archive check failed: some receipts could not be removed.")
                moved += len(chunk)
            for c in plan["customers"]:
                self.conn.execute(
                    """INSERT OR REPLACE INTO old_customers (customer_key, name, phone, age, gender, first_visit,
                       last_visit, visits, last_doctor, archived_at, archived_by, batch)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (c["customer_key"], c["name"], c["phone"], c["age"], c["gender"], c["first_visit"],
                     c["last_visit"], c["visits"], c["last_doctor"], now, user, batch))
            if self.conn.execute("SELECT COUNT(*) FROM old_receipts WHERE batch=?", (batch,)).fetchone()[0] != moved:
                raise RuntimeError("Archive check failed: the old_receipts count does not match.")
        except BaseException:
            self.conn.rollback()
            raise
        self._commit()                                  # one commit -> one Google Drive upload
        return {"moved_receipts": moved, "moved_prescriptions": lines, "customers": len(plan["customers"]),
                "backup": backup}


    # ---- data import (Word / Excel / CSV) -----------------------------------------
    def import_rows(self, label, rows, mode="skip", all_or_nothing=False, progress=None):
        """Import validated rows into one table in a single transaction.
        rows = [(row_number, {column_key: raw_cell})].  A bad row is rolled back on its own and
        reported; with all_or_nothing the whole import is cancelled when any row is bad.
        Returns {"added", "updated", "skipped", "errors": [(row_number, message)], "aborted"}."""
        spec = IMPORT_SPECS[label]
        handler = getattr(self, "_import_" + spec["table"])
        result = {"added": 0, "updated": 0, "skipped": 0, "errors": [], "aborted": False}
        ctx = self._import_context()
        if not self.conn.in_transaction:
            self.conn.execute("BEGIN")
        try:
            for count, (row_number, raw) in enumerate(rows, start=1):
                self.conn.execute("SAVEPOINT import_row")
                try:
                    rec = {}
                    for col in spec["columns"]:
                        rec[col["key"]] = _coerce(col["kind"], raw.get(col["key"]), col["header"])
                        if rec[col["key"]] is None and col["required"]:
                            raise ValueError("%s is required" % col["header"])
                    outcome = handler(rec, mode, ctx)
                    self.conn.execute("RELEASE import_row")
                    result[outcome] += 1
                except Exception as exc:                 # one bad row never stops the others
                    self.conn.execute("ROLLBACK TO import_row")
                    self.conn.execute("RELEASE import_row")
                    result["errors"].append((row_number, str(exc) or exc.__class__.__name__))
                if progress and count % 200 == 0:
                    progress(count, len(rows))
        except BaseException:
            self.conn.rollback()
            raise
        if all_or_nothing and result["errors"]:
            self.conn.rollback()
            result.update(aborted=True, added=0, updated=0, skipped=0)
        elif result["added"] or result["updated"]:
            self._commit()                               # one commit -> one Google Drive upload
        else:
            self.conn.commit()
        return result

    def _import_context(self):
        ctx = {"doctors": {}, "doctor_names": {}, "staff": {}, "staff_base": {}}
        for row in self.conn.execute("SELECT id, name FROM doctors"):
            ctx["doctors"][_norm_name(row["name"])] = row["id"]
            ctx["doctor_names"][row["id"]] = row["name"]
        for row in self.conn.execute("SELECT id, name, base_salary FROM staff"):
            ctx["staff"].setdefault(row["name"].strip().lower(), []).append(row["id"])
            ctx["staff_base"][row["id"]] = row["base_salary"]
        return ctx

    @staticmethod
    def _import_doctor_id(ctx, name):
        doctor_id = ctx["doctors"].get(_norm_name(name))
        if not doctor_id:
            raise ValueError("Doctor '%s' was not found - add or import the doctor first" % name)
        return doctor_id

    def _import_set(self, table, row_id, values):
        """UPDATE only the columns that the file provided."""
        values = {k: (int(v) if isinstance(v, bool) else v) for k, v in values.items() if v is not None}
        if values:
            self.conn.execute(
                "UPDATE %s SET %s WHERE id=?" % (table, ", ".join("%s=?" % k for k in values)),
                list(values.values()) + [row_id])

    def _import_insert(self, table, values):
        values = {k: (int(v) if isinstance(v, bool) else v) for k, v in values.items()}
        self.conn.execute(
            "INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join(values), ", ".join("?" * len(values))),
            list(values.values()))

    def _import_doctors(self, rec, mode, ctx):
        row = self.conn.execute("SELECT id FROM doctors WHERE lower(name)=lower(?)", (rec["name"],)).fetchone()
        if row:
            if mode != "update":
                return "skipped"
            self._import_set("doctors", row["id"], {k: rec[k] for k in ("specialization", "room", "active")})
            return "updated"
        self._import_insert("doctors", {"name": rec["name"], "specialization": rec["specialization"] or "General",
                                        "room": rec["room"] or "",
                                        "active": True if rec["active"] is None else rec["active"]})
        return "added"

    def _import_medicines(self, rec, mode, ctx):
        row = self.conn.execute("SELECT id FROM medicines WHERE lower(name)=lower(?)", (rec["name"],)).fetchone()
        if row:
            if mode != "update":
                return "skipped"
            self._import_set("medicines", row["id"], {k: rec[k] for k in ("category", "active")})
            return "updated"
        self._import_insert("medicines", {"name": rec["name"], "category": rec["category"] or "",
                                          "active": True if rec["active"] is None else rec["active"]})
        return "added"

    def _import_tokens(self, rec, mode, ctx):
        doctor_id = self._import_doctor_id(ctx, rec["doctor"])
        if rec["age"] is not None and rec["age"] > 130:
            raise ValueError("Age: %d is not realistic" % rec["age"])
        row = self.conn.execute(
            "SELECT id FROM tokens WHERE doctor_id=? AND visit_date=? AND token_no=?",
            (doctor_id, rec["visit_date"], rec["token_no"])).fetchone()
        if row:
            if mode != "update":
                return "skipped"
            self._import_set("tokens", row["id"], {k: rec[k] for k in (
                "patient_name", "age", "gender", "phone", "issued_at", "status", "notes", "status_reason")})
            return "updated"
        self._import_insert("tokens", {
            "token_no": rec["token_no"], "patient_name": rec["patient_name"], "age": rec["age"],
            "gender": rec["gender"], "phone": rec["phone"] or "", "doctor_id": doctor_id,
            "visit_date": rec["visit_date"], "issued_at": rec["issued_at"] or datetime.now().strftime("%H:%M"),
            "status": rec["status"] or STATUS_WAITING, "notes": rec["notes"] or "", "issued_by": "import",
            "status_reason": rec["status_reason"] or ""})
        return "added"

    def _import_prescriptions(self, rec, mode, ctx):
        doctor_id = self._import_doctor_id(ctx, rec["doctor"])
        token = self.conn.execute(
            "SELECT id FROM tokens WHERE doctor_id=? AND visit_date=? AND token_no=?",
            (doctor_id, rec["visit_date"], rec["token_no"])).fetchone()
        if not token:
            raise ValueError("There is no token %d for %s on %s - import the Tokens first"
                             % (rec["token_no"], rec["doctor"], rec["visit_date"]))
        row = self.conn.execute(
            "SELECT id FROM prescriptions WHERE token_id=? AND lower(medicine_name)=lower(?)",
            (token["id"], rec["medicine"])).fetchone()
        if row:
            if mode != "update":
                return "skipped"
            self._import_set("prescriptions", row["id"], {k: rec[k] for k in (
                "dosage", "frequency", "duration", "instructions")})
            return "updated"
        self._import_insert("prescriptions", {
            "token_id": token["id"], "doctor_id": doctor_id, "doctor_name": ctx["doctor_names"][doctor_id],
            "medicine_name": rec["medicine"], "dosage": rec["dosage"] or "", "frequency": rec["frequency"] or "",
            "duration": rec["duration"] or "", "instructions": rec["instructions"] or "",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "created_by": "import"})
        return "added"

    def _import_staff(self, rec, mode, ctx):
        if rec["cnic"]:
            row = self.conn.execute("SELECT id FROM staff WHERE cnic=?", (rec["cnic"],)).fetchone()
        else:
            row = self.conn.execute("SELECT id FROM staff WHERE lower(name)=lower(?)", (rec["name"],)).fetchone()
        if row:
            if mode != "update":
                return "skipped"
            self._import_set("staff", row["id"], {k: rec[k] for k in (
                "name", "designation", "phone", "cnic", "address", "join_date", "base_salary", "active")})
            return "updated"
        self._import_insert("staff", {
            "name": rec["name"], "designation": rec["designation"] or "", "phone": rec["phone"] or "",
            "cnic": rec["cnic"] or "", "address": rec["address"] or "",
            "join_date": rec["join_date"] or date.today().isoformat(),
            "base_salary": rec["base_salary"] or 0.0,
            "active": True if rec["active"] is None else rec["active"]})
        return "added"

    def _import_staff_salary(self, rec, mode, ctx):
        ids = ctx["staff"].get(rec["staff"].strip().lower(), [])
        if not ids:
            raise ValueError("Staff member '%s' was not found - add or import the staff first" % rec["staff"])
        if len(ids) > 1:
            raise ValueError("Several staff members are named '%s' - rename one of them first" % rec["staff"])
        staff_id = ids[0]
        existing = self.get_salary(staff_id, rec["month"])
        if existing and mode != "update":
            return "skipped"
        base = rec["base_salary"] if rec["base_salary"] is not None else (
            existing["base_salary"] if existing else ctx["staff_base"][staff_id])
        allowances = rec["allowances"] if rec["allowances"] is not None else (existing["allowances"] if existing else 0.0)
        bonus = rec["bonus"] if rec["bonus"] is not None else (existing["bonus"] if existing else 0.0)
        deductions = rec["deductions"] if rec["deductions"] is not None else (existing["deductions"] if existing else 0.0)
        values = {"base_salary": base, "allowances": allowances, "bonus": bonus, "deductions": deductions,
                  "net_salary": self._net(base, allowances, bonus, deductions)}
        if rec["notes"] is not None:
            values["notes"] = rec["notes"]
        if rec["paid"] is not None:
            values["paid"] = rec["paid"]
            values["paid_date"] = (rec["paid_date"] or date.today().isoformat()) if rec["paid"] else ""
        if existing:
            self._import_set("staff_salary", existing["id"], values)
            return "updated"
        values.update(staff_id=staff_id, month=rec["month"])
        values.setdefault("notes", "")
        values.setdefault("paid", False)
        values.setdefault("paid_date", "")
        self._import_insert("staff_salary", values)
        return "added"

    def _import_users(self, rec, mode, ctx):
        username = rec["username"].strip()
        if username.lower() == SUPERADMIN_USERNAME:
            raise ValueError("The superadmin account cannot be imported")
        doctor_id = self._import_doctor_id(ctx, rec["linked_doctor"]) if rec["linked_doctor"] else None
        if rec["role"] == "doctor" and not doctor_id:
            raise ValueError("Linked Doctor is required for the doctor role")
        if rec["password"] is not None and len(rec["password"]) < self.MIN_PASSWORD_LENGTH:
            raise ValueError("Password must be at least %d characters" % self.MIN_PASSWORD_LENGTH)
        row = self.conn.execute("SELECT * FROM users WHERE lower(username)=lower(?)", (username,)).fetchone()
        if row:
            if mode != "update":
                return "skipped"
            if row["role"] == "admin" and (rec["role"] != "admin" or rec["active"] is False):
                raise ValueError("An admin cannot be demoted or deactivated by import - use the Users panel")
            values = {"full_name": rec["full_name"], "role": rec["role"], "doctor_id": doctor_id,
                      "active": rec["active"]}
            if rec["password"]:
                values["password_hash"], values["salt"] = hash_password(rec["password"])
            self._import_set("users", row["id"], values)
            return "updated"
        if not rec["password"]:
            raise ValueError("Password is required for a new user")
        password_hash, salt = hash_password(rec["password"])
        self._import_insert("users", {
            "username": username, "password_hash": password_hash, "salt": salt,
            "full_name": rec["full_name"] or "", "role": rec["role"], "doctor_id": doctor_id,
            "active": True if rec["active"] is None else rec["active"]})
        return "added"


    def list_login_accounts(self):
        """Every login including the hidden superadmin (used by the Change Password panel)."""
        return self.conn.execute(
            "SELECT id, username, full_name, role FROM users ORDER BY "
            "(lower(username) = 'superadmin') DESC, role, username"
        ).fetchall()

    def change_password(self, user_id, new_password):
        if len(new_password) < self.MIN_PASSWORD_LENGTH:
            raise ValueError("The new password must be at least %d characters long."
                             % self.MIN_PASSWORD_LENGTH)
        if not self.get_user(user_id):
            raise ValueError("That account no longer exists.")
        h, s = hash_password(new_password)
        self.conn.execute("UPDATE users SET password_hash=?, salt=? WHERE id=?", (h, s, user_id))
        self._commit()

    def has_superadmin(self):
        return self.conn.execute(
            "SELECT 1 FROM users WHERE username='superadmin'"
        ).fetchone() is not None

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
        role = "admin" if role == "superadmin" else role
        h, s = hash_password(password)
        self.conn.execute(
            "INSERT INTO users (username,password_hash,salt,full_name,role,doctor_id) "
            "VALUES (?,?,?,?,?,?)",
            (username, h, s, full_name, role, doctor_id),
        )
        self._commit()

    def update_user(self, user_id, username, full_name, role, doctor_id, active, new_password=None):
        role = "admin" if role == "superadmin" else role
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
        self._commit()

    def delete_user(self, user_id):
        existing = self.get_user(user_id)
        if existing and existing["role"] == "admin" and self._active_admin_count(exclude_id=user_id) == 0:
            raise ValueError("At least one active admin account must remain.")
        self.conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        self._commit()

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
        self._commit()

    def update_doctor(self, doc_id, name, spec, room, active):
        self.conn.execute(
            "UPDATE doctors SET name=?, specialization=?, room=?, active=? WHERE id=?",
            (name, spec, room, int(active), doc_id),
        )
        self._commit()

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
        self._commit()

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
                self._commit()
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
        row = self.conn.execute("SELECT status FROM tokens WHERE id=?", (token_id,)).fetchone()
        if row and row["status"] in (STATUS_CANCELLED, STATUS_RETURNED):
            raise ValueError("This token was %s, so its status can no longer be changed."
                             % row["status"].lower())
        self.conn.execute("UPDATE tokens SET status=? WHERE id=?", (status, token_id))
        self._commit()

    # ---- cancel order / return order (a reason is always stored) ---------------------
    @staticmethod
    def _clean_reason(reason):
        reason = " ".join(str(reason or "").split())[:300]
        if len(reason) < 3:
            raise ValueError("Please give a reason (at least 3 characters).")
        return _guard_text(reason)

    def cancel_token(self, token_id, reason, user):
        """Cancel the order of a token that is still Waiting or Serving; its active prescriptions
        are cancelled with it."""
        return self._close_token(token_id, STATUS_CANCELLED, reason, user,
                                 (STATUS_WAITING, STATUS_SERVING), "A Waiting or Serving token", "cancelled")

    def return_token(self, token_id, reason, user):
        """Return the order of a token whose visit is Done; its active prescriptions are returned too."""
        return self._close_token(token_id, STATUS_RETURNED, reason, user,
                                 (STATUS_DONE,), "A Done token", "returned")

    def _close_token(self, token_id, new_status, reason, user, allowed, who, verb):
        reason = self._clean_reason(reason)
        token = self.conn.execute("SELECT status FROM tokens WHERE id=?", (token_id,)).fetchone()
        if not token:
            raise ValueError("The token no longer exists.")
        if token["status"] in (STATUS_CANCELLED, STATUS_RETURNED):
            raise ValueError("This token was already %s." % token["status"].lower())
        if token["status"] not in allowed:
            raise ValueError("%s can be %s (this token is %s)." % (who, verb, token["status"]))
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.conn.execute("UPDATE tokens SET status=?, status_reason=?, status_at=?, status_by=? WHERE id=?",
                          (new_status, reason, now, user, token_id))
        self.conn.execute(
            "UPDATE prescriptions SET status=?, status_reason=?, status_at=?, status_by=? "
            "WHERE token_id=? AND status=?", (new_status, reason, now, user, token_id, RX_ACTIVE))
        self._commit()

    def cancel_prescription(self, token_id, reason, user):
        return self._close_prescription(token_id, STATUS_CANCELLED, reason, user, "cancel")

    def return_prescription(self, token_id, reason, user):
        return self._close_prescription(token_id, STATUS_RETURNED, reason, user, "return")

    def _close_prescription(self, token_id, new_status, reason, user, verb):
        reason = self._clean_reason(reason)
        active = self.conn.execute("SELECT COUNT(*) FROM prescriptions WHERE token_id=? AND status=?",
                                   (token_id, RX_ACTIVE)).fetchone()[0]
        if not active:
            raise ValueError("There is no active prescription to %s for this patient." % verb)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.conn.execute(
            "UPDATE prescriptions SET status=?, status_reason=?, status_at=?, status_by=? "
            "WHERE token_id=? AND status=?", (new_status, reason, now, user, token_id, RX_ACTIVE))
        self._commit()
        return active

    @staticmethod
    def prescription_state(prescriptions):
        """'No' (none saved), 'Yes' (active) or 'Cancelled' / 'Returned'."""
        if not prescriptions:
            return "No"
        if any(_row_value(p, "status", RX_ACTIVE) in (RX_ACTIVE, "") for p in prescriptions):
            return "Yes"
        return _row_value(prescriptions[0], "status", RX_ACTIVE)

    def delete_token(self, token_id):
        self.conn.execute("DELETE FROM prescriptions WHERE token_id=?", (token_id,))
        self.conn.execute("DELETE FROM tokens WHERE id=?", (token_id,))
        self._commit()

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
        self._commit()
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
        token = self.conn.execute("SELECT status FROM tokens WHERE id=?", (token_id,)).fetchone()
        if token and token["status"] in (STATUS_CANCELLED, STATUS_RETURNED):
            raise ValueError("This token was %s, so no medicine can be added." % token["status"].lower())
        doctor = self.get_doctor(doctor_id)
        doctor_name = doctor["name"] if doctor else ""
        self.conn.execute(
            """INSERT INTO prescriptions
               (token_id, doctor_id, doctor_name, medicine_name, dosage, frequency, duration,
                instructions, created_at, created_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                token_id, doctor_id, doctor_name, medicine_name, dosage, frequency, duration,
                instructions, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), created_by,
            ),
        )
        self._commit()

    def prescriptions_for_token(self, token_id):
        return self.conn.execute(
            """
            SELECT p.*, COALESCE(NULLIF(p.doctor_name, ''), d.name) AS doctor_name
            FROM prescriptions p
            LEFT JOIN doctors d ON d.id = p.doctor_id
            WHERE p.token_id=?
            ORDER BY p.id
            """,
            (token_id,),
        ).fetchall()

    def delete_prescription(self, prescription_id):
        self.conn.execute("DELETE FROM prescriptions WHERE id=?", (prescription_id,))
        self._commit()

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
        self._commit()

    def update_medicine(self, med_id, name, category, active):
        self.conn.execute(
            "UPDATE medicines SET name=?, category=?, active=? WHERE id=?",
            (name.strip(), category.strip(), int(active), med_id),
        )
        self._commit()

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
        self._commit()

    # ---- staff ----------------------------------------------------------------
    def list_staff(self, term=None, only_active=False):
        q = ("SELECT id, name, designation, phone, cnic, address, join_date, base_salary, "
             "active, created_at, (photo IS NOT NULL) AS has_photo FROM staff")
        conds, params = [], []
        if only_active:
            conds.append("active = 1")
        if term:
            conds.append("(name LIKE ? OR designation LIKE ? OR phone LIKE ? OR cnic LIKE ?)")
            params += ["%%%s%%" % term] * 4
        if conds:
            q += " WHERE " + " AND ".join(conds)
        q += " ORDER BY name"
        return self.conn.execute(q, params).fetchall()

    def get_staff(self, staff_id):
        return self.conn.execute("SELECT * FROM staff WHERE id=?", (staff_id,)).fetchone()

    def add_staff(self, name, designation, phone, cnic, address, join_date, base_salary,
                  photo, active=True):
        cur = self.conn.execute(
            """INSERT INTO staff (name, designation, phone, cnic, address, join_date,
                                  base_salary, photo, active)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, designation, phone, cnic, address, join_date, float(base_salary),
             photo, int(active)),
        )
        self._commit()
        return cur.lastrowid

    def update_staff(self, staff_id, name, designation, phone, cnic, address, join_date,
                     base_salary, photo, active):
        self.conn.execute(
            """UPDATE staff SET name=?, designation=?, phone=?, cnic=?, address=?,
                                join_date=?, base_salary=?, photo=?, active=? WHERE id=?""",
            (name, designation, phone, cnic, address, join_date, float(base_salary),
             photo, int(active), staff_id),
        )
        self._commit()

    def delete_staff(self, staff_id):
        self.conn.execute("DELETE FROM staff_salary WHERE staff_id=?", (staff_id,))
        self.conn.execute("DELETE FROM staff WHERE id=?", (staff_id,))
        self._commit()

    # ---- staff salary (one row per staff member per month) -----------------------
    @staticmethod
    def _net(base, allowances, bonus, deductions):
        return round(float(base) + float(allowances) + float(bonus) - float(deductions), 2)

    def list_salaries(self, month):
        return self.conn.execute(
            """SELECT s.*, st.name AS staff_name, st.designation
               FROM staff_salary s JOIN staff st ON st.id = s.staff_id
               WHERE s.month = ? ORDER BY st.name""",
            (month,),
        ).fetchall()

    def get_salary(self, staff_id, month):
        return self.conn.execute(
            "SELECT * FROM staff_salary WHERE staff_id=? AND month=?", (staff_id, month)
        ).fetchone()

    def save_salary(self, staff_id, month, base, allowances, bonus, deductions, notes=""):
        """Insert the month's salary row for a staff member, or update it if it exists
        (the paid status is kept)."""
        net = self._net(base, allowances, bonus, deductions)
        existing = self.get_salary(staff_id, month)
        if existing:
            self.conn.execute(
                """UPDATE staff_salary SET base_salary=?, allowances=?, bonus=?, deductions=?,
                          net_salary=?, notes=? WHERE id=?""",
                (float(base), float(allowances), float(bonus), float(deductions), net, notes,
                 existing["id"]),
            )
            self._commit()
            return existing["id"]
        cur = self.conn.execute(
            """INSERT INTO staff_salary (staff_id, month, base_salary, allowances, bonus,
                                         deductions, net_salary, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (staff_id, month, float(base), float(allowances), float(bonus), float(deductions),
             net, notes),
        )
        self._commit()
        return cur.lastrowid

    def generate_salaries(self, month):
        """Create the month's salary row for every active staff member that has none yet.
        Returns how many rows were created."""
        created = 0
        for st in self.list_staff(only_active=True):
            if self.get_salary(st["id"], month):
                continue
            self.conn.execute(
                """INSERT INTO staff_salary (staff_id, month, base_salary, net_salary)
                   VALUES (?, ?, ?, ?)""",
                (st["id"], month, st["base_salary"], st["base_salary"]),
            )
            created += 1
        self._commit()
        return created

    def set_salary_paid(self, salary_id, paid):
        self.conn.execute(
            "UPDATE staff_salary SET paid=?, paid_date=? WHERE id=?",
            (int(paid), date.today().isoformat() if paid else "", salary_id),
        )
        self._commit()

    def delete_salary(self, salary_id):
        self.conn.execute("DELETE FROM staff_salary WHERE id=?", (salary_id,))
        self._commit()

    # ---- date-range reports (every table) -------------------------------------------
    # label -> (columns shown, SQL with one "{where}" slot, SQL for the date condition,
    #           parameter count of the condition)
    REPORT_TABLES = {
        "Tokens / Visits": (
            ("Date", "Token", "Patient", "Age", "Gender", "Phone", "Doctor", "Status", "Issued",
             "Reason (cancel / return)"),
            """SELECT t.visit_date, t.token_no, t.patient_name, t.age, t.gender, t.phone,
                      d.name, t.status, t.issued_at, t.status_reason
               FROM tokens t JOIN doctors d ON d.id = t.doctor_id
               WHERE {where} ORDER BY t.visit_date, d.name, t.token_no""",
            "t.visit_date BETWEEN ? AND ?",
        ),
        "Prescriptions": (
            ("Date", "Token", "Patient", "Doctor", "Medicine", "Dosage", "Frequency",
             "Duration", "Instructions", "Status", "Reason (cancel / return)"),
            """SELECT substr(p.created_at, 1, 10), t.token_no, t.patient_name,
                      COALESCE(NULLIF(p.doctor_name, ''), d.name), p.medicine_name, p.dosage,
                      p.frequency, p.duration, p.instructions, p.status, p.status_reason
               FROM prescriptions p
               LEFT JOIN tokens t ON t.id = p.token_id
               LEFT JOIN doctors d ON d.id = p.doctor_id
               WHERE {where} ORDER BY p.created_at, p.id""",
            "substr(p.created_at, 1, 10) BETWEEN ? AND ?",
        ),
        "Doctors": (
            ("Added on", "Name", "Specialization", "Room", "Active"),
            """SELECT created_at, name, specialization, room,
                      CASE active WHEN 1 THEN 'Yes' ELSE 'No' END
               FROM doctors WHERE {where} ORDER BY created_at, name""",
            "created_at BETWEEN ? AND ?",
        ),
        "Medicines": (
            ("Added on", "Name", "Category", "Active"),
            """SELECT created_at, name, category, CASE active WHEN 1 THEN 'Yes' ELSE 'No' END
               FROM medicines WHERE {where} ORDER BY created_at, name""",
            "created_at BETWEEN ? AND ?",
        ),
        "Users": (
            ("Added on", "Username", "Full name", "Role", "Active"),
            """SELECT created_at, username, full_name, role,
                      CASE active WHEN 1 THEN 'Yes' ELSE 'No' END
               FROM users WHERE lower(username) <> '%s' AND {where}
               ORDER BY created_at, username""" % SUPERADMIN_USERNAME,
            "created_at BETWEEN ? AND ?",
        ),
        "Staff": (
            ("Joined", "Name", "Designation", "Phone", "CNIC", "Address", "Monthly salary",
             "Active"),
            """SELECT join_date, name, designation, phone, cnic, address, base_salary,
                      CASE active WHEN 1 THEN 'Yes' ELSE 'No' END
               FROM staff WHERE {where} ORDER BY join_date, name""",
            "join_date BETWEEN ? AND ?",
        ),
        "Staff Salary": (
            ("Month", "Staff", "Designation", "Base", "Allowances", "Bonus", "Deductions",
             "Net salary", "Paid", "Paid on"),
            """SELECT s.month, st.name, st.designation, s.base_salary, s.allowances, s.bonus,
                      s.deductions, s.net_salary,
                      CASE s.paid WHEN 1 THEN 'Paid' ELSE 'Unpaid' END, s.paid_date
               FROM staff_salary s JOIN staff st ON st.id = s.staff_id
               WHERE {where} ORDER BY s.month, st.name""",
            # a month is listed when any day of it falls inside the chosen range
            "s.month || '-01' <= ? AND date(s.month || '-01', '+1 month', '-1 day') >= ?",
        ),
    }

    def report_rows(self, table_label, from_date, to_date):
        columns, sql, cond = self.REPORT_TABLES[table_label]
        params = (from_date, to_date)
        if table_label == "Staff Salary":
            params = (to_date, from_date)         # month_start <= to  AND  month_end >= from
        rows = self.conn.execute(sql.format(where=cond), params).fetchall()
        return columns, [tuple(r) for r in rows]


class GoogleDriveSync:
    SCOPES = ["https://www.googleapis.com/auth/drive.file"]
    DATABASE_NAME = "clinic_database.sqlite"

    def __init__(self):
        self.credentials = None
        self.credentials_path = ""
        self.file_id = ""
        self.connected = False
        self.startup_error = ""
        self._load_saved_connection()

    def _load_saved_connection(self):
        if not os.path.exists(DRIVE_SETTINGS_PATH):
            return
        try:
            with open(DRIVE_SETTINGS_PATH, "r", encoding="utf-8") as fh:
                settings = json.load(fh)
            self.credentials_path = settings.get("credentials_path", "")
            self.file_id = settings.get("file_id", "")
            if not os.path.exists(DRIVE_TOKEN_PATH) or not self.file_id:
                return
            from google.oauth2.credentials import Credentials

            self.credentials = Credentials.from_authorized_user_file(
                DRIVE_TOKEN_PATH, self.SCOPES
            )
            self.connected = self.credentials is not None
        except ImportError:
            self.startup_error = (
                "Install the Google Drive packages listed in requirements.txt."
            )
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            self.startup_error = "Could not load saved Google Drive connection: %s" % exc

    def _save_connection(self):
        os.makedirs(DB_FOLDER, exist_ok=True)
        with open(DRIVE_SETTINGS_PATH, "w", encoding="utf-8") as fh:
            json.dump(
                {"credentials_path": self.credentials_path, "file_id": self.file_id},
                fh,
                indent=2,
            )

    def _drive_service(self):
        from googleapiclient.discovery import build
        from google.auth.transport.requests import Request

        if self.credentials and self.credentials.expired and self.credentials.refresh_token:
            self.credentials.refresh(Request())
            with open(DRIVE_TOKEN_PATH, "w", encoding="utf-8") as fh:
                fh.write(self.credentials.to_json())
        return build("drive", "v3", credentials=self.credentials, cache_discovery=False)

    def connect_and_upload(self, credentials_path, snapshot_path):
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.http import MediaFileUpload
        except ImportError as exc:
            raise RuntimeError(
                "Install the Google Drive packages listed in requirements.txt."
            ) from exc

        flow = InstalledAppFlow.from_client_secrets_file(
            credentials_path, self.SCOPES
        )
        self.credentials = flow.run_local_server(port=0)
        os.makedirs(DB_FOLDER, exist_ok=True)
        with open(DRIVE_TOKEN_PATH, "w", encoding="utf-8") as fh:
            fh.write(self.credentials.to_json())
        self.credentials_path = os.path.abspath(credentials_path)
        service = self._drive_service()

        matches = service.files().list(
            q="name='%s' and trashed=false" % self.DATABASE_NAME,
            pageSize=1,
            orderBy="modifiedTime desc",
            fields="files(id,name)",
        ).execute().get("files", [])
        media = MediaFileUpload(
            snapshot_path, mimetype="application/vnd.sqlite3", resumable=True
        )
        if matches:
            self.file_id = matches[0]["id"]
            service.files().update(
                fileId=self.file_id, media_body=media, fields="id"
            ).execute()
        else:
            created = service.files().create(
                body={"name": self.DATABASE_NAME},
                media_body=media,
                fields="id",
            ).execute()
            self.file_id = created["id"]
        self._save_connection()
        self.connected = True

    def upload_database(self, snapshot_path):
        if not self.connected or not self.file_id:
            raise RuntimeError("Google Drive is not connected.")
        from googleapiclient.http import MediaFileUpload

        media = MediaFileUpload(
            snapshot_path, mimetype="application/vnd.sqlite3", resumable=True
        )
        self._drive_service().files().update(
            fileId=self.file_id, media_body=media, fields="id"
        ).execute()


# --------------------------------------------------------------------------
# License activation window
# --------------------------------------------------------------------------
class LicenseWindow(tk.Tk):
    def __init__(self, reason="Activate your application to continue."):
        super().__init__()
        self.title("Clinic Registration")
        self.geometry("540x470")
        safe_iconbitmap(self)
        self.resizable(False, False)
        self.configure(bg="#eef2f8")
        set_app_icon(self)
        self.db = Database()
        add_footer(self, "#16375f", "#e2e8f0", two_lines=True)

        card = tk.Frame(self, bg="white", bd=1, relief="solid")
        card.place(relx=0.5, rely=0.5, anchor="center", width=470, height=360)

        tk.Label(card, text="\U0001F511  Clinic Registration", bg="white",
                 font=("Segoe UI", 16, "bold"), fg="#1d4e89").pack(pady=(18, 4))
        tk.Label(card, text=reason, bg="white", fg="#4d5d6c", justify="center",
                 wraplength=420, font=("Segoe UI", 10)).pack(pady=(0, 12))

        self.var_plan = tk.StringVar(value="7_days")
        self.var_code = tk.StringVar()

        ttk.Label(card, text="Select license").pack(anchor="w", padx=26)
        plans = [
            ("1_day", "1 Day license"),
            ("7_days", "7 Days license"),
            ("30_days", "30 Days license"),
            ("Lifetime", "Lifetime license"),
        ]
        SearchCombobox(card, textvariable=self.var_plan, values=[k for k, _ in plans],
                     state="readonly", width=22).pack(anchor="w", padx=26, pady=(4, 10))

        ttk.Label(card, text="Registration code").pack(anchor="w", padx=26)
        ttk.Entry(card, textvariable=self.var_code, width=36, font=("Segoe UI", 10)).pack(
            anchor="w", padx=26, pady=(4, 10)
        )

        ttk.Button(card, text="Activate License", command=self.activate_license).pack(pady=(8, 10))

        # info = (
        #     "Codes:\n"
        #     "1 Day: CLINIC-1DAY-2026\n"
        #     "7 Days: CLINIC-7DAYS-2026\n"
        #     "30 Days: CLINIC-30DAYS-2026\n"
        #     "Lifetime: CLINIC-LIFETIME-2026"
        # )
        # tk.Label(card, text=info, bg="white", fg="#6b7a8c", justify="left",
        #          anchor="w", font=("Segoe UI", 9), wraplength=420).pack(anchor="w", padx=26)

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def activate_license(self):
        plan_key = self.var_plan.get()
        code = self.var_code.get().strip()
        if not code:
            messagebox.showwarning("Missing code", "Enter the registration code.")
            return

        ok, message = self.db.activate_license(plan_key, code)
        if not ok:
            messagebox.showerror("Activation failed", message)
            return

        self.db.conn.close()
        self.destroy()
        LoginWindow().mainloop()

    def on_close(self):
        try:
            self.db.conn.close()
        except Exception:
            pass
        self.destroy()


# --------------------------------------------------------------------------
# Login window
# --------------------------------------------------------------------------
class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Clinic Login")
        self.geometry("420x460")
        safe_iconbitmap(self)
        self.resizable(False, False)
        self.configure(bg="#eef2f8")
        set_app_icon(self)
        add_footer(self, "#16375f", "#e2e8f0", two_lines=True)

        card = tk.Frame(self, bg="white", bd=1, relief="solid")
        card.place(relx=0.5, rely=0.5, anchor="center", width=320, height=360)

        tk.Label(card, text="\U0001F3E5", bg="white",
                 font=("Segoe UI Emoji", 30), fg="#1d4e89").pack(pady=(16, 0))
        tk.Label(card, text="Clinic Token Generator", bg="white",
                 font=("Segoe UI", 15, "bold"), fg="#1d4e89").pack(pady=(4, 2))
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
        status = db.get_license_status()
        if status["status"] != "active":
            db.conn.close()
            self.destroy()
            LicenseWindow("Your license is expired or not activated. Enter a valid registration code.").mainloop()
            return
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
        self.is_superadmin = user["role"] == "superadmin"
        self.role = "admin" if self.is_superadmin else user["role"]
        self._clock_job = None
        self.title("Clinic Token Generator")
        self.geometry("1240x720")
        safe_iconbitmap(self)
        self.minsize(1000, 600)
        self.db = Database()
        self.can_manage_users = self.is_superadmin or (
            self.role == "admin" and not self.db.has_superadmin()
        )
        self.print_cfg = load_print_settings()
        self.archive_cfg = load_archive_settings()
        self.drive_sync = GoogleDriveSync()
        self._drive_busy = False
        self._drive_dirty = False
        self._drive_sync_scheduled = False
        self._drive_error_shown = False
        self._local_wait = None
        self._drive_results = queue.Queue()

        set_app_icon(self)
        self._setup_style()
        self.build_header()

        # Left sidebar menu (scrollable) + the pages on the right
        body = tk.Frame(self)
        body.pack(fill="both", expand=True)
        self._build_sidebar(body)
        self._pages = []
        self._menu_items = {}

        self.nb = ttk.Notebook(body, style="Hidden.TNotebook")
        self.nb.pack(side="left", fill="both", expand=True, padx=10, pady=10)

        if self.role in ("admin", "receptionist"):
            self.tab_new = ttk.Frame(self.nb)
            self.tab_queue = ttk.Frame(self.nb)
            self.tab_prescription_print = ttk.Frame(self.nb)
            self.add_page(self.tab_new, "new")
            self.add_page(self.tab_queue, "queue")
            self.add_page(self.tab_prescription_print, "print")
            self.tab_printset = ttk.Frame(self.nb)
            self.add_page(self.tab_printset, "printset")
            self.tab_rcsearch = ttk.Frame(self.nb)
            self.add_page(self.tab_rcsearch, "rcsearch")
        if self.role in ("admin", "doctor"):
            self.tab_meds = ttk.Frame(self.nb)
            self.add_page(self.tab_meds, "meds")
        if self.role == "admin":
            self.tab_doctors = ttk.Frame(self.nb)
            self.tab_catalog = ttk.Frame(self.nb)
            self.tab_history = ttk.Frame(self.nb)
            self.tab_staff = ttk.Frame(self.nb)
            self.tab_salary = ttk.Frame(self.nb)
            self.tab_reports = ttk.Frame(self.nb)
            self.add_page(self.tab_doctors, "doctors")
            self.add_page(self.tab_catalog, "catalog")
            self.add_page(self.tab_history, "history")
            self.add_page(self.tab_staff, "staff")
            self.add_page(self.tab_salary, "salary")
            self.add_page(self.tab_reports, "reports")
            if self.can_manage_users:
                self.tab_users = ttk.Frame(self.nb)
                self.add_page(self.tab_users, "users")
            if self.is_superadmin:
                self.tab_upgrade = ttk.Frame(self.nb)
                self.add_page(self.tab_upgrade, "upgrade")
            if self.is_superadmin:                     # password reset: superadmin only
                self.tab_password = ttk.Frame(self.nb)
                self.add_page(self.tab_password, "password")
                self.tab_import = ttk.Frame(self.nb)   # data import: superadmin only
                self.add_page(self.tab_import, "import")
                self.tab_archive = ttk.Frame(self.nb)  # archive & clean-up: superadmin only
                self.add_page(self.tab_archive, "archive")
            # Google Drive backup panel: every admin can connect Drive
            self.tab_drive = ttk.Frame(self.nb)
            self.add_page(self.tab_drive, "drive")

        if hasattr(self, "tab_new"):
            self.build_new_tab()
        if hasattr(self, "tab_queue"):
            self.build_queue_tab()
        if hasattr(self, "tab_prescription_print"):
            self.build_prescription_print_tab()
        if hasattr(self, "tab_printset"):
            self.build_print_settings_tab()
        if hasattr(self, "tab_meds"):
            self.build_medicine_tab()
        if hasattr(self, "tab_doctors"):
            self.build_doctors_tab()
        if hasattr(self, "tab_catalog"):
            self.build_catalog_tab()
        if hasattr(self, "tab_history"):
            self.build_history_tab()
        if hasattr(self, "tab_staff"):
            self.build_staff_tab()
        if hasattr(self, "tab_salary"):
            self.build_salary_tab()
        if hasattr(self, "tab_reports"):
            self.build_reports_tab()
        if hasattr(self, "tab_users"):
            self.build_users_tab()
        if hasattr(self, "tab_upgrade"):
            self.build_upgrade_tab()
        if hasattr(self, "tab_password"):
            self.build_password_tab()
        if hasattr(self, "tab_import"):
            self.build_import_tab()
        if hasattr(self, "tab_archive"):
            self.build_archive_tab()
        if hasattr(self, "tab_rcsearch"):
            self.build_rcsearch_tab()
        if hasattr(self, "tab_drive"):
            self.build_google_drive_tab()

        self.build_menu_items()
        self.add_page_banners()

        add_footer(self, MENU_BG, "#e2e8f0")
        self.status_bar = tk.Label(
            self, text="Ready", anchor="w", bd=1, relief="sunken", padx=8
        )
        self.status_bar.pack(fill="x", side="bottom")
        self.db.on_change = self._schedule_drive_sync
        self.nb.bind("<<NotebookTabChanged>>", self.on_page_changed)
        self.on_page_changed()

        self.refresh_doctor_lists()
        if hasattr(self, "tab_queue"):
            self.refresh_queue()
        if hasattr(self, "tab_prescription_print"):
            self.refresh_prescription_print()
        if hasattr(self, "tab_meds"):
            self.refresh_med_patients()
            self.refresh_medicine_combo()

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---- coloured icon menu ---------------------------------------------------
    def add_page(self, frame, key):
        theme = PAGE_THEME[key]
        self.nb.add(frame, text="  %s %s  " % (theme["icon"], theme["label"]))
        self._pages.append((key, frame))

    def _build_sidebar(self, parent):
        """Vertical menu on the left. It scrolls (scrollbar or mouse wheel) when there are
        more pages than fit on the screen."""
        side = tk.Frame(parent, bg=MENU_BG, width=196)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self._side_canvas = tk.Canvas(side, bg=MENU_BG, highlightthickness=0, bd=0, width=178)
        self._side_scroll = ttk.Scrollbar(side, orient="vertical", command=self._side_canvas.yview)
        self._side_canvas.configure(yscrollcommand=self._side_scroll.set)
        self._side_scroll.pack(side="right", fill="y")
        self._side_canvas.pack(side="left", fill="both", expand=True)

        self.menu_bar = tk.Frame(self._side_canvas, bg=MENU_BG)
        self._side_window = self._side_canvas.create_window(
            (0, 0), window=self.menu_bar, anchor="nw", width=178
        )
        self.menu_bar.bind("<Configure>", self._update_sidebar_scroll)
        self._side_canvas.bind("<Configure>", self._update_sidebar_scroll)
        # mouse wheel scrolls the menu while the pointer is over it
        for w in (self._side_canvas, self.menu_bar):
            w.bind("<Enter>", lambda e: self._side_canvas.bind_all("<MouseWheel>", self._side_wheel))
            w.bind("<Leave>", lambda e: self._side_canvas.unbind_all("<MouseWheel>"))

    def _update_sidebar_scroll(self, _event=None):
        canvas = self._side_canvas
        canvas.itemconfigure(self._side_window, width=canvas.winfo_width())
        canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), self.menu_bar.winfo_reqheight()))
        # no scrollbar needed when everything fits
        if self.menu_bar.winfo_reqheight() <= canvas.winfo_height():
            canvas.yview_moveto(0)

    def _side_wheel(self, event):
        if self.menu_bar.winfo_reqheight() > self._side_canvas.winfo_height():
            self._side_canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def build_menu_items(self):
        for key, frame in self._pages:
            theme = PAGE_THEME[key]
            color = theme["color"]
            item = tk.Frame(self.menu_bar, bg=color, cursor="hand2")
            item.pack(side="top", fill="x", pady=(0, 2))
            bar = tk.Frame(item, bg=color, width=5)
            bar.pack(side="left", fill="y")
            inner = tk.Frame(item, bg=color, padx=10, pady=9)
            inner.pack(side="left", fill="both", expand=True)
            icon = tk.Label(inner, text=theme["icon"], bg=color, fg="white",
                            font=("Segoe UI Emoji", 15), cursor="hand2")
            icon.pack(side="left")
            text = tk.Label(inner, text=theme["label"], bg=color, fg="white", anchor="w",
                            font=("Segoe UI", 10, "bold"), cursor="hand2")
            text.pack(side="left", padx=(10, 0), fill="x", expand=True)
            fid = str(frame)
            for w in (item, inner, icon, text, bar):
                w.bind("<Button-1>", lambda e, f=frame: self.nb.select(f))
                w.bind("<Enter>", lambda e, k=fid: self._hover_menu_item(k, True))
                w.bind("<Leave>", lambda e, k=fid: self._hover_menu_item(k, False))
            self._menu_items[fid] = (item, inner, icon, text, bar, theme)

    def _paint_menu_item(self, fid, bg, bar_color):
        item, inner, icon, text, bar, _theme = self._menu_items[fid]
        for w in (item, inner, icon, text):
            w.config(bg=bg)
        bar.config(bg=bar_color)

    def _hover_menu_item(self, fid, inside):
        if fid == getattr(self, "_current_page", None):
            return
        theme = self._menu_items[fid][5]
        color = shade_color(theme["color"], 0.85) if inside else theme["color"]
        self._paint_menu_item(fid, color, color)

    def on_page_changed(self, _event=None):
        try:
            current = self.nb.select()
        except tk.TclError:
            return
        self._current_page = current
        for fid, (_i, _in, _ic, _t, _b, theme) in self._menu_items.items():
            if fid == current:
                self._paint_menu_item(fid, shade_color(theme["color"], 0.72), "white")
            else:
                self._paint_menu_item(fid, theme["color"], theme["color"])
        if hasattr(self, "tab_reports") and current == str(self.tab_reports):
            self.run_report(quiet=True)
        elif hasattr(self, "tab_password") and current == str(self.tab_password):
            self.refresh_password_accounts()
        elif hasattr(self, "tab_archive") and current == str(self.tab_archive):
            self.refresh_archive_counts()
        elif hasattr(self, "tab_rcsearch") and current == str(self.tab_rcsearch):
            self.search_rc_receipts()
            self.search_rc_customers()
        elif hasattr(self, "tab_salary") and current == str(self.tab_salary):
            self.refresh_salary_staff_list()
            self.refresh_salary_table()
        theme = self._menu_items.get(current, (None,) * 5 + (None,))[5]
        if theme and hasattr(self, "status_bar"):
            self.status_bar.config(bg=theme["color"], fg="white")

    def add_page_banners(self):
        for key, frame in self._pages:
            theme = PAGE_THEME[key]
            color = theme["color"]
            existing = frame.pack_slaves()
            banner = tk.Frame(frame, bg=color)
            if existing:
                banner.pack(side="top", fill="x", before=existing[0])
            else:
                banner.pack(side="top", fill="x")
            tk.Label(banner, text=theme["icon"], bg=color, fg="white",
                     font=("Segoe UI Emoji", 22)).pack(side="left", padx=(16, 8), pady=6)
            box = tk.Frame(banner, bg=color)
            box.pack(side="left", pady=6)
            tk.Label(box, text=theme["title"], bg=color, fg="white",
                     font=("Segoe UI", 14, "bold")).pack(anchor="w")
            tk.Label(box, text=theme["subtitle"], bg=color,
                     fg=shade_color(color, 1.75), font=("Segoe UI", 9)).pack(anchor="w")

    # ---- chrome -------------------------------------------------------------
    def _setup_style(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("TNotebook.Tab", padding=(14, 8))
        # Tabs are hidden; navigation uses the coloured icon menu bar instead.
        style.layout("Hidden.TNotebook.Tab", [])
        style.configure("Hidden.TNotebook", borderwidth=0, tabmargins=0)

    def build_header(self):
        header = tk.Frame(self, bg="#1d4e89", height=60)
        header.pack(fill="x")
        tk.Label(
            header, text="\U0001F3E5  Clinic Token Generator", bg="#1d4e89", fg="white",
            font=("Segoe UI", 16, "bold"),
        ).pack(side="left", padx=18, pady=12)

        user_frame = tk.Frame(header, bg="#1d4e89")
        user_frame.pack(side="right", padx=18)
        ttk.Button(user_frame, text="\U0001F6AA  Logout", command=self.logout).pack(side="right")
        who = self.user["full_name"] or self.user["username"]
        role_label = "Superadmin" if self.is_superadmin else self.role.title()
        tk.Label(
            user_frame, text="%s  ·  %s" % (who, role_label),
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
            SearchCombobox(form, textvariable=self.var_gender,
                         values=["Male", "Female", "Other"], state="readonly"),
        )
        row(3, "Phone", ttk.Entry(form, textvariable=self.var_phone))
        self.cmb_doctor = SearchCombobox(form, textvariable=self.var_doctor, state="readonly")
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
            card, text="TOKEN NO", bg="#f3f6fb", fg="#5b6b80",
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

        self._print_html(token_receipt_html(token, self.print_cfg), "token_",
                         "Token #%s sent to the default printer" % token["token_no"], "token")

    # ---- tab: queue -----------------------------------------------------
    def build_queue_tab(self):
        top = ttk.Frame(self.tab_queue, padding=(14, 12))
        top.pack(fill="x")

        ttk.Label(top, text="Doctor:").pack(side="left")
        self.var_qdoctor = tk.StringVar()
        self.cmb_qdoctor = SearchCombobox(
            top, textvariable=self.var_qdoctor, state="readonly", width=32
        )
        self.cmb_qdoctor.pack(side="left", padx=8)
        self.cmb_qdoctor.bind("<<ComboboxSelected>>", lambda e: self.refresh_queue())

        ttk.Button(top, text="Call Next", command=self.call_next).pack(side="left", padx=4)
        ttk.Button(top, text="Print Token", command=self.print_selected_token).pack(side="left", padx=4)
        ttk.Button(top, text="Mark Done", command=lambda: self.change_status(STATUS_DONE)).pack(side="left", padx=4)
        ttk.Button(top, text="Skip", command=lambda: self.change_status(STATUS_SKIPPED)).pack(side="left", padx=4)
        ttk.Button(top, text="Re-queue", command=lambda: self.change_status(STATUS_WAITING)).pack(side="left", padx=4)
        ttk.Button(top, text="Cancel Order", command=lambda: self.token_order_action("cancel")).pack(
            side="left", padx=(12, 4))
        ttk.Button(top, text="Return Order", command=lambda: self.token_order_action("return")).pack(
            side="left", padx=4)
        ttk.Button(top, text="Delete", command=self.delete_selected).pack(side="left", padx=4)
        ttk.Button(top, text="Export CSV", command=self.export_today).pack(side="right")
        ttk.Button(top, text="Refresh", command=self.refresh_queue).pack(side="right", padx=6)

        self.lbl_stats = ttk.Label(self.tab_queue, text="", font=("Segoe UI", 10, "bold"))
        self.lbl_stats.pack(anchor="w", padx=16)

        cols = ("token", "patient", "age", "gender", "phone", "doctor", "time", "status", "reason")
        self.tree = self._make_tree(self.tab_queue, cols)

    def _make_tree(self, parent, cols):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, padx=14, pady=10)
        tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        headings = {
            "token": ("Token", 70), "patient": ("Patient", 200), "age": ("Age", 55),
            "gender": ("Gender", 80), "phone": ("Phone", 130), "doctor": ("Doctor", 190),
            "time": ("Issued", 90), "date": ("Date", 100), "status": ("Status", 100),
            "reason": ("Reason (cancel / return)", 230),
        }
        for c in cols:
            text, width = headings[c]
            tree.heading(c, text=text)
            tree.column(c, width=width, anchor="w" if c in ("patient", "reason") else "center")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        tree.tag_configure(STATUS_SERVING, background="#d6f5d6")
        tree.tag_configure(STATUS_DONE, foreground="#8a8a8a")
        tree.tag_configure(STATUS_SKIPPED, foreground="#c0392b")
        tree.tag_configure(STATUS_CANCELLED, foreground="#c0392b", background="#fdeaea")
        tree.tag_configure(STATUS_RETURNED, foreground="#9a5b00", background="#fdf3e1")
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
                    r["status_reason"] or "",
                ),
                tags=(r["status"],),
            )
        s = self.db.day_stats(today, doc_id)
        self.lbl_stats.config(
            text="Today  —  Total: %d    Waiting: %d    Serving: %d    Done: %d    Skipped: %d"
                 "    Cancelled: %d    Returned: %d"
            % (sum(s.values()), s[STATUS_WAITING], s[STATUS_SERVING], s[STATUS_DONE], s[STATUS_SKIPPED],
               s[STATUS_CANCELLED], s[STATUS_RETURNED])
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
            try:
                self.db.set_status(tid, status)
            except ValueError as exc:
                messagebox.showwarning("Cannot change", str(exc))
                return
            self.refresh_queue()
            self.say("Token marked %s" % status)

    def token_order_action(self, action):
        """Cancel Order / Return Order for the token selected in Today's Queue (reason required)."""
        tid = self.selected_token_id()
        if not tid:
            return
        token = self.db.token_by_id(tid)
        if not token:
            return
        cancel = action == "cancel"
        reason = ReasonDialog.ask(
            self, "Cancel Order" if cancel else "Return Order",
            "%s token #%s - %s (%s)" % ("Cancel the order of" if cancel else "Return the order of",
                                         token["token_no"], token["patient_name"], token["doctor_name"]),
            CANCEL_TOKEN_REASONS if cancel else RETURN_TOKEN_REASONS,
            "Cancel order" if cancel else "Return order")
        if reason is None:
            return
        try:
            (self.db.cancel_token if cancel else self.db.return_token)(tid, reason, self.user["username"])
        except ValueError as exc:
            messagebox.showwarning("Cannot %s" % action, str(exc))
            return
        self.refresh_queue()
        self.refresh_prescription_print()
        self.say("Token #%s %s" % (token["token_no"], "cancelled" if cancel else "returned"))

    def delete_selected(self):
        tid = self.selected_token_id()
        if tid and messagebox.askyesno("Delete token", "Delete this token Lifetime?"):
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
            w.writerow(["Token", "Patient", "Age", "Gender", "Phone", "Doctor", "Date", "Issued", "Status",
                        "Notes", "Reason (cancel / return)"])
            for r in rows:
                w.writerow([
                    r["token_no"], r["patient_name"], r["age"], r["gender"], r["phone"],
                    r["doctor_name"], r["visit_date"], r["issued_at"], r["status"], r["notes"],
                    r["status_reason"],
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
        ttk.Button(top, text="Return Order", command=lambda: self.rx_order_action("return")).pack(
            side="right", padx=6
        )
        ttk.Button(top, text="Cancel Order", command=lambda: self.rx_order_action("cancel")).pack(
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
        self.prescription_print_tree.tag_configure(STATUS_CANCELLED, foreground="#c0392b", background="#fdeaea")
        self.prescription_print_tree.tag_configure(STATUS_RETURNED, foreground="#9a5b00", background="#fdf3e1")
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
                    row["status"], self.db.prescription_state(prescriptions),
                ),
                tags=(self.db.prescription_state(prescriptions),),
            )

    @staticmethod
    def _rx_for_print(prescriptions):
        """(rows to show, stamp) - active medicines when there are any, otherwise the cancelled /
        returned ones with a (TITLE, reason) stamp."""
        active = [p for p in prescriptions if _row_value(p, "status", RX_ACTIVE) in (RX_ACTIVE, "")]
        if active or not prescriptions:
            return active, None
        first = prescriptions[0]
        return list(prescriptions), (first["status"].upper(), _row_value(first, "status_reason"))

    def rx_order_action(self, action):
        """Cancel Order / Return Order for the prescription selected in Prescription Print."""
        row, prescriptions = self.selected_print_prescription()
        if not row:
            return
        cancel = action == "cancel"
        reason = ReasonDialog.ask(
            self, "Cancel Order" if cancel else "Return Order",
            "%s for token #%s - %s (%s)" % (
                "Cancel the prescription order" if cancel else "Return the prescription order",
                row["token_no"], row["patient_name"], row["doctor_name"]),
            CANCEL_RX_REASONS if cancel else RETURN_RX_REASONS,
            "Cancel order" if cancel else "Return order")
        if reason is None:
            return
        try:
            (self.db.cancel_prescription if cancel else self.db.return_prescription)(
                row["id"], reason, self.user["username"])
        except ValueError as exc:
            messagebox.showwarning("Cannot %s" % action, str(exc))
            return
        self.refresh_prescription_print()
        try:
            self.prescription_print_tree.selection_set(str(row["id"]))
        except tk.TclError:
            pass
        self.say("Prescription of token #%s %s" % (row["token_no"], "cancelled" if cancel else "returned"))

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
        prescriptions, stamp = self._rx_for_print(prescriptions)
        self.preview_title.config(
            text="PRESCRIPTION" if not stamp else "PRESCRIPTION - ORDER %s" % stamp[0],
            bg="#1d4e89" if not stamp else "#c0392b")
        if not prescriptions:
            self.preview_subtitle.config(text="No prescription has been saved for this patient yet.")
            self.preview_details.config(text="")
            self.preview_notes.config(text="")
            return
        self.preview_subtitle.config(
            text="Clinic Prescription" if not stamp else "Reason: %s" % (stamp[1] or "-"))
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
        prescriptions, stamp = self._rx_for_print(prescriptions) if prescriptions else ([], None)
        if not row or not prescriptions:
            messagebox.showinfo("Nothing to save", "This patient has no saved prescription.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text file", "*.txt")],
            initialfile="prescription_token_%d.txt" % row["token_no"],
        )
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                if stamp:
                    fh.write("*** ORDER %s ***\nReason: %s\n\n" % (stamp[0], stamp[1] or "-"))
                fh.write(self.prescription_slip_text(row, prescriptions))
            self.say("Prescription slip saved to %s" % path)

    def print_prescription(self):
        row, prescriptions = self.selected_print_prescription()
        prescriptions, stamp = self._rx_for_print(prescriptions) if prescriptions else ([], None)
        if not row or not prescriptions:
            messagebox.showinfo("Nothing to print", "This patient has no saved prescription.")
            return
        self._print_html(prescription_receipt_html(row, prescriptions, self.print_cfg, stamp), "prescription_",
                         "Prescription sent to the default printer", "prescription")

    def prescription_html(self, token, rows):
        return prescription_receipt_html(token, rows, self.print_cfg)

    def _print_html(self, html, prefix, done_message, what):
        """Write the receipt to a temp file and print it (or open it in the browser)."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".html", prefix=prefix, delete=False, encoding="utf-8"
        ) as fh:
            fh.write(html)
            path = fh.name
        if not self.print_cfg.get("browser_preview"):
            try:
                os.startfile(path, "print")
                self.say(done_message)
                return
            except (OSError, AttributeError):
                pass          # no "print" action for HTML files here: use the browser instead
        try:
            webbrowser.open("file:///" + os.path.abspath(path).replace("\\", "/"))
            messagebox.showinfo(
                "Print Preview",
                "The %s opened in your browser. Press Ctrl+P, choose your printer and "
                "set the paper size to match Print Settings (%s)." % (what, self._paper_summary()))
        except Exception as exc:
            messagebox.showerror("Print failed", "Could not open the print preview:\n%s" % exc)

    def _paper_summary(self):
        w, h = print_page_size(self.print_cfg)
        return "%g x %g mm, %s" % (round(w, 1), round(h, 1), self.print_cfg["orientation"])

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

    # ---- tab: print settings (receipt style / paper size / orientation) ----------
    def build_print_settings_tab(self):
        wrap = ttk.Frame(self.tab_printset, padding=16)
        wrap.pack(fill="both", expand=True)
        form = ttk.LabelFrame(wrap, text="Receipt and paper", padding=14)
        form.pack(side="left", fill="y")

        cfg = self.print_cfg
        self._ps_ready = False
        self.var_ps_style = tk.StringVar(value=cfg["style"])
        self.var_ps_size = tk.StringVar(value=PRINT_SIZE_BY_KEY[cfg["size_key"]][0])
        self.var_ps_w = tk.StringVar(value="%g" % cfg["custom_w"])
        self.var_ps_h = tk.StringVar(value="%g" % cfg["custom_h"])
        self.var_ps_orient = tk.StringVar(value=cfg["orientation"])
        self.var_ps_browser = tk.IntVar(value=int(cfg["browser_preview"]))

        ttk.Label(form, text="Receipt style", font=("Segoe UI", 10, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w")
        for i, (key, label) in enumerate(RECEIPT_STYLES.items(), start=1):
            ttk.Radiobutton(form, text=label, value=key, variable=self.var_ps_style,
                            command=self._ps_changed).grid(row=i, column=0, columnspan=2,
                                                           sticky="w", pady=2)

        ttk.Label(form, text="Paper size", font=("Segoe UI", 10, "bold")).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(14, 2))
        self.cmb_ps_size = SearchCombobox(
            form, textvariable=self.var_ps_size, state="readonly", width=62,
            values=[label for _k, label, _w, _h in PRINT_SIZES])
        self.cmb_ps_size.grid(row=4, column=0, columnspan=2, sticky="w")
        self.cmb_ps_size.bind("<<ComboboxSelected>>", lambda e: self._ps_changed())

        custom = ttk.Frame(form)
        custom.grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(custom, text="Custom width (mm)").grid(row=0, column=0, sticky="w")
        self.ent_ps_w = ttk.Entry(custom, textvariable=self.var_ps_w, width=8)
        self.ent_ps_w.grid(row=0, column=1, padx=(6, 18))
        ttk.Label(custom, text="Custom height (mm)").grid(row=0, column=2, sticky="w")
        self.ent_ps_h = ttk.Entry(custom, textvariable=self.var_ps_h, width=8)
        self.ent_ps_h.grid(row=0, column=3, padx=6)
        self.var_ps_w.trace_add("write", lambda *a: self._ps_changed())
        self.var_ps_h.trace_add("write", lambda *a: self._ps_changed())

        ttk.Label(form, text="View", font=("Segoe UI", 10, "bold")).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(14, 2))
        orient = ttk.Frame(form)
        orient.grid(row=7, column=0, columnspan=2, sticky="w")
        ttk.Radiobutton(orient, text="Portrait", value="portrait", variable=self.var_ps_orient,
                        command=self._ps_changed).pack(side="left", padx=(0, 18))
        ttk.Radiobutton(orient, text="Landscape", value="landscape", variable=self.var_ps_orient,
                        command=self._ps_changed).pack(side="left")

        ttk.Checkbutton(
            form, text="Always open a print preview in the browser (choose the printer there)",
            variable=self.var_ps_browser, command=self._ps_changed,
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(14, 0))

        self.lbl_ps_info = ttk.Label(form, foreground="#6b7a8c", wraplength=470, justify="left")
        self.lbl_ps_info.grid(row=9, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.lbl_ps_error = ttk.Label(form, foreground="#c0392b", wraplength=470)
        self.lbl_ps_error.grid(row=10, column=0, columnspan=2, sticky="w")

        buttons = ttk.Frame(form)
        buttons.grid(row=11, column=0, columnspan=2, sticky="w", pady=(12, 0))
        ttk.Button(buttons, text="Print sample token",
                   command=lambda: self.print_sample("token")).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Print sample prescription",
                   command=lambda: self.print_sample("prescription")).pack(side="left")
        ttk.Label(form, text="Settings are saved automatically and used for every token and "
                  "prescription print.", foreground="#6b7a8c", wraplength=470).grid(
            row=12, column=0, columnspan=2, sticky="w", pady=(10, 0))

        right = ttk.Frame(wrap)
        right.pack(side="left", fill="both", expand=True, padx=(16, 0))
        preview = ttk.LabelFrame(right, text="Paper preview (to scale)", padding=10)
        preview.pack(fill="both", expand=True)
        self.cv_ps = tk.Canvas(preview, bg="#dfe6ee", highlightthickness=0, width=360, height=440)
        self.cv_ps.pack(fill="both", expand=True)
        self.cv_ps.bind("<Configure>", lambda e: self._draw_paper_preview())

        terms = ttk.LabelFrame(right, text="Terms & conditions (printed at the bottom)", padding=10)
        terms.pack(fill="x", pady=(10, 0))
        self.var_ps_terms = tk.IntVar(value=int(cfg["show_terms"]))
        ttk.Checkbutton(terms, text="Print terms & conditions on receipts",
                        variable=self.var_ps_terms, command=self._ps_changed).grid(
            row=0, column=0, columnspan=2, sticky="w")
        self.txt_ps_terms = {}
        for col, (key, label) in enumerate((("terms_token", "Token slip (one line per condition)"),
                                            ("terms_rx", "Prescription (one line per condition)"))):
            ttk.Label(terms, text=label).grid(row=1, column=col, sticky="w", pady=(8, 2))
            box = tk.Text(terms, width=34, height=5, wrap="word", font=("Segoe UI", 9),
                          undo=True, relief="solid", borderwidth=1)
            box.grid(row=2, column=col, sticky="nsew", padx=(0, 8) if col == 0 else 0)
            box.insert("1.0", cfg[key])
            box.bind("<KeyRelease>", lambda e: self._ps_changed())
            self.txt_ps_terms[key] = box
        terms.columnconfigure(0, weight=1)
        terms.columnconfigure(1, weight=1)
        ttk.Button(terms, text="Reset to default terms", command=self._ps_reset_terms).grid(
            row=3, column=0, sticky="w", pady=(8, 0))
        self._ps_ready = True
        self._ps_changed(save=False)

    def _ps_changed(self, save=True):
        if not getattr(self, "_ps_ready", False):
            return
        size_key = PRINT_SIZE_BY_LABEL.get(self.var_ps_size.get(), "w80")
        is_custom = size_key == "custom"
        state = "normal" if is_custom else "disabled"
        self.ent_ps_w.configure(state=state)
        self.ent_ps_h.configure(state=state)
        error = ""
        if is_custom:
            try:
                cw, ch = float(self.var_ps_w.get()), float(self.var_ps_h.get())
                if not (20 <= cw <= 1000 and 20 <= ch <= 1000):
                    raise ValueError
                self.print_cfg["custom_w"], self.print_cfg["custom_h"] = cw, ch
            except ValueError:
                error = "Enter the width and height as numbers between 20 and 1000 mm."
        self.lbl_ps_error.config(text=error)
        self.print_cfg["show_terms"] = bool(self.var_ps_terms.get())
        for key, box in self.txt_ps_terms.items():
            self.print_cfg[key] = box.get("1.0", "end-1c")[:2000]
        self.print_cfg.update(
            style=self.var_ps_style.get(), size_key=size_key,
            orientation=self.var_ps_orient.get(), browser_preview=bool(self.var_ps_browser.get()))
        if save and not error:
            if not save_print_settings(self.print_cfg):
                self.lbl_ps_error.config(text="Could not save the print settings file.")
        w, h = print_page_size(self.print_cfg)
        roll = PRINT_SIZE_BY_KEY[size_key][2] is None and not is_custom
        self.lbl_ps_info.config(text="Page: %g x %g mm (%s)%s" % (
            round(w, 1), round(h, 1), self.print_cfg["orientation"],
            ". Roll paper: the length follows the content." if roll else ""))
        self._draw_paper_preview()

    def _ps_reset_terms(self):
        for key, box in self.txt_ps_terms.items():
            box.delete("1.0", "end")
            box.insert("1.0", DEFAULT_PRINT_SETTINGS[key])
        self._ps_changed()

    def _draw_paper_preview(self):
        cv = getattr(self, "cv_ps", None)
        if cv is None:
            return
        cv.delete("all")
        cw, ch = max(cv.winfo_width(), 200), max(cv.winfo_height(), 200)
        cfg = self.print_cfg
        content = 105 if getattr(self, "_ps_sample", "token") == "token" else 140
        w, h = print_page_size(cfg, content)
        scale = min((cw - 60) / w, (ch - 60) / h)
        pw, ph = w * scale, h * scale
        x0, y0 = (cw - pw) / 2, (ch - ph) / 2
        colorful = cfg["style"] == "colorful"
        ink = "#263746" if colorful else "#000000"
        cv.create_rectangle(x0 + 4, y0 + 4, x0 + pw + 4, y0 + ph + 4, fill="#b9c4d0", outline="")
        cv.create_rectangle(x0, y0, x0 + pw, y0 + ph, fill="white", outline="#7f8fa6")
        m = max(pw * 0.06, 4)
        # header band, big token number, then rows - a rough picture of the receipt
        head_h = max(ph * 0.09, 10)
        if colorful:
            cv.create_rectangle(x0 + m, y0 + m, x0 + pw - m, y0 + m + head_h, fill="#1d4e89", outline="")
        else:
            cv.create_line(x0 + m, y0 + m, x0 + pw - m, y0 + m, fill="black", width=2)
            cv.create_line(x0 + m, y0 + m + head_h, x0 + pw - m, y0 + m + head_h, fill="black", width=2)
        y = y0 + m + head_h + ph * 0.05
        cv.create_text(x0 + pw / 2, y + ph * 0.05, text="#12", fill="#c0392b" if colorful else "black",
                       font=("Segoe UI", int(max(10, min(pw, ph) * 0.14)), "bold"))
        y += ph * 0.14
        row_h = max(ph * 0.055, 6)
        for i in range(4):
            if y + row_h > y0 + ph - m:
                break
            if colorful and i % 2 == 0:
                cv.create_rectangle(x0 + m, y, x0 + pw - m, y + row_h, fill="#eef4fb", outline="")
            cv.create_line(x0 + m, y + row_h, x0 + pw - m, y + row_h, fill=ink,
                           dash=() if colorful else (2, 2))
            y += row_h
        if cfg.get("show_terms"):             # terms block pinned to the bottom edge
            th = max(ph * 0.16, 14)
            ty = y0 + ph - m - th
            cv.create_rectangle(x0 + m, ty, x0 + pw - m, y0 + ph - m,
                                fill="#f8fbfe" if colorful else "white",
                                outline="#1d4e89" if colorful else "black",
                                dash=() if colorful else (2, 2))
            for i in range(3):
                ly = ty + th * (0.25 + 0.25 * i)
                cv.create_line(x0 + m * 1.6, ly, x0 + pw - m * 1.6 - (pw * 0.15 if i == 2 else 0), ly,
                               fill="#8a97a6")
        cv.create_text(x0 + pw / 2, y0 - 14, text="%g mm" % round(w, 1), fill="#32475d")
        cv.create_text(x0 - 6, y0 + ph / 2, text="%g mm" % round(h, 1), fill="#32475d", angle=90, anchor="s")

    def print_sample(self, what):
        self._ps_sample = what
        if self.lbl_ps_error.cget("text"):
            messagebox.showwarning("Check the size", self.lbl_ps_error.cget("text"))
            return
        if what == "token":
            self._print_html(token_receipt_html(SAMPLE_TOKEN, self.print_cfg), "sample_token_",
                             "Sample token sent to the default printer", "sample token")
        else:
            self._print_html(prescription_receipt_html(
                SAMPLE_TOKEN, SAMPLE_PRESCRIPTION_ROWS, self.print_cfg), "sample_rx_",
                "Sample prescription sent to the default printer", "sample prescription")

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
            self.cmb_mdoctor = SearchCombobox(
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
            self.cmb_med_status = SearchCombobox(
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
        SearchCombobox(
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
            if r["status"] in (STATUS_CANCELLED, STATUS_RETURNED):
                continue                      # cancelled / returned orders get no new medicines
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
        try:
            for name, dose, freq, dur, inst in self.pending_meds:
                self.db.add_prescription(
                    self.selected_med_token["id"], doc_id, name, dose, freq, dur, inst,
                    self.user["username"],
                )
        except ValueError as exc:
            messagebox.showwarning("Cannot save", str(exc))
            self.refresh_med_patients()
            return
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
        SearchCombobox(form, textvariable=self.var_dspec, values=SPECIALIZATIONS, width=24).grid(
            row=1, column=1, pady=6)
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
        SearchCombobox(form, textvariable=self.var_medcat, values=MEDICINE_CATEGORIES, width=24).grid(
            row=1, column=1, pady=6)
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
        DatePickerEntry(top, textvariable=self.var_hfrom, width=12).pack(side="left", padx=6)
        ttk.Label(top, text="To:").pack(side="left")
        DatePickerEntry(top, textvariable=self.var_hto, width=12).pack(side="left", padx=6)
        self.cmb_hdoctor = SearchCombobox(
            top, textvariable=self.var_hdoctor, state="readonly", width=28
        )
        self.cmb_hdoctor.pack(side="left", padx=6)
        ttk.Button(top, text="Search", command=self.run_search).pack(side="left", padx=6)

        ttk.Label(
            self.tab_history,
            text="Dates use YYYY-MM-DD. Leave the name box empty to list everything in range.",
            foreground="#6b7a8c",
        ).pack(anchor="w", padx=16)

        cols = ("token", "patient", "age", "gender", "phone", "doctor", "date", "status", "reason")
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
                    r["status_reason"] or "",
                ),
                tags=(r["status"],),
            )
        self.say("Found %d record(s)" % len(rows))

    # ---- tab: staff (admin only) ---------------------------------------------------
    STAFF_DESIGNATIONS = [
        "Receptionist", "Nurse", "Compounder", "Lab Technician", "Pharmacist", "Accountant",
        "Manager", "Cleaner", "Security Guard", "Ward Boy", "Driver", "Other",
    ]

    def build_staff_tab(self):
        wrap = ttk.Frame(self.tab_staff, padding=14)
        wrap.pack(fill="both", expand=True)

        form = ttk.LabelFrame(wrap, text="Staff details", padding=12)
        form.pack(side="left", fill="y")

        self.var_sname = tk.StringVar()
        self.var_sdesig = tk.StringVar()
        self.var_sphone = tk.StringVar()
        self.var_scnic = tk.StringVar()
        self.var_saddress = tk.StringVar()
        self.var_sjoin = tk.StringVar(value=date.today().isoformat())
        self.var_ssalary = tk.StringVar(value="0")
        self.var_sactive = tk.IntVar(value=1)
        self.var_ssearch = tk.StringVar()
        self.editing_staff_id = None
        self._staff_photo = None            # photo bytes of the staff member being edited
        self._staff_photo_img = None        # Tk image reference

        photo_box = ttk.Frame(form)
        photo_box.grid(row=0, column=0, columnspan=2, pady=(0, 10))
        self.lbl_staff_photo = tk.Label(
            photo_box, text="No picture", width=20, height=9, bg="#eef2f7", fg="#6b7a8c",
            bd=1, relief="solid",
        )
        self.lbl_staff_photo.pack()
        pbtns = ttk.Frame(photo_box)
        pbtns.pack(pady=(6, 0))
        ttk.Button(pbtns, text="Choose picture...", command=self.choose_staff_photo).pack(
            side="left", padx=3)
        ttk.Button(pbtns, text="Remove", command=self.clear_staff_photo).pack(side="left", padx=3)

        def field(r, label, widget):
            ttk.Label(form, text=label).grid(row=r, column=0, sticky="w", pady=5, padx=(0, 8))
            widget.grid(row=r, column=1, sticky="ew", pady=5)

        field(1, "Name *", ttk.Entry(form, textvariable=self.var_sname, width=26))
        field(2, "Designation", SearchCombobox(
            form, textvariable=self.var_sdesig, values=self.STAFF_DESIGNATIONS, width=24))
        field(3, "Phone", ttk.Entry(form, textvariable=self.var_sphone, width=26))
        field(4, "CNIC", ttk.Entry(form, textvariable=self.var_scnic, width=26))
        field(5, "Address", ttk.Entry(form, textvariable=self.var_saddress, width=26))
        field(6, "Joining date", DatePickerEntry(form, textvariable=self.var_sjoin, width=14))
        field(7, "Monthly salary (Rs)", ttk.Entry(form, textvariable=self.var_ssalary, width=16))
        ttk.Checkbutton(form, text="Active", variable=self.var_sactive).grid(
            row=8, column=1, sticky="w", pady=5)
        bar = ttk.Frame(form)
        bar.grid(row=9, column=0, columnspan=2, pady=(10, 0))
        ttk.Button(bar, text="Save", command=self.save_staff).pack(side="left", padx=4)
        ttk.Button(bar, text="New", command=self.reset_staff_form).pack(side="left", padx=4)
        ttk.Button(bar, text="Delete", command=self.remove_staff).pack(side="left", padx=4)

        right = ttk.Frame(wrap)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))
        srow = ttk.Frame(right)
        srow.pack(fill="x", pady=(0, 8))
        ttk.Label(srow, text="Search:").pack(side="left")
        e = ttk.Entry(srow, textvariable=self.var_ssearch, width=30)
        e.pack(side="left", padx=6)
        e.bind("<KeyRelease>", lambda ev: self.refresh_staff_table())
        ttk.Label(srow, text="name, designation, phone or CNIC", foreground="#6b7a8c").pack(
            side="left")

        cols = ("name", "desig", "phone", "cnic", "join", "salary", "active")
        frame = ttk.Frame(right)
        frame.pack(fill="both", expand=True)
        self.staff_tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        for c, text, w in (("name", "Name", 160), ("desig", "Designation", 120),
                           ("phone", "Phone", 105), ("cnic", "CNIC", 130),
                           ("join", "Joined", 90), ("salary", "Salary (Rs)", 90),
                           ("active", "Active", 55)):
            self.staff_tree.heading(c, text=text)
            self.staff_tree.column(c, width=w, anchor="w" if c in ("name", "desig") else "center")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.staff_tree.yview)
        self.staff_tree.configure(yscrollcommand=vsb.set)
        self.staff_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.staff_tree.tag_configure("inactive", foreground="#8a8a8a")
        self.staff_tree.bind("<<TreeviewSelect>>", self.load_staff_into_form)
        self.refresh_staff_table()

    @staticmethod
    def parse_amount(text, label="Amount"):
        text = (text or "").replace(",", "").strip()
        if not text:
            return 0.0
        try:
            value = float(text)
        except ValueError:
            raise ValueError("%s must be a number." % label)
        if value < 0:
            raise ValueError("%s cannot be negative." % label)
        return value

    @staticmethod
    def money(value):
        return "{:,.2f}".format(float(value or 0)).rstrip("0").rstrip(".")

    def _show_staff_photo(self):
        img = photo_from_bytes(self._staff_photo, 150)
        self._staff_photo_img = img
        if img is not None:
            self.lbl_staff_photo.config(image=img, text="", width=150, height=150)
        else:
            self.lbl_staff_photo.config(image="", text="No picture", width=20, height=9)

    def choose_staff_photo(self):
        path = filedialog.askopenfilename(
            title="Choose staff picture",
            filetypes=[("Pictures", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            self._staff_photo = prepare_photo_bytes(path)
        except Exception as exc:
            messagebox.showerror("Picture error", "Could not use this picture:\n\n%s" % exc)
            return
        self._show_staff_photo()

    def clear_staff_photo(self):
        self._staff_photo = None
        self._show_staff_photo()

    def refresh_staff_table(self):
        if not hasattr(self, "staff_tree"):
            return
        self.staff_tree.delete(*self.staff_tree.get_children())
        for s in self.db.list_staff(term=self.var_ssearch.get().strip() or None):
            self.staff_tree.insert(
                "", "end", iid=str(s["id"]),
                values=(s["name"], s["designation"] or "-", s["phone"] or "-", s["cnic"] or "-",
                        s["join_date"] or "-", self.money(s["base_salary"]),
                        "Yes" if s["active"] else "No"),
                tags=() if s["active"] else ("inactive",),
            )

    def reset_staff_form(self):
        self.editing_staff_id = None
        self.var_sname.set("")
        self.var_sdesig.set("")
        self.var_sphone.set("")
        self.var_scnic.set("")
        self.var_saddress.set("")
        self.var_sjoin.set(date.today().isoformat())
        self.var_ssalary.set("0")
        self.var_sactive.set(1)
        self.clear_staff_photo()
        if self.staff_tree.selection():
            self.staff_tree.selection_remove(self.staff_tree.selection())

    def load_staff_into_form(self, _event=None):
        sel = self.staff_tree.selection()
        if not sel:
            return
        s = self.db.get_staff(int(sel[0]))
        if not s:
            return
        self.editing_staff_id = s["id"]
        self.var_sname.set(s["name"])
        self.var_sdesig.set(s["designation"] or "")
        self.var_sphone.set(s["phone"] or "")
        self.var_scnic.set(s["cnic"] or "")
        self.var_saddress.set(s["address"] or "")
        self.var_sjoin.set(s["join_date"] or "")
        self.var_ssalary.set(self.money(s["base_salary"]))
        self.var_sactive.set(1 if s["active"] else 0)
        self._staff_photo = bytes(s["photo"]) if s["photo"] else None
        self._show_staff_photo()

    def save_staff(self):
        name = self.var_sname.get().strip()
        if not name:
            messagebox.showwarning("Missing name", "Enter the staff member's name.")
            return
        try:
            salary = self.parse_amount(self.var_ssalary.get(), "Monthly salary")
        except ValueError as exc:
            messagebox.showwarning("Invalid salary", str(exc))
            return
        join = self.var_sjoin.get().strip() or date.today().isoformat()
        try:
            datetime.strptime(join, "%Y-%m-%d")
        except ValueError:
            messagebox.showwarning("Bad date", "Joining date must look like 2026-09-20.")
            return
        args = (
            name, self.var_sdesig.get().strip(), self.var_sphone.get().strip(),
            self.var_scnic.get().strip(), self.var_saddress.get().strip(), join, salary,
            self._staff_photo,
        )
        if self.editing_staff_id:
            self.db.update_staff(self.editing_staff_id, *args, self.var_sactive.get())
        else:
            self.db.add_staff(*args, self.var_sactive.get())
        self.reset_staff_form()
        self.refresh_staff_table()
        self.refresh_salary_staff_list()
        self.say("Staff saved")

    def remove_staff(self):
        if not self.editing_staff_id:
            messagebox.showinfo("No selection", "Select a staff member from the list.")
            return
        if not messagebox.askyesno(
            "Delete staff",
            "Delete this staff member and ALL of their salary records?\n\n"
            "Tip: untick 'Active' and Save instead to keep the history.",
        ):
            return
        self.db.delete_staff(self.editing_staff_id)
        self.reset_staff_form()
        self.refresh_staff_table()
        self.refresh_salary_staff_list()
        self.refresh_salary_table()
        self.say("Staff removed")

    # ---- tab: staff salary (admin only) -----------------------------------------------
    def _month_choices(self):
        today = date.today()
        labels, mapping = [], {}
        for offset in range(12, -37, -1):                 # 12 months ahead ... 36 back
            index = today.year * 12 + today.month - 1 + offset
            year, month = divmod(index, 12)
            label = "%s %d" % (calendar.month_name[month + 1], year)
            labels.append(label)
            mapping[label] = "%04d-%02d" % (year, month + 1)
        return labels, mapping

    def current_salary_month(self):
        return self._month_map.get(self.var_smonth.get())

    def build_salary_tab(self):
        wrap = ttk.Frame(self.tab_salary, padding=14)
        wrap.pack(fill="both", expand=True)

        labels, self._month_map = self._month_choices()
        today = date.today()
        self.var_smonth = tk.StringVar(
            value="%s %d" % (calendar.month_name[today.month], today.year))
        self.var_sstaff = tk.StringVar()
        self.var_sbase = tk.StringVar(value="0")
        self.var_sallow = tk.StringVar(value="0")
        self.var_sbonus = tk.StringVar(value="0")
        self.var_sdeduct = tk.StringVar(value="0")
        self.var_snotes = tk.StringVar()
        self.var_snet = tk.StringVar(value="0")
        self.salary_staff_map = {}
        self.editing_salary_id = None

        top = ttk.Frame(wrap)
        top.pack(fill="x")
        ttk.Label(top, text="Month:").pack(side="left")
        self.cmb_smonth = SearchCombobox(
            top, textvariable=self.var_smonth, values=labels, state="readonly", width=18)
        self.cmb_smonth.pack(side="left", padx=6)
        self.cmb_smonth.bind("<<ComboboxSelected>>", lambda e: self.refresh_salary_table())
        ttk.Button(top, text="Generate salary sheet for all active staff",
                   command=self.generate_month_salaries).pack(side="left", padx=8)
        ttk.Button(top, text="Export CSV", command=self.export_salary_csv).pack(side="right")

        form = ttk.LabelFrame(wrap, text="Salary entry (month above)", padding=10)
        form.pack(fill="x", pady=(10, 8))
        ttk.Label(form, text="Staff").grid(row=0, column=0, sticky="w")
        self.cmb_sstaff = SearchCombobox(
            form, textvariable=self.var_sstaff, state="readonly", width=30)
        self.cmb_sstaff.grid(row=1, column=0, padx=(0, 10), sticky="w")
        self.cmb_sstaff.bind("<<ComboboxSelected>>", lambda e: self.on_salary_staff_chosen())
        for col, (text, var) in enumerate((
            ("Base salary", self.var_sbase), ("Allowances", self.var_sallow),
            ("Bonus", self.var_sbonus), ("Deductions", self.var_sdeduct)), start=1):
            ttk.Label(form, text=text).grid(row=0, column=col, sticky="w")
            ttk.Entry(form, textvariable=var, width=12).grid(row=1, column=col, padx=(0, 10))
            var.trace_add("write", lambda *a: self.update_net_label())
        ttk.Label(form, text="Net salary").grid(row=0, column=5, sticky="w")
        tk.Label(form, textvariable=self.var_snet, font=("Segoe UI", 12, "bold"),
                 fg="#00695c").grid(row=1, column=5, sticky="w")
        ttk.Label(form, text="Notes").grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(form, textvariable=self.var_snotes).grid(
            row=3, column=0, columnspan=4, sticky="ew", padx=(0, 10))
        bar = ttk.Frame(form)
        bar.grid(row=3, column=4, columnspan=2, sticky="e")
        ttk.Button(bar, text="Save", command=self.save_salary).pack(side="left", padx=2)
        ttk.Button(bar, text="Mark Paid", command=lambda: self.set_paid(True)).pack(
            side="left", padx=2)
        ttk.Button(bar, text="Mark Unpaid", command=lambda: self.set_paid(False)).pack(
            side="left", padx=2)
        ttk.Button(bar, text="Delete", command=self.remove_salary).pack(side="left", padx=2)
        ttk.Button(bar, text="Clear", command=self.clear_salary_form).pack(side="left", padx=2)

        self.lbl_salary_total = ttk.Label(wrap, text="", font=("Segoe UI", 10, "bold"))
        self.lbl_salary_total.pack(anchor="w", pady=(0, 4))

        cols = ("staff", "desig", "base", "allow", "bonus", "deduct", "net", "status", "paidon")
        frame = ttk.Frame(wrap)
        frame.pack(fill="both", expand=True)
        self.salary_tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        for c, text, w in (("staff", "Staff", 160), ("desig", "Designation", 110),
                           ("base", "Base", 85), ("allow", "Allowances", 85),
                           ("bonus", "Bonus", 75), ("deduct", "Deductions", 85),
                           ("net", "Net salary", 95), ("status", "Status", 70),
                           ("paidon", "Paid on", 90)):
            self.salary_tree.heading(c, text=text)
            self.salary_tree.column(c, width=w, anchor="w" if c in ("staff", "desig") else "center")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.salary_tree.yview)
        self.salary_tree.configure(yscrollcommand=vsb.set)
        self.salary_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.salary_tree.tag_configure("paid", background="#dcf5e7")
        self.salary_tree.tag_configure("unpaid", background="#fff4dc")
        self.salary_tree.bind("<<TreeviewSelect>>", self.load_salary_into_form)

        self.refresh_salary_staff_list()
        self.refresh_salary_table()

    def refresh_salary_staff_list(self):
        if not hasattr(self, "cmb_sstaff"):
            return
        self.salary_staff_map = {}
        labels = []
        for s in self.db.list_staff(only_active=True):
            label = "%s (%s)" % (s["name"], s["designation"] or "Staff")
            self.salary_staff_map[label] = s["id"]
            labels.append(label)
        self.cmb_sstaff["values"] = labels
        if self.var_sstaff.get() not in labels:
            self.var_sstaff.set("")

    def update_net_label(self):
        try:
            net = Database._net(
                self.parse_amount(self.var_sbase.get()), self.parse_amount(self.var_sallow.get()),
                self.parse_amount(self.var_sbonus.get()), self.parse_amount(self.var_sdeduct.get()),
            )
            self.var_snet.set(self.money(net))
        except ValueError:
            self.var_snet.set("-")

    def on_salary_staff_chosen(self):
        staff_id = self.salary_staff_map.get(self.var_sstaff.get())
        month = self.current_salary_month()
        if not staff_id or not month:
            return
        row = self.db.get_salary(staff_id, month)
        if row:                                           # already has a row this month
            self.editing_salary_id = row["id"]
            self.var_sbase.set(self.money(row["base_salary"]))
            self.var_sallow.set(self.money(row["allowances"]))
            self.var_sbonus.set(self.money(row["bonus"]))
            self.var_sdeduct.set(self.money(row["deductions"]))
            self.var_snotes.set(row["notes"] or "")
        else:
            staff = self.db.get_staff(staff_id)
            self.editing_salary_id = None
            self.var_sbase.set(self.money(staff["base_salary"]))
            self.var_sallow.set("0")
            self.var_sbonus.set("0")
            self.var_sdeduct.set("0")
            self.var_snotes.set("")

    def clear_salary_form(self):
        self.editing_salary_id = None
        self.var_sstaff.set("")
        for v in (self.var_sbase, self.var_sallow, self.var_sbonus, self.var_sdeduct):
            v.set("0")
        self.var_snotes.set("")
        if self.salary_tree.selection():
            self.salary_tree.selection_remove(self.salary_tree.selection())

    def refresh_salary_table(self):
        if not hasattr(self, "salary_tree"):
            return
        month = self.current_salary_month()
        self.salary_tree.delete(*self.salary_tree.get_children())
        total = paid_total = 0.0
        rows = self.db.list_salaries(month) if month else []
        for r in rows:
            total += r["net_salary"]
            if r["paid"]:
                paid_total += r["net_salary"]
            self.salary_tree.insert(
                "", "end", iid=str(r["id"]),
                values=(r["staff_name"], r["designation"] or "-", self.money(r["base_salary"]),
                        self.money(r["allowances"]), self.money(r["bonus"]),
                        self.money(r["deductions"]), self.money(r["net_salary"]),
                        "Paid" if r["paid"] else "Unpaid", r["paid_date"] or "-"),
                tags=("paid" if r["paid"] else "unpaid",),
            )
        self.lbl_salary_total.config(
            text="%s  -  Staff: %d    Total net: Rs %s    Paid: Rs %s    Unpaid: Rs %s" % (
                self.var_smonth.get(), len(rows), self.money(total), self.money(paid_total),
                self.money(total - paid_total)))
        self.clear_salary_form()

    def load_salary_into_form(self, _event=None):
        sel = self.salary_tree.selection()
        if not sel:
            return
        month = self.current_salary_month()
        for r in self.db.list_salaries(month):
            if str(r["id"]) == sel[0]:
                self.editing_salary_id = r["id"]
                label = "%s (%s)" % (r["staff_name"], r["designation"] or "Staff")
                self.var_sstaff.set(label)
                self.salary_staff_map.setdefault(label, r["staff_id"])
                self.var_sbase.set(self.money(r["base_salary"]))
                self.var_sallow.set(self.money(r["allowances"]))
                self.var_sbonus.set(self.money(r["bonus"]))
                self.var_sdeduct.set(self.money(r["deductions"]))
                self.var_snotes.set(r["notes"] or "")
                return

    def generate_month_salaries(self):
        month = self.current_salary_month()
        if not month:
            return
        if not self.db.list_staff(only_active=True):
            messagebox.showinfo("No staff", "Add staff members first (Staff panel).")
            return
        created = self.db.generate_salaries(month)
        self.refresh_salary_table()
        if created:
            self.say("Created %d salary row(s) for %s" % (created, self.var_smonth.get()))
        else:
            messagebox.showinfo("Already done", "Every active staff member already has a "
                                                "salary row for this month.")

    def save_salary(self):
        month = self.current_salary_month()
        staff_id = self.salary_staff_map.get(self.var_sstaff.get())
        if not staff_id:
            messagebox.showwarning("Select staff", "Choose a staff member first.")
            return
        try:
            base = self.parse_amount(self.var_sbase.get(), "Base salary")
            allow = self.parse_amount(self.var_sallow.get(), "Allowances")
            bonus = self.parse_amount(self.var_sbonus.get(), "Bonus")
            deduct = self.parse_amount(self.var_sdeduct.get(), "Deductions")
        except ValueError as exc:
            messagebox.showwarning("Invalid amount", str(exc))
            return
        self.db.save_salary(staff_id, month, base, allow, bonus, deduct,
                            self.var_snotes.get().strip())
        self.refresh_salary_table()
        self.say("Salary saved for %s" % self.var_smonth.get())

    def set_paid(self, paid):
        sel = self.salary_tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Select a salary row in the list.")
            return
        self.db.set_salary_paid(int(sel[0]), paid)
        self.refresh_salary_table()
        self.say("Marked as %s" % ("paid" if paid else "unpaid"))

    def remove_salary(self):
        sel = self.salary_tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Select a salary row in the list.")
            return
        if not messagebox.askyesno("Delete salary", "Delete this salary row?"):
            return
        self.db.delete_salary(int(sel[0]))
        self.refresh_salary_table()
        self.say("Salary row deleted")

    def export_salary_csv(self):
        month = self.current_salary_month()
        rows = self.db.list_salaries(month) if month else []
        if not rows:
            messagebox.showinfo("Nothing to export", "No salary rows for this month.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", initialfile="salary_%s.csv" % month,
            filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["Month", "Staff", "Designation", "Base", "Allowances", "Bonus",
                        "Deductions", "Net salary", "Status", "Paid on", "Notes"])
            for r in rows:
                w.writerow([r["month"], r["staff_name"], r["designation"], r["base_salary"],
                            r["allowances"], r["bonus"], r["deductions"], r["net_salary"],
                            "Paid" if r["paid"] else "Unpaid", r["paid_date"], r["notes"]])
        self.say("Saved %s" % path)

    # ---- tab: date reports (admin only) ---------------------------------------------------
    def build_reports_tab(self):
        top = ttk.Frame(self.tab_reports, padding=(14, 12, 14, 4))
        top.pack(fill="x")
        self.var_rtable = tk.StringVar(value=list(Database.REPORT_TABLES)[0])
        self.var_rfrom = tk.StringVar(value=date.today().replace(day=1).isoformat())
        self.var_rto = tk.StringVar(value=date.today().isoformat())

        ttk.Label(top, text="Table:").pack(side="left")
        cmb = SearchCombobox(top, textvariable=self.var_rtable, state="readonly", width=18,
                             values=list(Database.REPORT_TABLES))
        cmb.pack(side="left", padx=6)
        cmb.bind("<<ComboboxSelected>>", lambda e: self.run_report())
        ttk.Label(top, text="From:").pack(side="left", padx=(8, 0))
        DatePickerEntry(top, textvariable=self.var_rfrom, width=12).pack(side="left", padx=6)
        ttk.Label(top, text="To:").pack(side="left")
        DatePickerEntry(top, textvariable=self.var_rto, width=12).pack(side="left", padx=6)
        ttk.Button(top, text="Show", command=self.run_report).pack(side="left", padx=6)
        ttk.Button(top, text="Export CSV", command=self.export_report_csv).pack(side="right")

        quick = ttk.Frame(self.tab_reports, padding=(14, 0, 14, 4))
        quick.pack(fill="x")
        ttk.Label(quick, text="Quick range:", foreground="#6b7a8c").pack(side="left")
        for text, key in (("Today", "today"), ("This week", "week"), ("This month", "month"),
                          ("Last 30 days", "30"), ("This year", "year"), ("All dates", "all")):
            ttk.Button(quick, text=text, command=lambda k=key: self.set_quick_range(k)).pack(
                side="left", padx=3)
        self.lbl_report_count = ttk.Label(self.tab_reports, text="", font=("Segoe UI", 10, "bold"))
        self.lbl_report_count.pack(anchor="w", padx=16)

        frame = ttk.Frame(self.tab_reports)
        frame.pack(fill="both", expand=True, padx=14, pady=8)
        self.report_tree = ttk.Treeview(frame, show="headings", selectmode="browse")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.report_tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.report_tree.xview)
        self.report_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.report_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self._report_data = ([], [])
        self.run_report(quiet=True)

    def set_quick_range(self, key):
        today = date.today()
        if key == "today":
            start, end = today, today
        elif key == "week":
            start, end = today - timedelta(days=today.weekday()), today
        elif key == "month":
            start, end = today.replace(day=1), today
        elif key == "30":
            start, end = today - timedelta(days=29), today
        elif key == "year":
            start, end = today.replace(month=1, day=1), today
        else:
            start = end = None                       # all dates
        self.var_rfrom.set(start.isoformat() if start else "")
        self.var_rto.set(end.isoformat() if end else "")
        self.run_report()

    def run_report(self, quiet=False):
        bounds = []
        for var, label, default in ((self.var_rfrom, "From", "0001-01-01"),
                                    (self.var_rto, "To", "9999-12-31")):
            val = var.get().strip()
            if val:
                try:
                    datetime.strptime(val, "%Y-%m-%d")
                except ValueError:
                    if not quiet:
                        messagebox.showwarning("Bad date",
                                               "%s date must look like 2026-09-20." % label)
                    return
            bounds.append(val or default)
        if bounds[0] > bounds[1]:
            if not quiet:
                messagebox.showwarning("Bad range", "The From date is after the To date.")
            return
        label = self.var_rtable.get()
        if label not in Database.REPORT_TABLES:
            return
        columns, rows = self.db.report_rows(label, bounds[0], bounds[1])
        self._report_data = (columns, rows)
        tree = self.report_tree
        tree.delete(*tree.get_children())
        tree["columns"] = columns
        for i, name in enumerate(columns):
            longest = max([len(name)] + [len(str(r[i])) for r in rows[:200] if r[i] is not None])
            tree.heading(name, text=name)
            tree.column(name, width=min(max(longest * 8 + 16, 70), 280), anchor="w", stretch=False)
        for r in rows:
            tree.insert("", "end", values=["" if v is None else v for v in r])
        shown_from = self.var_rfrom.get().strip() or "the beginning"
        shown_to = self.var_rto.get().strip() or "today and later"
        self.lbl_report_count.config(
            text="%s: %d record(s) from %s to %s" % (label, len(rows), shown_from, shown_to))
        if not quiet:
            self.say("%s: %d record(s) found" % (label, len(rows)))

    def export_report_csv(self):
        columns, rows = self._report_data
        if not rows:
            messagebox.showinfo("Nothing to export", "There are no records in this list.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            initialfile="%s_%s_to_%s.csv" % (
                self.var_rtable.get().lower().replace(" / ", "_").replace(" ", "_"),
                self.var_rfrom.get().strip() or "start", self.var_rto.get().strip() or "end"),
            filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(columns)
            w.writerows(rows)
        self.say("Saved %s" % path)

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
        role_combo = SearchCombobox(
            form, textvariable=self.var_urole, state="readonly", values=ROLES, width=21
        )
        role_combo.grid(row=4, column=1, pady=6)
        role_combo.bind("<<ComboboxSelected>>", lambda e: self.toggle_udoctor())
        ttk.Label(form, text="Linked doctor").grid(row=5, column=0, sticky="w", pady=6)
        self.cmb_udoctor = SearchCombobox(form, textvariable=self.var_udoctor, state="readonly", width=21)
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
        if (
            (role == "superadmin" and username != "superadmin")
            or (role != "superadmin" and username.casefold() == "superadmin")
        ):
            messagebox.showwarning(
                "Invalid superadmin",
                "The superadmin role must use the reserved username 'superadmin'.",
            )
            return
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
        if not self.is_superadmin and role == "superadmin":
            messagebox.showinfo(
                "Superadmin configured",
                "Sign in again using the new superadmin account. User management "
                "is now restricted to superadmin.",
            )
            self._stop_clock()
            self.db.conn.close()
            self.destroy()
            LoginWindow().mainloop()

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
    # ---- tab: import data from Word / Excel (superadmin only) ---------------------
    def build_import_tab(self):
        wrap = ttk.Frame(self.tab_import, padding=16)
        wrap.pack(fill="both", expand=True)
        form = ttk.LabelFrame(wrap, text="Import data from a Word, Excel or CSV file", padding=14)
        form.pack(fill="x")

        self.var_imp_table = tk.StringVar(value=list(IMPORT_SPECS)[0])
        self.var_imp_file = tk.StringVar()
        self.var_imp_mode = tk.StringVar(value="skip")
        self.var_imp_strict = tk.IntVar(value=0)

        ttk.Label(form, text="Table").grid(row=0, column=0, sticky="w")
        self.cmb_imp_table = SearchCombobox(form, textvariable=self.var_imp_table, state="readonly",
                                            width=28, values=list(IMPORT_SPECS))
        self.cmb_imp_table.grid(row=0, column=1, sticky="w", padx=(10, 0), pady=4)
        self.cmb_imp_table.bind("<<ComboboxSelected>>", lambda e: self._imp_table_changed())
        ttk.Button(form, text="Save empty template...", command=self.save_import_template).grid(
            row=0, column=2, padx=(14, 0))

        self.lbl_imp_columns = ttk.Label(form, foreground="#44566a", wraplength=720, justify="left")
        self.lbl_imp_columns.grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 8))

        ttk.Label(form, text="File").grid(row=2, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.var_imp_file, width=62).grid(
            row=2, column=1, sticky="w", padx=(10, 0), pady=4)
        ttk.Button(form, text="Browse...", command=self.browse_import_file).grid(
            row=2, column=2, padx=(14, 0))

        ttk.Label(form, text="Rows that already exist").grid(row=3, column=0, sticky="w", pady=(8, 0))
        opts = ttk.Frame(form)
        opts.grid(row=3, column=1, columnspan=2, sticky="w", padx=(10, 0), pady=(8, 0))
        ttk.Radiobutton(opts, text="Skip them", value="skip", variable=self.var_imp_mode).pack(
            side="left", padx=(0, 18))
        ttk.Radiobutton(opts, text="Update them with the file's values", value="update",
                        variable=self.var_imp_mode).pack(side="left")
        ttk.Checkbutton(form, text="Cancel the whole import if any row has an error",
                        variable=self.var_imp_strict).grid(
            row=4, column=1, columnspan=2, sticky="w", padx=(10, 0), pady=(8, 0))

        buttons = ttk.Frame(form)
        buttons.grid(row=5, column=1, columnspan=2, sticky="w", padx=(10, 0), pady=(12, 0))
        ttk.Button(buttons, text="Import data", command=self.import_data).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Clear log", command=self._imp_clear_log).pack(side="left")

        ttk.Label(
            wrap, foreground="#6b7a8c", wraplength=900, justify="left",
            text=("The first row of each Word table / Excel sheet must be the column names (any order, "
                  "upper or lower case). Excel files may have several sheets and Word files several tables; "
                  "every one that has the required columns is imported. Rows with a problem are skipped and "
                  "every problem is printed in the terminal window the program was started from. Password "
                  "cells are stored as hashes - delete the file afterwards."),
        ).pack(anchor="w", pady=(10, 6))

        logbox = ttk.LabelFrame(wrap, text="Import log", padding=6)
        logbox.pack(fill="both", expand=True)
        self.txt_imp_log = tk.Text(logbox, height=12, wrap="word", state="disabled",
                                   font=("Consolas", 9), relief="flat", background="#f8fafc")
        scroll = ttk.Scrollbar(logbox, command=self.txt_imp_log.yview)
        self.txt_imp_log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.txt_imp_log.pack(side="left", fill="both", expand=True)
        self._imp_table_changed()

    def _imp_table_changed(self):
        spec = IMPORT_SPECS.get(self.var_imp_table.get())
        if spec:
            self.lbl_imp_columns.config(text="Columns (* = required): " + ", ".join(
                c["header"] + ("*" if c["required"] else "") for c in spec["columns"]))

    def _imp_log(self, text):
        self.txt_imp_log.configure(state="normal")
        self.txt_imp_log.insert("end", text + "\n")
        self.txt_imp_log.see("end")
        self.txt_imp_log.configure(state="disabled")

    def _imp_clear_log(self):
        self.txt_imp_log.configure(state="normal")
        self.txt_imp_log.delete("1.0", "end")
        self.txt_imp_log.configure(state="disabled")

    def browse_import_file(self):
        path = filedialog.askopenfilename(
            title="Choose the Word, Excel or CSV file",
            filetypes=[("Word, Excel or CSV", "*.xlsx *.xlsm *.docx *.csv"), ("Excel", "*.xlsx *.xlsm"),
                       ("Word", "*.docx"), ("CSV", "*.csv"), ("All files", "*.*")])
        if path:
            self.var_imp_file.set(path)

    def save_import_template(self):
        label = self.var_imp_table.get()
        path = filedialog.asksaveasfilename(
            title="Save the empty template", defaultextension=".xlsx",
            initialfile="import_%s.xlsx" % label.lower().replace(" ", "_"),
            filetypes=[("Excel", "*.xlsx"), ("Word", "*.docx")])
        if not path:
            return
        try:
            write_import_template(path, label)
        except (ImportFileError, OSError) as exc:
            import_log("TEMPLATE ERROR [%s]: %s" % (label, exc))
            messagebox.showerror("Template", str(exc))
            return
        self._imp_log("Template for %s saved: %s" % (label, path))

    def import_data(self):
        if not self.is_superadmin:                       # never trust the menu alone
            messagebox.showerror("Not allowed", "Only the superadmin can import data.")
            return
        label = self.var_imp_table.get()
        spec = IMPORT_SPECS.get(label)
        path = self.var_imp_file.get().strip().strip('"')
        if not spec:
            messagebox.showwarning("Choose a table", "Choose the table to import into.")
            return
        if not path:
            messagebox.showwarning("Choose a file", "Choose the Word, Excel or CSV file first.")
            return
        mode = self.var_imp_mode.get()
        strict = bool(self.var_imp_strict.get())
        if not messagebox.askyesno(
                "Import data",
                "Import %s from:\n%s\n\nExisting rows will be %s.\n%s\n\nContinue?" % (
                    label, path, "updated" if mode == "update" else "skipped",
                    "The whole import is cancelled if any row has an error." if strict else "")):
            return

        name = os.path.basename(path)
        self._imp_log("--- %s  |  %s  |  %s" % (datetime.now().strftime("%H:%M:%S"), label, name))
        wait = WaitingWindow(self, "Importing %s...\nPlease wait." % label)
        totals = {"added": 0, "updated": 0, "skipped": 0, "errors": 0}
        failed = ""
        aborted = False
        try:
            blocks, notes = read_import_file(path, spec["columns"])
            for note in notes:
                self._imp_log(note)
                import_log("IMPORT NOTE [%s] %s: %s" % (label, name, note))
            for source, rows in blocks:
                result = self.db.import_rows(
                    label, rows, mode, strict,
                    progress=lambda done, total: (wait.set_text("Importing %s... %d / %d" % (label, done, total)),
                                                  wait.update()))
                for key in ("added", "updated", "skipped"):
                    totals[key] += result[key]
                totals["errors"] += len(result["errors"])
                aborted = aborted or result["aborted"]
                for row_number, message in result["errors"]:
                    import_log("IMPORT ERROR [%s] %s, %s, row %d: %s" % (label, name, source, row_number, message))
                    if totals["errors"] <= 200:
                        self._imp_log("  %s row %d: %s" % (source, row_number, message))
                self._imp_log("%s: %d added, %d updated, %d skipped, %d with errors" % (
                    source, result["added"], result["updated"], result["skipped"], len(result["errors"])))
                if aborted:
                    break
        except ImportFileError as exc:
            failed = str(exc)
            import_log("IMPORT ERROR [%s] %s: %s" % (label, name, failed))
        except Exception as exc:                          # never crash the program on a bad file
            failed = "Unexpected error: %s" % exc
            import_log("IMPORT ERROR [%s] %s: %s" % (label, name, failed))
            try:
                self.db.conn.rollback()
            except Exception:
                pass
        finally:
            wait.close()

        if failed:
            self._imp_log("FAILED: " + failed)
            messagebox.showerror("Import failed", failed + "\n\n(The details are also in the terminal.)")
            return
        if aborted:
            self._imp_log("Import cancelled - nothing was saved.")
            messagebox.showwarning(
                "Import cancelled", "%d row(s) had errors, so nothing was imported.\n"
                "The errors are listed in the log and in the terminal." % totals["errors"])
            return
        if totals["errors"] > 200:
            self._imp_log("... %d more error(s) are only in the terminal." % (totals["errors"] - 200))
        summary = "%d added, %d updated, %d skipped, %d with errors" % (
            totals["added"], totals["updated"], totals["skipped"], totals["errors"])
        self._imp_log("Done: " + summary)
        import_log("IMPORT DONE [%s] %s: %s" % (label, name, summary))
        self._refresh_after_import()
        self.say("Import finished - " + summary)
        (messagebox.showwarning if totals["errors"] else messagebox.showinfo)(
            "Import finished", summary + ("\n\nRows with errors were not imported. See the log and the terminal."
                                          if totals["errors"] else ""))

    def _refresh_after_import(self):
        for name in ("refresh_doctor_lists", "refresh_doctor_table", "refresh_medicine_table",
                     "refresh_medicine_combo", "refresh_staff_table", "refresh_salary_staff_list",
                     "refresh_salary_table", "refresh_user_table", "refresh_queue",
                     "refresh_prescription_print", "refresh_med_patients", "refresh_password_accounts",
                     "refresh_archive_counts", "search_rc_receipts", "search_rc_customers"):
            method = getattr(self, name, None)
            if callable(method):
                try:
                    method()
                except Exception as exc:
                    import_log("Could not refresh %s after the import: %s" % (name, exc))

    # ---- tab: archive & clean-up (superadmin only) ---------------------------------
    def build_archive_tab(self):
        wrap = ttk.Frame(self.tab_archive, padding=16)
        wrap.pack(fill="both", expand=True)
        ttk.Label(
            wrap, foreground="#44566a", wraplength=900, justify="left",
            text=("Keep the recent data in the live tables and move older data to the archive tables "
                  "(old_receipts and old_customers). Receipts are token slips with their prescriptions; "
                  "customers are patients grouped by name and phone. A customer's remaining live receipts "
                  "move with the customer. Nothing is deleted without being saved: a backup copy of the "
                  "database is made first and the move runs as one all-or-nothing step."),
        ).pack(anchor="w", pady=(0, 10))

        self._arch_vars = {}
        boxes = ttk.Frame(wrap)
        boxes.pack(fill="x")
        for column, (part, title) in enumerate((("receipts", "Receipts - keep the last ..."),
                                                ("customers", "Customers - keep those active in the last ..."))):
            frame = ttk.LabelFrame(boxes, text=title, padding=12)
            frame.grid(row=0, column=column, sticky="nsew", padx=(0, 12) if column == 0 else 0)
            boxes.columnconfigure(column, weight=1)
            block = self.archive_cfg[part]
            variables = {"enabled": tk.IntVar(value=int(block["enabled"]))}
            ttk.Checkbutton(frame, text="Use this pattern", variable=variables["enabled"],
                            command=self._arch_changed).grid(row=0, column=0, columnspan=6, sticky="w")
            for i, (key, label, top) in enumerate((("years", "Years", 200), ("months", "Months", 2400),
                                                   ("days", "Days", 73000))):
                variables[key] = tk.StringVar(value=str(block[key]))
                ttk.Label(frame, text=label).grid(row=1, column=i * 2, sticky="w", pady=(10, 0),
                                                  padx=(0 if i == 0 else 14, 4))
                spin = ttk.Spinbox(frame, from_=0, to=top, width=7, textvariable=variables[key],
                                   command=self._arch_changed)
                spin.grid(row=1, column=i * 2 + 1, pady=(10, 0))
                variables[key].trace_add("write", lambda *a: self._arch_changed())
            variables["label"] = ttk.Label(frame, foreground="#6b7a8c", wraplength=380, justify="left")
            variables["label"].grid(row=2, column=0, columnspan=6, sticky="w", pady=(10, 0))
            self._arch_vars[part] = variables

        buttons = ttk.Frame(wrap)
        buttons.pack(anchor="w", pady=(12, 0))
        ttk.Button(buttons, text="Save pattern", command=self.save_archive_pattern).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Preview what would move", command=self.preview_archive).pack(
            side="left", padx=(0, 8))
        ttk.Button(buttons, text="Clean up now (backup + archive)", command=self.run_archive).pack(side="left")

        self.lbl_arch_counts = ttk.Label(wrap, font=("Segoe UI", 10, "bold"))
        self.lbl_arch_counts.pack(anchor="w", pady=(14, 4))
        logbox = ttk.LabelFrame(wrap, text="Log", padding=6)
        logbox.pack(fill="both", expand=True)
        self.txt_arch_log = tk.Text(logbox, height=10, wrap="word", state="disabled",
                                    font=("Consolas", 9), relief="flat", background="#f8fafc")
        scroll = ttk.Scrollbar(logbox, command=self.txt_arch_log.yview)
        self.txt_arch_log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.txt_arch_log.pack(side="left", fill="both", expand=True)
        self._arch_ready = True
        self._arch_changed(save=False)
        self.refresh_archive_counts()

    def _arch_log(self, text):
        self.txt_arch_log.configure(state="normal")
        self.txt_arch_log.insert("end", text + "\n")
        self.txt_arch_log.see("end")
        self.txt_arch_log.configure(state="disabled")

    def _arch_read(self):
        """Read the boxes into a settings dict; ValueError when a box is not a number."""
        cfg = {}
        for part, variables in self._arch_vars.items():
            block = {"enabled": bool(variables["enabled"].get())}
            for key in ("years", "months", "days"):
                text = variables[key].get().strip() or "0"
                if not text.isdigit():
                    raise ValueError("%s: '%s' is not a whole number." % (key.capitalize(), text))
                block[key] = int(text)
            cfg[part] = block
        return cfg

    def _arch_changed(self, save=False):
        if not getattr(self, "_arch_ready", False):
            return
        for part, variables in self._arch_vars.items():
            try:
                block = self._arch_read()[part]
                cutoff = archive_cutoff(block["years"], block["months"], block["days"])
                text = ("Keeps the last %d year(s), %d month(s), %d day(s). Records dated before %s are older."
                        % (block["years"], block["months"], block["days"], cutoff))
                if not block["enabled"]:
                    text += "  (pattern switched off)"
            except ValueError as exc:
                text = str(exc)
            variables["label"].config(text=text)

    def refresh_archive_counts(self):
        if not hasattr(self, "lbl_arch_counts"):
            return
        c = self.db.archive_counts()
        self.lbl_arch_counts.config(text="Live receipts: %d     Archived receipts (old_receipts): %d     "
                                         "Archived customers (old_customers): %d"
                                    % (c["live_receipts"], c["old_receipts"], c["old_customers"]))

    def _arch_settings(self):
        """Validated settings from the boxes, or None after showing the problem."""
        try:
            cfg = self._arch_read()
            for part in ("receipts", "customers"):
                block = cfg[part]
                if block["enabled"]:
                    archive_cutoff(block["years"], block["months"], block["days"])
            return cfg
        except ValueError as exc:
            messagebox.showwarning("Check the pattern", str(exc))
            return None

    def save_archive_pattern(self):
        cfg = self._arch_settings()
        if cfg is None:
            return
        self.archive_cfg = cfg
        if save_archive_settings(cfg):
            self._arch_log("Pattern saved.")
            self.say("Archive pattern saved")
        else:
            messagebox.showerror("Save failed", "The archive settings file could not be written.")

    def _arch_summary(self, plan):
        lines = []
        if plan["cutoff_receipts"]:
            lines.append("Receipts dated before %s: %d" % (plan["cutoff_receipts"], plan["receipt_rule_ids"]))
        if plan["cutoff_customers"]:
            lines.append("Customers with no visit since %s: %d (their %d extra live receipt(s) move too)"
                         % (plan["cutoff_customers"], len(plan["customers"]), plan["customer_extra_ids"]))
        lines.append("Total: %d receipt(s) with %d medicine line(s) and %d customer(s) would move."
                     % (len(plan["token_ids"]), plan["prescription_rows"], len(plan["customers"])))
        return lines

    def preview_archive(self):
        if not self.is_superadmin:
            return
        cfg = self._arch_settings()
        if cfg is None:
            return
        if not (cfg["receipts"]["enabled"] or cfg["customers"]["enabled"]):
            messagebox.showinfo("Nothing switched on", "Tick 'Use this pattern' for receipts or customers first.")
            return
        plan = self.db.archive_plan(cfg)
        self._arch_log("--- Preview  %s" % datetime.now().strftime("%H:%M:%S"))
        for line in self._arch_summary(plan):
            self._arch_log("  " + line)

    def run_archive(self):
        if not self.is_superadmin:                       # never trust the menu alone
            messagebox.showerror("Not allowed", "Only the superadmin can clean up the database.")
            return
        cfg = self._arch_settings()
        if cfg is None:
            return
        if not (cfg["receipts"]["enabled"] or cfg["customers"]["enabled"]):
            messagebox.showinfo("Nothing switched on", "Tick 'Use this pattern' for receipts or customers first.")
            return
        plan = self.db.archive_plan(cfg)
        if not plan["token_ids"] and not plan["customers"]:
            self._arch_log("Nothing is older than the pattern - nothing to move.")
            messagebox.showinfo("Clean up", "Nothing is older than the pattern, so nothing needs to move.")
            return
        if not messagebox.askyesno(
                "Clean up and archive",
                "\n".join(self._arch_summary(plan)) +
                "\n\nA backup copy of the whole database is saved first. The data is then moved to the "
                "old_receipts / old_customers tables and removed from the live tables.\n\nContinue?"):
            return
        self.archive_cfg = cfg
        save_archive_settings(cfg)
        wait = WaitingWindow(self, "Backing up and moving old data...\nPlease wait.")
        result, failed = None, ""
        try:
            result = self.db.archive_run(cfg, self.user["username"])
        except Exception as exc:
            failed = str(exc) or exc.__class__.__name__
            import_log("ARCHIVE ERROR: %s" % failed)
        finally:
            wait.close()
        if failed:
            self._arch_log("FAILED - nothing was changed: " + failed)
            messagebox.showerror("Clean up failed", "Nothing was changed.\n\n" + failed)
            return
        self._arch_log("--- Done %s: %d receipt(s), %d medicine line(s), %d customer(s) moved. Backup: %s" % (
            datetime.now().strftime("%H:%M:%S"), result["moved_receipts"], result["moved_prescriptions"],
            result["customers"], result["backup"]))
        self.refresh_archive_counts()
        self._refresh_after_import()
        self.say("Archive finished - %d receipt(s) moved" % result["moved_receipts"])
        messagebox.showinfo("Clean up finished",
                            "%d receipt(s), %d medicine line(s) and %d customer(s) were moved to the archive "
                            "tables.\n\nBackup saved:\n%s" % (result["moved_receipts"], result["moved_prescriptions"],
                                                              result["customers"], result["backup"]))

    # ---- tab: search and print receipts and customers ---------------------------------
    def build_rcsearch_tab(self):
        wrap = ttk.Frame(self.tab_rcsearch, padding=(12, 8))
        wrap.pack(fill="both", expand=True)
        self.var_rc_style = tk.StringVar(value=self.print_cfg["style"])
        style_bar = ttk.Frame(wrap)
        style_bar.pack(fill="x")
        ttk.Label(style_bar, text="Print style:", font=("Segoe UI", 10, "bold")).pack(side="left")
        for key, label in RECEIPT_STYLES.items():
            ttk.Radiobutton(style_bar, text=label, value=key, variable=self.var_rc_style).pack(
                side="left", padx=(12, 0))
        ttk.Label(style_bar, text="(paper size and orientation come from Print Settings)",
                  foreground="#6b7a8c").pack(side="left", padx=12)

        book = ttk.Notebook(wrap)
        book.pack(fill="both", expand=True, pady=(8, 0))
        receipts = ttk.Frame(book, padding=8)
        customers = ttk.Frame(book, padding=8)
        book.add(receipts, text="  Receipts  ")
        book.add(customers, text="  Customers  ")
        self._build_rc_receipts(receipts)
        self._build_rc_customers(customers)

    def _rc_tree(self, parent, columns, height=12):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, pady=(8, 0))
        tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings",
                            selectmode="browse", height=height)
        for key, heading, width, anchor in columns:
            tree.heading(key, text=heading)
            tree.column(key, width=width, anchor=anchor)
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        tree.tag_configure("Archived", foreground="#6c5ce7")
        tree.tag_configure(STATUS_CANCELLED, foreground="#c0392b", background="#fdeaea")
        tree.tag_configure(STATUS_RETURNED, foreground="#9a5b00", background="#fdf3e1")
        return tree

    def _build_rc_receipts(self, parent):
        self.var_rc_term = tk.StringVar()
        self.var_rc_source = tk.StringVar(value="Live + Archived")
        self.var_rc_from = tk.StringVar()
        self.var_rc_to = tk.StringVar()
        bar = ttk.Frame(parent)
        bar.pack(fill="x")
        ttk.Label(bar, text="Search:").pack(side="left")
        entry = ttk.Entry(bar, textvariable=self.var_rc_term, width=24)
        entry.pack(side="left", padx=6)
        entry.bind("<Return>", lambda e: self.search_rc_receipts())
        ttk.Label(bar, text="Source:").pack(side="left", padx=(8, 0))
        SearchCombobox(bar, textvariable=self.var_rc_source, state="readonly", width=16,
                       values=["Live + Archived", "Live only", "Archived only"]).pack(side="left", padx=6)
        ttk.Label(bar, text="From:").pack(side="left", padx=(8, 0))
        DatePickerEntry(bar, textvariable=self.var_rc_from, width=11).pack(side="left", padx=4)
        ttk.Label(bar, text="To:").pack(side="left")
        DatePickerEntry(bar, textvariable=self.var_rc_to, width=11).pack(side="left", padx=4)
        ttk.Button(bar, text="Search", command=self.search_rc_receipts).pack(side="left", padx=6)
        ttk.Button(bar, text="Clear", command=self._rc_clear_receipts).pack(side="left")
        ttk.Label(parent, text="Search by patient name, phone, doctor or token number.",
                  foreground="#6b7a8c").pack(anchor="w", pady=(4, 0))
        self.rc_tree = self._rc_tree(parent, (
            ("source", "Source", 80, "center"), ("date", "Date", 95, "center"), ("token", "Token", 60, "center"),
            ("patient", "Patient", 190, "w"), ("phone", "Phone", 120, "center"), ("doctor", "Doctor", 170, "w"),
            ("status", "Status", 90, "center"), ("reason", "Reason (cancel / return)", 220, "w")))
        actions = ttk.Frame(parent)
        actions.pack(fill="x", pady=(8, 0))
        self.lbl_rc_count = ttk.Label(actions, font=("Segoe UI", 10, "bold"))
        self.lbl_rc_count.pack(side="left")
        ttk.Button(actions, text="Export CSV", command=self.export_rc_receipts).pack(side="right")
        ttk.Button(actions, text="Print prescription", command=lambda: self.print_rc_receipt("prescription")).pack(
            side="right", padx=6)
        ttk.Button(actions, text="Print token receipt", command=lambda: self.print_rc_receipt("token")).pack(
            side="right", padx=6)
        self._rc_rows = []
        self.search_rc_receipts()

    def _rc_clear_receipts(self):
        self.var_rc_term.set("")
        self.var_rc_from.set("")
        self.var_rc_to.set("")
        self.var_rc_source.set("Live + Archived")
        self.search_rc_receipts()

    def search_rc_receipts(self):
        for label, var in (("From", self.var_rc_from), ("To", self.var_rc_to)):
            text = var.get().strip()
            if text:
                try:
                    datetime.strptime(text, "%Y-%m-%d")
                except ValueError:
                    messagebox.showwarning("Bad date", "%s date must look like 2026-09-20." % label)
                    return
        rows = self.db.search_receipts(
            self.var_rc_term.get().strip(), self.var_rc_source.get(),
            self.var_rc_from.get().strip() or None, self.var_rc_to.get().strip() or None)
        self._rc_rows = rows
        self.rc_tree.delete(*self.rc_tree.get_children())
        for r in rows:
            self.rc_tree.insert(
                "", "end", iid="%s:%s" % (r["source"], r["rid"]),
                values=(r["source"], r["visit_date"], r["token_no"], r["patient_name"], r["phone"] or "-",
                        r["doctor_name"], r["status"], r["status_reason"] or ""),
                tags=(r["status"] if r["status"] in (STATUS_CANCELLED, STATUS_RETURNED) else r["source"],))
        self.lbl_rc_count.config(text="%d receipt(s)%s" % (len(rows), "  (first 1000 shown)" if len(rows) >= 1000 else ""))

    def _rc_cfg(self):
        cfg = dict(self.print_cfg)
        cfg["style"] = self.var_rc_style.get()
        return cfg

    def print_rc_receipt(self, what):
        sel = self.rc_tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Select a receipt from the list first.")
            return
        source, rid = sel[0].split(":", 1)
        token, rows = self.db.receipt_for_print(source, int(rid))
        if not token:
            messagebox.showerror("Print failed", "That receipt no longer exists. Search again.")
            return
        cfg = self._rc_cfg()
        if what == "token":
            self._print_html(token_receipt_html(token, cfg), "token_",
                             "Token #%s sent to the printer" % token["token_no"], "token receipt")
            return
        shown, stamp = self._rx_for_print(rows) if rows else ([], None)
        if not shown:
            messagebox.showinfo("Nothing to print", "This receipt has no prescription.")
            return
        self._print_html(prescription_receipt_html(token, shown, cfg, stamp), "prescription_",
                         "Prescription sent to the printer", "prescription")

    def export_rc_receipts(self):
        if not self._rc_rows:
            messagebox.showinfo("Nothing to export", "Search first - there are no receipts in the list.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV file", "*.csv")],
            initialfile="receipts_%s.csv" % date.today().isoformat())
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["Source", "Date", "Token", "Patient", "Phone", "Doctor", "Status", "Reason"])
            for r in self._rc_rows:
                w.writerow([r["source"], r["visit_date"], r["token_no"], r["patient_name"], r["phone"],
                            r["doctor_name"], r["status"], r["status_reason"]])
        self.say("Exported %d receipts to %s" % (len(self._rc_rows), path))

    def _build_rc_customers(self, parent):
        self.var_cu_term = tk.StringVar()
        self.var_cu_status = tk.StringVar(value="All")
        bar = ttk.Frame(parent)
        bar.pack(fill="x")
        ttk.Label(bar, text="Search:").pack(side="left")
        entry = ttk.Entry(bar, textvariable=self.var_cu_term, width=26)
        entry.pack(side="left", padx=6)
        entry.bind("<Return>", lambda e: self.search_rc_customers())
        ttk.Label(bar, text="Status:").pack(side="left", padx=(8, 0))
        SearchCombobox(bar, textvariable=self.var_cu_status, state="readonly", width=10,
                       values=["All", "Active", "Archived"]).pack(side="left", padx=6)
        ttk.Button(bar, text="Search", command=self.search_rc_customers).pack(side="left", padx=6)
        ttk.Button(bar, text="Clear", command=self._rc_clear_customers).pack(side="left")
        ttk.Label(parent, text="A customer is a patient (name + phone) from live and archived receipts. "
                               "Active = has live receipts; Archived = all receipts are in the archive.",
                  foreground="#6b7a8c", wraplength=900, justify="left").pack(anchor="w", pady=(4, 0))
        self.cu_tree = self._rc_tree(parent, (
            ("name", "Customer", 190, "w"), ("phone", "Phone", 120, "center"), ("age", "Age", 50, "center"),
            ("gender", "Gender", 70, "center"), ("first", "First visit", 95, "center"),
            ("last", "Last visit", 95, "center"), ("visits", "Visits", 60, "center"),
            ("doctor", "Last doctor", 160, "w"), ("status", "Status", 80, "center")), height=8)
        self.cu_tree.bind("<<TreeviewSelect>>", self._rc_customer_selected)
        actions = ttk.Frame(parent)
        actions.pack(fill="x", pady=(8, 0))
        self.lbl_cu_count = ttk.Label(actions, font=("Segoe UI", 10, "bold"))
        self.lbl_cu_count.pack(side="left")
        ttk.Button(actions, text="Export CSV", command=self.export_rc_customers).pack(side="right")
        ttk.Button(actions, text="Print customer card", command=self.print_rc_customer).pack(side="right", padx=6)
        ttk.Label(parent, text="Visit history of the selected customer:", font=("Segoe UI", 9, "bold")).pack(
            anchor="w", pady=(8, 0))
        self.cuv_tree = self._rc_tree(parent, (
            ("source", "Source", 80, "center"), ("date", "Date", 95, "center"), ("token", "Token", 60, "center"),
            ("doctor", "Doctor", 190, "w"), ("status", "Status", 90, "center"),
            ("reason", "Reason (cancel / return)", 240, "w")), height=5)
        self._cu_rows = {}
        self._cu_list = []
        self.search_rc_customers()

    def _rc_clear_customers(self):
        self.var_cu_term.set("")
        self.var_cu_status.set("All")
        self.search_rc_customers()

    def search_rc_customers(self):
        rows, total = self.db.search_customers(self.var_cu_term.get().strip(), self.var_cu_status.get())
        self._cu_list = rows
        self._cu_rows = {}
        self.cu_tree.delete(*self.cu_tree.get_children())
        self.cuv_tree.delete(*self.cuv_tree.get_children())
        for i, c in enumerate(rows):
            self._cu_rows[str(i)] = c
            self.cu_tree.insert(
                "", "end", iid=str(i),
                values=(c["name"], c["phone"] or "-", "-" if c["age"] is None else c["age"], c["gender"] or "-",
                        c["first_visit"], c["last_visit"], c["visits"], c["last_doctor"], c["status"]),
                tags=("Archived",) if c["status"] == "Archived" else ())
        self.lbl_cu_count.config(text="%d customer(s)%s" % (total, "  (first %d shown)" % len(rows)
                                                              if total > len(rows) else ""))

    def _rc_selected_customer(self):
        sel = self.cu_tree.selection()
        return self._cu_rows.get(sel[0]) if sel else None

    def _rc_customer_selected(self, _event=None):
        customer = self._rc_selected_customer()
        self.cuv_tree.delete(*self.cuv_tree.get_children())
        if not customer:
            return
        for v in self.db.customer_visits(customer["customer_key"]):
            self.cuv_tree.insert(
                "", "end", values=(v["source"], v["visit_date"], v["token_no"], v["doctor_name"], v["status"],
                                   v["status_reason"] or ""),
                tags=(v["status"] if v["status"] in (STATUS_CANCELLED, STATUS_RETURNED) else v["source"],))

    def print_rc_customer(self):
        customer = self._rc_selected_customer()
        if not customer:
            messagebox.showinfo("No selection", "Select a customer from the list first.")
            return
        visits = self.db.customer_visits(customer["customer_key"])
        self._print_html(customer_card_html(customer, visits, self._rc_cfg()), "customer_",
                         "Customer card sent to the printer", "customer card")

    def export_rc_customers(self):
        if not self._cu_list:
            messagebox.showinfo("Nothing to export", "Search first - there are no customers in the list.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV file", "*.csv")],
            initialfile="customers_%s.csv" % date.today().isoformat())
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["Customer", "Phone", "Age", "Gender", "First visit", "Last visit", "Visits",
                        "Last doctor", "Status"])
            for c in self._cu_list:
                w.writerow([c["name"], c["phone"], c["age"], c["gender"], c["first_visit"], c["last_visit"],
                            c["visits"], c["last_doctor"], c["status"]])
        self.say("Exported %d customers to %s" % (len(self._cu_list), path))

    # ---- tab: change password (superadmin only) ---------------------------------
    def build_password_tab(self):
        wrap = ttk.Frame(self.tab_password, padding=20)
        wrap.pack(fill="both", expand=True)
        panel = ttk.LabelFrame(wrap, text="Change a user's password", padding=16)
        panel.pack(anchor="nw")

        self.var_pw_account = tk.StringVar()
        self.var_pw_admin = tk.StringVar()
        self.var_pw_new = tk.StringVar()
        self.var_pw_confirm = tk.StringVar()
        self.var_pw_show = tk.IntVar(value=0)
        self._pw_accounts = {}

        ttk.Label(panel, text="Account").grid(row=0, column=0, sticky="w", pady=6)
        self.cmb_pw_account = SearchCombobox(
            panel, textvariable=self.var_pw_account, state="readonly", width=34)
        self.cmb_pw_account.grid(row=0, column=1, pady=6, padx=(10, 0), sticky="w")

        ttk.Separator(panel).grid(row=1, column=0, columnspan=2, sticky="ew", pady=8)
        rows = (("Your superadmin password", self.var_pw_admin),
                ("New password", self.var_pw_new),
                ("Confirm new password", self.var_pw_confirm))
        self._pw_entries = []
        for i, (label, var) in enumerate(rows, start=2):
            ttk.Label(panel, text=label).grid(row=i, column=0, sticky="w", pady=6)
            entry = ttk.Entry(panel, textvariable=var, width=36, show="*")
            entry.grid(row=i, column=1, pady=6, padx=(10, 0), sticky="w")
            self._pw_entries.append(entry)
        ttk.Checkbutton(panel, text="Show passwords", variable=self.var_pw_show,
                        command=self._toggle_pw_visibility).grid(
            row=5, column=1, sticky="w", padx=(10, 0))
        ttk.Label(
            panel, foreground="#6b7a8c", wraplength=380, justify="left",
            text=("Enter your own superadmin password to confirm the change. The new "
                  "password must be at least %d characters. The user signs in with it "
                  "next time." % Database.MIN_PASSWORD_LENGTH),
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 4))
        ttk.Button(panel, text="Change password", command=self.change_user_password).grid(
            row=7, column=1, sticky="w", padx=(10, 0), pady=(8, 0))
        self.refresh_password_accounts()

    def _toggle_pw_visibility(self):
        show = "" if self.var_pw_show.get() else "*"
        for entry in self._pw_entries:
            entry.configure(show=show)

    def refresh_password_accounts(self):
        self._pw_accounts = {}
        for row in self.db.list_login_accounts():
            name = (" - %s" % row["full_name"]) if row["full_name"] else ""
            role = "superadmin" if row["username"].lower() == SUPERADMIN_USERNAME else row["role"]
            self._pw_accounts["%s%s (%s)" % (row["username"], name, role)] = row["id"]
        labels = list(self._pw_accounts)
        self.cmb_pw_account.configure(values=labels)
        if self.var_pw_account.get() not in self._pw_accounts and labels:
            self.var_pw_account.set(labels[0])

    def change_user_password(self):
        if not self.is_superadmin:                       # never trust the menu alone
            messagebox.showerror("Not allowed", "Only the superadmin can change passwords.")
            return
        user_id = self._pw_accounts.get(self.var_pw_account.get())
        if not user_id:
            messagebox.showwarning("Select account", "Choose the account to change.")
            return
        if not self.db.authenticate_user(self.user["username"], self.var_pw_admin.get()):
            messagebox.showerror("Wrong password", "Your superadmin password is not correct.")
            return
        new_pw = self.var_pw_new.get()
        if new_pw != self.var_pw_confirm.get():
            messagebox.showwarning("Passwords differ",
                                   "The new password and its confirmation do not match.")
            return
        try:
            self.db.change_password(user_id, new_pw)
        except ValueError as exc:
            messagebox.showwarning("Cannot change password", str(exc))
            return
        for var in (self.var_pw_admin, self.var_pw_new, self.var_pw_confirm):
            var.set("")
        messagebox.showinfo("Password changed",
                            "The password for %s was changed." % self.var_pw_account.get())
        self.say("Password changed")

    def build_google_drive_tab(self):
        wrap = ttk.Frame(self.tab_drive, padding=20)
        wrap.pack(fill="both", expand=True)
        panel = ttk.LabelFrame(wrap, text="Google Drive database backup", padding=16)
        panel.pack(fill="x", anchor="n")

        ttk.Label(
            panel,
            text=(
                "Enable the Google Drive API and create a Desktop app OAuth client "
                "in Google Cloud Console, then select its downloaded JSON file. "
                "While Google Drive is connected, every new entry, update or delete "
                "is also uploaded to Drive. When it is not connected, changes are kept "
                "in the local database and uploaded the next time you connect."
            ),
            wraplength=720,
            justify="left",
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 14))

        self.var_drive_credentials = tk.StringVar(
            value=self.drive_sync.credentials_path
        )
        ttk.Label(panel, text="OAuth client JSON").grid(row=1, column=0, sticky="w")
        ttk.Entry(panel, textvariable=self.var_drive_credentials, width=72).grid(
            row=1, column=1, sticky="ew", padx=8
        )
        ttk.Button(panel, text="Browse...", command=self.browse_drive_credentials).grid(
            row=1, column=2
        )
        panel.columnconfigure(1, weight=1)

        actions = ttk.Frame(panel)
        actions.grid(row=2, column=1, sticky="w", pady=(12, 0))
        ttk.Button(
            actions, text="Connect / Reconnect", command=self.connect_google_drive
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            actions, text="Sync now", command=self.sync_google_drive_now
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            actions, text="Disconnect", command=self.disconnect_google_drive
        ).pack(side="left")

        self.var_drive_status = tk.StringVar(value=self.google_drive_status())
        ttk.Label(
            panel, textvariable=self.var_drive_status, wraplength=720
        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(14, 0))

    def google_drive_status(self):
        if self.drive_sync.connected:
            last = getattr(self, "_last_drive_sync", None)
            extra = "  Last upload: %s." % last if last else ""
            return "Connected. Every new entry, update or delete is uploaded automatically." + extra
        if self.drive_sync.startup_error:
            return self.drive_sync.startup_error
        return "Not connected. Changes will be stored in the local database."

    def browse_drive_credentials(self):
        path = filedialog.askopenfilename(
            title="Select Google OAuth client credentials",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if path:
            self.var_drive_credentials.set(path)

    def connect_google_drive(self):
        credentials_path = self.var_drive_credentials.get().strip()
        if not credentials_path or not os.path.isfile(credentials_path):
            messagebox.showwarning(
                "Credentials required",
                "Select the OAuth client JSON downloaded from Google Cloud Console.",
            )
            return
        self._start_drive_operation("connect", credentials_path)

    def disconnect_google_drive(self):
        if not self.drive_sync.connected:
            messagebox.showinfo("Not connected", "Google Drive is not connected.")
            return
        if self._drive_busy:
            messagebox.showinfo("Please wait", "A Google Drive update is in progress.")
            return
        if not messagebox.askyesno(
            "Disconnect Google Drive",
            "New changes will be saved in the local database only.\n\nDisconnect now?",
        ):
            return
        for path in (DRIVE_TOKEN_PATH, DRIVE_SETTINGS_PATH):
            try:
                os.remove(path)
            except OSError:
                pass
        self.drive_sync.connected = False
        self.drive_sync.credentials = None
        self.drive_sync.file_id = ""
        self.var_drive_status.set(self.google_drive_status())
        self.say("Google Drive disconnected - saving to the local database only")

    def sync_google_drive_now(self):
        if not self.drive_sync.connected:
            messagebox.showinfo("Not connected", "Connect Google Drive first.")
            return
        self._start_drive_operation("upload")

    def _schedule_drive_sync(self):
        """Called after every add / update / delete (db.on_change). Several writes made
        in one go are merged into a single save."""
        if self._drive_sync_scheduled:
            return
        self._drive_sync_scheduled = True
        self.after_idle(self._sync_latest_database)

    def _sync_latest_database(self):
        self._drive_sync_scheduled = False
        if not self.drive_sync.connected:
            self._show_local_saving()          # no Drive: the change stays in the local DB
            return
        if self._drive_busy:
            self._drive_dirty = True      # upload again as soon as the current one ends
            return
        self._start_drive_operation("upload")

    def _show_local_saving(self):
        """Brief 'please wait' window for changes that are stored in the local database."""
        if self._drive_busy or self._local_wait is not None:
            return
        self._local_wait = WaitingWindow(self, "Saving to the local database...\nPlease wait.")
        self.after(450, self._finish_local_saving)

    def _finish_local_saving(self):
        waiting, self._local_wait = self._local_wait, None
        if waiting is not None:
            waiting.close()
        self.say("Saved in the local database")

    def _make_database_snapshot(self):
        descriptor, snapshot_path = tempfile.mkstemp(
            prefix="clinic_database_", suffix=".sqlite"
        )
        os.close(descriptor)
        source = sqlite3.connect(self.db.path)
        destination = sqlite3.connect(snapshot_path)
        try:
            source.backup(destination)
        except Exception:
            source.close()
            destination.close()
            os.remove(snapshot_path)
            raise
        source.close()
        destination.close()
        return snapshot_path

    def _start_drive_operation(self, operation, credentials_path=""):
        if self._drive_busy:
            return
        self._drive_busy = True
        if self._local_wait is not None:
            waiting_local, self._local_wait = self._local_wait, None
            waiting_local.close()
        if operation == "connect":
            text = ("Connecting to Google Drive and uploading the database...\n"
                    "Finish the Google sign-in in your browser.")
        else:
            text = "Updating database on Google Drive...\nPlease wait."
        waiting = WaitingWindow(self, text)

        def upload():
            snapshot_path = ""
            try:
                snapshot_path = self._make_database_snapshot()
                if operation == "connect":
                    self.drive_sync.connect_and_upload(
                        credentials_path, snapshot_path
                    )
                else:
                    self.drive_sync.upload_database(snapshot_path)
                result = (True, "", snapshot_path)
            except Exception as exc:
                result = (False, str(exc), snapshot_path)
            self._drive_results.put((result, operation))

        threading.Thread(target=upload, daemon=True).start()
        self._poll_drive_result(waiting)

    def _poll_drive_result(self, waiting):
        try:
            result, operation = self._drive_results.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_drive_result, waiting)
            return

        success, error, snapshot_path = result
        waiting.close()                       # remove the waiting window
        self._drive_busy = False
        try:
            if snapshot_path:
                os.remove(snapshot_path)
        except OSError as exc:
            self.say("Could not remove temporary database snapshot: %s" % exc)

        if hasattr(self, "var_drive_status"):
            self.var_drive_status.set(self.google_drive_status())
        if self._drive_dirty and self.drive_sync.connected:
            self._drive_dirty = False
            self._schedule_drive_sync()
        if success:
            self._drive_error_shown = False
            self._last_drive_sync = datetime.now().strftime("%d %b %Y %H:%M:%S")
            if hasattr(self, "var_drive_status"):
                self.var_drive_status.set(self.google_drive_status())
            if operation == "connect":
                self.say("Google Drive connected and database uploaded")
            else:
                self.say("Database updated on Google Drive")
        else:
            self.say("Google Drive update failed; the change is saved in the local database "
                     "and will upload with the next successful update")
            # Show the dialog once per outage (not after every single save while offline)
            if operation == "connect" or not self._drive_error_shown:
                self._drive_error_shown = True
                messagebox.showerror(
                    "Google Drive update failed",
                    "Your change is saved in the local database, but Google Drive "
                    "could not be updated:\n\n%s\n\nIt will be uploaded again with the "
                    "next successful update." % error,
                )

    def build_upgrade_tab(self):
        wrap = ttk.Frame(self.tab_upgrade, padding=20)
        wrap.pack(fill="both", expand=True)

        form = ttk.LabelFrame(wrap, text="License upgrade", padding=18)
        form.pack(fill="both", expand=True)

        self.var_upgrade_plan = tk.StringVar(value="7_days")
        self.var_upgrade_code = tk.StringVar()

        ttk.Label(form, text="Current package").grid(row=0, column=0, sticky="w", pady=(0, 8), padx=(0, 12))
        self.lbl_upgrade_status = ttk.Label(form, text="Loading...", font=("Segoe UI", 11, "bold"))
        self.lbl_upgrade_status.grid(row=0, column=1, sticky="w", pady=(0, 8))

        ttk.Label(form, text="Select package").grid(row=1, column=0, sticky="w", pady=8, padx=(0, 12))
        SearchCombobox(
            form,
            textvariable=self.var_upgrade_plan,
            values=["1_day", "7_days", "30_days", "Lifetime"],
            state="readonly",
            width=22,
        ).grid(row=1, column=1, sticky="w", pady=8)

        ttk.Label(form, text="Registration code").grid(row=2, column=0, sticky="w", pady=8, padx=(0, 12))
        ttk.Entry(form, textvariable=self.var_upgrade_code, width=32, font=("Segoe UI", 10)).grid(
            row=2, column=1, sticky="w", pady=8
        )

        ttk.Button(form, text="Upgrade License", command=self.upgrade_license).grid(
            row=3, column=1, sticky="w", pady=(10, 0)
        )

        ttk.Label(
            form,
            text="Available codes:\n1 Day = CLINIC-1DAY-2026\n7 Days = CLINIC-7DAYS-2026\n30 Days = CLINIC-30DAYS-2026\nLifetime = CLINIC-LIFETIME-2026",
            justify="left",
            foreground="#4d5d6c",
            wraplength=420,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(16, 0))

        self.refresh_license_status()

    def refresh_license_status(self):
        if not hasattr(self, "lbl_upgrade_status"):
            return
        status = self.db.current_license_plan()
        label = status.get("label", "No license")
        days_remaining = status.get("days_remaining")
        if status.get("status") == "expired":
            self.lbl_upgrade_status.config(text="Expired")
            self.lbl_upgrade_status.configure(foreground="#c0392b")
        elif status.get("status") == "active":
            if days_remaining is None:
                text = "%s (Lifetime)" % label
            else:
                text = "%s (%d day%s remaining)" % (
                    label, days_remaining, "" if days_remaining == 1 else "s"
                )
            self.lbl_upgrade_status.config(text=text)
            self.lbl_upgrade_status.configure(foreground="#1d4e89")
        else:
            self.lbl_upgrade_status.config(text="No license")
            self.lbl_upgrade_status.configure(foreground="#6b7a8c")

    def upgrade_license(self):
        plan = self.var_upgrade_plan.get().strip()
        code = self.var_upgrade_code.get().strip()
        if not code:
            messagebox.showwarning("Missing code", "Enter the registration code first.")
            return
        ok, message = self.db.activate_license(plan, code)
        if not ok:
            messagebox.showerror("Upgrade failed", message)
            return
        self.var_upgrade_code.set("")
        self.refresh_license_status()
        messagebox.showinfo("License updated", message)
        self.say("License upgraded to %s" % LICENSE_CODES.get(plan, {}).get("label", plan))

    def on_close(self):
        if self._drive_busy:
            messagebox.showinfo(
                "Update in progress",
                "Wait for the Google Drive update to finish before closing.",
            )
            return
        self._stop_clock()
        try:
            self.db.conn.close()
        finally:
            self.destroy()


if __name__ == "__main__":
    if not os.path.exists(LICENSE_PATH):
        LicenseWindow("This is the first run. Please activate the app.").mainloop()
    else:
        db = Database()
        status = db.get_license_status()
        db.conn.close()
        if status["status"] != "active":
            LicenseWindow("The license file is missing, expired or invalid. Please activate the app.").mainloop()
        else:
            LoginWindow().mainloop()
