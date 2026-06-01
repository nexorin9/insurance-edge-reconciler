"""
数据适配层 - 支持多种数据库连接HIS结算数据
"""
import sqlite3
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

import yaml


@dataclass
class SettlementRecord:
    """结算记录"""
    record_id: str
    patient_id: str
    patient_name: str
    visit_id: str
    item_code: str
    item_name: str
    category: str  # 药品/诊疗/服务
    quantity: float
    unit_price: float
    total_amount: float
    billing_time: datetime
    operator: str
    department: str


@dataclass
class InsuranceReturnRecord:
    """医保返回记录"""
    record_id: str
    patient_id: str
    patient_name: str
    visit_id: str
    item_code: str
    item_name: str
    category: str
    quantity: float
    unit_price: float
    total_amount: float
    settlement_time: datetime
    insurance_payment: float
    self_payment: float


class BaseAdapter(ABC):
    """数据适配器基类"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config

    @abstractmethod
    def connect(self) -> None:
        """建立数据库连接"""
        pass

    @abstractmethod
    def disconnect(self) -> None:
        """断开数据库连接"""
        pass

    @abstractmethod
    def read_settlements(self, start_date: datetime, end_date: datetime) -> List[SettlementRecord]:
        """读取HIS结算数据"""
        pass

    @abstractmethod
    def read_insurance_returns(self, start_date: datetime, end_date: datetime) -> List[InsuranceReturnRecord]:
        """读取医保返回数据"""
        pass

    def _map_field(self, record: Dict[str, Any], field_mapping: Dict[str, str]) -> Dict[str, Any]:
        """字段映射"""
        return {dest: record.get(src) for dest, src in field_mapping.items()}


class MySQLAdapter(BaseAdapter):
    """MySQL适配器 - 连接HIS数据库"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.connection = None
        self._field_mapping = config.get('field_mapping', {
            'record_id': 'settlement_id',
            'patient_id': 'patient_id',
            'patient_name': 'patient_name',
            'visit_id': 'visit_id',
            'item_code': 'item_code',
            'item_name': 'item_name',
            'category': 'category',
            'quantity': 'quantity',
            'unit_price': 'unit_price',
            'total_amount': 'total_amount',
            'billing_time': 'billing_time',
            'operator': 'operator',
            'department': 'department'
        })

    def connect(self) -> None:
        try:
            import mysql.connector
            self.connection = mysql.connector.connect(
                host=self.config.get('host', 'localhost'),
                port=self.config.get('port', 3306),
                user=self.config.get('user', 'root'),
                password=self.config.get('password', ''),
                database=self.config.get('database', 'his'),
                charset=self.config.get('charset', 'utf8mb4')
            )
        except ImportError:
            import psycopg2
            import psycopg2.extras
            self.connection = None
            raise ImportError("请安装 mysql-connector-python: pip install mysql-connector-python")

    def disconnect(self) -> None:
        if self.connection:
            self.connection.close()
            self.connection = None

    def read_settlements(self, start_date: datetime, end_date: datetime) -> List[SettlementRecord]:
        """读取HIS结算数据"""
        if not self.connection:
            self.connect()

        table_name = self.config.get('settlement_table', 'his_settlements')
        query = f"""
            SELECT settlement_id, patient_id, patient_name, visit_id,
                   item_code, item_name, category, quantity, unit_price,
                   total_amount, billing_time, operator, department
            FROM {table_name}
            WHERE billing_time BETWEEN %s AND %s
        """

        cursor = self.connection.cursor(dictionary=True)
        cursor.execute(query, (start_date, end_date))
        rows = cursor.fetchall()
        cursor.close()

        records = []
        for row in rows:
            mapped = self._map_field(row, self._field_mapping)
            records.append(SettlementRecord(
                record_id=str(mapped.get('record_id', '')),
                patient_id=str(mapped.get('patient_id', '')),
                patient_name=str(mapped.get('patient_name', '')),
                visit_id=str(mapped.get('visit_id', '')),
                item_code=str(mapped.get('item_code', '')),
                item_name=str(mapped.get('item_name', '')),
                category=str(mapped.get('category', '')),
                quantity=float(mapped.get('quantity', 0)),
                unit_price=float(mapped.get('unit_price', 0)),
                total_amount=float(mapped.get('total_amount', 0)),
                billing_time=mapped.get('billing_time', datetime.now()),
                operator=str(mapped.get('operator', '')),
                department=str(mapped.get('department', ''))
            ))
        return records

    def read_insurance_returns(self, start_date: datetime, end_date: datetime) -> List[InsuranceReturnRecord]:
        """读取医保返回数据"""
        if not self.connection:
            self.connect()

        table_name = self.config.get('insurance_table', 'insurance_returns')
        query = f"""
            SELECT record_id, patient_id, visit_id, item_code, item_name,
                   category, quantity, unit_price, total_amount,
                   settlement_time, insurance_payment, self_payment
            FROM {table_name}
            WHERE settlement_time BETWEEN %s AND %s
        """

        cursor = self.connection.cursor(dictionary=True)
        cursor.execute(query, (start_date, end_date))
        rows = cursor.fetchall()
        cursor.close()

        records = []
        for row in rows:
            records.append(InsuranceReturnRecord(
                record_id=str(row.get('record_id', '')),
                patient_id=str(row.get('patient_id', '')),
                patient_name=str(row.get('patient_name', '')),
                visit_id=str(row.get('visit_id', '')),
                item_code=str(row.get('item_code', '')),
                item_name=str(row.get('item_name', '')),
                category=str(row.get('category', '')),
                quantity=float(row.get('quantity', 0)),
                unit_price=float(row.get('unit_price', 0)),
                total_amount=float(row.get('total_amount', 0)),
                settlement_time=row.get('settlement_time', datetime.now()),
                insurance_payment=float(row.get('insurance_payment', 0)),
                self_payment=float(row.get('self_payment', 0))
            ))
        return records


