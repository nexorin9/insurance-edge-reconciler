# Insurance Edge Reconciler (Medical Insurance Reconciliation Edge Pre-Check Node)

## Project Overview

Medical Insurance Reconciliation Edge Pre-Check Node — A lightweight reconciliation engine deployed on the HIS front-end machine, enabling local pre-reconciliation of daily settlements without external network access. Instantly alerts on discrepancies, transforming passive post-reconciliation into proactive pre-checking.

## Core Features

- **Local Pre-Reconciliation**: Runs on HIS front-end machine, data stays within the hospital
- **Multi-Database Support**: MySQL, PostgreSQL, SQL Server, SQLite
- **Multi-Format Reports**: Text, CSV, HTML, JSON
- **Multi-Channel Alerts**: File logs, Email, Webhook, SYSLOG
- **Scheduled Tasks**: Supports daily scheduled reconciliation
- **Rule Engine**: Supports configuration of the three major medical insurance catalogs

## Project Structure

```
insurance-edge-reconciler/
├── src/                    # Source code
│   ├── adapter.py         # Data adapter layer
│   ├── rules.py           # Rule configuration layer
│   ├── rules_matcher.py   # Rule matching engine
│   ├── engine.py          # Reconciliation engine
│   ├── alerter.py         # Alert layer
│   ├── reporter.py        # Report generator
│   ├── config_loader.py   # Configuration loader
│   ├── scheduler.py       # Scheduled tasks
│   └── cli.py             # CLI entry point
├── config/                 # Configuration files
│   ├── db_config.yaml     # Database configuration
│   ├── alerter_config.yaml # Alert configuration
│   └── rules_sample.json  # Medical insurance rules sample
├── data/                  # Data directory
├── logs/                  # Log directory
├── tests/                 # Tests
├── tools/                 # Utility scripts
├── docs/                  # Documentation
├── requirements.txt       # Python dependencies
├── Dockerfile            # Docker configuration
└── docker-compose.yml    # Docker Compose configuration
```

## Quick Start

### Installation

```bash
pip install -r requirements.txt
```

### Generate Sample Data

```bash
python tools/generate_sample_data.py --count 100 --error-rate 0.15
```

### Run Reconciliation

```bash
python -m insurance_edge_reconciler reconcile --db-type sqlite
```

### CLI Help

```bash
python -m insurance_edge_reconciler --help
python -m insurance_edge_reconciler reconcile --help
```

## Run with Docker

```bash
# Build and start
docker-compose up -d

# Run reconciliation only
docker run --rm -v ./data:/app/data insurance-edge-reconciler reconcile --db-type sqlite
```

## Configuration

See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for detailed configuration.

### Database Configuration

Edit `config/db_config.yaml` to configure database connection.

### Alert Configuration

Edit `config/alerter_config.yaml` to configure alert channels and thresholds.

## Output Example

```
============================================================
Medical Insurance Reconciliation Report
============================================================
Run ID: RUN-A1B2C3D4
Reconciliation Time: 2024-01-15 10:30:00
Time Range: 2024-01-15 00:00:00 - 2024-01-15 23:59:59

【Summary】
  HIS Records: 100
  Insurance Records: 100
  Matched Records: 85
  Discrepancies: 15
  Duration: 0.23s
```

## Development

### Run Tests

```bash
pytest tests/ -v
```

### Project Dependencies

- Python 3.10+
- rich (Terminal output beautification)
- PyYAML (Configuration file parsing)
- click (CLI framework)
- jinja2 (HTML templates)
- apscheduler (Scheduled tasks)
- sqlalchemy (Database ORM)

## Applicable Scenarios

- **IT Department**: Front-end machine local deployment, no external network exposure required
- **Medical Insurance Office**: Daily automatic pre-reconciliation, detect issues in advance
- **Quality Control/Operations**: Discrepancy attribution analysis, generate handling suggestions

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
