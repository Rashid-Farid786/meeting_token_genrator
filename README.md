# Clinic Token Generator

A single-file desktop program for a clinic: patient tokens, a live queue, doctors, prescriptions, a medicine
catalog, staff with pictures, monthly salary, date-range reports, receipt printing in many paper sizes, user
logins with roles, licence activation and an automatic Google Drive database backup.

Everything is in **`doctor_token_app_colorfull.py`**. Data is stored in a local SQLite database.

---

## 1. Requirements

| Item | Needed for | How to get it |
|---|---|---|
| Python **3.9 or newer** (checked with 3.11, 3.12 and 3.13) with **Tkinter** (Windows, macOS or Linux) | the program itself | python.org (the Windows installer includes Tkinter). Linux: `sudo apt install python3-tk` |
| `pillow` *(optional)* | staff pictures in JPG / PNG / GIF / BMP. Without it only PNG and GIF work | `pip install pillow` |
| `google-api-python-client`, `google-auth-httplib2`, `google-auth-oauthlib` *(optional)* | Google Drive backup | `pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib` |
| `openpyxl` *(optional)* | importing from Excel files, and Excel templates | `pip install openpyxl` |
| `python-docx` *(optional)* | importing from Word files, and Word templates | `pip install python-docx` |
| A Google account and an OAuth client JSON *(optional)* | Google Drive backup | see section 7 |
| A web browser | print preview, and printing when the system has no direct "print" action for HTML files | any |
| A printer (thermal roll, dot matrix, A4 ...) *(optional)* | printing tokens and prescriptions | any printer the operating system can use |

Install every optional library with one command:

```
pip install -r requirements.txt
```

The program is written for **Windows** (it uses `%LOCALAPPDATA%` and the Windows "print" action). It also starts on
macOS and Linux, where it uses your home folder and opens receipts in the browser for printing.
A missing optional library never stops the program: the feature that needs it explains what to install.

## 2. Start

```
python doctor_token_app_colorfull.py
```

* **First start:** the **Clinic Registration** window asks you to choose a licence (1 Day, 7 Days, 30 Days or
  Lifetime) and enter the registration code. Ask your software provider for the code.
* After activation the **login window** appears.
* When the licence expires, the registration window appears again at the next start.

## 3. Default accounts

These demo logins are created the first time the database is made.

| Username | Password | Role |
|---|---|---|
| `admin` | `admin123` | Admin |
| `receptionist` | `reception123` | Receptionist |
| `ayesha`, `imran`, `sara` | `doctor123` | Doctor (linked to Dr. Ayesha Khan, Dr. Imran Shah, Dr. Sara Malik) |
| `superadmin` | set in the program code (`SUPERADMIN_DEFAULT_PASSWORD`) | Superadmin |

**Change every password after the first login.** The superadmin can change any password in *Change Password*.
The `superadmin` account is hidden from the Users panel.

### Roles

| Role | Panels |
|---|---|
| **Superadmin** | everything an admin has, plus Users, Upgrade License, Change Password, **Import Data**, **Archive & Clean-up** |
| **Admin** | Issue Token, Today's Queue, Prescription Print, Print Settings, Receipts & Customers, Add Medicine, Doctors, Medicines, History, Staff, Staff Salary, Date Reports, Google Drive. Also Users when no superadmin account exists |
| **Receptionist** | Issue Token, Today's Queue, Prescription Print, Print Settings, Receipts & Customers |
| **Doctor** | Add Medicine, only for the patients of the linked doctor |

## 4. Features, panel by panel

### Clinic

* **Issue Token**: enter the patient (name, age, gender, phone, notes), choose the doctor and generate a token.
  Numbers start at 1 for each doctor each day and can never repeat. The last token is shown in a card with the
  number of patients ahead. Print the token or save the slip as a text file.
* **Today's Queue**: pick a doctor and see today's tokens with live counts (total, waiting, serving, done, skipped).
  Buttons: **Call Next**, **Print Token**, **Mark Done**, **Skip**, **Re-queue**, **Cancel Order**, **Return Order**,
  **Delete**, **Export CSV**, **Refresh**. The list shows the reason of a cancelled or returned token.
* **Prescription Print**: list today's prescriptions, preview one, **Print Prescription**, **Save as text**, **Cancel Order**
  or **Return Order**.
