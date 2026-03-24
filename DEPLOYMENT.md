# 生产环境部署指南

本文档描述企业微信智能运维助手系统的生产环境部署流程。

## 目录

- [环境准备](#环境准备)
- [Docker部署](#docker部署)
- [Kubernetes部署](#kubernetes部署)
- [传统部署](#传统部署)
- [配置管理](#配置管理)
- [监控与日志](#监控与日志)
- [故障排查](#故障排查)

## 环境准备

### 系统要求

- **操作系统**: Linux (推荐 Ubuntu 20.04+ / CentOS 7+)
- **Python**: 3.8+
- **MySQL**: 5.7+ / 8.0+
- **内存**: 最低 2GB，推荐 4GB+
- **磁盘**: 最低 10GB 可用空间

### 依赖软件

```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv mysql-client

# CentOS/RHEL
sudo yum install -y python3 python3-pip mysql
```

## Docker部署

### 1. 创建Dockerfile

```dockerfile
FROM python:3.9-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    default-libmysqlclient-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目文件
COPY . .

# 创建必要的目录
RUN mkdir -p logs services/data static

# 暴露端口
EXPOSE 8080 8003 8004

# 启动命令
CMD ["python", "run_server.py"]
```

### 2. 创建docker-compose.yml

```yaml
version: '3.8'

services:
  envom-web:
    build: .
    container_name: envom-web
    ports:
      - "8080:8080"
    environment:
      - DB_HOST=mysql
      - DB_PORT=3306
      - DB_USER=root
      - DB_PASSWORD=${DB_PASSWORD}
      - DB_NAME=envom
    volumes:
      - ./logs:/app/logs
      - ./services/data:/app/services/data
    depends_on:
      - mysql
    restart: unless-stopped

  envom-scheduler:
    build: .
    container_name: envom-scheduler
    command: python chat_scheduler.py
    environment:
      - DB_HOST=mysql
      - DB_PORT=3306
      - DB_USER=root
      - DB_PASSWORD=${DB_PASSWORD}
      - DB_NAME=envom
    volumes:
      - ./logs:/app/logs
      - ./services/data:/app/services/data
    depends_on:
      - mysql
    restart: unless-stopped

  mysql:
    image: mysql:8.0
    container_name: envom-mysql
    environment:
      - MYSQL_ROOT_PASSWORD=${DB_PASSWORD}
      - MYSQL_DATABASE=envom
    volumes:
      - mysql-data:/var/lib/mysql
    ports:
      - "3306:3306"
    restart: unless-stopped

volumes:
  mysql-data:
```

### 3. 启动服务

```bash
# 构建并启动
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

## Kubernetes部署

### 1. 创建命名空间

```yaml
# namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: envom
```

### 2. 创建ConfigMap

```yaml
# configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: envom-config
  namespace: envom
data:
  DB_HOST: "mysql-service"
  DB_PORT: "3306"
  DB_NAME: "envom"
  LOG_LEVEL: "INFO"
```

### 3. 创建Secret

```yaml
# secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: envom-secret
  namespace: envom
type: Opaque
stringData:
  DB_PASSWORD: "your_password"
  WECHAT_CORP_SECRET: "your_corp_secret"
```

### 4. 部署应用

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: envom-web
  namespace: envom
spec:
  replicas: 2
  selector:
    matchLabels:
      app: envom-web
  template:
    metadata:
      labels:
        app: envom-web
    spec:
      containers:
      - name: envom-web
        image: envom:latest
        ports:
        - containerPort: 8080
          name: http
        env:
        - name: DB_HOST
          valueFrom:
            configMapKeyRef:
              name: envom-config
              key: DB_HOST
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: envom-secret
              key: DB_PASSWORD
        livenessProbe:
          httpGet:
            path: /live
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8080
          initialDelaySeconds: 5
          periodSeconds: 5
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
```

### 5. 创建服务

```yaml
# service.yaml
apiVersion: v1
kind: Service
metadata:
  name: envom-web-service
  namespace: envom
spec:
  selector:
    app: envom-web
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8080
  type: LoadBalancer
```

### 6. 部署

```bash
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f secret.yaml
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
```

## 传统部署

### 1. 创建虚拟环境

```bash
cd /opt/envom
python3 -m venv venv
source venv/bin/activate
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置环境变量

```bash
cp .env.example .env
vim .env  # 编辑配置
```

### 4. 创建Systemd服务

```ini
# /etc/systemd/system/envom-web.service
[Unit]
Description=Envom Web Server
After=network.target mysql.service

[Service]
Type=simple
User=envom
WorkingDirectory=/opt/envom
Environment="PATH=/opt/envom/venv/bin"
ExecStart=/opt/envom/venv/bin/python web_server.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```ini
# /etc/systemd/system/envom-scheduler.service
[Unit]
Description=Envom Scheduler
After=network.target mysql.service

[Service]
Type=simple
User=envom
WorkingDirectory=/opt/envom
Environment="PATH=/opt/envom/venv/bin"
ExecStart=/opt/envom/venv/bin/python chat_scheduler.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### 5. 启动服务

```bash
sudo systemctl daemon-reload
sudo systemctl enable envom-web
sudo systemctl enable envom-scheduler
sudo systemctl start envom-web
sudo systemctl start envom-scheduler
```

## 配置管理

### 生产环境配置

```bash
# .env.production
DEBUG=False
SECRET_KEY=your-very-secret-key-here

# 数据库连接池
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
DB_POOL_RECYCLE=3600

# SSH连接池
SSH_CONNECT_TIMEOUT=15
SSH_COMMAND_TIMEOUT=30

# 日志配置
LOG_LEVEL=INFO
LOG_MAX_BYTES=10485760  # 10MB
LOG_BACKUP_COUNT=10
```

### 安全加固

1. **修改默认密码**
```bash
# 生成随机密钥
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. **配置防火墙**
```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp
sudo ufw enable
```

3. **配置SSL/TLS**
```bash
# 使用Let's Encrypt
sudo apt-get install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

## 监控与日志

### 日志位置

- **应用日志**: `/opt/envom/logs/app.log`
- **错误日志**: `/opt/envom/logs/error.log`
- **访问日志**: `/opt/envom/logs/access.log`

### 日志轮转

```bash
# /etc/logrotate.d/envom
/opt/envom/logs/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 0640 envom envom
    sharedscripts
    postrotate
        systemctl reload envom-web > /dev/null 2>&1 || true
    endscript
}
```

### 监控指标

系统提供以下监控端点：

- `/health` - 健康检查
- `/metrics` - Prometheus指标（可选）

## 故障排查

### 常见问题

1. **数据库连接失败**
```bash
# 检查数据库状态
sudo systemctl status mysql

# 测试连接
mysql -h localhost -u root -p

# 查看日志
tail -f /opt/envom/logs/error.log
```

2. **SSH连接失败**
```bash
# 测试SSH连接
ssh root@target-server

# 检查SSH配置
cat .env | grep SSH
```

3. **内存不足**
```bash
# 检查系统资源
free -h

# 重启服务
sudo systemctl restart envom-web
```

### 性能优化

1. **数据库优化**
```sql
-- 创建索引
CREATE INDEX idx_performance_metrics_time ON howso_server_performance_metrics(collect_time);
CREATE INDEX idx_performance_metrics_ip ON howso_server_performance_metrics(ip);
```

2. **连接池调优**
```python
# config/settings.py
DB_POOL_SIZE = 20  # 增加连接池大小
DB_MAX_OVERFLOW = 40
```

3. **异步并发调优**
```python
# async_ssh_client.py
pool = AsyncSSHPool(max_workers=20)  # 增加并发数
```

## 备份与恢复

### 数据库备份

```bash
#!/bin/bash
# backup.sh
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backup/mysql"
mysqldump -u root -p${DB_PASSWORD} envom > ${BACKUP_DIR}/envom_${DATE}.sql
# 保留最近7天的备份
find ${BACKUP_DIR} -name "envom_*.sql" -mtime +7 -delete
```

### 配置备份

```bash
# 备份配置文件
tar -czf envom-config-$(date +%Y%m%d).tar.gz .env config/
```

## 更新升级

### 滚动更新

```bash
# 1. 备份当前版本
cp -r /opt/envom /opt/envom.backup

# 2. 拉取新代码
git pull origin main

# 3. 更新依赖
source venv/bin/activate
pip install -r requirements.txt

# 4. 重启服务
sudo systemctl restart envom-web
sudo systemctl restart envom-scheduler
```

### 数据库迁移

```bash
# 执行迁移脚本
python migrate.py
```

---

**文档版本**: 1.0
**最后更新**: 2024-03-24
