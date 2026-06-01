"""
适配器测试
"""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.adapter import (
    BaseAdapter, MySQLAdapter, PostgreSQLAdapter, SQLiteAdapter,
    SQLServerAdapter, create_adapter, SettlementRecord, InsuranceReturnRecord
)


class TestSettlementRecord:
    """测试结算记录数据类"""

    def test_settlement_record_creation(self):
        record = SettlementRecord(
            record_id="TEST001",
            patient_id="P001",
            patient_name="测试患者",
            visit_id="V001",
            item_code="001001",
            item_name="测试药品",
            category="药品",
            quantity=5.0,
            unit_price=10.0,
            total_amount=50.0,
            billing_time=datetime.now(),
            operator="测试员",
            department="测试科"
        )
        assert record.record_id == "TEST001"
        assert record.total_amount == 50.0
        assert record.category == "药品"


class TestInsuranceReturnRecord:
    """测试医保返回记录数据类"""

    def test_insurance_record_creation(self):
        record = InsuranceReturnRecord(
            record_id="INS001",
            patient_id="P001",
            patient_name="测试患者",
            visit_id="V001",
            item_code="001001",
            item_name="测试药品",
            category="药品",
            quantity=5.0,
            unit_price=10.0,
            total_amount=50.0,
            settlement_time=datetime.now(),
            insurance_payment=35.0,
            self_payment=15.0
        )
        assert record.record_id == "INS001"
        assert record.insurance_payment == 35.0


class TestSQLiteAdapter:
    """测试SQLite适配器"""

    @pytest.fixture
    def temp_db(self, tmp_path):
        db_path = tmp_path / "test_cache.db"
        yield str(db_path)

    @pytest.fixture
    def adapter(self, temp_db):
        config = {"db_path": temp_db}
        adapter = SQLiteAdapter(config)
        adapter.connect()
        yield adapter
        adapter.disconnect()

    def test_connect(self, adapter):
        assert adapter.connection is not None

    def test_init_db(self, adapter):
        cursor = adapter.connection.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        assert "cached_settlements" in tables
        assert "cached_insurance_returns" in tables
        assert "reconciliation_history" in tables

    def test_cache_settlements(self, adapter):
        records = [
            SettlementRecord(
                record_id="TEST001",
                patient_id="P001",
                patient_name="测试患者",
                visit_id="V001",
                item_code="001001",
                item_name="测试药品",
                category="药品",
                quantity=5.0,
                unit_price=10.0,
                total_amount=50.0,
                billing_time=datetime.now(),
                operator="测试员",
                department="测试科"
            )
        ]
        adapter.cache_settlements(records)

        cursor = adapter.connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM cached_settlements")
        count = cursor.fetchone()[0]
        assert count == 1

    def test_read_settlements(self, adapter):
        records = [
            SettlementRecord(
                record_id="TEST001",
                patient_id="P001",
                patient_name="测试患者",
                visit_id="V001",
                item_code="001001",
                item_name="测试药品",
                category="药品",
                quantity=5.0,
                unit_price=10.0,
                total_amount=50.0,
                billing_time=datetime.now(),
                operator="测试员",
                department="测试科"
            )
        ]
        adapter.cache_settlements(records)

        start = datetime.now() - timedelta(hours=1)
        end = datetime.now() + timedelta(hours=1)
        result = adapter.read_settlements(start, end)

        assert len(result) == 1
        assert result[0].record_id == "TEST001"


class TestCreateAdapter:
    """测试适配器工厂方法"""

    def test_create_sqlite_adapter(self, tmp_path):
        db_path = tmp_path / "test.db"
        config = {"db_path": str(db_path)}
        adapter = create_adapter("sqlite", config)
        assert isinstance(adapter, SQLiteAdapter)

    def test_invalid_adapter_type(self):
        with pytest.raises(ValueError):
            create_adapter("invalid", {})


if __name__ == '__main__':
    pytest.main([__file__, '-v'])