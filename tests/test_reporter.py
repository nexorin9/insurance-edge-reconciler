"""
报表模块测试
"""
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.reporter import (
    TextReporter, CSVReporter, HTMLReporter, JSONReporter, create_reporter
)
from src.engine import ReconciliationResult, ReconciliationDifference, ViolationType


class TestTextReporter:
    """测试文本报表"""

    @pytest.fixture
    def reporter(self):
        return TextReporter()

    @pytest.fixture
    def sample_result(self):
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
            reason_description="数量差异",
            suggestion="请核对计费数量"
        )

        return ReconciliationResult(
            run_id="TEST001",
            run_time=datetime.now(),
            start_date=datetime.now() - timedelta(hours=1),
            end_date=datetime.now(),
            total_his_records=100,
            total_insurance_records=100,
            matched_records=99,
            differences_found=1,
            all_differences=[diff],
            status="completed"
        )

    def test_generate(self, reporter, sample_result, tmp_path):
        output_file = tmp_path / "report.txt"
        content = reporter.generate(sample_result, str(output_file))

        assert "TEST001" in content
        assert "对账报告" in content

    def test_console_print(self, reporter, sample_result):
        reporter.console_print(sample_result)


class TestCSVReporter:
    """测试CSV报表"""

    @pytest.fixture
    def reporter(self):
        return CSVReporter()

    @pytest.fixture
    def sample_result(self):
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
            reason_description="数量差异",
            suggestion="请核对计费数量",
            his_record_id="HIS001",
            insurance_record_id="INS001",
            detected_at=datetime.now()
        )

        return ReconciliationResult(
            run_id="TEST001",
            run_time=datetime.now(),
            start_date=datetime.now() - timedelta(hours=1),
            end_date=datetime.now(),
            total_his_records=100,
            total_insurance_records=100,
            matched_records=99,
            differences_found=1,
            all_differences=[diff],
            status="completed"
        )

    def test_generate(self, reporter, sample_result, tmp_path):
        output_file = tmp_path / "report.csv"
        content = reporter.generate(sample_result, str(output_file))

        assert "差异ID" in content
        assert "DIFF001" in content
        assert output_file.exists()


class TestHTMLReporter:
    """测试HTML报表"""

    @pytest.fixture
    def reporter(self):
        return HTMLReporter()

    @pytest.fixture
    def sample_result(self):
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
            reason_description="数量差异",
            suggestion="请核对计费数量",
            his_record_id="HIS001",
            insurance_record_id="INS001",
            detected_at=datetime.now()
        )

        return ReconciliationResult(
            run_id="TEST001",
            run_time=datetime.now(),
            start_date=datetime.now() - timedelta(hours=1),
            end_date=datetime.now(),
            total_his_records=100,
            total_insurance_records=100,
            matched_records=99,
            differences_found=1,
            all_differences=[diff],
            status="completed"
        )

    def test_generate(self, reporter, sample_result, tmp_path):
        output_file = tmp_path / "report.html"
        content = reporter.generate(sample_result, str(output_file))

        assert "<html" in content.lower()
        assert "TEST001" in content
        assert output_file.exists()


class TestJSONReporter:
    """测试JSON报表"""

    @pytest.fixture
    def reporter(self):
        return JSONReporter()

    @pytest.fixture
    def sample_result(self):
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
            reason_description="数量差异",
            suggestion="请核对计费数量",
            his_record_id="HIS001",
            insurance_record_id="INS001",
            detected_at=datetime.now()
        )

        return ReconciliationResult(
            run_id="TEST001",
            run_time=datetime.now(),
            start_date=datetime.now() - timedelta(hours=1),
            end_date=datetime.now(),
            total_his_records=100,
            total_insurance_records=100,
            matched_records=99,
            differences_found=1,
            all_differences=[diff],
            status="completed"
        )

    def test_generate(self, reporter, sample_result, tmp_path):
        output_file = tmp_path / "report.json"
        content = reporter.generate(sample_result, str(output_file))

        import json
        data = json.loads(content)
        assert data["run_id"] == "TEST001"
        assert len(data["differences"]) == 1


class TestCreateReporter:
    """测试报表生成器工厂方法"""

    def test_create_text_reporter(self):
        reporter = create_reporter("text")
        assert isinstance(reporter, TextReporter)

    def test_create_csv_reporter(self):
        reporter = create_reporter("csv")
        assert isinstance(reporter, CSVReporter)

    def test_create_html_reporter(self):
        reporter = create_reporter("html")
        assert isinstance(reporter, HTMLReporter)

    def test_create_json_reporter(self):
        reporter = create_reporter("json")
        assert isinstance(reporter, JSONReporter)

    def test_invalid_type(self):
        with pytest.raises(ValueError):
            create_reporter("invalid")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])