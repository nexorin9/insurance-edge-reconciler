"""
规则配置层 - 医保三大目录规则管理与匹配
"""
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

import yaml


class RuleCategory(Enum):
    """规则类别"""
    DRUG = "药品"           # 西药、中成药、中药饮片
    DIAGNOSIS = "诊疗"      # 检验、检查、手术、麻醉等
    SERVICE = "服务"        # 床位、护理、膳食等
    MEDICAL_MATERIAL = "医用材料"  # 植入物、一次性材料等


class ViolationType(Enum):
    """违规类型"""
    MISSING_ITEM = "项目缺失"           # HIS有项目但医保无
    QUANTITY_MISMATCH = "数量差异"       # 数量不一致
    AMOUNT_MISMATCH = "金额差异"        # 金额不一致
    LIMIT_VIOLATION = "限用条件违反"    # 超出医保限用条件
    MEANING_MISMATCH = "项目内涵不匹配"  # 项目内涵与医保目录不符
    UNAUTHORIZED_ITEM = "未授权项目"     # 不在医保目录内


@dataclass
class UsageLimit:
    """限用条件"""
    condition_code: str              # 条件代码
    condition_name: str              # 条件名称
    description: str               # 条件描述
    max_quantity: Optional[float] = None   # 最大数量限制
    max_amount: Optional[float] = None      # 最大金额限制
    requires_diagnosis: bool = False        # 是否要求特定诊断
    diagnosis_codes: List[str] = field(default_factory=list)  # 适用的诊断代码


@dataclass
class ItemMeaning:
    """项目内涵"""
    standard_name: str              # 标准名称
    included_items: List[str] = field(default_factory=list)    # 包含的项目
    excluded_items: List[str] = field(default_factory=list)    # 不包含的项目
    description: str = ""           # 内涵描述


@dataclass
class MedicalInsuranceRule:
    """单条医保规则"""
    rule_id: str
    item_code: str                  # 医保目录编码
    item_name: str                  # 医保目录名称
    category: RuleCategory          # 类别
    unit_price: float               # 限价
    is_authorised: bool = True       # 是否在目录内
    usage_limit: Optional[UsageLimit] = None
    item_meaning: Optional[ItemMeaning] = None
    priority: int = 0               # 优先级（用于冲突时）
    remarks: str = ""               # 备注
    effective_date: Optional[datetime] = None
    expiry_date: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RuleSet:
    """规则集合"""
    name: str
    version: str
    description: str = ""
    rules: List[MedicalInsuranceRule] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def get_rule_by_code(self, item_code: str) -> Optional[MedicalInsuranceRule]:
        """根据编码查找规则"""
        for rule in self.rules:
            if rule.item_code == item_code:
                return rule
        return None

    def get_rules_by_category(self, category: RuleCategory) -> List[MedicalInsuranceRule]:
        """根据类别查找规则"""
        return [r for r in self.rules if r.category == category]

    def get_authorised_rules(self) -> List[MedicalInsuranceRule]:
        """获取所有授权项目规则"""
        return [r for r in self.rules if r.is_authorised]


class BaseRuleLoader(ABC):
    """规则加载器基类"""

    def __init__(self, file_path: str):
        self.file_path = file_path

    @abstractmethod
    def load(self) -> RuleSet:
        """加载规则集"""
        pass

    @abstractmethod
    def save(self, rule_set: RuleSet) -> None:
        """保存规则集"""
        pass


