FROM python:3.10-slim

LABEL maintainer="insurance-reconciler"
LABEL description="医保对账边缘预检节点"

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    libssl-dev \
    libmariadb-dev \
    && rm -rf /var/lib/apt/lists/*

# 复制项目文件
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 创建数据目录
RUN mkdir -p data logs

# 设置入口点
ENTRYPOINT ["python", "-m", "insurance_edge_reconciler"]
CMD ["--help"]