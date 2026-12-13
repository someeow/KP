-- ============================================================
-- Демо-данные для базы данных ИС «Спортклуб»
-- Назначение: заполнить таблицы реалистичными записями
--             для демонстрации и отладки приложения.
--
-- Запуск (после schema.sql):
--   psql -U postgres -d sportclub -f demo_data.sql
-- или через pgAdmin: правый кликт по БД -> Restore... ->
--   выбрать файл -> Format: Plain -> Restore
--
-- Скрипт можно запускать повторно: сначала удаляет
-- ранее загруженные демо-данные, затем загружает новые.
-- Даты заданы относительно текущей (CURRENT_DATE),
-- поэтому в базе всегда есть и активные, и истёкшие записи.
--
-- Данные для входа в приложение:
--   Администратор: admin / admin  (уже есть после schema.sql)
--   Тренеры:       ivanov, smirnova, petrov / пароль trainer123
--   Тренер kozlov  имеет статус «Неактивен» — вход ему запрещён.
-- ============================================================

BEGIN;

-- Все действия в этом скрипте будут записаны в журнал аудита
-- под именем пользователя admin.
SELECT set_config('app.user_login', 'admin', false);

-- ------------------------------------------------------------
-- 0. Очистка прежних демо-данных (повторный запуск безопасен)
-- ------------------------------------------------------------
DELETE FROM schedule_clients
 WHERE schedule_id IN (SELECT id FROM schedule
                        WHERE trainer_id IN (SELECT id FROM trainers
                                             WHERE login IN ('ivanov','smirnova','petrov','kozlov')));
DELETE FROM schedule
 WHERE trainer_id IN (SELECT id FROM trainers
                      WHERE login IN ('ivanov','smirnova','petrov','kozlov'));
DELETE FROM subscriptions
 WHERE client_id IN (SELECT id FROM clients WHERE phone LIKE '+790012345%');
DELETE FROM trainer_directions
 WHERE trainer_id IN (SELECT id FROM trainers
                      WHERE login IN ('ivanov','smirnova','petrov','kozlov'));
DELETE FROM clients  WHERE phone LIKE '+790012345%';
DELETE FROM trainers WHERE login IN ('ivanov','smirnova','petrov','kozlov');

-- ------------------------------------------------------------
-- 1. TRAINERS — тренеры (4)
--    password_hash = bcrypt-хеш пароля trainer123
-- ------------------------------------------------------------
INSERT INTO trainers (full_name, phone, email, login, password_hash, status_id) VALUES
 ('Иванов Алексей Петрович',      '+79001112233', 'ivanov@club.ru',   'ivanov',
  '$2b$12$GDbWX955SMfqVur5w/t4I.8nX8YZU0IYyLMOd6cfB.rr6f4X.tVuW', 1),
 ('Смирнова Ольга Сергеевна',     '+79001112244', 'smirnova@club.ru', 'smirnova',
  '$2b$12$GDbWX955SMfqVur5w/t4I.8nX8YZU0IYyLMOd6cfB.rr6f4X.tVuW', 1),
 ('Петров Дмитрий Викторович',    '+79001112255', 'petrov@club.ru',   'petrov',
  '$2b$12$GDbWX955SMfqVur5w/t4I.8nX8YZU0IYyLMOd6cfB.rr6f4X.tVuW', 1),
 ('Козлов Сергей Николаевич',     '+79001112266', 'kozlov@club.ru',   'kozlov',
  '$2b$12$GDbWX955SMfqVur5w/t4I.8nX8YZU0IYyLMOd6cfB.rr6f4X.tVuW', 2);

-- ------------------------------------------------------------
-- 2. TRAINER_DIRECTIONS — закрепление тренеров за направлениями
--    направления: 1 = Индивидуальные, 2 = Групповые
-- ------------------------------------------------------------
INSERT INTO trainer_directions (trainer_id, direction_id)
SELECT t.id, d.id
  FROM trainers t
  JOIN directions d ON d.name IN ('Индивидуальные тренировки','Групповые занятия')
 WHERE t.login = 'ivanov'
   AND d.name = 'Индивидуальные тренировки';

INSERT INTO trainer_directions (trainer_id, direction_id)
SELECT t.id, d.id FROM trainers t, directions d
 WHERE t.login = 'ivanov' AND d.name = 'Групповые занятия';

INSERT INTO trainer_directions (trainer_id, direction_id)
SELECT t.id, d.id FROM trainers t, directions d
 WHERE t.login = 'smirnova' AND d.name = 'Групповые занятия';

