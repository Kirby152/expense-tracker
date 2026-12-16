# Expense Tracker Service (DevOps)

Сервис учёта домашних расходов и бюджетирования.

## Стек
- Python 3.12 + FastAPI
- PostgreSQL 16
- SQLAlchemy
- RabbitMQ (брокер сообщений)
- Worker (асинхронная проверка бюджета)
- Docker / Docker Compose
- GitHub Actions (CI)
- Kubernetes манифесты (k8s/)
- Ansible плейбук (ansible/)

## Запуск
```bash
docker compose up -d --build
