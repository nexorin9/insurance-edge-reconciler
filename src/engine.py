"""
对账引擎核心 - 执行医保对账逻辑
"""
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from .adapter import BaseAdapter, SettlementRecord, InsuranceReturnRecord, create_adapter
from .rules import MedicalInsuranceRule, RuleSet, ViolationType
from .rules_matcher import RuleMatcher


class DifferenceCategory(Enum):
    """差异分类"""
    HIS_ISSUE = "HIS端问题"           # HIS数据错误
    INSURANCE_ISSUE = "医保端问题"      # 医保返回数据错误
    TRANSMISSION_ISSUE = "数据传输问题" # 接口/传输问题
    POLICY_ISSUE = "政策调整问题"      # 医保政策调整
    UNKNOWN = "未知原因"


class ReasonCode(Enum):
    """差异原因代码"""
    R001 = "唯一标识差异 - 记录ID不匹配"
    R002 = "项目缺失 - HIS有但医保无"
    R003 = "项目多余 - 医保有但HIS无"
    R004 = "数量差异"
    R005 = "金额差异"
    R006 = "限用条件违反"
    R007 = "项目内涵不匹配"
    R008 = "未授权项目"
    R009 = "数据传输延迟"
    R010 = "政策调整未同步"
    R099 = "未知原因"


@dataclass
class ReconciliationDifference:
    """对账差异记录"""
    difference_id: str
    visit_id: str
    patient_id: str
    patient_name: str
    item_code: str
    item_name: str
    category: str

    his_quantity: float
    his_unit_price: float
    his_total_amount: float

    insurance_quantity: float = 0
    insurance_unit_price: float = 0
    insurance_total_amount: float = 0

    quantity_diff: float = 0
    amount_diff: float = 0

    violation_type: ViolationType = ViolationType.AMOUNT_MISMATCH
    category_type: DifferenceCategory = DifferenceCategory.UNKNOWN
    reason_code: ReasonCode = ReasonCode.R099
    reason_description: str = ""
    suggestion: str = ""
    his_record_id: str = ""
    insurance_record_id: str = ""
    detected_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ReconciliationResult:
    """对账结果"""
    run_id: str
    run_time: datetime
    start_date: datetime
    end_date: datetime

    total_his_records: int = 0
    total_insurance_records: int = 0

    matched_records: int = 0
    differences_found: int = 0

    his_only_records: List[SettlementRecord] = field(default_factory=list)
    insurance_only_records: List[InsuranceReturnRecord] = field(default_factory=list)
    quantity_mismatches: List[ReconciliationDifference] = field(default_factory=list)
    amount_mismatches: List[ReconciliationDifference] = field(default_factory=list)
    limit_violations: List[ReconciliationDifference] = field(default_factory=list)
    meaning_mismatches: List[ReconciliationDifference] = field(default_factory=list)

    all_differences: List[ReconciliationDifference] = field(default_factory=list)

    duration_seconds: float = 0
    status: str = "pending"