INSERT INTO trainer_directions (trainer_id, direction_id)
SELECT t.id, d.id FROM trainers t, directions d
 WHERE t.login = 'petrov' AND d.name = 'Индивидуальные тренировки';

INSERT INTO trainer_directions (trainer_id, direction_id)
SELECT t.id, d.id FROM trainers t, directions d
 WHERE t.login = 'kozlov' AND d.name = 'Индивидуальные тренировки';

INSERT INTO trainer_directions (trainer_id, direction_id)
SELECT t.id, d.id FROM trainers t, directions d
 WHERE t.login = 'kozlov' AND d.name = 'Групповые занятия';

-- ------------------------------------------------------------
-- 3. CLIENTS — клиенты клуба (10: 8 активных, 2 неактивных)
--    admin_id = администратор, зарегистрировавший клиента
-- ------------------------------------------------------------
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Смирнов Иван Алексеевич',   '+79001234501', 'ivanov.c@mail.ru',    DATE '1990-05-14', 1, CURRENT_DATE - 120, a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Кузнецова Мария Андреевна', '+79001234502', 'maria.k@mail.ru',     DATE '1995-08-22', 1, CURRENT_DATE - 95,  a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Волков Павел Сергеевич',    '+79001234503', 'volkov.p@mail.ru',    DATE '1988-02-03', 1, CURRENT_DATE - 80,  a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Егорова Анна Дмитриевна',   '+79001234504', 'anna.e@mail.ru',      DATE '1999-11-30', 1, CURRENT_DATE - 60,  a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Морозов Артём Ильич',       '+79001234505', 'art.morozov@mail.ru', DATE '1993-06-17', 1, CURRENT_DATE - 45,  a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Соколова Екатерина Павловна','+79001234506','e.sokolova@mail.ru',  DATE '1986-12-09', 1, CURRENT_DATE - 30,  a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Лебедев Никита Олегович',   '+79001234507', 'n.lebedev@mail.ru',   DATE '2001-03-25', 1, CURRENT_DATE - 21,  a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Романова Полина Викторовна','+79001234508', 'polina.r@mail.ru',    DATE '1997-07-11', 1, CURRENT_DATE - 14,  a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Фёдоров Максим Андреевич',  '+79001234509', 'm.fedorov@mail.ru',   DATE '1984-01-19', 2, CURRENT_DATE - 200, a.id FROM admins a WHERE a.login='admin';
INSERT INTO clients (full_name, phone, email, birth_date, status_id, registration_date, admin_id)
SELECT 'Захарова Дарья Сергеевна',  '+79001234510', 'd.zaharova@mail.ru',  DATE '2003-09-05', 2, CURRENT_DATE - 150, a.id FROM admins a WHERE a.login='admin';

-- ------------------------------------------------------------
-- 4. SUBSCRIPTIONS — абонементы (10)
--    типы: 1 = Разовый, 2 = Месячный, 3 = Годовой
--    есть как действующие, так и истёкшие — для проверки
--    фильтра «Все / Активен / Истёк» и отчёта
--    «истекающие абонементы»
-- ------------------------------------------------------------
INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 2, CURRENT_DATE - 10, CURRENT_DATE + 20, 3500.00 FROM clients c WHERE c.phone = '+79001234501';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 3, CURRENT_DATE - 300, CURRENT_DATE + 65, 32000.00 FROM clients c WHERE c.phone = '+79001234502';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 1, CURRENT_DATE - 1, CURRENT_DATE - 1, 500.00 FROM clients c WHERE c.phone = '+79001234503';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 2, CURRENT_DATE - 40, CURRENT_DATE - 10, 3500.00 FROM clients c WHERE c.phone = '+79001234504';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 2, CURRENT_DATE - 5, CURRENT_DATE + 25, 3500.00 FROM clients c WHERE c.phone = '+79001234505';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 3, CURRENT_DATE - 400, CURRENT_DATE - 5, 30000.00 FROM clients c WHERE c.phone = '+79001234506';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 1, CURRENT_DATE, CURRENT_DATE, 500.00 FROM clients c WHERE c.phone = '+79001234507';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 2, CURRENT_DATE - 3, CURRENT_DATE + 27, 3500.00 FROM clients c WHERE c.phone = '+79001234508';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 2, CURRENT_DATE - 60, CURRENT_DATE - 30, 3000.00 FROM clients c WHERE c.phone = '+79001234509';

INSERT INTO subscriptions (client_id, type_id, start_date, end_date, price)
SELECT c.id, 1, CURRENT_DATE - 30, CURRENT_DATE - 30, 500.00 FROM clients c WHERE c.phone = '+79001234510';

