-- Роли и минимальные привилегии PostgreSQL для ИС «Спортклуб».
-- Необязательный шаг для действующей базы: приложение может работать
-- и под пользователем postgres, но для разграничения прав создайте роли.
-- Пароли ниже — учебные. Перед реальной эксплуатацией замените их.
-- Запуск: psql -U postgres -d sportclub -f security_roles.sql

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sportclub_admin') THEN
        CREATE ROLE sportclub_admin LOGIN PASSWORD 'Sportclub_admin_2026!';
    ELSE
        ALTER ROLE sportclub_admin LOGIN PASSWORD 'Sportclub_admin_2026!';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sportclub_trainer') THEN
        CREATE ROLE sportclub_trainer LOGIN PASSWORD 'Sportclub_trainer_2026!';
    ELSE
        ALTER ROLE sportclub_trainer LOGIN PASSWORD 'Sportclub_trainer_2026!';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE sportclub
    TO sportclub_admin, sportclub_trainer;
GRANT USAGE ON SCHEMA public
    TO sportclub_admin, sportclub_trainer;

-- Администратор: чтение и изменение рабочих таблиц
GRANT SELECT, INSERT, UPDATE, DELETE ON
    clients, trainers, schedule, schedule_clients, trainer_directions
    TO sportclub_admin;
GRANT SELECT, INSERT, UPDATE ON
    subscriptions, admins
    TO sportclub_admin;
GRANT SELECT ON directions TO sportclub_admin;
-- Справочники статусов и типов абонементов: администратор только читает
GRANT SELECT ON statuses, subscription_types TO sportclub_admin;

-- Тренер: только чтение необходимых данных и запись событий входа
GRANT SELECT ON
    trainers, clients, schedule, schedule_clients,
    directions, trainer_directions,
    statuses, subscription_types
    TO sportclub_trainer;

-- Журнал: администратор читает и добавляет, тренер только читает и добавляет
-- события входа. Изменять и удалять журнал не может никто из прикладных ролей.
GRANT SELECT, INSERT ON audit_log
    TO sportclub_admin, sportclub_trainer;
REVOKE UPDATE, DELETE, TRUNCATE ON audit_log
    FROM sportclub_admin, sportclub_trainer;

-- Последовательности для вставки новых записей
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public
    TO sportclub_admin;
GRANT USAGE, SELECT ON SEQUENCE audit_log_id_seq
    TO sportclub_trainer;
