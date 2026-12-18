--
-- PostgreSQL database dump
--

-- Dumped from database version 16.4
-- Dumped by pg_dump version 16.4

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: calc_uptime(integer, timestamp without time zone, timestamp without time zone); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.calc_uptime(p_app_id integer, p_from timestamp without time zone, p_to timestamp without time zone) RETURNS numeric
    LANGUAGE plpgsql STABLE SECURITY DEFINER
    SET search_path TO 'public', 'pg_temp'
    AS $$
DECLARE
    v_window NUMERIC;
    v_overlap NUMERIC;
    v_downtime NUMERIC;
BEGIN
    IF p_from IS NULL OR p_to IS NULL OR p_from >= p_to THEN
        RAISE EXCEPTION 'Некорректный интервал: p_from (%) должен быть раньше p_to (%)', p_from, p_to
            USING ERRCODE = '22007';
    END IF;

    IF p_app_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM apps WHERE id = p_app_id) THEN
        RAISE EXCEPTION 'Приложение с id=% не найдено', p_app_id
            USING ERRCODE = 'P0002';
    END IF;

    v_window := EXTRACT(EPOCH FROM (p_to - p_from));

    SELECT COALESCE(SUM(
             CASE
                 WHEN LEAST(COALESCE(dp.end_time, LOCALTIMESTAMP), p_to)
                      > GREATEST(dp.start_time, p_from)
                 THEN EXTRACT(EPOCH FROM (
                          LEAST(COALESCE(dp.end_time, LOCALTIMESTAMP), p_to)
                          - GREATEST(dp.start_time, p_from)
                      ))
                 ELSE 0
             END
           ), 0)
      INTO v_overlap
      FROM downtime_periods dp
     WHERE (p_app_id IS NULL OR dp.app_id = p_app_id)
       AND dp.start_time < p_to
       AND COALESCE(dp.end_time, LOCALTIMESTAMP) > p_from;

    v_downtime := LEAST(v_overlap, v_window);

    RETURN ROUND(GREATEST(0, (v_window - v_downtime) / v_window * 100), 2);
END;
$$;


--
-- Name: FUNCTION calc_uptime(p_app_id integer, p_from timestamp without time zone, p_to timestamp without time zone); Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON FUNCTION public.calc_uptime(p_app_id integer, p_from timestamp without time zone, p_to timestamp without time zone) IS 'Процент доступности приложения (или всех приложений при p_app_id IS NULL) за период';


