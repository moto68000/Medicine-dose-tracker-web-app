# 💊 MediTracker - Medicine Dose Tracker Web Application

A full-stack, secure **Prescription & Medicine Dose Adherence Management System** built with **FastAPI**, **SQLAlchemy 2.0**, **Native Bcrypt & JWT**, **APScheduler Background Reminders**, and a modern interactive Single-Page Application (SPA) frontend.

This project fulfills the [Medicine dose tracker web app](https://www.codementor.io/projects/web/medicine-dose-tracker-b6evlas194) specification on **Codementor (DevProjects)**, covering all core requirements and extra challenges (background reminder cron service, real-time adherence analytics, inventory restock alerts, and CSV export).

---

## ✨ Features

- 🔐 **Secure Authentication & RBAC**:
  - User registration and login powered by native `bcrypt` password hashing and signed JWT tokens (`HS256`).
- 💊 **Complete Prescription CRUD**:
  - Add, view, edit, and delete medications with medicine name, category (Tablet, Capsule, Syrup, Drops, Injection), dosage amount & unit, frequency, and daily time schedules.
  - Custom doctor instructions and food/meal guidelines.
- 📉 **Inventory Tracking & Low Stock Warnings**:
  - Visual stock level progress bars.
  - Automated warning badges when pill stock falls below the threshold ($\le 5$ units).
- ✅ **One-Click Dose Adherence Logging**:
  - Log doses with a single click ("Take Dose"), automatically decrementing inventory and updating adherence percentages.
- 🕒 **Audit History & Dose Timeline**:
  - Comprehensive history table recording timestamp, logged dosage, status (taken/missed), and notes.
- ⏰ **Background Reminder Service (APScheduler)**:
  - Background cron queue evaluating upcoming medication times and generating notifications.
- 📄 **Data Export**:
  - Export complete prescription profiles and dose history logs into structured CSV format.
- 🎨 **Modern Responsive UI**:
  - Glassmorphic medical UI design with Dark and Light mode support.

---

## 📁 Project Structure

```text
medicine-dose-tracker/
├── src/
│   ├── __init__.py
│   ├── models.py       # SQLAlchemy ORM models & Pydantic schemas
│   ├── database.py     # SQLite engine & session management
│   ├── auth.py         # Native bcrypt hashing & JWT tokens
│   ├── scheduler.py    # APScheduler background dose reminders & stock alerts
│   └── app.py          # FastAPI application routes & SPA static server
├── static/
│   ├── index.html      # Responsive Single-Page Application layout
│   ├── css/style.css   # Dark/Light Glassmorphic stylesheet
│   └── js/app.js       # Client state, auth flow, and interactive dashboard
├── tests/
│   ├── __init__.py
│   └── test_api.py     # Comprehensive automated test suite
├── main.py             # Server runner with dynamic port detection
├── requirements.txt    # Python dependencies
└── README.md           # Documentation
```

---

## 🚀 Getting Started

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Application
```bash
python main.py
```
Or with custom port:
```bash
python main.py -p 8000
```

### 3. Open in Browser
- 🌐 **Web Dashboard:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- 📑 **Swagger API Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## 🧪 Running Automated Tests

```bash
python -m unittest discover -s tests
```
