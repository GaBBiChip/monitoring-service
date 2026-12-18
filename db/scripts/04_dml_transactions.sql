-- ============================================================
-- Глава 4. DML-операции и управление транзакциями (PostgreSQL 16)
-- Выполняется от имени f1_owner. Все изменения в демонстрационных
-- блоках откатываются, чтобы не изменять контрольный набор данных.
-- ============================================================

\echo '=== 4.1. INSERT с возвратом сгенерированного ключа ==='
BEGIN;
INSERT INTO standings (name, points, number, team)
VALUES ('Kimi Antonelli', 78, '12', 'Mercedes')
RETURNING id, name, points;

\echo '=== UPDATE с подзапросом: начисление очков по результатам этапа ==='
UPDATE standings
   SET points = points + 25
 WHERE name = (SELECT name FROM standings WHERE number = '1');

\echo '=== MERGE (PostgreSQL 15+): обновление или вставка записи ==='
MERGE INTO standings AS t
USING (VALUES ('Max Verstappen', 425, '1', 'Red Bull Racing'),
               ('Oscar Piastri', 310, '81', 'McLaren')) AS s(name, points, number, team)
   ON t.name = s.name
WHEN MATCHED THEN
    UPDATE SET points = s.points, team = s.team
WHEN NOT MATCHED THEN
    INSERT (name, points, number, team)
    VALUES (s.name, s.points, s.number, s.team);

SELECT name, points, number, team
  FROM standings
 WHERE name IN ('Max Verstappen', 'Kimi Antonelli', 'Oscar Piastri')
 ORDER BY points DESC;

\echo '=== UPDATE ... FROM: синхронизация last_status по последней проверке ==='
UPDATE apps a
   SET last_status = hc.status,
       last_checked_at = hc.check_time
  FROM (
        SELECT DISTINCT ON (app_id) app_id, status, check_time
          FROM health_checks
         ORDER BY app_id, check_time DESC, id DESC
       ) hc
 WHERE hc.app_id = a.id
RETURNING a.id, a.name, a.last_status, a.last_checked_at;

\echo '=== DELETE с подзапросом и JOIN: удаление устаревших проверок (демо) ==='
DELETE FROM health_checks
 WHERE id IN (
       SELECT hc.id
         FROM health_checks hc
         JOIN apps a ON a.id = hc.app_id
        WHERE a.name = 'OpenF1 API'
          AND hc.check_time < TIMESTAMP '2026-12-15 01:00:00'
     );
ROLLBACK;

\echo '=== 4.2. Транзакция с откатом (ROLLBACK) ==='
SELECT COUNT(*) AS apps_before FROM apps;
BEGIN;
INSERT INTO apps (name, url, check_interval_sec)
VALUES ('Rollback Demo', 'https://example.com/rollback', 120);
SELECT COUNT(*) AS apps_inside_transaction FROM apps;
ROLLBACK;
SELECT COUNT(*) AS apps_after_rollback FROM apps;

\echo '=== 4.2. Точка сохранения SAVEPOINT ==='
BEGIN;
INSERT INTO apps (name, url, check_interval_sec)
VALUES ('Savepoint Demo', 'https://example.com/savepoint', 120);
SAVEPOINT before_bad_row;
\set ON_ERROR_STOP off
INSERT INTO health_checks (app_id, check_time, status)
SELECT id, LOCALTIMESTAMP, 'INVALID'
  FROM apps WHERE name = 'Savepoint Demo';
\set ON_ERROR_STOP on
ROLLBACK TO SAVEPOINT before_bad_row;
SELECT COUNT(*) AS savepoint_app_rows FROM apps WHERE name = 'Savepoint Demo';
ROLLBACK;

\echo '=== 4.2. Уровни изоляции и блокировка строки ==='
SHOW default_transaction_isolation;
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT id, name, last_status FROM apps WHERE id = 1 FOR UPDATE;
COMMIT;
