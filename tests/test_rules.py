"""
规则模块测试
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from src.rules import (
    MedicalInsuranceRule, RuleSet, RuleCategory, RuleCategory,
    UsageLimit, ItemMeaning, ViolationType,
    JSONRuleLoader, YAMLRuleLoader, create_rule_loader, validate_rule
)


class TestMedicalInsuranceRule:
    """测试医保规则数据类"""

    def test_rule_creation(self):
        rule = MedicalInsuranceRule(
            rule_id="R001",
            item_code="001001",
            item_name="阿莫西林胶囊",
            category=RuleCategory.DRUG,
            unit_price=5.50,
            is_authorised=True,
            priority=1
        )
        assert rule.rule_id == "R001"
        assert rule.item_code == "001001"
        assert rule.unit_price == 5.50

    def test_usage_limit(self):
        usage_limit = UsageLimit(
            condition_code="UL001",
            condition_name="抗生素使用限制",
            description="需提供细菌感染诊断",
            max_quantity=100,
            max_amount=550.00,
            requires_diagnosis=True,
            diagnosis_codes=["A49", "J06"]
        )
        assert usage_limit.max_quantity == 100
        assert usage_limit.requires_diagnosis is True

    def test_item_meaning(self):
        meaning = ItemMeaning(
            standard_name="血常规检查",
            included_items=["红细胞计数", "白细胞计数", "血小板计数"],
            excluded_items=["血糖检测"],
            description="包含22项血液细胞分析"
        )
        assert len(meaning.included_items) == 3
        assert "血糖检测" in meaning.excluded_items


class TestRuleSet:
    """测试规则集合"""

    def test_ruleset_creation(self):
        rule_set = RuleSet(
            name="医保三大目录",
            version="1.0",
            description="测试规则集"
        )
        assert rule_set.name == "医保三大目录"
        assert len(rule_set.rules) == 0

    def test_get_rule_by_code(self):
        rule_set = RuleSet(name="测试", version="1.0")
        rule = MedicalInsuranceRule(
            rule_id="R001",
            item_code="001001",
            item_name="测试药品",
            category=RuleCategory.DRUG,
            unit_price=10.0
        )
        rule_set.rules.append(rule)

        found = rule_set.get_rule_by_code("001001")
        assert found is not None
        assert found.item_name == "测试药品"

        not_found = rule_set.get_rule_by_code("999999")
        assert not_found is None

    def test_get_rules_by_category(self):
        rule_set = RuleSet(name="测试", version="1.0")
        rule_set.rules = [
            MedicalInsuranceRule("R001", "001001", "药品1", RuleCategory.DRUG, 10.0),
            MedicalInsuranceRule("R002", "002001", "诊疗1", RuleCategory.DIAGNOSIS, 20.0),
            MedicalInsuranceRule("R003", "003001", "服务1", RuleCategory.SERVICE, 30.0),
        ]

        drug_rules = rule_set.get_rules_by_category(RuleCategory.DRUG)
        assert len(drug_rules) == 1
        assert drug_rules[0].item_name == "药品1"


class TestRuleLoader:
    """测试规则加载器"""

    def test_json_rule_loader(self, tmp_path):
        rule_file = tmp_path / "test_rules.json"
        rule_data = {
            "name": "测试规则",
            "version": "1.0",
            "description": "测试",
            "rules": [
                {
                    "rule_id": "R001",
                    "item_code": "001001",
                    "item_name": "测试药品",
                    "category": "药品",
                    "unit_price": 10.0,
                    "is_authorised": True
                }
            ]
        }
        rule_file.write_text(json.dumps(rule_data, ensure_ascii=False), encoding='utf-8')

        loader = JSONRuleLoader(str(rule_file))
        rule_set = loader.load()

        assert rule_set.name == "测试规则"
        assert len(rule_set.rules) == 1
        assert rule_set.rules[0].item_name == "测试药品"

    def test_yaml_rule_loader(self, tmp_path):
        import yaml
        rule_file = tmp_path / "test_rules.yaml"
        rule_data = {
            "name": "测试规则YAML",
            "version": "1.0",
            "description": "测试YAML",
            "rules": [
                {
                    "rule_id": "R001",
                    "item_code": "001001",
                    "item_name": "测试药品YAML",
                    "category": "药品",
                    "unit_price": 10.0,
                    "is_authorised": True
                }
            ]
        }
        with open(rule_file, 'w', encoding='utf-8') as f:
            yaml.dump(rule_data, f, allow_unicode=True)

        loader = YAMLRuleLoader(str(rule_file))
        rule_set = loader.load()

        assert rule_set.name == "测试规则YAML"
        assert len(rule_set.rules) == 1


class TestValidateRule:
    """测试规则验证"""

    def test_valid_rule(self):
        rule = MedicalInsuranceRule(
            rule_id="R001",
            item_code="001001",
            item_name="测试药品",
            category=RuleCategory.DRUG,
            unit_price=10.0
        )
        errors = validate_rule(rule)
        assert len(errors) == 0

    def test_invalid_rule_empty_code(self):
        rule = MedicalInsuranceRule(
            rule_id="",
            item_code="",
            item_name="测试药品",
            category=RuleCategory.DRUG,
            unit_price=10.0
        )
        errors = validate_rule(rule)
        assert len(errors) > 0
        assert "编码不能为空" in errors[0]

    def test_invalid_rule_negative_price(self):
        rule = MedicalInsuranceRule(
            rule_id="R001",
            item_code="001001",
            item_name="测试药品",
            category=RuleCategory.DRUG,
            unit_price=-10.0
        )
        errors = validate_rule(rule)
        assert len(errors) > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])