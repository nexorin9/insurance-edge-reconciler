"""
示例数据生成器 - 生成模拟HIS结算数据和医保返回数据
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Tuple


ITEMS = [
    # 药品
    {"code": "001001", "name": "阿莫西林胶囊", "category": "药品", "unit_price": 5.50},
    {"code": "001002", "name": "头孢克肟分散片", "category": "药品", "unit_price": 12.80},
    {"code": "001003", "name": "感冒灵颗粒", "category": "药品", "unit_price": 8.50},
    {"code": "001004", "name": "布洛芬缓释胶囊", "category": "药品", "unit_price": 15.20},
    {"code": "001005", "name": "板蓝根颗粒", "category": "药品", "unit_price": 6.80},
    # 诊疗
    {"code": "002001", "name": "腹部B超检查", "category": "诊疗", "unit_price": 120.00},
    {"code": "002002", "name": "血常规检验", "category": "诊疗", "unit_price": 25.00},
    {"code": "002003", "name": "CT头部扫描", "category": "诊疗", "unit_price": 350.00},
    {"code": "002004", "name": "心电图检查", "category": "诊疗", "unit_price": 45.00},
    {"code": "002005", "name": "尿常规检验", "category": "诊疗", "unit_price": 18.00},
    # 服务
    {"code": "003001", "name": "普通病房床位费", "category": "服务", "unit_price": 40.00},
    {"code": "003002", "name": "一级护理", "category": "服务", "unit_price": 60.00},
    {"code": "003003", "name": "静脉输液", "category": "服务", "unit_price": 8.00},
    {"code": "003004", "name": "急诊观察费", "category": "服务", "unit_price": 30.00},
]

PATIENTS = [
    {"id": "P001", "name": "张三"},
    {"id": "P002", "name": "李四"},
    {"id": "P003", "name": "王五"},
    {"id": "P004", "name": "赵六"},
    {"id": "P005", "name": "孙七"},
    {"id": "P006", "name": "周八"},
    {"id": "P007", "name": "吴九"},
    {"id": "P008", "name": "郑十"},
    {"id": "P009", "name": "钱一"},
    {"id": "P010", "name": "陈二"},
]

DEPARTMENTS = ["内科", "外科", "儿科", "妇科", "骨科", "眼科", "耳鼻喉科", "皮肤科", "中医科"]
OPERATORS = ["护士A", "护士B", "医生C", "医生D", "收费员E"]


def generate_record_id(prefix: str, index: int) -> str:
    """生成记录ID"""
    return f"{prefix}{datetime.now().strftime('%Y%m%d')}{index:04d}"


def generate_visit_id(patient_id: str, index: int) -> str:
    """生成就诊ID"""
    return f"V{patient_id[1:]}{datetime.now().strftime('%m%d')}{index:02d}"


def generate_his_settlements(count: int = 100, date: datetime = None) -> List[dict]:
    """生成模拟HIS结算数据"""
    if date is None:
        date = datetime.now()

    records = []
    for i in range(count):
        patient = random.choice(PATIENTS)
        item = random.choice(ITEMS)
        quantity = random.randint(1, 10)
        total_amount = round(item["unit_price"] * quantity, 2)
        billing_time = date - timedelta(hours=random.randint(0, 23))

        record = {
            "record_id": generate_record_id("HIS", i + 1),
            "patient_id": patient["id"],
            "patient_name": patient["name"],
            "visit_id": generate_visit_id(patient["id"], i + 1),
            "item_code": item["code"],
            "item_name": item["name"],
            "category": item["category"],
            "quantity": quantity,
            "unit_price": item["unit_price"],
            "total_amount": total_amount,
            "billing_time": billing_time.strftime("%Y-%m-%d %H:%M:%S"),
            "operator": random.choice(OPERATORS),
            "department": random.choice(DEPARTMENTS)
        }
        records.append(record)

    return records


def generate_medical_insurance_returns(his_records: List[dict], error_rate: float = 0.15) -> List[dict]:
    """生成模拟医保返回数据

    Args:
        his_records: HIS记录列表
        error_rate: 差异率 (0.0-1.0)
    """
    records = []

    for i, his_record in enumerate(his_records):
        should_have_record = random.random() > error_rate

        if should_have_record:
            quantity_diff = 0
            amount_diff = 0

            if random.random() < error_rate:
                error_type = random.choice(["quantity", "amount", "both"])
                if error_type == "quantity":
                    quantity_diff = random.choice([-1, 1, -2, 2])
                elif error_type == "amount":
                    amount_diff = round(random.uniform(-10, 10), 2)
                else:
                    quantity_diff = random.choice([-1, 1])
                    amount_diff = round(random.uniform(-5, 5), 2)

            record = {
                "record_id": f"INS{his_record['record_id'][3:]}",
                "patient_id": his_record["patient_id"],
                "patient_name": his_record["patient_name"],
                "visit_id": his_record["visit_id"],
                "item_code": his_record["item_code"],
                "item_name": his_record["item_name"],
                "category": his_record["category"],
                "quantity": his_record["quantity"] + quantity_diff,
                "unit_price": his_record["unit_price"],
                "total_amount": round(his_record["total_amount"] + amount_diff, 2),
                "settlement_time": his_record["billing_time"],
                "insurance_payment": round(his_record["total_amount"] * 0.7, 2),
                "self_payment": round(his_record["total_amount"] * 0.3, 2)
            }
        else:
            record = {
                "record_id": f"INS{his_record['record_id'][3:]}",
                "patient_id": his_record["patient_id"],
                "patient_name": his_record["patient_name"],
                "visit_id": his_record["visit_id"],
                "item_code": his_record["item_code"],
                "item_name": his_record["item_name"],
                "category": his_record["category"],
                "quantity": 0,
                "unit_price": 0,
                "total_amount": 0,
                "settlement_time": his_record["billing_time"],
                "insurance_payment": 0,
                "self_payment": 0
            }

        records.append(record)

    return records


def write_csv(filename: str, records: List[dict]) -> None:
    """写入CSV文件"""
    if not records:
        return

    Path(filename).parent.mkdir(parents=True, exist_ok=True)

    with open(filename, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='生成示例对账数据')
    parser.add_argument('--count', type=int, default=100, help='记录数量')
    parser.add_argument('--output-dir', type=str, default='data', help='输出目录')
    parser.add_argument('--error-rate', type=float, default=0.15, help='差异率')

    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"生成 {args.count} 条模拟数据...")

    his_records = generate_his_settlements(args.count)
    write_csv(output_dir / 'his_settlements.csv', his_records)
    print(f"已生成: {output_dir / 'his_settlements.csv'}")

    insurance_records = generate_medical_insurance_returns(his_records, args.error_rate)
    write_csv(output_dir / 'medical_insurance_return.csv', insurance_records)
    print(f"已生成: {output_dir / 'medical_insurance_return.csv'}")

    print(f"\n统计信息:")
    print(f"  HIS记录数: {len(his_records)}")

    amount_diffs = sum(1 for ins in insurance_records
                      if ins['total_amount'] != his_records[insurance_records.index(ins)]['total_amount']
                      if ins['record_id'] == f"INS{his_records[insurance_records.index(ins)]['record_id'][3:]}")
    print(f"  医保记录数: {len(insurance_records)}")
    print(f"  差异记录数: {amount_diffs}")


if __name__ == '__main__':
    main()