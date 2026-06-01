"""
报表生成器 - 支持多种格式的差异报告输出
"""
import csv
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional, TextIO, Union

from jinja2 import Environment, FileSystemLoader, Template

from .engine import ReconciliationResult, ReconciliationDifference


class BaseReporter(ABC):
    """报表生成器基类"""

    @abstractmethod
    def generate(self, result: ReconciliationResult, output: Union[str, TextIO, None] = None) -> str:
        """生成报表"""
        pass


class TextReporter(BaseReporter):
    """纯文本报表"""

    def generate(self, result: ReconciliationResult, output: Union[str, TextIO, None] = None) -> str:
        """生成文本格式报表"""
        lines = self._format_result(result)
        content = '\n'.join(lines)

        if output:
            if isinstance(output, str):
                Path(output).parent.mkdir(parents=True, exist_ok=True)
                with open(output, 'w', encoding='utf-8') as f:
                    f.write(content)
            else:
                output.write(content)

        return content

    def console_print(self, result: ReconciliationResult) -> None:
        """控制台打印"""
        try:
            from rich.console import Console
            from rich.table import Table
            from rich.panel import Panel
            from rich.text import Text

            console = Console()

            stats_table = Table(title="医保对账统计")
            stats_table.add_column("指标", style="cyan", justify="left")
            stats_table.add_column("值", style="magenta", justify="right")

            stats_table.add_row("运行ID", result.run_id)
            stats_table.add_row("时间范围", f"{result.start_date.strftime('%Y-%m-%d')} ~ {result.end_date.strftime('%Y-%m-%d')}")
            stats_table.add_row("HIS记录数", str(result.total_his_records))
            stats_table.add_row("医保记录数", str(result.total_insurance_records))
            stats_table.add_row("匹配记录", str(result.matched_records))
            stats_table.add_row("差异数量", str(result.differences_found))
            stats_table.add_row("耗时", f"{result.duration_seconds:.2f}秒")

            console.print(Panel(stats_table, title="[cyan]对账结果摘要[/cyan]"))

            if result.all_differences:
                diff_table = Table(title=f"差异明细 (共{len(result.all_differences)}条)")
                diff_table.add_column("序号", justify="right", style="cyan")
                diff_table.add_column("患者", style="yellow")
                diff_table.add_column("项目名称", style="cyan")
                diff_table.add_column("HIS金额", justify="right", style="red")
                diff_table.add_column("医保金额", justify="right", style="red")
                diff_table.add_column("差异金额", justify="right", style="red bold")
                diff_table.add_column("类型", style="yellow")
                diff_table.add_column("处理建议", style="green")

                for i, diff in enumerate(result.all_differences, 1):
                    diff_table.add_row(
                        str(i),
                        diff.patient_name,
                        diff.item_name,
                        f"{diff.his_total_amount:.2f}",
                        f"{diff.insurance_total_amount:.2f}",
                        f"{diff.amount_diff:.2f}",
                        diff.violation_type.value,
                        diff.suggestion[:30] + '...' if len(diff.suggestion) > 30 else diff.suggestion
                    )

                console.print(diff_table)

        except ImportError:
            print(self._format_result(result))

    def _format_result(self, result: ReconciliationResult) -> List[str]:
        """格式化结果"""
        lines = [
            "=" * 60,
            "医保对账报告",
            "=" * 60,
            f"运行ID: {result.run_id}",
            f"对账时间: {result.run_time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"时间范围: {result.start_date.strftime('%Y-%m-%d')} - {result.end_date.strftime('%Y-%m-%d')}",
            "",
            "【统计摘要】",
            f"  HIS记录数: {result.total_his_records}",
            f"  医保记录数: {result.total_insurance_records}",
            f"  匹配记录数: {result.matched_records}",
            f"  差异数量: {result.differences_found}",
            f"  耗时: {result.duration_seconds:.2f}秒",
            "",
        ]

        if result.all_differences:
            lines.append("【差异明细】")
            lines.append("-" * 60)
            lines.append(f"{'序号':<4} {'患者':<8} {'项目':<15} {'HIS金额':<10} {'医保金额':<10} {'差异':<10} {'类型':<12}")
            lines.append("-" * 60)

            for i, diff in enumerate(result.all_differences, 1):
                lines.append(
                    f"{i:<4} {diff.patient_name:<8} {diff.item_name:<15} "
                    f"{diff.his_total_amount:<10.2f} {diff.insurance_total_amount:<10.2f} "
                    f"{diff.amount_diff:<10.2f} {diff.violation_type.value:<12}"
                )

            lines.append("-" * 60)
        else:
            lines.append("【无差异】对账完全通过")

        return lines


