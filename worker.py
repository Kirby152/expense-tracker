import pika, json, os, time
import psycopg2
from datetime import date

RABBIT_HOST = os.getenv("RABBIT_HOST", "rabbitmq")
DB_HOST = os.getenv("DB_HOST", "db")
DB_NAME = os.getenv("DB_NAME", "expenses")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "postgres")

def get_db():
    return psycopg2.connect(host=DB_HOST, dbname=DB_NAME, user=DB_USER, password=DB_PASS)

def callback(ch, method, properties, body):
    data = json.loads(body)
    print(f"Received event: {data}")

    conn = get_db()
    cur = conn.cursor()

    user_id = data["user_id"]
    category_id = data["category_id"]
    today = date.today()
    month_start = today.replace(day=1)

    cur.execute("""
        SELECT COALESCE(SUM(amount), 0) FROM expenses
        WHERE user_id = %s AND category_id = %s AND spent_at >= %s
    """, (user_id, category_id, month_start))
    spent = float(cur.fetchone()[0])

    cur.execute("""
        SELECT limit_amount FROM budgets
        WHERE user_id = %s AND category_id = %s AND month = %s
    """, (user_id, category_id, month_start))
    row = cur.fetchone()

    if row:
        limit = float(row[0])
        print(f"Budget check: user={user_id}, category={category_id}, spent={spent}, limit={limit}")
        if spent > limit:
            print(f"!!! OVER BUDGET: user={user_id}, category={category_id}, spent={spent}, limit={limit}")
        else:
            print(f"OK: remaining={limit - spent}")
    else:
        print("No budget set for this category/month")

    cur.close()
    conn.close()
    ch.basic_ack(delivery_tag=method.delivery_tag)

# Ждём RabbitMQ (до 30 секунд)
connection = None
for i in range(30):
    try:
        connection = pika.BlockingConnection(pika.ConnectionParameters(RABBIT_HOST))
        print("Connected to RabbitMQ")
        break
    except Exception as e:
        print(f"Waiting for RabbitMQ... ({i+1}/30)")
        time.sleep(1)

if connection is None:
    raise Exception("RabbitMQ not available")

channel = connection.channel()
channel.queue_declare(queue='expense_events', durable=True)
channel.basic_consume(queue='expense_events', on_message_callback=callback)

print("Worker started, waiting for messages...")
channel.start_consuming()
