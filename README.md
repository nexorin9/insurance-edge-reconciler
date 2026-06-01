# Insurance Edge Reconciler（医保对账边缘预检节点）

## 项目简介

医保对账边缘预检节点 — 在 HIS 前置机部署轻量级对账引擎，无需外网即可对当天结算做本地预对账，发现差异立即告警，将事后被动对账变事前主动预检。

## 核心功能

- **本地预对账**：在HIS前置机运行，数据不出医院
- **多数据库支持**：MySQL、PostgreSQL、SQL Server、SQLite
- **多格式报表**：Text、CSV、HTML、JSON
- **多通道告警**：文件日志、邮件、Webhook、SYSLOG
- **定时任务**：支持每日定时对账
- **规则引擎**：支持医保三大目录规则配置

## 项目结构

```
insurance-edge-reconciler/
├── src/                    # 源代码
│   ├── adapter.py         # 数据适配层
│   ├── rules.py           # 规则配置层
│   ├── rules_matcher.py   # 规则匹配引擎
│   ├── engine.py          # 对账引擎
│   ├── alerter.py         # 告警层
│   ├── reporter.py        # 报表生成器
│   ├── config_loader.py   # 配置加载器
│   ├── scheduler.py       # 定时任务
│   └── cli.py             # CLI入口
├── config/                 # 配置文件
│   ├── db_config.yaml     # 数据库配置
│   ├── alerter_config.yaml # 告警配置
│   └── rules_sample.json  # 医保规则示例
├── data/                  # 数据目录
├── logs/                  # 日志目录
├── tests/                 # 测试
├── tools/                 # 工具脚本
├── docs/                  # 文档
├── requirements.txt       # Python依赖
├── Dockerfile            # Docker配置
└── docker-compose.yml    # Docker Compose配置
```

## 快速开始

### 安装

```bash
pip install -r requirements.txt
```

### 生成示例数据

```bash
python tools/generate_sample_data.py --count 100 --error-rate 0.15
```

### 执行对账

```bash
python -m insurance_edge_reconciler reconcile --db-type sqlite
```

### CLI帮助

```bash
python -m insurance_edge_reconciler --help
python -m insurance_edge_reconciler reconcile --help
```

## 使用Docker运行

```bash
# 构建并启动
docker-compose up -d

# 仅运行对账
docker run --rm -v ./data:/app/data insurance-edge-reconciler reconcile --db-type sqlite
```

## 配置说明

详细配置说明请参阅 [docs/CONFIGURATION.md](docs/CONFIGURATION.md)。

### 数据库配置

编辑 `config/db_config.yaml` 配置数据库连接信息。

### 告警配置

编辑 `config/alerter_config.yaml` 配置告警通道和阈值。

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
```

## 开发

### 运行测试

```bash
pytest tests/ -v
```

### 项目依赖

- Python 3.10+
- rich (终端美化输出)
- PyYAML (配置文件解析)
- click (CLI框架)
- jinja2 (HTML模板)
- apscheduler (定时任务)
- sqlalchemy (数据库ORM)

## 适用场景

- **信息科**：前置机本地部署，无需暴露外网
- **医保办**：每日自动预对账，提前发现问题
- **质控/运营**：差异归因分析，处理建议生成

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |