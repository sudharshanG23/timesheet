from app.database import SessionLocal
from app.models.user import User
from app.utils.security import get_password_hash

db = SessionLocal()
user = db.query(User).filter(User.email == "admin@lightidea.com").first()
if user:
    user.password = get_password_hash("Light@123")
    db.commit()
    print("Password updated successfully.")
else:
    print("User not found.")