class JSONRuleLoader(BaseRuleLoader):
    """JSON格式规则加载器"""

    def load(self) -> RuleSet:
        with open(self.file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        rule_set = RuleSet(
            name=data.get('name', ''),
            version=data.get('version', '1.0'),
            description=data.get('description', ''),
            created_at=datetime.fromisoformat(data.get('created_at', datetime.now().isoformat())),
            updated_at=datetime.fromisoformat(data.get('updated_at', datetime.now().isoformat()))
        )

        for rule_data in data.get('rules', []):
            rule = self._parse_rule(rule_data)
            if rule:
                rule_set.rules.append(rule)

        return rule_set

    def save(self, rule_set: RuleSet) -> None:
        data = {
            'name': rule_set.name,
            'version': rule_set.version,
            'description': rule_set.description,
            'created_at': rule_set.created_at.isoformat(),
            'updated_at': datetime.now().isoformat(),
            'rules': []
        }

        for rule in rule_set.rules:
            data['rules'].append(self._rule_to_dict(rule))

        with open(self.file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _parse_rule(self, data: Dict[str, Any]) -> Optional[MedicalInsuranceRule]:
        """解析单条规则"""
        try:
            category_str = data.get('category', '诊疗')
            category = RuleCategory.DIAGNOSIS
            for cat in RuleCategory:
                if cat.value == category_str:
                    category = cat
                    break

            usage_limit = None
            if 'usage_limit' in data and data['usage_limit']:
                ul_data = data['usage_limit']
                usage_limit = UsageLimit(
                    condition_code=ul_data.get('condition_code', ''),
                    condition_name=ul_data.get('condition_name', ''),
                    description=ul_data.get('description', ''),
                    max_quantity=ul_data.get('max_quantity'),
                    max_amount=ul_data.get('max_amount'),
                    requires_diagnosis=ul_data.get('requires_diagnosis', False),
                    diagnosis_codes=ul_data.get('diagnosis_codes', [])
                )

            item_meaning = None
            if 'item_meaning' in data and data['item_meaning']:
                im_data = data['item_meaning']
                item_meaning = ItemMeaning(
                    standard_name=im_data.get('standard_name', ''),
                    included_items=im_data.get('included_items', []),
                    excluded_items=im_data.get('excluded_items', []),
                    description=im_data.get('description', '')
                )

            effective_date = None
            if data.get('effective_date'):
                effective_date = datetime.fromisoformat(data['effective_date'])

            expiry_date = None
            if data.get('expiry_date'):
                expiry_date = datetime.fromisoformat(data['expiry_date'])

            return MedicalInsuranceRule(
                rule_id=data.get('rule_id', ''),
                item_code=data.get('item_code', ''),
                item_name=data.get('item_name', ''),
                category=category,
                unit_price=float(data.get('unit_price', 0)),
                is_authorised=data.get('is_authorised', True),
                usage_limit=usage_limit,
                item_meaning=item_meaning,
                priority=int(data.get('priority', 0)),
                remarks=data.get('remarks', ''),
                effective_date=effective_date,
                expiry_date=expiry_date,
                metadata=data.get('metadata', {})
            )
        except Exception:
            return None

    def _rule_to_dict(self, rule: MedicalInsuranceRule) -> Dict[str, Any]:
        """规则转字典"""
        data = {
            'rule_id': rule.rule_id,
            'item_code': rule.item_code,
            'item_name': rule.item_name,
            'category': rule.category.value,
            'unit_price': rule.unit_price,
            'is_authorised': rule.is_authorised,
            'priority': rule.priority,
            'remarks': rule.remarks
        }

        if rule.effective_date:
            data['effective_date'] = rule.effective_date.isoformat()
        if rule.expiry_date:
            data['expiry_date'] = rule.expiry_date.isoformat()
        if rule.usage_limit:
            data['usage_limit'] = {
                'condition_code': rule.usage_limit.condition_code,
                'condition_name': rule.usage_limit.condition_name,
                'description': rule.usage_limit.description,
                'max_quantity': rule.usage_limit.max_quantity,
                'max_amount': rule.usage_limit.max_amount,
                'requires_diagnosis': rule.usage_limit.requires_diagnosis,
                'diagnosis_codes': rule.usage_limit.diagnosis_codes
            }
        if rule.item_meaning:
            data['item_meaning'] = {
                'standard_name': rule.item_meaning.standard_name,
                'included_items': rule.item_meaning.included_items,
                'excluded_items': rule.item_meaning.excluded_items,
                'description': rule.item_meaning.description
            }
        if rule.metadata:
            data['metadata'] = rule.metadata

        return data


class YAMLRuleLoader(BaseRuleLoader):
    """YAML格式规则加载器"""

    def load(self) -> RuleSet:
        with open(self.file_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)

        rule_set = RuleSet(
            name=data.get('name', ''),
            version=data.get('version', '1.0'),
            description=data.get('description', ''),
            created_at=datetime.fromisoformat(data.get('created_at', datetime.now().isoformat())),
            updated_at=datetime.fromisoformat(data.get('updated_at', datetime.now().isoformat()))
        )

        for rule_data in data.get('rules', []):
            rule = self._parse_rule(rule_data)
            if rule:
                rule_set.rules.append(rule)

        return rule_set

    def save(self, rule_set: RuleSet) -> None:
        data = {
            'name': rule_set.name,
            'version': rule_set.version,
            'description': rule_set.description,
            'created_at': rule_set.created_at.isoformat(),
            'updated_at': datetime.now().isoformat(),
            'rules': []
        }

        for rule in rule_set.rules:
            data['rules'].append(self._rule_to_dict(rule))

        with open(self.file_path, 'w', encoding='utf-8') as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)

    def _parse_rule(self, data: Dict[str, Any]) -> Optional[MedicalInsuranceRule]:
        """解析单条规则"""
        try:
            category_str = data.get('category', '诊疗')
            category = RuleCategory.DIAGNOSIS
            for cat in RuleCategory:
                if cat.value == category_str:
                    category = cat
                    break

            usage_limit = None
            if 'usage_limit' in data and data['usage_limit']:
                ul_data = data['usage_limit']
                usage_limit = UsageLimit(
                    condition_code=ul_data.get('condition_code', ''),
                    condition_name=ul_data.get('condition_name', ''),
                    description=ul_data.get('description', ''),
                    max_quantity=ul_data.get('max_quantity'),
                    max_amount=ul_data.get('max_amount'),
                    requires_diagnosis=ul_data.get('requires_diagnosis', False),
                    diagnosis_codes=ul_data.get('diagnosis_codes', [])
                )

            item_meaning = None
            if 'item_meaning' in data and data['item_meaning']:
                im_data = data['item_meaning']
                item_meaning = ItemMeaning(
                    standard_name=im_data.get('standard_name', ''),
                    included_items=im_data.get('included_items', []),
                    excluded_items=im_data.get('excluded_items', []),
                    description=im_data.get('description', '')
                )

            effective_date = None
            if data.get('effective_date'):
                effective_date = datetime.fromisoformat(data['effective_date'])

            expiry_date = None
            if data.get('expiry_date'):
                expiry_date = datetime.fromisoformat(data['expiry_date'])

            return MedicalInsuranceRule(
                rule_id=data.get('rule_id', ''),
                item_code=data.get('item_code', ''),
                item_name=data.get('item_name', ''),
                category=category,
                unit_price=float(data.get('unit_price', 0)),
                is_authorised=data.get('is_authorised', True),
                usage_limit=usage_limit,
                item_meaning=item_meaning,
                priority=int(data.get('priority', 0)),
                remarks=data.get('remarks', ''),
                effective_date=effective_date,
                expiry_date=expiry_date,
                metadata=data.get('metadata', {})
            )
        except Exception:
            return None

    def _rule_to_dict(self, rule: MedicalInsuranceRule) -> Dict[str, Any]:
        """规则转字典"""
        data = {
            'rule_id': rule.rule_id,
            'item_code': rule.item_code,
            'item_name': rule.item_name,
            'category': rule.category.value,
            'unit_price': rule.unit_price,
            'is_authorised': rule.is_authorised,
            'priority': rule.priority,
            'remarks': rule.remarks
        }

        if rule.effective_date:
            data['effective_date'] = rule.effective_date.isoformat()
        if rule.expiry_date:
            data['expiry_date'] = rule.expiry_date.isoformat()
        if rule.usage_limit:
            data['usage_limit'] = {
                'condition_code': rule.usage_limit.condition_code,
                'condition_name': rule.usage_limit.condition_name,
                'description': rule.usage_limit.description,
                'max_quantity': rule.usage_limit.max_quantity,
                'max_amount': rule.usage_limit.max_amount,
                'requires_diagnosis': rule.usage_limit.requires_diagnosis,
                'diagnosis_codes': rule.usage_limit.diagnosis_codes
            }
        if rule.item_meaning:
            data['item_meaning'] = {
                'standard_name': rule.item_meaning.standard_name,
                'included_items': rule.item_meaning.included_items,
                'excluded_items': rule.item_meaning.excluded_items,
                'description': rule.item_meaning.description
            }
        if rule.metadata:
            data['metadata'] = rule.metadata

        return data


def create_rule_loader(file_path: str) -> BaseRuleLoader:
    """工厂方法 - 创建规则加载器"""
    if file_path.endswith('.json'):
        return JSONRuleLoader(file_path)
    elif file_path.endswith(('.yaml', '.yml')):
        return YAMLRuleLoader(file_path)
    else:
        raise ValueError(f"不支持的文件格式: {file_path}，支持的格式: .json, .yaml, .yml")


def validate_rule(rule: MedicalInsuranceRule) -> List[str]:
    """验证规则完整性"""
    errors = []

    if not rule.item_code:
        errors.append("规则编码不能为空")
    if not rule.item_name:
        errors.append("规则名称不能为空")
    if rule.unit_price < 0:
        errors.append("限价不能为负数")
    if rule.effective_date and rule.expiry_date:
        if rule.effective_date > rule.expiry_date:
            errors.append("生效日期不能晚于失效日期")

    return errors