class CSVReporter(BaseReporter):
    """CSV导出"""

    def generate(self, result: ReconciliationResult, output: Union[str, TextIO, None] = None) -> str:
        """生成CSV格式报表"""
        headers = [
            '差异ID', '患者ID', '患者姓名', '就诊ID',
            '项目编码', '项目名称', '类别',
            'HIS数量', 'HIS单价', 'HIS金额',
            '医保数量', '医保单价', '医保金额',
            '数量差异', '金额差异',
            '违规类型', '差异分类', '原因代码', '原因描述', '处理建议',
            'HIS记录ID', '医保记录ID', '发现时间'
        ]

        rows = []
        for diff in result.all_differences:
            rows.append([
                diff.difference_id,
                diff.patient_id,
                diff.patient_name,
                diff.visit_id,
                diff.item_code,
                diff.item_name,
                diff.category,
                diff.his_quantity,
                diff.his_unit_price,
                diff.his_total_amount,
                diff.insurance_quantity,
                diff.insurance_unit_price,
                diff.insurance_total_amount,
                diff.quantity_diff,
                diff.amount_diff,
                diff.violation_type.value,
                diff.category_type.value,
                diff.reason_code.value,
                diff.reason_description,
                diff.suggestion,
                diff.his_record_id,
                diff.insurance_record_id,
                diff.detected_at.strftime('%Y-%m-%d %H:%M:%S')
            ])

        lines = []
        lines.append(','.join(headers))
        for row in rows:
            lines.append(','.join(str(v) for v in row))

        content = '\n'.join(lines)

        if output:
            if isinstance(output, str):
                Path(output).parent.mkdir(parents=True, exist_ok=True)
                with open(output, 'w', encoding='utf-8-sig', newline='') as f:
                    f.write(content)
            else:
                output.write(content)

        return content