--
-- Name: fn_apps_set_updated_at(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_apps_set_updated_at() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    NEW.updated_at := LOCALTIMESTAMP;
    RETURN NEW;
END;
$$;


--
-- Name: fn_audit_apps(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_audit_apps() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'public', 'pg_temp'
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


--
-- Name: fn_downtime_set_duration(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_downtime_set_duration() RETURNS trigger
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


--
-- Name: fn_forbid_last_admin_delete(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_forbid_last_admin_delete() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'public', 'pg_temp'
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


--
-- Name: fn_health_check_sync_app(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_health_check_sync_app() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'public', 'pg_temp'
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


--
-- Name: sp_log_backup(character varying, character varying, bigint, bigint, character varying, text); Type: PROCEDURE; Schema: public; Owner: -
--

CREATE PROCEDURE public.sp_log_backup(IN p_backup_type character varying, IN p_file_name character varying, IN p_file_size bigint, IN p_duration_ms bigint, IN p_status character varying, IN p_message text DEFAULT NULL::text)
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'public', 'pg_temp'
    AS $$
DECLARE
    v_started_at TIMESTAMP;
    v_type VARCHAR;
BEGIN
    IF p_status NOT IN ('SUCCESS', 'FAILED') THEN
        RAISE EXCEPTION 'Недопустимый статус резервной копии: %', p_status
            USING ERRCODE = '22023';
    END IF;

    v_type := CASE
        WHEN p_backup_type IN ('FULL', 'INCREMENTAL', 'DIFFERENTIAL', 'RESTORE_TEST')
            THEN p_backup_type
        ELSE 'FULL'
    END;

    v_started_at := LOCALTIMESTAMP - make_interval(secs => COALESCE(p_duration_ms, 0) / 1000.0);

    INSERT INTO backup_log (
        backup_type, file_name, file_size_bytes, duration_ms,
        status, started_at, finished_at, message, created_by
    ) VALUES (
        v_type, COALESCE(p_file_name, 'unknown'), GREATEST(COALESCE(p_file_size, 0), 0),
        GREATEST(COALESCE(p_duration_ms, 0), 0),
        p_status, v_started_at, LOCALTIMESTAMP, p_message, SESSION_USER
    );
EXCEPTION
    WHEN OTHERS THEN
        -- Фиксируем неуспешную попытку в журнале и не прерываем работу
        -- вызывающего скрипта: ошибка отражается в backup_log и предупреждении.
        INSERT INTO backup_log (
            backup_type, file_name, file_size_bytes, duration_ms,
            status, started_at, finished_at, message, created_by
        ) VALUES (
            'FULL', COALESCE(p_file_name, 'unknown'), GREATEST(COALESCE(p_file_size, 0), 0),
            GREATEST(COALESCE(p_duration_ms, 0), 0),
            'FAILED', LOCALTIMESTAMP, LOCALTIMESTAMP, SQLERRM, SESSION_USER
        );
        RAISE WARNING 'Ошибка журналирования резервной копии: %', SQLERRM;
END;
$$;


--
-- Name: PROCEDURE sp_log_backup(IN p_backup_type character varying, IN p_file_name character varying, IN p_file_size bigint, IN p_duration_ms bigint, IN p_status character varying, IN p_message text); Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON PROCEDURE public.sp_log_backup(IN p_backup_type character varying, IN p_file_name character varying, IN p_file_size bigint, IN p_duration_ms bigint, IN p_status character varying, IN p_message text) IS 'Запись результата резервного копирования в backup_log с обработкой ошибок';


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: apps; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.apps (
    id integer NOT NULL,
    name character varying(100) NOT NULL,
    url character varying(500) NOT NULL,
    check_interval_sec integer DEFAULT 300 NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    last_status character varying(10),
    last_checked_at timestamp without time zone,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_apps_interval CHECK ((check_interval_sec >= 30)),
    CONSTRAINT chk_apps_last_status CHECK (((last_status IS NULL) OR ((last_status)::text = ANY ((ARRAY['UP'::character varying, 'DOWN'::character varying, 'ERROR'::character varying])::text[]))))
);


--
-- Name: apps_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.apps ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.apps_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: audit_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_log (
    id bigint NOT NULL,
    table_name character varying(64) NOT NULL,
    operation character varying(10) NOT NULL,
    record_id bigint,
    old_data jsonb,
    new_data jsonb,
    changed_by character varying(100) DEFAULT CURRENT_USER NOT NULL,
    client_addr inet,
    changed_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT audit_log_operation_check CHECK (((operation)::text = ANY ((ARRAY['INSERT'::character varying, 'UPDATE'::character varying, 'DELETE'::character varying])::text[])))
);


--
-- Name: audit_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.audit_log ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.audit_log_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: backup_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.backup_log (
    id bigint NOT NULL,
    backup_type character varying(20) NOT NULL,
    file_name character varying(300) NOT NULL,
    file_size_bytes bigint DEFAULT 0 NOT NULL,
    duration_ms bigint DEFAULT 0 NOT NULL,
    status character varying(10) NOT NULL,
    started_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    finished_at timestamp without time zone,
    message text,
    created_by character varying(100) DEFAULT CURRENT_USER NOT NULL,
    CONSTRAINT backup_log_backup_type_check CHECK (((backup_type)::text = ANY ((ARRAY['FULL'::character varying, 'INCREMENTAL'::character varying, 'DIFFERENTIAL'::character varying, 'RESTORE_TEST'::character varying])::text[]))),
    CONSTRAINT backup_log_duration_ms_check CHECK ((duration_ms >= 0)),
    CONSTRAINT backup_log_file_size_bytes_check CHECK ((file_size_bytes >= 0)),
    CONSTRAINT backup_log_status_check CHECK (((status)::text = ANY ((ARRAY['SUCCESS'::character varying, 'FAILED'::character varying])::text[])))
);


--
-- Name: backup_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.backup_log ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.backup_log_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: downtime_periods; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.downtime_periods (
    id integer NOT NULL,
    app_id integer NOT NULL,
    start_time timestamp without time zone NOT NULL,
    end_time timestamp without time zone,
    reason character varying(255),
    duration_sec integer
);


--
-- Name: downtime_periods_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.downtime_periods ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.downtime_periods_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: flyway_schema_history; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.flyway_schema_history (
    installed_rank integer NOT NULL,
    version character varying(50),
    description character varying(200) NOT NULL,
    type character varying(20) NOT NULL,
    script character varying(1000) NOT NULL,
    checksum integer,
    installed_by character varying(100) NOT NULL,
    installed_on timestamp without time zone DEFAULT now() NOT NULL,
    execution_time integer NOT NULL,
    success boolean NOT NULL
);


--
-- Name: health_checks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.health_checks (
    id integer NOT NULL,
    app_id integer NOT NULL,
    check_time timestamp without time zone NOT NULL,
    status character varying(10) NOT NULL,
    response_time_ms integer,
    error_message text,
    source character varying(50) DEFAULT 'HealthCheck'::character varying NOT NULL,
    error_reason character varying(40),
    CONSTRAINT chk_health_response_time CHECK (((response_time_ms IS NULL) OR (response_time_ms >= 0))),
    CONSTRAINT chk_health_status CHECK (((status)::text = ANY ((ARRAY['UP'::character varying, 'DOWN'::character varying, 'ERROR'::character varying])::text[])))
);


--
-- Name: health_checks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.health_checks ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.health_checks_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: roles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.roles (
    code character varying(30) NOT NULL,
    description character varying(200) NOT NULL
);


--
-- Name: standings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.standings (
    id integer NOT NULL,
    name character varying(100) NOT NULL,
    points integer DEFAULT 0 NOT NULL,
    number character varying(10),
    team character varying(100)
);


--
-- Name: standings_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.standings ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.standings_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id integer NOT NULL,
    username character varying(100) NOT NULL,
    password_hash character varying(100) NOT NULL,
    role character varying(30) DEFAULT 'API'::character varying NOT NULL,
    enabled boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_users_password_hash CHECK ((((password_hash)::text ~~ '$2%'::text) AND (length((password_hash)::text) >= 50)))
);


--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.users ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.users_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: v_app_availability; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_app_availability AS
 SELECT id AS app_id,
    name AS app_name,
    url,
    is_active,
    last_status,
    last_checked_at,
    public.calc_uptime(id, (LOCALTIMESTAMP - '24:00:00'::interval), LOCALTIMESTAMP) AS uptime_24h_percent,
    ( SELECT count(*) AS count
           FROM public.health_checks hc
          WHERE ((hc.app_id = a.id) AND (hc.check_time >= (LOCALTIMESTAMP - '24:00:00'::interval)))) AS checks_24h,
    ( SELECT count(*) AS count
           FROM public.health_checks hc
          WHERE ((hc.app_id = a.id) AND (hc.check_time >= (LOCALTIMESTAMP - '24:00:00'::interval)) AND ((hc.status)::text <> 'UP'::text))) AS failed_checks_24h
   FROM public.apps a;


--
-- Name: v_audit_recent; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_audit_recent AS
 SELECT id AS audit_id,
    table_name,
    operation,
    record_id,
    changed_by,
    client_addr,
    changed_at,
    old_data,
    new_data
   FROM public.audit_log
  ORDER BY changed_at DESC, id DESC
 LIMIT 200;


--
-- Name: v_backup_summary; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_backup_summary AS
 SELECT id AS backup_id,
    backup_type,
    file_name,
    round((((file_size_bytes)::numeric / 1024.0) / 1024.0), 2) AS file_size_mb,
    duration_ms,
    status,
    started_at,
    finished_at,
    message,
    created_by
   FROM public.backup_log
  ORDER BY started_at DESC, id DESC
 LIMIT 200;


--
-- Name: v_daily_uptime_7d; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_daily_uptime_7d AS
 SELECT a.id AS app_id,
    a.name AS app_name,
    (d.d)::date AS day,
    count(hc.id) AS total_checks,
    count(hc.id) FILTER (WHERE ((hc.status)::text = 'UP'::text)) AS up_checks,
    count(hc.id) FILTER (WHERE ((hc.status)::text = 'DOWN'::text)) AS down_checks,
    count(hc.id) FILTER (WHERE ((hc.status)::text = 'ERROR'::text)) AS error_checks,
    COALESCE(round(((100.0 * (count(hc.id) FILTER (WHERE ((hc.status)::text = 'UP'::text)))::numeric) / (NULLIF(count(hc.id), 0))::numeric), 2), (0)::numeric) AS checks_uptime_percent
   FROM ((public.apps a
     CROSS JOIN generate_series((CURRENT_DATE - '6 days'::interval), (CURRENT_DATE)::timestamp without time zone, '1 day'::interval) d(d))
     LEFT JOIN public.health_checks hc ON (((hc.app_id = a.id) AND (hc.check_time >= d.d) AND (hc.check_time < (d.d + '1 day'::interval)))))
  GROUP BY a.id, a.name, d.d
  ORDER BY a.name, d.d DESC;


--
-- Name: v_failed_checks; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_failed_checks AS
 SELECT hc.id AS check_id,
    a.name AS app_name,
    hc.check_time,
    hc.status,
    hc.error_reason,
    hc.error_message
   FROM (public.health_checks hc
     JOIN public.apps a ON ((a.id = hc.app_id)))
  WHERE ((hc.status)::text <> 'UP'::text)
  ORDER BY hc.check_time DESC, hc.id DESC
 LIMIT 100;


--
-- Name: v_open_downtimes; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_open_downtimes AS
 SELECT dp.id AS downtime_id,
    a.name AS app_name,
    dp.start_time,
    dp.reason,
    (round(EXTRACT(epoch FROM (LOCALTIMESTAMP - dp.start_time))))::bigint AS ongoing_seconds
   FROM (public.downtime_periods dp
     JOIN public.apps a ON ((a.id = dp.app_id)))
  WHERE (dp.end_time IS NULL);


--
-- Name: v_recent_checks; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_recent_checks AS
 SELECT hc.id AS check_id,
    a.name AS app_name,
    hc.check_time,
    hc.status,
    hc.response_time_ms,
    hc.error_reason,
    hc.error_message,
    hc.source
   FROM (public.health_checks hc
     JOIN public.apps a ON ((a.id = hc.app_id)))
  ORDER BY hc.check_time DESC, hc.id DESC
 LIMIT 100;


--
-- Name: apps apps_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.apps
    ADD CONSTRAINT apps_name_key UNIQUE (name);


--
-- Name: apps apps_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.apps
    ADD CONSTRAINT apps_pkey PRIMARY KEY (id);


--
-- Name: audit_log audit_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_log
    ADD CONSTRAINT audit_log_pkey PRIMARY KEY (id);


--
-- Name: backup_log backup_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backup_log
    ADD CONSTRAINT backup_log_pkey PRIMARY KEY (id);


--
-- Name: downtime_periods downtime_periods_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.downtime_periods
    ADD CONSTRAINT downtime_periods_pkey PRIMARY KEY (id);


--
-- Name: flyway_schema_history flyway_schema_history_pk; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flyway_schema_history
    ADD CONSTRAINT flyway_schema_history_pk PRIMARY KEY (installed_rank);


--
-- Name: health_checks health_checks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.health_checks
    ADD CONSTRAINT health_checks_pkey PRIMARY KEY (id);


--
-- Name: roles roles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_pkey PRIMARY KEY (code);


--
-- Name: standings standings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.standings
    ADD CONSTRAINT standings_pkey PRIMARY KEY (id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: users users_username_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);


--
-- Name: flyway_schema_history_s_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX flyway_schema_history_s_idx ON public.flyway_schema_history USING btree (success);


--
-- Name: idx_apps_active; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_apps_active ON public.apps USING btree (id) WHERE is_active;


--
-- Name: idx_audit_changed_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_audit_changed_at ON public.audit_log USING btree (changed_at DESC);


--
-- Name: idx_audit_table_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_audit_table_time ON public.audit_log USING btree (table_name, changed_at DESC);


--
-- Name: idx_backup_started; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_backup_started ON public.backup_log USING btree (started_at DESC);


--
-- Name: idx_backup_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_backup_status ON public.backup_log USING btree (status);


--
-- Name: idx_downtime_app; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_downtime_app ON public.downtime_periods USING btree (app_id);


--
-- Name: idx_downtime_open; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_downtime_open ON public.downtime_periods USING btree (app_id) WHERE (end_time IS NULL);


--
-- Name: idx_downtime_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_downtime_time ON public.downtime_periods USING btree (start_time, end_time);


--
-- Name: idx_health_app_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_health_app_time ON public.health_checks USING btree (app_id, check_time);


--
-- Name: idx_health_failures; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_health_failures ON public.health_checks USING btree (app_id, check_time) WHERE ((status)::text <> 'UP'::text);


--
-- Name: idx_health_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_health_status ON public.health_checks USING btree (status);


--
-- Name: idx_users_role; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_users_role ON public.users USING btree (role);


--
-- Name: apps trg_apps_audit; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_apps_audit AFTER INSERT OR DELETE OR UPDATE ON public.apps FOR EACH ROW EXECUTE FUNCTION public.fn_audit_apps();


--
-- Name: apps trg_apps_updated_at; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_apps_updated_at BEFORE UPDATE ON public.apps FOR EACH ROW EXECUTE FUNCTION public.fn_apps_set_updated_at();


--
-- Name: downtime_periods trg_downtime_duration; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_downtime_duration BEFORE INSERT OR UPDATE ON public.downtime_periods FOR EACH ROW EXECUTE FUNCTION public.fn_downtime_set_duration();


--
-- Name: health_checks trg_health_checks_sync_app; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_health_checks_sync_app AFTER INSERT ON public.health_checks FOR EACH ROW EXECUTE FUNCTION public.fn_health_check_sync_app();


--
-- Name: users trg_users_forbid_last_admin; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_users_forbid_last_admin BEFORE DELETE ON public.users FOR EACH ROW EXECUTE FUNCTION public.fn_forbid_last_admin_delete();


--
-- Name: downtime_periods fk_downtime_app; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.downtime_periods
    ADD CONSTRAINT fk_downtime_app FOREIGN KEY (app_id) REFERENCES public.apps(id) ON UPDATE CASCADE ON DELETE CASCADE;


--
-- Name: health_checks fk_health_app; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.health_checks
    ADD CONSTRAINT fk_health_app FOREIGN KEY (app_id) REFERENCES public.apps(id) ON UPDATE CASCADE ON DELETE CASCADE;


--
-- Name: users fk_users_role; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT fk_users_role FOREIGN KEY (role) REFERENCES public.roles(code) ON UPDATE CASCADE ON DELETE RESTRICT;


--
-- PostgreSQL database dump complete
--

