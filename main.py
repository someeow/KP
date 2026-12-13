import sys
from datetime import date, timedelta

import psycopg2
from PyQt6.QtCore import (
    QDate, QLibraryInfo, QLocale, QRegularExpression, QTime, Qt, QTranslator,
)
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDateEdit, QDialog,
    QDoubleSpinBox, QFormLayout, QHBoxLayout, QHeaderView, QInputDialog, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QRadioButton,
    QSpinBox, QTableWidget, QTableWidgetItem, QTimeEdit, QVBoxLayout, QWidget,
)

from database import (
    Database, hash_password, is_legacy_hash, verify_password,
)

STYLE = """
QWidget {
    background: #f4f6fb;
    color: #2b2f3a;
    font-family: "Segoe UI";
    font-size: 14px;
}
QLabel#Title { font-size: 22px; font-weight: 600; color: #1e2a4a; }
QLabel#Welcome { font-size: 26px; font-weight: 600; color: #1e2a4a; }
QLabel#Subtitle { color: #6b7280; }
QPushButton {
    background: #3f6ae0;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
}
QPushButton:hover { background: #3257bb; }
QPushButton:pressed { background: #29489b; }
QPushButton#secondary { background: #e3e8f2; color: #2b2f3a; }
QPushButton#secondary:hover { background: #d3dbeb; }
QLineEdit, QComboBox, QDateEdit, QTimeEdit, QSpinBox, QDoubleSpinBox {
    background: #ffffff;
    border: 1px solid #ccd4e3;
    border-radius: 5px;
    padding: 5px 7px;
    min-height: 24px;
}
QTableWidget {
    background: #ffffff;
    border: 1px solid #ccd4e3;
    border-radius: 6px;
    gridline-color: #e6eaf2;
}
QHeaderView::section {
    background: #e9eef8;
    color: #33415c;
    border: none;
    padding: 6px;
    font-weight: 600;
}
QTableWidget::item:selected { background: #dbe5ff; color: #1e2a4a; }
"""


def center_window(window):
    """Размещает окно по центру экрана."""
    screen = QApplication.primaryScreen().availableGeometry()
    window.move(screen.center() - window.rect().center())


def set_name_validator(edit):
    """В поле ФИО можно вводить только буквы (латиница и кириллица),
    пробелы и дефисы — цифры и прочие символы не принимаются."""
    pattern = QRegularExpression(r"^[A-Za-zА-Яа-яЁё\-\s]*$")
    edit.setValidator(QRegularExpressionValidator(pattern, edit))


def set_phone_validator(edit):
    """В поле телефона можно вводить только цифры и знак «+»."""
    pattern = QRegularExpression(r"^[+\d]*$")
    edit.setValidator(QRegularExpressionValidator(pattern, edit))


def make_button(text, secondary=False, width=None):
    button = QPushButton(text)
    if secondary:
        button.setObjectName("secondary")
    if width:
        button.setFixedWidth(width)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def make_menu_button(text):
    button = make_button(text, width=280)
    button.setFixedHeight(42)
    return button


def create_table(headers):
    """Создаёт таблицу для вывода данных."""
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.verticalHeader().setVisible(False)
    table.setSortingEnabled(True)
    return table


def fill_table(table, rows, values):
    """Заполняет таблицу; идентификатор записи хранится в первой ячейке."""
    table.setSortingEnabled(False)
    table.setRowCount(0)
    for record in rows:
        row = table.rowCount()
        table.insertRow(row)
        for column, value in enumerate(values(record)):
            item = QTableWidgetItem(str(value))
            if column == 0:
                item.setData(Qt.ItemDataRole.UserRole, record["id"])
            table.setItem(row, column, item)
    table.setSortingEnabled(True)


def selected_id(table):
    row = table.currentRow()
    if row < 0:
        return None
    return table.item(row, 0).data(Qt.ItemDataRole.UserRole)


def format_specialization(directions):
    if len(directions) == 2:
        return "Оба направления"
    return directions[0] if directions else "—"


