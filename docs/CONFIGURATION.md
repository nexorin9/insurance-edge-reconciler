# 配置说明

## 目录结构

```
insurance-edge-reconciler/
├── config/                 # 配置目录
│   ├── db_config.yaml     # 数据库配置
│   ├── alerter_config.yaml # 告警配置
│   └── rules_sample.json  # 医保规则示例
├── data/                  # 数据目录
│   ├── his_settlements.csv
│   ├── medical_insurance_return.csv
│   └── reconciler_cache.db
├── logs/                  # 日志目录
├── src/                   # 源代码
├── tests/                 # 测试
└── tools/                 # 工具脚本
```

## 数据库配置 (db_config.yaml)

### MySQL配置

```yaml
mysql:
  host: "localhost"
  port: 3306
  user: "his_user"
  password: "your_password"
  database: "his"
  charset: "utf8mb4"
  settlement_table: "his_settlements"
  insurance_table: "insurance_returns"
```

### PostgreSQL配置

```yaml
postgresql:
  host: "localhost"
  port: 5432
  user: "postgres"
  password: "your_password"
  database: "his"
```

### SQL Server配置

```yaml
sqlserver:
  host: "localhost"
  port: 1433
  user: "sa"
  password: "your_password"
  database: "his"
```

### SQLite配置

```yaml
sqlite:
  db_path: "data/reconciler_cache.db"
```

## 告警配置 (alerter_config.yaml)

### 文件日志告警

```yaml
file_logger:
  enabled: true
  file_path: "logs/reconciliation.log"
  level: "INFO"
  max_bytes: 10485760  # 10MB
  backup_count: 5
```

### 邮件告警

```yaml
email:
  enabled: true
  smtp_host: "smtp.example.com"
  smtp_port: 465
  smtp_ssl: true
  smtp_user: "alarm@example.com"
  smtp_password: "your_password"
  from_addr: "alarm@example.com"
  to_addrs:
    - "admin@example.com"
  subject_prefix: "[医保对账告警]"
  threshold_count: 10  # 超过10个差异时发送邮件
```

### Webhook告警

```yaml
webhook:
  enabled: true
  url: "http://your-webhook-endpoint.com/api/alert"
  method: "POST"
  headers:
    Authorization: "Bearer your_token"
  timeout: 10
  threshold_count: 5
```

### SYSLOG告警

```yaml
syslog:
  enabled: true
  host: "syslog.example.com"
  port: 514
  protocol: "UDP"
  facility: "local0"
  threshold_count: 20
```

## 规则配置 (rules_sample.json)

### 规则结构

```json
{
  "rule_id": "R001",
  "item_code": "001001",
  "item_name": "阿莫西林胶囊",
  "category": "药品",
  "unit_price": 5.50,
  "is_authorised": true,
  "priority": 1,
  "usage_limit": {
    "condition_code": "UL001",
    "condition_name": "抗生素使用限制",
    "description": "需提供细菌感染诊断",
    "max_quantity": 100,
    "max_amount": 550.00,
    "requires_diagnosis": true,
    "diagnosis_codes": ["A49", "J06", "J18"]
  },
  "remarks": "限二级以上医院使用"
}
```

### 规则类别

- `药品`: 西药、中成药、中药饮片
- `诊疗`: 检验、检查、手术、麻醉等
- `服务`: 床位、护理、膳食等
- `医用材料`: 植入物、一次性材料等

## 环境变量

支持在配置文件中使用环境变量引用：

```yaml
mysql:
  password: "${MYSQL_PASSWORD}"
```

环境变量格式：`${ENV_VAR_NAME}`