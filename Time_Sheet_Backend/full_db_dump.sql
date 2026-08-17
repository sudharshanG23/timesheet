--
-- PostgreSQL database dump
--

\restrict XqRos1v0ys5kaBFximoUeCymWW9OTVp9hV707U2xUMt5w51L7NJvIHbhEL5cC27

-- Dumped from database version 16.14
-- Dumped by pg_dump version 16.14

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
-- Name: fieldtype; Type: TYPE; Schema: public; Owner: lightidea_1
--

CREATE TYPE public.fieldtype AS ENUM (
    'text',
    'number',
    'date',
    'select',
    'multi_select',
    'checkbox',
    'url'
);


ALTER TYPE public.fieldtype OWNER TO lightidea_1;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: active_timers; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.active_timers (
    id character varying(36) NOT NULL,
    organization_id bigint,
    user_id bigint NOT NULL,
    task_id bigint,
    project_id bigint,
    started_at timestamp without time zone NOT NULL,
    notes text
);


ALTER TABLE public.active_timers OWNER TO lightidea_1;

--
-- Name: activity_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.activity_logs (
    organization_id bigint NOT NULL,
    module character varying(250) NOT NULL,
    action character varying(250) NOT NULL,
    user_id bigint NOT NULL,
    "time" timestamp with time zone NOT NULL,
    meta_value json,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.activity_logs OWNER TO lightidea_1;

--
-- Name: activity_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.activity_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.activity_logs_id_seq OWNER TO lightidea_1;

--
-- Name: activity_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.activity_logs_id_seq OWNED BY public.activity_logs.id;


--
-- Name: approval_rules; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.approval_rules (
    id character varying(36) NOT NULL,
    organization_id bigint,
    name character varying(255) NOT NULL,
    description character varying(500),
    min_amount numeric(12,2),
    max_amount numeric(12,2),
    category character varying(50),
    department_id bigint,
    required_levels integer,
    auto_approve boolean,
    priority integer,
    is_active boolean,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.approval_rules OWNER TO lightidea_1;

--
-- Name: attendance_records; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.attendance_records (
    id character varying(36) NOT NULL,
    organization_id bigint NOT NULL,
    user_id bigint NOT NULL,
    shift_id character varying(36),
    date date NOT NULL,
    check_in_at timestamp without time zone,
    check_out_at timestamp without time zone,
    source character varying(30),
    status character varying(20),
    working_hours numeric(5,2),
    late_minutes integer,
    early_leave_minutes integer,
    is_regularized boolean,
    notes text,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.attendance_records OWNER TO lightidea_1;

--
-- Name: attendance_regularization_requests; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.attendance_regularization_requests (
    id character varying(36) NOT NULL,
    organization_id bigint NOT NULL,
    attendance_record_id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    requested_check_in timestamp without time zone,
    requested_check_out timestamp without time zone,
    reason text NOT NULL,
    status character varying(20),
    decided_by bigint,
    decided_at timestamp without time zone,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.attendance_regularization_requests OWNER TO lightidea_1;

--
-- Name: attendance_shifts; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.attendance_shifts (
    id character varying(36) NOT NULL,
    organization_id bigint NOT NULL,
    name character varying(150) NOT NULL,
    code character varying(20),
    start_time time without time zone NOT NULL,
    end_time time without time zone NOT NULL,
    break_minutes integer,
    grace_minutes integer,
    working_days json,
    is_active boolean,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.attendance_shifts OWNER TO lightidea_1;

--
-- Name: automation_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.automation_logs (
    id character varying(36) NOT NULL,
    rule_id character varying(36) NOT NULL,
    trigger_entity_type character varying(50) NOT NULL,
    trigger_entity_id character varying(36) NOT NULL,
    trigger_event character varying(50) NOT NULL,
    conditions_met json,
    actions_executed json,
    status character varying(20),
    error_message text,
    execution_time_ms integer,
    created_at timestamp without time zone
);


ALTER TABLE public.automation_logs OWNER TO lightidea_1;

--
-- Name: automation_rules; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.automation_rules (
    id character varying(36) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    trigger_event character varying(50) NOT NULL,
    trigger_conditions json,
    actions json NOT NULL,
    project_id bigint,
    team_id bigint,
    priority integer,
    run_count integer,
    last_run_at timestamp without time zone,
    is_active boolean,
    created_by_id bigint,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.automation_rules OWNER TO lightidea_1;

--
-- Name: calendar_events; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.calendar_events (
    id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    title character varying(255) NOT NULL,
    description text,
    start_time timestamp without time zone NOT NULL,
    end_time timestamp without time zone NOT NULL,
    all_day boolean,
    location character varying(500),
    task_id bigint,
    project_id bigint,
    milestone_id bigint,
    external_id character varying(255),
    external_provider character varying(50),
    sync_status character varying(20),
    last_synced_at timestamp without time zone,
    is_recurring boolean,
    recurrence_rule character varying(255),
    reminders json,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.calendar_events OWNER TO lightidea_1;

--
-- Name: capacities; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.capacities (
    id character varying(36) NOT NULL,
    organization_id bigint,
    user_id bigint NOT NULL,
    week_starting timestamp without time zone NOT NULL,
    available_hours double precision,
    allocated_hours double precision,
    logged_hours double precision
);


ALTER TABLE public.capacities OWNER TO lightidea_1;

--
-- Name: chat_history; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.chat_history (
    id character varying NOT NULL,
    user_id character varying NOT NULL,
    role character varying NOT NULL,
    content text NOT NULL,
    attachments json,
    metadata json,
    created_at timestamp without time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.chat_history OWNER TO lightidea_1;

--
-- Name: clients; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.clients (
    organization_id bigint NOT NULL,
    client_id character varying(50) NOT NULL,
    name character varying(255) NOT NULL,
    short_name character varying(100),
    description text,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    contact_person character varying(150),
    email character varying(255),
    phone character varying(50),
    billing_address text,
    country_id bigint,
    country_name character varying(100),
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.clients OWNER TO lightidea_1;

--
-- Name: clients_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.clients_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.clients_id_seq OWNER TO lightidea_1;

--
-- Name: clients_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.clients_id_seq OWNED BY public.clients.id;


--
-- Name: comment_reactions; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.comment_reactions (
    id character varying(36) NOT NULL,
    comment_id bigint NOT NULL,
    user_id bigint NOT NULL,
    reaction character varying(50) NOT NULL,
    created_at timestamp without time zone
);


ALTER TABLE public.comment_reactions OWNER TO lightidea_1;

--
-- Name: cost_centers; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.cost_centers (
    id character varying(36) NOT NULL,
    organization_id bigint,
    name character varying(255) NOT NULL,
    code character varying(50) NOT NULL,
    description character varying(500),
    department_id bigint,
    budget_amount numeric(12,2),
    budget_period character varying(20),
    is_active boolean,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.cost_centers OWNER TO lightidea_1;

--
-- Name: countries; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.countries (
    id_code character varying(3) NOT NULL,
    name character varying(100) NOT NULL,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.countries OWNER TO lightidea_1;

--
-- Name: countries_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.countries_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.countries_id_seq OWNER TO lightidea_1;

--
-- Name: countries_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.countries_id_seq OWNED BY public.countries.id;


--
-- Name: custom_field_definitions; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.custom_field_definitions (
    id character varying NOT NULL,
    project_id bigint NOT NULL,
    name character varying(120) NOT NULL,
    field_type public.fieldtype NOT NULL,
    options json,
    is_required boolean,
    display_order character varying,
    created_at timestamp without time zone
);


ALTER TABLE public.custom_field_definitions OWNER TO lightidea_1;

--
-- Name: custom_field_values; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.custom_field_values (
    id character varying NOT NULL,
    task_id bigint NOT NULL,
    field_id character varying NOT NULL,
    value text,
    updated_at timestamp without time zone
);


ALTER TABLE public.custom_field_values OWNER TO lightidea_1;

--
-- Name: department_categories; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.department_categories (
    organization_id bigint NOT NULL,
    name character varying(150) NOT NULL,
    slug character varying(150) NOT NULL,
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.department_categories OWNER TO lightidea_1;

--
-- Name: department_categories_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.department_categories_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.department_categories_id_seq OWNER TO lightidea_1;

--
-- Name: department_categories_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.department_categories_id_seq OWNED BY public.department_categories.id;


--
-- Name: department_managers; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.department_managers (
    organization_id bigint NOT NULL,
    department_id bigint NOT NULL,
    manager_id bigint NOT NULL,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.department_managers OWNER TO lightidea_1;

--
-- Name: department_managers_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.department_managers_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.department_managers_id_seq OWNER TO lightidea_1;

--
-- Name: department_managers_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.department_managers_id_seq OWNED BY public.department_managers.id;


--
-- Name: departments; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.departments (
    organization_id bigint NOT NULL,
    dept_code character varying(20),
    name character varying(150) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    description text,
    category_id bigint,
    manager_id bigint,
    parent_department_id bigint,
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    deleted_by bigint
);


ALTER TABLE public.departments OWNER TO lightidea_1;

--
-- Name: departments_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.departments_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.departments_id_seq OWNER TO lightidea_1;

--
-- Name: departments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.departments_id_seq OWNED BY public.departments.id;


--
-- Name: dropdown_configs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.dropdown_configs (
    id character varying(36) NOT NULL,
    organization_id bigint,
    category character varying(100) NOT NULL,
    key character varying(100) NOT NULL,
    label character varying(255) NOT NULL,
    color character varying(50),
    icon character varying(50),
    sort_order integer,
    is_active boolean,
    is_default boolean,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.dropdown_configs OWNER TO lightidea_1;

--
-- Name: email_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.email_logs (
    id character varying(36) NOT NULL,
    user_id bigint,
    recipient_email character varying(255) NOT NULL,
    recipient_name character varying(255),
    subject character varying(500) NOT NULL,
    template_id character varying(100),
    status character varying(20),
    sent_at timestamp without time zone,
    error_message text,
    metadata_json text,
    created_at timestamp without time zone
);


ALTER TABLE public.email_logs OWNER TO lightidea_1;

--
-- Name: email_preferences; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.email_preferences (
    id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    task_assignments boolean,
    task_comments boolean,
    task_mentions boolean,
    task_due_reminders boolean,
    task_overdue boolean,
    project_updates boolean,
    weekly_digest boolean,
    daily_summary boolean,
    approval_requests boolean,
    system_alerts boolean,
    reminder_enabled boolean,
    reminder_days_before json,
    reminder_time character varying(10),
    reminder_timezone character varying(50),
    digest_enabled boolean,
    digest_frequency character varying(20),
    digest_day_of_week integer,
    digest_day_of_month integer,
    digest_time character varying(10),
    digest_include_overdue boolean,
    digest_include_upcoming boolean,
    digest_include_completed boolean,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.email_preferences OWNER TO lightidea_1;

--
-- Name: employee_shift_assignments; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.employee_shift_assignments (
    id character varying(36) NOT NULL,
    organization_id bigint NOT NULL,
    user_id bigint NOT NULL,
    shift_id character varying(36) NOT NULL,
    effective_from date NOT NULL,
    effective_to date,
    is_active boolean,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.employee_shift_assignments OWNER TO lightidea_1;

--
-- Name: epics; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.epics (
    id character varying(36) NOT NULL,
    project_id bigint NOT NULL,
    phase_id character varying(36),
    sprint_id bigint,
    name character varying(255) NOT NULL,
    description text,
    color character varying(20),
    priority character varying(20),
    status character varying(20),
    start_date date,
    target_date date,
    "order" integer,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    is_deleted smallint DEFAULT 0 NOT NULL,
    deleted_at timestamp without time zone,
    slug character varying(150)
);


ALTER TABLE public.epics OWNER TO lightidea_1;

--
-- Name: expense_approvals; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.expense_approvals (
    id character varying(36) NOT NULL,
    expense_id character varying(36) NOT NULL,
    approver_id bigint NOT NULL,
    level integer,
    status character varying(20),
    decision_at timestamp without time zone,
    comments text,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.expense_approvals OWNER TO lightidea_1;

--
-- Name: expense_audit_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.expense_audit_logs (
    id character varying(36) NOT NULL,
    expense_id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    action character varying(50) NOT NULL,
    old_values json,
    new_values json,
    ip_address character varying(50),
    user_agent character varying(500),
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.expense_audit_logs OWNER TO lightidea_1;

--
-- Name: expense_categories; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.expense_categories (
    id character varying(36) NOT NULL,
    organization_id bigint,
    name character varying(100) NOT NULL,
    code character varying(20) NOT NULL,
    description character varying(500),
    icon character varying(50),
    color character varying(20),
    default_budget numeric(12,2),
    requires_receipt boolean,
    is_active boolean,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now(),
    deleted_at timestamp without time zone
);


ALTER TABLE public.expense_categories OWNER TO lightidea_1;

--
-- Name: expense_items; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.expense_items (
    id character varying(36) NOT NULL,
    expense_id character varying(36) NOT NULL,
    date date NOT NULL,
    expense_type character varying(30),
    category_id character varying(36),
    amount numeric(12,2) NOT NULL,
    currency character varying(10),
    currency_rate numeric(10,4),
    description text,
    vendor character varying(255),
    attachment_url character varying(500),
    receipt_path character varying(500),
    ocr_data json,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.expense_items OWNER TO lightidea_1;

--
-- Name: expenses; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.expenses (
    id character varying(36) NOT NULL,
    organization_id bigint,
    user_id bigint NOT NULL,
    title character varying(255) NOT NULL,
    description text,
    project_id bigint,
    cost_center_id character varying(36),
    total_amount numeric(12,2),
    currency character varying(10),
    vendor character varying(255),
    payment_method character varying(30),
    status character varying(20),
    rejection_reason text,
    return_reason text,
    current_approval_level integer,
    required_approval_levels integer,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now(),
    submitted_at timestamp without time zone,
    approved_at timestamp without time zone,
    rejected_at timestamp without time zone,
    paid_at timestamp without time zone
);


ALTER TABLE public.expenses OWNER TO lightidea_1;

--
-- Name: file_storage; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.file_storage (
    id character varying(36) NOT NULL,
    filename character varying(255) NOT NULL,
    original_filename character varying(255) NOT NULL,
    file_path character varying(500) NOT NULL,
    file_size integer,
    mime_type character varying(100),
    checksum character varying(64),
    provider character varying(50),
    bucket character varying(255),
    external_url character varying(500),
    uploaded_by_id bigint,
    workspace_id character varying(36),
    entity_type character varying(50),
    entity_id character varying(36),
    is_public boolean,
    is_deleted boolean,
    deleted_at timestamp without time zone,
    created_at timestamp without time zone
);


ALTER TABLE public.file_storage OWNER TO lightidea_1;

--
-- Name: help_article_attachments; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.help_article_attachments (
    article_id bigint,
    original_filename character varying(255) NOT NULL,
    stored_filename character varying(255) NOT NULL,
    file_path character varying(500) NOT NULL,
    file_size integer,
    mime_type character varying(100),
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.help_article_attachments OWNER TO lightidea_1;

--
-- Name: help_article_attachments_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.help_article_attachments_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.help_article_attachments_id_seq OWNER TO lightidea_1;

--
-- Name: help_article_attachments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.help_article_attachments_id_seq OWNED BY public.help_article_attachments.id;


--
-- Name: help_articles; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.help_articles (
    title character varying(255) NOT NULL,
    slug character varying(255) NOT NULL,
    category_id bigint NOT NULL,
    content text NOT NULL,
    attachments text,
    sort_order integer DEFAULT 0 NOT NULL,
    is_published smallint DEFAULT 0 NOT NULL,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.help_articles OWNER TO lightidea_1;

--
-- Name: help_articles_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.help_articles_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.help_articles_id_seq OWNER TO lightidea_1;

--
-- Name: help_articles_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.help_articles_id_seq OWNED BY public.help_articles.id;


--
-- Name: help_categories; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.help_categories (
    title character varying(150) NOT NULL,
    slug character varying(150) NOT NULL,
    parent_id bigint,
    sort_order integer DEFAULT 0 NOT NULL,
    is_active smallint DEFAULT 1 NOT NULL,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.help_categories OWNER TO lightidea_1;

--
-- Name: help_categories_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.help_categories_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.help_categories_id_seq OWNER TO lightidea_1;

--
-- Name: help_categories_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.help_categories_id_seq OWNED BY public.help_categories.id;


--
-- Name: holidays; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.holidays (
    organization_id bigint NOT NULL,
    name character varying(150) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    date date NOT NULL,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.holidays OWNER TO lightidea_1;

--
-- Name: holidays_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.holidays_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.holidays_id_seq OWNER TO lightidea_1;

--
-- Name: holidays_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.holidays_id_seq OWNED BY public.holidays.id;


--
-- Name: integrations; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.integrations (
    id character varying(36) NOT NULL,
    name character varying(255) NOT NULL,
    type character varying(50) NOT NULL,
    provider character varying(50) NOT NULL,
    config json,
    credentials json,
    workspace_id character varying(36),
    user_id bigint,
    is_active boolean,
    last_sync_at timestamp without time zone,
    last_error text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.integrations OWNER TO lightidea_1;

--
-- Name: invoices; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.invoices (
    id bigint NOT NULL,
    organization_id bigint,
    invoice_number character varying(100),
    client_id bigint,
    project_id bigint,
    issue_date date,
    due_date date,
    subtotal numeric(14,2),
    total_amount numeric(14,2),
    currency character varying(10),
    invoice_status character varying(20),
    notes text,
    paid_at timestamp without time zone,
    is_deleted integer,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.invoices OWNER TO lightidea_1;

--
-- Name: invoices_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.invoices_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.invoices_id_seq OWNER TO lightidea_1;

--
-- Name: invoices_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.invoices_id_seq OWNED BY public.invoices.id;


--
-- Name: leave_approvals; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.leave_approvals (
    id character varying(36) NOT NULL,
    leave_request_id character varying(36) NOT NULL,
    approver_id bigint NOT NULL,
    level integer,
    status character varying(20),
    decision_at timestamp without time zone,
    comments text,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.leave_approvals OWNER TO lightidea_1;

--
-- Name: leave_balances; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.leave_balances (
    id character varying(36) NOT NULL,
    organization_id bigint NOT NULL,
    user_id bigint NOT NULL,
    leave_type_id character varying(36) NOT NULL,
    period_year integer NOT NULL,
    opening_balance numeric(6,2),
    accrued numeric(6,2),
    used numeric(6,2),
    adjusted numeric(6,2),
    closing_balance numeric(6,2),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.leave_balances OWNER TO lightidea_1;

--
-- Name: leave_policies; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.leave_policies (
    id character varying(36) NOT NULL,
    organization_id bigint NOT NULL,
    leave_type_id character varying(36) NOT NULL,
    department_id bigint,
    employment_type character varying(50),
    annual_entitlement numeric(5,2),
    min_notice_days integer,
    max_consecutive_days integer,
    is_active boolean,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.leave_policies OWNER TO lightidea_1;

--
-- Name: leave_requests; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.leave_requests (
    id character varying(36) NOT NULL,
    organization_id bigint NOT NULL,
    user_id bigint NOT NULL,
    leave_type_id character varying(36) NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    is_half_day boolean,
    total_days numeric(4,1) NOT NULL,
    reason text,
    status character varying(20),
    current_approval_level integer,
    required_approval_levels integer,
    submitted_at timestamp without time zone,
    decided_at timestamp without time zone,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.leave_requests OWNER TO lightidea_1;

--
-- Name: leave_types; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.leave_types (
    id character varying(36) NOT NULL,
    organization_id bigint NOT NULL,
    name character varying(100) NOT NULL,
    code character varying(20) NOT NULL,
    is_paid boolean,
    accrual_frequency character varying(20),
    accrual_amount numeric(5,2),
    max_balance numeric(5,2),
    carry_forward_limit numeric(5,2),
    requires_document boolean,
    color character varying(20),
    is_active boolean,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.leave_types OWNER TO lightidea_1;

--
-- Name: mfa_settings; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.mfa_settings (
    id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    secret_key character varying(100),
    is_enabled character varying(10),
    backup_codes json,
    verified_at timestamp without time zone,
    last_used_at timestamp without time zone,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.mfa_settings OWNER TO lightidea_1;

--
-- Name: milestones; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.milestones (
    project_id bigint NOT NULL,
    name character varying(255) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    description text,
    start_date date,
    due_date date,
    budget_hours numeric(10,2),
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.milestones OWNER TO lightidea_1;

--
-- Name: milestones_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.milestones_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.milestones_id_seq OWNER TO lightidea_1;

--
-- Name: milestones_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.milestones_id_seq OWNED BY public.milestones.id;


--
-- Name: notification_preferences; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.notification_preferences (
    id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    email_enabled boolean,
    push_enabled boolean,
    task_assigned boolean,
    task_completed boolean,
    task_due_soon boolean,
    task_overdue boolean,
    task_commented boolean,
    task_mentioned boolean,
    project_updates boolean,
    team_updates boolean,
    daily_digest boolean,
    weekly_digest boolean,
    digest_time character varying(10),
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.notification_preferences OWNER TO lightidea_1;

--
-- Name: notification_rules; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.notification_rules (
    id character varying(36) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    trigger_type character varying(50) NOT NULL,
    trigger_value integer,
    trigger_unit character varying(20),
    notify_assignee boolean,
    notify_owner boolean,
    notify_team_lead boolean,
    notify_project_manager boolean,
    notify_roles json,
    escalate_to_id bigint,
    project_id bigint,
    team_id bigint,
    is_active boolean,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.notification_rules OWNER TO lightidea_1;

--
-- Name: notifications; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.notifications (
    id character varying(36) NOT NULL,
    organization_id bigint,
    user_id bigint NOT NULL,
    type character varying(50) NOT NULL,
    title character varying(255) NOT NULL,
    message text,
    entity_type character varying(50),
    entity_id bigint,
    link character varying(500),
    icon character varying(50),
    data json,
    is_read boolean,
    is_archived boolean,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    read_at timestamp without time zone
);


ALTER TABLE public.notifications OWNER TO lightidea_1;

--
-- Name: organizations; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.organizations (
    name character varying(255) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    domain character varying(255),
    timezone character varying(100) DEFAULT 'UTC'::character varying,
    currency character varying(10) DEFAULT 'USD'::character varying,
    subscription_plan character varying(50),
    subscription_status smallint DEFAULT 1,
    billing_cycle_start date,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.organizations OWNER TO lightidea_1;

--
-- Name: organizations_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.organizations_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.organizations_id_seq OWNER TO lightidea_1;

--
-- Name: organizations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.organizations_id_seq OWNED BY public.organizations.id;


--
-- Name: permissions; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.permissions (
    key character varying(100) NOT NULL,
    name character varying(150),
    display_name character varying(200),
    description text,
    resource_type character varying(100),
    action character varying(100),
    category character varying(100),
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.permissions OWNER TO lightidea_1;

--
-- Name: permissions_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.permissions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.permissions_id_seq OWNER TO lightidea_1;

--
-- Name: permissions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.permissions_id_seq OWNED BY public.permissions.id;


--
-- Name: project_invites; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.project_invites (
    id bigint NOT NULL,
    organization_id bigint NOT NULL,
    project_id bigint NOT NULL,
    email character varying(255) NOT NULL,
    role_id bigint NOT NULL,
    reporting_to bigint,
    invitation_code character varying(64) NOT NULL,
    invite_date timestamp without time zone NOT NULL,
    expire_date timestamp without time zone NOT NULL,
    status character varying(20) DEFAULT 'pending'::character varying NOT NULL,
    invited_by bigint,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL
);


ALTER TABLE public.project_invites OWNER TO lightidea_1;

--
-- Name: project_invites_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.project_invites_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.project_invites_id_seq OWNER TO lightidea_1;

--
-- Name: project_invites_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.project_invites_id_seq OWNED BY public.project_invites.id;


--
-- Name: project_milestones; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.project_milestones (
    id character varying(36) NOT NULL,
    project_id bigint NOT NULL,
    phase_id character varying(36),
    name character varying(255) NOT NULL,
    description text,
    due_date date,
    completed_date date,
    is_completed boolean,
    is_critical boolean,
    color character varying(20),
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.project_milestones OWNER TO lightidea_1;

--
-- Name: project_phases; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.project_phases (
    id character varying(36) NOT NULL,
    project_id bigint NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    "order" integer,
    start_date date,
    end_date date,
    status character varying(20),
    color character varying(20),
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.project_phases OWNER TO lightidea_1;

--
-- Name: project_settings; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.project_settings (
    organization_id bigint NOT NULL,
    project_id bigint NOT NULL,
    milestone integer NOT NULL,
    epic integer NOT NULL,
    sprint integer NOT NULL,
    timesheet integer NOT NULL,
    task integer NOT NULL,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.project_settings OWNER TO lightidea_1;

--
-- Name: project_settings_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.project_settings_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.project_settings_id_seq OWNER TO lightidea_1;

--
-- Name: project_settings_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.project_settings_id_seq OWNED BY public.project_settings.id;


--
-- Name: project_templates; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.project_templates (
    id character varying(36) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    default_status character varying(20),
    phases json,
    epics json,
    milestones json,
    task_templates json,
    default_settings json,
    is_active boolean,
    created_by_id bigint,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.project_templates OWNER TO lightidea_1;

--
-- Name: project_types; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.project_types (
    organization_id bigint NOT NULL,
    name character varying(100) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.project_types OWNER TO lightidea_1;

--
-- Name: project_types_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.project_types_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.project_types_id_seq OWNER TO lightidea_1;

--
-- Name: project_types_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.project_types_id_seq OWNED BY public.project_types.id;


--
-- Name: project_users; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.project_users (
    organization_id bigint NOT NULL,
    project_id bigint NOT NULL,
    user_id bigint NOT NULL,
    role_id bigint,
    reporting_to bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.project_users OWNER TO lightidea_1;

--
-- Name: project_users_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.project_users_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.project_users_id_seq OWNER TO lightidea_1;

--
-- Name: project_users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.project_users_id_seq OWNED BY public.project_users.id;


--
-- Name: projects; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.projects (
    organization_id bigint NOT NULL,
    name character varying(255) NOT NULL,
    code character varying(50) NOT NULL,
    short_name character varying(50),
    country_code character varying(10),
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    client_id bigint NOT NULL,
    project_manager_id bigint,
    project_type_id bigint NOT NULL,
    description text,
    billing_type character varying(50),
    budget_hours numeric(10,2),
    budget_cost numeric(15,2),
    start_date date,
    end_date date,
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.projects OWNER TO lightidea_1;

--
-- Name: projects_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.projects_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.projects_id_seq OWNER TO lightidea_1;

--
-- Name: projects_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.projects_id_seq OWNED BY public.projects.id;


--
-- Name: revoked_tokens; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.revoked_tokens (
    id integer NOT NULL,
    jti character varying(64) NOT NULL,
    user_id integer,
    revoked_at timestamp without time zone NOT NULL,
    expires_at timestamp without time zone NOT NULL,
    reason character varying(64)
);


ALTER TABLE public.revoked_tokens OWNER TO lightidea_1;

--
-- Name: revoked_tokens_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.revoked_tokens_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.revoked_tokens_id_seq OWNER TO lightidea_1;

--
-- Name: revoked_tokens_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.revoked_tokens_id_seq OWNED BY public.revoked_tokens.id;


--
-- Name: role_page_access; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.role_page_access (
    organization_id bigint NOT NULL,
    role_id bigint NOT NULL,
    page_key character varying(100) NOT NULL,
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.role_page_access OWNER TO lightidea_1;

--
-- Name: role_page_access_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.role_page_access_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.role_page_access_id_seq OWNER TO lightidea_1;

--
-- Name: role_page_access_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.role_page_access_id_seq OWNED BY public.role_page_access.id;


--
-- Name: role_permissions; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.role_permissions (
    organization_id bigint NOT NULL,
    role_id bigint NOT NULL,
    permission_id bigint NOT NULL,
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.role_permissions OWNER TO lightidea_1;

--
-- Name: role_permissions_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.role_permissions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.role_permissions_id_seq OWNER TO lightidea_1;

--
-- Name: role_permissions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.role_permissions_id_seq OWNED BY public.role_permissions.id;


--
-- Name: roles; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.roles (
    organization_id bigint NOT NULL,
    name character varying(100) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    accessible_pages text DEFAULT '[]'::text,
    is_admin_role smallint DEFAULT 0 NOT NULL,
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    user_id bigint
);


ALTER TABLE public.roles OWNER TO lightidea_1;

--
-- Name: roles_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.roles_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.roles_id_seq OWNER TO lightidea_1;

--
-- Name: roles_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.roles_id_seq OWNED BY public.roles.id;


--
-- Name: saved_filters; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.saved_filters (
    id character varying(36) NOT NULL,
    name character varying(100) NOT NULL,
    description character varying(500),
    entity_type character varying(50) NOT NULL,
    filter_config json NOT NULL,
    sort_config json,
    view_type character varying(50),
    is_shared character varying(10),
    share_token character varying(100),
    user_id bigint NOT NULL,
    workspace_id character varying(36),
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.saved_filters OWNER TO lightidea_1;

--
-- Name: saved_views; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.saved_views (
    id character varying(36) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    view_type character varying(50) NOT NULL,
    is_default boolean,
    is_shared boolean,
    owner_id bigint NOT NULL,
    columns_json text,
    filters_json text,
    sorts_json text,
    grouping_json text,
    color_by character varying(50),
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.saved_views OWNER TO lightidea_1;

--
-- Name: scheduled_reports; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.scheduled_reports (
    id character varying(36) NOT NULL,
    name character varying(200) NOT NULL,
    report_type character varying(50) NOT NULL,
    report_config json,
    export_format character varying(20),
    schedule_type character varying(20) NOT NULL,
    schedule_day character varying(10),
    schedule_time character varying(10),
    recipients json,
    is_active character varying(10),
    last_run_at timestamp without time zone,
    next_run_at timestamp without time zone,
    created_by_id bigint NOT NULL,
    workspace_id character varying(36),
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.scheduled_reports OWNER TO lightidea_1;

--
-- Name: settings; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.settings (
    organization_id bigint NOT NULL,
    key character varying(100) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    value text,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.settings OWNER TO lightidea_1;

--
-- Name: settings_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.settings_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.settings_id_seq OWNER TO lightidea_1;

--
-- Name: settings_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.settings_id_seq OWNED BY public.settings.id;


--
-- Name: sprints; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.sprints (
    organization_id bigint NOT NULL,
    project_id bigint NOT NULL,
    name character varying(150) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    milestone_id bigint,
    goal text,
    start_date date,
    end_date date,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.sprints OWNER TO lightidea_1;

--
-- Name: sprints_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.sprints_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.sprints_id_seq OWNER TO lightidea_1;

--
-- Name: sprints_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.sprints_id_seq OWNED BY public.sprints.id;


--
-- Name: support_requests; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.support_requests (
    id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    subject character varying(255),
    message text NOT NULL,
    priority character varying(20),
    related_module character varying(50),
    image_url character varying(500),
    is_draft boolean,
    recipient_ids text,
    status character varying(20),
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now(),
    resolved_at timestamp without time zone
);


ALTER TABLE public.support_requests OWNER TO lightidea_1;

--
-- Name: task_assignees; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_assignees (
    id character varying(36) NOT NULL,
    task_id bigint NOT NULL,
    user_id bigint NOT NULL,
    role character varying(50),
    assigned_by_id bigint,
    assigned_at timestamp without time zone,
    is_primary boolean
);


ALTER TABLE public.task_assignees OWNER TO lightidea_1;

--
-- Name: task_assignment_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_assignment_logs (
    id bigint NOT NULL,
    organization_id bigint,
    task_id bigint,
    from_user_id bigint,
    to_user_id bigint,
    action smallint,
    remarks text,
    created_at timestamp without time zone
);


ALTER TABLE public.task_assignment_logs OWNER TO lightidea_1;

--
-- Name: task_assignment_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.task_assignment_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.task_assignment_logs_id_seq OWNER TO lightidea_1;

--
-- Name: task_assignment_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.task_assignment_logs_id_seq OWNED BY public.task_assignment_logs.id;


--
-- Name: task_attachments; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_attachments (
    id bigint NOT NULL,
    task_id bigint NOT NULL,
    uploaded_by bigint NOT NULL,
    file_name character varying(255),
    file_path text,
    file_type character varying(100),
    file_size bigint,
    status smallint,
    is_deleted smallint,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.task_attachments OWNER TO lightidea_1;

--
-- Name: task_attachments_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.task_attachments_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.task_attachments_id_seq OWNER TO lightidea_1;

--
-- Name: task_attachments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.task_attachments_id_seq OWNED BY public.task_attachments.id;


--
-- Name: task_audit_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_audit_logs (
    id character varying(36) NOT NULL,
    task_id bigint NOT NULL,
    user_id bigint NOT NULL,
    action character varying(50) NOT NULL,
    field_name character varying(100),
    old_value text,
    new_value text,
    extra_data json,
    created_at timestamp without time zone
);


ALTER TABLE public.task_audit_logs OWNER TO lightidea_1;

--
-- Name: task_comments; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_comments (
    id bigint NOT NULL,
    task_id bigint NOT NULL,
    user_id bigint NOT NULL,
    comment text NOT NULL,
    parent_id bigint,
    status smallint,
    is_deleted smallint,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.task_comments OWNER TO lightidea_1;

--
-- Name: task_comments_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.task_comments_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.task_comments_id_seq OWNER TO lightidea_1;

--
-- Name: task_comments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.task_comments_id_seq OWNED BY public.task_comments.id;


--
-- Name: task_dependencies; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_dependencies (
    id character varying(36) NOT NULL,
    predecessor_id bigint NOT NULL,
    successor_id bigint NOT NULL,
    dependency_type character varying(10),
    lag_days integer,
    is_blocking boolean,
    created_at timestamp without time zone
);


ALTER TABLE public.task_dependencies OWNER TO lightidea_1;

--
-- Name: task_reminders; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_reminders (
    id character varying(36) NOT NULL,
    task_id bigint NOT NULL,
    user_id bigint NOT NULL,
    reminder_date timestamp without time zone NOT NULL,
    message text,
    is_sent boolean,
    sent_at timestamp without time zone,
    created_at timestamp without time zone
);


ALTER TABLE public.task_reminders OWNER TO lightidea_1;

--
-- Name: task_status_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_status_logs (
    id bigint NOT NULL,
    task_id bigint,
    from_status_id bigint,
    to_status_id bigint,
    changed_by bigint,
    changed_at timestamp without time zone,
    status smallint,
    is_deleted smallint,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.task_status_logs OWNER TO lightidea_1;

--
-- Name: task_status_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.task_status_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.task_status_logs_id_seq OWNER TO lightidea_1;

--
-- Name: task_status_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.task_status_logs_id_seq OWNED BY public.task_status_logs.id;


--
-- Name: task_statuses; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_statuses (
    organization_id bigint NOT NULL,
    name character varying(100) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    sequence integer,
    color character varying(20),
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.task_statuses OWNER TO lightidea_1;

--
-- Name: task_statuses_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.task_statuses_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.task_statuses_id_seq OWNER TO lightidea_1;

--
-- Name: task_statuses_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.task_statuses_id_seq OWNED BY public.task_statuses.id;


--
-- Name: task_templates; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_templates (
    id character varying(36) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    task_name_template character varying(255) NOT NULL,
    task_description text,
    default_priority character varying(20),
    default_status character varying(20),
    estimated_hours integer,
    default_tags json,
    custom_fields json,
    subtasks json,
    checklist json,
    project_id bigint,
    team_id bigint,
    is_global boolean,
    is_active boolean,
    created_by_id bigint,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.task_templates OWNER TO lightidea_1;

--
-- Name: task_time_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.task_time_logs (
    id bigint NOT NULL,
    task_id bigint,
    user_id bigint,
    start_time timestamp without time zone,
    end_time timestamp without time zone,
    duration numeric(6,2),
    description character varying,
    status smallint,
    is_deleted smallint,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.task_time_logs OWNER TO lightidea_1;

--
-- Name: task_time_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.task_time_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.task_time_logs_id_seq OWNER TO lightidea_1;

--
-- Name: task_time_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.task_time_logs_id_seq OWNED BY public.task_time_logs.id;


--
-- Name: tasks; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.tasks (
    project_id bigint NOT NULL,
    milestone_id bigint,
    sprint_id bigint,
    epic_id character varying(36),
    parent_task_id bigint,
    status_id bigint,
    name character varying(255) NOT NULL,
    description text,
    assigned_to bigint,
    assignment_status smallint DEFAULT 0,
    created_by bigint,
    reporting_to bigint,
    estimated_hours numeric(10,2),
    priority smallint,
    start_date date,
    due_date date,
    allow_delegate smallint DEFAULT 0 NOT NULL,
    completed_at timestamp without time zone,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone,
    allow_deligate smallint DEFAULT 0 NOT NULL
);


ALTER TABLE public.tasks OWNER TO lightidea_1;

--
-- Name: tasks_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.tasks_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.tasks_id_seq OWNER TO lightidea_1;

--
-- Name: tasks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.tasks_id_seq OWNED BY public.tasks.id;


--
-- Name: team_members; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.team_members (
    id character varying(36) NOT NULL,
    team_id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    role character varying(50),
    allocation_percentage double precision,
    start_date date,
    end_date date,
    is_active boolean,
    created_at timestamp without time zone
);


ALTER TABLE public.team_members OWNER TO lightidea_1;

--
-- Name: teams; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.teams (
    id character varying(36) NOT NULL,
    organization_id bigint,
    name character varying(255) NOT NULL,
    description text,
    parent_team_id character varying(36),
    department_id bigint,
    lead_id bigint,
    capacity_hours_week double precision,
    color character varying(20),
    icon character varying(50),
    settings json,
    is_active boolean,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.teams OWNER TO lightidea_1;

--
-- Name: time_entries; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.time_entries (
    id character varying(36) NOT NULL,
    timesheet_id character varying(36) NOT NULL,
    project_id bigint,
    task_id bigint,
    task_name character varying(255),
    milestone_id bigint,
    sprint_id bigint,
    epic_id character varying(36),
    day date NOT NULL,
    hours double precision,
    notes text,
    expenditure_type character varying(120),
    line_key character varying(64),
    line_order integer NOT NULL
);


ALTER TABLE public.time_entries OWNER TO lightidea_1;

--
-- Name: time_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.time_logs (
    id character varying(36) NOT NULL,
    organization_id bigint,
    user_id bigint NOT NULL,
    task_id bigint,
    project_id bigint,
    date timestamp without time zone NOT NULL,
    hours double precision NOT NULL,
    started_at timestamp without time zone,
    ended_at timestamp without time zone,
    notes text,
    is_billable boolean,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.time_logs OWNER TO lightidea_1;

--
-- Name: timesheet_approvals; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.timesheet_approvals (
    id character varying(36) NOT NULL,
    timesheet_id character varying(36) NOT NULL,
    approver_user_id bigint,
    actor_user_id bigint,
    decision character varying(30) NOT NULL,
    comment text,
    created_at timestamp without time zone DEFAULT now(),
    acted_at timestamp without time zone
);


ALTER TABLE public.timesheet_approvals OWNER TO lightidea_1;

--
-- Name: timesheet_entries; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.timesheet_entries (
    status smallint DEFAULT 0,
    organization_id bigint NOT NULL,
    user_id bigint NOT NULL,
    project_id bigint NOT NULL,
    task_id bigint,
    date date NOT NULL,
    hours_logged numeric(5,2) NOT NULL,
    description text,
    billable smallint DEFAULT 0,
    approved_by bigint,
    approved_at timestamp without time zone,
    rejection_reason text,
    id bigint NOT NULL,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.timesheet_entries OWNER TO lightidea_1;

--
-- Name: timesheet_entries_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.timesheet_entries_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.timesheet_entries_id_seq OWNER TO lightidea_1;

--
-- Name: timesheet_entries_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.timesheet_entries_id_seq OWNED BY public.timesheet_entries.id;


--
-- Name: timesheet_row_approvals; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.timesheet_row_approvals (
    id character varying(36) NOT NULL,
    timesheet_id character varying(36) NOT NULL,
    line_key character varying(64) NOT NULL,
    approver_user_id bigint,
    actor_user_id bigint,
    decision character varying(30) NOT NULL,
    comment text,
    created_at timestamp without time zone DEFAULT now(),
    acted_at timestamp without time zone
);


ALTER TABLE public.timesheet_row_approvals OWNER TO lightidea_1;

--
-- Name: timesheets; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.timesheets (
    id character varying(36) NOT NULL,
    organization_id bigint,
    user_id bigint NOT NULL,
    week_starting date NOT NULL,
    status character varying(30),
    total_hours double precision,
    achievement text,
    decision_comment text,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone,
    submitted_at timestamp without time zone,
    approved_at timestamp without time zone,
    denied_at timestamp without time zone,
    returned_at timestamp without time zone,
    last_resubmitted_at timestamp without time zone,
    approval_owner_project_id bigint,
    approval_owner_user_id bigint
);


ALTER TABLE public.timesheets OWNER TO lightidea_1;

--
-- Name: user_invites; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.user_invites (
    id character varying(36) NOT NULL,
    email character varying(255) NOT NULL,
    token character varying(100) NOT NULL,
    role character varying(50),
    team_id bigint,
    workspace_id character varying(36),
    status character varying(20),
    expires_at timestamp without time zone NOT NULL,
    invited_by_id bigint NOT NULL,
    accepted_at timestamp without time zone,
    created_at timestamp without time zone
);


ALTER TABLE public.user_invites OWNER TO lightidea_1;

--
-- Name: user_page_access; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.user_page_access (
    id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    page_key character varying(50) NOT NULL,
    is_granted boolean,
    granted_by bigint,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.user_page_access OWNER TO lightidea_1;

--
-- Name: user_role_assignments; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.user_role_assignments (
    organization_id bigint NOT NULL,
    user_id bigint NOT NULL,
    role_id bigint NOT NULL,
    is_primary smallint DEFAULT 0 NOT NULL,
    created_by bigint,
    updated_by bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.user_role_assignments OWNER TO lightidea_1;

--
-- Name: user_role_assignments_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.user_role_assignments_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.user_role_assignments_id_seq OWNER TO lightidea_1;

--
-- Name: user_role_assignments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.user_role_assignments_id_seq OWNED BY public.user_role_assignments.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.users (
    organization_id bigint NOT NULL,
    name character varying(150) NOT NULL,
    first_name character varying(150) NOT NULL,
    middle_name character varying(150),
    last_name character varying(150) NOT NULL,
    slug character varying(150) DEFAULT ''::character varying NOT NULL,
    email character varying(255) NOT NULL,
    password text NOT NULL,
    role_id bigint NOT NULL,
    user_roles bigint NOT NULL,
    department_id bigint NOT NULL,
    designation character varying(150) NOT NULL,
    hourly_rate numeric(10,2),
    cost numeric(10,2),
    country_code character varying(10),
    employment_type character varying(50) NOT NULL,
    last_login_at timestamp without time zone,
    is_admin smallint DEFAULT 0 NOT NULL,
    is_sso_user smallint DEFAULT 0 NOT NULL,
    force_password_reset smallint DEFAULT 0 NOT NULL,
    token text,
    password_reset_token text,
    password_reset_token_expires timestamp without time zone,
    created_by bigint,
    updated_by bigint,
    phone character varying(20),
    avatar_url text,
    bio text,
    employee_id_display character varying(50) NOT NULL,
    city character varying(100),
    pincode character varying(20),
    tax_address text,
    emergency_contact_name character varying(150),
    emergency_contact_no character varying(20),
    report_to bigint,
    id bigint NOT NULL,
    status smallint DEFAULT 1,
    is_deleted smallint DEFAULT 0,
    created_at timestamp without time zone,
    updated_at timestamp without time zone,
    deleted_at timestamp without time zone
);


ALTER TABLE public.users OWNER TO lightidea_1;

--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: lightidea_1
--

CREATE SEQUENCE public.users_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.users_id_seq OWNER TO lightidea_1;

--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: lightidea_1
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: view_shares; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.view_shares (
    id character varying(36) NOT NULL,
    view_id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    permission character varying(20),
    created_at timestamp without time zone
);


ALTER TABLE public.view_shares OWNER TO lightidea_1;

--
-- Name: webhook_logs; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.webhook_logs (
    id character varying(36) NOT NULL,
    webhook_id character varying(36) NOT NULL,
    event_type character varying(50) NOT NULL,
    payload json,
    status_code integer,
    response_body text,
    response_time_ms integer,
    attempt_number integer,
    is_success boolean,
    error_message text,
    created_at timestamp without time zone
);


ALTER TABLE public.webhook_logs OWNER TO lightidea_1;

--
-- Name: webhooks; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.webhooks (
    id character varying(36) NOT NULL,
    name character varying(255) NOT NULL,
    url character varying(500) NOT NULL,
    secret character varying(255),
    events json NOT NULL,
    workspace_id character varying(36),
    project_id bigint,
    headers json,
    retry_count integer,
    timeout_seconds integer,
    is_active boolean,
    last_triggered_at timestamp without time zone,
    failure_count integer,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.webhooks OWNER TO lightidea_1;

--
-- Name: workspace_members; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.workspace_members (
    id character varying(36) NOT NULL,
    workspace_id character varying(36) NOT NULL,
    user_id bigint NOT NULL,
    role character varying(50),
    permissions json,
    is_active boolean,
    joined_at timestamp without time zone
);


ALTER TABLE public.workspace_members OWNER TO lightidea_1;

--
-- Name: workspaces; Type: TABLE; Schema: public; Owner: lightidea_1
--

CREATE TABLE public.workspaces (
    id character varying(36) NOT NULL,
    organization_id bigint,
    name character varying(255) NOT NULL,
    slug character varying(100),
    description text,
    owner_id bigint,
    logo_url character varying(500),
    settings json,
    is_active boolean,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.workspaces OWNER TO lightidea_1;

--
-- Name: activity_logs id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.activity_logs ALTER COLUMN id SET DEFAULT nextval('public.activity_logs_id_seq'::regclass);


--
-- Name: clients id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.clients ALTER COLUMN id SET DEFAULT nextval('public.clients_id_seq'::regclass);


--
-- Name: countries id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.countries ALTER COLUMN id SET DEFAULT nextval('public.countries_id_seq'::regclass);


--
-- Name: department_categories id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_categories ALTER COLUMN id SET DEFAULT nextval('public.department_categories_id_seq'::regclass);


--
-- Name: department_managers id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_managers ALTER COLUMN id SET DEFAULT nextval('public.department_managers_id_seq'::regclass);


--
-- Name: departments id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.departments ALTER COLUMN id SET DEFAULT nextval('public.departments_id_seq'::regclass);


--
-- Name: help_article_attachments id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_article_attachments ALTER COLUMN id SET DEFAULT nextval('public.help_article_attachments_id_seq'::regclass);


--
-- Name: help_articles id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_articles ALTER COLUMN id SET DEFAULT nextval('public.help_articles_id_seq'::regclass);


--
-- Name: help_categories id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_categories ALTER COLUMN id SET DEFAULT nextval('public.help_categories_id_seq'::regclass);


--
-- Name: holidays id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.holidays ALTER COLUMN id SET DEFAULT nextval('public.holidays_id_seq'::regclass);


--
-- Name: invoices id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.invoices ALTER COLUMN id SET DEFAULT nextval('public.invoices_id_seq'::regclass);


--
-- Name: milestones id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.milestones ALTER COLUMN id SET DEFAULT nextval('public.milestones_id_seq'::regclass);


--
-- Name: organizations id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.organizations ALTER COLUMN id SET DEFAULT nextval('public.organizations_id_seq'::regclass);


--
-- Name: permissions id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.permissions ALTER COLUMN id SET DEFAULT nextval('public.permissions_id_seq'::regclass);


--
-- Name: project_invites id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_invites ALTER COLUMN id SET DEFAULT nextval('public.project_invites_id_seq'::regclass);


--
-- Name: project_settings id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_settings ALTER COLUMN id SET DEFAULT nextval('public.project_settings_id_seq'::regclass);


--
-- Name: project_types id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_types ALTER COLUMN id SET DEFAULT nextval('public.project_types_id_seq'::regclass);


--
-- Name: project_users id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_users ALTER COLUMN id SET DEFAULT nextval('public.project_users_id_seq'::regclass);


--
-- Name: projects id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.projects ALTER COLUMN id SET DEFAULT nextval('public.projects_id_seq'::regclass);


--
-- Name: revoked_tokens id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.revoked_tokens ALTER COLUMN id SET DEFAULT nextval('public.revoked_tokens_id_seq'::regclass);


--
-- Name: role_page_access id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_page_access ALTER COLUMN id SET DEFAULT nextval('public.role_page_access_id_seq'::regclass);


--
-- Name: role_permissions id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_permissions ALTER COLUMN id SET DEFAULT nextval('public.role_permissions_id_seq'::regclass);


--
-- Name: roles id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.roles ALTER COLUMN id SET DEFAULT nextval('public.roles_id_seq'::regclass);


--
-- Name: settings id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.settings ALTER COLUMN id SET DEFAULT nextval('public.settings_id_seq'::regclass);


--
-- Name: sprints id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.sprints ALTER COLUMN id SET DEFAULT nextval('public.sprints_id_seq'::regclass);


--
-- Name: task_assignment_logs id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignment_logs ALTER COLUMN id SET DEFAULT nextval('public.task_assignment_logs_id_seq'::regclass);


--
-- Name: task_attachments id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_attachments ALTER COLUMN id SET DEFAULT nextval('public.task_attachments_id_seq'::regclass);


--
-- Name: task_comments id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_comments ALTER COLUMN id SET DEFAULT nextval('public.task_comments_id_seq'::regclass);


--
-- Name: task_status_logs id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_status_logs ALTER COLUMN id SET DEFAULT nextval('public.task_status_logs_id_seq'::regclass);


--
-- Name: task_statuses id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_statuses ALTER COLUMN id SET DEFAULT nextval('public.task_statuses_id_seq'::regclass);


--
-- Name: task_time_logs id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_time_logs ALTER COLUMN id SET DEFAULT nextval('public.task_time_logs_id_seq'::regclass);


--
-- Name: tasks id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks ALTER COLUMN id SET DEFAULT nextval('public.tasks_id_seq'::regclass);


--
-- Name: timesheet_entries id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_entries ALTER COLUMN id SET DEFAULT nextval('public.timesheet_entries_id_seq'::regclass);


--
-- Name: user_role_assignments id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_role_assignments ALTER COLUMN id SET DEFAULT nextval('public.user_role_assignments_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Data for Name: active_timers; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.active_timers (id, organization_id, user_id, task_id, project_id, started_at, notes) FROM stdin;
\.


--
-- Data for Name: activity_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.activity_logs (organization_id, module, action, user_id, "time", meta_value, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	User	logged_in	1	2026-07-31 04:38:01.446535+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	1	1	0	\N	\N	\N
1	User	logged_in	1	2026-07-31 04:40:50.52927+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	2	1	0	\N	\N	\N
1	User	logged_in	1	2026-07-31 04:52:32.412378+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	3	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-05 08:13:13.602225+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	4	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-05 09:53:52.389842+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	5	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-05 09:57:53.770065+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	6	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-05 10:40:49.062611+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	7	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 04:27:40.682866+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	8	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 04:59:12.895907+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	9	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 04:59:33.094717+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	10	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 05:02:27.830455+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	11	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 05:02:28.80033+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	12	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 05:03:19.100614+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	13	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 05:06:34.68426+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	14	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 05:27:22.525456+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	15	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 05:49:20.701435+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	16	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 06:03:43.517753+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	17	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 07:28:19.697207+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	18	1	0	\N	\N	\N
1	Department	created	1	2026-08-06 07:28:48.124609+00	{"department_id": 2, "department_name": "Alpha", "slug": "alpha"}	19	1	0	\N	\N	\N
1	Client	created	1	2026-08-06 07:29:03.120245+00	{"client_id": 1, "client_name": "Alpha", "slug": "alpha"}	20	1	0	\N	\N	\N
1	users	create	1	2026-08-06 07:30:27.839552+00	{"user_id": 2}	21	1	0	\N	\N	\N
1	users	create	1	2026-08-06 07:31:09.759631+00	{"user_id": 3}	22	1	0	\N	\N	\N
1	Project	created	1	2026-08-06 07:31:34.037891+00	{"project_id": 1, "project_name": "Alpha"}	23	1	0	\N	\N	\N
1	User	logged_in	3	2026-08-06 07:32:25.135658+00	{"user_id": 3, "email": "sgunasekaran@lightidea.org", "organization_id": 1}	24	1	0	\N	\N	\N
1	User	logged_in	3	2026-08-06 07:38:23.747148+00	{"user_id": 3, "email": "sgunasekaran@lightidea.org", "organization_id": 1}	25	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 07:38:48.88641+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	26	1	0	\N	\N	\N
1	User	logged_in	3	2026-08-06 07:39:47.090428+00	{"user_id": 3, "email": "sgunasekaran@lightidea.org", "organization_id": 1}	27	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 07:40:17.314112+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	28	1	0	\N	\N	\N
1	User	logged_in	2	2026-08-06 07:48:35.074427+00	{"user_id": 2, "email": "mgopal@lightidea.org", "organization_id": 1}	29	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 08:36:04.868654+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	30	1	0	\N	\N	\N
1	User	logged_in	3	2026-08-06 08:36:34.034896+00	{"user_id": 3, "email": "sgunasekaran@lightidea.org", "organization_id": 1}	31	1	0	\N	\N	\N
1	User	logged_in	2	2026-08-06 08:44:32.245899+00	{"user_id": 2, "email": "mgopal@lightidea.org", "organization_id": 1}	32	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 09:51:52.749974+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	33	1	0	\N	\N	\N
1	User	logged_in	2	2026-08-06 10:03:31.311962+00	{"user_id": 2, "email": "mgopal@lightidea.org", "organization_id": 1}	34	1	0	\N	\N	\N
1	User	logged_in	3	2026-08-06 10:12:22.200897+00	{"user_id": 3, "email": "sgunasekaran@lightidea.org", "organization_id": 1}	35	1	0	\N	\N	\N
1	User	logged_in	2	2026-08-06 10:12:47.190655+00	{"user_id": 2, "email": "mgopal@lightidea.org", "organization_id": 1}	36	1	0	\N	\N	\N
1	User	logged_in	3	2026-08-06 10:13:12.733118+00	{"user_id": 3, "email": "sgunasekaran@lightidea.org", "organization_id": 1}	37	1	0	\N	\N	\N
1	User	logged_in	2	2026-08-06 10:13:46.130709+00	{"user_id": 2, "email": "mgopal@lightidea.org", "organization_id": 1}	38	1	0	\N	\N	\N
1	User	logged_in	2	2026-08-06 11:41:49.910968+00	{"user_id": 2, "email": "mgopal@lightidea.org", "organization_id": 1}	39	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 11:42:19.457755+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	40	1	0	\N	\N	\N
1	User	logged_in	3	2026-08-06 11:48:17.660601+00	{"user_id": 3, "email": "sgunasekaran@lightidea.org", "organization_id": 1}	41	1	0	\N	\N	\N
1	User	logged_in	2	2026-08-06 11:49:04.633505+00	{"user_id": 2, "email": "mgopal@lightidea.org", "organization_id": 1}	42	1	0	\N	\N	\N
1	User	logged_in	3	2026-08-06 12:05:42.938991+00	{"user_id": 3, "email": "sgunasekaran@lightidea.org", "organization_id": 1}	43	1	0	\N	\N	\N
1	User	logged_in	2	2026-08-06 12:20:29.450049+00	{"user_id": 2, "email": "mgopal@lightidea.org", "organization_id": 1}	44	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-06 12:27:01.506627+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	45	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-07 04:14:31.553246+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	46	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-07 04:35:24.314332+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	47	1	0	\N	\N	\N
1	User	logged_in	1	2026-08-10 04:46:44.352572+00	{"user_id": 1, "email": "admin@lightidea.com", "organization_id": 1}	48	1	0	\N	\N	\N
1	Client	created	1	2026-08-10 04:52:12.688421+00	{"client_id": 2, "client_name": "Lightidea", "slug": "lightidea"}	49	1	0	\N	\N	\N
1	users	create	1	2026-08-10 04:53:44.820513+00	{"user_id": 4}	50	1	0	\N	\N	\N
1	users	create	1	2026-08-10 04:54:19.506892+00	{"user_id": 5}	51	1	0	\N	\N	\N
1	Project	created	1	2026-08-10 04:54:38.38655+00	{"project_id": 2, "project_name": "Beta"}	52	1	0	\N	\N	\N
\.


--
-- Data for Name: approval_rules; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.approval_rules (id, organization_id, name, description, min_amount, max_amount, category, department_id, required_levels, auto_approve, priority, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: attendance_records; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.attendance_records (id, organization_id, user_id, shift_id, date, check_in_at, check_out_at, source, status, working_hours, late_minutes, early_leave_minutes, is_regularized, notes, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: attendance_regularization_requests; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.attendance_regularization_requests (id, organization_id, attendance_record_id, user_id, requested_check_in, requested_check_out, reason, status, decided_by, decided_at, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: attendance_shifts; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.attendance_shifts (id, organization_id, name, code, start_time, end_time, break_minutes, grace_minutes, working_days, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: automation_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.automation_logs (id, rule_id, trigger_entity_type, trigger_entity_id, trigger_event, conditions_met, actions_executed, status, error_message, execution_time_ms, created_at) FROM stdin;
\.


--
-- Data for Name: automation_rules; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.automation_rules (id, name, description, trigger_event, trigger_conditions, actions, project_id, team_id, priority, run_count, last_run_at, is_active, created_by_id, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: calendar_events; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.calendar_events (id, user_id, title, description, start_time, end_time, all_day, location, task_id, project_id, milestone_id, external_id, external_provider, sync_status, last_synced_at, is_recurring, recurrence_rule, reminders, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: capacities; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.capacities (id, organization_id, user_id, week_starting, available_hours, allocated_hours, logged_hours) FROM stdin;
\.


--
-- Data for Name: chat_history; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.chat_history (id, user_id, role, content, attachments, metadata, created_at) FROM stdin;
\.


--
-- Data for Name: clients; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.clients (organization_id, client_id, name, short_name, description, slug, contact_person, email, phone, billing_address, country_id, country_name, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	CLT001	Alpha	\N	\N	alpha	\N	\N	\N	\N	5	\N	1	1	1	1	0	2026-08-06 07:29:03.077576	2026-08-06 07:29:03.077576	\N
1	CLT002	Lightidea	\N	\N	lightidea	\N	\N	\N	\N	46	\N	1	1	2	1	0	2026-08-10 04:52:12.636781	2026-08-10 04:52:12.636781	\N
\.


--
-- Data for Name: comment_reactions; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.comment_reactions (id, comment_id, user_id, reaction, created_at) FROM stdin;
\.


--
-- Data for Name: cost_centers; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.cost_centers (id, organization_id, name, code, description, department_id, budget_amount, budget_period, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: countries; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.countries (id_code, name, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
AFG	Afghanistan	1	1	0	\N	\N	\N
ALB	Albania	2	1	0	\N	\N	\N
DZA	Algeria	3	1	0	\N	\N	\N
AND	Andorra	4	1	0	\N	\N	\N
AGO	Angola	5	1	0	\N	\N	\N
ARG	Argentina	6	1	0	\N	\N	\N
ARM	Armenia	7	1	0	\N	\N	\N
AUS	Australia	8	1	0	\N	\N	\N
AUT	Austria	9	1	0	\N	\N	\N
AZE	Azerbaijan	10	1	0	\N	\N	\N
BHR	Bahrain	11	1	0	\N	\N	\N
BGD	Bangladesh	12	1	0	\N	\N	\N
BEL	Belgium	13	1	0	\N	\N	\N
BRA	Brazil	14	1	0	\N	\N	\N
CAN	Canada	15	1	0	\N	\N	\N
CHN	China	16	1	0	\N	\N	\N
DNK	Denmark	17	1	0	\N	\N	\N
EGY	Egypt	18	1	0	\N	\N	\N
FIN	Finland	19	1	0	\N	\N	\N
FRA	France	20	1	0	\N	\N	\N
DEU	Germany	21	1	0	\N	\N	\N
GRC	Greece	22	1	0	\N	\N	\N
IND	India	23	1	0	\N	\N	\N
IDN	Indonesia	24	1	0	\N	\N	\N
IRL	Ireland	25	1	0	\N	\N	\N
ISR	Israel	26	1	0	\N	\N	\N
ITA	Italy	27	1	0	\N	\N	\N
JPN	Japan	28	1	0	\N	\N	\N
MEX	Mexico	29	1	0	\N	\N	\N
NLD	Netherlands	30	1	0	\N	\N	\N
NZL	New Zealand	31	1	0	\N	\N	\N
NOR	Norway	32	1	0	\N	\N	\N
PHL	Philippines	33	1	0	\N	\N	\N
POL	Poland	34	1	0	\N	\N	\N
PRT	Portugal	35	1	0	\N	\N	\N
QAT	Qatar	36	1	0	\N	\N	\N
RUS	Russia	37	1	0	\N	\N	\N
SAU	Saudi Arabia	38	1	0	\N	\N	\N
SGP	Singapore	39	1	0	\N	\N	\N
ZAF	South Africa	40	1	0	\N	\N	\N
ESP	Spain	41	1	0	\N	\N	\N
SWE	Sweden	42	1	0	\N	\N	\N
CHE	Switzerland	43	1	0	\N	\N	\N
THA	Thailand	44	1	0	\N	\N	\N
TUR	Turkey	45	1	0	\N	\N	\N
UAE	United Arab Emirates	46	1	0	\N	\N	\N
GBR	United Kingdom	47	1	0	\N	\N	\N
USA	United States	48	1	0	\N	\N	\N
VNM	Vietnam	49	1	0	\N	\N	\N
\.


--
-- Data for Name: custom_field_definitions; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.custom_field_definitions (id, project_id, name, field_type, options, is_required, display_order, created_at) FROM stdin;
\.


--
-- Data for Name: custom_field_values; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.custom_field_values (id, task_id, field_id, value, updated_at) FROM stdin;
\.


--
-- Data for Name: department_categories; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.department_categories (organization_id, name, slug, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: department_managers; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.department_managers (organization_id, department_id, manager_id, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: departments; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.departments (organization_id, dept_code, name, slug, description, category_id, manager_id, parent_department_id, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at, deleted_by) FROM stdin;
1	DEP002	Administration	administration	\N	\N	\N	\N	\N	\N	1	1	0	2026-07-31 04:37:07.013941	2026-07-31 04:37:07.013941	\N	\N
1	DEP001	Alpha	alpha	\N	\N	\N	\N	1	1	2	1	0	2026-08-06 07:28:48.050934	2026-08-06 07:28:48.050934	\N	\N
\.


--
-- Data for Name: dropdown_configs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.dropdown_configs (id, organization_id, category, key, label, color, icon, sort_order, is_active, is_default, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: email_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.email_logs (id, user_id, recipient_email, recipient_name, subject, template_id, status, sent_at, error_message, metadata_json, created_at) FROM stdin;
5a97c8be-069d-4813-aadd-0721e9577db8	\N	mgopal@lightidea.org	mgopal@lightidea.org	Welcome to TimeSheet App	general	failed	\N	Outlook mail is disabled	{"provider": "graph", "source": "email_service"}	2026-08-06 07:30:27.946913
963c61ba-5d85-4155-a258-bd88fdfd596e	\N	sgunasekaran@lightidea.org	sgunasekaran@lightidea.org	Welcome to TimeSheet App	general	failed	\N	Outlook mail is disabled	{"provider": "graph", "source": "email_service"}	2026-08-06 07:31:09.809616
e0e1d20a-a9b4-416c-8f08-178518afff8e	\N	marafa@lightidea.org	marafa@lightidea.org	Welcome to TimeSheet App	general	failed	\N	Outlook mail is disabled	{"provider": "graph", "source": "email_service"}	2026-08-10 04:53:44.851295
c37a5e11-af42-4c9a-9c18-93d97fa12126	\N	agusain@lightidea.org	agusain@lightidea.org	Welcome to TimeSheet App	general	failed	\N	Outlook mail is disabled	{"provider": "graph", "source": "email_service"}	2026-08-10 04:54:19.520505
\.


--
-- Data for Name: email_preferences; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.email_preferences (id, user_id, task_assignments, task_comments, task_mentions, task_due_reminders, task_overdue, project_updates, weekly_digest, daily_summary, approval_requests, system_alerts, reminder_enabled, reminder_days_before, reminder_time, reminder_timezone, digest_enabled, digest_frequency, digest_day_of_week, digest_day_of_month, digest_time, digest_include_overdue, digest_include_upcoming, digest_include_completed, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: employee_shift_assignments; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.employee_shift_assignments (id, organization_id, user_id, shift_id, effective_from, effective_to, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: epics; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.epics (id, project_id, phase_id, sprint_id, name, description, color, priority, status, start_date, target_date, "order", created_at, updated_at, is_deleted, deleted_at, slug) FROM stdin;
\.


--
-- Data for Name: expense_approvals; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.expense_approvals (id, expense_id, approver_id, level, status, decision_at, comments, created_at) FROM stdin;
\.


--
-- Data for Name: expense_audit_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.expense_audit_logs (id, expense_id, user_id, action, old_values, new_values, ip_address, user_agent, created_at) FROM stdin;
\.


--
-- Data for Name: expense_categories; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.expense_categories (id, organization_id, name, code, description, icon, color, default_budget, requires_receipt, is_active, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: expense_items; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.expense_items (id, expense_id, date, expense_type, category_id, amount, currency, currency_rate, description, vendor, attachment_url, receipt_path, ocr_data, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: expenses; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.expenses (id, organization_id, user_id, title, description, project_id, cost_center_id, total_amount, currency, vendor, payment_method, status, rejection_reason, return_reason, current_approval_level, required_approval_levels, created_at, updated_at, submitted_at, approved_at, rejected_at, paid_at) FROM stdin;
\.


--
-- Data for Name: file_storage; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.file_storage (id, filename, original_filename, file_path, file_size, mime_type, checksum, provider, bucket, external_url, uploaded_by_id, workspace_id, entity_type, entity_id, is_public, is_deleted, deleted_at, created_at) FROM stdin;
\.


--
-- Data for Name: help_article_attachments; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.help_article_attachments (article_id, original_filename, stored_filename, file_path, file_size, mime_type, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: help_articles; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.help_articles (title, slug, category_id, content, attachments, sort_order, is_published, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: help_categories; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.help_categories (title, slug, parent_id, sort_order, is_active, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: holidays; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.holidays (organization_id, name, slug, date, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: integrations; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.integrations (id, name, type, provider, config, credentials, workspace_id, user_id, is_active, last_sync_at, last_error, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: invoices; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.invoices (id, organization_id, invoice_number, client_id, project_id, issue_date, due_date, subtotal, total_amount, currency, invoice_status, notes, paid_at, is_deleted, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: leave_approvals; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.leave_approvals (id, leave_request_id, approver_id, level, status, decision_at, comments, created_at) FROM stdin;
8dad7ce4-1168-4146-89cb-3eb282ca031f	3f453c3f-49b1-4c48-941c-f8e4379d7774	2	1	approved	2026-08-06 08:44:41.484317	\N	2026-08-06 08:44:10.727481
1736aa79-252e-4dae-8ccf-c1aa26f1ece4	66339baa-65e6-4d79-ab6e-84f28e053a7e	2	1	approved	2026-08-06 10:12:51.27702	\N	2026-08-06 08:37:01.434922
43a55043-0f1b-410b-8759-279ddec75bca	ef3ea479-a39a-422c-9d58-9215dafe63cb	1	1	approved	2026-08-06 11:42:25.372493	\N	2026-08-06 11:41:57.76692
aa3cf268-ebb8-4645-8f40-7d1a2850b830	072f307d-8683-47f1-aa57-e995c77ab061	2	1	rejected	2026-08-06 12:05:21.039617	\N	2026-08-06 11:48:43.931739
e3bf7455-7cfc-4f47-8dd2-ea56a7193718	f77fe051-3456-41eb-b495-b2eb8cd61500	2	1	rejected	2026-08-06 12:05:23.235259	\N	2026-08-06 10:13:21.01773
f85a51d6-c3de-482b-aa28-af08c5da5538	d96665f2-b26a-49d4-8618-18b6fe5f1626	2	1	pending	\N	\N	2026-08-06 12:19:49.921439
eb2648d3-1d17-4a0e-8346-cb19fcc131bd	84d9c41e-80a2-4146-abb4-abca6885e8a7	1	1	pending	\N	\N	2026-08-06 12:25:54.941861
\.


--
-- Data for Name: leave_balances; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.leave_balances (id, organization_id, user_id, leave_type_id, period_year, opening_balance, accrued, used, adjusted, closing_balance, updated_at) FROM stdin;
6be5b865-57d3-431e-bda6-a6d13e109b24	1	2	5d22b474-f5a7-4075-b900-a61828471e3c	2026	0.00	5.00	0.00	0.00	5.00	2026-08-06 08:44:35.910445
65ab3f79-35bc-4b7e-ba5e-055b5ce0a896	1	1	1a81dfa1-418d-4c83-a2a8-4aa3cb66427f	2026	0.00	10.00	0.00	0.00	10.00	2026-08-06 09:51:57.934005
923b1e0f-42fa-4b7d-8d93-5a1e8b612075	1	1	5d22b474-f5a7-4075-b900-a61828471e3c	2026	0.00	5.00	0.00	0.00	5.00	2026-08-06 09:51:57.934005
df6a26fb-3f55-4868-9b25-fa94debfa279	1	3	5d22b474-f5a7-4075-b900-a61828471e3c	2026	0.00	5.00	2.00	0.00	3.00	2026-08-06 12:05:23.221263
f24215c6-e370-4a45-b973-e5e8e2e53078	1	3	1a81dfa1-418d-4c83-a2a8-4aa3cb66427f	2026	0.00	10.00	3.00	0.00	7.00	2026-08-06 12:19:49.921439
daf58954-3344-45af-880b-dcd0a42f4cdc	1	2	1a81dfa1-418d-4c83-a2a8-4aa3cb66427f	2026	0.00	10.00	2.00	0.00	8.00	2026-08-06 12:25:54.941861
\.


--
-- Data for Name: leave_policies; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.leave_policies (id, organization_id, leave_type_id, department_id, employment_type, annual_entitlement, min_notice_days, max_consecutive_days, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: leave_requests; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.leave_requests (id, organization_id, user_id, leave_type_id, start_date, end_date, is_half_day, total_days, reason, status, current_approval_level, required_approval_levels, submitted_at, decided_at, created_at, updated_at) FROM stdin;
3f453c3f-49b1-4c48-941c-f8e4379d7774	1	3	1a81dfa1-418d-4c83-a2a8-4aa3cb66427f	2026-08-06	2026-08-06	f	1.0	zxdcfvg	approved	0	1	2026-08-06 08:44:10.743968	2026-08-06 08:44:41.481829	2026-08-06 08:44:10.727481	2026-08-06 08:44:41.461903
66339baa-65e6-4d79-ab6e-84f28e053a7e	1	3	5d22b474-f5a7-4075-b900-a61828471e3c	2026-08-07	2026-08-08	f	2.0	sick	approved	0	1	2026-08-06 08:37:01.445156	2026-08-06 10:12:51.269344	2026-08-06 08:37:01.434922	2026-08-06 10:12:51.245686
ef3ea479-a39a-422c-9d58-9215dafe63cb	1	2	1a81dfa1-418d-4c83-a2a8-4aa3cb66427f	2026-08-06	2026-08-06	f	1.0	sdfvb	approved	0	1	2026-08-06 11:41:57.779508	2026-08-06 11:42:25.371363	2026-08-06 11:41:57.76692	2026-08-06 11:42:25.366099
072f307d-8683-47f1-aa57-e995c77ab061	1	3	5d22b474-f5a7-4075-b900-a61828471e3c	2026-08-06	2026-08-06	f	1.0	asdfg	rejected	0	1	2026-08-06 11:48:43.936287	2026-08-06 12:05:21.038769	2026-08-06 11:48:43.931739	2026-08-06 12:05:21.031119
f77fe051-3456-41eb-b495-b2eb8cd61500	1	3	5d22b474-f5a7-4075-b900-a61828471e3c	2026-08-06	2026-08-06	f	1.0	xfg	rejected	0	1	2026-08-06 10:13:21.045711	2026-08-06 12:05:23.23438	2026-08-06 10:13:21.01773	2026-08-06 12:05:23.221263
d96665f2-b26a-49d4-8618-18b6fe5f1626	1	3	1a81dfa1-418d-4c83-a2a8-4aa3cb66427f	2026-08-07	2026-08-08	f	2.0	for graduation day	pending	0	1	2026-08-06 12:19:49.925253	\N	2026-08-06 12:19:49.921439	2026-08-06 12:19:49.921439
84d9c41e-80a2-4146-abb4-abca6885e8a7	1	2	1a81dfa1-418d-4c83-a2a8-4aa3cb66427f	2026-08-06	2026-08-06	f	1.0	Temple	pending	0	1	2026-08-06 12:25:54.960403	\N	2026-08-06 12:25:54.941861	2026-08-06 12:25:54.941861
\.


--
-- Data for Name: leave_types; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.leave_types (id, organization_id, name, code, is_paid, accrual_frequency, accrual_amount, max_balance, carry_forward_limit, requires_document, color, is_active, created_at, updated_at) FROM stdin;
1a81dfa1-418d-4c83-a2a8-4aa3cb66427f	1	Casual Leave	CL	t	\N	\N	\N	\N	\N	\N	t	2026-08-06 08:28:20.568641	2026-08-06 08:28:20.568641
5d22b474-f5a7-4075-b900-a61828471e3c	1	Sick Leave	SL	t	\N	\N	\N	\N	\N	\N	t	2026-08-06 08:28:20.568641	2026-08-06 08:28:20.568641
\.


--
-- Data for Name: mfa_settings; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.mfa_settings (id, user_id, secret_key, is_enabled, backup_codes, verified_at, last_used_at, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: milestones; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.milestones (project_id, name, slug, description, start_date, due_date, budget_hours, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: notification_preferences; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.notification_preferences (id, user_id, email_enabled, push_enabled, task_assigned, task_completed, task_due_soon, task_overdue, task_commented, task_mentioned, project_updates, team_updates, daily_digest, weekly_digest, digest_time, created_at, updated_at) FROM stdin;
cfae80d2-c382-41dc-8d2e-b762bd7bfb99	2	t	t	t	t	t	t	t	t	t	t	f	t	09:00	2026-08-06 07:30:27.844785	2026-08-06 07:30:27.844798
b019982d-6464-4806-8945-fc2f41e59f0f	3	t	t	t	t	t	t	t	t	t	t	f	t	09:00	2026-08-06 07:31:09.765446	2026-08-06 07:31:09.765449
fae768de-7bf0-44f2-9914-e708e8c3f051	4	t	t	t	t	t	t	t	t	t	t	f	t	09:00	2026-08-10 04:53:44.823064	2026-08-10 04:53:44.823066
abda9f48-ddda-4ff7-827a-6cbf1f66b2ea	5	t	t	t	t	t	t	t	t	t	t	f	t	09:00	2026-08-10 04:54:19.507782	2026-08-10 04:54:19.507783
\.


--
-- Data for Name: notification_rules; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.notification_rules (id, name, description, trigger_type, trigger_value, trigger_unit, notify_assignee, notify_owner, notify_team_lead, notify_project_manager, notify_roles, escalate_to_id, project_id, team_id, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: notifications; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.notifications (id, organization_id, user_id, type, title, message, entity_type, entity_id, link, icon, data, is_read, is_archived, created_at, updated_at, deleted_at, read_at) FROM stdin;
d09508a8-1acf-4381-8d72-46dde5d75189	1	2	leave_update	New Leave Request	sudharshan applied for leave from 2026-08-07 to 2026-08-08.	\N	\N	/leave	\N	\N	f	f	2026-08-06 08:37:01.465078	\N	\N	\N
3b2af359-0f5a-47f8-ac2d-891334ae98fa	1	2	leave_update	New Leave Request	sudharshan applied for leave from 2026-08-06 to 2026-08-06.	\N	\N	/leave	\N	\N	f	f	2026-08-06 08:44:10.801802	\N	\N	\N
f6c6c35c-eab9-410e-820e-aa389ef7faa6	1	3	leave_update	Leave Approved	Your leave from 2026-08-06 to 2026-08-06 was approved.	\N	\N	/leave	\N	\N	f	f	2026-08-06 08:44:41.486795	\N	\N	\N
8c2953b6-38d8-4d29-9861-7c29b72ea331	1	3	leave_update	Leave Approved	Your leave from 2026-08-07 to 2026-08-08 was approved.	\N	\N	/leave	\N	\N	f	f	2026-08-06 10:12:51.285157	\N	\N	\N
532ca1c3-6c0f-4786-8054-603ae7636ddc	1	2	leave_update	New Leave Request	sudharshan applied for leave from 2026-08-06 to 2026-08-06.	\N	\N	/leave	\N	\N	f	f	2026-08-06 10:13:21.070786	\N	\N	\N
2d82f37c-d7ae-436d-84c8-d76ffedcba92	1	1	leave_update	New Leave Request	Mani applied for leave from 2026-08-06 to 2026-08-06.	\N	\N	/leave	\N	\N	f	f	2026-08-06 11:41:57.792915	\N	\N	\N
976a2018-47ed-41bd-a18d-e0c749df978c	1	2	leave_update	Leave Approved	Your leave from 2026-08-06 to 2026-08-06 was approved.	\N	\N	/leave	\N	\N	f	f	2026-08-06 11:42:25.373702	\N	\N	\N
f4ea889f-bb25-4e74-9953-22f3cff2fe1e	1	2	leave_update	New Leave Request	sudharshan applied for leave from 2026-08-06 to 2026-08-06.	\N	\N	/leave	\N	\N	f	f	2026-08-06 11:48:43.941069	\N	\N	\N
64424c58-0242-4640-a996-432b0fb8676b	1	3	leave_update	Leave Rejected	Your leave from 2026-08-06 to 2026-08-06 was rejected.	\N	\N	/leave	\N	\N	f	f	2026-08-06 12:05:21.037495	\N	\N	\N
cf842403-9f2a-40f1-af3c-febd6eeaf48a	1	3	leave_update	Leave Rejected	Your leave from 2026-08-06 to 2026-08-06 was rejected.	\N	\N	/leave	\N	\N	f	f	2026-08-06 12:05:21.044057	\N	\N	\N
595cca91-a4fb-463d-a134-308d8533aabc	1	3	leave_update	Leave Rejected	Your leave from 2026-08-06 to 2026-08-06 was rejected.	\N	\N	/leave	\N	\N	f	f	2026-08-06 12:05:23.237447	\N	\N	\N
df8cda99-c3af-437a-abbf-09f04d62fc61	1	2	leave_update	New Leave Request	sudharshan applied for leave from 2026-08-07 to 2026-08-08.	\N	\N	/leave	\N	\N	f	f	2026-08-06 12:19:49.933449	\N	\N	\N
95798c9c-19b5-4e49-b40b-d280d3f7d721	1	1	leave_update	New Leave Request	Mani applied for leave from 2026-08-06 to 2026-08-06.	\N	\N	/leave	\N	\N	f	f	2026-08-06 12:25:54.983421	\N	\N	\N
\.


--
-- Data for Name: organizations; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.organizations (name, slug, domain, timezone, currency, subscription_plan, subscription_status, billing_cycle_start, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
LightIDEA	lightidea	lightidea.com	Asia/Kolkata	USD	Enterprise	1	2026-05-01	1	1	0	2026-07-31 04:37:07.006699	2026-07-31 04:37:07.006699	\N
\.


--
-- Data for Name: permissions; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.permissions (key, name, display_name, description, resource_type, action, category, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
project.create	project.create	Create Projects	Create projects.	project	create	Projects	22	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project.edit	project.edit	Update Projects	Update projects.	project	edit	Projects	23	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project.delete	project.delete	Delete Projects	Delete projects.	project	delete	Projects	24	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project_type.view	project_type.view	View Project Types	View project types.	project_type	view	Project Types	25	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project_type.create	project_type.create	Create Project Types	Create project types.	project_type	create	Project Types	26	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project_type.edit	project_type.edit	Update Project Types	Update project types.	project_type	edit	Project Types	27	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project_type.delete	project_type.delete	Delete Project Types	Delete project types.	project_type	delete	Project Types	28	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
sprint.delete	sprint.delete	Delete Sprints	Delete sprints.	sprint	delete	Sprints	36	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
epic.create	epic.create	Create Epics	Create epics.	epic	create	Epics	38	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
epic.edit	epic.edit	Update Epics	Update epics.	epic	edit	Epics	39	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
epic.delete	epic.delete	Delete Epics	Delete epics.	epic	delete	Epics	40	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
task_status.view	task_status.view	View Task Status	View task status.	task_status	view	Task Status	41	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
task_status.create	task_status.create	Create Task Status	Create task status.	task_status	create	Task Status	42	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
task_status.edit	task_status.edit	Update Task Status	Update task status.	task_status	edit	Task Status	43	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
help_category.view	help_category.view	View Help Categories	View help categories.	help_category	view	Help Categories	49	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
help_category.create	help_category.create	Create Help Categories	Create help categories.	help_category	create	Help Categories	50	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
help_category.edit	help_category.edit	Update Help Categories	Update help categories.	help_category	edit	Help Categories	51	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
help_category.delete	help_category.delete	Delete Help Categories	Delete help categories.	help_category	delete	Help Categories	52	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
team.view	team.view	View Teams	View teams.	team	view	Teams	53	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
employee.view	employee.view	View Employees	View employees.	employee	view	Employees	1	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
employee.create	employee.create	Create Employees	Create employees.	employee	create	Employees	2	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
employee.edit	employee.edit	Update Employees	Update employees.	employee	edit	Employees	3	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
employee.delete	employee.delete	Delete Employees	Delete employees.	employee	delete	Employees	4	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
role.view	role.view	View Roles	View roles.	role	view	Roles	5	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
role.create	role.create	Create Roles	Create roles.	role	create	Roles	6	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
role.edit	role.edit	Update Roles	Update roles.	role	edit	Roles	7	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
role.delete	role.delete	Delete Roles	Delete roles.	role	delete	Roles	8	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
department.view	department.view	View Departments	View departments.	department	view	Departments	9	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
department.create	department.create	Create Departments	Create departments.	department	create	Departments	10	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
department.edit	department.edit	Update Departments	Update departments.	department	edit	Departments	11	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
department.delete	department.delete	Delete Departments	Delete departments.	department	delete	Departments	12	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
department_category.view	department_category.view	View Dept Types	View dept types.	department_category	view	Dept Types	13	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
department_category.create	department_category.create	Create Dept Types	Create dept types.	department_category	create	Dept Types	14	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
department_category.edit	department_category.edit	Update Dept Types	Update dept types.	department_category	edit	Dept Types	15	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
department_category.delete	department_category.delete	Delete Dept Types	Delete dept types.	department_category	delete	Dept Types	16	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
client.view	client.view	View Clients	View clients.	client	view	Clients	17	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
client.create	client.create	Create Clients	Create clients.	client	create	Clients	18	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
client.edit	client.edit	Update Clients	Update clients.	client	edit	Clients	19	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
client.delete	client.delete	Delete Clients	Delete clients.	client	delete	Clients	20	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project.view	project.view	View Projects	View projects.	project	view	Projects	21	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
milestone.view	milestone.view	View Milestones	View milestones.	milestone	view	Milestones	29	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
milestone.create	milestone.create	Create Milestones	Create milestones.	milestone	create	Milestones	30	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
milestone.edit	milestone.edit	Update Milestones	Update milestones.	milestone	edit	Milestones	31	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
milestone.delete	milestone.delete	Delete Milestones	Delete milestones.	milestone	delete	Milestones	32	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
sprint.view	sprint.view	View Sprints	View sprints.	sprint	view	Sprints	33	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
sprint.create	sprint.create	Create Sprints	Create sprints.	sprint	create	Sprints	34	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
sprint.edit	sprint.edit	Update Sprints	Update sprints.	sprint	edit	Sprints	35	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
epic.view	epic.view	View Epics	View epics.	epic	view	Epics	37	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
task_status.delete	task_status.delete	Delete Task Status	Delete task status.	task_status	delete	Task Status	44	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
help_article.view	help_article.view	View Help Articles	View help articles.	help_article	view	Help Articles	45	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
help_article.create	help_article.create	Create Help Articles	Create help articles.	help_article	create	Help Articles	46	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
help_article.edit	help_article.edit	Update Help Articles	Update help articles.	help_article	edit	Help Articles	47	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
help_article.delete	help_article.delete	Delete Help Articles	Delete help articles.	help_article	delete	Help Articles	48	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
team.create	team.create	Create Teams	Create teams.	team	create	Teams	54	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
team.edit	team.edit	Update Teams	Update teams.	team	edit	Teams	55	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
team.delete	team.delete	Delete Teams	Delete teams.	team	delete	Teams	56	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
holiday.view	holiday.view	View Holidays	View holidays.	holiday	view	Holidays	57	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
holiday.create	holiday.create	Create Holidays	Create holidays.	holiday	create	Holidays	58	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
holiday.edit	holiday.edit	Update Holidays	Update holidays.	holiday	edit	Holidays	59	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
holiday.delete	holiday.delete	Delete Holidays	Delete holidays.	holiday	delete	Holidays	60	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project_user.view	project_user.view	View Project Users	View project users.	project_user	view	Project Users	61	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project_user.create	project_user.create	Create Project Users	Create project users.	project_user	create	Project Users	62	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project_user.edit	project_user.edit	Update Project Users	Update project users.	project_user	edit	Project Users	63	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
project_user.delete	project_user.delete	Delete Project Users	Delete project users.	project_user	delete	Project Users	64	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
organization.view	organization.view	View Organization	View organization.	organization	view	Organization	65	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
organization.edit	organization.edit	Update Organization	Update organization.	organization	edit	Organization	66	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
settings.view	settings.view	View Settings	View settings.	settings	view	Settings	67	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
settings.edit	settings.edit	Update Settings	Update settings.	settings	edit	Settings	68	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
permission.view	permission.view	View Permissions	View permissions.	permission	view	Permissions	69	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
permission.manage	permission.manage	Manage Permissions	Manage permissions.	permission	manage	Permissions	70	1	0	2026-07-31 04:34:47.890808	2026-07-31 04:34:47.890808	\N
\.


--
-- Data for Name: project_invites; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.project_invites (id, organization_id, project_id, email, role_id, reporting_to, invitation_code, invite_date, expire_date, status, invited_by, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: project_milestones; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.project_milestones (id, project_id, phase_id, name, description, due_date, completed_date, is_completed, is_critical, color, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: project_phases; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.project_phases (id, project_id, name, description, "order", start_date, end_date, status, color, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: project_settings; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.project_settings (organization_id, project_id, milestone, epic, sprint, timesheet, task, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	1	1	0	0	1	0	1	1	0	2026-08-06 07:31:33.98107	2026-08-06 07:31:33.98107	\N
1	2	1	0	0	1	0	2	1	0	2026-08-10 04:54:38.342437	2026-08-10 04:54:38.342437	\N
\.


--
-- Data for Name: project_templates; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.project_templates (id, name, description, default_status, phases, epics, milestones, task_templates, default_settings, is_active, created_by_id, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: project_types; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.project_types (organization_id, name, slug, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	Alpha	alpha	1	1	1	1	0	2026-08-06 07:29:15.232221	2026-08-06 07:29:15.232221	\N
1	Beta	beta	1	1	2	1	0	2026-08-10 04:52:26.029337	2026-08-10 04:52:26.029337	\N
\.


--
-- Data for Name: project_users; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.project_users (organization_id, project_id, user_id, role_id, reporting_to, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	1	2	2	\N	2	1	0	2026-08-06 07:31:46.439815	2026-08-06 07:31:46.439817	\N
1	1	3	3	2	3	1	0	2026-08-06 07:40:37.916989	2026-08-06 07:40:37.916991	\N
1	2	4	2	1	5	1	0	2026-08-10 04:54:52.55832	2026-08-10 04:54:52.558321	\N
1	2	5	3	4	6	1	0	2026-08-10 04:55:25.352553	2026-08-10 04:55:25.352554	\N
\.


--
-- Data for Name: projects; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.projects (organization_id, name, code, short_name, country_code, slug, client_id, project_manager_id, project_type_id, description, billing_type, budget_hours, budget_cost, start_date, end_date, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	Alpha	PROALB00001	\N	ALB	alpha	1	2	1	\N	\N	\N	\N	\N	\N	1	1	1	1	0	2026-08-06 07:31:33.953862	2026-08-06 07:31:33.953862	\N
1	Beta	PROAND00001	\N	AND	beta	2	4	2	\N	\N	\N	\N	\N	\N	1	1	2	1	0	2026-08-10 04:54:38.309594	2026-08-10 04:54:38.309594	\N
\.


--
-- Data for Name: revoked_tokens; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.revoked_tokens (id, jti, user_id, revoked_at, expires_at, reason) FROM stdin;
\.


--
-- Data for Name: role_page_access; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.role_page_access (organization_id, role_id, page_key, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	1	ai	\N	\N	1	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	approvals	\N	\N	2	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	automation	\N	\N	3	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	capacity	\N	\N	4	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	clients	\N	\N	5	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	department_categories	\N	\N	6	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	departments	\N	\N	7	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	email_logs	\N	\N	8	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	employees	\N	\N	9	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	epics	\N	\N	10	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	executive_dashboards	\N	\N	11	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	extras	\N	\N	12	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	help	\N	\N	13	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	help_articles	\N	\N	14	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	help_categories	\N	\N	15	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	holidays	\N	\N	16	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	home	\N	\N	17	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	manager_dashboards	\N	\N	18	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	masters	\N	\N	19	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	milestones	\N	\N	20	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	my_expense	\N	\N	21	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	org_settings	\N	\N	22	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	project	\N	\N	23	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	project_types	\N	\N	24	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	project_users	\N	\N	25	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	projects	\N	\N	26	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	reports	\N	\N	27	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	roles	\N	\N	28	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	settings	\N	\N	29	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	sprints	\N	\N	30	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	support	\N	\N	31	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	task_statuses	\N	\N	32	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	tasks	\N	\N	33	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	teams	\N	\N	34	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	templates	\N	\N	35	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	timesheet_approvals	\N	\N	36	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	timesheet_entries	\N	\N	37	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	1	timesheets	\N	\N	38	1	0	2026-07-31 04:43:03.376528	2026-07-31 04:43:03.376528	\N
1	2	home	\N	\N	39	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	manager_dashboards	\N	\N	40	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	projects	\N	\N	41	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	project	\N	\N	42	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	tasks	\N	\N	43	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	activity_logs	\N	\N	44	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	timesheets	\N	\N	45	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	reports	\N	\N	46	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	help	\N	\N	47	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	support	\N	\N	48	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	home	\N	\N	49	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	tasks	\N	\N	50	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	timesheets	\N	\N	51	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	extras	\N	\N	52	1	0	2026-08-05 08:07:27.054194	2026-08-05 08:07:27.054194	\N
\.


--
-- Data for Name: role_permissions; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.role_permissions (organization_id, role_id, permission_id, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	2	1	\N	\N	1	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	21	\N	\N	2	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	29	\N	\N	3	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	30	\N	\N	4	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	31	\N	\N	5	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	32	\N	\N	6	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	33	\N	\N	7	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	34	\N	\N	8	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	35	\N	\N	9	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	36	\N	\N	10	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	37	\N	\N	11	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	38	\N	\N	12	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	39	\N	\N	13	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	40	\N	\N	14	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	41	\N	\N	15	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	2	61	\N	\N	16	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	1	\N	\N	17	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	21	\N	\N	18	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	29	\N	\N	19	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	33	\N	\N	20	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	37	\N	\N	21	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
1	3	41	\N	\N	22	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N
\.


--
-- Data for Name: roles; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.roles (organization_id, name, slug, accessible_pages, is_admin_role, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at, user_id) FROM stdin;
1	Employee	employee	["home", "tasks", "timesheets"]	0	\N	\N	3	1	0	2026-07-31 04:43:03.538626	2026-07-31 04:43:03.538626	\N	\N
1	Admin	system-admin	["ai", "approvals", "automation", "capacity", "clients", "department_categories", "departments", "email_logs", "employees", "epics", "executive_dashboards", "extras", "help", "help_articles", "help_categories", "holidays", "home", "manager_dashboards", "masters", "milestones", "my_expense", "org_settings", "project", "project_types", "project_users", "projects", "reports", "roles", "settings", "sprints", "support", "task_statuses", "tasks", "teams", "templates", "timesheet_approvals", "timesheet_entries", "timesheets"]	1	\N	\N	1	1	0	2026-07-31 04:37:07.010327	2026-08-10 04:46:19.878811	\N	\N
1	Project Admin	project-manager	["home", "manager_dashboards", "projects", "project", "tasks", "activity_logs", "timesheets", "reports", "help", "support"]	0	\N	\N	2	1	0	2026-07-31 04:43:03.538626	2026-08-10 04:46:19.878811	\N	\N
\.


--
-- Data for Name: saved_filters; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.saved_filters (id, name, description, entity_type, filter_config, sort_config, view_type, is_shared, share_token, user_id, workspace_id, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: saved_views; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.saved_views (id, name, description, view_type, is_default, is_shared, owner_id, columns_json, filters_json, sorts_json, grouping_json, color_by, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: scheduled_reports; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.scheduled_reports (id, name, report_type, report_config, export_format, schedule_type, schedule_day, schedule_time, recipients, is_active, last_run_at, next_run_at, created_by_id, workspace_id, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: settings; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.settings (organization_id, key, slug, value, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: sprints; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.sprints (organization_id, project_id, name, slug, milestone_id, goal, start_date, end_date, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: support_requests; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.support_requests (id, user_id, subject, message, priority, related_module, image_url, is_draft, recipient_ids, status, created_at, updated_at, resolved_at) FROM stdin;
\.


--
-- Data for Name: task_assignees; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_assignees (id, task_id, user_id, role, assigned_by_id, assigned_at, is_primary) FROM stdin;
\.


--
-- Data for Name: task_assignment_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_assignment_logs (id, organization_id, task_id, from_user_id, to_user_id, action, remarks, created_at) FROM stdin;
\.


--
-- Data for Name: task_attachments; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_attachments (id, task_id, uploaded_by, file_name, file_path, file_type, file_size, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: task_audit_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_audit_logs (id, task_id, user_id, action, field_name, old_value, new_value, extra_data, created_at) FROM stdin;
\.


--
-- Data for Name: task_comments; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_comments (id, task_id, user_id, comment, parent_id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: task_dependencies; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_dependencies (id, predecessor_id, successor_id, dependency_type, lag_days, is_blocking, created_at) FROM stdin;
\.


--
-- Data for Name: task_reminders; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_reminders (id, task_id, user_id, reminder_date, message, is_sent, sent_at, created_at) FROM stdin;
\.


--
-- Data for Name: task_status_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_status_logs (id, task_id, from_status_id, to_status_id, changed_by, changed_at, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: task_statuses; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_statuses (organization_id, name, slug, sequence, color, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	Backlog	backlog	1	#64748B	\N	\N	1	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	To Do	to-do	2	#6B7280	\N	\N	2	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	In Progress	in-progress	3	#3B82F6	\N	\N	3	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	In Review	in-review	4	#F59E0B	\N	\N	4	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	Ready for QA	ready-for-qa	5	#8B5CF6	\N	\N	5	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	Blocked	blocked	6	#EF4444	\N	\N	6	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	On Hold	on-hold	7	#94A3B8	\N	\N	7	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	Completed	completed	8	#22C55E	\N	\N	8	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	Cancelled	cancelled	9	#71717A	\N	\N	9	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
1	Done	done	10	#16A34A	\N	\N	10	1	0	2026-07-31 04:43:03.432524	2026-07-31 04:43:03.432524	\N
\.


--
-- Data for Name: task_templates; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_templates (id, name, description, task_name_template, task_description, default_priority, default_status, estimated_hours, default_tags, custom_fields, subtasks, checklist, project_id, team_id, is_global, is_active, created_by_id, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: task_time_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.task_time_logs (id, task_id, user_id, start_time, end_time, duration, description, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: tasks; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.tasks (project_id, milestone_id, sprint_id, epic_id, parent_task_id, status_id, name, description, assigned_to, assignment_status, created_by, reporting_to, estimated_hours, priority, start_date, due_date, allow_delegate, completed_at, id, status, is_deleted, created_at, updated_at, deleted_at, allow_deligate) FROM stdin;
\.


--
-- Data for Name: team_members; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.team_members (id, team_id, user_id, role, allocation_percentage, start_date, end_date, is_active, created_at) FROM stdin;
\.


--
-- Data for Name: teams; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.teams (id, organization_id, name, description, parent_team_id, department_id, lead_id, capacity_hours_week, color, icon, settings, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: time_entries; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.time_entries (id, timesheet_id, project_id, task_id, task_name, milestone_id, sprint_id, epic_id, day, hours, notes, expenditure_type, line_key, line_order) FROM stdin;
\.


--
-- Data for Name: time_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.time_logs (id, organization_id, user_id, task_id, project_id, date, hours, started_at, ended_at, notes, is_billable, created_at) FROM stdin;
\.


--
-- Data for Name: timesheet_approvals; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.timesheet_approvals (id, timesheet_id, approver_user_id, actor_user_id, decision, comment, created_at, acted_at) FROM stdin;
\.


--
-- Data for Name: timesheet_entries; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.timesheet_entries (status, organization_id, user_id, project_id, task_id, date, hours_logged, description, billable, approved_by, approved_at, rejection_reason, id, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
\.


--
-- Data for Name: timesheet_row_approvals; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.timesheet_row_approvals (id, timesheet_id, line_key, approver_user_id, actor_user_id, decision, comment, created_at, acted_at) FROM stdin;
\.


--
-- Data for Name: timesheets; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.timesheets (id, organization_id, user_id, week_starting, status, total_hours, achievement, decision_comment, created_at, updated_at, submitted_at, approved_at, denied_at, returned_at, last_resubmitted_at, approval_owner_project_id, approval_owner_user_id) FROM stdin;
\.


--
-- Data for Name: user_invites; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.user_invites (id, email, token, role, team_id, workspace_id, status, expires_at, invited_by_id, accepted_at, created_at) FROM stdin;
\.


--
-- Data for Name: user_page_access; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.user_page_access (id, user_id, page_key, is_granted, granted_by, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: user_role_assignments; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.user_role_assignments (organization_id, user_id, role_id, is_primary, created_by, updated_by, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	1	1	1	\N	\N	1	1	0	2026-07-31 04:43:03.336483	2026-07-31 04:43:03.336483	\N
1	2	2	1	1	1	2	1	0	2026-08-06 07:30:27.8081	2026-08-06 07:30:27.8081	\N
1	3	3	1	1	1	3	1	0	2026-08-06 07:31:09.722906	2026-08-06 07:31:09.722906	\N
1	4	2	1	1	1	4	1	0	2026-08-10 04:53:44.8011	2026-08-10 04:53:44.8011	\N
1	5	3	1	1	1	5	1	0	2026-08-10 04:54:19.499025	2026-08-10 04:54:19.499025	\N
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.users (organization_id, name, first_name, middle_name, last_name, slug, email, password, role_id, user_roles, department_id, designation, hourly_rate, cost, country_code, employment_type, last_login_at, is_admin, is_sso_user, force_password_reset, token, password_reset_token, password_reset_token_expires, created_by, updated_by, phone, avatar_url, bio, employee_id_display, city, pincode, tax_address, emergency_contact_name, emergency_contact_no, report_to, id, status, is_deleted, created_at, updated_at, deleted_at) FROM stdin;
1	Organization Admin	Organization	\N	Admin	organization-admin	admin@lightidea.com	$2b$12$nqXe0Z0jIBIwhLQW/HF57.s20mVUiEMidC4e67S609k6273MzuAnK	1	1	1	Organization Admin	\N	\N	\N	full_time	2026-08-10 04:46:44.333477	1	0	0	\N	\N	\N	\N	\N	\N	\N	\N	EMPGLOBAL00001	\N	\N	\N	\N	\N	\N	1	1	0	2026-07-31 04:37:07.225093	2026-07-31 04:37:07.225093	\N
1	Marafa G	Marafa	\N	G	marafa-g	marafa@lightidea.org	$2b$12$7E62JuxT3hzwjUz6xm/Vt.LfXK.olHbPI8JeyKaQmGCzI.LjdI9Se	2	2	2	Manager	\N	\N	CAN	Full-Time	\N	0	0	0	\N	\N	\N	1	1	\N	\N	\N	EMPCAN00004	\N	\N	\N	\N	\N	1	4	1	0	2026-08-10 04:53:44.78043	2026-08-10 04:53:44.78043	\N
1	Ashish G	Ashish	\N	G	ashish-g	agusain@lightidea.org	$2b$12$jntgul/Gxlhs3hjoKvbFLufGkGxDXCy5OKewn72/zAwNDBHE3kXo6	3	3	2	developer	\N	\N	DZA	Full-Time	\N	0	0	0	\N	\N	\N	1	1	\N	\N	\N	EMPDZA00005	\N	\N	\N	\N	\N	4	5	1	0	2026-08-10 04:54:19.476595	2026-08-10 04:54:19.476595	\N
1	sudharshan G	sudharshan	\N	G	sudharshan-g	sgunasekaran@lightidea.org	$2b$12$vX1UwXE.RfJnJllEIguS7uKfah.wFgAy/dFxf6y7pjEUpjYqG3tlq	3	3	2	dev	\N	\N	ALB	Full-Time	2026-08-06 12:05:42.933333	0	0	0	\N	\N	\N	1	1	\N	\N	\N	EMPALB00003	\N	\N	\N	\N	\N	2	3	1	0	2026-08-06 07:31:09.705795	2026-08-06 07:31:09.705795	\N
1	Mani G	Mani	\N	G	mani-g	mgopal@lightidea.org	$2b$12$vnyxyEawuA5w1c7wxNtQY.ZY9zEzr9hR6yTzr3QbZDHoKT6Z2y8wK	2	2	2	dev	\N	\N	DZA	Full-Time	2026-08-06 12:20:29.435137	0	0	0	\N	\N	\N	1	1	\N	\N	\N	EMPDZA00002	\N	\N	\N	\N	\N	1	2	1	0	2026-08-06 07:30:27.772306	2026-08-06 07:30:27.772306	\N
\.


--
-- Data for Name: view_shares; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.view_shares (id, view_id, user_id, permission, created_at) FROM stdin;
\.


--
-- Data for Name: webhook_logs; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.webhook_logs (id, webhook_id, event_type, payload, status_code, response_body, response_time_ms, attempt_number, is_success, error_message, created_at) FROM stdin;
\.


--
-- Data for Name: webhooks; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.webhooks (id, name, url, secret, events, workspace_id, project_id, headers, retry_count, timeout_seconds, is_active, last_triggered_at, failure_count, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: workspace_members; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.workspace_members (id, workspace_id, user_id, role, permissions, is_active, joined_at) FROM stdin;
\.


--
-- Data for Name: workspaces; Type: TABLE DATA; Schema: public; Owner: lightidea_1
--

COPY public.workspaces (id, organization_id, name, slug, description, owner_id, logo_url, settings, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Name: activity_logs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.activity_logs_id_seq', 52, true);


--
-- Name: clients_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.clients_id_seq', 2, true);


--
-- Name: countries_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.countries_id_seq', 49, true);


--
-- Name: department_categories_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.department_categories_id_seq', 1, false);


--
-- Name: department_managers_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.department_managers_id_seq', 1, false);


--
-- Name: departments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.departments_id_seq', 2, true);


--
-- Name: help_article_attachments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.help_article_attachments_id_seq', 1, false);


--
-- Name: help_articles_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.help_articles_id_seq', 1, false);


--
-- Name: help_categories_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.help_categories_id_seq', 1, false);


--
-- Name: holidays_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.holidays_id_seq', 1, false);


--
-- Name: invoices_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.invoices_id_seq', 1, false);


--
-- Name: milestones_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.milestones_id_seq', 1, false);


--
-- Name: organizations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.organizations_id_seq', 1, true);


--
-- Name: permissions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.permissions_id_seq', 70, true);


--
-- Name: project_invites_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.project_invites_id_seq', 1, false);


--
-- Name: project_settings_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.project_settings_id_seq', 2, true);


--
-- Name: project_types_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.project_types_id_seq', 2, true);


--
-- Name: project_users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.project_users_id_seq', 6, true);


--
-- Name: projects_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.projects_id_seq', 2, true);


--
-- Name: revoked_tokens_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.revoked_tokens_id_seq', 1, false);


--
-- Name: role_page_access_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.role_page_access_id_seq', 52, true);


--
-- Name: role_permissions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.role_permissions_id_seq', 22, true);


--
-- Name: roles_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.roles_id_seq', 3, true);


--
-- Name: settings_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.settings_id_seq', 1, false);


--
-- Name: sprints_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.sprints_id_seq', 1, false);


--
-- Name: task_assignment_logs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.task_assignment_logs_id_seq', 1, false);


--
-- Name: task_attachments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.task_attachments_id_seq', 1, false);


--
-- Name: task_comments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.task_comments_id_seq', 1, false);


--
-- Name: task_status_logs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.task_status_logs_id_seq', 1, false);


--
-- Name: task_statuses_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.task_statuses_id_seq', 10, true);


--
-- Name: task_time_logs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.task_time_logs_id_seq', 1, false);


--
-- Name: tasks_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.tasks_id_seq', 1, false);


--
-- Name: timesheet_entries_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.timesheet_entries_id_seq', 1, false);


--
-- Name: user_role_assignments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.user_role_assignments_id_seq', 5, true);


--
-- Name: users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: lightidea_1
--

SELECT pg_catalog.setval('public.users_id_seq', 5, true);


--
-- Name: active_timers active_timers_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.active_timers
    ADD CONSTRAINT active_timers_pkey PRIMARY KEY (id);


--
-- Name: active_timers active_timers_user_id_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.active_timers
    ADD CONSTRAINT active_timers_user_id_key UNIQUE (user_id);


--
-- Name: activity_logs activity_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.activity_logs
    ADD CONSTRAINT activity_logs_pkey PRIMARY KEY (id);


--
-- Name: approval_rules approval_rules_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.approval_rules
    ADD CONSTRAINT approval_rules_pkey PRIMARY KEY (id);


--
-- Name: attendance_records attendance_records_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_records
    ADD CONSTRAINT attendance_records_pkey PRIMARY KEY (id);


--
-- Name: attendance_regularization_requests attendance_regularization_requests_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_regularization_requests
    ADD CONSTRAINT attendance_regularization_requests_pkey PRIMARY KEY (id);


--
-- Name: attendance_shifts attendance_shifts_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_shifts
    ADD CONSTRAINT attendance_shifts_pkey PRIMARY KEY (id);


--
-- Name: automation_logs automation_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.automation_logs
    ADD CONSTRAINT automation_logs_pkey PRIMARY KEY (id);


--
-- Name: automation_rules automation_rules_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.automation_rules
    ADD CONSTRAINT automation_rules_pkey PRIMARY KEY (id);


--
-- Name: calendar_events calendar_events_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.calendar_events
    ADD CONSTRAINT calendar_events_pkey PRIMARY KEY (id);


--
-- Name: capacities capacities_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.capacities
    ADD CONSTRAINT capacities_pkey PRIMARY KEY (id);


--
-- Name: chat_history chat_history_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.chat_history
    ADD CONSTRAINT chat_history_pkey PRIMARY KEY (id);


--
-- Name: clients clients_client_id_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT clients_client_id_key UNIQUE (client_id);


--
-- Name: clients clients_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT clients_pkey PRIMARY KEY (id);


--
-- Name: comment_reactions comment_reactions_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.comment_reactions
    ADD CONSTRAINT comment_reactions_pkey PRIMARY KEY (id);


--
-- Name: cost_centers cost_centers_code_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.cost_centers
    ADD CONSTRAINT cost_centers_code_key UNIQUE (code);


--
-- Name: cost_centers cost_centers_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.cost_centers
    ADD CONSTRAINT cost_centers_pkey PRIMARY KEY (id);


--
-- Name: countries countries_id_code_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_id_code_key UNIQUE (id_code);


--
-- Name: countries countries_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_pkey PRIMARY KEY (id);


--
-- Name: custom_field_definitions custom_field_definitions_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.custom_field_definitions
    ADD CONSTRAINT custom_field_definitions_pkey PRIMARY KEY (id);


--
-- Name: custom_field_values custom_field_values_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.custom_field_values
    ADD CONSTRAINT custom_field_values_pkey PRIMARY KEY (id);


--
-- Name: department_categories department_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_categories
    ADD CONSTRAINT department_categories_pkey PRIMARY KEY (id);


--
-- Name: department_managers department_managers_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_managers
    ADD CONSTRAINT department_managers_pkey PRIMARY KEY (id);


--
-- Name: departments departments_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_pkey PRIMARY KEY (id);


--
-- Name: dropdown_configs dropdown_configs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.dropdown_configs
    ADD CONSTRAINT dropdown_configs_pkey PRIMARY KEY (id);


--
-- Name: email_logs email_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.email_logs
    ADD CONSTRAINT email_logs_pkey PRIMARY KEY (id);


--
-- Name: email_preferences email_preferences_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.email_preferences
    ADD CONSTRAINT email_preferences_pkey PRIMARY KEY (id);


--
-- Name: email_preferences email_preferences_user_id_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.email_preferences
    ADD CONSTRAINT email_preferences_user_id_key UNIQUE (user_id);


--
-- Name: employee_shift_assignments employee_shift_assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.employee_shift_assignments
    ADD CONSTRAINT employee_shift_assignments_pkey PRIMARY KEY (id);


--
-- Name: epics epics_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.epics
    ADD CONSTRAINT epics_pkey PRIMARY KEY (id);


--
-- Name: expense_approvals expense_approvals_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_approvals
    ADD CONSTRAINT expense_approvals_pkey PRIMARY KEY (id);


--
-- Name: expense_audit_logs expense_audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_audit_logs
    ADD CONSTRAINT expense_audit_logs_pkey PRIMARY KEY (id);


--
-- Name: expense_categories expense_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_categories
    ADD CONSTRAINT expense_categories_pkey PRIMARY KEY (id);


--
-- Name: expense_items expense_items_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_items
    ADD CONSTRAINT expense_items_pkey PRIMARY KEY (id);


--
-- Name: expenses expenses_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expenses
    ADD CONSTRAINT expenses_pkey PRIMARY KEY (id);


--
-- Name: file_storage file_storage_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.file_storage
    ADD CONSTRAINT file_storage_pkey PRIMARY KEY (id);


--
-- Name: help_article_attachments help_article_attachments_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_article_attachments
    ADD CONSTRAINT help_article_attachments_pkey PRIMARY KEY (id);


--
-- Name: help_articles help_articles_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_articles
    ADD CONSTRAINT help_articles_pkey PRIMARY KEY (id);


--
-- Name: help_categories help_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_categories
    ADD CONSTRAINT help_categories_pkey PRIMARY KEY (id);


--
-- Name: holidays holidays_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.holidays
    ADD CONSTRAINT holidays_pkey PRIMARY KEY (id);


--
-- Name: integrations integrations_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.integrations
    ADD CONSTRAINT integrations_pkey PRIMARY KEY (id);


--
-- Name: invoices invoices_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.invoices
    ADD CONSTRAINT invoices_pkey PRIMARY KEY (id);


--
-- Name: leave_approvals leave_approvals_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_approvals
    ADD CONSTRAINT leave_approvals_pkey PRIMARY KEY (id);


--
-- Name: leave_balances leave_balances_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_balances
    ADD CONSTRAINT leave_balances_pkey PRIMARY KEY (id);


--
-- Name: leave_policies leave_policies_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_policies
    ADD CONSTRAINT leave_policies_pkey PRIMARY KEY (id);


--
-- Name: leave_requests leave_requests_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_requests
    ADD CONSTRAINT leave_requests_pkey PRIMARY KEY (id);


--
-- Name: leave_types leave_types_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_types
    ADD CONSTRAINT leave_types_pkey PRIMARY KEY (id);


--
-- Name: mfa_settings mfa_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.mfa_settings
    ADD CONSTRAINT mfa_settings_pkey PRIMARY KEY (id);


--
-- Name: mfa_settings mfa_settings_user_id_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.mfa_settings
    ADD CONSTRAINT mfa_settings_user_id_key UNIQUE (user_id);


--
-- Name: milestones milestones_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.milestones
    ADD CONSTRAINT milestones_pkey PRIMARY KEY (id);


--
-- Name: notification_preferences notification_preferences_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.notification_preferences
    ADD CONSTRAINT notification_preferences_pkey PRIMARY KEY (id);


--
-- Name: notification_preferences notification_preferences_user_id_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.notification_preferences
    ADD CONSTRAINT notification_preferences_user_id_key UNIQUE (user_id);


--
-- Name: notification_rules notification_rules_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.notification_rules
    ADD CONSTRAINT notification_rules_pkey PRIMARY KEY (id);


--
-- Name: notifications notifications_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_pkey PRIMARY KEY (id);


--
-- Name: organizations organizations_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_pkey PRIMARY KEY (id);


--
-- Name: permissions permissions_key_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT permissions_key_key UNIQUE (key);


--
-- Name: permissions permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT permissions_pkey PRIMARY KEY (id);


--
-- Name: project_invites project_invites_invitation_code_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_invites
    ADD CONSTRAINT project_invites_invitation_code_key UNIQUE (invitation_code);


--
-- Name: project_invites project_invites_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_invites
    ADD CONSTRAINT project_invites_pkey PRIMARY KEY (id);


--
-- Name: project_milestones project_milestones_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_milestones
    ADD CONSTRAINT project_milestones_pkey PRIMARY KEY (id);


--
-- Name: project_phases project_phases_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_phases
    ADD CONSTRAINT project_phases_pkey PRIMARY KEY (id);


--
-- Name: project_settings project_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_settings
    ADD CONSTRAINT project_settings_pkey PRIMARY KEY (id);


--
-- Name: project_settings project_settings_project_id_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_settings
    ADD CONSTRAINT project_settings_project_id_key UNIQUE (project_id);


--
-- Name: project_templates project_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_templates
    ADD CONSTRAINT project_templates_pkey PRIMARY KEY (id);


--
-- Name: project_types project_types_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_types
    ADD CONSTRAINT project_types_pkey PRIMARY KEY (id);


--
-- Name: project_users project_users_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_users
    ADD CONSTRAINT project_users_pkey PRIMARY KEY (id);


--
-- Name: projects projects_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_pkey PRIMARY KEY (id);


--
-- Name: revoked_tokens revoked_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.revoked_tokens
    ADD CONSTRAINT revoked_tokens_pkey PRIMARY KEY (id);


--
-- Name: role_page_access role_page_access_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_page_access
    ADD CONSTRAINT role_page_access_pkey PRIMARY KEY (id);


--
-- Name: role_permissions role_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_pkey PRIMARY KEY (id);


--
-- Name: roles roles_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_pkey PRIMARY KEY (id);


--
-- Name: saved_filters saved_filters_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.saved_filters
    ADD CONSTRAINT saved_filters_pkey PRIMARY KEY (id);


--
-- Name: saved_views saved_views_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.saved_views
    ADD CONSTRAINT saved_views_pkey PRIMARY KEY (id);


--
-- Name: scheduled_reports scheduled_reports_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.scheduled_reports
    ADD CONSTRAINT scheduled_reports_pkey PRIMARY KEY (id);


--
-- Name: settings settings_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.settings
    ADD CONSTRAINT settings_pkey PRIMARY KEY (id);


--
-- Name: sprints sprints_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.sprints
    ADD CONSTRAINT sprints_pkey PRIMARY KEY (id);


--
-- Name: support_requests support_requests_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.support_requests
    ADD CONSTRAINT support_requests_pkey PRIMARY KEY (id);


--
-- Name: task_assignees task_assignees_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignees
    ADD CONSTRAINT task_assignees_pkey PRIMARY KEY (id);


--
-- Name: task_assignment_logs task_assignment_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignment_logs
    ADD CONSTRAINT task_assignment_logs_pkey PRIMARY KEY (id);


--
-- Name: task_attachments task_attachments_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_attachments
    ADD CONSTRAINT task_attachments_pkey PRIMARY KEY (id);


--
-- Name: task_audit_logs task_audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_audit_logs
    ADD CONSTRAINT task_audit_logs_pkey PRIMARY KEY (id);


--
-- Name: task_comments task_comments_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_comments
    ADD CONSTRAINT task_comments_pkey PRIMARY KEY (id);


--
-- Name: task_dependencies task_dependencies_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_dependencies
    ADD CONSTRAINT task_dependencies_pkey PRIMARY KEY (id);


--
-- Name: task_reminders task_reminders_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_reminders
    ADD CONSTRAINT task_reminders_pkey PRIMARY KEY (id);


--
-- Name: task_status_logs task_status_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_status_logs
    ADD CONSTRAINT task_status_logs_pkey PRIMARY KEY (id);


--
-- Name: task_statuses task_statuses_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_statuses
    ADD CONSTRAINT task_statuses_pkey PRIMARY KEY (id);


--
-- Name: task_templates task_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_templates
    ADD CONSTRAINT task_templates_pkey PRIMARY KEY (id);


--
-- Name: task_time_logs task_time_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_time_logs
    ADD CONSTRAINT task_time_logs_pkey PRIMARY KEY (id);


--
-- Name: tasks tasks_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_pkey PRIMARY KEY (id);


--
-- Name: team_members team_members_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_pkey PRIMARY KEY (id);


--
-- Name: teams teams_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_pkey PRIMARY KEY (id);


--
-- Name: time_entries time_entries_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_entries
    ADD CONSTRAINT time_entries_pkey PRIMARY KEY (id);


--
-- Name: time_logs time_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_logs
    ADD CONSTRAINT time_logs_pkey PRIMARY KEY (id);


--
-- Name: timesheet_approvals timesheet_approvals_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_approvals
    ADD CONSTRAINT timesheet_approvals_pkey PRIMARY KEY (id);


--
-- Name: timesheet_entries timesheet_entries_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_entries
    ADD CONSTRAINT timesheet_entries_pkey PRIMARY KEY (id);


--
-- Name: timesheet_row_approvals timesheet_row_approvals_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_row_approvals
    ADD CONSTRAINT timesheet_row_approvals_pkey PRIMARY KEY (id);


--
-- Name: timesheets timesheets_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheets
    ADD CONSTRAINT timesheets_pkey PRIMARY KEY (id);


--
-- Name: attendance_records uq_attendance_record_user_date; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_records
    ADD CONSTRAINT uq_attendance_record_user_date UNIQUE (user_id, date);


--
-- Name: clients uq_clients_client_id; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT uq_clients_client_id UNIQUE (client_id);


--
-- Name: user_page_access uq_user_page_access; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_page_access
    ADD CONSTRAINT uq_user_page_access UNIQUE (user_id, page_key);


--
-- Name: user_invites user_invites_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_invites
    ADD CONSTRAINT user_invites_pkey PRIMARY KEY (id);


--
-- Name: user_invites user_invites_token_key; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_invites
    ADD CONSTRAINT user_invites_token_key UNIQUE (token);


--
-- Name: user_page_access user_page_access_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_page_access
    ADD CONSTRAINT user_page_access_pkey PRIMARY KEY (id);


--
-- Name: user_role_assignments user_role_assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_role_assignments
    ADD CONSTRAINT user_role_assignments_pkey PRIMARY KEY (id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: view_shares view_shares_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.view_shares
    ADD CONSTRAINT view_shares_pkey PRIMARY KEY (id);


--
-- Name: webhook_logs webhook_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.webhook_logs
    ADD CONSTRAINT webhook_logs_pkey PRIMARY KEY (id);


--
-- Name: webhooks webhooks_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.webhooks
    ADD CONSTRAINT webhooks_pkey PRIMARY KEY (id);


--
-- Name: workspace_members workspace_members_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.workspace_members
    ADD CONSTRAINT workspace_members_pkey PRIMARY KEY (id);


--
-- Name: workspaces workspaces_pkey; Type: CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_pkey PRIMARY KEY (id);


--
-- Name: idx_help_articles_fts; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX idx_help_articles_fts ON public.help_articles USING gin (to_tsvector('english'::regconfig, (((COALESCE(title, ''::character varying))::text || ' '::text) || COALESCE(content, ''::text))));


--
-- Name: idx_user_page_access_user; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX idx_user_page_access_user ON public.user_page_access USING btree (user_id);


--
-- Name: ix_active_timers_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_active_timers_organization_id ON public.active_timers USING btree (organization_id);


--
-- Name: ix_activity_logs_module; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_activity_logs_module ON public.activity_logs USING btree (module);


--
-- Name: ix_activity_logs_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_activity_logs_organization_id ON public.activity_logs USING btree (organization_id);


--
-- Name: ix_activity_logs_user_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_activity_logs_user_id ON public.activity_logs USING btree (user_id);


--
-- Name: ix_approval_rules_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_approval_rules_organization_id ON public.approval_rules USING btree (organization_id);


--
-- Name: ix_attendance_records_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_attendance_records_organization_id ON public.attendance_records USING btree (organization_id);


--
-- Name: ix_attendance_regularization_requests_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_attendance_regularization_requests_organization_id ON public.attendance_regularization_requests USING btree (organization_id);


--
-- Name: ix_attendance_shifts_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_attendance_shifts_organization_id ON public.attendance_shifts USING btree (organization_id);


--
-- Name: ix_capacities_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_capacities_organization_id ON public.capacities USING btree (organization_id);


--
-- Name: ix_chat_history_user_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_chat_history_user_id ON public.chat_history USING btree (user_id);


--
-- Name: ix_clients_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_clients_slug ON public.clients USING btree (slug);


--
-- Name: ix_cost_centers_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_cost_centers_organization_id ON public.cost_centers USING btree (organization_id);


--
-- Name: ix_custom_field_definitions_project_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_custom_field_definitions_project_id ON public.custom_field_definitions USING btree (project_id);


--
-- Name: ix_custom_field_values_task_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_custom_field_values_task_id ON public.custom_field_values USING btree (task_id);


--
-- Name: ix_department_categories_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_department_categories_slug ON public.department_categories USING btree (slug);


--
-- Name: ix_departments_dept_code; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_departments_dept_code ON public.departments USING btree (dept_code);


--
-- Name: ix_departments_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_departments_slug ON public.departments USING btree (slug);


--
-- Name: ix_dropdown_configs_category; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_dropdown_configs_category ON public.dropdown_configs USING btree (category);


--
-- Name: ix_dropdown_configs_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_dropdown_configs_organization_id ON public.dropdown_configs USING btree (organization_id);


--
-- Name: ix_employee_shift_assignments_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_employee_shift_assignments_organization_id ON public.employee_shift_assignments USING btree (organization_id);


--
-- Name: ix_expense_categories_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_expense_categories_organization_id ON public.expense_categories USING btree (organization_id);


--
-- Name: ix_expenses_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_expenses_organization_id ON public.expenses USING btree (organization_id);


--
-- Name: ix_help_articles_fts; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_help_articles_fts ON public.help_articles USING gin (to_tsvector('english'::regconfig, (((COALESCE(title, ''::character varying))::text || ' '::text) || COALESCE(content, ''::text))));


--
-- Name: ix_help_articles_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_help_articles_slug ON public.help_articles USING btree (slug);


--
-- Name: ix_help_categories_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_help_categories_slug ON public.help_categories USING btree (slug);


--
-- Name: ix_holidays_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_holidays_slug ON public.holidays USING btree (slug);


--
-- Name: ix_invoices_client_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_invoices_client_id ON public.invoices USING btree (client_id);


--
-- Name: ix_invoices_invoice_number; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_invoices_invoice_number ON public.invoices USING btree (invoice_number);


--
-- Name: ix_invoices_invoice_status; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_invoices_invoice_status ON public.invoices USING btree (invoice_status);


--
-- Name: ix_invoices_issue_date; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_invoices_issue_date ON public.invoices USING btree (issue_date);


--
-- Name: ix_invoices_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_invoices_organization_id ON public.invoices USING btree (organization_id);


--
-- Name: ix_invoices_project_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_invoices_project_id ON public.invoices USING btree (project_id);


--
-- Name: ix_leave_balances_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_leave_balances_organization_id ON public.leave_balances USING btree (organization_id);


--
-- Name: ix_leave_policies_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_leave_policies_organization_id ON public.leave_policies USING btree (organization_id);


--
-- Name: ix_leave_requests_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_leave_requests_organization_id ON public.leave_requests USING btree (organization_id);


--
-- Name: ix_leave_types_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_leave_types_organization_id ON public.leave_types USING btree (organization_id);


--
-- Name: ix_milestones_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_milestones_slug ON public.milestones USING btree (slug);


--
-- Name: ix_organizations_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_organizations_slug ON public.organizations USING btree (slug);


--
-- Name: ix_project_invites_email; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_project_invites_email ON public.project_invites USING btree (email);


--
-- Name: ix_project_invites_org_project_status; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_project_invites_org_project_status ON public.project_invites USING btree (organization_id, project_id, status);


--
-- Name: ix_project_invites_reporting_to; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_project_invites_reporting_to ON public.project_invites USING btree (reporting_to);


--
-- Name: ix_project_types_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_project_types_slug ON public.project_types USING btree (slug);


--
-- Name: ix_project_users_reporting_to; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_project_users_reporting_to ON public.project_users USING btree (reporting_to);


--
-- Name: ix_projects_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_projects_slug ON public.projects USING btree (slug);


--
-- Name: ix_revoked_tokens_expires_at; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_revoked_tokens_expires_at ON public.revoked_tokens USING btree (expires_at);


--
-- Name: ix_revoked_tokens_jti; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX ix_revoked_tokens_jti ON public.revoked_tokens USING btree (jti);


--
-- Name: ix_role_page_access_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_role_page_access_organization_id ON public.role_page_access USING btree (organization_id);


--
-- Name: ix_role_page_access_page_key; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_role_page_access_page_key ON public.role_page_access USING btree (page_key);


--
-- Name: ix_role_page_access_role_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_role_page_access_role_id ON public.role_page_access USING btree (role_id);


--
-- Name: ix_role_permissions_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_role_permissions_organization_id ON public.role_permissions USING btree (organization_id);


--
-- Name: ix_role_permissions_permission_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_role_permissions_permission_id ON public.role_permissions USING btree (permission_id);


--
-- Name: ix_role_permissions_role_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_role_permissions_role_id ON public.role_permissions USING btree (role_id);


--
-- Name: ix_roles_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_roles_slug ON public.roles USING btree (slug);


--
-- Name: ix_settings_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_settings_slug ON public.settings USING btree (slug);


--
-- Name: ix_sprints_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_sprints_slug ON public.sprints USING btree (slug);


--
-- Name: ix_task_statuses_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_task_statuses_slug ON public.task_statuses USING btree (slug);


--
-- Name: ix_tasks_assigned_to; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_tasks_assigned_to ON public.tasks USING btree (assigned_to);


--
-- Name: ix_tasks_due_date; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_tasks_due_date ON public.tasks USING btree (due_date);


--
-- Name: ix_tasks_project_id_is_deleted; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_tasks_project_id_is_deleted ON public.tasks USING btree (project_id, is_deleted);


--
-- Name: ix_tasks_status_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_tasks_status_id ON public.tasks USING btree (status_id);


--
-- Name: ix_teams_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_teams_organization_id ON public.teams USING btree (organization_id);


--
-- Name: ix_time_entries_line_key; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_time_entries_line_key ON public.time_entries USING btree (line_key);


--
-- Name: ix_time_entries_timesheet_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_time_entries_timesheet_id ON public.time_entries USING btree (timesheet_id);


--
-- Name: ix_time_logs_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_time_logs_organization_id ON public.time_logs USING btree (organization_id);


--
-- Name: ix_timesheet_approvals_timesheet; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_timesheet_approvals_timesheet ON public.timesheet_approvals USING btree (timesheet_id);


--
-- Name: ix_timesheet_approvals_timesheet_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_timesheet_approvals_timesheet_id ON public.timesheet_approvals USING btree (timesheet_id);


--
-- Name: ix_timesheet_row_approvals_line_key; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_timesheet_row_approvals_line_key ON public.timesheet_row_approvals USING btree (line_key);


--
-- Name: ix_timesheet_row_approvals_timesheet; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_timesheet_row_approvals_timesheet ON public.timesheet_row_approvals USING btree (timesheet_id);


--
-- Name: ix_timesheet_row_approvals_timesheet_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_timesheet_row_approvals_timesheet_id ON public.timesheet_row_approvals USING btree (timesheet_id);


--
-- Name: ix_timesheets_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_timesheets_organization_id ON public.timesheets USING btree (organization_id);


--
-- Name: ix_timesheets_status; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_timesheets_status ON public.timesheets USING btree (status);


--
-- Name: ix_timesheets_week_starting; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_timesheets_week_starting ON public.timesheets USING btree (week_starting);


--
-- Name: ix_user_role_assignments_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_user_role_assignments_organization_id ON public.user_role_assignments USING btree (organization_id);


--
-- Name: ix_user_role_assignments_primary; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_user_role_assignments_primary ON public.user_role_assignments USING btree (organization_id, user_id, is_primary);


--
-- Name: ix_user_role_assignments_role_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_user_role_assignments_role_id ON public.user_role_assignments USING btree (role_id);


--
-- Name: ix_user_role_assignments_user_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_user_role_assignments_user_id ON public.user_role_assignments USING btree (user_id);


--
-- Name: ix_users_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_users_slug ON public.users USING btree (slug);


--
-- Name: ix_workspaces_organization_id; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE INDEX ix_workspaces_organization_id ON public.workspaces USING btree (organization_id);


--
-- Name: ix_workspaces_slug; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX ix_workspaces_slug ON public.workspaces USING btree (slug);


--
-- Name: uq_clients_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_clients_org_slug_active ON public.clients USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_department_categories_org_name_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_department_categories_org_name_active ON public.department_categories USING btree (organization_id, lower(btrim((name)::text))) WHERE (is_deleted = 0);


--
-- Name: uq_department_categories_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_department_categories_org_slug_active ON public.department_categories USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_departments_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_departments_org_slug_active ON public.departments USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_help_articles_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_help_articles_slug_active ON public.help_articles USING btree (slug) WHERE (is_deleted = 0);


--
-- Name: uq_help_categories_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_help_categories_slug_active ON public.help_categories USING btree (slug) WHERE (is_deleted = 0);


--
-- Name: uq_milestones_project_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_milestones_project_slug_active ON public.milestones USING btree (project_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_organizations_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_organizations_slug_active ON public.organizations USING btree (slug) WHERE (is_deleted = 0);


--
-- Name: uq_project_types_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_project_types_org_slug_active ON public.project_types USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_projects_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_projects_org_slug_active ON public.projects USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_role_page_access_org_role_page_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_role_page_access_org_role_page_active ON public.role_page_access USING btree (organization_id, role_id, page_key) WHERE (is_deleted = 0);


--
-- Name: uq_role_permissions_org_role_permission_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_role_permissions_org_role_permission_active ON public.role_permissions USING btree (organization_id, role_id, permission_id) WHERE (is_deleted = 0);


--
-- Name: uq_roles_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_roles_org_slug_active ON public.roles USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_sprints_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_sprints_org_slug_active ON public.sprints USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_task_statuses_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_task_statuses_org_slug_active ON public.task_statuses USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: uq_user_role_assignments_org_user_role_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_user_role_assignments_org_user_role_active ON public.user_role_assignments USING btree (organization_id, user_id, role_id) WHERE (is_deleted = 0);


--
-- Name: uq_users_email_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_users_email_active ON public.users USING btree (email) WHERE (is_deleted = 0);


--
-- Name: uq_users_org_slug_active; Type: INDEX; Schema: public; Owner: lightidea_1
--

CREATE UNIQUE INDEX uq_users_org_slug_active ON public.users USING btree (organization_id, slug) WHERE (is_deleted = 0);


--
-- Name: active_timers active_timers_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.active_timers
    ADD CONSTRAINT active_timers_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: active_timers active_timers_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.active_timers
    ADD CONSTRAINT active_timers_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: active_timers active_timers_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.active_timers
    ADD CONSTRAINT active_timers_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: activity_logs activity_logs_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.activity_logs
    ADD CONSTRAINT activity_logs_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE CASCADE;


--
-- Name: activity_logs activity_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.activity_logs
    ADD CONSTRAINT activity_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: approval_rules approval_rules_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.approval_rules
    ADD CONSTRAINT approval_rules_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id);


--
-- Name: attendance_records attendance_records_shift_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_records
    ADD CONSTRAINT attendance_records_shift_id_fkey FOREIGN KEY (shift_id) REFERENCES public.attendance_shifts(id);


--
-- Name: attendance_records attendance_records_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_records
    ADD CONSTRAINT attendance_records_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: attendance_regularization_requests attendance_regularization_requests_attendance_record_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_regularization_requests
    ADD CONSTRAINT attendance_regularization_requests_attendance_record_id_fkey FOREIGN KEY (attendance_record_id) REFERENCES public.attendance_records(id);


--
-- Name: attendance_regularization_requests attendance_regularization_requests_decided_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_regularization_requests
    ADD CONSTRAINT attendance_regularization_requests_decided_by_fkey FOREIGN KEY (decided_by) REFERENCES public.users(id);


--
-- Name: attendance_regularization_requests attendance_regularization_requests_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.attendance_regularization_requests
    ADD CONSTRAINT attendance_regularization_requests_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: automation_logs automation_logs_rule_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.automation_logs
    ADD CONSTRAINT automation_logs_rule_id_fkey FOREIGN KEY (rule_id) REFERENCES public.automation_rules(id);


--
-- Name: automation_rules automation_rules_created_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.automation_rules
    ADD CONSTRAINT automation_rules_created_by_id_fkey FOREIGN KEY (created_by_id) REFERENCES public.users(id);


--
-- Name: calendar_events calendar_events_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.calendar_events
    ADD CONSTRAINT calendar_events_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: capacities capacities_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.capacities
    ADD CONSTRAINT capacities_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: clients clients_country_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT clients_country_id_fkey FOREIGN KEY (country_id) REFERENCES public.countries(id);


--
-- Name: clients clients_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT clients_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: clients clients_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT clients_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: clients clients_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.clients
    ADD CONSTRAINT clients_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: comment_reactions comment_reactions_comment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.comment_reactions
    ADD CONSTRAINT comment_reactions_comment_id_fkey FOREIGN KEY (comment_id) REFERENCES public.task_comments(id);


--
-- Name: comment_reactions comment_reactions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.comment_reactions
    ADD CONSTRAINT comment_reactions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: cost_centers cost_centers_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.cost_centers
    ADD CONSTRAINT cost_centers_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id);


--
-- Name: custom_field_definitions custom_field_definitions_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.custom_field_definitions
    ADD CONSTRAINT custom_field_definitions_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id) ON DELETE CASCADE;


--
-- Name: custom_field_values custom_field_values_field_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.custom_field_values
    ADD CONSTRAINT custom_field_values_field_id_fkey FOREIGN KEY (field_id) REFERENCES public.custom_field_definitions(id) ON DELETE CASCADE;


--
-- Name: custom_field_values custom_field_values_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.custom_field_values
    ADD CONSTRAINT custom_field_values_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id) ON DELETE CASCADE;


--
-- Name: department_categories department_categories_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_categories
    ADD CONSTRAINT department_categories_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: department_categories department_categories_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_categories
    ADD CONSTRAINT department_categories_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: department_categories department_categories_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_categories
    ADD CONSTRAINT department_categories_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: department_managers department_managers_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_managers
    ADD CONSTRAINT department_managers_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id);


--
-- Name: department_managers department_managers_manager_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_managers
    ADD CONSTRAINT department_managers_manager_id_fkey FOREIGN KEY (manager_id) REFERENCES public.users(id);


--
-- Name: department_managers department_managers_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.department_managers
    ADD CONSTRAINT department_managers_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: departments departments_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.department_categories(id);


--
-- Name: departments departments_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: departments departments_manager_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_manager_id_fkey FOREIGN KEY (manager_id) REFERENCES public.users(id);


--
-- Name: departments departments_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: departments departments_parent_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_parent_department_id_fkey FOREIGN KEY (parent_department_id) REFERENCES public.departments(id);


--
-- Name: departments departments_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: dropdown_configs dropdown_configs_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.dropdown_configs
    ADD CONSTRAINT dropdown_configs_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: email_logs email_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.email_logs
    ADD CONSTRAINT email_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: email_preferences email_preferences_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.email_preferences
    ADD CONSTRAINT email_preferences_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: employee_shift_assignments employee_shift_assignments_shift_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.employee_shift_assignments
    ADD CONSTRAINT employee_shift_assignments_shift_id_fkey FOREIGN KEY (shift_id) REFERENCES public.attendance_shifts(id);


--
-- Name: employee_shift_assignments employee_shift_assignments_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.employee_shift_assignments
    ADD CONSTRAINT employee_shift_assignments_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: epics epics_phase_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.epics
    ADD CONSTRAINT epics_phase_id_fkey FOREIGN KEY (phase_id) REFERENCES public.project_phases(id);


--
-- Name: epics epics_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.epics
    ADD CONSTRAINT epics_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: epics epics_sprint_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.epics
    ADD CONSTRAINT epics_sprint_id_fkey FOREIGN KEY (sprint_id) REFERENCES public.sprints(id);


--
-- Name: expense_approvals expense_approvals_approver_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_approvals
    ADD CONSTRAINT expense_approvals_approver_id_fkey FOREIGN KEY (approver_id) REFERENCES public.users(id);


--
-- Name: expense_approvals expense_approvals_expense_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_approvals
    ADD CONSTRAINT expense_approvals_expense_id_fkey FOREIGN KEY (expense_id) REFERENCES public.expenses(id) ON DELETE CASCADE;


--
-- Name: expense_audit_logs expense_audit_logs_expense_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_audit_logs
    ADD CONSTRAINT expense_audit_logs_expense_id_fkey FOREIGN KEY (expense_id) REFERENCES public.expenses(id) ON DELETE CASCADE;


--
-- Name: expense_audit_logs expense_audit_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_audit_logs
    ADD CONSTRAINT expense_audit_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: expense_categories expense_categories_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_categories
    ADD CONSTRAINT expense_categories_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: expense_items expense_items_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_items
    ADD CONSTRAINT expense_items_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.expense_categories(id);


--
-- Name: expense_items expense_items_expense_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expense_items
    ADD CONSTRAINT expense_items_expense_id_fkey FOREIGN KEY (expense_id) REFERENCES public.expenses(id) ON DELETE CASCADE;


--
-- Name: expenses expenses_cost_center_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expenses
    ADD CONSTRAINT expenses_cost_center_id_fkey FOREIGN KEY (cost_center_id) REFERENCES public.cost_centers(id);


--
-- Name: expenses expenses_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expenses
    ADD CONSTRAINT expenses_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: expenses expenses_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.expenses
    ADD CONSTRAINT expenses_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: file_storage file_storage_uploaded_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.file_storage
    ADD CONSTRAINT file_storage_uploaded_by_id_fkey FOREIGN KEY (uploaded_by_id) REFERENCES public.users(id);


--
-- Name: file_storage file_storage_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.file_storage
    ADD CONSTRAINT file_storage_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: help_article_attachments help_article_attachments_article_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_article_attachments
    ADD CONSTRAINT help_article_attachments_article_id_fkey FOREIGN KEY (article_id) REFERENCES public.help_articles(id);


--
-- Name: help_articles help_articles_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_articles
    ADD CONSTRAINT help_articles_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.help_categories(id);


--
-- Name: help_categories help_categories_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.help_categories
    ADD CONSTRAINT help_categories_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.help_categories(id);


--
-- Name: holidays holidays_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.holidays
    ADD CONSTRAINT holidays_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: integrations integrations_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.integrations
    ADD CONSTRAINT integrations_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: invoices invoices_client_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.invoices
    ADD CONSTRAINT invoices_client_id_fkey FOREIGN KEY (client_id) REFERENCES public.clients(id) ON DELETE SET NULL;


--
-- Name: invoices invoices_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.invoices
    ADD CONSTRAINT invoices_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id) ON DELETE SET NULL;


--
-- Name: leave_approvals leave_approvals_approver_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_approvals
    ADD CONSTRAINT leave_approvals_approver_id_fkey FOREIGN KEY (approver_id) REFERENCES public.users(id);


--
-- Name: leave_approvals leave_approvals_leave_request_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_approvals
    ADD CONSTRAINT leave_approvals_leave_request_id_fkey FOREIGN KEY (leave_request_id) REFERENCES public.leave_requests(id);


--
-- Name: leave_balances leave_balances_leave_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_balances
    ADD CONSTRAINT leave_balances_leave_type_id_fkey FOREIGN KEY (leave_type_id) REFERENCES public.leave_types(id);


--
-- Name: leave_balances leave_balances_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_balances
    ADD CONSTRAINT leave_balances_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: leave_policies leave_policies_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_policies
    ADD CONSTRAINT leave_policies_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id);


--
-- Name: leave_policies leave_policies_leave_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_policies
    ADD CONSTRAINT leave_policies_leave_type_id_fkey FOREIGN KEY (leave_type_id) REFERENCES public.leave_types(id);


--
-- Name: leave_requests leave_requests_leave_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_requests
    ADD CONSTRAINT leave_requests_leave_type_id_fkey FOREIGN KEY (leave_type_id) REFERENCES public.leave_types(id);


--
-- Name: leave_requests leave_requests_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.leave_requests
    ADD CONSTRAINT leave_requests_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: mfa_settings mfa_settings_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.mfa_settings
    ADD CONSTRAINT mfa_settings_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: milestones milestones_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.milestones
    ADD CONSTRAINT milestones_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: notification_preferences notification_preferences_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.notification_preferences
    ADD CONSTRAINT notification_preferences_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: notification_rules notification_rules_escalate_to_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.notification_rules
    ADD CONSTRAINT notification_rules_escalate_to_id_fkey FOREIGN KEY (escalate_to_id) REFERENCES public.users(id);


--
-- Name: notifications notifications_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: notifications notifications_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: project_invites project_invites_invited_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_invites
    ADD CONSTRAINT project_invites_invited_by_fkey FOREIGN KEY (invited_by) REFERENCES public.users(id);


--
-- Name: project_invites project_invites_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_invites
    ADD CONSTRAINT project_invites_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: project_invites project_invites_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_invites
    ADD CONSTRAINT project_invites_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: project_invites project_invites_reporting_to_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_invites
    ADD CONSTRAINT project_invites_reporting_to_fkey FOREIGN KEY (reporting_to) REFERENCES public.users(id);


--
-- Name: project_invites project_invites_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_invites
    ADD CONSTRAINT project_invites_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: project_milestones project_milestones_phase_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_milestones
    ADD CONSTRAINT project_milestones_phase_id_fkey FOREIGN KEY (phase_id) REFERENCES public.project_phases(id);


--
-- Name: project_phases project_phases_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_phases
    ADD CONSTRAINT project_phases_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: project_settings project_settings_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_settings
    ADD CONSTRAINT project_settings_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: project_settings project_settings_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_settings
    ADD CONSTRAINT project_settings_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: project_templates project_templates_created_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_templates
    ADD CONSTRAINT project_templates_created_by_id_fkey FOREIGN KEY (created_by_id) REFERENCES public.users(id);


--
-- Name: project_types project_types_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_types
    ADD CONSTRAINT project_types_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: project_types project_types_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_types
    ADD CONSTRAINT project_types_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: project_types project_types_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_types
    ADD CONSTRAINT project_types_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: project_users project_users_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_users
    ADD CONSTRAINT project_users_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: project_users project_users_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_users
    ADD CONSTRAINT project_users_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: project_users project_users_reporting_to_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_users
    ADD CONSTRAINT project_users_reporting_to_fkey FOREIGN KEY (reporting_to) REFERENCES public.users(id);


--
-- Name: project_users project_users_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_users
    ADD CONSTRAINT project_users_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: project_users project_users_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.project_users
    ADD CONSTRAINT project_users_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: projects projects_client_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_client_id_fkey FOREIGN KEY (client_id) REFERENCES public.clients(id);


--
-- Name: projects projects_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: projects projects_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: projects projects_project_manager_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_project_manager_id_fkey FOREIGN KEY (project_manager_id) REFERENCES public.users(id);


--
-- Name: projects projects_project_type_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_project_type_id_fkey FOREIGN KEY (project_type_id) REFERENCES public.project_types(id);


--
-- Name: projects projects_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: role_page_access role_page_access_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_page_access
    ADD CONSTRAINT role_page_access_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: role_page_access role_page_access_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_page_access
    ADD CONSTRAINT role_page_access_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: role_page_access role_page_access_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_page_access
    ADD CONSTRAINT role_page_access_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: role_page_access role_page_access_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_page_access
    ADD CONSTRAINT role_page_access_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: role_permissions role_permissions_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: role_permissions role_permissions_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: role_permissions role_permissions_permission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES public.permissions(id);


--
-- Name: role_permissions role_permissions_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: role_permissions role_permissions_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: roles roles_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: roles roles_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: roles roles_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: saved_filters saved_filters_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.saved_filters
    ADD CONSTRAINT saved_filters_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: saved_filters saved_filters_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.saved_filters
    ADD CONSTRAINT saved_filters_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: saved_views saved_views_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.saved_views
    ADD CONSTRAINT saved_views_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(id);


--
-- Name: scheduled_reports scheduled_reports_created_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.scheduled_reports
    ADD CONSTRAINT scheduled_reports_created_by_id_fkey FOREIGN KEY (created_by_id) REFERENCES public.users(id);


--
-- Name: scheduled_reports scheduled_reports_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.scheduled_reports
    ADD CONSTRAINT scheduled_reports_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: settings settings_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.settings
    ADD CONSTRAINT settings_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: sprints sprints_milestone_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.sprints
    ADD CONSTRAINT sprints_milestone_id_fkey FOREIGN KEY (milestone_id) REFERENCES public.milestones(id);


--
-- Name: sprints sprints_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.sprints
    ADD CONSTRAINT sprints_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: sprints sprints_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.sprints
    ADD CONSTRAINT sprints_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: support_requests support_requests_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.support_requests
    ADD CONSTRAINT support_requests_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: task_assignees task_assignees_assigned_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignees
    ADD CONSTRAINT task_assignees_assigned_by_id_fkey FOREIGN KEY (assigned_by_id) REFERENCES public.users(id);


--
-- Name: task_assignees task_assignees_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignees
    ADD CONSTRAINT task_assignees_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: task_assignees task_assignees_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignees
    ADD CONSTRAINT task_assignees_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: task_assignment_logs task_assignment_logs_from_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignment_logs
    ADD CONSTRAINT task_assignment_logs_from_user_id_fkey FOREIGN KEY (from_user_id) REFERENCES public.users(id);


--
-- Name: task_assignment_logs task_assignment_logs_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignment_logs
    ADD CONSTRAINT task_assignment_logs_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: task_assignment_logs task_assignment_logs_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignment_logs
    ADD CONSTRAINT task_assignment_logs_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: task_assignment_logs task_assignment_logs_to_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_assignment_logs
    ADD CONSTRAINT task_assignment_logs_to_user_id_fkey FOREIGN KEY (to_user_id) REFERENCES public.users(id);


--
-- Name: task_attachments task_attachments_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_attachments
    ADD CONSTRAINT task_attachments_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: task_attachments task_attachments_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_attachments
    ADD CONSTRAINT task_attachments_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.users(id);


--
-- Name: task_audit_logs task_audit_logs_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_audit_logs
    ADD CONSTRAINT task_audit_logs_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: task_audit_logs task_audit_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_audit_logs
    ADD CONSTRAINT task_audit_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: task_comments task_comments_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_comments
    ADD CONSTRAINT task_comments_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.task_comments(id);


--
-- Name: task_comments task_comments_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_comments
    ADD CONSTRAINT task_comments_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: task_comments task_comments_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_comments
    ADD CONSTRAINT task_comments_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: task_dependencies task_dependencies_predecessor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_dependencies
    ADD CONSTRAINT task_dependencies_predecessor_id_fkey FOREIGN KEY (predecessor_id) REFERENCES public.tasks(id);


--
-- Name: task_dependencies task_dependencies_successor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_dependencies
    ADD CONSTRAINT task_dependencies_successor_id_fkey FOREIGN KEY (successor_id) REFERENCES public.tasks(id);


--
-- Name: task_reminders task_reminders_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_reminders
    ADD CONSTRAINT task_reminders_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: task_reminders task_reminders_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_reminders
    ADD CONSTRAINT task_reminders_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: task_status_logs task_status_logs_changed_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_status_logs
    ADD CONSTRAINT task_status_logs_changed_by_fkey FOREIGN KEY (changed_by) REFERENCES public.users(id);


--
-- Name: task_status_logs task_status_logs_from_status_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_status_logs
    ADD CONSTRAINT task_status_logs_from_status_id_fkey FOREIGN KEY (from_status_id) REFERENCES public.task_statuses(id);


--
-- Name: task_status_logs task_status_logs_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_status_logs
    ADD CONSTRAINT task_status_logs_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: task_status_logs task_status_logs_to_status_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_status_logs
    ADD CONSTRAINT task_status_logs_to_status_id_fkey FOREIGN KEY (to_status_id) REFERENCES public.task_statuses(id);


--
-- Name: task_statuses task_statuses_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_statuses
    ADD CONSTRAINT task_statuses_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: task_statuses task_statuses_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_statuses
    ADD CONSTRAINT task_statuses_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: task_statuses task_statuses_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_statuses
    ADD CONSTRAINT task_statuses_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: task_templates task_templates_created_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_templates
    ADD CONSTRAINT task_templates_created_by_id_fkey FOREIGN KEY (created_by_id) REFERENCES public.users(id);


--
-- Name: task_time_logs task_time_logs_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_time_logs
    ADD CONSTRAINT task_time_logs_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: task_time_logs task_time_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.task_time_logs
    ADD CONSTRAINT task_time_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: tasks tasks_assigned_to_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_assigned_to_fkey FOREIGN KEY (assigned_to) REFERENCES public.users(id);


--
-- Name: tasks tasks_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: tasks tasks_milestone_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_milestone_id_fkey FOREIGN KEY (milestone_id) REFERENCES public.milestones(id);


--
-- Name: tasks tasks_parent_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_parent_task_id_fkey FOREIGN KEY (parent_task_id) REFERENCES public.tasks(id);


--
-- Name: tasks tasks_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: tasks tasks_reporting_to_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_reporting_to_fkey FOREIGN KEY (reporting_to) REFERENCES public.users(id);


--
-- Name: tasks tasks_sprint_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_sprint_id_fkey FOREIGN KEY (sprint_id) REFERENCES public.sprints(id);


--
-- Name: tasks tasks_status_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.tasks
    ADD CONSTRAINT tasks_status_id_fkey FOREIGN KEY (status_id) REFERENCES public.task_statuses(id);


--
-- Name: team_members team_members_team_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id);


--
-- Name: team_members team_members_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: teams teams_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id);


--
-- Name: teams teams_lead_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_lead_id_fkey FOREIGN KEY (lead_id) REFERENCES public.users(id);


--
-- Name: teams teams_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: teams teams_parent_team_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_parent_team_id_fkey FOREIGN KEY (parent_team_id) REFERENCES public.teams(id);


--
-- Name: time_entries time_entries_milestone_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_entries
    ADD CONSTRAINT time_entries_milestone_id_fkey FOREIGN KEY (milestone_id) REFERENCES public.milestones(id);


--
-- Name: time_entries time_entries_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_entries
    ADD CONSTRAINT time_entries_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: time_entries time_entries_sprint_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_entries
    ADD CONSTRAINT time_entries_sprint_id_fkey FOREIGN KEY (sprint_id) REFERENCES public.sprints(id);


--
-- Name: time_entries time_entries_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_entries
    ADD CONSTRAINT time_entries_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: time_entries time_entries_timesheet_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_entries
    ADD CONSTRAINT time_entries_timesheet_id_fkey FOREIGN KEY (timesheet_id) REFERENCES public.timesheets(id);


--
-- Name: time_logs time_logs_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_logs
    ADD CONSTRAINT time_logs_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: time_logs time_logs_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_logs
    ADD CONSTRAINT time_logs_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: time_logs time_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.time_logs
    ADD CONSTRAINT time_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: timesheet_approvals timesheet_approvals_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_approvals
    ADD CONSTRAINT timesheet_approvals_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id);


--
-- Name: timesheet_approvals timesheet_approvals_approver_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_approvals
    ADD CONSTRAINT timesheet_approvals_approver_user_id_fkey FOREIGN KEY (approver_user_id) REFERENCES public.users(id);


--
-- Name: timesheet_approvals timesheet_approvals_timesheet_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_approvals
    ADD CONSTRAINT timesheet_approvals_timesheet_id_fkey FOREIGN KEY (timesheet_id) REFERENCES public.timesheets(id);


--
-- Name: timesheet_entries timesheet_entries_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_entries
    ADD CONSTRAINT timesheet_entries_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: timesheet_entries timesheet_entries_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_entries
    ADD CONSTRAINT timesheet_entries_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: timesheet_entries timesheet_entries_task_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_entries
    ADD CONSTRAINT timesheet_entries_task_id_fkey FOREIGN KEY (task_id) REFERENCES public.tasks(id);


--
-- Name: timesheet_entries timesheet_entries_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_entries
    ADD CONSTRAINT timesheet_entries_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: timesheet_row_approvals timesheet_row_approvals_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_row_approvals
    ADD CONSTRAINT timesheet_row_approvals_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(id);


--
-- Name: timesheet_row_approvals timesheet_row_approvals_approver_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_row_approvals
    ADD CONSTRAINT timesheet_row_approvals_approver_user_id_fkey FOREIGN KEY (approver_user_id) REFERENCES public.users(id);


--
-- Name: timesheet_row_approvals timesheet_row_approvals_timesheet_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheet_row_approvals
    ADD CONSTRAINT timesheet_row_approvals_timesheet_id_fkey FOREIGN KEY (timesheet_id) REFERENCES public.timesheets(id);


--
-- Name: timesheets timesheets_approval_owner_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheets
    ADD CONSTRAINT timesheets_approval_owner_project_id_fkey FOREIGN KEY (approval_owner_project_id) REFERENCES public.projects(id);


--
-- Name: timesheets timesheets_approval_owner_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheets
    ADD CONSTRAINT timesheets_approval_owner_user_id_fkey FOREIGN KEY (approval_owner_user_id) REFERENCES public.users(id);


--
-- Name: timesheets timesheets_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.timesheets
    ADD CONSTRAINT timesheets_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: user_invites user_invites_invited_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_invites
    ADD CONSTRAINT user_invites_invited_by_id_fkey FOREIGN KEY (invited_by_id) REFERENCES public.users(id);


--
-- Name: user_invites user_invites_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_invites
    ADD CONSTRAINT user_invites_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: user_role_assignments user_role_assignments_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_role_assignments
    ADD CONSTRAINT user_role_assignments_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: user_role_assignments user_role_assignments_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_role_assignments
    ADD CONSTRAINT user_role_assignments_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: user_role_assignments user_role_assignments_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_role_assignments
    ADD CONSTRAINT user_role_assignments_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: user_role_assignments user_role_assignments_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_role_assignments
    ADD CONSTRAINT user_role_assignments_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: user_role_assignments user_role_assignments_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.user_role_assignments
    ADD CONSTRAINT user_role_assignments_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: users users_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: users users_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id);


--
-- Name: users users_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id);


--
-- Name: users users_report_to_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_report_to_fkey FOREIGN KEY (report_to) REFERENCES public.users(id);


--
-- Name: users users_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: users users_updated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_updated_by_fkey FOREIGN KEY (updated_by) REFERENCES public.users(id);


--
-- Name: users users_user_roles_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_user_roles_fkey FOREIGN KEY (user_roles) REFERENCES public.roles(id);


--
-- Name: view_shares view_shares_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.view_shares
    ADD CONSTRAINT view_shares_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: view_shares view_shares_view_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.view_shares
    ADD CONSTRAINT view_shares_view_id_fkey FOREIGN KEY (view_id) REFERENCES public.saved_views(id) ON DELETE CASCADE;


--
-- Name: webhook_logs webhook_logs_webhook_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.webhook_logs
    ADD CONSTRAINT webhook_logs_webhook_id_fkey FOREIGN KEY (webhook_id) REFERENCES public.webhooks(id);


--
-- Name: webhooks webhooks_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.webhooks
    ADD CONSTRAINT webhooks_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- Name: workspace_members workspace_members_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.workspace_members
    ADD CONSTRAINT workspace_members_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: workspace_members workspace_members_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: lightidea_1
--

ALTER TABLE ONLY public.workspace_members
    ADD CONSTRAINT workspace_members_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(id);


--
-- PostgreSQL database dump complete
--

\unrestrict XqRos1v0ys5kaBFximoUeCymWW9OTVp9hV707U2xUMt5w51L7NJvIHbhEL5cC27

