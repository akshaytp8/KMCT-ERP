import unittest
from datetime import date

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app import models
from app.database import Base
from app.routers.faculty import (
    _available_coff_days,
    _coff_remaining_by_credit,
    _remaining_after_future_approved_coff_usage,
    _validate_coff_claim_date,
    process_approval,
)
from app.routers.hr_admin import (
    attendance_status_for_minutes,
    attendance_working_minutes,
    hr_mark_attendance,
    hr_leave_settings_delete,
    hr_leave_settings_update,
    normalize_employee_faculty_type,
)
from app.seed import seed_database


class AttendancePolicyTests(unittest.TestCase):
    def test_worked_time_thresholds(self):
        self.assertEqual(attendance_working_minutes("08:00", "11:59"), 239)
        self.assertEqual(attendance_working_minutes("08:00", "12:00"), 240)
        self.assertEqual(attendance_working_minutes("08:00", "15:59"), 479)
        self.assertEqual(attendance_working_minutes("08:00", "16:00"), 480)

        self.assertEqual(attendance_status_for_minutes(239), "Absent")
        self.assertEqual(attendance_status_for_minutes(240), "Half Day")
        self.assertEqual(attendance_status_for_minutes(479), "Half Day")
        self.assertEqual(attendance_status_for_minutes(480), "Present")


