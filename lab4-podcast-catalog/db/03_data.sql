\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path = podcasts, public;
SET LOCAL TIME ZONE 'UTC';

INSERT INTO podcast_statuses (code, title, sort_order) VALUES
    ('ONGOING', 'Выходит', 1),
    ('FINISHED', 'Завершён', 2),
    ('HIDDEN', 'Скрыт', 3)
ON CONFLICT DO NOTHING;

INSERT INTO episode_statuses (code, title, sort_order) VALUES
    ('DRAFT', 'Черновик', 1),
    ('PUBLISHED', 'Опубликован', 2)
ON CONFLICT DO NOTHING;

INSERT INTO categories (name)
SELECT sample.name FROM (VALUES ('Технологии'), ('История'), ('Экономика')) AS sample(name)
WHERE NOT EXISTS (SELECT FROM categories c WHERE lower(c.name) = lower(sample.name))
ON CONFLICT DO NOTHING;

INSERT INTO accounts (id, email, password_hash, full_name, role, email_confirmed, is_blocked, created_at, updated_at) VALUES
    ('11111111-1111-4111-8111-111111111101', 'admin@podcasts.example', '$2b$12$VM3gWaRn7clV8lOhB1b48eiPXxn52wEAGEEv6PhyTUHQpgoP2/Mzy', 'Алексеев Андрей Викторович', 'ADMIN', true, false, '2026-09-01 08:00+00', '2026-09-01 08:00+00'),
    ('11111111-1111-4111-8111-111111111102', 'operator@podcasts.example', '$2b$12$q40vyfh9diif6UwJzqC.2u2ghOxTHLDYgsWP8eSYH6ak28O4ubSEq', 'Смирнова Ольга Петровна', 'OPERATOR', true, false, '2026-09-01 08:00+00', '2026-09-01 08:00+00'),
    ('11111111-1111-4111-8111-111111111103', 'ivanov@podcasts.example', '$2b$12$W0q7Wh/Ep2CEG6SeS8Xd7e6JkkUkUudFKA9T0q.D7K5094CfIayGa', 'Иванов Иван Иванович', 'USER', true, false, '2026-09-01 08:00+00', '2026-09-01 08:00+00'),
    ('11111111-1111-4111-8111-111111111104', 'petrova@podcasts.example', '$2b$12$5jSVIGmr6X7Hys4Jby6POu5tz9CTVFascYX1ZSfacZVrW6dB65ncm', 'Петрова Мария Сергеевна', 'USER', true, false, '2026-09-01 08:00+00', '2026-09-01 08:00+00'),
    ('11111111-1111-4111-8111-111111111105', 'new.user@podcasts.example', '$2b$12$Qd.dUcJ/quVQfYMmfY3TGeyt1xqH/7CSQyuts6V5ZyFNZGVyEMIRa', 'Новиков Павел Андреевич', 'USER', false, false, '2026-09-01 08:00+00', '2026-09-01 08:00+00'),
    ('11111111-1111-4111-8111-111111111106', 'blocked@podcasts.example', '$2b$12$Ya71QejHb.ZOXbgpBfv2cOwe1HdYmGS0OBLBPoOyC//265xB4fjJO', 'Козлов Денис Олегович', 'USER', true, true, '2026-09-01 08:00+00', '2026-09-01 08:00+00')
ON CONFLICT DO NOTHING;