* **Cancel Order / Return Order**: every cancel or return asks for a **reason** (required, at least 3 characters). A
  dialog offers common reasons to pick from, and you can edit the text or type your own. The reason, the user and the
  time are saved.

  | Panel | Cancel Order | Return Order |
  |---|---|---|
  | **Today's Queue** (token) | for a **Waiting** or **Serving** token: status becomes *Cancelled*; its active prescription is cancelled too | for a **Done** token: status becomes *Returned*; its active prescription is returned too |
  | **Prescription Print** (prescription) | cancels the patient's active prescription only; the visit stays as it is | returns the patient's active prescription only (medicines returned) |

  A cancelled or returned token cannot be re-queued, marked Done or Skipped again, and no new medicine can be added to
  it; it disappears from the doctor's patient list. Printed slips and prescriptions of a cancelled or returned order show
  a boxed **ORDER CANCELLED / ORDER RETURNED** stamp with the reason. The reason appears in the queue, History, the Date
  Reports (Tokens / Visits and Prescriptions tables) and the CSV export. If a doctor adds a new medicine after a
  prescription was cancelled, the new medicine is active and the cancelled ones stay on record.
* **Add Medicine** (the doctor's prescription panel): choose a patient from today's list, search and select a medicine,
  enter dosage, frequency, duration and instructions, add it to the pending list and **Save Prescription**. The patient's
  status can be updated here. Saved items can be deleted, and the slip saved as text.
* **Doctors**: add, edit or delete doctors (name, specialization, room, active).
* **Medicines**: maintain the medicine catalog (name, category, active) with search. A new database starts with a
  built-in catalog of 166 common medicines.
* **History**: search past visits by name or phone and by a From / To date, optionally filtered by doctor. The status
  and the cancel / return reason are shown.

### Staff

* **Staff**: name, designation, phone, CNIC, address, join date, monthly base salary, active flag and a **picture**
  (choose or remove). Search by name, designation, phone or CNIC.
* **Staff Salary**: choose a month, **generate the salary sheet for all active staff**, then edit each row
  (base, allowances, bonus, deductions; the **net salary is calculated automatically**), add notes, **Mark Paid /
  Mark Unpaid**, delete, and **Export CSV**. A summary line shows total net, paid and unpaid amounts.

### Reports

* **Date Reports**: choose a table, a **From** and **To** date and press **Show**. Quick ranges: Today, This week,
  This month, Last 30 days, This year, All dates. Tables: Tokens, Prescriptions, Doctors, Medicines, Users, Staff
  and Staff Salary. **Export CSV** saves what is shown. A salary month is listed when any day of it falls in the range.

### Settings and security

* **Print Settings**: see section 6.
* **Users** (superadmin, or admin when no superadmin exists): add or edit logins, role, linked doctor and active flag.
  When editing, leave the password blank to keep it.
* **Upgrade License** (superadmin): shows the current package and days remaining, and accepts a new registration code.
  Each registration code can be used **once**.
* **Change Password** (superadmin only): choose any account, confirm with **your own** superadmin password, enter the
  new password twice (at least 6 characters).
* **Import Data** (superadmin only): see the next section.
* **Google Drive**: see section 7.

### Receipts & Customers (admin, receptionist, superadmin)

Search and print both **live** and **archived** data in one place.

* Choose the print style at the top: **Colorful** (table view) or **Simple**. Paper size and orientation come from Print Settings.
* **Receipts** tab: search by patient, phone, doctor or token number; filter by source (*Live + Archived*, *Live only*, *Archived only*) and by From / To date. Print the **token receipt** or the **prescription** of the selected row (archived rows print exactly like live ones; cancelled / returned slips keep their stamp), or export the list to CSV.
* **Customers** tab: a customer is a patient, identified by name (not case-sensitive) plus phone digits. Search, filter by *Active* / *Archived*, see the visit history of the selected customer, **print a customer card**, or export to CSV.

### Archive & Clean-up (superadmin only)

Keeps the live tables small without losing anything. Set two patterns - one for **receipts** (a token slip with its prescriptions) and one for **customers** - each as *keep the last Y years, M months, D days* (at least one day). Anything older is moved to the archive tables.

* **Receipts** dated before the cut-off date move to `old_receipts`; their medicine lines are stored inside the row (`items`, JSON), so they can still be searched and printed.
* **Customers** with no visit since the cut-off move to `old_customers` (name, phone, age, gender, first / last visit, visit count). Their remaining live receipts move with them.
* **Save pattern** stores the settings, **Preview what would move** changes nothing, **Clean up now** asks for confirmation, saves a backup copy of the whole database to the `backups` folder (the newest 10 are kept), then moves the data in one all-or-nothing step. If anything fails, nothing is changed and the error is shown and printed in the terminal.
* Nothing runs automatically: cleaning up is always a button press.

### Import Data (superadmin only)

Loads records from a **Word (.docx)**, **Excel (.xlsx)** or **CSV** file into any table.

1. Open **Import Data**, choose the **table** from the dropdown list (Doctors, Medicines, Tokens, Prescriptions,
   Staff, Staff Salary or Users). The columns for that table are listed on screen (`*` = required).
2. Press **Save empty template...** to get an Excel or Word file with the right header row and one example row.
3. **Browse...** to the filled-in file, choose what happens to rows that already exist (**Skip** them or **Update**
   them), and press **Import data**.

How it reads the file:

* The first row of each Word table / Excel sheet must be the **column names**; the order does not matter and upper or
  lower case is ignored. A few common alternatives are accepted (for example `Date` for `Visit Date`).
* Every Excel sheet and every Word table that has all the required columns is imported; other sheets and tables are
  skipped and the log says why. Old `.xls` / `.doc` files must first be saved as `.xlsx` / `.docx`.
* Dates can be `YYYY-MM-DD`, `DD/MM/YYYY` or real Excel dates; months can be `2026-01` or `Jan 2026`; Yes / No columns
  accept Yes, No, 1, 0, True, False, Active, Inactive. Amounts may contain commas or `Rs`.
* Doctors and staff are matched by **name** (a leading "Dr." is ignored), so import **Doctors before Tokens**,
  **Tokens before Prescriptions** and **Staff before Staff Salary**. The net salary is calculated automatically.
* **Users:** a new user needs a password of at least 6 characters (stored as a hash; delete the file afterwards).
  The `superadmin` account and the superadmin role can never be imported, and an existing admin cannot be demoted
  or deactivated by an import.
* Text that starts like a spreadsheet formula (`=`, `@` ...) is saved with a leading apostrophe so it cannot run as a
  formula if the data is exported and opened in Excel later.
* The whole file is one database transaction. A row with a problem is skipped on its own; tick **Cancel the whole
  import if any row has an error** to import nothing unless every row is good. One Google Drive upload follows a
  successful import.
* **Every error is printed in the terminal** (standard error) that the program was started from, with the table, file,
  sheet or table name and the **row number**, for example `IMPORT ERROR [Tokens] list.xlsx, sheet 'Jan', row 7:
  Doctor 'Dr. Nobody' was not found`. The first 200 errors are also shown in the panel's log. Start the program with
  `python doctor_token_app_colorfull.py` in a terminal (not `pythonw` or a double-click without a console) to see them.
* Limits: 25 MB and 50 000 rows per file.

## 5. Interface

* Left sidebar menu with its own **scrollbar**, an icon and colour for every panel, and a coloured title banner on every page.
* Every dropdown is a **search box**: click it, type to filter, and a **result popup** appears; choose with the mouse or the
  arrow keys and Enter. Date fields open a small **calendar**.
* A **waiting window** appears whenever the database is being updated and closes when the update is finished.
* A header with the clock and a footer with the program credits.
* Required work is saved immediately; there is no separate "save database" step.

## 6. Receipt printing (Print Settings)

Print Settings (Admin and Receptionist panel) controls how **tokens and prescriptions** look and print. The choices are
saved automatically in `print_settings.json` and used for every print.

* **Receipt style**
  * **Colorful table view receipt**: coloured header, striped tables, boxed terms.
  * **Simple receipt (black & white)**: plain monospace text with dashed lines, best for thermal printers.
* **Paper size**

  | Choice | Width | Typical use |
  |---|---|---|
  | 57-58 mm (2 inch) | 58 mm | small shops, kiosks, mobile / Bluetooth billing, token slips |
  | 76 mm (3 inch) | 76 mm | dot matrix, kitchen printers (ribbon, carbon copies) |
  | 79.5-80 mm (3 inch) | 80 mm | restaurants, pharmacies, general stores, supermarkets |
  | 104-112 mm (4 inch) | 104 mm | courier labels, airway bills, wide receipts (use Custom for 112 mm) |
  | 210 mm (A4) | 210 x 297 mm | portable mobile printers, invoices, documents |
  | Custom | any width and height, 20 to 1000 mm | any other paper |

* **View**: **Portrait** or **Landscape**. Roll paper keeps its width and the length follows the content; landscape makes
  the slip wider and shorter. A4 and custom sizes swap width and height.
* **Fills the page**: the signature, the terms and the footer line sit at the bottom edge and the details stay at the top.
  Roll paper is cut to the content length; a custom page shrinks or enlarges the type to fit; A4 uses larger type and
  taller table rows.
* **Terms & conditions**: a block printed at the bottom of every receipt. Edit the text for the token slip and for the
  prescription separately, one condition per line. Turn it off with the tick box, or **Reset to default terms**.
  **Edit the wording to match your own clinic's policies.**
* **Paper preview**: a to-scale drawing of the page with its size in millimetres.
* **Print sample token / Print sample prescription**: test a size before real use.
* **Open a print preview in the browser**: tick this to always choose the printer and paper in the browser (Ctrl+P).

**Printing tips.** The program writes the receipt as a web page with the chosen page size and sends it to the printer with
the system's "print" action. If your system does not honour the paper size, tick the browser option, choose your printer,
set margins to *None* and scale to *100 %*, and make sure the browser's paper size matches the one shown in Print Settings.

## 7. Google Drive backup

The program can keep **one live copy of the database** in your Google Drive (`clinic_database.sqlite`).

**One-time setup**

1. Open the Google Cloud Console, create a project and **enable the Google Drive API**.
2. Configure the OAuth consent screen (add your Google account as a test user if the app is in testing mode).
3. Create credentials: **OAuth client ID**, application type **Desktop app**, and download the **JSON file**.
4. In the program open **Google Drive**, press **Browse...** and choose the JSON file, then **Connect / Reconnect**.
5. Sign in to Google in the browser window that opens and allow access. The database is uploaded straight away.

**Daily use**

* While connected, **every new entry, update or delete** (any panel) uploads the database automatically, and a waiting
  window shows "Updating database on Google Drive". Several quick changes are merged into one upload.
* While **not connected**, changes are saved only in the local database, with a short "Saving to the local database"
  window. Connecting later uploads the current database.
* If an upload fails (for example no Internet), the change is still safe in the local database; press **Sync now** later.
* **Disconnect** stops uploads; the local database keeps working.
* The program asks only for the `drive.file` permission, which covers files the program itself created. It never stores your
  Google password.

The Drive copy is a **backup**. The program does not download it again automatically; to restore, download the file
from Drive and replace `meeting_token.db` while the program is closed.

## 8. Files the program creates

The main folder is `%LOCALAPPDATA%\MeetingToken` on Windows (your home folder is used when `LOCALAPPDATA` is not set).

| File | Content |
|---|---|
| `meeting_token.db` | the database: doctors, tokens, prescriptions, medicines, users, staff, salaries, licence, and the `old_receipts` / `old_customers` archive tables |
| `archive_settings.json` | the saved Archive & Clean-up patterns |
| `backups\` | automatic database copies made before each clean-up (newest 10 kept) |
| `print_settings.json` | receipt style, paper size, orientation and terms text |
| `google_drive_settings.json` | the saved OAuth JSON location and the Drive file id |
| `google_drive_token.json` | the Google sign-in token (keep it private) |
| `MTokenGenerator\license.ini` | the activation record, in the licence folder next to `MeetingToken` |

Receipts and slips are written to temporary files, and the files you export (CSV, text slips) go where you choose.

## 9. Security notes

* Passwords are stored as **salted SHA-256 hashes**, never as plain text.
* Change all default passwords and the superadmin password in the code before giving the program to a customer.
* Licence codes are one-time codes. The activation record is stored encrypted in `license.ini` and also in the database.
* The Google token file allows access to the Drive files created by this program; do not share it.

## 10. Backup advice

Use Google Drive backup and also copy `meeting_token.db` to another place regularly (close the program first).
To move to a new computer, copy the program file, `meeting_token.db`, `print_settings.json` and the licence folder.

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| "unable to open database file" | Delete an empty or damaged `meeting_token.db` in the `MeetingToken` folder and start again; the program creates the folder and all tables by itself. |
| Import says it needs openpyxl or python-docx | Run `pip install openpyxl python-docx`. |
| Import errors are not visible | Start the program from a terminal (`python doctor_token_app_colorfull.py`); the errors are printed there and the first 200 also appear in the Import Data log. |
| Staff picture will not load | Install Pillow (`pip install pillow`) or use a PNG / GIF file. |
| Google Drive says to install packages | Run `pip install -r requirements.txt`. |
| Google sign-in is refused | Check the Drive API is enabled, the OAuth client type is **Desktop app**, and your account is a test user. |
| Receipt prints on the wrong paper size | Tick *Open a print preview in the browser* in Print Settings and set the same paper size in the print dialog. |
| Registration window appears again | The licence expired or the licence file is missing; enter a new registration code. |

## 12. Known limits

* Customers are matched by name and phone: the same person entered with a different spelling or number counts as two customers.
* Archived receipts cannot be cancelled, returned or edited; they are read-only history.
* The program is single-user per database file: run it on one computer at a time.
* Google Drive is an **upload-only backup**, not a live shared database.
* Printing goes through the system's HTML handler or the browser, so exact roll-paper behaviour depends on the printer driver.
* The Windows "print" action is used for direct printing; other systems open the browser.
