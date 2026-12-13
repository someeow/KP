-- Схема базы данных «Информационная система для спортклуба»
-- Внимание: скрипт удаляет существующие таблицы и создаёт их заново.
-- Для действующей базы без потери данных используйте migrate_security.sql.

BEGIN;

DROP TABLE IF EXISTS audit_log, schedule_clients, schedule, subscriptions,
    subscription_types, trainer_directions, clients, trainers, statuses,
    directions, admins CASCADE;
DROP FUNCTION IF EXISTS fn_audit() CASCADE;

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

-- Журнал действий пользователей (аудит)
CREATE TABLE audit_log (
    id          BIGSERIAL PRIMARY KEY,
    user_login  VARCHAR(50) NOT NULL,
    action      VARCHAR(30) NOT NULL,
    table_name  VARCHAR(50) NOT NULL,
    record_id   VARCHAR(50),
    details     TEXT,
    event_time  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_clients_admin_id ON clients(admin_id);
CREATE INDEX idx_subscriptions_client_id ON subscriptions(client_id);
CREATE INDEX idx_schedule_trainer_id ON schedule(trainer_id);
CREATE INDEX idx_schedule_date ON schedule(training_date);
CREATE INDEX idx_audit_log_time ON audit_log(event_time DESC);
CREATE INDEX idx_audit_log_user ON audit_log(user_login);

-- Функция аудита: записывает изменение данных в журнал.
CREATE OR REPLACE FUNCTION fn_audit() RETURNS trigger AS $$
DECLARE
    v_record_id TEXT;
BEGIN
    IF TG_OP = 'DELETE' THEN
        v_record_id := concat_ws(':',
            to_jsonb(OLD)->>'id',
            to_jsonb(OLD)->>'schedule_id',
            to_jsonb(OLD)->>'client_id',
            to_jsonb(OLD)->>'trainer_id',
            to_jsonb(OLD)->>'direction_id');
    ELSE
        v_record_id := concat_ws(':',
            to_jsonb(NEW)->>'id',
            to_jsonb(NEW)->>'schedule_id',
            to_jsonb(NEW)->>'client_id',
            to_jsonb(NEW)->>'trainer_id',
            to_jsonb(NEW)->>'direction_id');
    END IF;

    INSERT INTO audit_log
        (user_login, action, table_name, record_id, details)
    VALUES (
        COALESCE(NULLIF(current_setting('app.user_login', true), ''), current_user),
        TG_OP,
        TG_TABLE_NAME,
        v_record_id,
        CASE TG_OP
            WHEN 'INSERT' THEN 'Добавлена запись'
            WHEN 'UPDATE' THEN 'Изменена запись'
            WHEN 'DELETE' THEN 'Удалена запись'
        END
    );

    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_clients_audit
    AFTER INSERT OR UPDATE OR DELETE ON clients
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

CREATE TRIGGER trg_trainers_audit
    AFTER INSERT OR UPDATE OR DELETE ON trainers
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

CREATE TRIGGER trg_subscriptions_audit
    AFTER INSERT OR UPDATE OR DELETE ON subscriptions
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

CREATE TRIGGER trg_schedule_audit
    AFTER INSERT OR UPDATE OR DELETE ON schedule
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

CREATE TRIGGER trg_schedule_clients_audit
    AFTER INSERT OR UPDATE OR DELETE ON schedule_clients
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

CREATE TRIGGER trg_trainer_directions_audit
    AFTER INSERT OR UPDATE OR DELETE ON trainer_directions
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

CREATE TRIGGER trg_directions_audit
    AFTER INSERT OR UPDATE OR DELETE ON directions
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

CREATE TRIGGER trg_admins_audit
    AFTER INSERT OR UPDATE OR DELETE ON admins
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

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
