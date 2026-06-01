"""
配置加载器 - 统一管理配置加载
"""
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


class ConfigLoader:
    """配置加载器"""

    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)

    def load_db_config(self, config_file: str = "db_config.yaml") -> Dict[str, Any]:
        """加载数据库配置"""
        config_path = self.config_dir / config_file
        return self._load_config(config_path)

    def load_alerter_config(self, config_file: str = "alerter_config.yaml") -> Dict[str, Any]:
        """加载告警配置"""
        config_path = self.config_dir / config_file
        return self._load_config(config_path)

    def load_rules_config(self, config_file: str = "rules_sample.json") -> Dict[str, Any]:
        """加载规则配置"""
        config_path = self.config_dir / config_file
        return self._load_config(config_path)

    def _load_config(self, config_path: Path) -> Dict[str, Any]:
        """加载配置文件"""
        if not config_path.exists():
            return {}

        if config_path.suffix in ('.yaml', '.yml'):
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        elif config_path.suffix == '.json':
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        else:
            raise ValueError(f"不支持的配置文件格式: {config_path.suffix}")

    def get_database_config(self, db_type: str = "mysql") -> Dict[str, Any]:
        """获取指定类型的数据库配置"""
        db_config = self.load_db_config()

        if db_type.lower() == 'sqlite':
            return db_config.get('sqlite', {})

        return db_config.get(db_type.lower(), {})

    def get_alerter_configs(self) -> Dict[str, Any]:
        """获取所有告警配置"""
        return self.load_alerter_config()

    def resolve_env_vars(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """解析环境变量引用

        支持 ${ENV_VAR} 格式的环境变量引用
        """
        result = {}

        for key, value in config.items():
            if isinstance(value, dict):
                result[key] = self.resolve_env_vars(value)
            elif isinstance(value, str) and value.startswith('${') and value.endswith('}'):
                env_var = value[2:-1]
                result[key] = os.environ.get(env_var, value)
            else:
                result[key] = value

        return result