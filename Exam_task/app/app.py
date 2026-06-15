import random
import sqlite3
from flask import Flask, render_template, g, request, session, redirect, url_for, flash, get_flashed_messages
from flask import Flask, make_response, render_template_string
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from faker import Faker
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from datetime import datetime, timedelta
from functools import wraps
from models import db
from models import Book
from models import Cover
from models import Review
from models import Status_review
from models import User
from models import User_role
import os
import base64
import json

from flask_migrate import Migrate

import hashlib

import bleach

import markdown

# <!-- У всех пользователей используется пароль Fine12051977-->

#Санитизация с помощью Bleach
ALLOWED_TAGS = ['b', 'i', 'u', 'em', 'strong', 'p', 'br', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'a', 'code', 'pre', 'blockquote', 'hr']
ALLOWED_ATTRS = {}

app = Flask(__name__)



app.config['SECRET_KEY'] = '12345'

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///Exam.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Настройка: папка для сохранения изображений
app.config['UPLOAD_FOLDER'] = os.path.join(app.static_folder, 'uploads')

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


# Обозначаем ограничение памяти, на которое можно загружать картинки в отчёт.
app.config['MAX_FORM_MEMORY_SIZE'] = 256 * 1024 * 1024

DATABASE = "Exam.db"

db.init_app(app)

with app.app_context():
    db.create_all()





# <!-- Механизмы авторизации -->

login_manager = LoginManager() # Создаётся менеджер login_manager, который управляет всем, что связано с сессиями пользователей.
login_manager.init_app(app) # Менеджер привязывается к текущему приложению
login_manager.login_view = 'authentication'  #Обозначаем, что функция authentication отвечает за авторизацию

application = app

#Сообщение, появляющееся, если вы не прошли авторизацию
@login_manager.unauthorized_handler
def unauthorized():
    flash("Пройдите процедуру авторизации, чтобы получить доступ к странице.", "danger")
    return redirect(url_for('authentication'))

#Выход из системы
@app.route('/goout', methods=['GET', 'POST'])
def goout():
    if request.method == 'POST':
        logout_user()
        flash("Вы вышли из системы, повторно пройдите автоизацию!", "success")
        return redirect(url_for('main_page'))
    return render_template('main_pages/main_page.html', title='Авторизация')

#Функция для проверки ролей
def check_rights(*roles):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):

            # Если не удалось зайти на страницу, то об этом не будет создаваться запись в БД.
            if not current_user.is_authenticated or current_user.user_role.name not in roles:
                flash("Для выполнения данного действия необходимо пройти процедуру аутентификации.", "danger")
                return redirect(url_for('authorization'))

            # 1. Проверка авторизации
            if not current_user.is_authenticated:
                flash("Сначала войдите в систему", "danger")
                return redirect(url_for('authorization'))

            # 2. Проверка роли
            if current_user.user_role.name not in roles:
                flash("У вас недостаточно прав для выполнения данного действия.", "danger")
                return redirect(url_for('main_page'))

            # 3. Всё ок → выполняем функцию
            return f(*args, **kwargs)

        return wrapper
    return decorator

# Загрузка пользователя, если он проходил авторизацию
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Действия, выполняемые перед запросом.
# Если пользователь был зарегестрирован, 
# то его находят по id в БД и подгружают его данные в БД

@app.before_request
def before_request():
    #g.db = get_db()
    if current_user.is_authenticated:
        user_id = int(current_user.id)
    else:
        user_id = None
        
# Функция, которая отображает роль, если пользователь регистрировался или не регистрировался
def auth():
    if current_user.is_authenticated:
        user_role = User_role.query.filter_by(id = current_user.role).first()
        return user_role.name
    else:
        return "none"



# <!-- Механизмы работы всех страниц -->

