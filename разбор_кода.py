# -*- coding: utf-8 -*-
"""
РАЗБОР КОДА ИС «Спортклуб» — файл для изучения состава программы.

Это копия файла main.py, где ПОЧТИ К КАЖДОЙ СТРОКЕ добавлен понятный
комментарий. Файл рабочий (его можно запускать как main.py), но создан
прежде всего для разбора: читай сверху вниз и смотри, что делает строка.

Состав проекта (папка КР0):
  main.py            — этот же код без комментариев (рабочая версия)
  database.py        — подключение к PostgreSQL и работа с паролями
  schema.sql         — схема базы данных (11 таблиц, триггеры, индексы)
  migrate_security.sql — миграция: справочники, ограничения, журнал аудита
  security_roles.sql — роли PostgreSQL (sportclub_admin / sportclub_trainer)
  config.ini         — параметры подключения к базе данных
  requirements.txt   — список зависимостей (PyQt6, psycopg2, bcrypt)

Краткий план чтения файла:
  1) Импорты и STYLE                — что подключаем и как выглядит интерфейс
  2) Вспомогательные функции        — кнопки, таблицы, валидаторы ввода
  3) BaseWindow, Application        — база всех окон и «контроллер» приложения
  4) RoleWindow, LoginWindow        — выбор роли и вход в систему
  5) AdminMenu, TrainerMenu         — главные меню двух ролей
  6) Окна и диалоги CRUD            — клиенты, тренеры, абонементы, расписание
  7) ReportsWindow и экраны тренера — отчёты и просмотр «своих» данных
  8) main()                         — точка входа, переводчик, подключение к БД
"""

# ==========================================================================
# РАЗДЕЛ 1. ИМПОРТЫ — подключаем библиотеки, без них ничего не работает
# ==========================================================================

import sys                        # работа с аргументами и выходом из программы
from datetime import date, timedelta  # даты: сегодня и вычисление сроков абонемента

import psycopg2                   # драйвер подключения к PostgreSQL
from psycopg2.extras import RealDictCursor  # курсор, отдающий строки в виде словарей

# Из PyQt6.QtCore — базовые классы Qt (даты, время, флаги, переводчик):
from PyQt6.QtCore import (
    QDate,               # объект «дата» для полей ввода даты
    QLibraryInfo,        # путь к папке с переводами Qt (нужен для русских кнопок)
    QLocale,             # описание локали, например ru_RU
    QRegularExpression,  # регулярное выражение для проверки ввода
    QTime,               # объект «время» для полей ввода времени
    Qt,                  # пространство имён флагов выравнивания, ролей и т.п.
    QTranslator,         # загрузчик переводов стандартных кнопок Qt
)
# Из PyQt6.QtGui — валидаторы полей ввода:
from PyQt6.QtGui import QRegularExpressionValidator  # ограничивает ввод по шаблону
# Из PyQt6.QtWidgets — все виджеты интерфейса (окна, кнопки, таблицы):
from PyQt6.QtWidgets import (
    QAbstractItemView,  # настройки поведения таблиц (выделение, редактирование)
    QApplication,       # само приложение Qt: главный цикл событий
    QComboBox,          # выпадающий список (статусы, клиенты, тренеры)
    QDateEdit,          # поле ввода даты с календарём
    QDialog,            # базовый класс модальных окон-диалогов
    QDoubleSpinBox,     # число с плавающей точкой (стоимость абонемента)
    QFormLayout,        # макет «подпись: поле» для форм
    QHBoxLayout,        # горизонтальный макет (ряд кнопок)
    QHeaderView,        # заголовки колонок таблицы
    QInputDialog,       # простое окно выбора из списка
    QLabel,             # надпись на экране
    QLineEdit,          # строка ввода (логин, пароль, ФИО, телефон)
    QListWidget,        # список элементов (выбор клиентов для записи)
    QListWidgetItem,    # элемент этого списка
    QMessageBox,        # всплывающие окна: вопрос, ошибка, информация
    QPushButton,        # кнопка
    QRadioButton,       # круглая кнопка-переключатель (Активен/Неактивен)
    QSpinBox,           # целое число (количество дней)
    QTableWidget,       # таблица для вывода данных
    QTableWidgetItem,   # ячейка таблицы
    QTimeEdit,          # поле ввода времени
    QVBoxLayout,        # вертикальный макет (столбец элементов)
    QWidget,            # базовый класс всех окон
)

# Из нашего модуля database.py — работа с БД и паролями:
from database import (
    Database,        # класс подключения к PostgreSQL и выполнения запросов
    hash_password,   # создание bcrypt-хеша пароля
    is_legacy_hash,  # определение старого SHA-256 хеша
    verify_password, # проверка пароля по хешу
)

# ==========================================================================
# РАЗДЕЛ 2. СТИЛЬ — строка QSS (Qt Style Sheets): оформление всех виджетов.
# Цвета и скругления задаются здесь, чтобы не красить каждый виджет отдельно.
# ==========================================================================

STYLE = """
QWidget {
    background: #f4f6fb;        /* светло-серо-голубой фон всех окон */
    color: #2b2f3a;             /* тёмный цвет текста по умолчанию */
    font-family: "Segoe UI";    /* шрифт интерфейса */
    font-size: 14px;            /* размер шрифта */
}
QLabel#Title { font-size: 22px; font-weight: 600; color: #1e2a4a; }  /* заголовок окна */
QLabel#Welcome { font-size: 26px; font-weight: 600; color: #1e2a4a; }/* приветствие */
QLabel#Subtitle { color: #6b7280; }                                  /* подзаголовок-серый */
QPushButton {
    background: #3f6ae0;        /* синий фон обычной кнопки */
    color: #ffffff;             /* белый текст */
    border: none;               /* без рамки */
    border-radius: 6px;         /* скруглённые углы */
    padding: 8px 14px;          /* внутренние отступы */
}
QPushButton:hover { background: #3257bb; }    /* цвет при наведении курсора */
QPushButton:pressed { background: #29489b; }  /* цвет при нажатии */
QPushButton#secondary { background: #e3e8f2; color: #2b2f3a; }  /* вторичная кнопка («Назад», «Отмена») */
QPushButton#secondary:hover { background: #d3dbeb; }            /* её состояние при наведении */
QLineEdit, QComboBox, QDateEdit, QTimeEdit, QSpinBox, QDoubleSpinBox {
    background: #ffffff;        /* белый фон полей ввода */
    border: 1px solid #ccd4e3;  /* светло-серая рамка */
    border-radius: 5px;         /* скругление */
    padding: 5px 7px;           /* отступы внутри поля */
    min-height: 24px;           /* минимальная высота поля */
}
QTableWidget {
    background: #ffffff;        /* белый фон таблицы */
    border: 1px solid #ccd4e3;  /* рамка */
    border-radius: 6px;         /* скругление */
    gridline-color: #e6eaf2;    /* цвет линий сетки */
}
QHeaderView::section {
    background: #e9eef8;        /* фон заголовков колонок */
    color: #33415c;             /* цвет текста заголовков */
    border: none;               /* без рамок между заголовками */
    padding: 6px;               /* отступы */
    font-weight: 600;           /* полужирный шрифт */
}
QTableWidget::item:selected { background: #dbe5ff; color: #1e2a4a; }  /* выделенная ячейка */
"""


# ==========================================================================
# РАЗДЕЛ 3. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ — используются повсюду в интерфейсе
# ==========================================================================

def center_window(window):
    """Размещает окно по центру экрана."""
    screen = QApplication.primaryScreen().availableGeometry()  # доступная область экрана (без панели задач)
    window.move(screen.center() - window.rect().center())      # сдвигаем окно так, чтобы его центр совпал с центром экрана


def set_name_validator(edit):
    """В поле ФИО можно вводить только буквы (латиница и кириллица),
    пробелы и дефисы — цифры и прочие символы не принимаются."""
    # Шаблон: от начала строки (^) — одна или более допустимых букв/пробелов/дефисов — до конца ($):
    #   A-Za-z   — латинские буквы
    #   А-Яа-я   — русские буквы
    #   Ёё       — буквы Ё/ё (не входят в диапазон А-Я)
    #   \-       — дефис (экранирован, чтобы не читался как диапазон)
    #   \s       — пробел (для «Иванова Мария»)
    pattern = QRegularExpression(r"^[A-Za-zА-Яа-яЁё\-\s]*$")
    edit.setValidator(QRegularExpressionValidator(pattern, edit))  # вешаем валидатор на поле: Qt сам не пустит лишнее


def set_phone_validator(edit):
    """В поле телефона можно вводить только цифры и знак «+»."""
    pattern = QRegularExpression(r"^[+\d]*$")   # \d — любая цифра, плюс — буквально «+»
    edit.setValidator(QRegularExpressionValidator(pattern, edit))  # запрещаем буквы, пробелы, дефисы


def make_button(text, secondary=False, width=None):
    """Создаёт кнопку; secondary=True — светлая «вторичная», width — фикс. ширина."""
    button = QPushButton(text)                    # создаём кнопку с подписью
    if secondary:                                 # если нужна вторичная (неакцентная) кнопка
        button.setObjectName("secondary")         # — задаём ей объектное имя, по нему QSS из STYLE находит стиль
    if width:                                     # если передана ширина
        button.setFixedWidth(width)               # — фиксируем её (кнопки в рядах не «разъезжаются»)
    button.setCursor(Qt.CursorShape.PointingHandCursor)  # курсор-«ручка» при наведении — знак, что кнопка нажимается
    return button                                 # возвращаем готовую кнопку вызывающему коду


