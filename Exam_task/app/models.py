from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

# ---------- Таблица книг ----------

class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False)
    short_description = db.Column(db.String, nullable=False)
    year = db.Column(db.Date, nullable=False)
    publishing_house = db.Column(db.String, nullable=False)
    author = db.Column(db.String, nullable=False)
    volume = db.Column(db.Integer, nullable=False) # volume обозначает количество страниц в книге
    genres = db.Column(db.String, nullable=False)

    cover = db.relationship("Cover", back_populates="book_obj", cascade="all, delete-orphan")


# ---------- Таблица обложек для каждой книги ----------

class Cover(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name_file = db.Column(db.String, nullable=False)
    MIME_type = db.Column(db.String, nullable=False) #Тип переданного файла, разрешена png и jpeg
    MD5_hash = db.Column(db.String, nullable=False)
    
    book_obj = db.relationship("Book", back_populates="cover")
    book = db.Column(db.Integer, db.ForeignKey("book.id"), nullable=False) # Обложка связана с книгой по id


# ---------- Таблица рецензий на книгу от аутентифицированных пользователей ----------

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    grade = db.Column(db.Integer, nullable=False)
    text = db.Column(db.String, nullable=False)
    date_addition = db.Column(db.DateTime, default=datetime.now, nullable=False)

    book = db.Column(db.Integer, db.ForeignKey("book.id"), nullable=False)
    user = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

# ---------- Таблица статуса рецензий на книгу ----------

class Status_review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    status_review = db.Column(db.String, nullable=False) # "in_process" - на рассмотрении, "rejected" - отклонена, "accepted" - принята

    status = db.Column(db.Integer, db.ForeignKey("review.id"), nullable=False) # Внешний ключ, связывающий Status_review с Review




# ---------- Таблица пользователей ----------

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True) 
    login = db.Column(db.String, nullable=False) 
    hash_password = db.Column(db.String, nullable=False) 
    surname = db.Column(db.String, nullable=False) 
    name = db.Column(db.String, nullable=False) 
    patronymic = db.Column(db.String, nullable=True) 

    role = db.Column(db.Integer, db.ForeignKey("user_role.id"), nullable=False)

    user_role = db.relationship("User_role", back_populates="user")

# ---------- Таблица ролей пользователей ----------

class User_role(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False)
    description = db.Column(db.String)

    user = db.relationship("User", back_populates="user_role")

class Genres(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False, unique=True)

    

# Администратор (суперпользователь, 
# имеет полный доступ к системе, 
# в том числе к созданию и удалению книг)

# Модератор (может редактировать данные книг 
# и производить модерацию рецензий)

# Пользователь (может оставлять рецензии)

# Неаутентифицированный пользователь - может только
# обращаться только к главной странице, 
# странице входа 
# и странице просмотра информации о книге. 
# При попытке открытия других страниц 
# должна происходить переадресация на страницу входа 
# с выводом flash-сообщения 
# «Для выполнения данного действия необходимо пройти процедуру аутентификации».