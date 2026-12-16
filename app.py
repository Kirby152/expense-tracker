from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from datetime import date
from sqlalchemy.orm import Session
from database import SessionLocal, engine, Base
from models import User, Category, Expense, Budget
from sqlalchemy import func
import os
import json
import pika

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Expense Tracker Service")

RABBIT_HOST = os.getenv("RABBIT_HOST", "rabbitmq")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def publish_expense_event(expense_id: int, user_id: int, category_id: int, amount: float):
    try:
        connection = pika.BlockingConnection(pika.ConnectionParameters(RABBIT_HOST))
        channel = connection.channel()
        channel.queue_declare(queue='expense_events', durable=True)
        message = {
            "expense_id": expense_id,
            "user_id": user_id,
            "category_id": category_id,
            "amount": amount
        }
        channel.basic_publish(
            exchange='',
            routing_key='expense_events',
            body=json.dumps(message),
            properties=pika.BasicProperties(delivery_mode=2)
        )
        connection.close()
    except Exception as e:
        print(f"Failed to publish event: {e}")

# --- Схемы ---
class CategoryCreate(BaseModel):
    name: str

class ExpenseCreate(BaseModel):
    amount: float
    category_id: int
    user_id: int
    spent_at: Optional[date] = None
    comment: Optional[str] = None

class BudgetCreate(BaseModel):
    user_id: int
    category_id: int
    month: date
    limit_amount: float

# --- Категории ---
@app.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    return db.query(Category).all()

@app.post("/categories")
def create_category(cat: CategoryCreate, db: Session = Depends(get_db)):
    if db.query(Category).filter_by(name=cat.name).first():
        raise HTTPException(status_code=400, detail="Category already exists")
    c = Category(name=cat.name)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c

# --- Расходы ---
@app.get("/expenses")
def list_expenses(db: Session = Depends(get_db)):
    return db.query(Expense).all()

@app.post("/expenses")
def add_expense(exp: ExpenseCreate, db: Session = Depends(get_db)):
    e = Expense(
        amount=exp.amount,
        category_id=exp.category_id,
        user_id=exp.user_id,
        spent_at=exp.spent_at or date.today(),
        comment=exp.comment
    )
    db.add(e)
    db.commit()
    db.refresh(e)
    publish_expense_event(e.id, e.user_id, e.category_id, float(e.amount))
    return e

# --- Бюджеты ---
@app.post("/budgets")
def set_budget(b: BudgetCreate, db: Session = Depends(get_db)):
    existing = db.query(Budget).filter_by(
        user_id=b.user_id, category_id=b.category_id, month=b.month
    ).first()
    if existing:
        existing.limit_amount = b.limit_amount
    else:
        db.add(Budget(**b.dict()))
    db.commit()
    return {"status": "ok"}

# --- Аналитика ---
@app.get("/analytics/summary")
def summary(user_id: int, month: str, db: Session = Depends(get_db)):
    start = date.fromisoformat(f"{month}-01")
    if start.month == 12:
        end = date(start.year + 1, 1, 1)
    else:
        end = date(start.year, start.month + 1, 1)

    total = db.query(func.coalesce(func.sum(Expense.amount), 0)).filter(
        Expense.user_id == user_id,
        Expense.spent_at >= start,
        Expense.spent_at < end
    ).scalar()

    budgets = db.query(Budget).filter_by(user_id=user_id, month=start).all()
    budget_info = []
    for b in budgets:
        spent = db.query(func.coalesce(func.sum(Expense.amount), 0)).filter(
            Expense.user_id == user_id,
            Expense.category_id == b.category_id,
            Expense.spent_at >= start,
            Expense.spent_at < end
        ).scalar()
        budget_info.append({
            "category_id": b.category_id,
            "limit": float(b.limit_amount),
            "spent": float(spent),
            "remaining": float(b.limit_amount) - float(spent),
            "over_budget": spent > b.limit_amount
        })

    return {"month": month, "total_spent": float(total), "budgets": budget_info}
