import configparser
import hashlib
import hmac
import os

import bcrypt
import psycopg2
from psycopg2.extras import RealDictCursor

BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")


def hash_password(password):
    """Возвращает bcrypt-хеш пароля (соль формируется автоматически)."""
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")


def is_legacy_hash(password_hash):
    """Проверяет, что в базе остался старый SHA-256 хеш."""
    return (
        isinstance(password_hash, str)
        and len(password_hash) == 64
        and not password_hash.startswith(BCRYPT_PREFIXES)
    )


def verify_password(password, password_hash):
    """Проверяет пароль по bcrypt-хешу.

    Старые SHA-256 хеши поддерживаются до первого успешного входа,
    после чего приложение заменяет их на bcrypt.
    """
    if not password_hash:
        return False
    if password_hash.startswith(BCRYPT_PREFIXES):
        try:
            return bcrypt.checkpw(
                password.encode("utf-8"),
                password_hash.encode("utf-8"),
            )
        except ValueError:
            return False
    legacy_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy_hash, password_hash)


class Database:
    """Подключение к PostgreSQL и выполнение параметризованных запросов."""

    def __init__(self):
        config = configparser.ConfigParser()
        config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.ini")
        config.read(config_path, encoding="utf-8-sig")
        db = config["database"]
        self.conn = psycopg2.connect(
            host=db["host"],
            port=db["port"],
            dbname=db["dbname"],
            user=db["user"],
            password=db["password"],
        )
        self.user_login = None

    def fetchall(self, sql, params=()):
        """Возвращает все строки запроса."""
        with self.conn:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(sql, params)
                return cursor.fetchall()

    def fetchone(self, sql, params=()):
        """Возвращает одну строку запроса."""
        with self.conn:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(sql, params)
                return cursor.fetchone()

    def execute(self, sql, params=()):
        """Выполняет изменение данных в транзакции."""
        with self.conn:
            with self.conn.cursor() as cursor:
                cursor.execute(sql, params)
                if cursor.description:
                    return cursor.fetchone()[0]

    def set_user(self, login):
        """Передаёт логин пользователя в сессию PostgreSQL для аудита."""
        self.user_login = login or None
        self.execute(
            "SELECT set_config('app.user_login', %s, false)",
            (login or "",),
        )

    def clear_user(self):
        """Сбрасывает пользователя сессии при выходе из системы."""
        self.set_user("")

    def log_event(self, action, details=None, table_name="-",
                  record_id=None, user_login=None):
        """Записывает событие приложения в журнал audit_log."""
        login = user_login or self.user_login or "system"
        self.execute(
            """INSERT INTO audit_log
               (user_login, action, table_name, record_id, details)
               VALUES (%s, %s, %s, %s, %s)""",
            (login, action, table_name, record_id, details),
        )

    def find_user(self, role, login):
        """Возвращает учётную запись по логину для выбранной роли."""
        if role == "admin":
            return self.fetchone(
                "SELECT id, login, password_hash FROM admins WHERE login = %s",
                (login,),
            )
        return self.fetchone(
            """SELECT t.id, t.login, t.password_hash, st.name AS status
               FROM trainers t
               JOIN statuses st ON st.id = t.status_id
               WHERE t.login = %s""",
            (login,),
        )

    def update_password_hash(self, role, user_id, password_hash):
        """Заменяет устаревший хеш пароля на bcrypt после успешного входа."""
        table = "admins" if role == "admin" else "trainers"
        self.execute(
            "UPDATE " + table + " SET password_hash = %s WHERE id = %s",
            (password_hash, user_id),
        )

    def save_trainer(self, trainer_id, full_name, phone, email, login,
                     password_hash, status, direction_ids):
        """Сохраняет тренера и его направления в одной транзакции.

        Статус передаётся названием и преобразуется во внешний ключ
        status_id по справочнику statuses.
        """
        with self.conn:
            with self.conn.cursor() as cursor:
                if trainer_id is None:
                    cursor.execute(
                        """INSERT INTO trainers
                           (full_name, phone, email, login, password_hash, status_id)
                           VALUES (%s, %s, %s, %s, %s,
                                   (SELECT id FROM statuses WHERE name = %s))
                           RETURNING id""",
                        (full_name, phone, email, login, password_hash, status),
                    )
                    trainer_id = cursor.fetchone()[0]
                elif password_hash:
                    cursor.execute(
                        """UPDATE trainers SET full_name = %s, phone = %s, email = %s,
                           login = %s, password_hash = %s,
                           status_id = (SELECT id FROM statuses WHERE name = %s)
                           WHERE id = %s""",
                        (full_name, phone, email, login, password_hash, status,
                         trainer_id),
                    )
                else:
                    cursor.execute(
                        """UPDATE trainers SET full_name = %s, phone = %s, email = %s,
                           login = %s,
                           status_id = (SELECT id FROM statuses WHERE name = %s)
                           WHERE id = %s""",
                        (full_name, phone, email, login, status, trainer_id),
                    )

                cursor.execute("DELETE FROM trainer_directions WHERE trainer_id = %s", (trainer_id,))
                for direction_id in direction_ids:
                    cursor.execute(
                        "INSERT INTO trainer_directions (trainer_id, direction_id) VALUES (%s, %s)",
                        (trainer_id, direction_id),
                    )

    def save_schedule_clients(self, schedule_id, client_ids):
        """Сохраняет список клиентов, записанных на тренировку, в одной транзакции."""
        with self.conn:
            with self.conn.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM schedule_clients WHERE schedule_id = %s",
                    (schedule_id,),
                )
                for client_id in client_ids:
                    cursor.execute(
                        """INSERT INTO schedule_clients (schedule_id, client_id)
                           VALUES (%s, %s)""",
                        (schedule_id, client_id),
                    )
