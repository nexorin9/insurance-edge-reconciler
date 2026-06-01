# 快速开始

## 环境要求

- Python 3.10+
- pip

## 安装

```bash
# 克隆项目
git clone <repo-url>
cd insurance-edge-reconciler

# 安装依赖
pip install -r requirements.txt
```

## 快速使用

### 1. 生成示例数据

```bash
python tools/generate_sample_data.py --count 100 --error-rate 0.15
```

### 2. 执行对账

```bash
# 使用SQLite（默认，无需配置数据库）
python -m insurance_edge_reconciler reconcile --db-type sqlite

# 使用MySQL
python -m insurance_edge_reconciler reconcile --db-type mysql --rules config/rules_sample.json

# 输出CSV报告
python -m insurance_edge_reconciler reconcile --format csv --output reconciliation_report.csv

# 输出HTML报告
python -m insurance_edge_reconciler reconcile --format html --output reconciliation_report.html

# 启用文件日志告警
python -m insurance_edge_reconciler reconcile --alert file_logger --verbose
```

### 3. 查看帮助

```bash
python -m insurance_edge_reconciler --help
python -m insurance_edge_reconciler reconcile --help
```

## 使用Docker运行

```bash
# 构建镜像
docker build -t insurance-edge-reconciler .

# 运行对账
docker run --rm -v ./data:/app/data -v ./logs:/app/logs insurance-edge-reconciler reconcile --db-type sqlite

# 使用docker-compose启动完整环境
docker-compose up -d
```

## 配置说明

### 数据库配置

编辑 `config/db_config.yaml`：

```yaml
mysql:
  host: "localhost"
  port: 3306
  user: "his_user"
  password: "your_password"
  database: "his"
```

### 告警配置

编辑 `config/alerter_config.yaml`：

```yaml
file_logger:
  enabled: true
  file_path: "logs/reconciliation.log"

email:
  enabled: true
  smtp_host: "smtp.example.com"
  smtp_port: 465
  smtp_user: "alarm@example.com"
  smtp_password: "your_password"
  to_addrs:
    - "admin@example.com"
```

## 输出示例

```
============================================================
医保对账报告
============================================================
运行ID: RUN-A1B2C3D4
对账时间: 2024-01-15 10:30:00
时间范围: 2024-01-15 00:00:00 - 2024-01-15 23:59:59

【统计摘要】
  HIS记录数: 100
  医保记录数: 100
  匹配记录数: 85
  差异数量: 15
  耗时: 0.23秒

【差异明细】
------------------------------------------------------------
序号 患者     项目名称        HIS金额    医保金额    差异       类型
------------------------------------------------------------
1   张三     阿莫西林胶囊    55.00      49.50      5.50      金额差异
2   李四     腹部B超检查     120.00     115.00     5.00      金额差异
...
------------------------------------------------------------
```