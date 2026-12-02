import unittest
from unittest.mock import Mock

from fastapi import HTTPException

from app import models
from app.routers.finance_admin import _validate_fee_structure_batch


class FeeStructureBatchValidationTests(unittest.TestCase):
    def setUp(self):
        self.batch = models.Batch(
            id=5,
            institution_id=2,
            course_id=8,
            label="2026-2027",
            is_active=True,
        )
        self.db = Mock()
        self.db.get.return_value = self.batch

    def test_accepts_active_batch_for_selected_institution_and_course(self):
        result = _validate_fee_structure_batch(self.db, 5, 2, 8)

        self.assertIs(result, self.batch)

    def test_rejects_batch_from_another_course(self):
        with self.assertRaises(HTTPException) as raised:
            _validate_fee_structure_batch(self.db, 5, 2, 9)

        self.assertEqual(raised.exception.status_code, 422)

    def test_rejects_inactive_batch(self):
        self.batch.is_active = False

        with self.assertRaises(HTTPException) as raised:
            _validate_fee_structure_batch(self.db, 5, 2, 8)

        self.assertEqual(raised.exception.status_code, 422)

    def test_requires_a_batch_selection(self):
        with self.assertRaises(HTTPException) as raised:
            _validate_fee_structure_batch(self.db, None, 2, 8)

        self.assertEqual(raised.exception.status_code, 422)
