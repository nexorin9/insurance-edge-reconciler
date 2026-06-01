"""
告警模块测试
"""
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from src.alerter import (
    BaseAlerter, FileLoggerAlerter, StdoutAlerter, WebhookAlerter,
    create_alerter, load_alerter_config
)
from src.engine import ReconciliationResult, ReconciliationDifference, ViolationType


class TestFileLoggerAlerter:
    """测试文件日志告警器"""

    @pytest.fixture
    def config(self, tmp_path):
        return {
            "enabled": True,
            "file_path": str(tmp_path / "test.log"),
            "level": "INFO"
        }

    @pytest.fixture
    def alerter(self, config):
        return FileLoggerAlerter(config)

    @pytest.fixture
    def sample_result(self):
        return ReconciliationResult(
            run_id="TEST001",
            run_time=datetime.now(),
            start_date=datetime.now() - timedelta(hours=1),
            end_date=datetime.now(),
            total_his_records=100,
            total_insurance_records=100,
            matched_records=90,
            differences_found=10,
            status="completed"
        )

    def test_should_alert_above_threshold(self, alerter, sample_result):
        alerter.threshold_count = 5
        sample_result.differences_found = 10
        assert alerter.should_alert(sample_result) is True

    def test_should_not_alert_below_threshold(self, alerter, sample_result):
        alerter.threshold_count = 15
        sample_result.differences_found = 10
        assert alerter.should_alert(sample_result) is False

    def test_send(self, alerter, sample_result, tmp_path):
        result = alerter.send(sample_result)
        assert result is True
        log_file = tmp_path / "test.log"
        assert log_file.exists()


class TestStdoutAlerter:
    """测试控制台告警器"""

    @pytest.fixture
    def config(self):
        return {
            "enabled": True,
            "level": "INFO",
            "colorize": True
        }

    @pytest.fixture
    def alerter(self, config):
        return StdoutAlerter(config)

    def test_send_no_differences(self, alerter):
        result = ReconciliationResult(
            run_id="TEST001",
            run_time=datetime.now(),
            start_date=datetime.now() - timedelta(hours=1),
            end_date=datetime.now(),
            total_his_records=100,
            total_insurance_records=100,
            matched_records=100,
            differences_found=0,
            status="completed"
        )
        assert alerter.send(result) is True


class TestWebhookAlerter:
    """测试Webhook告警器"""

    @pytest.fixture
    def config(self):
        return {
            "enabled": True,
            "url": "http://example.com/webhook",
            "method": "POST",
            "headers": {"Content-Type": "application/json"},
            "timeout": 5
        }

    @pytest.fixture
    def alerter(self, config):
        return WebhookAlerter(config)

    @pytest.fixture
    def sample_result(self):
        return ReconciliationResult(
            run_id="TEST001",
            run_time=datetime.now(),
            start_date=datetime.now() - timedelta(hours=1),
            end_date=datetime.now(),
            total_his_records=100,
            total_insurance_records=100,
            matched_records=90,
            differences_found=10,
            status="completed"
        )

    @patch('src.alerter.urlopen')
    def test_send_success(self, mock_urlopen, alerter, sample_result):
        mock_response = MagicMock()
        mock_response.status = 200
        mock_urlopen.return_value = mock_response

        result = alerter.send(sample_result)
        assert result is True

    @patch('src.alerter.urlopen')
    def test_send_failure(self, mock_urlopen, alerter, sample_result):
        mock_urlopen.side_effect = Exception("Network error")

        result = alerter.send(sample_result)
        assert result is False


class TestCreateAlerter:
    """测试告警器工厂方法"""

    def test_create_file_logger(self, tmp_path):
        config = {
            "enabled": True,
            "file_path": str(tmp_path / "test.log")
        }
        alerter = create_alerter("file_logger", config)
        assert isinstance(alerter, FileLoggerAlerter)

    def test_create_stdout(self):
        config = {"enabled": True}
        alerter = create_alerter("stdout", config)
        assert isinstance(alerter, StdoutAlerter)

    def test_invalid_type(self):
        with pytest.raises(ValueError):
            create_alerter("invalid", {})


if __name__ == '__main__':
    pytest.main([__file__, '-v'])