-- ------------------------------------------------------------
-- 5. SCHEDULE — расписание тренировок (20)
--    направления: 1 = Индивидуальные, 2 = Групповые
--    6 прошедших, 2 сегодняшних, 12 будущих
-- ------------------------------------------------------------
INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 1, TIME '08:00', 'Большой зал'
  FROM trainers t, directions d WHERE t.login='ivanov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 1, TIME '18:00', 'Аэробный зал'
  FROM trainers t, directions d WHERE t.login='smirnova' AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 2, TIME '19:00', 'Зал единоборств'
  FROM trainers t, directions d WHERE t.login='petrov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 3, TIME '17:30', 'Большой зал'
  FROM trainers t, directions d WHERE t.login='ivanov'   AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE - 1, TIME '18:00', 'Аэробный зал'
  FROM trainers t, directions d WHERE t.login='smirnova' AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE - 2, TIME '07:30', 'Зал единоборств'
  FROM trainers t, directions d WHERE t.login='petrov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 5, TIME '10:00', 'Кардиозал'
  FROM trainers t, directions d WHERE t.login='ivanov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 7, TIME '16:00', 'Большой зал'
  FROM trainers t, directions d WHERE t.login='smirnova' AND d.name='Групповые занятия';

-- --- дополнительные тренировки (в т.ч. на сегодня) ---
INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE, TIME '12:00', 'Кардиозал'
  FROM trainers t, directions d WHERE t.login='ivanov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE, TIME '19:00', 'Аэробный зал'
  FROM trainers t, directions d WHERE t.login='smirnova' AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE - 3, TIME '18:00', 'Зал единоборств'
  FROM trainers t, directions d WHERE t.login='petrov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE - 4, TIME '17:30', 'Большой зал'
  FROM trainers t, directions d WHERE t.login='ivanov'   AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE - 3, TIME '16:00', 'Большой зал'
  FROM trainers t, directions d WHERE t.login='smirnova' AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE - 6, TIME '18:00', 'Аэробный зал'
  FROM trainers t, directions d WHERE t.login='smirnova' AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 4, TIME '08:00', 'Кардиозал'
  FROM trainers t, directions d WHERE t.login='ivanov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 4, TIME '19:30', 'Зал единоборств'
  FROM trainers t, directions d WHERE t.login='petrov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 6, TIME '18:00', 'Аэробный зал'
  FROM trainers t, directions d WHERE t.login='smirnova' AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 8, TIME '17:00', 'Большой зал'
  FROM trainers t, directions d WHERE t.login='ivanov'   AND d.name='Групповые занятия';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 10, TIME '10:00', 'Зал единоборств'
  FROM trainers t, directions d WHERE t.login='petrov'   AND d.name='Индивидуальные тренировки';

INSERT INTO schedule (direction_id, trainer_id, training_date, training_time, place)
SELECT d.id, t.id, CURRENT_DATE + 12, TIME '07:30', 'Кардиозал'
  FROM trainers t, directions d WHERE t.login='ivanov'   AND d.name='Индивидуальные тренировки';

-- ------------------------------------------------------------
-- 6. SCHEDULE_CLIENTS — запись клиентов на тренировки
-- ------------------------------------------------------------
INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234501','+79001234502','+79001234503')
 WHERE s.training_date = CURRENT_DATE + 1 AND s.training_time = TIME '08:00'
   AND s.place = 'Большой зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234504','+79001234505','+79001234508')
 WHERE s.training_date = CURRENT_DATE + 1 AND s.training_time = TIME '18:00'
   AND s.place = 'Аэробный зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234501','+79001234506','+79001234507')
 WHERE s.training_date = CURRENT_DATE + 2 AND s.training_time = TIME '19:00'
   AND s.place = 'Зал единоборств';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234502','+79001234504','+79001234505')
 WHERE s.training_date = CURRENT_DATE + 3 AND s.training_time = TIME '17:30'
   AND s.place = 'Большой зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234501','+79001234503','+79001234506')
 WHERE s.training_date = CURRENT_DATE - 1 AND s.training_time = TIME '18:00'
   AND s.place = 'Аэробный зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234507','+79001234508')
 WHERE s.training_date = CURRENT_DATE - 2 AND s.training_time = TIME '07:30'
   AND s.place = 'Зал единоборств';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234502','+79001234503','+79001234505','+79001234507')
 WHERE s.training_date = CURRENT_DATE + 5 AND s.training_time = TIME '10:00'
   AND s.place = 'Кардиозал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234504','+79001234506')
 WHERE s.training_date = CURRENT_DATE + 7 AND s.training_time = TIME '16:00'
   AND s.place = 'Большой зал';