def make_menu_button(text):
    """Кнопка главного меню: одинаковая ширина 280 и высота 42 для всех пунктов."""
    button = make_button(text, width=280)         # переиспользуем make_button с шириной 280
    button.setFixedHeight(42)                     # одинаковая высота всех пунктов меню
    return button                                 # возвращаем кнопку


def create_table(headers):
    """Создаёт таблицу для вывода данных (без редактирования, с сортировкой)."""
    table = QTableWidget(0, len(headers))         # таблица с 0 строк и нужным числом колонок
    table.setHorizontalHeaderLabels(headers)      # подписи колонок сверху
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)  # запрет редактирования ячеек мышью
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)  # клик выделяет целую строку
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)     # выделяется только одна строка
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)  # колонки растягиваются на всю ширину
    table.verticalHeader().setVisible(False)      # прячем нумерацию строк слева (она не нужна)
    table.setSortingEnabled(True)                 # разрешаем сортировку по клику на заголовок колонки
    return table                                  # возвращаем готовую таблицу


def fill_table(table, rows, values):
    """Заполняет таблицу; идентификатор записи хранится в первой ячейке."""
    table.setSortingEnabled(False)                # на время заполнения сортировку выключаем (иначе строки «прыгают»)
    table.setRowCount(0)                          # очищаем таблицу (удаляем все строки)
    for record in rows:                           # для каждой строки результата запроса (словаря)
        row = table.rowCount()                    # номер первой свободной строки
        table.insertRow(row)                      # вставляем пустую строку
        for column, value in enumerate(values(record)):  # values(record) превращает словарь в кортеж значений колонок
            item = QTableWidgetItem(str(value))    # ячейка хранит только текст, поэтому значение → строка
            if column == 0:                       # в ПЕРВУЮ колонку кладём «невидимый» id записи:
                item.setData(Qt.ItemDataRole.UserRole, record["id"])  # UserRole — служебное место данных Qt
            table.setItem(row, column, item)      # помещаем ячейку в таблицу
    table.setSortingEnabled(True)                 # включаем сортировку обратно


def selected_id(table):
    """Возвращает id выбранной в таблице строки или None, если ничего не выбрано."""
    row = table.currentRow()                      # номер текущей выделенной строки (-1 = нет выделения)
    if row < 0:                                   # если строка не выбрана
        return None                               # — сообщаем вызывающему коду «ничего не выбрано»
    return table.item(row, 0).data(Qt.ItemDataRole.UserRole)  # достаём id из первой ячейки (клали в fill_table)


def format_specialization(directions):
    """Список направлений тренера → строка для таблицы («Оба направления» / одно / «—»)."""
    if len(directions) == 2:                      # если тренер ведёт оба направления
        return "Оба направления"                  # — пишем «Оба направления»
    return directions[0] if directions else "—"   # одно направление — его имя; пустой список — прочерк


# ==========================================================================
# РАЗДЕЛ 4. ЯДРО ПРИЛОЖЕНИЯ — базовое окно и «контроллер»
# ==========================================================================

class BaseWindow(QWidget):
    """Базовый класс всех окон: задаёт заголовок, размер и центрирование."""

    def __init__(self, app, title, width, height):
        super().__init__()                      # инициализируем базовый QWidget
        self.app = app                          # запоминаем «контроллер» — доступ к БД и навигации
        self.setWindowTitle(title)              # текст в заголовке окна
        self.resize(width, height)              # начальный размер окна (px)
        center_window(self)                     # ставим окно по центру экрана

    def require_admin(self):
        """Запрет изменять данные для роли, отличной от администратора."""
        if self.app.role != "admin":            # если вошёл не администратор
            QMessageBox.warning(                # — показываем предупреждение
                self, "Доступ запрещён",
                "Операция доступна только администратору.",
            )
            return False                        # операцию выполнять нельзя
        return True                             # администратор — можно работать


class Application:
    """«Контроллер» приложения: общее состояние, навигация и сессия пользователя."""

    def __init__(self, db):
        self.db = db                            # объект подключения к БД (один на всё приложение)
        self.window = None                      # текущее открытое окно
        self.role = None                        # роль вошедшего: "admin" или "trainer"
        self.user_id = None                     # id вошедшего пользователя
        self.user_login = None                  # логин — уходит в сессию PostgreSQL для аудита
        self.admin_id = None                    # id администратора (для clients.admin_id)
        self.trainer_id = None                  # id тренера (для фильтрации «своих» данных)
        self.directions = db.fetchall("SELECT id, name FROM directions ORDER BY id")  # кэш справочника направлений

    def open(self, window):
        """Открывает новое окно и закрывает предыдущее (навигация)."""
        previous = self.window                  # запоминаем старое окно
        self.window = window                    # новое окно становится текущим
        window.showMaximized()                  # показываем его на весь экран
        if previous is not None:                # если старое окно было
            previous.close()                    # — закрываем его

    def start_session(self, role, login, user_id):
        """Открывает сессию для пользователя выбранной роли."""
        self.role = role                        # запоминаем роль
        self.user_login = login                 # и логин
        self.user_id = user_id                  # и id пользователя
        self.admin_id = user_id if role == "admin" else None    # id администратора — только для admin
        self.trainer_id = user_id if role == "trainer" else None  # id тренера — только для trainer
        self.db.set_user(login)                 # передаём логин в сессию PostgreSQL (его видят триггеры аудита)

    def reset_session(self):
        """Закрывает текущую сессию (выход из системы)."""
        self.role = None                        # стираем роль
        self.user_id = None                     # и id
        self.user_login = None                  # и логин
        self.admin_id = None                    # и id администратора
        self.trainer_id = None                  # и id тренера
        self.db.clear_user()                    # очищаем пользователя в сессии БД


# ==========================================================================
# РАЗДЕЛ 5. АВТОРИЗАЦИЯ — выбор роли и вход в систему
# ==========================================================================