class ReconciliationEngine:
    """对账引擎"""

    def __init__(self, adapter: BaseAdapter, rule_set: Optional[RuleSet] = None):
        self.adapter = adapter
        self.rule_set = rule_set
        self.matcher = RuleMatcher(rule_set) if rule_set else None
        self._result: Optional[ReconciliationResult] = None

    def load_data(self, start_date: datetime, end_date: datetime) -> Tuple[List[SettlementRecord], List[InsuranceReturnRecord]]:
        """加载数据"""
        his_records = self.adapter.read_settlements(start_date, end_date)
        insurance_records = self.adapter.read_insurance_returns(start_date, end_date)
        return his_records, insurance_records

    def load_rules(self, rule_loader) -> RuleSet:
        """加载规则"""
        self.rule_set = rule_loader.load()
        self.matcher = RuleMatcher(self.rule_set)
        return self.rule_set

    def run_reconciliation(self, start_date: datetime, end_date: datetime) -> ReconciliationResult:
        """执行对账"""
        start_time = datetime.now()
        run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"

        his_records, insurance_records = self.load_data(start_date, end_date)

        result = ReconciliationResult(
            run_id=run_id,
            run_time=start_time,
            start_date=start_date,
            end_date=end_date,
            total_his_records=len(his_records),
            total_insurance_records=len(insurance_records)
        )

        his_dict = {r.record_id: r for r in his_records}
        insurance_dict = {r.record_id: r for r in insurance_records}

        all_keys = set(his_dict.keys()) | set(insurance_dict.keys())

        for key in all_keys:
            his_record = his_dict.get(key)
            insurance_record = insurance_dict.get(key)

            if his_record and not insurance_record:
                diff = self._create_difference_from_his(his_record, ReasonCode.R002, "HIS有但医保无此记录")
                diff.category_type = DifferenceCategory.INSURANCE_ISSUE
                result.his_only_records.append(his_record)
                result.all_differences.append(diff)
                result.differences_found += 1

            elif not his_record and insurance_record:
                diff = self._create_difference_from_insurance(insurance_record, ReasonCode.R003, "医保有但HIS无此记录")
                diff.category_type = DifferenceCategory.HIS_ISSUE
                result.insurance_only_records.append(insurance_record)
                result.all_differences.append(diff)
                result.differences_found += 1

            elif his_record and insurance_record:
                diffs = self._detect_differences(his_record, insurance_record)
                if diffs:
                    result.all_differences.extend(diffs)
                    result.differences_found += len(diffs)

                    for diff in diffs:
                        if diff.violation_type == ViolationType.QUANTITY_MISMATCH:
                            result.quantity_mismatches.append(diff)
                        elif diff.violation_type == ViolationType.AMOUNT_MISMATCH:
                            result.amount_mismatches.append(diff)
                        elif diff.violation_type == ViolationType.LIMIT_VIOLATION:
                            result.limit_violations.append(diff)
                        elif diff.violation_type == ViolationType.MEANING_MISMATCH:
                            result.meaning_mismatches.append(diff)
                else:
                    result.matched_records += 1

        result.duration_seconds = (datetime.now() - start_time).total_seconds()
        result.status = "completed"

        self._result = result
        return result

    def _create_difference_from_his(self, record: SettlementRecord,
                                    reason_code: ReasonCode,
                                    reason: str) -> ReconciliationDifference:
        """从HIS记录创建差异"""
        diff = ReconciliationDifference(
            difference_id=f"DIFF-{uuid.uuid4().hex[:8].upper()}",
            visit_id=record.visit_id,
            patient_id=record.patient_id,
            patient_name=record.patient_name,
            item_code=record.item_code,
            item_name=record.item_name,
            category=record.category,
            his_quantity=record.quantity,
            his_unit_price=record.unit_price,
            his_total_amount=record.total_amount,
            insurance_quantity=0,
            insurance_unit_price=0,
            insurance_total_amount=0,
            quantity_diff=record.quantity,
            amount_diff=record.total_amount,
            violation_type=ViolationType.MISSING_ITEM,
            category_type=DifferenceCategory.UNKNOWN,
            reason_code=reason_code,
            reason_description=reason,
            suggestion=self._generate_suggestion(ViolationType.MISSING_ITEM, reason),
            his_record_id=record.record_id,
            insurance_record_id=""
        )
        return diff

    def _create_difference_from_insurance(self, record: InsuranceReturnRecord,
                                         reason_code: ReasonCode,
                                         reason: str) -> ReconciliationDifference:
        """从医保记录创建差异"""
        diff = ReconciliationDifference(
            difference_id=f"DIFF-{uuid.uuid4().hex[:8].upper()}",
            visit_id=record.visit_id,
            patient_id=record.patient_id,
            patient_name=record.patient_name,
            item_code=record.item_code,
            item_name=record.item_name,
            category=record.category,
            his_quantity=0,
            his_unit_price=0,
            his_total_amount=0,
            insurance_quantity=record.quantity,
            insurance_unit_price=record.unit_price,
            insurance_total_amount=record.total_amount,
            quantity_diff=-record.quantity,
            amount_diff=-record.total_amount,
            violation_type=ViolationType.MISSING_ITEM,
            category_type=DifferenceCategory.UNKNOWN,
            reason_code=reason_code,
            reason_description=reason,
            suggestion=self._generate_suggestion(ViolationType.MISSING_ITEM, reason),
            his_record_id="",
            insurance_record_id=record.record_id
        )
        return diff

    def _detect_differences(self, his_record: SettlementRecord,
                          insurance_record: InsuranceReturnRecord) -> List[ReconciliationDifference]:
        """检测差异"""
        diffs = []

        quantity_diff = his_record.quantity - insurance_record.quantity
        amount_diff = his_record.total_amount - insurance_record.total_amount

        if abs(quantity_diff) > 0.001:
            diff = ReconciliationDifference(
                difference_id=f"DIFF-{uuid.uuid4().hex[:8].upper()}",
                visit_id=his_record.visit_id,
                patient_id=his_record.patient_id,
                patient_name=his_record.patient_name,
                item_code=his_record.item_code,
                item_name=his_record.item_name,
                category=his_record.category,
                his_quantity=his_record.quantity,
                his_unit_price=his_record.unit_price,
                his_total_amount=his_record.total_amount,
                insurance_quantity=insurance_record.quantity,
                insurance_unit_price=insurance_record.unit_price,
                insurance_total_amount=insurance_record.total_amount,
                quantity_diff=quantity_diff,
                amount_diff=amount_diff,
                violation_type=ViolationType.QUANTITY_MISMATCH,
                category_type=DifferenceCategory.UNKNOWN,
                reason_code=ReasonCode.R004,
                reason_description=f"数量差异: HIS={his_record.quantity}, 医保={insurance_record.quantity}",
                suggestion="请核对计费数量与医保返回数量是否一致",
                his_record_id=his_record.record_id,
                insurance_record_id=insurance_record.record_id
            )
            diffs.append(diff)

        if abs(amount_diff) > 0.01:
            diff = ReconciliationDifference(
                difference_id=f"DIFF-{uuid.uuid4().hex[:8].upper()}",
                visit_id=his_record.visit_id,
                patient_id=his_record.patient_id,
                patient_name=his_record.patient_name,
                item_code=his_record.item_code,
                item_name=his_record.item_name,
                category=his_record.category,
                his_quantity=his_record.quantity,
                his_unit_price=his_record.unit_price,
                his_total_amount=his_record.total_amount,
                insurance_quantity=insurance_record.quantity,
                insurance_unit_price=insurance_record.unit_price,
                insurance_total_amount=insurance_record.total_amount,
                quantity_diff=quantity_diff,
                amount_diff=amount_diff,
                violation_type=ViolationType.AMOUNT_MISMATCH,
                category_type=DifferenceCategory.UNKNOWN,
                reason_code=ReasonCode.R005,
                reason_description=f"金额差异: HIS={his_record.total_amount}, 医保={insurance_record.total_amount}",
                suggestion="请核对收费金额与医保返回金额是否一致",
                his_record_id=his_record.record_id,
                insurance_record_id=insurance_record.record_id
            )
            diffs.append(diff)

        if self.matcher:
            violations = self.matcher.check_all_limits(
                his_record.item_code,
                his_record.item_name,
                his_record.quantity,
                his_record.total_amount
            )

            for violation_type, description in violations:
                diff = ReconciliationDifference(
                    difference_id=f"DIFF-{uuid.uuid4().hex[:8].upper()}",
                    visit_id=his_record.visit_id,
                    patient_id=his_record.patient_id,
                    patient_name=his_record.patient_name,
                    item_code=his_record.item_code,
                    item_name=his_record.item_name,
                    category=his_record.category,
                    his_quantity=his_record.quantity,
                    his_unit_price=his_record.unit_price,
                    his_total_amount=his_record.total_amount,
                    insurance_quantity=insurance_record.quantity,
                    insurance_unit_price=insurance_record.unit_price,
                    insurance_total_amount=insurance_record.total_amount,
                    quantity_diff=quantity_diff,
                    amount_diff=amount_diff,
                    violation_type=violation_type,
                    category_type=DifferenceCategory.POLICY_ISSUE,
                    reason_code=ReasonCode.R006,
                    reason_description=description,
                    suggestion="请核查是否符合医保限用条件",
                    his_record_id=his_record.record_id,
                    insurance_record_id=insurance_record.record_id
                )
                diffs.append(diff)

        return diffs

    def _generate_suggestion(self, violation_type: ViolationType, reason: str) -> str:
        """生成处理建议"""
        suggestions = {
            ViolationType.MISSING_ITEM: "建议检查数据传输通道或补录医保返回数据",
            ViolationType.QUANTITY_MISMATCH: "建议核对计费数量与医保返回数量",
            ViolationType.AMOUNT_MISMATCH: "建议核对收费金额与医保结算金额",
            ViolationType.LIMIT_VIOLATION: "建议核查医保限用条件是否符合",
            ViolationType.MEANING_MISMATCH: "建议核对项目内涵是否与医保目录一致",
            ViolationType.UNAUTHORIZED_ITEM: "建议确认该项目的医保目录属性"
        }
        return suggestions.get(violation_type, f"请核实: {reason}")

    def query_history(self, start_date: Optional[datetime] = None,
                     end_date: Optional[datetime] = None,
                     difference_type: Optional[str] = None) -> List[ReconciliationDifference]:
        """查询历史差异"""
        if not self._result:
            return []

        differences = self._result.all_differences

        if start_date:
            differences = [d for d in differences if d.detected_at >= start_date]
        if end_date:
            differences = [d for d in differences if d.detected_at <= end_date]
        if difference_type:
            differences = [d for d in differences if d.violation_type.value == difference_type]

        return differences