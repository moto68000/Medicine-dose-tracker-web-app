"""
FastAPI application for Medicine Dose Tracker.
"""
import io
import csv
from datetime import datetime, date
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, status, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from .models import (
    User, Medicine, DoseLog, ReminderNotification,
    UserRegister, UserLogin, UserOut, TokenOut,
    MedicineCreate, MedicineUpdate, MedicineOut,
    DoseLogCreate, DoseLogOut, ReminderOut, AdherenceStatsOut
)
from .auth import (
    hash_password, verify_password, create_access_token,
    decode_access_token, oauth2_scheme
)
from .database import get_db, init_db
from .scheduler import start_scheduler, stop_scheduler

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Medicine Dose Tracker API",
    description="Fullstack Prescription & Medicine Dose Adherence Management System.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()
    start_scheduler()


@app.on_event("shutdown")
def on_shutdown():
    stop_scheduler()


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Dependency validating JWT and returning authenticated user."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials missing.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = int(payload.get("sub"))
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User account not found.")
    return user


# ==============================================================================
# Authentication Endpoints
# ==============================================================================

@app.post("/api/auth/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED, tags=["Auth"])
def register(payload: UserRegister, db: Session = Depends(get_db)):
    """Registers a new user account."""
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@app.post("/api/auth/login", response_model=TokenOut, tags=["Auth"])
def login(payload: UserLogin, db: Session = Depends(get_db)):
    """Authenticates a user and issues a JWT token."""
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(user.id, user.email)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@app.get("/api/auth/me", response_model=UserOut, tags=["Auth"])
def get_current_user_profile(user: User = Depends(get_current_user)):
    """Returns the authenticated user profile."""
    return user


# ==============================================================================
# Medicines Management (CRUD)
# ==============================================================================

@app.get("/api/medicines", response_model=List[MedicineOut], tags=["Medicines"])
def list_medicines(
    active_only: bool = True,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists all medicines tracked by the current user."""
    query = db.query(Medicine).filter(Medicine.user_id == user.id)
    if active_only:
        query = query.filter(Medicine.is_active == True)
    return query.order_by(Medicine.name.asc()).all()


@app.post("/api/medicines", response_model=MedicineOut, status_code=status.HTTP_201_CREATED, tags=["Medicines"])
def create_medicine(
    payload: MedicineCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Adds a new medicine with dosage and frequency details."""
    med = Medicine(
        user_id=user.id,
        name=payload.name.strip(),
        category=payload.category,
        dosage_amount=payload.dosage_amount.strip(),
        dosage_unit=payload.dosage_unit.strip(),
        frequency=payload.frequency.strip(),
        times_of_day=payload.times_of_day.strip() if payload.times_of_day else "08:00",
        inventory_count=payload.inventory_count,
        low_inventory_alert=payload.low_inventory_alert,
        instructions=payload.instructions,
        is_active=payload.is_active,
    )
    db.add(med)
    db.commit()
    db.refresh(med)
    return med


@app.get("/api/medicines/{medicine_id}", response_model=MedicineOut, tags=["Medicines"])
def get_medicine(
    medicine_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieves a specific medicine by ID."""
    med = db.query(Medicine).filter(Medicine.id == medicine_id, Medicine.user_id == user.id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")
    return med


@app.put("/api/medicines/{medicine_id}", response_model=MedicineOut, tags=["Medicines"])
def update_medicine(
    medicine_id: int,
    payload: MedicineUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Updates medicine details (dosage, frequency, inventory stock, instructions)."""
    med = db.query(Medicine).filter(Medicine.id == medicine_id, Medicine.user_id == user.id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(med, field, val)

    med.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(med)
    return med


@app.delete("/api/medicines/{medicine_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Medicines"])
def delete_medicine(
    medicine_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes a medicine and its associated logs."""
    med = db.query(Medicine).filter(Medicine.id == medicine_id, Medicine.user_id == user.id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")

    db.delete(med)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==============================================================================
# Dose Logging & Adherence
# ==============================================================================

@app.post("/api/medicines/{medicine_id}/take", response_model=DoseLogOut, tags=["Doses"])
def take_dose(
    medicine_id: int,
    payload: Optional[DoseLogCreate] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Logs a dose as taken and automatically decrements inventory count."""
    med = db.query(Medicine).filter(Medicine.id == medicine_id, Medicine.user_id == user.id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")

    # Decrement inventory stock
    if med.inventory_count > 0:
        med.inventory_count -= 1

    scheduled_time = payload.scheduled_time if payload else datetime.utcnow().strftime("%Y-%m-%d %H:%M")
    notes = payload.notes if payload else "Taken on schedule"

    log = DoseLog(
        user_id=user.id,
        medicine_id=med.id,
        scheduled_time=scheduled_time,
        taken_at=datetime.utcnow(),
        status="taken",
        dosage_logged=f"{med.dosage_amount} {med.dosage_unit}",
        notes=notes,
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    log_out = DoseLogOut.model_validate(log)
    log_out.medicine_name = med.name
    return log_out


@app.get("/api/doses/logs", response_model=List[DoseLogOut], tags=["Doses"])
def list_dose_logs(
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns dose history logs for the current user."""
    logs = (
        db.query(DoseLog)
        .filter(DoseLog.user_id == user.id)
        .order_by(DoseLog.taken_at.desc())
        .limit(limit)
        .all()
    )
    res = []
    for l in logs:
        item = DoseLogOut.model_validate(l)
        item.medicine_name = l.medicine.name if l.medicine else "Unknown"
        res.append(item)
    return res


@app.get("/api/doses/adherence", response_model=AdherenceStatsOut, tags=["Doses"])
def get_adherence_stats(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Calculates overall medication adherence score and low stock alerts."""
    meds = db.query(Medicine).filter(Medicine.user_id == user.id, Medicine.is_active == True).all()
    total_active = len(meds)

    today_str = date.today().isoformat()
    all_logs = db.query(DoseLog).filter(DoseLog.user_id == user.id).all()
    total_logs = len(all_logs)

    today_logs = [l for l in all_logs if l.taken_at.date() == date.today()]
    doses_today = len(today_logs)

    # Calculate adherence rate (taken vs total scheduled)
    adherence_pct = 100.0
    if total_logs > 0:
        taken_count = sum(1 for l in all_logs if l.status == "taken")
        adherence_pct = round((taken_count / total_logs) * 100.0, 1)

    low_warnings = []
    for m in meds:
        if m.inventory_count <= m.low_inventory_alert:
            low_warnings.append(f"{m.name}: {m.inventory_count} {m.dosage_unit} remaining")

    return AdherenceStatsOut(
        total_active_medicines=total_active,
        doses_taken_today=doses_today,
        total_doses_logged=total_logs,
        adherence_percentage=adherence_pct,
        low_inventory_warnings=low_warnings,
    )


# ==============================================================================
# Reminders & Notifications
# ==============================================================================

@app.get("/api/reminders", response_model=List[ReminderOut], tags=["Reminders"])
def get_reminders(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns unread and recent reminder notifications."""
    return (
        db.query(ReminderNotification)
        .filter(ReminderNotification.user_id == user.id)
        .order_by(ReminderNotification.created_at.desc())
        .limit(20)
        .all()
    )


@app.put("/api/reminders/{reminder_id}/read", tags=["Reminders"])
def mark_reminder_read(
    reminder_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Marks a reminder notification as read."""
    reminder = (
        db.query(ReminderNotification)
        .filter(ReminderNotification.id == reminder_id, ReminderNotification.user_id == user.id)
        .first()
    )
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    reminder.is_read = True
    db.commit()
    return {"message": "Reminder marked as read"}


# ==============================================================================
# Export Data (CSV & JSON)
# ==============================================================================

@app.get("/api/export/csv", tags=["Export"])
def export_csv(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generates a downloadable CSV report of all medicines and dose logs."""
    output = io.StringIO()
    writer = csv.writer(output)

    # 1. Medicines Header & Rows
    writer.writerow(["--- MEDICATIONS ---"])
    writer.writerow(["Name", "Category", "Dosage", "Frequency", "Times of Day", "Inventory Count", "Instructions"])
    meds = db.query(Medicine).filter(Medicine.user_id == user.id).all()
    for m in meds:
        writer.writerow([
            m.name, m.category, f"{m.dosage_amount} {m.dosage_unit}",
            m.frequency, m.times_of_day, m.inventory_count, m.instructions or ""
        ])

    writer.writerow([])
    # 2. Dose Logs Header & Rows
    writer.writerow(["--- DOSE LOGS HISTORY ---"])
    writer.writerow(["Medicine Name", "Dosage Logged", "Taken At", "Status", "Notes"])
    logs = db.query(DoseLog).filter(DoseLog.user_id == user.id).order_by(DoseLog.taken_at.desc()).all()
    for l in logs:
        med_name = l.medicine.name if l.medicine else "Unknown"
        writer.writerow([med_name, l.dosage_logged, l.taken_at.strftime("%Y-%m-%d %H:%M:%S"), l.status, l.notes or ""])

    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=medicine_tracker_{user.id}.csv"},
    )


# ==============================================================================
# Demo Seed Loader
# ==============================================================================

@app.post("/api/demo/seed", tags=["Demo"])
def seed_demo_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Seeds sample prescriptions and dose history for testing."""
    sample_meds = [
        {
            "name": "Amoxicillin",
            "category": "Capsule",
            "dosage_amount": "500",
            "dosage_unit": "mg",
            "frequency": "Every 8 hours",
            "times_of_day": "08:00, 16:00, 22:00",
            "inventory_count": 18,
            "instructions": "Take with a full glass of water after food.",
        },
        {
            "name": "Lisinopril",
            "category": "Tablet",
            "dosage_amount": "10",
            "dosage_unit": "mg",
            "frequency": "Once daily",
            "times_of_day": "08:00",
            "inventory_count": 4,  # Triggers low inventory warning!
            "instructions": "Blood pressure management. Take morning with breakfast.",
        },
        {
            "name": "Vitamin D3",
            "category": "Softgel",
            "dosage_amount": "2000",
            "dosage_unit": "IU",
            "frequency": "Once daily",
            "times_of_day": "12:00",
            "inventory_count": 45,
            "instructions": "Daily immune and bone supplement.",
        },
        {
            "name": "Ibuprofen",
            "category": "Tablet",
            "dosage_amount": "400",
            "dosage_unit": "mg",
            "frequency": "As needed",
            "times_of_day": "14:00",
            "inventory_count": 22,
            "instructions": "For headache or muscle pain. Do not exceed 1200mg daily.",
        },
    ]

    for m_data in sample_meds:
        med = Medicine(user_id=user.id, **m_data)
        db.add(med)
        db.commit()
        db.refresh(med)

        # Add sample dose logs
        log = DoseLog(
            user_id=user.id,
            medicine_id=med.id,
            scheduled_time=datetime.utcnow().strftime("%Y-%m-%d 08:00"),
            taken_at=datetime.utcnow(),
            status="taken",
            dosage_logged=f"{med.dosage_amount} {med.dosage_unit}",
            notes="Morning dose taken on time.",
        )
        db.add(log)

    db.commit()
    return {"message": "Demo prescriptions and dose logs seeded successfully!"}


# Mount Frontend SPA
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index():
        return FileResponse(STATIC_DIR / "index.html")