INSERT INTO podcasts (id, title, description, host, category_id, status_code, created_at, updated_at) VALUES
    ('22222222-2222-4222-8222-222222222201', 'Код без багов', 'Разговоры о программировании и карьере в IT', 'Сергей Котов', (SELECT id FROM categories WHERE lower(name) = lower('Технологии')), 'ONGOING', '2026-08-20', '2026-08-20'),
    ('22222222-2222-4222-8222-222222222202', 'История за чашкой чая', 'Короткие истории о великих эпохах', 'Анна Белова', (SELECT id FROM categories WHERE lower(name) = lower('История')), 'FINISHED', '2026-02-15', '2026-02-15'),
    ('22222222-2222-4222-8222-222222222203', 'Деньги и смысл', 'Личные финансы простым языком', 'Игорь Лисов', (SELECT id FROM categories WHERE lower(name) = lower('Экономика')), 'ONGOING', '2026-09-25', '2026-09-25'),
    ('22222222-2222-4222-8222-222222222204', 'Черновой проект', 'Подкаст в подготовке, ещё не открыт для слушателей', 'Ирина Гусева', (SELECT id FROM categories WHERE lower(name) = lower('Технологии')), 'HIDDEN', '2026-11-02', '2026-11-02')
ON CONFLICT DO NOTHING;

INSERT INTO episodes (id, podcast_id, number, title, description, duration_seconds, audio_url, status_code, published_at, created_at, updated_at) VALUES
    ('33333333-3333-4333-8333-333333333301', '22222222-2222-4222-8222-222222222201', 1, 'С чего начать в программировании', 'Выбор первого языка и полезные ресурсы', 2710, 'https://cdn.podcasts.example/01/001.mp3', 'PUBLISHED', '2026-09-01 10:00', '2026-09-01 10:00', '2026-09-01 10:00'),
    ('33333333-3333-4333-8333-333333333302', '22222222-2222-4222-8222-222222222201', 2, 'Git для начинающих', 'Коммиты, ветки и pull request на пальцах', 3120, 'https://cdn.podcasts.example/01/002.mp3', 'PUBLISHED', '2026-09-15 10:00', '2026-09-15 10:00', '2026-09-15 10:00'),
    ('33333333-3333-4333-8333-333333333303', '22222222-2222-4222-8222-222222222201', 3, 'Как пройти собеседование', 'Типичные вопросы и разбор ошибок', 2895, 'https://cdn.podcasts.example/01/003.mp3', 'DRAFT', NULL, '2026-08-20', '2026-08-20'),
    ('33333333-3333-4333-8333-333333333304', '22222222-2222-4222-8222-222222222202', 1, 'Древний Египет', 'Фараоны, пирамиды и повседневная жизнь', 2400, 'https://cdn.podcasts.example/02/001.mp3', 'PUBLISHED', '2026-03-10 18:00', '2026-03-10 18:00', '2026-03-10 18:00'),
    ('33333333-3333-4333-8333-333333333305', '22222222-2222-4222-8222-222222222202', 2, 'Римская империя', 'От республики к империи за 40 минут', 2580, 'https://cdn.podcasts.example/02/002.mp3', 'PUBLISHED', '2026-04-07 18:00', '2026-04-07 18:00', '2026-04-07 18:00'),
    ('33333333-3333-4333-8333-333333333306', '22222222-2222-4222-8222-222222222203', 1, 'Финансовая подушка', 'Зачем нужен резерв и как его собрать', 1980, 'https://cdn.podcasts.example/03/001.mp3', 'PUBLISHED', '2026-10-05 07:00', '2026-10-05 07:00', '2026-10-05 07:00'),
    ('33333333-3333-4333-8333-333333333307', '22222222-2222-4222-8222-222222222204', 1, 'Пробный выпуск', NULL, 600, 'https://cdn.podcasts.example/04/001.mp3', 'DRAFT', NULL, '2026-11-02', '2026-11-02')
ON CONFLICT DO NOTHING;

INSERT INTO subscriptions (account_id, podcast_id, created_at) VALUES
    ('11111111-1111-4111-8111-111111111103', '22222222-2222-4222-8222-222222222201', '2026-09-05 20:00'),
    ('11111111-1111-4111-8111-111111111103', '22222222-2222-4222-8222-222222222203', '2026-10-01 19:00'),
    ('11111111-1111-4111-8111-111111111104', '22222222-2222-4222-8222-222222222202', '2026-03-01 11:00')
ON CONFLICT DO NOTHING;

COMMIT;
