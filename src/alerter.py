"""
告警层 - 本地告警功能
"""
import logging
import smtplib
import json
import socket
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

import yaml

from .engine import ReconciliationResult, ReconciliationDifference


class BaseAlerter(ABC):
    """告警器基类"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.enabled = config.get('enabled', True)
        self.threshold_count = config.get('threshold_count', 0)

    @abstractmethod
    def send(self, result: ReconciliationResult) -> bool:
        """发送告警"""
        pass

    def should_alert(self, result: ReconciliationResult) -> bool:
        """判断是否应该告警"""
        if not self.enabled:
            return False
        if self.threshold_count > 0:
            return result.differences_found >= self.threshold_count
        return result.differences_found > 0


class FileLoggerAlerter(BaseAlerter):
    """文件日志告警器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.file_path = config.get('file_path', 'logs/reconciliation.log')
        self.level = config.get('level', 'INFO')
        self.format_str = config.get('format', '%(asctime)s - %(levelname)s - %(message)s')
        self.max_bytes = config.get('max_bytes', 10 * 1024 * 1024)
        self.backup_count = config.get('backup_count', 5)

    def send(self, result: ReconciliationResult) -> bool:
        """写入日志文件"""
        if not self.should_alert(result):
            return True

        import os
        os.makedirs(os.path.dirname(self.file_path) if os.path.dirname(self.file_path) else 'logs', exist_ok=True)

        logger = logging.getLogger('reconciliation')
        logger.setLevel(getattr(logging, self.level.upper()))

        handler = logging.FileHandler(self.file_path)
        handler.setFormatter(logging.Formatter(self.format_str))
        logger.addHandler(handler)

        if result.differences_found > 0:
            logger.error(self._format_message(result))
        else:
            logger.info(self._format_message(result))

        logger.removeHandler(handler)
        handler.close()

        return True

    def _format_message(self, result: ReconciliationResult) -> str:
        """格式化消息"""
        return (
            f"对账完成 | 运行ID: {result.run_id} | "
            f"HIS记录: {result.total_his_records} | 医保记录: {result.total_insurance_records} | "
            f"匹配: {result.matched_records} | 差异: {result.differences_found} | "
            f"耗时: {result.duration_seconds:.2f}秒"
        )


