-- ============================================================
-- V4. Триггеры: аудит изменений, актуализация статуса приложения,
-- расчёт длительности недоступности, защита последнего администратора
-- ============================================================

-- ------------------------------------------------------------
-- 1. Аудит изменений таблицы apps
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_audit_apps()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    -- Служебные обновления last_status/last_checked_at/updated_at
    -- (от планировщика проверок) в аудит не записываются.
    IF TG_OP = 'UPDATE'
       AND OLD.name IS NOT DISTINCT FROM NEW.name
       AND OLD.url IS NOT DISTINCT FROM NEW.url
       AND OLD.check_interval_sec IS NOT DISTINCT FROM NEW.check_interval_sec
       AND OLD.is_active IS NOT DISTINCT FROM NEW.is_active THEN
        RETURN NEW;
    END IF;

    INSERT INTO audit_log (
        table_name, operation, record_id, old_data, new_data, changed_by, client_addr
    ) VALUES (
        'apps',
        TG_OP,
        COALESCE(NEW.id, OLD.id),
        CASE WHEN TG_OP IN ('UPDATE', 'DELETE') THEN to_jsonb(OLD) END,
        CASE WHEN TG_OP IN ('INSERT', 'UPDATE') THEN to_jsonb(NEW) END,
        SESSION_USER,
        inet_client_addr()
    );

    RETURN COALESCE(NEW, OLD);
END;
$$;

DROP TRIGGER IF EXISTS trg_apps_audit ON apps;
CREATE TRIGGER trg_apps_audit
    AFTER INSERT OR UPDATE OR DELETE ON apps
    FOR EACH ROW
    EXECUTE FUNCTION fn_audit_apps();

-- ------------------------------------------------------------
-- 2. Метка updated_at у apps
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_apps_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := LOCALTIMESTAMP;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_apps_updated_at ON apps;
CREATE TRIGGER trg_apps_updated_at
    BEFORE UPDATE ON apps
    FOR EACH ROW
    EXECUTE FUNCTION fn_apps_set_updated_at();

-- ------------------------------------------------------------
-- 3. Денормализованное состояние приложения по последней проверке
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_health_check_sync_app()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    UPDATE apps
       SET last_status = NEW.status,
           last_checked_at = NEW.check_time
     WHERE id = NEW.app_id
       AND (last_checked_at IS NULL OR NEW.check_time >= last_checked_at);
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_health_checks_sync_app ON health_checks;
CREATE TRIGGER trg_health_checks_sync_app
    AFTER INSERT ON health_checks
    FOR EACH ROW
    EXECUTE FUNCTION fn_health_check_sync_app();

-- ------------------------------------------------------------
-- 4. Расчёт duration_sec для периодов недоступности
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_downtime_set_duration()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.end_time IS NULL THEN
        NEW.duration_sec := NULL;
    ELSE
        IF NEW.end_time <= NEW.start_time THEN
            RAISE EXCEPTION 'end_time (%) должен быть позже start_time (%)',
                NEW.end_time, NEW.start_time
                USING ERRCODE = '22007';
        END IF;
        NEW.duration_sec := GREATEST(0, EXTRACT(EPOCH FROM (NEW.end_time - NEW.start_time))::INTEGER);
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_downtime_duration ON downtime_periods;
CREATE TRIGGER trg_downtime_duration
    BEFORE INSERT OR UPDATE ON downtime_periods
    FOR EACH ROW
    EXECUTE FUNCTION fn_downtime_set_duration();

-- ------------------------------------------------------------
-- 5. Запрет удаления последнего активного администратора
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_forbid_last_admin_delete()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    IF OLD.role = 'ADMIN' AND OLD.enabled
       AND (SELECT COUNT(*) FROM users
             WHERE role = 'ADMIN' AND enabled AND id <> OLD.id) = 0 THEN
        RAISE EXCEPTION 'Нельзя удалить последнего активного администратора'
            USING ERRCODE = 'P0001';
    END IF;
    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS trg_users_forbid_last_admin ON users;
CREATE TRIGGER trg_users_forbid_last_admin
    BEFORE DELETE ON users
    FOR EACH ROW
    EXECUTE FUNCTION fn_forbid_last_admin_delete();
