-- Схема базы данных «Информационная система для спортклуба»
-- Внимание: скрипт удаляет существующие таблицы и создаёт их заново.
-- Для действующей базы без потери данных используйте migrate_security.sql.

BEGIN;

DROP TABLE IF EXISTS schedule_clients, schedule, subscriptions,
    subscription_types, trainer_directions, clients, trainers, statuses,
    directions, admins CASCADE;

CREATE TABLE directions (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(60) NOT NULL UNIQUE
);

CREATE TABLE admins (
    id            SERIAL PRIMARY KEY,
    login         VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(64) NOT NULL
);

-- Статусы клиентов и тренеров: значения вынесены в справочник,
-- что устраняет транзитивную зависимость и дублирование (3НФ).
CREATE TABLE statuses (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(20) NOT NULL UNIQUE
);

CREATE TABLE clients (
    id                SERIAL PRIMARY KEY,
    full_name         VARCHAR(100) NOT NULL,
    phone             VARCHAR(20)  NOT NULL,
    email             VARCHAR(100),
    birth_date        DATE         NOT NULL,
    -- 1 = «Активен», 2 = «Неактивен» (значения задаются сидами ниже).
    status_id         INT          NOT NULL DEFAULT 1
                      REFERENCES statuses(id),
    registration_date DATE         NOT NULL DEFAULT CURRENT_DATE,
    -- Администратор, зарегистрировавший клиента. Связывает admins с clients.
    admin_id          INT REFERENCES admins(id) ON DELETE SET NULL
);

CREATE TABLE trainers (
    id            SERIAL PRIMARY KEY,
    full_name     VARCHAR(100) NOT NULL,
    phone         VARCHAR(20),
    email         VARCHAR(100),
    login         VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(64)  NOT NULL,
    status_id     INT          NOT NULL DEFAULT 1
                  REFERENCES statuses(id)
);

-- Закрепление тренеров за направлениями
CREATE TABLE trainer_directions (
    trainer_id   INT NOT NULL REFERENCES trainers(id)   ON DELETE CASCADE,
    direction_id INT NOT NULL REFERENCES directions(id) ON DELETE CASCADE,
    PRIMARY KEY (trainer_id, direction_id)
);

CREATE TABLE subscription_types (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(20) NOT NULL UNIQUE
);

CREATE TABLE subscriptions (
    id         SERIAL PRIMARY KEY,
    client_id  INT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    type_id    INT NOT NULL REFERENCES subscription_types(id) ON DELETE CASCADE,
    start_date DATE        NOT NULL,
    end_date   DATE        NOT NULL,
    price      NUMERIC(10, 2) NOT NULL,
    CONSTRAINT chk_subscription_price CHECK (price >= 0),
    CONSTRAINT chk_subscription_dates CHECK (end_date >= start_date)
);

CREATE TABLE schedule (
    id            SERIAL PRIMARY KEY,
    direction_id  INT  NOT NULL REFERENCES directions(id),
    trainer_id    INT  NOT NULL REFERENCES trainers(id) ON DELETE CASCADE,
    training_date DATE NOT NULL,
    training_time TIME NOT NULL,
    place         VARCHAR(100) NOT NULL,
    CONSTRAINT chk_schedule_place CHECK (length(trim(place)) > 0)
);

-- Клиенты, записанные на тренировку
CREATE TABLE schedule_clients (
    schedule_id INT NOT NULL REFERENCES schedule(id) ON DELETE CASCADE,
    client_id   INT NOT NULL REFERENCES clients(id)  ON DELETE CASCADE,
    PRIMARY KEY (schedule_id, client_id)
);

CREATE INDEX idx_clients_admin_id ON clients(admin_id);
CREATE INDEX idx_subscriptions_client_id ON subscriptions(client_id);
CREATE INDEX idx_schedule_trainer_id ON schedule(trainer_id);
CREATE INDEX idx_schedule_date ON schedule(training_date);

INSERT INTO directions (name) VALUES
    ('Индивидуальные тренировки'),
    ('Групповые занятия');

-- Справочник статусов: первый запись получает id = 1 («Активен»),
-- на неё ссылается DEFAULT 1 в таблицах clients и trainers.
INSERT INTO statuses (name) VALUES
    ('Активен'),
    ('Неактивен');

INSERT INTO subscription_types (name) VALUES
    ('Разовый'),
    ('Месячный'),
    ('Годовой');

-- Учётная запись администратора: логин admin, пароль admin.
-- Пароль хранится в виде bcrypt-хеша.
INSERT INTO admins (login, password_hash) VALUES
    ('admin', '$2b$12$5hsT/Pn/1jfwOcDu.S50NuhGEzOk.1PuCHtjatEcC6ECL0PURfnxm');

COMMIT;