class StdoutAlerter(BaseAlerter):
    """控制台告警器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.level = config.get('level', 'INFO')
        self.colorize = config.get('colorize', True)

    def send(self, result: ReconciliationResult) -> bool:
        """打印到控制台"""
        if not self.should_alert(result):
            return True

        try:
            from rich.console import Console
            from rich.table import Table
            from rich.panel import Panel

            console = Console()

            if result.differences_found > 0:
                self._print_alert_rich(console, result)
            else:
                self._print_success_rich(console, result)

        except ImportError:
            self._print_plain(result)

        return True

    def _print_alert_rich(self, console, result: ReconciliationResult) -> None:
        """使用Rich打印告警"""
        from rich.table import Table
        from rich.panel import Panel
        from rich.text import Text

        table = Table(title=f"医保对账告警 - 发现 {result.differences_found} 个差异")
        table.add_column("项目", style="cyan")
        table.add_column("值", style="magenta")

        table.add_row("运行ID", result.run_id)
        table.add_row("HIS记录数", str(result.total_his_records))
        table.add_row("医保记录数", str(result.total_insurance_records))
        table.add_row("匹配记录", str(result.matched_records))
        table.add_row("差异数量", str(result.differences_found))
        table.add_row("耗时(秒)", f"{result.duration_seconds:.2f}")

        console.print(Panel(table, title="[red]对账结果摘要[/red]"))

        if result.all_differences:
            diff_table = Table(title="差异明细")
            diff_table.add_column("患者", style="yellow")
            diff_table.add_column("项目名称", style="cyan")
            diff_table.add_column("HIS金额", style="red")
            diff_table.add_column("医保金额", style="red")
            diff_table.add_column("差异类型", style="yellow")

            for diff in result.all_differences[:10]:
                diff_table.add_row(
                    diff.patient_name,
                    diff.item_name,
                    f"{diff.his_total_amount:.2f}",
                    f"{diff.insurance_total_amount:.2f}",
                    diff.violation_type.value
                )

            console.print(diff_table)

    def _print_success_rich(self, console, result: ReconciliationResult) -> None:
        """使用Rich打印成功信息"""
        from rich.panel import Panel

        console.print(Panel(
            f"[green]对账完成，无差异[/green]\n\n"
            f"运行ID: {result.run_id}\n"
            f"HIS记录: {result.total_his_records} | 医保记录: {result.total_insurance_records} | "
            f"匹配: {result.matched_records}",
            title="[green]对账结果[/green]"
        ))

    def _print_plain(self, result: ReconciliationResult) -> None:
        """纯文本打印"""
        print(f"\n{'='*60}")
        print(f"医保对账结果")
        print(f"{'='*60}")
        print(f"运行ID: {result.run_id}")
        print(f"HIS记录数: {result.total_his_records}")
        print(f"医保记录数: {result.total_insurance_records}")
        print(f"匹配记录: {result.matched_records}")
        print(f"差异数量: {result.differences_found}")
        print(f"耗时: {result.duration_seconds:.2f}秒")
        print(f"{'='*60}\n")


class EmailAlerter(BaseAlerter):
    """邮件告警器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.smtp_host = config.get('smtp_host', '')
        self.smtp_port = config.get('smtp_port', 465)
        self.smtp_ssl = config.get('smtp_ssl', True)
        self.smtp_user = config.get('smtp_user', '')
        self.smtp_password = config.get('smtp_password', '')
        self.from_addr = config.get('from_addr', '')
        self.to_addrs = config.get('to_addrs', [])
        self.subject_prefix = config.get('subject_prefix', '[医保对账告警]')

    def send(self, result: ReconciliationResult) -> bool:
        """发送邮件"""
        if not self.should_alert(result):
            return True

        if not self.to_addrs:
            return False

        try:
            msg = MIMEMultipart('alternative')
            msg['From'] = self.from_addr
            msg['To'] = ', '.join(self.to_addrs)
            msg['Subject'] = f"{self.subject_prefix}发现{result.differences_found}个差异"

            text_content = self._create_text_content(result)
            html_content = self._create_html_content(result)

            msg.attach(MIMEText(text_content, 'plain', 'utf-8'))
            msg.attach(MIMEText(html_content, 'html', 'utf-8'))

            if self.smtp_ssl:
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port)
            else:
                server = smtplib.SMTP(self.smtp_host, self.smtp_port)
                server.starttls()

            server.login(self.smtp_user, self.smtp_password)
            server.sendmail(self.from_addr, self.to_addrs, msg.as_string())
            server.quit()

            return True
        except Exception as e:
            print(f"邮件发送失败: {e}")
            return False

    def _create_text_content(self, result: ReconciliationResult) -> str:
        """创建纯文本内容"""
        lines = [
            f"医保对账告警",
            f"{'='*40}",
            f"运行ID: {result.run_id}",
            f"对账时间: {result.run_time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"时间范围: {result.start_date.strftime('%Y-%m-%d')} - {result.end_date.strftime('%Y-%m-%d')}",
            f"",
            f"统计摘要:",
            f"  HIS记录数: {result.total_his_records}",
            f"  医保记录数: {result.total_insurance_records}",
            f"  匹配记录: {result.matched_records}",
            f"  差异数量: {result.differences_found}",
            f"",
        ]

        if result.all_differences:
            lines.append("差异明细:")
            for i, diff in enumerate(result.all_differences[:20], 1):
                lines.append(
                    f"  {i}. 患者:{diff.patient_name} | 项目:{diff.item_name} | "
                    f"HIS金额:{diff.his_total_amount:.2f} | 医保金额:{diff.insurance_total_amount:.2f} | "
                    f"类型:{diff.violation_type.value}"
                )

        return "\n".join(lines)

    def _create_html_content(self, result: ReconciliationResult) -> str:
        """创建HTML内容"""
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ background-color: #d32f2f; color: white; padding: 15px; }}
                .summary {{ background-color: #f5f5f5; padding: 15px; margin: 20px 0; }}
                .summary table {{ border-collapse: collapse; width: 100%; }}
                .summary td {{ padding: 8px; }}
                .summary td:first-child {{ font-weight: bold; width: 150px; }}
                table.differences {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                table.differences th {{ background-color: #1976d2; color: white; padding: 10px; text-align: left; }}
                table.differences td {{ border-bottom: 1px solid #ddd; padding: 8px; }}
                table.differences tr:hover {{ background-color: #f5f5f5; }}
                .amount-diff {{ color: red; font-weight: bold; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h2>医保对账告警 - 发现 {result.differences_found} 个差异</h2>
            </div>
            <div class="summary">
                <h3>统计摘要</h3>
                <table>
                    <tr><td>运行ID</td><td>{result.run_id}</td></tr>
                    <tr><td>对账时间</td><td>{result.run_time.strftime('%Y-%m-%d %H:%M:%S')}</td></tr>
                    <tr><td>时间范围</td><td>{result.start_date.strftime('%Y-%m-%d')} - {result.end_date.strftime('%Y-%m-%d')}</td></tr>
                    <tr><td>HIS记录数</td><td>{result.total_his_records}</td></tr>
                    <tr><td>医保记录数</td><td>{result.total_insurance_records}</td></tr>
                    <tr><td>匹配记录</td><td>{result.matched_records}</td></tr>
                    <tr><td>差异数量</td><td class="amount-diff">{result.differences_found}</td></tr>
                    <tr><td>耗时</td><td>{result.duration_seconds:.2f}秒</td></tr>
                </table>
            </div>
        """

        if result.all_differences:
            html += """
            <h3>差异明细</h3>
            <table class="differences">
                <thead>
                    <tr>
                        <th>#</th>
                        <th>患者</th>
                        <th>项目名称</th>
                        <th>HIS金额</th>
                        <th>医保金额</th>
                        <th>差异金额</th>
                        <th>类型</th>
                        <th>建议</th>
                    </tr>
                </thead>
                <tbody>
            """
            for i, diff in enumerate(result.all_differences[:20], 1):
                html += f"""
                    <tr>
                        <td>{i}</td>
                        <td>{diff.patient_name}</td>
                        <td>{diff.item_name}</td>
                        <td>{diff.his_total_amount:.2f}</td>
                        <td>{diff.insurance_total_amount:.2f}</td>
                        <td class="amount-diff">{diff.amount_diff:.2f}</td>
                        <td>{diff.violation_type.value}</td>
                        <td>{diff.suggestion}</td>
                    </tr>
                """
            html += """
                </tbody>
            </table>
            """

        html += """
        </body>
        </html>
        """
        return html


class WebhookAlerter(BaseAlerter):
    """Webhook告警器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.url = config.get('url', '')
        self.method = config.get('method', 'POST')
        self.headers = config.get('headers', {})
        self.timeout = config.get('timeout', 10)

    def send(self, result: ReconciliationResult) -> bool:
        """发送Webhook请求"""
        if not self.should_alert(result):
            return True

        if not self.url:
            return False

        try:
            payload = self._create_payload(result)

            request = Request(
                self.url,
                data=json.dumps(payload).encode('utf-8'),
                headers=self.headers,
                method=self.method
            )

            response = urlopen(request, timeout=self.timeout)
            return response.status < 400

        except (URLError, HTTPError, Exception) as e:
            print(f"Webhook发送失败: {e}")
            return False

    def _create_payload(self, result: ReconciliationResult) -> Dict[str, Any]:
        """创建Payload"""
        return {
            "event_type": "reconciliation_alert",
            "run_id": result.run_id,
            "run_time": result.run_time.isoformat(),
            "start_date": result.start_date.isoformat(),
            "end_date": result.end_date.isoformat(),
            "summary": {
                "total_his_records": result.total_his_records,
                "total_insurance_records": result.total_insurance_records,
                "matched_records": result.matched_records,
                "differences_found": result.differences_found,
                "duration_seconds": result.duration_seconds
            },
            "differences": [
                {
                    "difference_id": d.difference_id,
                    "patient_name": d.patient_name,
                    "item_name": d.item_name,
                    "his_amount": d.his_total_amount,
                    "insurance_amount": d.insurance_total_amount,
                    "amount_diff": d.amount_diff,
                    "violation_type": d.violation_type.value,
                    "suggestion": d.suggestion
                }
                for d in result.all_differences[:50]
            ]
        }


class SyslogAlerter(BaseAlerter):
    """SYSLOG告警器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.host = config.get('host', '')
        self.port = config.get('port', 514)
        self.protocol = config.get('protocol', 'UDP')
        self.facility = config.get('facility', 'local0')

    def send(self, result: ReconciliationResult) -> bool:
        """发送SYSLOG消息"""
        if not self.should_alert(result):
            return True

        if not self.host:
            return False

        try:
            message = self._format_syslog_message(result)
            sock_type = socket.SOCK_DGRAM if self.protocol.upper() == 'UDP' else socket.SOCK_STREAM
            sock = socket.socket(socket.AF_INET, sock_type)
            sock.settimeout(5)

            sock.connect((self.host, self.port))
            sock.send(message.encode('utf-8'))
            sock.close()

            return True
        except Exception as e:
            print(f"SYSLOG发送失败: {e}")
            return False

    def _format_syslog_message(self, result: ReconciliationResult) -> str:
        """格式化SYSLOG消息"""
        facility_map = {'auth': 4, 'local0': 16, 'local1': 17, 'local2': 18}
        facility = facility_map.get(self.facility.lower(), 16)
        priority = facility * 8 + 3

        timestamp = datetime.now().strftime('%b %d %H:%M:%S')
        hostname = 'reconciliation-engine'
        app_name = 'insurance-reconciler'

        message = (
            f"<{priority}>{timestamp} {hostname} {app_name}[1]: "
            f"RECONCILIATION ALERT | run_id={result.run_id} | "
            f"differences={result.differences_found} | "
            f"his_records={result.total_his_records} | "
            f"insurance_records={result.total_insurance_records}"
        )

        return message


def create_alerter(alerter_type: str, config: Dict[str, Any]) -> BaseAlerter:
    """工厂方法 - 创建告警器实例"""
    alerters = {
        'file_logger': FileLoggerAlerter,
        'stdout': StdoutAlerter,
        'email': EmailAlerter,
        'webhook': WebhookAlerter,
        'syslog': SyslogAlerter
    }

    alerter_class = alerters.get(alerter_type.lower())
    if not alerter_class:
        raise ValueError(f"不支持的告警器类型: {alerter_type}")

    return alerter_class(config)


def load_alerter_config(config_path: str) -> Dict[str, Dict[str, Any]]:
    """加载告警配置"""
    if config_path.endswith('.yaml') or config_path.endswith('.yml'):
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    elif config_path.endswith('.json'):
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        return config
    else:
        raise ValueError(f"不支持的配置文件格式: {config_path}")