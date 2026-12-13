-- Безопасная миграция действующей базы sportclub.
-- Не удаляет данные: добавляет связь администратора, CHECK-ограничения,
-- журнал audit_log, триггеры аудита, справочники subscription_types и
-- statuses (третья нормальная форма).
-- Запуск: psql -U postgres -d sportclub -f migrate_security.sql

BEGIN;

-- 1. Связь таблицы администраторов с клиентами -----------------------------
ALTER TABLE clients ADD COLUMN IF NOT EXISTS admin_id INT;

-- Существующих клиентов привязываем к первому администратору.
UPDATE clients
SET admin_id = (SELECT id FROM admins ORDER BY id LIMIT 1)
WHERE admin_id IS NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'clients_admin_id_fkey'
          AND conrelid = 'clients'::regclass
    ) THEN
        ALTER TABLE clients
            ADD CONSTRAINT clients_admin_id_fkey
            FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE SET NULL;
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_clients_admin_id ON clients(admin_id);

COMMENT ON COLUMN clients.admin_id IS
    'Администратор, зарегистрировавший клиента';

-- 2. CHECK-ограничения целостности ----------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_subscription_price') THEN
        ALTER TABLE subscriptions ADD CONSTRAINT chk_subscription_price
            CHECK (price >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_subscription_dates') THEN
        ALTER TABLE subscriptions ADD CONSTRAINT chk_subscription_dates
            CHECK (end_date >= start_date);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_schedule_place') THEN
        ALTER TABLE schedule ADD CONSTRAINT chk_schedule_place
            CHECK (length(trim(place)) > 0);
    END IF;
END
$$;

-- 3. Журнал действий -------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_log (
    id          BIGSERIAL PRIMARY KEY,
    user_login  VARCHAR(50) NOT NULL,
    action      VARCHAR(30) NOT NULL,
    table_name  VARCHAR(50) NOT NULL,
    record_id   VARCHAR(50),
    details     TEXT,
    event_time  TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS user_login VARCHAR(50);
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS action VARCHAR(30);
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS table_name VARCHAR(50);
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS record_id VARCHAR(50);
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS details TEXT;
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS event_time TIMESTAMPTZ DEFAULT now();

CREATE INDEX IF NOT EXISTS idx_audit_log_time ON audit_log(event_time DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_user ON audit_log(user_login);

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

DROP TRIGGER IF EXISTS trg_clients_audit ON clients;
CREATE TRIGGER trg_clients_audit
    AFTER INSERT OR UPDATE OR DELETE ON clients
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

DROP TRIGGER IF EXISTS trg_trainers_audit ON trainers;
CREATE TRIGGER trg_trainers_audit
    AFTER INSERT OR UPDATE OR DELETE ON trainers
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

DROP TRIGGER IF EXISTS trg_subscriptions_audit ON subscriptions;
CREATE TRIGGER trg_subscriptions_audit
    AFTER INSERT OR UPDATE OR DELETE ON subscriptions
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

DROP TRIGGER IF EXISTS trg_schedule_audit ON schedule;
CREATE TRIGGER trg_schedule_audit
    AFTER INSERT OR UPDATE OR DELETE ON schedule
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

DROP TRIGGER IF EXISTS trg_schedule_clients_audit ON schedule_clients;
CREATE TRIGGER trg_schedule_clients_audit
    AFTER INSERT OR UPDATE OR DELETE ON schedule_clients
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

DROP TRIGGER IF EXISTS trg_trainer_directions_audit ON trainer_directions;
CREATE TRIGGER trg_trainer_directions_audit
    AFTER INSERT OR UPDATE OR DELETE ON trainer_directions
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

DROP TRIGGER IF EXISTS trg_directions_audit ON directions;
CREATE TRIGGER trg_directions_audit
    AFTER INSERT OR UPDATE OR DELETE ON directions
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

DROP TRIGGER IF EXISTS trg_admins_audit ON admins;
CREATE TRIGGER trg_admins_audit
    AFTER INSERT OR UPDATE OR DELETE ON admins
    FOR EACH ROW EXECUTE FUNCTION fn_audit();

-- 4. Справочники для третьей нормальной формы --------------------------------
-- Типы абонементов: вместо текстового поля subscriptions.type используется
-- внешний ключ type_id.
CREATE TABLE IF NOT EXISTS subscription_types (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(20) NOT NULL UNIQUE
);

INSERT INTO subscription_types (name) VALUES
    ('Разовый'), ('Месячный'), ('Годовой')
ON CONFLICT (name) DO NOTHING;

ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS type_id INT;

UPDATE subscriptions s
SET type_id = st.id
FROM subscription_types st
WHERE s.type_id IS NULL AND s.type = st.name;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'subscriptions_type_id_fkey'
          AND conrelid = 'subscriptions'::regclass
    ) THEN
        ALTER TABLE subscriptions
            ADD CONSTRAINT subscriptions_type_id_fkey
            FOREIGN KEY (type_id) REFERENCES subscription_types(id)
            ON DELETE CASCADE;
    END IF;
END
$$;

ALTER TABLE subscriptions DROP CONSTRAINT IF EXISTS chk_subscription_type;
ALTER TABLE subscriptions DROP COLUMN IF EXISTS type;
ALTER TABLE subscriptions ALTER COLUMN type_id SET NOT NULL;

-- Статусы клиентов и тренеров: общий справочник statuses вместо текстовых
-- полей clients.status и trainers.status.
CREATE TABLE IF NOT EXISTS statuses (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(20) NOT NULL UNIQUE
);

INSERT INTO statuses (name) VALUES ('Активен'), ('Неактивен')
ON CONFLICT (name) DO NOTHING;

ALTER TABLE clients ADD COLUMN IF NOT EXISTS status_id INT;
ALTER TABLE trainers ADD COLUMN IF NOT EXISTS status_id INT;

UPDATE clients c
SET status_id = st.id
FROM statuses st
WHERE c.status_id IS NULL AND c.status = st.name;

UPDATE trainers t
SET status_id = st.id
FROM statuses st
WHERE t.status_id IS NULL AND t.status = st.name;

-- На случай, если встретилось значение вне справочника.
UPDATE clients SET status_id = (SELECT id FROM statuses WHERE name = 'Активен')
WHERE status_id IS NULL;
UPDATE trainers SET status_id = (SELECT id FROM statuses WHERE name = 'Активен')
WHERE status_id IS NULL;

ALTER TABLE clients ALTER COLUMN status_id SET NOT NULL;
ALTER TABLE clients ALTER COLUMN status_id SET DEFAULT 1;
ALTER TABLE trainers ALTER COLUMN status_id SET NOT NULL;
ALTER TABLE trainers ALTER COLUMN status_id SET DEFAULT 1;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'clients_status_id_fkey'
          AND conrelid = 'clients'::regclass
    ) THEN
        ALTER TABLE clients
            ADD CONSTRAINT clients_status_id_fkey
            FOREIGN KEY (status_id) REFERENCES statuses(id);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'trainers_status_id_fkey'
          AND conrelid = 'trainers'::regclass
    ) THEN
        ALTER TABLE trainers
            ADD CONSTRAINT trainers_status_id_fkey
            FOREIGN KEY (status_id) REFERENCES statuses(id);
    END IF;
END
$$;

ALTER TABLE clients DROP CONSTRAINT IF EXISTS chk_client_status;
ALTER TABLE trainers DROP CONSTRAINT IF EXISTS chk_trainer_status;
ALTER TABLE clients DROP COLUMN IF EXISTS status;
ALTER TABLE trainers DROP COLUMN IF EXISTS status;

COMMENT ON COLUMN clients.status_id IS
    'Статус клиента (справочник statuses)';
COMMENT ON COLUMN trainers.status_id IS
    'Статус тренера (справочник statuses)';
COMMENT ON COLUMN subscriptions.type_id IS
    'Тип абонемента (справочник subscription_types)';

-- 5. Перевод учётной записи администратора на bcrypt ----------------------
-- Пароль остаётся прежним (admin), меняется только способ хранения.
UPDATE admins
SET password_hash = '$2b$12$5hsT/Pn/1jfwOcDu.S50NuhGEzOk.1PuCHtjatEcC6ECL0PURfnxm'
WHERE login = 'admin'
  AND password_hash NOT LIKE '$2b$%';

COMMIT;