# <!-- authorization.html - Страница просмотра данных о книге -->
@app.route("/authorization/", methods=['GET', 'POST'])
def authorization():
    user_role = auth()

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        remember = bool(request.form.get('remember'))
        userdata = User.query.filter_by(login=username).first()

        if (userdata):
            if (check_password_hash(userdata.hash_password, password)):
                login_user(userdata, remember=remember)

                flash(f"Вы успешно зарегестрировались на сайте!", "success")
                return redirect(url_for('main_page'))
            else:
                flash(f"Невозможно аутентифицироваться с указанными логином и паролем", "danger")
                return redirect(url_for('authorization'))
        # else:
        #     flash(f"Невозможно аутентифицироваться с указанными логином и паролем", "danger")
        #     return redirect(url_for('authorization'))


    return render_template('authorization.html', user_role=user_role)

# <!-- main_page.html - Главная страница сайта, на которую заходят все пользователи -->

@app.route("/")
def main_page():
    user_role = auth()

    page = request.args.get('page', 1, type=int)
    
    pagination = (Book.query.order_by(Book.year).paginate(
        page=page,
        per_page=10,
        error_out=False)   
    )

    books = pagination.items


    return render_template('main_page.html', user_role=user_role, books=books, pagination=pagination)



# <!-- table_review.html - Главная страница сайта, на которую заходят все пользователи -->

@app.route("/table_review/")
@check_rights("user", "moderator", "admin") 
def table_review():
    user_role = auth()

    page = request.args.get('page', 1, type=int)
    if user_role == "user":
        pagination = (db.session.query(Status_review, Review, User, Book).join(Review, Status_review.status == Review.id).join(User, User.id == Review.user).join(Book, Book.id == Review.book).filter(Review.user == current_user.id).order_by(Review.date_addition).paginate(
            page=page,
            per_page=2,
            error_out=False)   
        )
    if user_role == "moderator":
        pagination = (db.session.query(Status_review, Review, User, Book).join(Review, Status_review.status == Review.id).join(User, User.id == Review.user).join(Book, Book.id == Review.book).filter(Status_review.status_review == "in_process").order_by(Review.date_addition).paginate(
            page=page,
            per_page=2,
            error_out=False)   
        )
    if user_role == "admin":
        pagination = (db.session.query(Status_review, Review, User, Book).join(Review, Status_review.status == Review.id).join(User, User.id == Review.user).join(Book, Book.id == Review.book).order_by(Review.date_addition).paginate(
            page=page,
            per_page=2,
            error_out=False)   
        )
    
    reviews = pagination.items




    return render_template('table_review.html', user_role=user_role, reviews=reviews, pagination=pagination)



# <!-- watch_review.html - Главная страница сайта, на которую заходят все пользователи -->

@app.route("/watch_review/<int:id>/")
@check_rights("user", "moderator", "admin")
def watch_review(id):
    user_role = auth()

    review = db.session.query(Status_review, Review, User, Book).join(Review, Status_review.status == Review.id).join(User, User.id == Review.user).join(Book, Book.id == Review.book).filter(Review.id == id).first()

    
    # book = Book.query.filter_by(id=review.book).first()
    # user = User.query.filter_by(id=review.user).first()


    # description_html = markdown.markdown(book.short_description)
    # clean_description = bleach.clean(description_html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, strip=True)

    # return render_template('watch_review.html', user_role=user_role, review=review, book=book, user=user, clean_description=clean_description)


    return render_template('watch_review.html', user_role=user_role, review=review)



# <!-- review_accept.html - Страница принятия рецензии -->

@app.route("/review_accept/<int:id>/")
@check_rights("moderator", "admin")
def review_accept(id):
    user_role = auth()

    review = db.session.query(Status_review, Review, User, Book).join(Review, Status_review.status == Review.id).join(User, User.id == Review.user).join(Book, Book.id == Review.book).filter(Review.id == id).first()
    review.Status_review.status_review = "accepted"
    db.session.commit()

    return redirect(url_for('table_review', user_role=user_role))



# <!-- review_reject - Функция отклонения рецензии -->

@app.route("/review_reject/<int:id>")
@check_rights("moderator", "admin")
def review_reject(id):
    user_role = auth()

    review = db.session.query(Status_review, Review, User, Book).join(Review, Status_review.status == Review.id).join(User, User.id == Review.user).join(Book, Book.id == Review.book).filter(Review.id == id).first()
    review.Status_review.status_review = "rejected"
    db.session.commit()
    return redirect(url_for('table_review', user_role=user_role))