class PostgreSQLAdapter(BaseAdapter):
    """PostgreSQL适配器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.connection = None
        self._field_mapping = config.get('field_mapping', {})

    def connect(self) -> None:
        try:
            import psycopg2
            self.connection = psycopg2.connect(
                host=self.config.get('host', 'localhost'),
                port=self.config.get('port', 5432),
                user=self.config.get('user', 'postgres'),
                password=self.config.get('password', ''),
                database=self.config.get('database', 'his'),
                options=self.config.get('options', '-c search_path=public')
            )
        except ImportError:
            raise ImportError("请安装 psycopg2: pip install psycopg2-binary")

    def disconnect(self) -> None:
        if self.connection:
            self.connection.close()
            self.connection = None

    def read_settlements(self, start_date: datetime, end_date: datetime) -> List[SettlementRecord]:
        if not self.connection:
            self.connect()

        table_name = self.config.get('settlement_table', 'his_settlements')
        query = f"""
            SELECT settlement_id, patient_id, patient_name, visit_id,
                   item_code, item_name, category, quantity, unit_price,
                   total_amount, billing_time, operator, department
            FROM {table_name}
            WHERE billing_time BETWEEN %s AND %s
        """

        cursor = self.connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute(query, (start_date, end_date))
        rows = cursor.fetchall()
        cursor.close()

        records = []
        for row in rows:
            records.append(SettlementRecord(
                record_id=str(row.get('settlement_id', '')),
                patient_id=str(row.get('patient_id', '')),
                patient_name=str(row.get('patient_name', '')),
                visit_id=str(row.get('visit_id', '')),
                item_code=str(row.get('item_code', '')),
                item_name=str(row.get('item_name', '')),
                category=str(row.get('category', '')),
                quantity=float(row.get('quantity', 0)),
                unit_price=float(row.get('unit_price', 0)),
                total_amount=float(row.get('total_amount', 0)),
                billing_time=row.get('billing_time', datetime.now()),
                operator=str(row.get('operator', '')),
                department=str(row.get('department', ''))
            ))
        return records

    def read_insurance_returns(self, start_date: datetime, end_date: datetime) -> List[InsuranceReturnRecord]:
        if not self.connection:
            self.connect()

        table_name = self.config.get('insurance_table', 'insurance_returns')
        query = f"""
            SELECT record_id, patient_id, visit_id, item_code, item_name,
                   category, quantity, unit_price, total_amount,
                   settlement_time, insurance_payment, self_payment
            FROM {table_name}
            WHERE settlement_time BETWEEN %s AND %s
        """

        cursor = self.connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute(query, (start_date, end_date))
        rows = cursor.fetchall()
        cursor.close()

        records = []
        for row in rows:
            records.append(InsuranceReturnRecord(
                record_id=str(row.get('record_id', '')),
                patient_id=str(row.get('patient_id', '')),
                patient_name=str(row.get('patient_name', '')),
                visit_id=str(row.get('visit_id', '')),
                item_code=str(row.get('item_code', '')),
                item_name=str(row.get('item_name', '')),
                category=str(row.get('category', '')),
                quantity=float(row.get('quantity', 0)),
                unit_price=float(row.get('unit_price', 0)),
                total_amount=float(row.get('total_amount', 0)),
                settlement_time=row.get('settlement_time', datetime.now()),
                insurance_payment=float(row.get('insurance_payment', 0)),
                self_payment=float(row.get('self_payment', 0))
            ))
        return records


class SQLServerAdapter(BaseAdapter):
    """SQL Server适配器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.connection = None
        self._field_mapping = config.get('field_mapping', {})

    def connect(self) -> None:
        try:
            import pymssql
            self.connection = pymssql.connect(
                server=self.config.get('host', 'localhost'),
                port=self.config.get('port', 1433),
                user=self.config.get('user', 'sa'),
                password=self.config.get('password', ''),
                database=self.config.get('database', 'his'),
                charset='utf8'
            )
        except ImportError:
            raise ImportError("请安装 pymssql: pip install pymssql")

    def disconnect(self) -> None:
        if self.connection:
            self.connection.close()
            self.connection = None

    def read_settlements(self, start_date: datetime, end_date: datetime) -> List[SettlementRecord]:
        if not self.connection:
            self.connect()

        table_name = self.config.get('settlement_table', 'his_settlements')
        query = f"""
            SELECT settlement_id, patient_id, patient_name, visit_id,
                   item_code, item_name, category, quantity, unit_price,
                   total_amount, billing_time, operator, department
            FROM {table_name}
            WHERE billing_time BETWEEN %s AND %s
        """

        cursor = self.connection.cursor(as_dict=True)
        cursor.execute(query, (start_date, end_date))
        rows = cursor.fetchall()
        cursor.close()

        records = []
        for row in rows:
            records.append(SettlementRecord(
                record_id=str(row.get('settlement_id', '')),
                patient_id=str(row.get('patient_id', '')),
                patient_name=str(row.get('patient_name', '')),
                visit_id=str(row.get('visit_id', '')),
                item_code=str(row.get('item_code', '')),
                item_name=str(row.get('item_name', '')),
                category=str(row.get('category', '')),
                quantity=float(row.get('quantity', 0)),
                unit_price=float(row.get('unit_price', 0)),
                total_amount=float(row.get('total_amount', 0)),
                billing_time=row.get('billing_time', datetime.now()),
                operator=str(row.get('operator', '')),
                department=str(row.get('department', ''))
            ))
        return records

    def read_insurance_returns(self, start_date: datetime, end_date: datetime) -> List[InsuranceReturnRecord]:
        if not self.connection:
            self.connect()

        table_name = self.config.get('insurance_table', 'insurance_returns')
        query = f"""
            SELECT record_id, patient_id, visit_id, item_code, item_name,
                   category, quantity, unit_price, total_amount,
                   settlement_time, insurance_payment, self_payment
            FROM {table_name}
            WHERE settlement_time BETWEEN %s AND %s
        """

        cursor = self.connection.cursor(as_dict=True)
        cursor.execute(query, (start_date, end_date))
        rows = cursor.fetchall()
        cursor.close()

        records = []
        for row in rows:
            records.append(InsuranceReturnRecord(
                record_id=str(row.get('record_id', '')),
                patient_id=str(row.get('patient_id', '')),
                patient_name=str(row.get('patient_name', '')),
                visit_id=str(row.get('visit_id', '')),
                item_code=str(row.get('item_code', '')),
                item_name=str(row.get('item_name', '')),
                category=str(row.get('category', '')),
                quantity=float(row.get('quantity', 0)),
                unit_price=float(row.get('unit_price', 0)),
                total_amount=float(row.get('total_amount', 0)),
                settlement_time=row.get('settlement_time', datetime.now()),
                insurance_payment=float(row.get('insurance_payment', 0)),
                self_payment=float(row.get('self_payment', 0))
            ))
        return records