class RoleWindow(BaseWindow):
    """Стартовый экран: выбор роли (Администратор / Тренер / Выход)."""

    def __init__(self, app):
        super().__init__(app, "Информационная система для спортклуба", 440, 380)
        app.reset_session()                     # любое возвращение на этот экран = выход из прошлой сессии
        layout = QVBoxLayout(self)              # вертикальный макет окна
        layout.setContentsMargins(36, 44, 36, 28)  # отступы от краёв окна
        layout.setSpacing(12)                   # расстояние между элементами

        welcome = QLabel("Добро пожаловать в систему!")  # большое приветствие
        welcome.setObjectName("Welcome")         # объектное имя — по нему QSS задаёт стиль
        welcome.setAlignment(Qt.AlignmentFlag.AlignCenter)  # центрируем текст

        question = QLabel("Выберите вашу роль:")  # надпись-вопрос
        question.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()                     # растяжка сверху — прижимает содержимое к центру
        layout.addWidget(welcome)               # добавляем приветствие
        layout.addSpacing(14)                   # немного воздуха
        layout.addWidget(question)              # добавляем вопрос
        layout.addSpacing(10)

        admin_button = make_menu_button("Администратор")  # кнопка входа для администратора
        admin_button.clicked.connect(           # по нажатию открываем окно логина:
            lambda: app.open(LoginWindow(app, "admin", "Администратор"))  # роль "admin"
        )
        trainer_button = make_menu_button("Тренер")       # кнопка входа для тренера
        trainer_button.clicked.connect(
            lambda: app.open(LoginWindow(app, "trainer", "Тренер"))  # роль "trainer"
        )
        exit_button = make_menu_button("Выход")           # кнопка выхода из приложения
        exit_button.clicked.connect(QApplication.quit)    # завершает работу приложения

        layout.addWidget(admin_button, alignment=Qt.AlignmentFlag.AlignHCenter)  # центрируем по горизонтали
        layout.addWidget(trainer_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(28)                   # отступ перед «Выходом»
        layout.addWidget(exit_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()                     # растяжка снизу — симметрия


class LoginWindow(BaseWindow):
    """Окно авторизации: логин + пароль, проверка и переход в меню роли."""

    def __init__(self, app, role, role_name):
        super().__init__(app, "Авторизация", 440, 340)
        self.role = role                        # "admin" или "trainer" — запоминаем для do_login

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)   # без отступов — центрируем сами

        # Форма ограничена по ширине и центрируется на экране
        container = QWidget()                   # контейнер-«карточка» формы
        container.setMaximumWidth(520)          # не шире 520 px
        inner = QVBoxLayout(container)          # внутренний вертикальный макет
        inner.setContentsMargins(20, 0, 20, 0)  # боковые отступы формы
        inner.setSpacing(10)

        role_label = QLabel(f"Роль: {role_name}")  # подпись «Роль: Администратор»
        role_label.setObjectName("Subtitle")     # серый подзаголовок (стиль из QSS)
        role_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        prompt = QLabel("Введите учётные данные:")  # надпись над формой
        prompt.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.login = QLineEdit()                # поле ввода логина
        self.login.setPlaceholderText("Логин")  # серая подсказка внутри пустого поля
        self.password = QLineEdit()             # поле ввода пароля
        self.password.setPlaceholderText("Пароль")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)  # пароль печатается звёздочками
        self.login.returnPressed.connect(self.do_login)    # Enter в логине = нажать «Войти»
        self.password.returnPressed.connect(self.do_login) # Enter в пароле = то же самое

        form = QFormLayout()                    # макет «подпись: поле»
        form.addRow("Логин:", self.login)       # строка 1: Логин
        form.addRow("Пароль:", self.password)   # строка 2: Пароль

        login_button = make_button("Войти", width=150)     # главная кнопка формы
        login_button.clicked.connect(self.do_login)       # клик → попытка входа
        back_button = make_button("Назад в меню", True, 150)  # вторичная кнопка возврата
        back_button.clicked.connect(lambda: self.app.open(RoleWindow(self.app)))  # назад к выбору роли

        buttons = QHBoxLayout()                 # ряд из двух кнопок
        buttons.addStretch()                    # растяжка слева — сдвигает кнопки вправо-центр
        buttons.addWidget(login_button)
        buttons.addWidget(back_button)
        buttons.addStretch()                    # растяжка справа — выравнивает ряд по центру

        inner.addWidget(role_label)             # собираем форму...
        inner.addSpacing(16)
        inner.addWidget(prompt)
        inner.addLayout(form)
        inner.addSpacing(18)
        inner.addLayout(buttons)

        layout.addStretch()                     # внешние растяжки центрируют «карточку»
        layout.addWidget(container, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()

    def do_login(self):
        """Ключевой сценарий: проверка логина/пароля и открытие меню роли."""
        login = self.login.text().strip()       # текст логина без пробелов по краям
        password = self.password.text()         # пароль как есть
        if not login or not password:           # если хотя бы одно поле пустое
            QMessageBox.warning(self, "Ошибка", "Введите логин и пароль.")  # — просим заполнить
            return                              # и выходим, ничего не проверяя

        user = self.app.db.find_user(self.role, login)  # ищем учётную запись в БД по роли и логину
        if user is None or not verify_password(password, user["password_hash"]):  # нет юзера или пароль не сошёлся
            self.app.db.log_event(              # фиксируем неудачную попытку в журнале аудита
                "LOGIN_FAILED",
                details="Неверный логин или пароль",
                user_login=login,
            )
            QMessageBox.warning(self, "Ошибка", "Неверный логин или пароль.")
            self.password.clear()               # очищаем поле пароля
            self.password.setFocus()            # ставим курсор обратно в пароль
            return                              # выход — вход запрещён

        if self.role == "trainer" and user["status"] != "Активен":  # тренер со статусом «Неактивен»
            self.app.db.log_event(              # тоже пишем в аудит
                "LOGIN_FAILED",
                details="Учётная запись тренера неактивна",
                user_login=login,
            )
            QMessageBox.warning(self, "Ошибка", "Учётная запись тренера неактивна.")
            self.password.clear()
            self.password.setFocus()
            return

        # Открываем сессию: логин передаётся в сессию PostgreSQL для аудита.
        self.app.start_session(self.role, login, user["id"])  # запоминаем сессию в контроллере и в БД

        # Заменяем устаревший SHA-256 хеш пароля на bcrypt.
        if is_legacy_hash(user["password_hash"]):  # если хеш старого формата
            self.app.db.update_password_hash(      # — мигрируем его на bcrypt
                self.role, user["id"], hash_password(password)
            )

        self.app.db.log_event("LOGIN", details="Успешный вход в систему")  # запись успешного входа

        if self.role == "admin":                # по роли решаем, какое меню открыть
            self.app.open(AdminMenu(self.app))
        else:
            self.app.open(TrainerMenu(self.app, user["id"]))  # тренеру передаём его id


# ==========================================================================
# РАЗДЕЛ 6. ГЛАВНЫЕ МЕНЮ — экраны после входа для каждой роли
# ==========================================================================

class AdminMenu(BaseWindow):
    """Меню администратора: 7 пунктов управления системой."""

    def __init__(self, app):
        super().__init__(app, "Главное меню", 440, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(8)

        title = QLabel("Главное меню")          # заголовок окна
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        role = QLabel("Роль: Администратор")    # подпись текущей роли
        role.setObjectName("Subtitle")
        role.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()                     # растяжка сверху — блок меню по центру
        layout.addWidget(title)
        layout.addWidget(role)

        # Пары «подпись кнопки → что открыть по нажатию»:
        buttons = [
            ("Клиенты", lambda: app.open(ClientsWindow(app))),
            ("Тренеры", lambda: app.open(TrainersWindow(app))),
            ("Абонементы", lambda: app.open(SubscriptionsWindow(app))),
            ("Направления", lambda: app.open(DirectionsWindow(app))),
            ("Расписание", lambda: app.open(ScheduleWindow(app))),
            ("Отчёты", lambda: app.open(ReportsWindow(app))),
            ("Выход", lambda: app.open(RoleWindow(app))),  # «Выход» = назад к выбору роли
        ]
        for text, handler in buttons:           # для каждой пары
            button = make_menu_button(text)     # создаём кнопку меню
            button.clicked.connect(handler)     # подключаем обработчик
            layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)  # центрируем
        layout.addStretch()                     # растяжка снизу — симметрия


class TrainerMenu(BaseWindow):
    """Меню тренера: только просмотр «своих» данных."""

    def __init__(self, app, trainer_id):
        super().__init__(app, "Главное меню", 440, 380)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(10)

        title = QLabel("Главное меню")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        role = QLabel("Роль: Тренер")           # подпись роли тренера
        role.setObjectName("Subtitle")
        role.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()
        layout.addWidget(title)
        layout.addWidget(role)

        clients_button = make_menu_button("Мои клиенты")   # клиенты, записанные к нему
        clients_button.clicked.connect(
            lambda: app.open(MyClientsWindow(app, trainer_id))  # передаём id тренера
        )
        schedule_button = make_menu_button("Расписание")   # только его расписание
        schedule_button.clicked.connect(
            lambda: app.open(TrainerScheduleWindow(app, trainer_id))
        )
        exit_button = make_menu_button("Выход")
        exit_button.clicked.connect(lambda: app.open(RoleWindow(app)))  # назад к выбору роли

        layout.addWidget(clients_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(schedule_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(24)
        layout.addWidget(exit_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()


# ==========================================================================
# РАЗДЕЛ 7. РАБОТА С КЛИЕНТАМИ — окно списка (CRUD) и диалог формы
# ==========================================================================

class ClientsWindow(BaseWindow):
    """Окно управления клиентами: поиск, таблица, добавление/правка/удаление."""

    def __init__(self, app):
        super().__init__(app, "Управление клиентами", 900, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        search = QHBoxLayout()                  # строка поиска сверху
        search.addWidget(QLabel("Поиск:"))      # подпись «Поиск:»
        self.search = QLineEdit()               # поле ввода запроса
        self.search.setPlaceholderText("ФИО или телефон")  # подсказка, что искать
        self.search.returnPressed.connect(self.load_clients)  # Enter = найти
        search.addWidget(self.search, 1)        # коэффициент 1 — поле растягивается на всё место
        find_button = make_button("Найти", width=100)   # кнопка поиска
        find_button.clicked.connect(self.load_clients)
        search.addWidget(find_button)
        layout.addLayout(search)                # добавляем строку поиска в окно

        self.table = create_table(              # таблица клиентов: 6 колонок
            ["ФИО", "Телефон", "Email", "Дата рождения", "Статус", "Абонемент"]
        )
        layout.addWidget(self.table)            # таблица занимает центр окна

        buttons = QHBoxLayout()                 # ряд кнопок под таблицей
        add_button = make_button("Добавить", width=130)
        add_button.clicked.connect(self.add_client)
        edit_button = make_button("Редактировать", width=150)
        edit_button.clicked.connect(self.edit_client)
        delete_button = make_button("Удалить", width=110)
        delete_button.clicked.connect(self.delete_client)
        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(AdminMenu(app)))

        buttons.addStretch()                    # растяжки по бокам — кнопки по центру
        buttons.addWidget(add_button)
        buttons.addWidget(edit_button)
        buttons.addWidget(delete_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.load_clients()                     # сразу загружаем данные в таблицу

    def load_clients(self):
        """Запрос клиентов: статус абонемента считается подзапросом на лету."""
        text = self.search.text().strip()       # текст из строки поиска
        rows = self.app.db.fetchall(
            """SELECT c.id, c.full_name, c.phone, COALESCE(c.email, '') AS email,
                      c.birth_date, st.name AS status,
                      COALESCE((SELECT CASE WHEN s.end_date >= CURRENT_DATE
                                            THEN 'Активен' ELSE 'Истёк' END
                                FROM subscriptions s
                                WHERE s.client_id = c.id
                                ORDER BY s.end_date DESC LIMIT 1), 'Нет') AS subscription_status
               FROM clients c
               JOIN statuses st ON st.id = c.status_id
               WHERE c.full_name ILIKE %s OR c.phone = %s
               ORDER BY c.full_name""",
            (f"%{text}%", text),               # ILIKE с %...% — поиск «по подстроке», без учёта регистра
        )
        fill_table(                             # кладём строки в таблицу
            self.table,
            rows,
            lambda record: (                    # из словаря строки берём значения колонок:
                record["full_name"],
                record["phone"],
                record["email"],
                record["birth_date"].strftime("%d.%m.%Y"),  # дата → «дд.мм.гггг»
                record["status"],
                record["subscription_status"],
            ),
        )

    def add_client(self):
        if not self.require_admin():            # править данные может только админ
            return
        dialog = ClientDialog(self, self.app.db, admin_id=self.app.admin_id)  # пустая форма
        if dialog.exec():                       # exec() = показать модально; True, если нажали «Сохранить»
            self.load_clients()                 # после сохранения — перечитать таблицу

    def edit_client(self):
        if not self.require_admin():
            return
        client_id = selected_id(self.table)     # id из выделенной строки
        if client_id is None:                   # строка не выделена
            QMessageBox.information(self, "Клиенты", "Выберите клиента в таблице.")
            return
        client = self.app.db.fetchone(          # подтягиваем полные данные клиента
            """SELECT c.*, st.name AS status FROM clients c
               JOIN statuses st ON st.id = c.status_id WHERE c.id = %s""",
            (client_id,),
        )
        dialog = ClientDialog(self, self.app.db, client, self.app.admin_id)  # форма, заполненная данными
        if dialog.exec():
            self.load_clients()

    def delete_client(self):
        if not self.require_admin():
            return
        client_id = selected_id(self.table)
        if client_id is None:
            QMessageBox.information(self, "Клиенты", "Выберите клиента в таблице.")
            return
        answer = QMessageBox.question(          # окно подтверждения удаления
            self, "Удаление", "Удалить выбранного клиента?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,  # кнопки «Да/Нет» (перевод Qt)
        )
        if answer != QMessageBox.StandardButton.Yes:  # ответили «Нет»
            return                              # — отменяем удаление
        self.app.db.execute("DELETE FROM clients WHERE id = %s", (client_id,))  # параметризованный DELETE
        self.load_clients()                     # обновляем таблицу


class ClientDialog(QDialog):
    """Диалог добавления или редактирования одного клиента."""

    def __init__(self, parent, db, client=None, admin_id=None):
        super().__init__(parent)
        self.db = db                            # доступ к БД
        self.client = client                    # None = добавление, словарь = редактирование
        self.admin_id = admin_id                # id администратора, создающего клиента
        self.setWindowTitle("Редактирование клиента" if client else "Добавление нового клиента")  # заголовок по режиму
        self.resize(440, 430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Заполните данные клиента")  # заголовок формы
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.full_name = QLineEdit()            # поле ФИО...
        set_name_validator(self.full_name)      # ...только буквы, пробел, дефис
        self.phone = QLineEdit()                # поле телефона...
        set_phone_validator(self.phone)         # ...только цифры и «+»
        self.email = QLineEdit()                # поле email (проверку формата делает БД/пользователь)
        self.birth_date = QDateEdit(QDate(2000, 1, 1))  # дата рождения, по умолчанию 01.01.2000
        self.birth_date.setCalendarPopup(True)  # календарь всплывает по клику
        self.birth_date.setDisplayFormat("dd.MM.yyyy")  # формат отображения даты

        self.active = QRadioButton("Активен")   # радиокнопка статуса...
        self.inactive = QRadioButton("Неактивен")  # ...и вторая (выбирается одна из двух)
        self.active.setChecked(True)            # по умолчанию «Активен»
        status_layout = QHBoxLayout()
        status_layout.addWidget(self.active)
        status_layout.addWidget(self.inactive)
        status_layout.addStretch()              # растяжка — кнопки прижаты влево

        form = QFormLayout()                    # макет формы «подпись: поле»
        form.addRow("ФИО:", self.full_name)
        form.addRow("Телефон:", self.phone)
        form.addRow("Email:", self.email)
        form.addRow("Дата рождения:", self.birth_date)
        form.addRow("Статус:", status_layout)

        buttons = QHBoxLayout()
        save_button = make_button("Сохранить", width=140)
        save_button.clicked.connect(self.save)  # клик → сохранение в БД
        cancel_button = make_button("Отмена", True, 120)
        cancel_button.clicked.connect(self.reject)  # reject() закрывает диалог с результатом False
        buttons.addStretch()
        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)
        buttons.addStretch()

        layout.addWidget(title)
        layout.addLayout(form)
        layout.addStretch()
        layout.addLayout(buttons)

        if client:                              # если редактируем — заполняем поля текущими значениями
            self.full_name.setText(client["full_name"])
            self.phone.setText(client["phone"])
            self.email.setText(client["email"] or "")  # None → пустая строка
            birth = client["birth_date"]
            self.birth_date.setDate(QDate(birth.year, birth.month, birth.day))
            if client["status"] == "Активен":   # выставляем нужную радиокнопку статуса
                self.active.setChecked(True)
            else:
                self.inactive.setChecked(True)

    def save(self):
        """Проверяет поля и записывает клиента (INSERT или UPDATE)."""
        full_name = self.full_name.text().strip()
        phone = self.phone.text().strip()
        if not full_name or not phone:          # обязательные поля
            QMessageBox.warning(self, "Ошибка", "Заполните ФИО и телефон.")
            return

        email = self.email.text().strip() or None  # пустой email → NULL в БД
        birth_date = self.birth_date.date().toPyDate()  # QDate → объект datetime.date
        status = "Активен" if self.active.isChecked() else "Неактивен"  # выбранная радиокнопка

        try:
            if self.client:                     # режим редактирования
                self.db.execute(
                    """UPDATE clients SET full_name = %s, phone = %s, email = %s,
                       birth_date = %s,
                       status_id = (SELECT id FROM statuses WHERE name = %s),
                       admin_id = COALESCE(admin_id, %s) WHERE id = %s""",
                    # ^ имя статуса подставляется id из справочника statuses
                    # ^ COALESCE: admin_id сохраняем прежнего, а если его нет — записываем текущего админа
                    (full_name, phone, email, birth_date, status, self.admin_id,
                     self.client["id"]),
                )
            else:                               # режим добавления
                self.db.execute(
                    """INSERT INTO clients
                       (full_name, phone, email, birth_date, status_id, admin_id)
                       VALUES (%s, %s, %s, %s,
                               (SELECT id FROM statuses WHERE name = %s), %s)""",
                    (full_name, phone, email, birth_date, status, self.admin_id),
                )
        except Exception as error:               # любая ошибка БД (например, нарушение ограничения)
            QMessageBox.critical(self, "Ошибка", str(error))  # — показываем текст ошибки
            return                              # диалог остаётся открытым
        self.accept()                           # accept() закрывает диалог с результатом True


# ==========================================================================
# РАЗДЕЛ 8. РАБОТА С ТРЕНЕРАМИ — окно списка и диалог с направлениями
# ==========================================================================

class TrainersWindow(BaseWindow):
    """Окно управления тренерами (поиск, таблица, CRUD)."""

    def __init__(self, app):
        super().__init__(app, "Управление тренерами", 940, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        search = QHBoxLayout()                  # строка поиска (аналогично клиентам)
        search.addWidget(QLabel("Поиск:"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("ФИО тренера")
        self.search.returnPressed.connect(self.load_trainers)  # Enter = найти
        search.addWidget(self.search, 1)
        find_button = make_button("Найти", width=100)
        find_button.clicked.connect(self.load_trainers)
        search.addWidget(find_button)
        layout.addLayout(search)

        self.table = create_table(              # колонки таблицы тренеров
            ["ФИО", "Телефон", "Email", "Специализация", "Логин", "Статус"]
        )
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        add_button = make_button("Добавить", width=130)
        add_button.clicked.connect(self.add_trainer)
        edit_button = make_button("Редактировать", width=150)
        edit_button.clicked.connect(self.edit_trainer)
        delete_button = make_button("Удалить", width=110)
        delete_button.clicked.connect(self.delete_trainer)
        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(AdminMenu(app)))

        buttons.addStretch()
        buttons.addWidget(add_button)
        buttons.addWidget(edit_button)
        buttons.addWidget(delete_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.load_trainers()                    # загружаем данные при открытии

    def load_trainers(self):
        """Запрос тренеров: направления собираются в массив через array_agg."""
        text = self.search.text().strip()
        rows = self.app.db.fetchall(
            """SELECT t.id, t.full_name, COALESCE(t.phone, '') AS phone,
                      COALESCE(t.email, '') AS email,
                      COALESCE(array_agg(d.name ORDER BY d.id)
                               FILTER (WHERE d.id IS NOT NULL), ARRAY[]::text[]) AS directions,
                      t.login, st.name AS status
               FROM trainers t
               JOIN statuses st ON st.id = t.status_id
               LEFT JOIN trainer_directions td ON td.trainer_id = t.id
               LEFT JOIN directions d ON d.id = td.direction_id
               WHERE t.full_name ILIKE %s
               GROUP BY t.id, st.name
               ORDER BY t.full_name""",
            # LEFT JOIN: тренер попадёт в список, даже если у него нет направлений
            # array_agg + FILTER: все его направления складываются в один массив
            # GROUP BY: одна строка на тренера, а не на каждое направление
            (f"%{text}%",),
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["full_name"],
                record["phone"],
                record["email"],
                format_specialization(record["directions"]),  # массив → строка спецализации
                record["login"],
                record["status"],
            ),
        )

    def add_trainer(self):
        if not self.require_admin():            # только админ может добавлять
            return
        dialog = TrainerDialog(self, self.app.db)  # пустая форма
        if dialog.exec():
            self.load_trainers()

    def edit_trainer(self):
        if not self.require_admin():
            return
        trainer_id = selected_id(self.table)
        if trainer_id is None:
            QMessageBox.information(self, "Тренеры", "Выберите тренера в таблице.")
            return
        trainer = self.app.db.fetchone(         # полные данные тренера + имя статуса
            """SELECT t.*, st.name AS status FROM trainers t
               JOIN statuses st ON st.id = t.status_id WHERE t.id = %s""",
            (trainer_id,),
        )
        dialog = TrainerDialog(self, self.app.db, trainer)
        if dialog.exec():
            self.load_trainers()

    def delete_trainer(self):
        if not self.require_admin():
            return
        trainer_id = selected_id(self.table)
        if trainer_id is None:
            QMessageBox.information(self, "Тренеры", "Выберите тренера в таблице.")
            return
        answer = QMessageBox.question(          # подтверждение удаления («Да/Нет»)
            self, "Удаление", "Удалить выбранного тренера?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.app.db.execute("DELETE FROM trainers WHERE id = %s", (trainer_id,))
        self.load_trainers()


class TrainerDialog(QDialog):
    """Диалог добавления/редактирования тренера: данные + логин/пароль + направления."""

    def __init__(self, parent, db, trainer=None):
        super().__init__(parent)
        self.db = db
        self.trainer = trainer                  # None = добавление, словарь = редактирование
        self.setWindowTitle("Редактирование тренера" if trainer else "Добавление нового тренера")
        self.resize(460, 530)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Заполните данные тренера")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.full_name = QLineEdit()            # ФИО с валидатором «только буквы»
        set_name_validator(self.full_name)
        self.phone = QLineEdit()                # телефон с валидатором «цифры и +»
        set_phone_validator(self.phone)
        self.email = QLineEdit()
        self.specialization = QComboBox()       # выпадающий выбор специализации
        self.specialization.addItems(["Индивидуальные", "Групповые", "Оба направления"])
        self.login = QLineEdit()                # логин для входа в систему
        self.password = QLineEdit()             # пароль для входа
        self.password.setEchoMode(QLineEdit.EchoMode.Password)  # скрытый ввод
        self.password.setPlaceholderText(
            "Оставьте пустым, чтобы не менять" if trainer else "Введите пароль"
            # при редактировании пустой пароль = «не менять»
        )

        self.active = QRadioButton("Активен")
        self.inactive = QRadioButton("Неактивен")
        self.active.setChecked(True)
        status_layout = QHBoxLayout()
        status_layout.addWidget(self.active)
        status_layout.addWidget(self.inactive)
        status_layout.addStretch()

        form = QFormLayout()
        form.addRow("ФИО:", self.full_name)
        form.addRow("Телефон:", self.phone)
        form.addRow("Email:", self.email)
        form.addRow("Специализация:", self.specialization)
        form.addRow("Логин:", self.login)
        form.addRow("Пароль:", self.password)
        form.addRow("Статус:", status_layout)

        buttons = QHBoxLayout()
        save_button = make_button("Сохранить", width=140)
        save_button.clicked.connect(self.save)
        cancel_button = make_button("Отмена", True, 120)
        cancel_button.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)
        buttons.addStretch()

        layout.addWidget(title)
        layout.addLayout(form)
        layout.addStretch()
        layout.addLayout(buttons)

        self.directions = db.fetchall("SELECT id, name FROM directions ORDER BY id")  # справочник для спецализации
        if trainer:                             # режим редактирования — заполняем поля
            self.full_name.setText(trainer["full_name"])
            self.phone.setText(trainer["phone"] or "")
            self.email.setText(trainer["email"] or "")
            self.login.setText(trainer["login"])
            if trainer["status"] == "Активен":
                self.active.setChecked(True)
            else:
                self.inactive.setChecked(True)

            # Выясняем, какие направления сейчас привязаны к тренеру:
            linked = {
                row["direction_id"]            # множество id привязанных направлений
                for row in db.fetchall(
                    "SELECT direction_id FROM trainer_directions WHERE trainer_id = %s",
                    (trainer["id"],),
                )
            }
            individual_id = next(               # id направления «Индивидуальные тренировки»
                (d["id"] for d in self.directions if d["name"] == "Индивидуальные тренировки"), None
            )
            group_id = next(                    # id направления «Групповые занятия»
                (d["id"] for d in self.directions if d["name"] == "Групповые занятия"), None
            )
            if len(linked) == 2:                # привязаны оба — «Оба направления»
                self.specialization.setCurrentIndex(2)
            elif group_id in linked and individual_id not in linked:  # только групповые
                self.specialization.setCurrentIndex(1)
            else:                               # иначе — индивидуальные (по умолчанию)
                self.specialization.setCurrentIndex(0)

    def save(self):
        """Проверяет поля и сохраняет тренера вместе с направлениями."""
        full_name = self.full_name.text().strip()
        login = self.login.text().strip()
        password = self.password.text()
        if not full_name or not login:          # обязательные поля
            QMessageBox.warning(self, "Ошибка", "Заполните ФИО и логин.")
            return
        if self.trainer is None and not password:  # новому тренеру пароль обязателен
            QMessageBox.warning(self, "Ошибка", "Введите пароль.")
            return

        # Из выбранной специализации получаем список названий направлений...
        index = self.specialization.currentIndex()
        if index == 0:                          # «Индивидуальные»
            names = ["Индивидуальные тренировки"]
        elif index == 1:                        # «Групповые»
            names = ["Групповые занятия"]
        else:                                   # «Оба направления»
            names = ["Индивидуальные тренировки", "Групповые занятия"]
        direction_ids = [d["id"] for d in self.directions if d["name"] in names]  # ...и их id

        status = "Активен" if self.active.isChecked() else "Неактивен"
        password_hash = hash_password(password) if password else None  # None = пароль не меняем
        phone = self.phone.text().strip() or None
        email = self.email.text().strip() or None

        try:
            self.db.save_trainer(               # тренер + направления — одной транзакцией
                self.trainer["id"] if self.trainer else None,  # None → INSERT, иначе UPDATE
                full_name, phone, email, login, password_hash, status, direction_ids,
            )
        except psycopg2.errors.UniqueViolation:  # логин уже занят
            QMessageBox.warning(self, "Ошибка", "Такой логин уже используется.")
            return
        except Exception as error:
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.accept()                           # успех — закрываем диалог


# ==========================================================================
# РАЗДЕЛ 9. АБОНЕМЕНТЫ — список с фильтром, оформление и продление
# ==========================================================================

class SubscriptionsWindow(BaseWindow):
    """Окно абонементов: фильтр по статусу, оформление, продление."""

    def __init__(self, app):
        super().__init__(app, "Управление абонементами", 940, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        filter_layout = QHBoxLayout()           # строка фильтра сверху
        filter_layout.addWidget(QLabel("Фильтр по статусу:"))
        self.status_filter = QComboBox()        # выпадающий список статусов
        self.status_filter.addItem("Все абонементы", "all")   # подпись + «скрытые» данные (currentData)
        self.status_filter.addItem("Активен", "active")
        self.status_filter.addItem("Истёк", "expired")
        filter_layout.addWidget(self.status_filter)
        apply_button = make_button("Применить", width=120)
        apply_button.clicked.connect(self.load_subscriptions)  # перечитать таблицу с фильтром
        filter_layout.addWidget(apply_button)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        self.table = create_table(
            ["Клиент", "Тип", "Дата начала", "Дата окончания", "Стоимость", "Статус"]
        )
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        add_button = make_button("Оформить", width=130)
        add_button.clicked.connect(self.add_subscription)
        extend_button = make_button("Продлить", width=130)
        extend_button.clicked.connect(self.extend_subscription)
        filter_button = make_button("Фильтр по статусу", width=190)
        filter_button.clicked.connect(self.choose_status)  # альтернативный способ задать фильтр

        buttons.addStretch()
        buttons.addWidget(add_button)
        buttons.addWidget(extend_button)
        buttons.addWidget(filter_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(AdminMenu(app)))
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.load_subscriptions()

    def choose_status(self):
        """Простое окно выбора статуса из списка (QInputDialog)."""
        options = ["Все абонементы", "Активен", "Истёк"]
        title, accepted = QInputDialog.getItem(  # возвращает (выбранная строка, нажали ли OK)
            self, "Фильтр по статусу", "Статус:", options,
            self.status_filter.currentIndex(), False  # False = не редактируем текст вручную
        )
        if accepted and title:                  # если подтвердили выбор
            self.status_filter.setCurrentIndex(options.index(title))  # ставим фильтр...
            self.load_subscriptions()           # ...и обновляем таблицу

    def load_subscriptions(self):
        """Запрос абонементов; WHERE подставляется в зависимости от фильтра."""
        status = self.status_filter.currentData()  # "all" / "active" / "expired"
        condition = ""                          # условие для WHERE
        if status == "active":
            condition = "WHERE s.end_date >= CURRENT_DATE"   # не истёкшие
        elif status == "expired":
            condition = "WHERE s.end_date < CURRENT_DATE"    # истёкшие

        rows = self.app.db.fetchall(
            f"""SELECT s.id, c.full_name, st.name AS type,
                       s.start_date, s.end_date, s.price,
                       CASE WHEN s.end_date >= CURRENT_DATE THEN 'Активен'
                            ELSE 'Истёк' END AS status
                FROM subscriptions s
                JOIN clients c ON c.id = s.client_id
                JOIN subscription_types st ON st.id = s.type_id
                {condition}
                ORDER BY s.end_date DESC"""
            # status НЕ хранится в базе — он вычисляется запросом по дате окончания
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["full_name"],
                record["type"],
                record["start_date"].strftime("%d.%m.%Y"),
                record["end_date"].strftime("%d.%m.%Y"),
                f"{record['price']:.2f}",       # цена с двумя знаками после точки
                record["status"],
            ),
        )

    def add_subscription(self):
        if not self.require_admin():
            return
        if not self.app.db.fetchone("SELECT id FROM clients LIMIT 1"):  # есть ли хоть один клиент
            QMessageBox.information(self, "Абонементы", "Сначала добавьте клиента.")
            return
        dialog = SubscriptionDialog(self, self.app.db)
        if dialog.exec():
            self.load_subscriptions()

    def extend_subscription(self):
        if not self.require_admin():
            return
        subscription_id = selected_id(self.table)
        if subscription_id is None:
            QMessageBox.information(self, "Абонементы", "Выберите абонемент в таблице.")
            return
        subscription = self.app.db.fetchone(    # текущие данные абонемента
            "SELECT * FROM subscriptions WHERE id = %s", (subscription_id,)
        )
        dialog = ExtendSubscriptionDialog(self, subscription)  # окно ввода дней и суммы
        if dialog.exec():                       # если нажали «Продлить»
            days = dialog.days.value()          # сколько дней добавляем
            cost = dialog.price.value()         # на какую сумму продлеваем
            # Продление начинается с текущей даты окончания или с сегодняшнего дня
            new_end = max(subscription["end_date"], date.today()) + timedelta(days=days)  # новая дата окончания
            self.app.db.execute(
                "UPDATE subscriptions SET end_date = %s, price = price + %s WHERE id = %s",
                (new_end, cost, subscription_id),  # стоимость прибавляется к прежней
            )
            self.load_subscriptions()


class SubscriptionDialog(QDialog):
    """Диалог оформления нового абонемента."""

    def __init__(self, parent, db):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Оформление абонемента")
        self.resize(440, 430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Заполните данные абонемента")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.client = QComboBox()               # выбор клиента из базы
        for client in db.fetchall("SELECT id, full_name FROM clients ORDER BY full_name"):
            self.client.addItem(client["full_name"], client["id"])  # подпись + id в data()

        self.type = QComboBox()
        # Типы абонементов хранятся в справочнике subscription_types.
        for item in db.fetchall(
            "SELECT id, name FROM subscription_types ORDER BY id"
        ):
            self.type.addItem(item["name"], item["id"])

        self.start_date = QDateEdit(QDate.currentDate())  # дата начала — сегодня
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("dd.MM.yyyy")

        self.days = QSpinBox()                  # срок действия в днях
        self.days.setRange(1, 3650)             # от 1 дня до 10 лет
        self.days.setValue(30)                  # по умолчанию месяц

        self.price = QDoubleSpinBox()           # стоимость с копейками
        self.price.setRange(0, 1000000)
        self.price.setDecimals(2)               # два знака после точки
        self.price.setSuffix(" руб.")           # суффикс « руб.» после числа

        form = QFormLayout()
        form.addRow("Клиент:", self.client)
        form.addRow("Тип абонемента:", self.type)
        form.addRow("Дата начала:", self.start_date)
        form.addRow("Срок действия (дней):", self.days)
        form.addRow("Стоимость (руб.):", self.price)

        buttons = QHBoxLayout()
        save_button = make_button("Сохранить", width=140)
        save_button.clicked.connect(self.save)
        cancel_button = make_button("Отмена", True, 120)
        cancel_button.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)
        buttons.addStretch()

        layout.addWidget(title)
        layout.addLayout(form)
        layout.addStretch()
        layout.addLayout(buttons)

    def save(self):
        # Дата окончания рассчитывается по дате начала и сроку действия
        start = self.start_date.date().toPyDate()  # дата начала → datetime.date
        end = start + timedelta(days=self.days.value())  # +N дней = дата окончания
        try:
            self.db.execute(
                """INSERT INTO subscriptions
                   (client_id, type_id, start_date, end_date, price)
                   VALUES (%s, %s, %s, %s, %s)""",
                (self.client.currentData(), self.type.currentData(), start, end,
                 self.price.value()),           # currentData() возвращает id из data()
            )
        except Exception as error:
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.accept()


class ExtendSubscriptionDialog(QDialog):
    """Диалог продления абонемента: срок и сумма."""

    def __init__(self, parent, subscription):
        super().__init__(parent)
        self.setWindowTitle("Продление абонемента")
        self.resize(400, 280)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Продление абонемента")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        current = QLabel(                       # показываем текущую дату окончания
            f"Текущая дата окончания: {subscription['end_date'].strftime('%d.%m.%Y')}"
        )
        current.setObjectName("Subtitle")
        current.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.days = QSpinBox()
        self.days.setRange(1, 3650)
        duration = (subscription["end_date"] - subscription["start_date"]).days  # прежний срок
        self.days.setValue(max(duration, 1))     # по умолчанию — столько же, сколько был

        self.price = QDoubleSpinBox()
        self.price.setRange(0, 1000000)
        self.price.setDecimals(2)
        self.price.setSuffix(" руб.")
        self.price.setValue(float(subscription["price"]))  # по умолчанию — текущая стоимость

        form = QFormLayout()
        form.addRow("Срок продления (дней):", self.days)
        form.addRow("Стоимость продления:", self.price)

        buttons = QHBoxLayout()
        save_button = make_button("Продлить", width=140)
        save_button.clicked.connect(self.accept)  # accept() → True, расчёт делает вызывающий код
        cancel_button = make_button("Отмена", True, 120)
        cancel_button.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)
        buttons.addStretch()

        layout.addWidget(title)
        layout.addWidget(current)
        layout.addLayout(form)
        layout.addStretch()
        layout.addLayout(buttons)


# ==========================================================================
# РАЗДЕЛ 10. НАПРАВЛЕНИЯ — выбор типа и список тренеров направления
# ==========================================================================

class DirectionsWindow(BaseWindow):
    """Экран выбора направления: кнопки строятся из кэша app.directions."""

    def __init__(self, app):
        super().__init__(app, "Направления", 440, 360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 44, 36, 24)
        layout.setSpacing(12)

        question = QLabel("Выберите тип направления:")
        question.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()
        layout.addWidget(question)
        layout.addSpacing(16)

        for direction in app.directions:        # для каждого направления из справочника
            button = make_menu_button(direction["name"])
            button.clicked.connect(
                # item=direction — «захват» текущего значения в замыкание,
                # иначе все кнопки открыли бы последнее направление:
                lambda _, item=direction: app.open(
                    DirectionTrainersWindow(app, item)
                )
            )
            layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)

        back_button = make_button("Назад в меню", True, 160)
        back_button.clicked.connect(lambda: app.open(AdminMenu(app)))
        layout.addSpacing(28)
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()


class DirectionTrainersWindow(BaseWindow):
    """Только просмотр: тренеры выбранного направления (связь M:N)."""

    def __init__(self, app, direction):
        super().__init__(app, f"Тренеры: {direction['name']}", 760, 520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel(f"Тренеры: {direction['name']}")  # заголовок с именем направления
        title.setObjectName("Title")
        self.table = create_table(["ФИО", "Телефон", "Статус"])  # таблица только для чтения
        layout.addWidget(title)
        layout.addWidget(self.table)

        back_button = make_button("Назад к выбору направления", True, 230)
        back_button.clicked.connect(lambda: app.open(DirectionsWindow(app)))
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        rows = app.db.fetchall(                 # тренеры, привязанные через trainer_directions
            """SELECT t.id, t.full_name, COALESCE(t.phone, '') AS phone,
                      st.name AS status
               FROM trainers t
               JOIN statuses st ON st.id = t.status_id
               JOIN trainer_directions td ON td.trainer_id = t.id
               WHERE td.direction_id = %s
               ORDER BY t.full_name""",
            (direction["id"],),
        )
        fill_table(
            self.table,
            rows,
            lambda record: (record["full_name"], record["phone"], record["status"]),
        )


# ==========================================================================
# РАЗДЕЛ 11. РАСПИСАНИЕ — тренировки, запись клиентов, диалог формы
# ==========================================================================

class ScheduleWindow(BaseWindow):
    """Окно расписания: фильтр по дате, CRUD тренировок, запись клиентов."""

    def __init__(self, app):
        super().__init__(app, "Управление расписанием", 960, 620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel("Управление расписанием")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        filters = QHBoxLayout()                 # фильтр по дате
        filters.addWidget(QLabel("Фильтр по дате:"))
        self.date_edit = QDateEdit(QDate.currentDate())  # дата по умолчанию — сегодня
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        filters.addWidget(self.date_edit)
        show_button = make_button("Показать", width=120)
        show_button.clicked.connect(self.load_schedule)
        filters.addWidget(show_button)
        filters.addStretch()
        layout.addLayout(filters)

        self.table = create_table(
            ["Дата", "Время", "Тип", "Тренер", "Место", "Записано"]
        )
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        add_button = make_button("Добавить тренировку", width=190)
        add_button.clicked.connect(self.add_training)
        edit_button = make_button("Редактировать", width=140)
        edit_button.clicked.connect(self.edit_training)
        delete_button = make_button("Удалить", width=110)
        delete_button.clicked.connect(self.delete_training)
        enroll_button = make_button("Записать клиента", width=170)
        enroll_button.clicked.connect(self.enroll_client)
        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(AdminMenu(app)))

        buttons.addStretch()
        buttons.addWidget(add_button)
        buttons.addWidget(edit_button)
        buttons.addWidget(delete_button)
        buttons.addWidget(enroll_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.load_schedule()

    def load_schedule(self):
        """Тренировки выбранной даты; тип и число записанных считаются запросом."""
        rows = self.app.db.fetchall(
            """SELECT s.id, s.training_date, s.training_time,
                      CASE WHEN d.name = 'Индивидуальные тренировки'
                           THEN 'Индивидуальная' ELSE 'Групповая' END AS training_type,
                      t.full_name AS trainer, s.place,
                      (SELECT COUNT(*) FROM schedule_clients sc
                       WHERE sc.schedule_id = s.id) AS clients_count
               FROM schedule s
               JOIN directions d ON d.id = s.direction_id
               JOIN trainers t ON t.id = s.trainer_id
               WHERE s.training_date = %s
               ORDER BY s.training_time""",
            (self.date_edit.date().toPyDate(),),  # фильтр ровно по выбранной дате
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["training_date"].strftime("%d.%m.%Y"),
                record["training_time"].strftime("%H:%M"),
                record["training_type"],
                record["trainer"],
                record["place"],
                record["clients_count"],        # подзапрос COUNT — сколько людей записано
            ),
        )

    def add_training(self):
        if not self.require_admin():
            return
        if not self.app.db.fetchone("SELECT id FROM trainers LIMIT 1"):  # нужен хотя бы один тренер
            QMessageBox.information(self, "Расписание", "Сначала добавьте тренера.")
            return
        dialog = ScheduleDialog(self, self.app.db, self.app.directions)
        if dialog.exec():
            self.load_schedule()

    def edit_training(self):
        if not self.require_admin():
            return
        schedule_id = selected_id(self.table)
        if schedule_id is None:
            QMessageBox.information(self, "Расписание", "Выберите тренировку в таблице.")
            return
        training = self.app.db.fetchone(        # данные тренировки для заполнения формы
            """SELECT id, direction_id, trainer_id, training_date, training_time, place
               FROM schedule WHERE id = %s""",
            (schedule_id,),
        )
        dialog = ScheduleDialog(self, self.app.db, self.app.directions, training)
        if dialog.exec():
            self.load_schedule()

    def delete_training(self):
        if not self.require_admin():
            return
        schedule_id = selected_id(self.table)
        if schedule_id is None:
            QMessageBox.information(self, "Расписание", "Выберите тренировку в таблице.")
            return
        answer = QMessageBox.question(          # подтверждение («Да/Нет»)
            self, "Удаление", "Удалить выбранную тренировку?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.app.db.execute("DELETE FROM schedule WHERE id = %s", (schedule_id,))
        self.load_schedule()

    def enroll_client(self):
        if not self.require_admin():
            return
        schedule_id = selected_id(self.table)
        if schedule_id is None:
            QMessageBox.information(self, "Расписание", "Выберите тренировку в таблице.")
            return
        dialog = EnrollClientsDialog(self, self.app.db, schedule_id)  # окно отметки клиентов
        if dialog.exec():
            self.load_schedule()


class EnrollClientsDialog(QDialog):
    """Выбор клиентов, записанных на выбранную тренировку."""

    def __init__(self, parent, db, schedule_id):
        super().__init__(parent)
        self.db = db
        self.schedule_id = schedule_id          # id тренировки, для которой пишем состав
        self.setWindowTitle("Запись клиентов на тренировку")
        self.resize(420, 460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Отметьте клиентов для записи")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.list = QListWidget()               # список клиентов
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)  # множественный выбор
        clients = db.fetchall(                  # только активные клиенты
            """SELECT c.id, c.full_name FROM clients c
               JOIN statuses st ON st.id = c.status_id
               WHERE st.name = 'Активен' ORDER BY c.full_name"""
        )
        enrolled = {                            # id уже записанных на эту тренировку
            row["client_id"]
            for row in db.fetchall(
                "SELECT client_id FROM schedule_clients WHERE schedule_id = %s",
                (schedule_id,),
            )
        }
        for client in clients:                  # наполняем список
            item = QListWidgetItem(client["full_name"])  # подпись — ФИО
            item.setData(Qt.ItemDataRole.UserRole, client["id"])  # id кладём в данные элемента
            self.list.addItem(item)
            if client["id"] in enrolled:        # уже записан — ставим галочку
                item.setSelected(True)

        buttons = QHBoxLayout()
        save_button = make_button("Сохранить", width=140)
        save_button.clicked.connect(self.save)
        cancel_button = make_button("Отмена", True, 120)
        cancel_button.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)
        buttons.addStretch()

        layout.addWidget(title)
        layout.addWidget(self.list)
        layout.addLayout(buttons)

    def save(self):
        """Собирает id отмеченных клиентов и перезаписывает состав тренировки."""
        client_ids = [item.data(Qt.ItemDataRole.UserRole) for item in self.list.selectedItems()]  # id всех отмеченных
        try:
            self.db.save_schedule_clients(self.schedule_id, client_ids)  # DELETE + INSERT одной транзакцией
        except Exception as error:
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.accept()


class ScheduleDialog(QDialog):
    """Диалог добавления или редактирования тренировки."""

    def __init__(self, parent, db, directions, training=None):
        super().__init__(parent)
        self.db = db
        self.training = training                # None = добавление, словарь = редактирование
        self.setWindowTitle("Редактирование тренировки" if training else "Добавление тренировки")
        self.resize(440, 430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Заполните данные тренировки")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.type = QComboBox()                 # тип: Индивидуальная / Групповая
        self.type.addItems(["Индивидуальная", "Групповая"])
        self.trainer = QComboBox()              # выбор тренера из базы
        for trainer in db.fetchall("SELECT id, full_name FROM trainers ORDER BY full_name"):
            self.trainer.addItem(trainer["full_name"], trainer["id"])

        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.time_edit = QTimeEdit(QTime(10, 0))  # время по умолчанию 10:00
        self.time_edit.setDisplayFormat("HH:mm")
        self.place = QLineEdit()                # место проведения

        form = QFormLayout()
        form.addRow("Тип тренировки:", self.type)
        form.addRow("Тренер:", self.trainer)
        form.addRow("Дата:", self.date_edit)
        form.addRow("Время:", self.time_edit)
        form.addRow("Место проведения:", self.place)

        buttons = QHBoxLayout()
        save_button = make_button("Сохранить", width=140)
        save_button.clicked.connect(self.save)
        cancel_button = make_button("Отмена", True, 120)
        cancel_button.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)
        buttons.addStretch()

        layout.addWidget(title)
        layout.addLayout(form)
        layout.addStretch()
        layout.addLayout(buttons)

        # Тип тренировки в базе хранится как direction_id — находим его id:
        self.individual_id = next(
            (d["id"] for d in directions if d["name"] == "Индивидуальные тренировки"), None
        )
        self.group_id = next(
            (d["id"] for d in directions if d["name"] == "Групповые занятия"), None
        )

        if training:                            # редактирование — заполняем поля из данных
            self.type.setCurrentIndex(0 if training["direction_id"] == self.individual_id else 1)
            index = self.trainer.findData(training["trainer_id"])  # ищем тренера по id
            if index >= 0:
                self.trainer.setCurrentIndex(index)
            training_date = training["training_date"]
            self.date_edit.setDate(
                QDate(training_date.year, training_date.month, training_date.day)
            )
            training_time = training["training_time"]
            self.time_edit.setTime(QTime(training_time.hour, training_time.minute))
            self.place.setText(training["place"])

    def save(self):
        place = self.place.text().strip()
        if not place:                           # место — обязательное поле
            QMessageBox.warning(self, "Ошибка", "Укажите место проведения.")
            return

        # Из «типа» снова получаем direction_id для записи в базу:
        direction_id = self.individual_id if self.type.currentIndex() == 0 else self.group_id
        values = (
            direction_id,
            self.trainer.currentData(),         # id выбранного тренера
            self.date_edit.date().toPyDate(),   # дата → datetime.date
            self.time_edit.time().toPyTime(),   # время → datetime.time
            place,
        )
        try:
            if self.training:                   # режим редактирования
                self.db.execute(
                    """UPDATE schedule SET direction_id = %s, trainer_id = %s,
                       training_date = %s, training_time = %s, place = %s WHERE id = %s""",
                    values + (self.training["id"],),  # кортеж значений + id тренировки
                )
            else:                               # режим добавления
                self.db.execute(
                    """INSERT INTO schedule
                       (direction_id, trainer_id, training_date, training_time, place)
                       VALUES (%s, %s, %s, %s, %s)""",
                    values,
                )
        except Exception as error:
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.accept()


# ==========================================================================
# РАЗДЕЛ 12. ОТЧЁТЫ — три отчёта, полностью считающихся запросами SQL
# ==========================================================================

class ReportsWindow(BaseWindow):
    """Окно отчётов администратора."""

    def __init__(self, app):
        super().__init__(app, "Отчёты", 940, 620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel("Отчёты")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        question = QLabel("Выберите тип отчёта:")

        buttons = QHBoxLayout()                 # три кнопки — три отчёта
        active_button = make_button("Активные клиенты", width=200)
        active_button.clicked.connect(self.show_active_clients)
        expiring_button = make_button("Истекающие абонементы", width=220)
        expiring_button.clicked.connect(self.show_expiring_subscriptions)
        sales_button = make_button("Статистика продаж", width=190)
        sales_button.clicked.connect(self.show_sales_statistics)
        buttons.addWidget(active_button)
        buttons.addWidget(expiring_button)
        buttons.addWidget(sales_button)
        buttons.addStretch()

        self.table = create_table(["Показатель", "Значение"])  # таблица-«приёмник» отчёта
        layout.addWidget(title)
        layout.addWidget(question)
        layout.addLayout(buttons)
        layout.addWidget(self.table)

        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(AdminMenu(app)))
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

    def reset_table(self, headers):
        """Очищает таблицу и задаёт новые колонки под очередной отчёт."""
        self.table.setSortingEnabled(False)     # сортировку выключаем, пока меняем структуру
        self.table.clear()                      # убираем все ячейки
        self.table.setColumnCount(len(headers)) # число колонок = числу подписей
        self.table.setHorizontalHeaderLabels(headers)  # новые заголовки
        self.table.setRowCount(0)               # и обнуляем строки

    def show_active_clients(self):
        """Отчёт 1: все клиенты со статусом «Активен»."""
        self.reset_table(["ФИО", "Телефон", "Email"])
        rows = self.app.db.fetchall(
            """SELECT c.id, c.full_name, c.phone, COALESCE(c.email, '') AS email
               FROM clients c
               JOIN statuses st ON st.id = c.status_id
               WHERE st.name = 'Активен' ORDER BY c.full_name"""
        )
        fill_table(
            self.table,
            rows,
            lambda record: (record["full_name"], record["phone"], record["email"]),
        )

    def show_expiring_subscriptions(self):
        """Отчёт 2: абонементы, истекающие в ближайшие 7 дней."""
        self.reset_table(["Клиент", "Тип", "Дата окончания", "Осталось дней"])
        # Абонементы, истекающие в ближайшие 7 дней
        rows = self.app.db.fetchall(
            """SELECT s.id, c.full_name, st.name AS type, s.end_date,
                      (s.end_date - CURRENT_DATE) AS days_left
               FROM subscriptions s
               JOIN clients c ON c.id = s.client_id
               JOIN subscription_types st ON st.id = s.type_id
               WHERE s.end_date BETWEEN CURRENT_DATE AND CURRENT_DATE + 7
               ORDER BY s.end_date"""
            # BETWEEN CURRENT_DATE AND CURRENT_DATE + 7 — окно ровно на неделю вперёд
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["full_name"],
                record["type"],
                record["end_date"].strftime("%d.%m.%Y"),
                record["days_left"],            # разность дат = оставшиеся дни
            ),
        )

    def show_sales_statistics(self):
        """Отчёт 3: сводная статистика продаж одним запросом."""
        self.reset_table(["Показатель", "Значение"])
        stats = self.app.db.fetchone(           # три подзапроса в одном SELECT
            """SELECT (SELECT COUNT(*) FROM clients) AS clients_count,
                      (SELECT COUNT(*) FROM subscriptions) AS subscriptions_count,
                      (SELECT COALESCE(SUM(price), 0) FROM subscriptions) AS total"""
            # COALESCE(SUM(price), 0): если абонементов нет — 0, а не NULL
        )
        values = [                              # пары «показатель → значение»
            ("Всего клиентов", str(stats["clients_count"])),
            ("Продано абонементов", str(stats["subscriptions_count"])),
            ("Общая сумма продаж", f"{stats['total']:.2f} руб."),
        ]
        self.table.setRowCount(len(values))     # столько строк, сколько показателей
        for row, (name, value) in enumerate(values):  # заполняем без fill_table (своя структура)
            self.table.setItem(row, 0, QTableWidgetItem(name))
            self.table.setItem(row, 1, QTableWidgetItem(value))


# ==========================================================================
# РАЗДЕЛ 13. ЭКРАНЫ ТРЕНЕРА — только просмотр своих данных
# ==========================================================================

class MyClientsWindow(BaseWindow):
    """Клиенты, записанные на тренировки именно этого тренера."""

    def __init__(self, app, trainer_id):
        super().__init__(app, "Мои клиенты", 860, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel("Мои клиенты")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self.table = create_table(["Дата", "Время", "Клиент", "Телефон"])
        layout.addWidget(self.table)

        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(TrainerMenu(app, trainer_id)))
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        rows = app.db.fetchall(                 # цепочка связей: schedule → schedule_clients → clients
            """SELECT s.id, s.training_date, s.training_time, c.full_name, c.phone
               FROM schedule s
               JOIN schedule_clients sc ON sc.schedule_id = s.id
               JOIN clients c ON c.id = sc.client_id
               WHERE s.trainer_id = %s          # ← фильтр «только свои» — суть ограничения тренера
               ORDER BY s.training_date, s.training_time, c.full_name""",
            (trainer_id,),
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["training_date"].strftime("%d.%m.%Y"),
                record["training_time"].strftime("%H:%M"),
                record["full_name"],
                record["phone"],
            ),
        )


class TrainerScheduleWindow(BaseWindow):
    """Расписание только своего тренера (без правок — просмотр)."""

    def __init__(self, app, trainer_id):
        super().__init__(app, "Расписание тренировок", 800, 540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel("Расписание тренировок")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self.table = create_table(["Дата", "Время", "Тип", "Место"])
        layout.addWidget(self.table)

        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(TrainerMenu(app, trainer_id)))
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        rows = app.db.fetchall(
            """SELECT s.id, s.training_date, s.training_time,
                      CASE WHEN d.name = 'Индивидуальные тренировки'
                           THEN 'Индивидуальная' ELSE 'Групповая' END AS training_type,
                      s.place
               FROM schedule s
               JOIN directions d ON d.id = s.direction_id
               WHERE s.trainer_id = %s          # ограничение: только своё расписание
               ORDER BY s.training_date, s.training_time""",
            (trainer_id,),
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["training_date"].strftime("%d.%m.%Y"),
                record["training_time"].strftime("%H:%M"),
                record["training_type"],
                record["place"],
            ),
        )


# ==========================================================================
# РАЗДЕЛ 14. ТОЧКА ВХОДА — глобальная обработка ошибок и запуск приложения
# ==========================================================================

def handle_exception(exc_type, exc_value, exc_traceback):
    """Глобальный перехватчик необработанных исключений → окно «Ошибка»."""
    QMessageBox.critical(None, "Ошибка", str(exc_value))  # None — окно без родителя


def main():
    """Запуск приложения: стиль, переводчик, подключение к БД, главное окно."""
    app = QApplication(sys.argv)                # создаём приложение Qt
    app.setStyle("Fusion")                      # стиль отрисовки (одинаковый на всех ОС)
    app.setStyleSheet(STYLE)                    # наш QSS-стиль из раздела 2
    sys.excepthook = handle_exception           # любая необработанная ошибка → окно с текстом

    # Русские подписи у стандартных кнопок диалогов Qt
    # («Да»/«Нет», «ОК», «Отмена», «Повторить» вместо английских).
    translator = QTranslator()                  # загрузчик переводов Qt
    if translator.load(                         # пробуем загрузить русский перевод qtbase
        QLocale("ru_RU"), "qtbase", "_",
        QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath),
    ):
        app.installTranslator(translator)       # подключаем — все стандартные кнопки становятся русскими

    db = None
    while db is None:                           # цикл подключения к базе
        try:
            db = Database()                     # пробуем подключиться
        except psycopg2.Error as error:         # не удалось — например, сервер не запущен
            answer = QMessageBox.question(
                None,
                "Ошибка подключения",
                f"Не удалось подключиться к базе данных:\n{error}\n\nПовторить подключение?",
                QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Cancel,  # «Повторить/Отмена»
            )
            if answer != QMessageBox.StandardButton.Retry:  # ответили «Отмена»
                return                          # — выходим из программы

    controller = Application(db)                # создаём контроллер с подключением к БД
    controller.open(RoleWindow(controller))     # открываем стартовое окно выбора роли
    sys.exit(app.exec())                        # главный цикл событий Qt (до закрытия приложения)


if __name__ == "__main__":                      # файл запущен напрямую (python разбор_кода.py)
    main()                                      # — выполняем точку входа
