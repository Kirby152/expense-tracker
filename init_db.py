from database import engine, SessionLocal
from models import Base, Category, User

def init_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    # Создаём пользователя по умолчанию, если нет
    if not db.query(User).filter_by(username="demo").first():
        db.add(User(username="demo"))
    # Базовые категории
    default_categories = ["food", "transport", "housing", "entertainment", "other"]
    for name in default_categories:
        if not db.query(Category).filter_by(name=name).first():
            db.add(Category(name=name))
    db.commit()
    db.close()
    print("DB initialized")

if __name__ == "__main__":
    init_db()