class BaseWindow(QWidget):
    def __init__(self, app, title, width, height):
        super().__init__()
        self.app = app
        self.setWindowTitle(title)
        self.resize(width, height)
        center_window(self)

    def require_admin(self):
        """Запрет изменять данные для роли, отличной от администратора."""
        if self.app.role != "admin":
            QMessageBox.warning(
                self, "Доступ запрещён",
                "Операция доступна только администратору.",
            )
            return False
        return True


class Application:
    def __init__(self, db):
        self.db = db
        self.window = None
        self.role = None
        self.user_id = None
        self.user_login = None
        self.admin_id = None
        self.trainer_id = None
        self.directions = db.fetchall("SELECT id, name FROM directions ORDER BY id")

    def open(self, window):
        previous = self.window
        self.window = window
        window.showMaximized()
        if previous is not None:
            previous.close()

    def start_session(self, role, login, user_id):
        """Открывает сессию для пользователя выбранной роли."""
        self.role = role
        self.user_login = login
        self.user_id = user_id
        self.admin_id = user_id if role == "admin" else None
        self.trainer_id = user_id if role == "trainer" else None
        self.db.set_user(login)

    def reset_session(self):
        """Закрывает текущую сессию."""
        self.role = None
        self.user_id = None
        self.user_login = None
        self.admin_id = None
        self.trainer_id = None
        self.db.clear_user()


