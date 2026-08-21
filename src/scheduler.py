"""
Background reminder queue and cron service using APScheduler.
"""
from datetime import datetime
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session
from .database import SessionLocal
from .models import Medicine, ReminderNotification, DoseLog

logger = logging.getLogger("medicine_scheduler")
scheduler = BackgroundScheduler()


def check_and_dispatch_reminders():
    """
    Cron job evaluating medicine schedules and low stock warnings.
    """
    db: Session = SessionLocal()
    try:
        now = datetime.utcnow()
        current_time_str = now.strftime("%H:%M")

        active_meds = db.query(Medicine).filter(Medicine.is_active == True).all()

        for med in active_meds:
            # 1. Low inventory check
            if med.inventory_count <= med.low_inventory_alert:
                existing_alert = (
                    db.query(ReminderNotification)
                    .filter(
                        ReminderNotification.medicine_id == med.id,
                        ReminderNotification.is_read == False,
                        ReminderNotification.message.like("%Low inventory%"),
                    )
                    .first()
                )
                if not existing_alert:
                    alert_msg = f"⚠️ Low inventory warning: {med.name} has only {med.inventory_count} {med.dosage_unit} remaining. Refill prescription soon!"
                    notification = ReminderNotification(
                        user_id=med.user_id,
                        medicine_id=med.id,
                        message=alert_msg,
                        channel="in_app",
                    )
                    db.add(notification)
                    logger.info(f"Created low inventory notification for medicine '{med.name}' (User {med.user_id})")

            # 2. Scheduled dose evaluation
            times = [t.strip() for t in (med.times_of_day or "").split(",") if t.strip()]
            for t_str in times:
                # Check if current time matches scheduled time (or within hour window)
                if t_str == current_time_str:
                    existing_reminder = (
                        db.query(ReminderNotification)
                        .filter(
                            ReminderNotification.medicine_id == med.id,
                            ReminderNotification.created_at >= now.replace(second=0, microsecond=0),
                        )
                        .first()
                    )
                    if not existing_reminder:
                        msg = f"⏰ Dose Reminder: It's time to take {med.dosage_amount} {med.dosage_unit} of {med.name} ({med.instructions or 'Prescription'})"
                        reminder = ReminderNotification(
                            user_id=med.user_id,
                            medicine_id=med.id,
                            message=msg,
                            channel="email_simulated",
                        )
                        db.add(reminder)
                        logger.info(f"Dispatched dose reminder for {med.name} to User {med.user_id}")

        db.commit()
    except Exception as e:
        logger.error(f"Error in scheduler job: {e}")
        db.rollback()
    finally:
        db.close()


def start_scheduler():
    """Starts the background scheduler."""
    if not scheduler.running:
        scheduler.add_job(
            check_and_dispatch_reminders,
            "interval",
            minutes=1,
            id="medicine_reminder_job",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Medicine reminder background scheduler started successfully.")


def stop_scheduler():
    """Stops the background scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
