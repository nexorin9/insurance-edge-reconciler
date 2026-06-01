"""
CLI模块测试
"""
from click.testing import CliRunner

import pytest


class TestCLI:
    """测试CLI命令"""

    @pytest.fixture
    def runner(self):
        return CliRunner()

    def test_version_command(self, runner):
        from src.cli import version
        result = runner.invoke(version)
        assert result.exit_code == 0
        assert "version" in result.output.lower() or "1.0.0" in result.output

    def test_config_command(self, runner):
        from src.cli import config
        result = runner.invoke(config)
        assert result.exit_code == 0

    def test_reconcile_command_help(self, runner):
        from src.cli import reconcile
        result = runner.invoke(reconcile, ['--help'])
        assert result.exit_code == 0
        assert '--db-type' in result.output

    def test_reconcile_dry_run(self, runner):
        from src.cli import reconcile
        result = runner.invoke(reconcile, ['--dry-run', '--db-type', 'sqlite'])
        assert result.exit_code in [0, 1]


if __name__ == '__main__':
    pytest.main([__file__, '-v'])