class SQLiteAdapter(BaseAdapter):
    """SQLite本地存储适配器 - 用于本地缓存和离线运行"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.db_path = config.get('db_path', 'data/reconciler_cache.db')
        self.connection = None

    def connect(self) -> None:
        import os
        os.makedirs(os.path.dirname(self.db_path) if os.path.dirname(self.db_path) else 'data', exist_ok=True)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self._init_db()

    def disconnect(self) -> None:
        if self.connection:
            self.connection.close()
            self.connection = None

    def _init_db(self) -> None:
        """初始化数据库表"""
        cursor = self.connection.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cached_settlements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id TEXT,
                patient_id TEXT,
                patient_name TEXT,
                visit_id TEXT,
                item_code TEXT,
                item_name TEXT,
                category TEXT,
                quantity REAL,
                unit_price REAL,
                total_amount REAL,
                billing_time TEXT,
                operator TEXT,
                department TEXT,
                cached_at TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cached_insurance_returns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id TEXT,
                patient_id TEXT,
                patient_name TEXT,
                visit_id TEXT,
                item_code TEXT,
                item_name TEXT,
                category TEXT,
                quantity REAL,
                unit_price REAL,
                total_amount REAL,
                settlement_time TEXT,
                insurance_payment REAL,
                self_payment REAL,
                cached_at TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reconciliation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT,
                run_time TEXT,
                start_date TEXT,
                end_date TEXT,
                total_records INTEGER,
                diff_count INTEGER,
                status TEXT
            )
        ''')
        self.connection.commit()
        cursor.close()

    def cache_settlements(self, records: List[SettlementRecord]) -> None:
        """缓存HIS结算数据"""
        if not self.connection:
            self.connect()

        cursor = self.connection.cursor()
        for record in records:
            cursor.execute('''
                INSERT INTO cached_settlements
                (record_id, patient_id, patient_name, visit_id, item_code, item_name,
                 category, quantity, unit_price, total_amount, billing_time, operator,
                 department, cached_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                record.record_id, record.patient_id, record.patient_name, record.visit_id,
                record.item_code, record.item_name, record.category, record.quantity,
                record.unit_price, record.total_amount, record.billing_time.isoformat(),
                record.operator, record.department, datetime.now().isoformat()
            ))
        self.connection.commit()
        cursor.close()

    def cache_insurance_returns(self, records: List[InsuranceReturnRecord]) -> None:
        """缓存医保返回数据"""
        if not self.connection:
            self.connect()

        cursor = self.connection.cursor()
        for record in records:
            cursor.execute('''
                INSERT INTO cached_insurance_returns
                (record_id, patient_id, patient_name, visit_id, item_code, item_name, category,
                 quantity, unit_price, total_amount, settlement_time,
                 insurance_payment, self_payment, cached_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                record.record_id, record.patient_id, record.patient_name, record.visit_id,
                record.item_code, record.item_name, record.category, record.quantity,
                record.unit_price, record.total_amount, record.settlement_time.isoformat(),
                record.insurance_payment, record.self_payment, datetime.now().isoformat()
            ))
        self.connection.commit()
        cursor.close()

    def read_settlements(self, start_date: datetime, end_date: datetime) -> List[SettlementRecord]:
        """从本地缓存读取结算数据"""
        if not self.connection:
            self.connect()

        cursor = self.connection.cursor()
        cursor.execute('''
            SELECT * FROM cached_settlements
            WHERE billing_time BETWEEN ? AND ?
        ''', (start_date.isoformat(), end_date.isoformat()))
        rows = cursor.fetchall()
        cursor.close()

        records = []
        for row in rows:
            records.append(SettlementRecord(
                record_id=str(row['record_id']),
                patient_id=str(row['patient_id']),
                patient_name=str(row['patient_name']),
                visit_id=str(row['visit_id']),
                item_code=str(row['item_code']),
                item_name=str(row['item_name']),
                category=str(row['category']),
                quantity=float(row['quantity']),
                unit_price=float(row['unit_price']),
                total_amount=float(row['total_amount']),
                billing_time=datetime.fromisoformat(row['billing_time']),
                operator=str(row['operator']),
                department=str(row['department'])
            ))
        return records

    def read_insurance_returns(self, start_date: datetime, end_date: datetime) -> List[InsuranceReturnRecord]:
        """从本地缓存读取医保返回数据"""
        if not self.connection:
            self.connect()

        cursor = self.connection.cursor()
        cursor.execute('''
            SELECT * FROM cached_insurance_returns
            WHERE settlement_time BETWEEN ? AND ?
        ''', (start_date.isoformat(), end_date.isoformat()))
        rows = cursor.fetchall()
        cursor.close()

        records = []
        for row in rows:
            records.append(InsuranceReturnRecord(
                record_id=str(row['record_id']),
                patient_id=str(row['patient_id']),
                patient_name=str(row['patient_name']),
                visit_id=str(row['visit_id']),
                item_code=str(row['item_code']),
                item_name=str(row['item_name']),
                category=str(row['category']),
                quantity=float(row['quantity']),
                unit_price=float(row['unit_price']),
                total_amount=float(row['total_amount']),
                settlement_time=datetime.fromisoformat(row['settlement_time']),
                insurance_payment=float(row['insurance_payment']),
                self_payment=float(row['self_payment'])
            ))
        return records

    def save_reconciliation_history(self, run_id: str, start_date: datetime,
                                   end_date: datetime, total_records: int,
                                   diff_count: int, status: str) -> None:
        """保存对账历史记录"""
        if not self.connection:
            self.connect()

        cursor = self.connection.cursor()
        cursor.execute('''
            INSERT INTO reconciliation_history
            (run_id, run_time, start_date, end_date, total_records,差异_count, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            run_id, datetime.now().isoformat(), start_date.isoformat(),
            end_date.isoformat(), total_records, diff_count, status
        ))
        self.connection.commit()
        cursor.close()


def create_adapter(adapter_type: str, config: Dict[str, Any]) -> BaseAdapter:
    """工厂方法 - 创建适配器实例"""
    adapters = {
        'mysql': MySQLAdapter,
        'postgresql': PostgreSQLAdapter,
        'sqlserver': SQLServerAdapter,
        'sqlite': SQLiteAdapter
    }

    adapter_class = adapters.get(adapter_type.lower())
    if not adapter_class:
        raise ValueError(f"不支持的适配器类型: {adapter_type}，支持的类型: {list(adapters.keys())}")

    return adapter_class(config)