# <!-- watch.html - Страница просмотра данных о книге -->

@app.route("/watch/<int:id>/", methods=["GET", "POST"])
def watch(id):
    user_role = auth()

    book = Book.query.filter_by(id=id).first()

    description_html = markdown.markdown(book.short_description)
    clean_description = bleach.clean(description_html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, strip=True)

    reviews = (
        db.session.query(Status_review, Review, User, Book)            # хотим строки из обеих таблиц
        .join(Review, Status_review.status == Review.id)        # условие соединения по внешнему ключу
        .join(Book, Review.book == Book.id)
        .join(User, Review.user == User.id)
        .filter(Status_review.status_review == "accepted", Review.book == book.id)
        .all()
    )
    if current_user.is_authenticated:
        user_review = db.session.query(Status_review, Review, User, Book).join(Review, Status_review.status == Review.id).join(Book, Review.book == Book.id).join(User, Review.user == User.id).filter(User.id == current_user.id, Review.book == Book.id).first()
    else:
        user_review = None

    return render_template('watch.html', user_role=user_role, book=book, clean_description=clean_description, reviews=reviews, user_review=user_review)




# <!-- create_review.html - Страница создания отзыва на книгу -->

@app.route("/create_review/<int:id>/", methods=["GET", "POST"])
@check_rights("user", "moderator", "admin")
def create_review(id):
    user_role = auth()
    book = Book.query.filter_by(id=id).first()

    now = datetime.now().date()

    if request.method == 'POST':
        try:
            text = request.form.get('text') # Текст отзыва
            mark = int(request.form.get('mark')) # Оценка отзыва
            date_addition = now
            user = current_user.id

            clean_text = bleach.clean(
            text,
            tags=ALLOWED_TAGS,
            attributes=ALLOWED_ATTRS,
            strip=True
        )

            new_review = Review(
                text=clean_text,
                grade=mark,
                date_addition=date_addition,
                user=user,
                book=book.id
            )
            db.session.add(new_review)
            db.session.commit()

            status_review = Status_review(
                status_review="in_process",
                status = new_review.id
            )

            db.session.add(status_review)
            db.session.commit()

            flash("Отзыв на книгу сохранился в статусе 'на рассмотрении'", "success")
            return redirect(url_for('watch', id=book.id))

        except Exception as e:
            db.session.rollback()
            flash(f"Ошибка: {e}", "danger")
            return render_template('create_review.html', book=book, user_role=user_role)
    else:
        return render_template('create_review.html', book=book, user_role=user_role)
    


# <!-- editing.html - Страница редактирования книги -->

@app.route("/editing/<int:id>/", methods=["GET", "POST"])
@check_rights("moderator", "admin")
def editing(id):
    user_role = auth()

    book = Book.query.filter_by(id=id).first()

    all_genres = [
        ('horrors', 'Ужасы'),
        ('adventures', 'Приключения'),
        ('fantasy', 'Фантастика'),
        ('history', 'История'),
        ('classic', 'Классика'),
    ]
    selected_genres = book.genres
    selected_genres = selected_genres.split(",")

    if request.method == 'POST':
        try:
            name = request.form.get('name') # Название книги
            short_description = request.form.get('short_description') # Краткое описание книги
            year = datetime.strptime(request.form.get('year'), "%Y-%m-%d").date() # Год выпуска книги
            publishing_house = request.form.get('publishing_house') # Издатель книги
            author = request.form.get('author') # Автор книги
            selected_genres = request.form.getlist('genre') # Выбранные все жанры
            volume = request.form.get('volume') # Кол-во страниц в книге

            # Проверка описания книги с помощью Bleach
            clean_description = bleach.clean(
                short_description,
                tags=ALLOWED_TAGS,
                attributes=ALLOWED_ATTRS,
                strip=True
            )

            book.name = name
            book.short_description = clean_description
            book.year = year
            book.publishing_house = publishing_house
            book.author = author
            book.genres = ",".join(selected_genres)
            book.volume = volume

            db.session.commit()
            flash("Успешно изменена информация о книге", "success")
            return render_template('editing.html', user_role=user_role, book=book, mode="change", all_genres=all_genres, selected_genres=selected_genres)
        except Exception as e:
            db.session.rollback()
            flash(f"Ошибка: {e}", "danger")
            return render_template('editing.html', user_role=user_role, book=book, mode="change", all_genres=all_genres, selected_genres=selected_genres)
        
    return render_template('editing.html', user_role=user_role, book=book, mode="change", all_genres=all_genres, selected_genres=selected_genres)