class SeedBehaviorTests(unittest.TestCase):
    def test_demo_login_seeding_does_not_recreate_removed_employee_rows(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as db:
                seed_database(db)
                seed_database(db)

                employees = db.scalars(
                    select(models.Employee).where(
                        models.Employee.employee_no.in_(["E001", "E002", "E003"])
                    )
                ).all()
                staff_users = db.scalars(
                    select(models.User).where(
                        models.User.username.in_(["faculty", "hod", "principal"])
                    )
                ).all()

                self.assertEqual(employees, [])
                self.assertEqual(len(staff_users), 3)
        finally:
            engine.dispose()


class COffExpiryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.employee = models.Employee(
            employee_no="COFF-TEST",
            full_name="C-Off Test",
            status="Active",
        )
        self.db.add(self.employee)
        self.db.flush()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_credits_expire_on_day_31_and_approved_use_reduces_balance(self):
        credit = models.HRCOffCredit(
            employee_id=self.employee.id,
            earned_date=date(2026, 1, 1),
            days=1,
            reason="Approved extra duty",
            status="Approved",
        )
        self.db.add(credit)
        self.db.flush()
        self.assertEqual(
            _available_coff_days(self.db, self.employee.id, date(2026, 1, 31)),
            1,
        )
        self.assertEqual(
            _available_coff_days(self.db, self.employee.id, date(2026, 2, 1)),
            0,
        )

        self.db.add(models.HRCOffUtilisation(
            employee_id=self.employee.id,
            utilisation_date=date(2026, 1, 15),
            days=0.5,
            reason="Approved C-Off leave",
            status="Approved",
        ))
        self.db.flush()
        self.assertEqual(
            _available_coff_days(self.db, self.employee.id, date(2026, 1, 31)),
            0.5,
        )

    def test_pending_use_reserves_balance(self):
        self.db.add(models.HRCOffCredit(
            employee_id=self.employee.id,
            earned_date=date(2026, 1, 1),
            days=1,
            reason="Approved extra duty",
            status="Approved",
        ))
        self.db.add(models.HRCOffUtilisation(
            employee_id=self.employee.id,
            utilisation_date=date(2026, 1, 15),
            days=0.5,
            reason="Pending C-Off leave",
            status="Pending L1",
        ))
        self.db.flush()
        self.assertEqual(
            _available_coff_days(self.db, self.employee.id, date(2026, 1, 20)),
            0.5,
        )

    def test_approved_future_use_is_reserved_from_available_balance(self):
        today = date(2026, 1, 10)
        credit = models.HRCOffCredit(
            employee_id=self.employee.id,
            earned_date=date(2026, 1, 1),
            days=1,
            reason="Approved extra duty",
            status="Approved",
        )
        usage = models.HRCOffUtilisation(
            employee_id=self.employee.id,
            utilisation_date=date(2026, 1, 15),
            days=1,
            reason="Approved C-Off leave",
            status="Approved",
        )
        self.db.add_all([credit, usage])
        self.db.flush()

        remaining = _coff_remaining_by_credit(self.db, self.employee.id, today)
        available = _remaining_after_future_approved_coff_usage(
            [credit], remaining, [usage], today
        )

        self.assertEqual(remaining[credit.id], 1)
        self.assertEqual(available[credit.id], 0)

    def test_coff_claim_must_be_within_30_days_of_extra_duty(self):
        on_date = date(2026, 1, 31)
        _validate_coff_claim_date(date(2026, 1, 1), on_date)

        with self.assertRaises(HTTPException) as error:
            _validate_coff_claim_date(date(2025, 12, 31), on_date)

        self.assertEqual(error.exception.status_code, 422)
        self.assertIn("claimed within 30 calendar days", error.exception.detail)

    def test_coff_claim_cannot_use_a_future_extra_duty_date(self):
        with self.assertRaises(HTTPException) as error:
            _validate_coff_claim_date(date(2026, 2, 1), date(2026, 1, 31))

        self.assertEqual(error.exception.status_code, 422)
        self.assertIn("cannot be in the future", error.exception.detail)

    def test_expired_leave_approval_is_cancelled(self):
        hod = self._reviewer("HOD", "hod-expiry")
        self.db.add(models.HRCOffCredit(
            employee_id=self.employee.id,
            earned_date=date(2026, 1, 1),
            days=1,
            reason="Approved extra duty",
            status="Approved",
        ))
        request = models.HRCOffUtilisation(
            employee_id=self.employee.id,
            utilisation_date=date(2026, 2, 1),
            days=1,
            reason="Late C-Off leave",
            status="Pending L1",
        )
        self.db.add(request)
        self.db.flush()

        result = process_approval(
            "coff-use", request.id, {"decision": "Approve"}, hod, self.db
        )

        self.assertEqual(result["status"], "Expired")
        self.assertEqual(self.db.get(models.HRCOffUtilisation, request.id).status, "Expired")

    def test_final_od_approval_marks_attendance_on_duty(self):
        hod = self._reviewer("HOD", "hod-od")
        principal = self._reviewer("PRINCIPAL", "principal-od")
        request = models.HRODRequest(
            employee_id=self.employee.id,
            od_date=date(2026, 1, 15),
            purpose="Official duty",
            status="Pending",
        )
        self.db.add(request)
        self.db.flush()

        process_approval("od", request.id, {"decision": "Approve"}, hod, self.db)
        self.assertEqual(request.status, "Pending L2")
        process_approval("od", request.id, {"decision": "Approve"}, principal, self.db)

        attendance = self.db.scalar(
            select(models.HRAttendance).where(
                models.HRAttendance.employee_id == self.employee.id,
                models.HRAttendance.attendance_date == date(2026, 1, 15),
            )
        )
        self.assertEqual(request.status, "Approved")
        self.assertEqual(attendance.status, "On Duty")

    def test_hr_cannot_manually_mark_present_without_eight_hours(self):
        hr_admin = self._reviewer("HR_ADMIN", "hr-attendance")
        self.db.commit()
        for out_time in (None, "15:59"):
            payload = {
                "employee_id": self.employee.id,
                "attendance_date": "2026-01-15",
                "status": "Present",
                "in_time": "08:00" if out_time else None,
                "out_time": out_time,
            }
            with self.subTest(out_time=out_time):
                with self.assertRaises(HTTPException) as error:
                    hr_mark_attendance(payload, hr_admin, self.db)
                self.assertEqual(error.exception.status_code, 422)
                self.db.rollback()

        result = hr_mark_attendance(
            {
                "employee_id": self.employee.id,
                "attendance_date": "2026-01-15",
                "status": "Present",
                "in_time": "08:00",
                "out_time": "16:00",
            },
            hr_admin,
            self.db,
        )
        self.assertEqual(result["status"], "Present")

    def test_leave_policy_can_be_edited_and_soft_deleted(self):
        hr_admin = self._reviewer("HR_ADMIN", "hr-leave-policy")
        policy = models.HRLeaveType(
            name="Old Leave",
            faculty_type="ALL",
            annual_quota=10,
            is_paid=True,
            is_active=True,
        )
        self.db.add(policy)
        self.db.commit()

        updated = hr_leave_settings_update(
            policy.id,
            {
                "name": "New Leave",
                "annual_quota": 12,
                "faculty_type": "NON_TEACHING",
                "is_paid": False,
            },
            hr_admin,
            self.db,
        )

        self.assertEqual(updated["name"], "New Leave")
        self.assertEqual(updated["faculty_type"], "NON_TEACHING")
        self.assertEqual(updated["annual_quota"], 12)
        self.assertFalse(updated["is_paid"])

        deleted = hr_leave_settings_delete(policy.id, hr_admin, self.db)

        self.assertTrue(deleted["deleted"])
        self.assertFalse(self.db.get(models.HRLeaveType, policy.id).is_active)

    def test_old_faculty_type_values_normalize_to_new_labels(self):
        self.assertEqual(normalize_employee_faculty_type("TECHNICAL"), "TEACHING")
        self.assertEqual(
            normalize_employee_faculty_type("NON_TECHNICAL"),
            "NON_TEACHING",
        )

    def _reviewer(self, role_key, username):
        role = models.Role(key=role_key, name=role_key)
        self.db.add(role)
        self.db.flush()
        user = models.User(
            username=username,
            full_name=username,
            email=f"{username}@example.test",
            password_hash="not-used",
            role_id=role.id,
        )
        self.db.add(user)
        self.db.flush()
        return user


if __name__ == "__main__":
    unittest.main()