class RoleWindow(BaseWindow):
    def __init__(self, app):
        super().__init__(app, "Информационная система для спортклуба", 440, 380)
        app.reset_session()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 44, 36, 28)
        layout.setSpacing(12)

        welcome = QLabel("Добро пожаловать в систему!")
        welcome.setObjectName("Welcome")
        welcome.setAlignment(Qt.AlignmentFlag.AlignCenter)

        question = QLabel("Выберите вашу роль:")
        question.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()
        layout.addWidget(welcome)
        layout.addSpacing(14)
        layout.addWidget(question)
        layout.addSpacing(10)

        admin_button = make_menu_button("Администратор")
        admin_button.clicked.connect(
            lambda: app.open(LoginWindow(app, "admin", "Администратор"))
        )
        trainer_button = make_menu_button("Тренер")
        trainer_button.clicked.connect(
            lambda: app.open(LoginWindow(app, "trainer", "Тренер"))
        )
        exit_button = make_menu_button("Выход")
        exit_button.clicked.connect(QApplication.quit)

        layout.addWidget(admin_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(trainer_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(28)
        layout.addWidget(exit_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()


class LoginWindow(BaseWindow):
    def __init__(self, app, role, role_name):
        super().__init__(app, "Авторизация", 440, 340)
        self.role = role

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Форма ограничена по ширине и центрируется на экране
        container = QWidget()
        container.setMaximumWidth(520)
        inner = QVBoxLayout(container)
        inner.setContentsMargins(20, 0, 20, 0)
        inner.setSpacing(10)

        role_label = QLabel(f"Роль: {role_name}")
        role_label.setObjectName("Subtitle")
        role_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        prompt = QLabel("Введите учётные данные:")
        prompt.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.login = QLineEdit()
        self.login.setPlaceholderText("Логин")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Пароль")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.login.returnPressed.connect(self.do_login)
        self.password.returnPressed.connect(self.do_login)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.addRow("Логин:", self.login)
        form.addRow("Пароль:", self.password)

        login_button = make_button("Войти", width=150)
        login_button.clicked.connect(self.do_login)
        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: self.app.open(RoleWindow(self.app)))

        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(login_button)
        buttons.addWidget(back_button)
        buttons.addStretch()

        inner.addWidget(role_label)
        inner.addSpacing(16)
        inner.addWidget(prompt)
        inner.addLayout(form)
        inner.addSpacing(18)
        inner.addLayout(buttons)

        layout.addStretch()
        layout.addWidget(container, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()

    def do_login(self):
        login = self.login.text().strip()
        password = self.password.text()
        if not login or not password:
            QMessageBox.warning(self, "Ошибка", "Введите логин и пароль.")
            return

        user = self.app.db.find_user(self.role, login)
        if user is None or not verify_password(password, user["password_hash"]):
            self.app.db.log_event(
                "LOGIN_FAILED",
                details="Неверный логин или пароль",
                user_login=login,
            )
            QMessageBox.warning(self, "Ошибка", "Неверный логин или пароль.")
            self.password.clear()
            self.password.setFocus()
            return

        if self.role == "trainer" and user["status"] != "Активен":
            self.app.db.log_event(
                "LOGIN_FAILED",
                details="Учётная запись тренера неактивна",
                user_login=login,
            )
            QMessageBox.warning(self, "Ошибка", "Учётная запись тренера неактивна.")
            self.password.clear()
            self.password.setFocus()
            return

        # Открываем сессию: логин передаётся в сессию PostgreSQL для аудита.
        self.app.start_session(self.role, login, user["id"])

        # Заменяем устаревший SHA-256 хеш пароля на bcrypt.
        if is_legacy_hash(user["password_hash"]):
            self.app.db.update_password_hash(
                self.role, user["id"], hash_password(password)
            )

        self.app.db.log_event("LOGIN", details="Успешный вход в систему")

        if self.role == "admin":
            self.app.open(AdminMenu(self.app))
        else:
            self.app.open(TrainerMenu(self.app, user["id"]))


class AdminMenu(BaseWindow):
    def __init__(self, app):
        super().__init__(app, "Главное меню", 440, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(8)

        title = QLabel("Главное меню")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        role = QLabel("Роль: Администратор")
        role.setObjectName("Subtitle")
        role.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()
        layout.addWidget(title)
        layout.addWidget(role)

        buttons = [
            ("Клиенты", lambda: app.open(ClientsWindow(app))),
            ("Тренеры", lambda: app.open(TrainersWindow(app))),
            ("Абонементы", lambda: app.open(SubscriptionsWindow(app))),
            ("Направления", lambda: app.open(DirectionsWindow(app))),
            ("Расписание", lambda: app.open(ScheduleWindow(app))),
            ("Отчёты", lambda: app.open(ReportsWindow(app))),
            ("Выход", lambda: app.open(RoleWindow(app))),
        ]
        for text, handler in buttons:
            button = make_menu_button(text)
            button.clicked.connect(handler)
            layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()


class TrainerMenu(BaseWindow):
    def __init__(self, app, trainer_id):
        super().__init__(app, "Главное меню", 440, 380)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(10)

        title = QLabel("Главное меню")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        role = QLabel("Роль: Тренер")
        role.setObjectName("Subtitle")
        role.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()
        layout.addWidget(title)
        layout.addWidget(role)

        clients_button = make_menu_button("Мои клиенты")
        clients_button.clicked.connect(
            lambda: app.open(MyClientsWindow(app, trainer_id))
        )
        schedule_button = make_menu_button("Расписание")
        schedule_button.clicked.connect(
            lambda: app.open(TrainerScheduleWindow(app, trainer_id))
        )
        exit_button = make_menu_button("Выход")
        exit_button.clicked.connect(lambda: app.open(RoleWindow(app)))

        layout.addWidget(clients_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(schedule_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(24)
        layout.addWidget(exit_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()


class ClientsWindow(BaseWindow):
    def __init__(self, app):
        super().__init__(app, "Управление клиентами", 900, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        search = QHBoxLayout()
        search.addWidget(QLabel("Поиск:"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("ФИО или телефон")
        self.search.returnPressed.connect(self.load_clients)
        search.addWidget(self.search, 1)
        find_button = make_button("Найти", width=100)
        find_button.clicked.connect(self.load_clients)
        search.addWidget(find_button)
        layout.addLayout(search)

        self.table = create_table(
            ["ФИО", "Телефон", "Email", "Дата рождения", "Статус", "Абонемент"]
        )
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        add_button = make_button("Добавить", width=130)
        add_button.clicked.connect(self.add_client)
        edit_button = make_button("Редактировать", width=150)
        edit_button.clicked.connect(self.edit_client)
        delete_button = make_button("Удалить", width=110)
        delete_button.clicked.connect(self.delete_client)
        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(AdminMenu(app)))

        buttons.addStretch()
        buttons.addWidget(add_button)
        buttons.addWidget(edit_button)
        buttons.addWidget(delete_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.load_clients()

    def load_clients(self):
        text = self.search.text().strip()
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
            (f"%{text}%", text),
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["full_name"],
                record["phone"],
                record["email"],
                record["birth_date"].strftime("%d.%m.%Y"),
                record["status"],
                record["subscription_status"],
            ),
        )

    def add_client(self):
        if not self.require_admin():
            return
        dialog = ClientDialog(self, self.app.db, admin_id=self.app.admin_id)
        if dialog.exec():
            self.load_clients()

    def edit_client(self):
        if not self.require_admin():
            return
        client_id = selected_id(self.table)
        if client_id is None:
            QMessageBox.information(self, "Клиенты", "Выберите клиента в таблице.")
            return
        client = self.app.db.fetchone(
            """SELECT c.*, st.name AS status FROM clients c
               JOIN statuses st ON st.id = c.status_id WHERE c.id = %s""",
            (client_id,),
        )
        dialog = ClientDialog(self, self.app.db, client, self.app.admin_id)
        if dialog.exec():
            self.load_clients()

    def delete_client(self):
        if not self.require_admin():
            return
        client_id = selected_id(self.table)
        if client_id is None:
            QMessageBox.information(self, "Клиенты", "Выберите клиента в таблице.")
            return
        answer = QMessageBox.question(
            self, "Удаление", "Удалить выбранного клиента?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.app.db.execute("DELETE FROM clients WHERE id = %s", (client_id,))
        self.load_clients()


class ClientDialog(QDialog):
    def __init__(self, parent, db, client=None, admin_id=None):
        super().__init__(parent)
        self.db = db
        self.client = client
        self.admin_id = admin_id
        self.setWindowTitle("Редактирование клиента" if client else "Добавление нового клиента")
        self.resize(440, 430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Заполните данные клиента")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.full_name = QLineEdit()
        set_name_validator(self.full_name)
        self.phone = QLineEdit()
        set_phone_validator(self.phone)
        self.email = QLineEdit()
        self.birth_date = QDateEdit(QDate(2000, 1, 1))
        self.birth_date.setCalendarPopup(True)
        self.birth_date.setDisplayFormat("dd.MM.yyyy")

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
        form.addRow("Дата рождения:", self.birth_date)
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

        if client:
            self.full_name.setText(client["full_name"])
            self.phone.setText(client["phone"])
            self.email.setText(client["email"] or "")
            birth = client["birth_date"]
            self.birth_date.setDate(QDate(birth.year, birth.month, birth.day))
            if client["status"] == "Активен":
                self.active.setChecked(True)
            else:
                self.inactive.setChecked(True)

    def save(self):
        full_name = self.full_name.text().strip()
        phone = self.phone.text().strip()
        if not full_name or not phone:
            QMessageBox.warning(self, "Ошибка", "Заполните ФИО и телефон.")
            return

        email = self.email.text().strip() or None
        birth_date = self.birth_date.date().toPyDate()
        status = "Активен" if self.active.isChecked() else "Неактивен"

        try:
            if self.client:
                self.db.execute(
                    """UPDATE clients SET full_name = %s, phone = %s, email = %s,
                       birth_date = %s,
                       status_id = (SELECT id FROM statuses WHERE name = %s),
                       admin_id = COALESCE(admin_id, %s) WHERE id = %s""",
                    (full_name, phone, email, birth_date, status, self.admin_id,
                     self.client["id"]),
                )
            else:
                self.db.execute(
                    """INSERT INTO clients
                       (full_name, phone, email, birth_date, status_id, admin_id)
                       VALUES (%s, %s, %s, %s,
                               (SELECT id FROM statuses WHERE name = %s), %s)""",
                    (full_name, phone, email, birth_date, status, self.admin_id),
                )
        except Exception as error:
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.accept()


class TrainersWindow(BaseWindow):
    def __init__(self, app):
        super().__init__(app, "Управление тренерами", 940, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        search = QHBoxLayout()
        search.addWidget(QLabel("Поиск:"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("ФИО тренера")
        self.search.returnPressed.connect(self.load_trainers)
        search.addWidget(self.search, 1)
        find_button = make_button("Найти", width=100)
        find_button.clicked.connect(self.load_trainers)
        search.addWidget(find_button)
        layout.addLayout(search)

        self.table = create_table(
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

        self.load_trainers()

    def load_trainers(self):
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
            (f"%{text}%",),
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["full_name"],
                record["phone"],
                record["email"],
                format_specialization(record["directions"]),
                record["login"],
                record["status"],
            ),
        )

    def add_trainer(self):
        if not self.require_admin():
            return
        dialog = TrainerDialog(self, self.app.db)
        if dialog.exec():
            self.load_trainers()

    def edit_trainer(self):
        if not self.require_admin():
            return
        trainer_id = selected_id(self.table)
        if trainer_id is None:
            QMessageBox.information(self, "Тренеры", "Выберите тренера в таблице.")
            return
        trainer = self.app.db.fetchone(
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
        answer = QMessageBox.question(
            self, "Удаление", "Удалить выбранного тренера?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.app.db.execute("DELETE FROM trainers WHERE id = %s", (trainer_id,))
        self.load_trainers()


class TrainerDialog(QDialog):
    def __init__(self, parent, db, trainer=None):
        super().__init__(parent)
        self.db = db
        self.trainer = trainer
        self.setWindowTitle("Редактирование тренера" if trainer else "Добавление нового тренера")
        self.resize(460, 530)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Заполните данные тренера")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.full_name = QLineEdit()
        set_name_validator(self.full_name)
        self.phone = QLineEdit()
        set_phone_validator(self.phone)
        self.email = QLineEdit()
        self.specialization = QComboBox()
        self.specialization.addItems(["Индивидуальные", "Групповые", "Оба направления"])
        self.login = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText(
            "Оставьте пустым, чтобы не менять" if trainer else "Введите пароль"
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

        self.directions = db.fetchall("SELECT id, name FROM directions ORDER BY id")
        if trainer:
            self.full_name.setText(trainer["full_name"])
            self.phone.setText(trainer["phone"] or "")
            self.email.setText(trainer["email"] or "")
            self.login.setText(trainer["login"])
            if trainer["status"] == "Активен":
                self.active.setChecked(True)
            else:
                self.inactive.setChecked(True)

            linked = {
                row["direction_id"]
                for row in db.fetchall(
                    "SELECT direction_id FROM trainer_directions WHERE trainer_id = %s",
                    (trainer["id"],),
                )
            }
            individual_id = next(
                (d["id"] for d in self.directions if d["name"] == "Индивидуальные тренировки"), None
            )
            group_id = next(
                (d["id"] for d in self.directions if d["name"] == "Групповые занятия"), None
            )
            if len(linked) == 2:
                self.specialization.setCurrentIndex(2)
            elif group_id in linked and individual_id not in linked:
                self.specialization.setCurrentIndex(1)
            else:
                self.specialization.setCurrentIndex(0)

    def save(self):
        full_name = self.full_name.text().strip()
        login = self.login.text().strip()
        password = self.password.text()
        if not full_name or not login:
            QMessageBox.warning(self, "Ошибка", "Заполните ФИО и логин.")
            return
        if self.trainer is None and not password:
            QMessageBox.warning(self, "Ошибка", "Введите пароль.")
            return

        index = self.specialization.currentIndex()
        if index == 0:
            names = ["Индивидуальные тренировки"]
        elif index == 1:
            names = ["Групповые занятия"]
        else:
            names = ["Индивидуальные тренировки", "Групповые занятия"]
        direction_ids = [d["id"] for d in self.directions if d["name"] in names]

        status = "Активен" if self.active.isChecked() else "Неактивен"
        password_hash = hash_password(password) if password else None
        phone = self.phone.text().strip() or None
        email = self.email.text().strip() or None

        try:
            self.db.save_trainer(
                self.trainer["id"] if self.trainer else None,
                full_name, phone, email, login, password_hash, status, direction_ids,
            )
        except psycopg2.errors.UniqueViolation:
            QMessageBox.warning(self, "Ошибка", "Такой логин уже используется.")
            return
        except Exception as error:
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.accept()


class SubscriptionsWindow(BaseWindow):
    def __init__(self, app):
        super().__init__(app, "Управление абонементами", 940, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Фильтр по статусу:"))
        self.status_filter = QComboBox()
        self.status_filter.addItem("Все абонементы", "all")
        self.status_filter.addItem("Активен", "active")
        self.status_filter.addItem("Истёк", "expired")
        filter_layout.addWidget(self.status_filter)
        apply_button = make_button("Применить", width=120)
        apply_button.clicked.connect(self.load_subscriptions)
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
        filter_button.clicked.connect(self.choose_status)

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
        options = ["Все абонементы", "Активен", "Истёк"]
        title, accepted = QInputDialog.getItem(
            self, "Фильтр по статусу", "Статус:", options,
            self.status_filter.currentIndex(), False
        )
        if accepted and title:
            self.status_filter.setCurrentIndex(options.index(title))
            self.load_subscriptions()

    def load_subscriptions(self):
        status = self.status_filter.currentData()
        condition = ""
        if status == "active":
            condition = "WHERE s.end_date >= CURRENT_DATE"
        elif status == "expired":
            condition = "WHERE s.end_date < CURRENT_DATE"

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
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["full_name"],
                record["type"],
                record["start_date"].strftime("%d.%m.%Y"),
                record["end_date"].strftime("%d.%m.%Y"),
                f"{record['price']:.2f}",
                record["status"],
            ),
        )

    def add_subscription(self):
        if not self.require_admin():
            return
        if not self.app.db.fetchone("SELECT id FROM clients LIMIT 1"):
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
        subscription = self.app.db.fetchone(
            "SELECT * FROM subscriptions WHERE id = %s", (subscription_id,)
        )
        dialog = ExtendSubscriptionDialog(self, subscription)
        if dialog.exec():
            days = dialog.days.value()
            cost = dialog.price.value()
            # Продление начинается с текущей даты окончания или с сегодняшнего дня
            new_end = max(subscription["end_date"], date.today()) + timedelta(days=days)
            self.app.db.execute(
                "UPDATE subscriptions SET end_date = %s, price = price + %s WHERE id = %s",
                (new_end, cost, subscription_id),
            )
            self.load_subscriptions()


class SubscriptionDialog(QDialog):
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

        self.client = QComboBox()
        for client in db.fetchall("SELECT id, full_name FROM clients ORDER BY full_name"):
            self.client.addItem(client["full_name"], client["id"])

        self.type = QComboBox()
        # Типы абонементов хранятся в справочнике subscription_types.
        for item in db.fetchall(
            "SELECT id, name FROM subscription_types ORDER BY id"
        ):
            self.type.addItem(item["name"], item["id"])

        self.start_date = QDateEdit(QDate.currentDate())
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("dd.MM.yyyy")

        self.days = QSpinBox()
        self.days.setRange(1, 3650)
        self.days.setValue(30)

        self.price = QDoubleSpinBox()
        self.price.setRange(0, 1000000)
        self.price.setDecimals(2)
        self.price.setSuffix(" руб.")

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
        start = self.start_date.date().toPyDate()
        end = start + timedelta(days=self.days.value())
        try:
            self.db.execute(
                """INSERT INTO subscriptions
                   (client_id, type_id, start_date, end_date, price)
                   VALUES (%s, %s, %s, %s, %s)""",
                (self.client.currentData(), self.type.currentData(), start, end,
                 self.price.value()),
            )
        except Exception as error:
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.accept()


class ExtendSubscriptionDialog(QDialog):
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
        current = QLabel(
            f"Текущая дата окончания: {subscription['end_date'].strftime('%d.%m.%Y')}"
        )
        current.setObjectName("Subtitle")
        current.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.days = QSpinBox()
        self.days.setRange(1, 3650)
        duration = (subscription["end_date"] - subscription["start_date"]).days
        self.days.setValue(max(duration, 1))

        self.price = QDoubleSpinBox()
        self.price.setRange(0, 1000000)
        self.price.setDecimals(2)
        self.price.setSuffix(" руб.")
        self.price.setValue(float(subscription["price"]))

        form = QFormLayout()
        form.addRow("Срок продления (дней):", self.days)
        form.addRow("Стоимость продления:", self.price)

        buttons = QHBoxLayout()
        save_button = make_button("Продлить", width=140)
        save_button.clicked.connect(self.accept)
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


class DirectionsWindow(BaseWindow):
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

        for direction in app.directions:
            button = make_menu_button(direction["name"])
            button.clicked.connect(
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
    def __init__(self, app, direction):
        super().__init__(app, f"Тренеры: {direction['name']}", 760, 520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel(f"Тренеры: {direction['name']}")
        title.setObjectName("Title")
        self.table = create_table(["ФИО", "Телефон", "Статус"])
        layout.addWidget(title)
        layout.addWidget(self.table)

        back_button = make_button("Назад к выбору направления", True, 230)
        back_button.clicked.connect(lambda: app.open(DirectionsWindow(app)))
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        rows = app.db.fetchall(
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


class ScheduleWindow(BaseWindow):
    def __init__(self, app):
        super().__init__(app, "Управление расписанием", 960, 620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel("Управление расписанием")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Фильтр по дате:"))
        self.date_edit = QDateEdit(QDate.currentDate())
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
            (self.date_edit.date().toPyDate(),),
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
                record["clients_count"],
            ),
        )

    def add_training(self):
        if not self.require_admin():
            return
        if not self.app.db.fetchone("SELECT id FROM trainers LIMIT 1"):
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
        training = self.app.db.fetchone(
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
        answer = QMessageBox.question(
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
        dialog = EnrollClientsDialog(self, self.app.db, schedule_id)
        if dialog.exec():
            self.load_schedule()


class EnrollClientsDialog(QDialog):
    """Выбор клиентов, записанных на выбранную тренировку."""

    def __init__(self, parent, db, schedule_id):
        super().__init__(parent)
        self.db = db
        self.schedule_id = schedule_id
        self.setWindowTitle("Запись клиентов на тренировку")
        self.resize(420, 460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Отметьте клиентов для записи")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        clients = db.fetchall(
            """SELECT c.id, c.full_name FROM clients c
               JOIN statuses st ON st.id = c.status_id
               WHERE st.name = 'Активен' ORDER BY c.full_name"""
        )
        enrolled = {
            row["client_id"]
            for row in db.fetchall(
                "SELECT client_id FROM schedule_clients WHERE schedule_id = %s",
                (schedule_id,),
            )
        }
        for client in clients:
            item = QListWidgetItem(client["full_name"])
            item.setData(Qt.ItemDataRole.UserRole, client["id"])
            self.list.addItem(item)
            if client["id"] in enrolled:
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
        client_ids = [item.data(Qt.ItemDataRole.UserRole) for item in self.list.selectedItems()]
        try:
            self.db.save_schedule_clients(self.schedule_id, client_ids)
        except Exception as error:
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.accept()


class ScheduleDialog(QDialog):
    def __init__(self, parent, db, directions, training=None):
        super().__init__(parent)
        self.db = db
        self.training = training
        self.setWindowTitle("Редактирование тренировки" if training else "Добавление тренировки")
        self.resize(440, 430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Заполните данные тренировки")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.type = QComboBox()
        self.type.addItems(["Индивидуальная", "Групповая"])
        self.trainer = QComboBox()
        for trainer in db.fetchall("SELECT id, full_name FROM trainers ORDER BY full_name"):
            self.trainer.addItem(trainer["full_name"], trainer["id"])

        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.time_edit = QTimeEdit(QTime(10, 0))
        self.time_edit.setDisplayFormat("HH:mm")
        self.place = QLineEdit()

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

        self.individual_id = next(
            (d["id"] for d in directions if d["name"] == "Индивидуальные тренировки"), None
        )
        self.group_id = next(
            (d["id"] for d in directions if d["name"] == "Групповые занятия"), None
        )

        if training:
            self.type.setCurrentIndex(0 if training["direction_id"] == self.individual_id else 1)
            index = self.trainer.findData(training["trainer_id"])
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
        if not place:
            QMessageBox.warning(self, "Ошибка", "Укажите место проведения.")
            return

        direction_id = self.individual_id if self.type.currentIndex() == 0 else self.group_id
        values = (
            direction_id,
            self.trainer.currentData(),
            self.date_edit.date().toPyDate(),
            self.time_edit.time().toPyTime(),
            place,
        )
        try:
            if self.training:
                self.db.execute(
                    """UPDATE schedule SET direction_id = %s, trainer_id = %s,
                       training_date = %s, training_time = %s, place = %s WHERE id = %s""",
                    values + (self.training["id"],),
                )
            else:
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


class ReportsWindow(BaseWindow):
    def __init__(self, app):
        super().__init__(app, "Отчёты", 940, 620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel("Отчёты")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        question = QLabel("Выберите тип отчёта:")

        buttons = QHBoxLayout()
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

        self.table = create_table(["Показатель", "Значение"])
        layout.addWidget(title)
        layout.addWidget(question)
        layout.addLayout(buttons)
        layout.addWidget(self.table)

        back_button = make_button("Назад в меню", True, 150)
        back_button.clicked.connect(lambda: app.open(AdminMenu(app)))
        layout.addWidget(back_button, alignment=Qt.AlignmentFlag.AlignHCenter)

    def reset_table(self, headers):
        self.table.setSortingEnabled(False)
        self.table.clear()
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(0)

    def show_active_clients(self):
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
        )
        fill_table(
            self.table,
            rows,
            lambda record: (
                record["full_name"],
                record["type"],
                record["end_date"].strftime("%d.%m.%Y"),
                record["days_left"],
            ),
        )

    def show_sales_statistics(self):
        self.reset_table(["Показатель", "Значение"])
        stats = self.app.db.fetchone(
            """SELECT (SELECT COUNT(*) FROM clients) AS clients_count,
                      (SELECT COUNT(*) FROM subscriptions) AS subscriptions_count,
                      (SELECT COALESCE(SUM(price), 0) FROM subscriptions) AS total"""
        )
        values = [
            ("Всего клиентов", str(stats["clients_count"])),
            ("Продано абонементов", str(stats["subscriptions_count"])),
            ("Общая сумма продаж", f"{stats['total']:.2f} руб."),
        ]
        self.table.setRowCount(len(values))
        for row, (name, value) in enumerate(values):
            self.table.setItem(row, 0, QTableWidgetItem(name))
            self.table.setItem(row, 1, QTableWidgetItem(value))


class MyClientsWindow(BaseWindow):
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

        rows = app.db.fetchall(
            """SELECT s.id, s.training_date, s.training_time, c.full_name, c.phone
               FROM schedule s
               JOIN schedule_clients sc ON sc.schedule_id = s.id
               JOIN clients c ON c.id = sc.client_id
               WHERE s.trainer_id = %s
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
               WHERE s.trainer_id = %s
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


def handle_exception(exc_type, exc_value, exc_traceback):
    QMessageBox.critical(None, "Ошибка", str(exc_value))


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    sys.excepthook = handle_exception

    # Русские подписи у стандартных кнопок диалогов Qt
    # («Да»/«Нет», «ОК», «Отмена», «Повторить» вместо английских).
    translator = QTranslator()
    if translator.load(
        QLocale("ru_RU"), "qtbase", "_",
        QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath),
    ):
        app.installTranslator(translator)

    db = None
    while db is None:
        try:
            db = Database()
        except psycopg2.Error as error:
            answer = QMessageBox.question(
                None,
                "Ошибка подключения",
                f"Не удалось подключиться к базе данных:\n{error}\n\nПовторить подключение?",
                QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Retry:
                return

    controller = Application(db)
    controller.open(RoleWindow(controller))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
