"""
Integration and unit tests for Medicine Dose Tracker API.
"""
import unittest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.models import Base
from src.database import get_db
from src.app import app


class TestMedicineDoseTracker(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # In-memory SQLite for testing
        cls.test_engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=cls.test_engine
        )
        Base.metadata.create_all(bind=cls.test_engine)

        def override_get_db():
            db = cls.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=cls.test_engine)

    def test_01_register_and_login(self):
        # Register user
        reg_payload = {
            "email": "sarah.connor@example.com",
            "full_name": "Sarah Connor",
            "password": "strongPassword123",
        }
        res = self.client.post("/api/auth/register", json=reg_payload)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["user"]["email"], "sarah.connor@example.com")
        token = data["access_token"]

        # Duplicate register fails
        res_dup = self.client.post("/api/auth/register", json=reg_payload)
        self.assertEqual(res_dup.status_code, 400)

        # Login with correct password
        login_res = self.client.post(
            "/api/auth/login",
            json={"email": "sarah.connor@example.com", "password": "strongPassword123"},
        )
        self.assertEqual(login_res.status_code, 200)

        # Login with wrong password
        login_fail = self.client.post(
            "/api/auth/login",
            json={"email": "sarah.connor@example.com", "password": "wrongPassword"},
        )
        self.assertEqual(login_fail.status_code, 401)

        # Store token for subsequent tests
        self.__class__.token = token
        self.__class__.auth_headers = {"Authorization": f"Bearer {token}"}

    def test_02_create_and_list_medicines(self):
        headers = self.__class__.auth_headers

        # Create Amoxicillin
        med1 = {
            "name": "Amoxicillin",
            "category": "Capsule",
            "dosage_amount": "500",
            "dosage_unit": "mg",
            "frequency": "Every 8 hours",
            "times_of_day": "08:00, 16:00, 22:00",
            "inventory_count": 20,
            "low_inventory_alert": 5,
            "instructions": "Take after meals",
        }
        res1 = self.client.post("/api/medicines", json=med1, headers=headers)
        self.assertEqual(res1.status_code, 201)
        med1_data = res1.json()
        self.assertEqual(med1_data["name"], "Amoxicillin")
        self.__class__.med1_id = med1_data["id"]

        # Create Lisinopril
        med2 = {
            "name": "Lisinopril",
            "category": "Tablet",
            "dosage_amount": "10",
            "dosage_unit": "mg",
            "frequency": "Once daily",
            "times_of_day": "08:00",
            "inventory_count": 3,  # <= 5, triggers low stock alert
            "low_inventory_alert": 5,
            "instructions": "Take in the morning",
        }
        res2 = self.client.post("/api/medicines", json=med2, headers=headers)
        self.assertEqual(res2.status_code, 201)
        self.__class__.med2_id = res2.json()["id"]

        # List medicines
        list_res = self.client.get("/api/medicines", headers=headers)
        self.assertEqual(list_res.status_code, 200)
        meds = list_res.json()
        self.assertEqual(len(meds), 2)

    def test_03_update_medicine(self):
        headers = self.__class__.auth_headers
        med_id = self.__class__.med1_id

        update_payload = {
            "dosage_amount": "875",
            "instructions": "Updated dosage: take with full glass of water",
        }
        res = self.client.put(f"/api/medicines/{med_id}", json=update_payload, headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["dosage_amount"], "875")
        self.assertIn("Updated dosage", data["instructions"])

    def test_04_take_dose_and_adherence(self):
        headers = self.__class__.auth_headers
        med_id = self.__class__.med1_id

        # Initial stock: 20
        res_take = self.client.post(
            f"/api/medicines/{med_id}/take",
            json={"medicine_id": med_id, "notes": "Test morning dose"},
            headers=headers,
        )
        self.assertEqual(res_take.status_code, 200)
        log_data = res_take.json()
        self.assertEqual(log_data["medicine_name"], "Amoxicillin")
        self.assertEqual(log_data["status"], "taken")

        # Verify medicine stock decremented to 19
        med_res = self.client.get(f"/api/medicines/{med_id}", headers=headers)
        self.assertEqual(med_res.json()["inventory_count"], 19)

        # Check adherence stats
        stats_res = self.client.get("/api/doses/adherence", headers=headers)
        self.assertEqual(stats_res.status_code, 200)
        stats = stats_res.json()
        self.assertEqual(stats["total_active_medicines"], 2)
        self.assertEqual(stats["doses_taken_today"], 1)
        self.assertEqual(stats["adherence_percentage"], 100.0)
        self.assertGreaterEqual(len(stats["low_inventory_warnings"]), 1)  # Lisinopril stock=3 <= 5

    def test_05_export_csv(self):
        headers = self.__class__.auth_headers
        res = self.client.get("/api/export/csv", headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/csv", res.headers["content-type"])
        content = res.text
        self.assertIn("Amoxicillin", content)
        self.assertIn("Lisinopril", content)
        self.assertIn("--- MEDICATIONS ---", content)

    def test_06_delete_medicine(self):
        headers = self.__class__.auth_headers
        med_id = self.__class__.med2_id

        del_res = self.client.delete(f"/api/medicines/{med_id}", headers=headers)
        self.assertEqual(del_res.status_code, 204)

        # Verify medicine count reduced
        list_res = self.client.get("/api/medicines", headers=headers)
        self.assertEqual(len(list_res.json()), 1)


if __name__ == "__main__":
    unittest.main()
