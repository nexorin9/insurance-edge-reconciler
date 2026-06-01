"""
引擎模块测试
"""
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from src.engine import (
    ReconciliationEngine, ReconciliationResult, ReconciliationDifference,
    DifferenceCategory, ReasonCode, ViolationType
)
from src.adapter import SettlementRecord, InsuranceReturnRecord
from src.rules import MedicalInsuranceRule, RuleSet, RuleCategory


class TestReconciliationEngine:
    """测试对账引擎"""

    @pytest.fixture
    def mock_adapter(self):
        adapter = MagicMock()
        return adapter

    @pytest.fixture
    def engine(self, mock_adapter):
        return ReconciliationEngine(mock_adapter)

    @pytest.fixture
    def sample_his_records(self):
        return [
            SettlementRecord(
                record_id="HIS001",
                patient_id="P001",
                patient_name="张三",
                visit_id="V001",
                item_code="001001",
                item_name="阿莫西林胶囊",
                category="药品",
                quantity=10,
                unit_price=5.50,
                total_amount=55.00,
                billing_time=datetime.now(),
                operator="护士A",
                department="内科"
            ),
            SettlementRecord(
                record_id="HIS002",
                patient_id="P002",
                patient_name="李四",
                visit_id="V002",
                item_code="002001",
                item_name="腹部B超检查",
                category="诊疗",
                quantity=1,
                unit_price=120.00,
                total_amount=120.00,
                billing_time=datetime.now(),
                operator="医生B",
                department="超声科"
            )
        ]

    @pytest.fixture
    def sample_insurance_records(self):
        return [
            InsuranceReturnRecord(
                record_id="HIS001",  # Use same ID as HIS record for proper matching
                patient_id="P001",
                patient_name="张三",
                visit_id="V001",
                item_code="001001",
                item_name="阿莫西林胶囊",
                category="药品",
                quantity=10,
                unit_price=5.50,
                total_amount=55.00,
                settlement_time=datetime.now(),
                insurance_payment=38.50,
                self_payment=16.50
            ),
            InsuranceReturnRecord(
                record_id="HIS002",  # Use same ID as HIS record for proper matching
                patient_id="P002",
                patient_name="李四",
                visit_id="V002",
                item_code="002001",
                item_name="腹部B超检查",
                category="诊疗",
                quantity=1,
                unit_price=120.00,
                total_amount=115.00,
                settlement_time=datetime.now(),
                insurance_payment=80.50,
                self_payment=34.50
            )
        ]

    def test_run_reconciliation_matched(self, engine, mock_adapter,
                                       sample_his_records, sample_insurance_records):
        mock_adapter.read_settlements.return_value = [sample_his_records[0]]
        mock_adapter.read_insurance_returns.return_value = [sample_insurance_records[0]]

        start = datetime.now() - timedelta(hours=1)
        end = datetime.now() + timedelta(hours=1)
        result = engine.run_reconciliation(start, end)

        assert result.matched_records == 1
        assert result.differences_found == 0
        assert result.status == "completed"

    def test_run_reconciliation_his_only(self, engine, mock_adapter, sample_his_records):
        mock_adapter.read_settlements.return_value = sample_his_records
        mock_adapter.read_insurance_returns.return_value = []

        start = datetime.now() - timedelta(hours=1)
        end = datetime.now() + timedelta(hours=1)
        result = engine.run_reconciliation(start, end)

        assert result.differences_found == len(sample_his_records)
        assert len(result.his_only_records) == len(sample_his_records)

    def test_run_reconciliation_insurance_only(self, engine, mock_adapter,
                                              sample_insurance_records):
        mock_adapter.read_settlements.return_value = []
        mock_adapter.read_insurance_returns.return_value = sample_insurance_records

        start = datetime.now() - timedelta(hours=1)
        end = datetime.now() + timedelta(hours=1)
        result = engine.run_reconciliation(start, end)

        assert result.differences_found == len(sample_insurance_records)
        assert len(result.insurance_only_records) == len(sample_insurance_records)

    def test_run_reconciliation_quantity_mismatch(self, engine, mock_adapter,
                                                  sample_his_records, sample_insurance_records):
        sample_insurance_records[1] = InsuranceReturnRecord(
            record_id="HIS002",  # Must match HIS record ID
            patient_id="P002",
            patient_name="李四",
            visit_id="V002",
            item_code="002001",
            item_name="腹部B超检查",
            category="诊疗",
            quantity=2,
            unit_price=120.00,
            total_amount=240.00,
            settlement_time=datetime.now(),
            insurance_payment=168.00,
            self_payment=72.00
        )

        mock_adapter.read_settlements.return_value = sample_his_records
        mock_adapter.read_insurance_returns.return_value = sample_insurance_records

        start = datetime.now() - timedelta(hours=1)
        end = datetime.now() + timedelta(hours=1)
        result = engine.run_reconciliation(start, end)

        assert len(result.quantity_mismatches) > 0

    def test_run_reconciliation_amount_mismatch(self, engine, mock_adapter,
                                               sample_his_records, sample_insurance_records):
        mock_adapter.read_settlements.return_value = sample_his_records
        mock_adapter.read_insurance_returns.return_value = sample_insurance_records

        start = datetime.now() - timedelta(hours=1)
        end = datetime.now() + timedelta(hours=1)
        result = engine.run_reconciliation(start, end)

        assert len(result.amount_mismatches) > 0


class TestReconciliationDifference:
    """测试差异记录"""

    def test_difference_creation(self):
        diff = ReconciliationDifference(
            difference_id="DIFF001",
            visit_id="V001",
            patient_id="P001",
            patient_name="张三",
            item_code="001001",
            item_name="测试药品",
            category="药品",
            his_quantity=10,
            his_unit_price=5.50,
            his_total_amount=55.00,
            insurance_quantity=9,
            insurance_unit_price=5.50,
            insurance_total_amount=49.50,
            quantity_diff=1,
            amount_diff=5.50,
            violation_type=ViolationType.QUANTITY_MISMATCH,
            category_type=DifferenceCategory.HIS_ISSUE,
            reason_code=ReasonCode.R004,
            reason_description="数量差异",
            suggestion="请核对计费数量"
        )
        assert diff.difference_id == "DIFF001"
        assert diff.quantity_diff == 1
        assert diff.amount_diff == 5.50


if __name__ == '__main__':
    pytest.main([__file__, '-v'])