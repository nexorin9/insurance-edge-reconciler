"""
规则匹配引擎 - 三大目录对照规则匹配
"""
from typing import List, Optional, Tuple

from .rules import (
    MedicalInsuranceRule, RuleSet, RuleCategory,
    UsageLimit, ItemMeaning, ViolationType
)


class RuleMatcher:
    """规则匹配器"""

    def __init__(self, rule_set: RuleSet):
        self.rule_set = rule_set
        self._rules_by_code = {r.item_code: r for r in rule_set.rules}
        self._rules_by_name = {r.item_name: r for r in rule_set.rules}

    def match_category(self, item_code: str, item_name: str,
                      category_hint: Optional[str] = None) -> Optional[RuleCategory]:
        """匹配项目类别

        Args:
            item_code: 项目编码
            item_name: 项目名称
            category_hint: 类别提示（如 HIS传来的类别）

        Returns:
            匹配的规则类别，或 None
        """
        rule = self._find_rule(item_code, item_name)
        if rule:
            return rule.category

        if category_hint:
            for cat in RuleCategory:
                if category_hint in cat.value:
                    return cat

        return self._infer_category(item_name)

    def _find_rule(self, item_code: str, item_name: str) -> Optional[MedicalInsuranceRule]:
        """查找匹配的规则"""
        if item_code in self._rules_by_code:
            return self._rules_by_code[item_code]

        for name, rule in self._rules_by_name.items():
            if item_name.startswith(name) or name in item_name:
                return rule

        return None

    def _infer_category(self, item_name: str) -> Optional[RuleCategory]:
        """根据名称推断类别"""
        drug_keywords = ['片', '胶囊', '颗粒', '注射', '口服液', '软膏', '栓剂',
                       '中药', '饮片', '西药', '中成药', '维生素', '抗生素']
        diagnosis_keywords = ['检查', '检验', '手术', '麻醉', '治疗', '穿刺',
                             '超声', 'CT', 'MRI', 'X线', '心电图', '化验']
        service_keywords = ['床位', '护理', '膳食', '会诊', '抢救', '监护',
                           '换药', '注射', '观察']

        for kw in drug_keywords:
            if kw in item_name:
                return RuleCategory.DRUG

        for kw in diagnosis_keywords:
            if kw in item_name:
                return RuleCategory.DIAGNOSIS

        for kw in service_keywords:
            if kw in item_name:
                return RuleCategory.SERVICE

        return RuleCategory.DIAGNOSIS

    def match_item_meaning(self, item_code: str, item_name: str,
                          his_description: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """匹配项目内涵

        Args:
            item_code: 项目编码
            item_name: 项目名称
            his_description: HIS中的项目描述

        Returns:
            (是否匹配, 不匹配原因)
        """
        rule = self._find_rule(item_code, item_name)
        if not rule or not rule.item_meaning:
            return True, None

        meaning = rule.item_meaning

        if his_description:
            for excluded in meaning.excluded_items:
                if excluded in his_description:
                    return False, f"项目描述包含排除项: {excluded}"

        return True, None

    def match_usage_limit(self, item_code: str, item_name: str,
                         quantity: float, amount: float,
                         diagnosis_code: Optional[str] = None) -> Tuple[bool, Optional[str], Optional[UsageLimit]]:
        """匹配限用条件

        Args:
            item_code: 项目编码
            item_name: 项目名称
            quantity: 数量
            amount: 金额
            diagnosis_code: 诊断代码

        Returns:
            (是否合规, 违规原因, 限用条件对象)
        """
        rule = self._find_rule(item_code, item_name)
        if not rule or not rule.usage_limit:
            return True, None, None

        limit = rule.usage_limit

        if limit.max_quantity and quantity > limit.max_quantity:
            return False, f"数量{quantity}超过限用条件最大数量{limit.max_quantity}", limit

        if limit.max_amount and amount > limit.max_amount:
            return False, f"金额{amount}超过限用条件最大金额{limit.max_amount}", limit

        if limit.requires_diagnosis:
            if not diagnosis_code:
                return False, f"该项目需要特定诊断才能使用", limit
            if diagnosis_code not in limit.diagnosis_codes:
                return False, f"诊断代码{diagnosis_code}不在限用条件允许范围内", limit

        return True, None, limit

    def get_priority(self, item_code: str, item_name: str) -> int:
        """获取规则优先级"""
        rule = self._find_rule(item_code, item_name)
        if rule:
            return rule.priority
        return 0

    def is_authorised(self, item_code: str, item_name: str) -> bool:
        """检查项目是否在医保目录内"""
        rule = self._find_rule(item_code, item_name)
        if rule:
            return rule.is_authorised
        return False

    def get_unit_price(self, item_code: str, item_name: str) -> Optional[float]:
        """获取项目限价"""
        rule = self._find_rule(item_code, item_name)
        if rule:
            return rule.unit_price
        return None

    def check_all_limits(self, item_code: str, item_name: str,
                       quantity: float, amount: float,
                       diagnosis_code: Optional[str] = None) -> List[Tuple[ViolationType, str]]:
        """检查所有限用条件

        Returns:
            [(违规类型, 描述), ...]
        """
        violations = []

        rule = self._find_rule(item_code, item_name)

        if not rule:
            violations.append((ViolationType.UNAUTHORIZED_ITEM, f"项目 {item_name}({item_code}) 不在医保目录内"))
            return violations

        if not rule.is_authorised:
            violations.append((ViolationType.UNAUTHORIZED_ITEM, f"项目 {item_name}({item_code}) 未被医保授权"))

        if rule.usage_limit:
            limit = rule.usage_limit

            if limit.max_quantity and quantity > limit.max_quantity:
                violations.append((
                    ViolationType.LIMIT_VIOLATION,
                    f"数量{quantity}超过限用条件最大数量{limit.max_quantity}({limit.condition_name})"
                ))

            if limit.max_amount and amount > limit.max_amount:
                violations.append((
                    ViolationType.LIMIT_VIOLATION,
                    f"金额{amount}超过限用条件最大金额{limit.max_amount}({limit.condition_name})"
                ))

            if limit.requires_diagnosis:
                if not diagnosis_code:
                    violations.append((
                        ViolationType.LIMIT_VIOLATION,
                        f"该项目({limit.condition_name})需要特定诊断才能使用，但未提供诊断代码"
                    ))
                elif diagnosis_code not in limit.diagnosis_codes:
                    violations.append((
                        ViolationType.LIMIT_VIOLATION,
                        f"诊断代码{diagnosis_code}不在限用条件允许范围内"
                    ))

        return violations