class HTMLReporter(BaseReporter):
    """HTML报告导出"""

    def __init__(self, template_dir: Optional[str] = None, template_file: Optional[str] = None):
        self.template_dir = template_dir
        self.template_file = template_file
        self._env = None

        if template_dir and Path(template_dir).exists():
            self._env = Environment(loader=FileSystemLoader(template_dir))

    def generate(self, result: ReconciliationResult, output: Union[str, TextIO, None] = None) -> str:
        """生成HTML格式报表"""
        html = self._generate_html(result)

        if output:
            if isinstance(output, str):
                Path(output).parent.mkdir(parents=True, exist_ok=True)
                with open(output, 'w', encoding='utf-8') as f:
                    f.write(html)
            else:
                output.write(html)

        return html

    def _generate_html(self, result: ReconciliationResult) -> str:
        """生成HTML内容"""
        if self._env and self.template_file:
            try:
                template = self._env.get_template(self.template_file)
                return template.render(
                    result=result,
                    now=datetime.now()
                )
            except Exception:
                pass

        return self._default_template(result)

    def _default_template(self, result: ReconciliationResult) -> str:
        """默认HTML模板"""
        differences_html = ""
        if result.all_differences:
            for i, diff in enumerate(result.all_differences, 1):
                differences_html += f"""
                <tr>
                    <td>{i}</td>
                    <td>{diff.patient_name}</td>
                    <td>{diff.item_name}</td>
                    <td>{diff.his_total_amount:.2f}</td>
                    <td>{diff.insurance_total_amount:.2f}</td>
                    <td class="diff-amount">{'+' if diff.amount_diff >= 0 else ''}{diff.amount_diff:.2f}</td>
                    <td>{diff.violation_type.value}</td>
                    <td>{diff.suggestion}</td>
                </tr>
                """
        else:
            differences_html = "<tr><td colspan='8' class='no-diff'>对账完全通过，无差异</td></tr>"

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医保对账报告 - {result.run_id}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .header {{
            background: linear-gradient(135deg, #d32f2f 0%, #c62828 100%);
            color: white;
            padding: 20px 30px;
            border-radius: 8px 8px 0 0;
        }}
        .header h1 {{
            margin: 0;
            font-size: 24px;
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            padding: 20px 30px;
            background: #fafafa;
            border-bottom: 1px solid #eee;
        }}
        .summary-item {{
            display: flex;
            flex-direction: column;
        }}
        .summary-label {{
            font-size: 12px;
            color: #666;
            margin-bottom: 4px;
        }}
        .summary-value {{
            font-size: 20px;
            font-weight: bold;
            color: #333;
        }}
        .summary-value.alert {{
            color: #d32f2f;
        }}
        .section {{
            padding: 20px 30px;
        }}
        .section-title {{
            font-size: 18px;
            font-weight: bold;
            color: #333;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 2px solid #d32f2f;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th {{
            background: #1976d2;
            color: white;
            padding: 12px 8px;
            text-align: left;
            font-weight: 500;
        }}
        td {{
            padding: 10px 8px;
            border-bottom: 1px solid #eee;
        }}
        tr:hover {{
            background: #f5f5f5;
        }}
        .diff-amount {{
            color: #d32f2f;
            font-weight: bold;
        }}
        .no-diff {{
            text-align: center;
            color: #4caf50;
            padding: 30px;
        }}
        .footer {{
            padding: 15px 30px;
            background: #f5f5f5;
            border-top: 1px solid #eee;
            text-align: center;
            color: #666;
            font-size: 12px;
            border-radius: 0 0 8px 8px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>医保对账报告 - {result.run_id}</h1>
        </div>

        <div class="summary">
            <div class="summary-item">
                <span class="summary-label">对账时间</span>
                <span class="summary-value">{result.run_time.strftime('%Y-%m-%d %H:%M:%S')}</span>
            </div>
            <div class="summary-item">
                <span class="summary-label">时间范围</span>
                <span class="summary-value">{result.start_date.strftime('%Y-%m-%d')} ~ {result.end_date.strftime('%Y-%m-%d')}</span>
            </div>
            <div class="summary-item">
                <span class="summary-label">HIS记录数</span>
                <span class="summary-value">{result.total_his_records}</span>
            </div>
            <div class="summary-item">
                <span class="summary-label">医保记录数</span>
                <span class="summary-value">{result.total_insurance_records}</span>
            </div>
            <div class="summary-item">
                <span class="summary-label">匹配记录</span>
                <span class="summary-value">{result.matched_records}</span>
            </div>
            <div class="summary-item">
                <span class="summary-label">差异数量</span>
                <span class="summary-value alert">{result.differences_found}</span>
            </div>
            <div class="summary-item">
                <span class="summary-label">耗时</span>
                <span class="summary-value">{result.duration_seconds:.2f}秒</span>
            </div>
        </div>

        <div class="section">
            <h2 class="section-title">差异明细</h2>
            <table>
                <thead>
                    <tr>
                        <th>#</th>
                        <th>患者</th>
                        <th>项目名称</th>
                        <th>HIS金额</th>
                        <th>医保金额</th>
                        <th>差异金额</th>
                        <th>类型</th>
                        <th>处理建议</th>
                    </tr>
                </thead>
                <tbody>
                    {differences_html}
                </tbody>
            </table>
        </div>

        <div class="footer">
            生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 医保对账边缘预检节点
        </div>
    </div>
</body>
</html>"""


class JSONReporter(BaseReporter):
    """JSON导出（便于系统集成）"""

    def generate(self, result: ReconciliationResult, output: Union[str, TextIO, None] = None) -> str:
        """生成JSON格式报表"""
        data = {
            "version": "1.0",
            "run_id": result.run_id,
            "run_time": result.run_time.isoformat(),
            "start_date": result.start_date.isoformat(),
            "end_date": result.end_date.isoformat(),
            "summary": {
                "total_his_records": result.total_his_records,
                "total_insurance_records": result.total_insurance_records,
                "matched_records": result.matched_records,
                "differences_found": result.differences_found,
                "duration_seconds": result.duration_seconds,
                "status": result.status
            },
            "differences": [
                {
                    "difference_id": d.difference_id,
                    "patient_id": d.patient_id,
                    "patient_name": d.patient_name,
                    "visit_id": d.visit_id,
                    "item_code": d.item_code,
                    "item_name": d.item_name,
                    "category": d.category,
                    "his": {
                        "quantity": d.his_quantity,
                        "unit_price": d.his_unit_price,
                        "total_amount": d.his_total_amount
                    },
                    "insurance": {
                        "quantity": d.insurance_quantity,
                        "unit_price": d.insurance_unit_price,
                        "total_amount": d.insurance_total_amount
                    },
                    "diff": {
                        "quantity": d.quantity_diff,
                        "amount": d.amount_diff
                    },
                    "violation_type": d.violation_type.value,
                    "category_type": d.category_type.value,
                    "reason_code": d.reason_code.value,
                    "reason_description": d.reason_description,
                    "suggestion": d.suggestion,
                    "detected_at": d.detected_at.isoformat()
                }
                for d in result.all_differences
            ]
        }

        content = json.dumps(data, ensure_ascii=False, indent=2)

        if output:
            if isinstance(output, str):
                Path(output).parent.mkdir(parents=True, exist_ok=True)
                with open(output, 'w', encoding='utf-8') as f:
                    f.write(content)
            else:
                output.write(content)

        return content


def create_reporter(reporter_type: str) -> BaseReporter:
    """工厂方法 - 创建报表生成器"""
    reporters = {
        'text': TextReporter,
        'csv': CSVReporter,
        'html': HTMLReporter,
        'json': JSONReporter
    }

    reporter_class = reporters.get(reporter_type.lower())
    if not reporter_class:
        raise ValueError(f"不支持的报表类型: {reporter_type}，支持的类型: {list(reporters.keys())}")

    return reporter_class()