# <!-- add.html - Страница добавления книги -->
@app.route("/add/", methods=["GET", "POST"])
@check_rights("admin")
def add():
    user_role = auth()

    all_genres = [ # Вообще все жанры
        ('horrors', 'Ужасы'),
        ('adventures', 'Приключения'),
        ('fantasy', 'Фантастика'),
        ('history', 'История'),
        ('classic', 'Классика'),
    ]

    if request.method == "POST":
        try:
            name = request.form.get('name') # Название книги
            short_description = request.form.get('short_description') # Краткое описание книги
            year = datetime.strptime(request.form.get('year'), "%Y-%m-%d").date() # Год выпуска книги
            publishing_house = request.form.get('publishing_house') # Издатель книги
            author = request.form.get('author') # Автор книги
            selected_genres = request.form.getlist('genre') # Выбранные все жанры
            volume = request.form.get('volume') # Кол-во страниц в книге

            # <!----------- Механизм работы с файлом ----------->
            file = request.files.get('cover')

            if not file or file.filename == '':
                return 'Файл не выбран', 400
        
            data = file.read()                 # читаем байты файла
            md5 = hashlib.md5(data).hexdigest()  # Создаём строку из 32 hex-символов для файла
            file.seek(0) # Возвращение курсора в начало и продолжение работы

            mime = file.mimetype

            allowed = {"image/jpeg", "image/png", "image/jpg"}

            if mime not in allowed:
                flash("Можно загружать только jpeg и png", "danger")
                return redirect(url_for('add'))
            
            existing = Cover.query.filter_by(MD5_hash=md5).first()
            if existing:
                flash("Воспользуйтесь другой картинкой, эта уже занята", "danger")
                return redirect(url_for('add'))
            else:

                filename = secure_filename(file.filename) #Название файла, проверка, что файл безопасный
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(save_path)

                # Проверка описания книги с помощью Bleach
                clean_description = bleach.clean(
                    short_description,
                    tags=ALLOWED_TAGS,
                    attributes=ALLOWED_ATTRS,
                    strip=True
                )

                # <!----------- Механизм работы с файлом ----------->
                new_book = Book(
                    name = name,
                    short_description = clean_description,
                    year = year,
                    publishing_house = publishing_house,
                    author = author,
                    volume = volume,
                    genres = ",".join(selected_genres)

                )
                db.session.add(new_book)
                db.session.commit()

                cover = Cover(name_file = filename, MD5_hash=md5, MIME_type=mime, book=new_book.id) # Сам SQLAlchemy проставляет id созданному book, так что просто подставляешь его сюда.
                db.session.add(cover)
                db.session.commit()

                book = Book.query.order_by(Book.id.desc()).first()
                flash("Успешно добавлена новая книга", "success")
                return render_template('editing.html', user_role=user_role, book=book, mode="change", all_genres=all_genres, selected_genres=selected_genres)
        except Exception as e:
            db.session.rollback()
            flash(f"Ошибка: {e}", "danger")
            return render_template('add.html', user_role=user_role, mode="add", all_genres=all_genres)    
    else:
        return render_template('add.html', user_role=user_role, mode="add", all_genres=all_genres)





# <!-- Удаление книги из системы -->
@app.route('/delete/<int:id>', methods=['GET', 'POST'])
@check_rights("admin")
def delete(id):
    book = Book.query.get(id)
    
    db.session.delete(book)
    db.session.commit()

    flash("Книга удалена", "success")
    return redirect(url_for('main_page'))




if __name__ == "__main__":
    app.run(debug=True)