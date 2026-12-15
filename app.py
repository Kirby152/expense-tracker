from fastapi import FastAPI
from pydantic import BaseModel
from typing import List

app = FastAPI()
expenses = []

class Expense(BaseModel):
    amount: float
    category: str

@app.post("/expenses")
def add_expense(expense: Expense):
    expenses.append(expense.dict())
    return {"status": "ok", "total": len(expenses)}

@app.get("/expenses")
def get_expenses() -> List[Expense]:
    return expenses