-- --- записи на дополнительные тренировки ---
INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234501','+79001234505')
 WHERE s.training_date = CURRENT_DATE AND s.training_time = TIME '12:00'
   AND s.place = 'Кардиозал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234502','+79001234504','+79001234508')
 WHERE s.training_date = CURRENT_DATE AND s.training_time = TIME '19:00'
   AND s.place = 'Аэробный зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234503','+79001234506')
 WHERE s.training_date = CURRENT_DATE - 3 AND s.training_time = TIME '18:00'
   AND s.place = 'Зал единоборств';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234501','+79001234502')
 WHERE s.training_date = CURRENT_DATE - 4 AND s.training_time = TIME '17:30'
   AND s.place = 'Большой зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234505','+79001234507','+79001234508')
 WHERE s.training_date = CURRENT_DATE - 3 AND s.training_time = TIME '16:00'
   AND s.place = 'Большой зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234502','+79001234504')
 WHERE s.training_date = CURRENT_DATE - 6 AND s.training_time = TIME '18:00'
   AND s.place = 'Аэробный зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234503','+79001234507')
 WHERE s.training_date = CURRENT_DATE + 4 AND s.training_time = TIME '08:00'
   AND s.place = 'Кардиозал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234501','+79001234506','+79001234508')
 WHERE s.training_date = CURRENT_DATE + 4 AND s.training_time = TIME '19:30'
   AND s.place = 'Зал единоборств';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234502','+79001234505')
 WHERE s.training_date = CURRENT_DATE + 6 AND s.training_time = TIME '18:00'
   AND s.place = 'Аэробный зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234504','+79001234507','+79001234508')
 WHERE s.training_date = CURRENT_DATE + 8 AND s.training_time = TIME '17:00'
   AND s.place = 'Большой зал';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234501','+79001234503')
 WHERE s.training_date = CURRENT_DATE + 10 AND s.training_time = TIME '10:00'
   AND s.place = 'Зал единоборств';

INSERT INTO schedule_clients (schedule_id, client_id)
SELECT s.id, c.id FROM schedule s
  JOIN clients c ON c.phone IN ('+79001234505','+79001234507')
 WHERE s.training_date = CURRENT_DATE + 12 AND s.training_time = TIME '07:30'
   AND s.place = 'Кардиозал';

-- ------------------------------------------------------------
-- 7. AUDIT_LOG — примеры записей журнала входов
--    (записи об изменении данных триггеры добавят сами)
-- ------------------------------------------------------------
INSERT INTO audit_log (user_login, action, table_name, record_id, details, event_time)
SELECT 'admin', 'LOGIN', 'admins',
       (SELECT id::text FROM admins WHERE login = 'admin'),
       'Успешный вход', now() - interval '3 hours'
 WHERE NOT EXISTS (SELECT 1 FROM audit_log WHERE user_login = 'admin' AND action = 'LOGIN');

INSERT INTO audit_log (user_login, action, table_name, record_id, details, event_time)
SELECT 'ivanov', 'LOGIN', 'trainers',
       (SELECT id::text FROM trainers WHERE login = 'ivanov'),
       'Успешный вход', now() - interval '1 hour'
 WHERE NOT EXISTS (SELECT 1 FROM audit_log WHERE user_login = 'ivanov' AND action = 'LOGIN');

INSERT INTO audit_log (user_login, action, table_name, record_id, details, event_time)
SELECT 'kozlov', 'LOGIN_FAILED', 'trainers',
       (SELECT id::text FROM trainers WHERE login = 'kozlov'),
       'Неудачная попытка входа: тренер неактивен', now() - interval '40 minutes'
 WHERE NOT EXISTS (SELECT 1 FROM audit_log WHERE user_login = 'kozlov' AND action = 'LOGIN_FAILED');

COMMIT;

-- ------------------------------------------------------------
-- Итог (после выполнения):
--   trainers            — 4 (ivanov, smirnova, petrov — активны, kozlov — неактивен)
--   trainer_directions  — 6 связей
--   clients             — 10 (8 активных, 2 неактивных)
--   subscriptions       — 10 (5 действующих, 5 истёкших)
--   schedule            — 20 тренировок (6 прошедших, 2 сегодняшних, 12 будущих)
--   schedule_clients    — 51 запись о посещаемости
--   audit_log           — записи входов + записи триггеров об изменении данных
-- ------------------------------------------------------------
