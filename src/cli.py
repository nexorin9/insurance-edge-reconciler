"""
CLI入口 - 命令行接口
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import click

from .adapter import create_adapter
from .alerter import create_alerter, load_alerter_config
from .config_loader import ConfigLoader
from .engine import ReconciliationEngine
from .reporter import create_reporter
from .rules import create_rule_loader


@click.group()
@click.version_option(version='1.0.0')
def cli():
    """医保对账边缘预检节点

    在HIS前置机部署轻量级对账引擎，无需外网即可对当天结算做本地预对账，
    发现差异立即告警，将事后被动对账变事前主动预检。
    """
    pass


@cli.command('reconcile')
@click.option('--db-type', type=click.Choice(['mysql', 'postgresql', 'sqlserver', 'sqlite']),
              default='sqlite', help='数据库类型')
@click.option('--rules', type=click.Path(exists=True),
              default='config/rules_sample.json', help='规则配置文件路径')
@click.option('--output', type=click.Path(), default=None, help='输出文件路径')
@click.option('--format', 'output_format', type=click.Choice(['text', 'csv', 'html', 'json']),
              default='text', help='输出格式')
@click.option('--alert', multiple=True, help='启用告警通道 (file_logger/email/webhook/syslog)')
@click.option('--verbose', is_flag=True, help='详细输出')
@click.option('--dry-run', is_flag=True, help='仅模拟运行，不发送告警')
@click.option('--start-date', type=str, default=None, help='对账开始日期 (YYYY-MM-DD)')
@click.option('--end-date', type=str, default=None, help='对账结束日期 (YYYY-MM-DD)')
def reconcile(db_type, rules, output, output_format, alert, verbose, dry_run, start_date, end_date):
    """执行医保对账"""
    try:
        config_loader = ConfigLoader()

        if db_type == 'sqlite':
            db_config = {'db_path': 'data/reconciler_cache.db'}
        else:
            db_config = config_loader.get_database_config(db_type)
            db_config = config_loader.resolve_env_vars(db_config)

        adapter = create_adapter(db_type, db_config)

        if Path(rules).exists():
            rule_loader = create_rule_loader(rules)
        else:
            click.echo(f"规则文件不存在: {rules}", err=True)
            sys.exit(1)

        engine = ReconciliationEngine(adapter)

        try:
            rule_set = engine.load_rules(rule_loader)
            if verbose:
                click.echo(f"已加载 {len(rule_set.rules)} 条规则")
        except Exception as e:
            if verbose:
                click.echo(f"规则加载失败（继续使用内置逻辑）: {e}")

        end_dt = datetime.now()
        if end_date:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        start_dt = datetime.combine(end_dt.date(), datetime.min.time())
        if start_date:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')

        if verbose:
            click.echo(f"对账时间范围: {start_dt.strftime('%Y-%m-%d %H:%M:%S')} - {end_dt.strftime('%Y-%m-%d %H:%M:%S')}")

        result = engine.run_reconciliation(start_dt, end_dt)

        if output_format == 'text':
            reporter = create_reporter('text')
            if output:
                reporter.generate(result, output)
                click.echo(f"报告已保存到: {output}")
            else:
                reporter.console_print(result)
        else:
            reporter = create_reporter(output_format)
            output_path = output or f"reconciliation_report.{output_format}"
            content = reporter.generate(result, output_path)
            click.echo(f"报告已保存到: {output_path}")

        if not dry_run and alert:
            alerter_configs = load_alerter_config('config/alerter_config.yaml')
            for alert_type in alert:
                if alert_type in alerter_configs:
                    alerter = create_alerter(alert_type, alerter_configs[alert_type])
                    alerter.send(result)

        if result.differences_found > 0:
            sys.exit(1)
        else:
            sys.exit(0)

    except Exception as e:
        click.echo(f"对账失败: {e}", err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


@cli.command('history')
@click.option('--start-date', type=str, default=None, help='开始日期 (YYYY-MM-DD)')
@click.option('--end-date', type=str, default=None, help='结束日期 (YYYY-MM-DD)')
@click.option('--diff-type', type=str, default=None, help='差异类型过滤')
@click.option('--limit', type=int, default=100, help='返回记录数限制')
def history(start_date, end_date, diff_type, limit):
    """查询历史对账差异"""
    try:
        from engine import ReconciliationEngine
        from adapter import create_adapter

        end_dt = datetime.now()
        if end_date:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        start_dt = datetime.combine(end_dt.date(), datetime.min.time())
        if start_date:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')

        adapter = create_adapter('sqlite', {'db_path': 'data/reconciler_cache.db'})
        engine = ReconciliationEngine(adapter)

        differences = engine.query_history(start_dt, end_dt, diff_type)

        click.echo(f"查询到 {len(differences)} 条差异记录")
        for diff in differences[:limit]:
            click.echo(
                f"{diff.detected_at.strftime('%Y-%m-%d %H:%M:%S')} | "
                f"{diff.patient_name} | {diff.item_name} | "
                f"{diff.violation_type.value} | {diff.amount_diff:.2f}"
            )

    except Exception as e:
        click.echo(f"查询失败: {e}", err=True)
        sys.exit(1)


@cli.command('config')
@click.option('--show-db', is_flag=True, help='显示数据库配置')
@click.option('--show-alert', is_flag=True, help='显示告警配置')
@click.option('--show-rules', is_flag=True, help='显示规则配置')
def config(show_db, show_alert, show_rules):
    """显示当前配置"""
    config_loader = ConfigLoader()

    if show_db or not (show_alert or show_rules):
        db_config = config_loader.load_db_config()
        click.echo("【数据库配置】")
        import json
        click.echo(json.dumps(db_config, ensure_ascii=False, indent=2))

    if show_alert:
        alerter_config = config_loader.load_alerter_config()
        click.echo("\n【告警配置】")
        import json
        click.echo(json.dumps(alerter_config, ensure_ascii=False, indent=2))

    if show_rules:
        rules_config = config_loader.load_rules_config()
        click.echo("\n【规则配置】")
        import json
        click.echo(json.dumps(rules_config, ensure_ascii=False, indent=2))


@cli.command('version')
def version():
    """显示版本信息"""
    from src import __version__
    click.echo(f"insurance-edge-reconciler {__version__}")
    click.echo("医保对账边缘预检节点 v1.0.0")


def main():
    """主入口"""
    cli()


if __name__ == '__main__':
    main()