--
-- PostgreSQL database dump
--

\restrict JqR7iHQyCg4RHCgPQYowxZtuVRnQceeLiZxzMX2tBejRbhxvdceJ3xusICpxOna

-- Dumped from database version 17.7 (Debian 17.7-3.pgdg12+1)
-- Dumped by pg_dump version 17.7 (Debian 17.7-3.pgdg12+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: uuid-ossp; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA public;


--
-- Name: EXTENSION "uuid-ossp"; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION "uuid-ossp" IS 'generate universally unique identifiers (UUIDs)';


--
-- Name: vector; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;


--
-- Name: EXTENSION vector; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION vector IS 'vector data type and ivfflat and hnsw access methods';


--
-- Name: find_similar_agents(jsonb, jsonb, character varying); Type: FUNCTION; Schema: public; Owner: admin
--

CREATE FUNCTION public.find_similar_agents(p_tools jsonb, p_capabilities jsonb, p_trust_level character varying) RETURNS TABLE(agent_id character varying, name character varying, tools_match boolean, sub_agents_match boolean, match_score integer)
    LANGUAGE plpgsql
    AS $$
BEGIN
    RETURN QUERY
    SELECT 
        da.agent_id,
        da.name,
        -- Check if tools match (same set, order doesn't matter)
        (SELECT COUNT(*) FROM agent_tools WHERE agent_id = da.agent_id) = 
        (SELECT COUNT(*) FROM jsonb_array_elements_text(p_tools)) AS tools_match,
        -- Sub-agents match would need more complex logic
        true AS sub_agents_match,  -- Simplified for now
        -- Calculate match score
        CASE 
            WHEN da.capabilities @> p_capabilities AND da.trust_level = p_trust_level THEN 100
            WHEN da.capabilities @> p_capabilities THEN 80
            ELSE 50
        END AS match_score
    FROM dynamic_agents da
    WHERE da.status = 'active'
    AND da.capabilities @> p_capabilities  -- Contains all required capabilities
    AND da.trust_level = p_trust_level
    ORDER BY match_score DESC
    LIMIT 10;
END;
$$;


ALTER FUNCTION public.find_similar_agents(p_tools jsonb, p_capabilities jsonb, p_trust_level character varying) OWNER TO admin;

--
-- Name: get_activities_for_period(character varying, timestamp with time zone, timestamp with time zone); Type: FUNCTION; Schema: public; Owner: admin
--

CREATE FUNCTION public.get_activities_for_period(p_user_id character varying, p_start_time timestamp with time zone, p_end_time timestamp with time zone) RETURNS TABLE(activity_id character varying, source character varying, activity_type character varying, activity_timestamp timestamp with time zone, data jsonb)
    LANGUAGE plpgsql
    AS $$
BEGIN
    RETURN QUERY
    SELECT
        a.activity_id,
        a.source,
        a.activity_type,
        a.timestamp,
        a.data
    FROM activity_stream a
    WHERE a.user_id = p_user_id
      AND a.timestamp >= p_start_time
      AND a.timestamp < p_end_time
    ORDER BY a.timestamp DESC;
END;
$$;


ALTER FUNCTION public.get_activities_for_period(p_user_id character varying, p_start_time timestamp with time zone, p_end_time timestamp with time zone) OWNER TO admin;

--
-- Name: mark_migration_applied(character varying, character varying); Type: FUNCTION; Schema: public; Owner: admin
--

CREATE FUNCTION public.mark_migration_applied(p_migration_name character varying, p_checksum character varying DEFAULT NULL::character varying) RETURNS void
    LANGUAGE plpgsql
    AS $$
BEGIN
    INSERT INTO schema_migrations (migration_name, checksum)
    VALUES (p_migration_name, p_checksum)
    ON CONFLICT (migration_name) DO NOTHING;
END;
$$;


ALTER FUNCTION public.mark_migration_applied(p_migration_name character varying, p_checksum character varying) OWNER TO admin;

--
-- Name: migration_applied(character varying); Type: FUNCTION; Schema: public; Owner: admin
--

CREATE FUNCTION public.migration_applied(p_migration_name character varying) RETURNS boolean
    LANGUAGE plpgsql
    AS $$
BEGIN
    RETURN EXISTS (
        SELECT 1 FROM schema_migrations 
        WHERE migration_name = p_migration_name
    );
END;
$$;


ALTER FUNCTION public.migration_applied(p_migration_name character varying) OWNER TO admin;

--
-- Name: search_similar_vectors(public.vector, character varying, integer, jsonb); Type: FUNCTION; Schema: public; Owner: admin
--

CREATE FUNCTION public.search_similar_vectors(query_embedding public.vector, collection_name character varying DEFAULT 'intellibooks_knowledge'::character varying, match_count integer DEFAULT 5, filter_metadata jsonb DEFAULT NULL::jsonb) RETURNS TABLE(chunk_id character varying, document_id character varying, content text, metadata jsonb, similarity double precision)
    LANGUAGE plpgsql
    AS $$
BEGIN
    RETURN QUERY
    SELECT
        de.chunk_id,
        de.document_id,
        de.content,
        de.metadata,
        1 - (de.embedding <=> query_embedding) as similarity
    FROM document_embeddings de
    WHERE
        (filter_metadata IS NULL OR de.metadata @> filter_metadata)
    ORDER BY de.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;


ALTER FUNCTION public.search_similar_vectors(query_embedding public.vector, collection_name character varying, match_count integer, filter_metadata jsonb) OWNER TO admin;

--
-- Name: update_entity_stats(character varying, integer, integer); Type: FUNCTION; Schema: public; Owner: admin
--

CREATE FUNCTION public.update_entity_stats(p_entity_id character varying, p_increment_mentions integer DEFAULT 0, p_increment_activities integer DEFAULT 0) RETURNS void
    LANGUAGE plpgsql
    AS $$
BEGIN
    UPDATE entities
    SET
        stats = jsonb_set(
            jsonb_set(
                jsonb_set(
                    stats,
                    '{mention_count}',
                    to_jsonb((COALESCE((stats->>'mention_count')::integer, 0) + p_increment_mentions))
                ),
                '{activity_count}',
                to_jsonb((COALESCE((stats->>'activity_count')::integer, 0) + p_increment_activities))
            ),
            '{last_activity}',
            to_jsonb(NOW())
        ),
        updated_at = NOW()
    WHERE entity_id = p_entity_id;
END;
$$;


ALTER FUNCTION public.update_entity_stats(p_entity_id character varying, p_increment_mentions integer, p_increment_activities integer) OWNER TO admin;

--
-- Name: update_updated_at_column(); Type: FUNCTION; Schema: public; Owner: admin
--

CREATE FUNCTION public.update_updated_at_column() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;


ALTER FUNCTION public.update_updated_at_column() OWNER TO admin;

--
-- Name: upsert_embedding(character varying, character varying, character varying, text, public.vector, jsonb); Type: FUNCTION; Schema: public; Owner: admin
--

CREATE FUNCTION public.upsert_embedding(p_chunk_id character varying, p_document_id character varying, p_session_id character varying, p_content text, p_embedding public.vector, p_metadata jsonb DEFAULT '{}'::jsonb) RETURNS uuid
    LANGUAGE plpgsql
    AS $$
DECLARE
    result_id UUID;
BEGIN
    INSERT INTO document_embeddings (chunk_id, document_id, session_id, content, embedding, metadata)
    VALUES (p_chunk_id, p_document_id, p_session_id, p_content, p_embedding, p_metadata)
    ON CONFLICT (chunk_id) DO UPDATE SET
        document_id = EXCLUDED.document_id,
        session_id = EXCLUDED.session_id,
        content = EXCLUDED.content,
        embedding = EXCLUDED.embedding,
        metadata = EXCLUDED.metadata,
        updated_at = NOW()
    RETURNING id INTO result_id;

    RETURN result_id;
END;
$$;


ALTER FUNCTION public.upsert_embedding(p_chunk_id character varying, p_document_id character varying, p_session_id character varying, p_content text, p_embedding public.vector, p_metadata jsonb) OWNER TO admin;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: insights; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.insights (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    user_id character varying(255) NOT NULL,
    insight_id character varying(500) NOT NULL,
    insight_type character varying(50) NOT NULL,
    category character varying(50),
    severity character varying(20),
    title character varying(500) NOT NULL,
    description text NOT NULL,
    recommendation text,
    evidence jsonb DEFAULT '{"metrics": {}, "entities": [], "activities": []}'::jsonb,
    status character varying(50) DEFAULT 'new'::character varying,
    user_action jsonb DEFAULT '{}'::jsonb,
    generated_at timestamp with time zone DEFAULT now(),
    expires_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.insights OWNER TO admin;

--
-- Name: active_insights; Type: VIEW; Schema: public; Owner: admin
--

CREATE VIEW public.active_insights AS
 SELECT id,
    user_id,
    insight_id,
    insight_type,
    category,
    severity,
    title,
    description,
    recommendation,
    evidence,
    status,
    user_action,
    generated_at,
    expires_at,
    created_at,
    updated_at,
    ( SELECT count(DISTINCT elem.value) AS count
           FROM jsonb_array_elements_text((i.evidence -> 'activities'::text)) elem(value)) AS evidence_count
   FROM public.insights i
  WHERE (((status)::text = ANY ((ARRAY['new'::character varying, 'viewed'::character varying])::text[])) AND ((expires_at IS NULL) OR (expires_at > now())))
  ORDER BY
        CASE severity
            WHEN 'critical'::text THEN 1
            WHEN 'high'::text THEN 2
            WHEN 'medium'::text THEN 3
            WHEN 'low'::text THEN 4
            ELSE NULL::integer
        END, generated_at DESC;


ALTER VIEW public.active_insights OWNER TO admin;

--
-- Name: activity_attachments; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.activity_attachments (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    activity_id uuid NOT NULL,
    document_id uuid,
    filename character varying(500) NOT NULL,
    file_type character varying(50),
    file_size_bytes bigint,
    mime_type character varying(100),
    storage_path text,
    download_url text,
    is_downloaded boolean DEFAULT false,
    metadata jsonb DEFAULT '{}'::jsonb,
    created_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.activity_attachments OWNER TO admin;

--
-- Name: activity_stream; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.activity_stream (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    user_id character varying(255) NOT NULL,
    activity_id character varying(500) NOT NULL,
    source character varying(50) NOT NULL,
    activity_type character varying(50) NOT NULL,
    category character varying(50),
    data jsonb DEFAULT '{}'::jsonb NOT NULL,
    entities jsonb DEFAULT '{"people": [], "topics": [], "mentions": [], "projects": [], "documents": []}'::jsonb,
    "timestamp" timestamp with time zone NOT NULL,
    priority character varying(20),
    sentiment character varying(20),
    is_read boolean DEFAULT false,
    is_archived boolean DEFAULT false,
    is_starred boolean DEFAULT false,
    searchable_content text,
    created_at timestamp with time zone DEFAULT now(),
    indexed_at timestamp with time zone
);


ALTER TABLE public.activity_stream OWNER TO admin;

--
-- Name: activity_summary_by_source; Type: VIEW; Schema: public; Owner: admin
--

CREATE VIEW public.activity_summary_by_source AS
 SELECT user_id,
    source,
    activity_type,
    date("timestamp") AS activity_date,
    count(*) AS activity_count,
    count(
        CASE
            WHEN ((priority)::text = 'urgent'::text) THEN 1
            ELSE NULL::integer
        END) AS urgent_count,
    count(
        CASE
            WHEN ((priority)::text = 'high'::text) THEN 1
            ELSE NULL::integer
        END) AS high_priority_count,
    count(
        CASE
            WHEN (is_read = false) THEN 1
            ELSE NULL::integer
        END) AS unread_count
   FROM public.activity_stream
  GROUP BY user_id, source, activity_type, (date("timestamp"));


ALTER VIEW public.activity_summary_by_source OWNER TO admin;

--
-- Name: agent_connections; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.agent_connections (
    agent_id character varying(255) NOT NULL,
    user_id character varying(255) NOT NULL,
    mcp_server_name character varying(255) NOT NULL,
    nango_provider_key character varying(255) NOT NULL,
    nango_connection_id character varying(255) NOT NULL,
    is_active boolean DEFAULT true,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.agent_connections OWNER TO admin;

--
-- Name: agent_credential_requirements; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.agent_credential_requirements (
    agent_id character varying(255) NOT NULL,
    requirement_type character varying(100) NOT NULL,
    requirement_name character varying(255) NOT NULL,
    requirement_label character varying(255),
    requirement_description text,
    is_required boolean DEFAULT true,
    is_sensitive boolean DEFAULT true,
    input_type character varying(50) DEFAULT 'text'::character varying,
    validation_regex character varying(255)
);


ALTER TABLE public.agent_credential_requirements OWNER TO admin;

--
-- Name: agent_credentials; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.agent_credentials (
    agent_id character varying(255) NOT NULL,
    user_id character varying(255) NOT NULL,
    credential_type character varying(100) NOT NULL,
    credential_name character varying(255) NOT NULL,
    credential_value_encrypted text NOT NULL,
    encryption_key_id character varying(255),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.agent_credentials OWNER TO admin;

--
-- Name: agent_skills; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.agent_skills (
    agent_id character varying(255) NOT NULL,
    skill_name character varying(255) NOT NULL,
    skill_description text,
    confidence_score double precision DEFAULT 0.8,
    input_types jsonb DEFAULT '[]'::jsonb,
    output_types jsonb DEFAULT '[]'::jsonb,
    CONSTRAINT agent_skills_confidence_score_check CHECK (((confidence_score >= (0.0)::double precision) AND (confidence_score <= (1.0)::double precision)))
);


ALTER TABLE public.agent_skills OWNER TO admin;

--
-- Name: agent_subagents; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.agent_subagents (
    agent_id character varying(255) NOT NULL,
    subagent_index integer NOT NULL,
    subagent_config jsonb NOT NULL
);


ALTER TABLE public.agent_subagents OWNER TO admin;

--
-- Name: agent_tool_usage; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.agent_tool_usage (
    agent_id character varying(255) NOT NULL,
    tool_id character varying(255) NOT NULL,
    tool_name character varying(255) NOT NULL,
    is_forked boolean DEFAULT false,
    user_fork_id character varying(255),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.agent_tool_usage OWNER TO admin;

--
-- Name: agent_tools; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.agent_tools (
    agent_id character varying(255) NOT NULL,
    tool_name character varying(255) NOT NULL,
    tool_type character varying(50) NOT NULL,
    tool_server character varying(255),
    tool_description text,
    requires_credentials boolean DEFAULT false
);


ALTER TABLE public.agent_tools OWNER TO admin;

--
-- Name: agent_workflows; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.agent_workflows (
    workflow_id character varying(255) NOT NULL,
    user_id character varying(255) NOT NULL,
    state character varying(50) NOT NULL,
    original_prompt text NOT NULL,
    plan_json jsonb,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    agent_id character varying(255)
);


ALTER TABLE public.agent_workflows OWNER TO admin;

--
-- Name: chat_messages; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.chat_messages (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    message_id character varying(255) NOT NULL,
    session_id uuid NOT NULL,
    role character varying(20) NOT NULL,
    content text NOT NULL,
    sources jsonb DEFAULT '[]'::jsonb,
    intent character varying(50),
    intent_confidence double precision,
    rag_used boolean DEFAULT false,
    processing_time_ms double precision,
    metadata jsonb DEFAULT '{}'::jsonb,
    created_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.chat_messages OWNER TO admin;

--
-- Name: chat_session_permissions; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.chat_session_permissions (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    session_id uuid NOT NULL,
    user_id character varying(255) NOT NULL,
    role character varying(50) NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.chat_session_permissions OWNER TO admin;

--
-- Name: chat_sessions; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.chat_sessions (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    session_id character varying(255) NOT NULL,
    user_id character varying(255) NOT NULL,
    title character varying(500) DEFAULT 'New Notebook'::character varying,
    is_active boolean DEFAULT true,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    last_message_at timestamp with time zone,
    is_public boolean DEFAULT false,
    share_token character varying(255)
);


ALTER TABLE public.chat_sessions OWNER TO admin;

--
-- Name: conversation_permissions; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.conversation_permissions (
    id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    user_id character varying NOT NULL,
    role character varying NOT NULL,
    created_at timestamp without time zone
);


ALTER TABLE public.conversation_permissions OWNER TO admin;

--
-- Name: conversations; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.conversations (
    id uuid NOT NULL,
    user_id character varying NOT NULL,
    title character varying,
    document_ids json,
    is_public boolean,
    share_token character varying,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.conversations OWNER TO admin;

--
-- Name: daily_briefings; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.daily_briefings (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    user_id character varying(255) NOT NULL,
    briefing_date date NOT NULL,
    time_range_start timestamp with time zone NOT NULL,
    time_range_end timestamp with time zone NOT NULL,
    summary jsonb DEFAULT '{"counts": {"tasks": 0, "commits": 0, "meetings": 0, "mentions": 0, "documents": 0, "total_emails": 0, "pull_requests": 0, "unread_emails": 0, "urgent_emails": 0, "total_messages": 0, "completed_tasks": 0, "high_priority_tasks": 0}, "sentiment": {"neutral": 0, "negative": 0, "positive": 0}, "key_people": [], "top_topics": []}'::jsonb NOT NULL,
    data_snapshot jsonb DEFAULT '{"tasks": [], "emails": [], "meetings": [], "messages": [], "documents": [], "github_activity": []}'::jsonb NOT NULL,
    insights jsonb DEFAULT '{"risks": [], "priorities": [], "opportunities": [], "recommendations": []}'::jsonb,
    status character varying(50) DEFAULT 'processing'::character varying,
    processing_time_ms integer,
    error_message text,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.daily_briefings OWNER TO admin;

--
-- Name: document_embeddings; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.document_embeddings (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    document_id character varying(255) NOT NULL,
    chunk_id character varying(255) NOT NULL,
    session_id character varying(255),
    content text NOT NULL,
    embedding public.vector(384),
    metadata jsonb DEFAULT '{}'::jsonb,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.document_embeddings OWNER TO admin;

--
-- Name: documents; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.documents (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    document_id character varying(255) NOT NULL,
    session_id uuid NOT NULL,
    filename character varying(500) NOT NULL,
    file_type character varying(50) NOT NULL,
    file_extension character varying(20),
    file_size_bytes bigint,
    chunks_count integer DEFAULT 0,
    total_chars integer DEFAULT 0,
    status character varying(50) DEFAULT 'processing'::character varying,
    error_message text,
    content_hash character varying(64),
    extra_metadata jsonb DEFAULT '{}'::jsonb,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    processed_at timestamp with time zone,
    user_id character varying(255),
    source character varying(50) DEFAULT 'local'::character varying,
    source_reference character varying(500),
    activity_id uuid,
    storage_path text,
    content_text text,
    related_to jsonb DEFAULT '{"tasks": [], "emails": [], "people": [], "messages": []}'::jsonb
);


ALTER TABLE public.documents OWNER TO admin;

--
-- Name: dynamic_agents; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.dynamic_agents (
    agent_id character varying(255) NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    version character varying(50) DEFAULT '1.0.0'::character varying,
    trust_level character varying(50) NOT NULL,
    system_prompt text NOT NULL,
    llm_provider character varying(50) NOT NULL,
    llm_model character varying(255) NOT NULL,
    llm_temperature double precision DEFAULT 0.7,
    llm_max_tokens integer DEFAULT 4096,
    capabilities jsonb DEFAULT '[]'::jsonb NOT NULL,
    enable_memory boolean DEFAULT false,
    memory_backend_type character varying(50),
    status character varying(50) DEFAULT 'active'::character varying,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    created_by character varying(255) NOT NULL,
    last_used_at timestamp without time zone,
    execution_count integer DEFAULT 0,
    metadata jsonb DEFAULT '{}'::jsonb,
    full_config_json jsonb,
    workflow_id character varying(255)
);


ALTER TABLE public.dynamic_agents OWNER TO admin;

--
-- Name: entities; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.entities (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    entity_id character varying(500) NOT NULL,
    entity_type character varying(50) NOT NULL,
    name character varying(500) NOT NULL,
    display_name character varying(500),
    aliases jsonb DEFAULT '[]'::jsonb,
    attributes jsonb DEFAULT '{}'::jsonb,
    stats jsonb DEFAULT '{"last_activity": null, "mention_count": 0, "activity_count": 0, "sentiment_score": 0}'::jsonb,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.entities OWNER TO admin;

--
-- Name: generated_tools; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.generated_tools (
    tool_id character varying(255) NOT NULL,
    tool_name character varying(255) NOT NULL,
    tool_code text NOT NULL,
    tool_description text,
    dependencies jsonb,
    created_by character varying(255) NOT NULL,
    is_shared boolean DEFAULT false,
    is_system_tool boolean DEFAULT false,
    parent_tool_id character varying(255),
    version integer DEFAULT 1,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    status character varying(50) DEFAULT 'active'::character varying
);


ALTER TABLE public.generated_tools OWNER TO admin;

--
-- Name: integration_connections; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.integration_connections (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    user_id character varying(255) NOT NULL,
    provider character varying(100) NOT NULL,
    connection_id character varying(255) NOT NULL,
    email character varying(255),
    metadata jsonb DEFAULT '{}'::jsonb,
    is_active boolean DEFAULT true,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.integration_connections OWNER TO admin;

--
-- Name: messages; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.messages (
    id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    role character varying NOT NULL,
    content text NOT NULL,
    metadata json,
    created_at timestamp without time zone
);


ALTER TABLE public.messages OWNER TO admin;

--
-- Name: notifications; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.notifications (
    id uuid NOT NULL,
    user_id character varying NOT NULL,
    type character varying,
    title character varying NOT NULL,
    content text NOT NULL,
    link character varying,
    is_read boolean,
    created_at timestamp without time zone
);


ALTER TABLE public.notifications OWNER TO admin;

--
-- Name: popular_entities; Type: VIEW; Schema: public; Owner: admin
--

CREATE VIEW public.popular_entities AS
 SELECT id,
    entity_id,
    entity_type,
    name,
    display_name,
    aliases,
    attributes,
    stats,
    created_at,
    updated_at,
    ((stats ->> 'mention_count'::text))::integer AS mention_count,
    ((stats ->> 'activity_count'::text))::integer AS activity_count
   FROM public.entities e
  ORDER BY ((stats ->> 'mention_count'::text))::integer DESC;


ALTER VIEW public.popular_entities OWNER TO admin;

--
-- Name: processing_jobs; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.processing_jobs (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    job_id character varying(255) NOT NULL,
    user_id character varying(255) NOT NULL,
    session_id uuid,
    job_type character varying(50) NOT NULL,
    status character varying(50) DEFAULT 'pending'::character varying,
    progress integer DEFAULT 0,
    input_data jsonb DEFAULT '{}'::jsonb,
    result_data jsonb DEFAULT '{}'::jsonb,
    error_message text,
    started_at timestamp with time zone,
    completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.processing_jobs OWNER TO admin;

--
-- Name: relationships; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.relationships (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    source_entity_id uuid NOT NULL,
    target_entity_id uuid NOT NULL,
    relationship_type character varying(100) NOT NULL,
    strength double precision DEFAULT 1.0,
    context jsonb DEFAULT '{}'::jsonb,
    activity_references jsonb DEFAULT '[]'::jsonb,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.relationships OWNER TO admin;

--
-- Name: schema_migrations; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.schema_migrations (
    migration_name character varying(255) NOT NULL,
    applied_at timestamp with time zone DEFAULT now(),
    checksum character varying(64)
);


ALTER TABLE public.schema_migrations OWNER TO admin;

--
-- Name: sessions_with_details; Type: VIEW; Schema: public; Owner: admin
--

CREATE VIEW public.sessions_with_details AS
SELECT
    NULL::uuid AS id,
    NULL::character varying(255) AS session_id,
    NULL::character varying(255) AS user_id,
    NULL::character varying(500) AS title,
    NULL::boolean AS is_active,
    NULL::timestamp with time zone AS created_at,
    NULL::timestamp with time zone AS updated_at,
    NULL::timestamp with time zone AS last_message_at,
    NULL::bigint AS document_count,
    NULL::bigint AS message_count,
    NULL::timestamp with time zone AS computed_last_message_at;


ALTER VIEW public.sessions_with_details OWNER TO admin;

--
-- Name: user_agent_mappings; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.user_agent_mappings (
    user_id character varying(255) NOT NULL,
    agent_id character varying(255) NOT NULL,
    is_owner boolean DEFAULT false,
    has_custom_credentials boolean DEFAULT false,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.user_agent_mappings OWNER TO admin;

--
-- Name: user_settings; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.user_settings (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    user_id character varying(255) NOT NULL,
    settings jsonb DEFAULT '{"theme": "light", "llmProvider": "openrouter", "whisperModel": "base", "defaultLanguage": "en", "processingAlerts": true, "emailNotifications": true}'::jsonb,
    api_keys_encrypted jsonb DEFAULT '{}'::jsonb,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.user_settings OWNER TO admin;

--
-- Name: users; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.users (
    id uuid NOT NULL,
    clerk_user_id character varying NOT NULL,
    email character varying NOT NULL,
    first_name character varying,
    last_name character varying,
    name character varying,
    image_url character varying,
    is_active boolean,
    last_synced_at timestamp without time zone,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.users OWNER TO admin;

--
-- Name: vector_collections; Type: TABLE; Schema: public; Owner: admin
--

CREATE TABLE public.vector_collections (
    id uuid DEFAULT public.uuid_generate_v4() NOT NULL,
    name character varying(255) NOT NULL,
    description text,
    embedding_dimension integer DEFAULT 384,
    distance_metric character varying(50) DEFAULT 'cosine'::character varying,
    metadata jsonb DEFAULT '{}'::jsonb,
    document_count integer DEFAULT 0,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.vector_collections OWNER TO admin;

--
-- Data for Name: activity_attachments; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.activity_attachments (id, activity_id, document_id, filename, file_type, file_size_bytes, mime_type, storage_path, download_url, is_downloaded, metadata, created_at) FROM stdin;
\.


--
-- Data for Name: activity_stream; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.activity_stream (id, user_id, activity_id, source, activity_type, category, data, entities, "timestamp", priority, sentiment, is_read, is_archived, is_starred, searchable_content, created_at, indexed_at) FROM stdin;
b7758d01-8a7f-45f9-a7a9-15243b7ec468	demo@intellibooks.com	test-0-1767068301.034996	gmail	message	test	{"text": "Test message 0", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 04:18:21.034996+00	high	neutral	f	f	f	Test message 0	2026-01-02 12:18:21.035468+00	\N
b0eedf76-60fa-40a6-99b8-562c5c09761e	demo@intellibooks.com	test-1-1766841501.034996	slack	meeting	test	{"title": "Meeting 1", "end_time": "2025-12-27T19:48:21.034996", "start_time": "2025-12-27T18:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 13:18:21.034996+00	urgent	neutral	f	f	f	Test meeting 1	2026-01-02 12:18:21.072763+00	\N
f560c5cb-7b21-4e8a-a539-0220b8a91148	demo@intellibooks.com	test-2-1767143901.034996	gmail	message	test	{"text": "Test message 2", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 01:18:21.034996+00	low	neutral	f	f	f	Test message 2	2026-01-02 12:18:21.074719+00	\N
5292cb64-81d8-4685-865b-8aa0fc921ee4	demo@intellibooks.com	test-3-1767313101.034996	zoom	message	test	{"text": "Test message 3", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 00:18:21.034996+00	low	neutral	f	f	f	Test message 3	2026-01-02 12:18:21.077107+00	\N
fd3fa2e7-02be-4e18-a186-3d5d32055daa	demo@intellibooks.com	test-4-1766949501.034996	zoho	meeting	test	{"title": "Meeting 4", "end_time": "2025-12-29T01:48:21.034996", "start_time": "2025-12-29T00:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 19:18:21.034996+00	normal	neutral	f	f	f	Test meeting 4	2026-01-02 12:18:21.07936+00	\N
003b2001-9ece-42b2-ad87-8f6879aac300	demo@intellibooks.com	test-5-1767269901.034996	zoho	document	test	{"title": "Document 5", "author": "Carol", "file_type": "pdf", "created_date": "2026-01-01T17:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 12:18:21.034996+00	normal	neutral	f	f	f	Test document 5	2026-01-02 12:18:21.081394+00	\N
8de1d5da-b4f3-4ebc-810e-dd6a5a5e80c7	demo@intellibooks.com	test-6-1766859501.034996	gmail	message	test	{"text": "Test message 6", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 18:18:21.034996+00	low	neutral	f	f	f	Test message 6	2026-01-02 12:18:21.083658+00	\N
a14e6e9c-731a-4e17-9661-a45600a1f4f0	demo@intellibooks.com	test-7-1767259101.034996	clickup	task	test	{"title": "Task 7", "status": "in_progress", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-16T17:48:21.034996", "priority": "urgent"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 09:18:21.034996+00	urgent	neutral	f	f	f	Test task 7	2026-01-02 12:18:21.086206+00	\N
746a24d3-355a-49e8-9a8e-389711530d72	demo@intellibooks.com	test-8-1767136701.034996	slack	meeting	test	{"title": "Meeting 8", "end_time": "2025-12-31T05:48:21.034996", "start_time": "2025-12-31T04:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 23:18:21.034996+00	normal	neutral	f	f	f	Test meeting 8	2026-01-02 12:18:21.088327+00	\N
a91581b0-4c84-4298-96a2-887f61380e81	demo@intellibooks.com	test-9-1766809101.034996	slack	task	test	{"title": "Task 9", "status": "in_progress", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-13T17:48:21.034996", "priority": "low"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 04:18:21.034996+00	low	neutral	f	f	f	Test task 9	2026-01-02 12:18:21.090752+00	\N
b993827a-3678-461d-9055-603e755409c9	demo@intellibooks.com	test-10-1766992701.034996	slack	message	test	{"text": "Test message 10", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 07:18:21.034996+00	urgent	neutral	f	f	f	Test message 10	2026-01-02 12:18:21.093105+00	\N
69290e41-b351-45f0-890c-b9eab9bc1937	demo@intellibooks.com	test-11-1767316701.034996	zoom	document	test	{"title": "Document 11", "author": "Carol", "file_type": "pdf", "created_date": "2026-01-02T06:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 01:18:21.034996+00	urgent	neutral	f	f	f	Test document 11	2026-01-02 12:18:21.095211+00	\N
932f7118-ac33-40fc-bcea-a5fcc97df1b0	demo@intellibooks.com	test-12-1767014301.034996	gmail	task	test	{"title": "Task 12", "status": "in_progress", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-08T17:48:21.034996", "priority": "high"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 13:18:21.034996+00	high	neutral	f	f	f	Test task 12	2026-01-02 12:18:21.097609+00	\N
64e43259-ebb8-4b4b-8bd1-c87e8dc3bdee	demo@intellibooks.com	test-13-1766881101.034996	zoho	message	test	{"text": "Test message 13", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 00:18:21.034996+00	urgent	neutral	f	f	f	Test message 13	2026-01-02 12:18:21.100055+00	\N
c53b7374-4e6f-4886-a908-ea4247e6c971	demo@intellibooks.com	test-14-1767025101.034996	zoho	document	test	{"title": "Document 14", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-29T21:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 16:18:21.034996+00	low	neutral	f	f	f	Test document 14	2026-01-02 12:18:21.101741+00	\N
15d0e0c0-91d7-4cb0-96a4-6c83ea589bb4	demo@intellibooks.com	test-15-1766906301.034996	zoom	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 15", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 07:18:21.034996+00	low	neutral	f	f	f	Test email 15	2026-01-02 12:18:21.103556+00	\N
bd18e9f7-8eb0-45d9-a921-9cba8b6ba20f	demo@intellibooks.com	test-16-1767111501.034996	zoho	meeting	test	{"title": "Meeting 16", "end_time": "2025-12-30T22:48:21.034996", "start_time": "2025-12-30T21:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 16:18:21.034996+00	urgent	neutral	f	f	f	Test meeting 16	2026-01-02 12:18:21.105893+00	\N
959586af-4431-4003-923d-dac244f07858	demo@intellibooks.com	test-17-1767104301.034996	zoom	message	test	{"text": "Test message 17", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 14:18:21.034996+00	urgent	neutral	f	f	f	Test message 17	2026-01-02 12:18:21.108381+00	\N
b5f713a1-03ab-4910-bf17-39ed7cfec0fa	demo@intellibooks.com	test-18-1766981901.034996	zoho	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 18", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 04:18:21.034996+00	normal	neutral	f	f	f	Test email 18	2026-01-02 12:18:21.110756+00	\N
ac3c5892-2961-423a-bd71-43bcee76ad2b	demo@intellibooks.com	test-19-1766985501.034996	zoom	document	test	{"title": "Document 19", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-29T10:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 05:18:21.034996+00	normal	neutral	f	f	f	Test document 19	2026-01-02 12:18:21.113523+00	\N
030721c5-c82a-427a-90f9-ab424d4fd4b6	demo@intellibooks.com	test-20-1767334701.034996	gmail	task	test	{"title": "Task 20", "status": "done", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-04T17:48:21.034996", "priority": "urgent"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 06:18:21.034996+00	urgent	neutral	f	f	f	Test task 20	2026-01-02 12:18:21.115423+00	\N
d840cc09-0726-4441-a6f4-4be3cc2dc944	demo@intellibooks.com	test-21-1767176301.034996	zoom	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 21", "priority": "urgent", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 10:18:21.034996+00	urgent	neutral	f	f	f	Test email 21	2026-01-02 12:18:21.118273+00	\N
6d412989-09da-49d5-89ae-ec95d464818f	demo@intellibooks.com	test-22-1767248301.034996	slack	message	test	{"text": "Test message 22", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 06:18:21.034996+00	high	neutral	f	f	f	Test message 22	2026-01-02 12:18:21.12052+00	\N
59292f70-2c04-47f1-9256-8b88da49fe66	demo@intellibooks.com	test-23-1766794701.034996	zoom	message	test	{"text": "Test message 23", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 00:18:21.034996+00	normal	neutral	f	f	f	Test message 23	2026-01-02 12:18:21.12224+00	\N
bf4fa1f4-8acc-4472-84aa-583016541310	demo@intellibooks.com	test-24-1766884701.034996	zoom	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 24", "priority": "high", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 01:18:21.034996+00	high	neutral	f	f	f	Test email 24	2026-01-02 12:18:21.12446+00	\N
ee2ceeba-0516-4bbc-9cac-b0aace064142	demo@intellibooks.com	test-25-1766834301.034996	slack	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 25", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 11:18:21.034996+00	normal	neutral	f	f	f	Test email 25	2026-01-02 12:18:21.127003+00	\N
81fdb1b0-7619-4ca6-9850-27b9cf2eb3d1	demo@intellibooks.com	test-26-1766960301.034996	zoom	task	test	{"title": "Task 26", "status": "done", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-14T17:48:21.034996", "priority": "low"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 22:18:21.034996+00	low	neutral	f	f	f	Test task 26	2026-01-02 12:18:21.128858+00	\N
2873f9d4-2340-45df-b34a-f07cbd51c314	demo@intellibooks.com	test-27-1767179901.034996	clickup	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 27", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 11:18:21.034996+00	low	neutral	f	f	f	Test email 27	2026-01-02 12:18:21.130614+00	\N
09d1a5e6-d078-40d9-8bf9-a044a364e9f7	demo@intellibooks.com	test-28-1767161901.034996	zoom	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 28", "priority": "urgent", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 06:18:21.034996+00	urgent	neutral	f	f	f	Test email 28	2026-01-02 12:18:21.13294+00	\N
a1e15c93-eeab-4757-8feb-18a3a677c85a	demo@intellibooks.com	test-29-1767111501.034996	gmail	document	test	{"title": "Document 29", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-30T21:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 16:18:21.034996+00	high	neutral	f	f	f	Test document 29	2026-01-02 12:18:21.135289+00	\N
a9e89be1-3d0e-4d4d-86af-39097be1b64b	demo@intellibooks.com	test-30-1767233901.034996	slack	message	test	{"text": "Test message 30", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 02:18:21.034996+00	normal	neutral	f	f	f	Test message 30	2026-01-02 12:18:21.137223+00	\N
58fd630c-a262-4f89-911f-d016f6e019ed	demo@intellibooks.com	test-31-1766805501.034996	gmail	message	test	{"text": "Test message 31", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 03:18:21.034996+00	high	neutral	f	f	f	Test message 31	2026-01-02 12:18:21.139517+00	\N
d078020e-6caf-40e7-9510-d3218d4450d6	demo@intellibooks.com	test-32-1766881101.034996	zoom	meeting	test	{"title": "Meeting 32", "end_time": "2025-12-28T06:48:21.034996", "start_time": "2025-12-28T05:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 00:18:21.034996+00	high	neutral	f	f	f	Test meeting 32	2026-01-02 12:18:21.141834+00	\N
ddb89af6-4dee-49e8-83a9-48d548701b4e	demo@intellibooks.com	test-33-1766927901.034996	zoom	message	test	{"text": "Test message 33", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 13:18:21.034996+00	urgent	neutral	f	f	f	Test message 33	2026-01-02 12:18:21.143821+00	\N
95429fe5-ea76-47c7-90bc-5d7a0dfe5076	demo@intellibooks.com	test-34-1767205101.034996	zoho	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 34", "priority": "high", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 18:18:21.034996+00	high	neutral	f	f	f	Test email 34	2026-01-02 12:18:21.146134+00	\N
b6995cd7-96ff-40ad-a4f5-716e081442fb	demo@intellibooks.com	test-35-1767212301.034996	zoho	meeting	test	{"title": "Meeting 35", "end_time": "2026-01-01T02:48:21.034996", "start_time": "2026-01-01T01:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 20:18:21.034996+00	normal	neutral	f	f	f	Test meeting 35	2026-01-02 12:18:21.148419+00	\N
4a25ab78-f4fe-47ac-a685-e55a1365687c	demo@intellibooks.com	test-36-1766960301.034996	gmail	task	test	{"title": "Task 36", "status": "done", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-12T17:48:21.034996", "priority": "urgent"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 22:18:21.034996+00	urgent	neutral	f	f	f	Test task 36	2026-01-02 12:18:21.150139+00	\N
da6a1097-7832-4409-a0d6-697fed549230	demo@intellibooks.com	test-37-1766765901.034996	zoho	message	test	{"text": "Test message 37", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 16:18:21.034996+00	urgent	neutral	f	f	f	Test message 37	2026-01-02 12:18:21.152325+00	\N
0c06d474-80ab-4af2-b3f7-169535422f94	demo@intellibooks.com	test-38-1767107901.034996	clickup	document	test	{"title": "Document 38", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-30T20:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 15:18:21.034996+00	urgent	neutral	f	f	f	Test document 38	2026-01-02 12:18:21.15483+00	\N
13282f0b-dc83-4ed5-94cf-946c265bffe8	demo@intellibooks.com	test-39-1766909901.034996	zoom	meeting	test	{"title": "Meeting 39", "end_time": "2025-12-28T14:48:21.034996", "start_time": "2025-12-28T13:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 08:18:21.034996+00	low	neutral	f	f	f	Test meeting 39	2026-01-02 12:18:21.156793+00	\N
d1ca7b9c-d73d-4d51-ab8e-8832ed34063a	demo@intellibooks.com	test-40-1767035901.034996	clickup	document	test	{"title": "Document 40", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-30T00:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 19:18:21.034996+00	low	neutral	f	f	f	Test document 40	2026-01-02 12:18:21.158735+00	\N
db96738a-7f76-48bc-afc2-a648bbd2a020	demo@intellibooks.com	test-41-1766855901.034996	gmail	document	test	{"title": "Document 41", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-27T22:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 17:18:21.034996+00	urgent	neutral	f	f	f	Test document 41	2026-01-02 12:18:21.161173+00	\N
afbb49a4-054c-4a71-bdd6-c1a87c25cfb2	demo@intellibooks.com	test-42-1766805501.034996	slack	meeting	test	{"title": "Meeting 42", "end_time": "2025-12-27T09:48:21.034996", "start_time": "2025-12-27T08:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 03:18:21.034996+00	high	neutral	f	f	f	Test meeting 42	2026-01-02 12:18:21.163187+00	\N
07288645-6451-403e-9cb5-2ec93ab9862d	demo@intellibooks.com	test-43-1766884701.034996	gmail	document	test	{"title": "Document 43", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-28T06:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 01:18:21.034996+00	normal	neutral	f	f	f	Test document 43	2026-01-02 12:18:21.165017+00	\N
bd5ae946-f121-4448-8c28-b9a21f9340d3	demo@intellibooks.com	test-44-1767313101.034996	gmail	message	test	{"text": "Test message 44", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 00:18:21.034996+00	urgent	neutral	f	f	f	Test message 44	2026-01-02 12:18:21.167347+00	\N
e1d2a806-e114-4bda-8728-a5845e8dbda5	demo@intellibooks.com	test-45-1766891901.034996	gmail	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 45", "priority": "high", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 03:18:21.034996+00	high	neutral	f	f	f	Test email 45	2026-01-02 12:18:21.169571+00	\N
4e14c640-98f6-47c4-9f91-13d329d8cbe2	demo@intellibooks.com	test-27-1766964067.183709	zoho	message	test	{"text": "Test message 27", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 23:21:07.183709+00	urgent	neutral	f	f	f	Test message 27	2026-01-02 12:21:07.25836+00	\N
eb24edbd-ef2f-4286-9eaa-2967b4d50ad2	demo@intellibooks.com	test-46-1766758701.034996	zoho	meeting	test	{"title": "Meeting 46", "end_time": "2025-12-26T20:48:21.034996", "start_time": "2025-12-26T19:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 14:18:21.034996+00	urgent	neutral	f	f	f	Test meeting 46	2026-01-02 12:18:21.171362+00	\N
1ea02cce-23d0-4de9-97ea-fad8436dbee8	demo@intellibooks.com	test-47-1766949501.034996	gmail	document	test	{"title": "Document 47", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-29T00:48:21.034996"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 19:18:21.034996+00	low	neutral	f	f	f	Test document 47	2026-01-02 12:18:21.173571+00	\N
4db0cd92-a202-4dec-8b4e-5819525bc1ca	demo@intellibooks.com	test-48-1767295101.034996	gmail	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 48", "priority": "urgent", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 19:18:21.034996+00	urgent	neutral	f	f	f	Test email 48	2026-01-02 12:18:21.175733+00	\N
57d0dd0a-7d46-4140-bbde-ef34f059604c	demo@intellibooks.com	test-49-1767010701.034996	gmail	meeting	test	{"title": "Meeting 49", "end_time": "2025-12-29T18:48:21.034996", "start_time": "2025-12-29T17:48:21.034996", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 12:18:21.034996+00	urgent	neutral	f	f	f	Test meeting 49	2026-01-02 12:18:21.1777+00	\N
7fafa904-c2fa-4fcf-a425-9ccf5b3384bc	demo@intellibooks.com	test-0-1766884867.183709	slack	document	test	{"title": "Document 0", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-28T06:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 01:21:07.183709+00	low	neutral	f	f	f	Test document 0	2026-01-02 12:21:07.183742+00	\N
89394730-f9e7-4e73-b52c-c3a3e2e554d8	demo@intellibooks.com	test-1-1767136867.183709	gmail	message	test	{"text": "Test message 1", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 23:21:07.183709+00	normal	neutral	f	f	f	Test message 1	2026-01-02 12:21:07.195834+00	\N
c045f492-fad0-440c-b759-d210a9997f19	demo@intellibooks.com	test-2-1767082867.183709	slack	meeting	test	{"title": "Meeting 2", "end_time": "2025-12-30T14:51:07.183709", "start_time": "2025-12-30T13:51:07.183709", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 08:21:07.183709+00	normal	neutral	f	f	f	Test meeting 2	2026-01-02 12:21:07.198309+00	\N
73f85707-8860-4bce-8906-78c80b444295	demo@intellibooks.com	test-3-1766982067.183709	zoom	task	test	{"title": "Task 3", "status": "in_progress", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-07T17:51:07.183709", "priority": "urgent"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 04:21:07.183709+00	urgent	neutral	f	f	f	Test task 3	2026-01-02 12:21:07.200405+00	\N
e1f0b790-ce10-45ff-8a9d-22beab9e501d	demo@intellibooks.com	test-4-1767122467.183709	zoho	meeting	test	{"title": "Meeting 4", "end_time": "2025-12-31T01:51:07.183709", "start_time": "2025-12-31T00:51:07.183709", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 19:21:07.183709+00	high	neutral	f	f	f	Test meeting 4	2026-01-02 12:21:07.203079+00	\N
3c30624f-f6ac-4072-a1db-efffc5acdf2e	demo@intellibooks.com	test-5-1767302467.183709	zoom	document	test	{"title": "Document 5", "author": "Carol", "file_type": "pdf", "created_date": "2026-01-02T02:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 21:21:07.183709+00	high	neutral	f	f	f	Test document 5	2026-01-02 12:21:07.205712+00	\N
c34c54a1-181b-41ca-bec5-130de1335e22	demo@intellibooks.com	test-6-1766949667.183709	slack	meeting	test	{"title": "Meeting 6", "end_time": "2025-12-29T01:51:07.183709", "start_time": "2025-12-29T00:51:07.183709", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 19:21:07.183709+00	urgent	neutral	f	f	f	Test meeting 6	2026-01-02 12:21:07.207679+00	\N
51466125-4171-44b4-8a42-9e77936c3669	demo@intellibooks.com	test-7-1767090067.183709	gmail	message	test	{"text": "Test message 7", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 10:21:07.183709+00	normal	neutral	f	f	f	Test message 7	2026-01-02 12:21:07.209436+00	\N
c8e542c7-85d7-40aa-b8a4-046617e0ce4a	demo@intellibooks.com	test-8-1767180067.183709	zoho	message	test	{"text": "Test message 8", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 11:21:07.183709+00	high	neutral	f	f	f	Test message 8	2026-01-02 12:21:07.211983+00	\N
13a16359-8ad7-41b8-bcfb-28505b2afa3f	demo@intellibooks.com	test-9-1767280867.183709	zoom	message	test	{"text": "Test message 9", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 15:21:07.183709+00	urgent	neutral	f	f	f	Test message 9	2026-01-02 12:21:07.214512+00	\N
52a0aadd-bb99-4942-a22c-1c7447564764	demo@intellibooks.com	test-10-1767327667.183709	gmail	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 10", "priority": "urgent", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 04:21:07.183709+00	urgent	neutral	f	f	f	Test email 10	2026-01-02 12:21:07.216484+00	\N
ca23ebfd-8289-4e7b-ac17-2d81dfade84e	demo@intellibooks.com	test-11-1766956867.183709	clickup	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 11", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 21:21:07.183709+00	low	neutral	f	f	f	Test email 11	2026-01-02 12:21:07.219085+00	\N
13fd0b5d-1b4f-4749-9d6e-ffce16460e48	demo@intellibooks.com	test-12-1767010867.183709	clickup	message	test	{"text": "Test message 12", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 12:21:07.183709+00	normal	neutral	f	f	f	Test message 12	2026-01-02 12:21:07.222125+00	\N
0dbd1b9b-7953-40f5-9d7f-b3e81170e7f3	demo@intellibooks.com	test-13-1767212467.183709	zoho	message	test	{"text": "Test message 13", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 20:21:07.183709+00	low	neutral	f	f	f	Test message 13	2026-01-02 12:21:07.224585+00	\N
720d7945-4746-4be1-9690-ace2357c83cf	demo@intellibooks.com	test-14-1766974867.183709	gmail	document	test	{"title": "Document 14", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-29T07:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 02:21:07.183709+00	urgent	neutral	f	f	f	Test document 14	2026-01-02 12:21:07.226935+00	\N
e9ffdf44-d27f-4cc7-8c9d-6d485c353671	demo@intellibooks.com	test-15-1767115267.183709	slack	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 15", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 17:21:07.183709+00	low	neutral	f	f	f	Test email 15	2026-01-02 12:21:07.229008+00	\N
e4d2358c-6f8a-4707-b05f-64b7bd2fe1e1	demo@intellibooks.com	test-16-1767014467.183709	zoho	meeting	test	{"title": "Meeting 16", "end_time": "2025-12-29T19:51:07.183709", "start_time": "2025-12-29T18:51:07.183709", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 13:21:07.183709+00	urgent	neutral	f	f	f	Test meeting 16	2026-01-02 12:21:07.231352+00	\N
05b99560-db1e-42f4-8b20-ce4d79d6f5d8	demo@intellibooks.com	test-17-1767097267.183709	clickup	message	test	{"text": "Test message 17", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 12:21:07.183709+00	low	neutral	f	f	f	Test message 17	2026-01-02 12:21:07.234195+00	\N
f78f70af-329f-4e19-841d-027e92ef3634	demo@intellibooks.com	test-18-1766935267.183709	gmail	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 18", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 15:21:07.183709+00	low	neutral	f	f	f	Test email 18	2026-01-02 12:21:07.236401+00	\N
87ded740-65b9-46a2-8501-350cacdc9ebb	demo@intellibooks.com	test-19-1766773267.183709	zoho	document	test	{"title": "Document 19", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-26T23:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 18:21:07.183709+00	urgent	neutral	f	f	f	Test document 19	2026-01-02 12:21:07.238868+00	\N
87be6053-ae36-4a90-91a4-ee9d1a35da47	demo@intellibooks.com	test-20-1767158467.183709	gmail	document	test	{"title": "Document 20", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-31T10:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 05:21:07.183709+00	urgent	neutral	f	f	f	Test document 20	2026-01-02 12:21:07.241048+00	\N
2d97da1c-68e5-4759-87a8-88ef030a3a5e	demo@intellibooks.com	test-21-1767356467.183709	zoho	message	test	{"text": "Test message 21", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 12:21:07.183709+00	urgent	neutral	f	f	f	Test message 21	2026-01-02 12:21:07.243789+00	\N
c442ba71-6753-4479-b483-6803bba38304	demo@intellibooks.com	test-22-1767345667.183709	zoom	message	test	{"text": "Test message 22", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 09:21:07.183709+00	urgent	neutral	f	f	f	Test message 22	2026-01-02 12:21:07.246985+00	\N
0ca58036-448f-4313-b348-a583dc712bdf	demo@intellibooks.com	test-23-1766888467.183709	zoom	document	test	{"title": "Document 23", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-28T07:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 02:21:07.183709+00	normal	neutral	f	f	f	Test document 23	2026-01-02 12:21:07.2489+00	\N
27e1d461-f956-4700-9be0-c4640fd74530	demo@intellibooks.com	test-24-1766874067.183709	zoom	meeting	test	{"title": "Meeting 24", "end_time": "2025-12-28T04:51:07.183709", "start_time": "2025-12-28T03:51:07.183709", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 22:21:07.183709+00	high	neutral	f	f	f	Test meeting 24	2026-01-02 12:21:07.25072+00	\N
816dc68a-a783-4415-8d9f-856673987a33	demo@intellibooks.com	test-25-1767036067.183709	clickup	task	test	{"title": "Task 25", "status": "done", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-08T17:51:07.183709", "priority": "high"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 19:21:07.183709+00	high	neutral	f	f	f	Test task 25	2026-01-02 12:21:07.254127+00	\N
6e669c41-f256-47ad-9848-d10f532acf54	demo@intellibooks.com	test-26-1766888467.183709	slack	document	test	{"title": "Document 26", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-28T07:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 02:21:07.183709+00	normal	neutral	f	f	f	Test document 26	2026-01-02 12:21:07.256337+00	\N
cb1c472e-cf0a-450f-a1a5-160f25d7569b	demo@intellibooks.com	test-28-1766762467.183709	clickup	message	test	{"text": "Test message 28", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 15:21:07.183709+00	urgent	neutral	f	f	f	Test message 28	2026-01-02 12:21:07.261156+00	\N
ab2e17b5-6ea6-4711-9445-3c7f0b5af342	demo@intellibooks.com	test-29-1767025267.183709	gmail	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 29", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 16:21:07.183709+00	low	neutral	f	f	f	Test email 29	2026-01-02 12:21:07.263451+00	\N
9349d9ff-b732-4c36-a168-3433d536a225	demo@intellibooks.com	test-30-1766751667.183709	slack	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 30", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 12:21:07.183709+00	normal	neutral	f	f	f	Test email 30	2026-01-02 12:21:07.26539+00	\N
aeb04d74-ac9f-4fc2-bb66-03f2ae3492de	demo@intellibooks.com	test-31-1767302467.183709	zoho	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 31", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 21:21:07.183709+00	normal	neutral	f	f	f	Test email 31	2026-01-02 12:21:07.267974+00	\N
c7e01e59-9155-499d-aacc-7a313b0c715d	demo@intellibooks.com	test-32-1766913667.183709	clickup	document	test	{"title": "Document 32", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-28T14:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 09:21:07.183709+00	normal	neutral	f	f	f	Test document 32	2026-01-02 12:21:07.26971+00	\N
e287dbaa-754b-4bf0-bd82-2ebd60d2a088	demo@intellibooks.com	test-33-1767327667.183709	slack	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 33", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 04:21:07.183709+00	normal	neutral	f	f	f	Test email 33	2026-01-02 12:21:07.27216+00	\N
376cdda9-b6df-468a-99be-bffdeb4bfb7f	demo@intellibooks.com	test-34-1767046867.183709	zoho	document	test	{"title": "Document 34", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-30T03:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 22:21:07.183709+00	low	neutral	f	f	f	Test document 34	2026-01-02 12:21:07.274864+00	\N
d903da00-455a-4ce3-9185-9119ea1f8620	demo@intellibooks.com	test-35-1766856067.183709	gmail	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 35", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 17:21:07.183709+00	normal	neutral	f	f	f	Test email 35	2026-01-02 12:21:07.276931+00	\N
98c3440b-ed6b-448e-886c-5697ec8dc936	demo@intellibooks.com	test-36-1766884867.183709	slack	document	test	{"title": "Document 36", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-28T06:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 01:21:07.183709+00	high	neutral	f	f	f	Test document 36	2026-01-02 12:21:07.279777+00	\N
88ac66cc-88ef-4090-8e06-d1898937e619	demo@intellibooks.com	test-37-1767090067.183709	clickup	meeting	test	{"title": "Meeting 37", "end_time": "2025-12-30T16:51:07.183709", "start_time": "2025-12-30T15:51:07.183709", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 10:21:07.183709+00	urgent	neutral	f	f	f	Test meeting 37	2026-01-02 12:21:07.282616+00	\N
bf9fe7a6-ecfe-43ca-8e64-1f7689a7fb30	demo@intellibooks.com	test-38-1766809267.183709	clickup	document	test	{"title": "Document 38", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-27T09:51:07.183709"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 04:21:07.183709+00	normal	neutral	f	f	f	Test document 38	2026-01-02 12:21:07.284996+00	\N
46b9fcce-392c-40d2-be56-62ab1120386e	demo@intellibooks.com	test-39-1767255667.183709	zoho	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 39", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 08:21:07.183709+00	low	neutral	f	f	f	Test email 39	2026-01-02 12:21:07.287962+00	\N
56cbcaff-d4cf-45a4-98f6-073b106cbb1f	demo@intellibooks.com	test-40-1767018067.183709	gmail	meeting	test	{"title": "Meeting 40", "end_time": "2025-12-29T20:51:07.183709", "start_time": "2025-12-29T19:51:07.183709", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 14:21:07.183709+00	high	neutral	f	f	f	Test meeting 40	2026-01-02 12:21:07.290225+00	\N
56a049ff-163d-420b-bf6c-bdd8c966623f	demo@intellibooks.com	test-41-1767115267.183709	clickup	task	test	{"title": "Task 41", "status": "to_do", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-05T17:51:07.183709", "priority": "urgent"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 17:21:07.183709+00	urgent	neutral	f	f	f	Test task 41	2026-01-02 12:21:07.29239+00	\N
0eb7e3fc-6fc5-4122-a1d6-426e5001f715	vaibhav.srivastava@jaiinfoway.com	test-20-1767117482.071661	slack	message	test	{"text": "Test message 20", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 17:58:02.071661+00	urgent	neutral	f	f	f	Test message 20	2026-01-02 12:58:02.1451+00	\N
aef2f380-65d5-4c05-8d58-f6dda2521ad6	demo@intellibooks.com	test-42-1766773267.183709	slack	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 42", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 18:21:07.183709+00	low	neutral	f	f	f	Test email 42	2026-01-02 12:21:07.295166+00	\N
0d37c1f8-d322-44bb-b8fa-a4ac91934702	demo@intellibooks.com	test-43-1767298867.183709	gmail	email	test	{"to": [{"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 43", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 20:21:07.183709+00	low	neutral	f	f	f	Test email 43	2026-01-02 12:21:07.297775+00	\N
3f03d058-291f-4a28-b06a-50013a1355d5	demo@intellibooks.com	test-44-1766971267.183709	slack	task	test	{"title": "Task 44", "status": "in_progress", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-08T17:51:07.183709", "priority": "urgent"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 01:21:07.183709+00	urgent	neutral	f	f	f	Test task 44	2026-01-02 12:21:07.300577+00	\N
365fb22c-ae07-42ac-87a9-ed077bb576ac	demo@intellibooks.com	test-45-1767216067.183709	clickup	message	test	{"text": "Test message 45", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 21:21:07.183709+00	normal	neutral	f	f	f	Test message 45	2026-01-02 12:21:07.303007+00	\N
c930652a-d574-4954-98e3-b2382f8f9936	demo@intellibooks.com	test-46-1767180067.183709	gmail	meeting	test	{"title": "Meeting 46", "end_time": "2025-12-31T17:51:07.183709", "start_time": "2025-12-31T16:51:07.183709", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 11:21:07.183709+00	urgent	neutral	f	f	f	Test meeting 46	2026-01-02 12:21:07.305246+00	\N
b1c780cf-b020-4df8-bcdf-72f6acde850f	demo@intellibooks.com	test-47-1766787667.183709	clickup	message	test	{"text": "Test message 47", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 22:21:07.183709+00	urgent	neutral	f	f	f	Test message 47	2026-01-02 12:21:07.308114+00	\N
37686a97-ec16-4919-ba3e-0f903ae7db1d	demo@intellibooks.com	test-48-1766787667.183709	zoho	task	test	{"title": "Task 48", "status": "done", "project": "Test Project", "assignee": {"name": "demo@intellibooks.com", "email": "demo@intellibooks.com"}, "due_date": "2026-01-10T17:51:07.183709", "priority": "urgent"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 22:21:07.183709+00	urgent	neutral	f	f	f	Test task 48	2026-01-02 12:21:07.310488+00	\N
c0a27c84-a602-4951-95ca-2e1ad8df2a8a	demo@intellibooks.com	test-49-1767352867.183709	clickup	message	test	{"text": "Test message 49", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 11:21:07.183709+00	normal	neutral	f	f	f	Test message 49	2026-01-02 12:21:07.312683+00	\N
53ebd1ef-c6d1-4400-93ef-19a9fc4bc368	vaibhav.srivastava@jaiinfoway.com	test-0-1767329882.071661	slack	document	test	{"title": "Document 0", "author": "Carol", "file_type": "pdf", "created_date": "2026-01-02T10:28:02.071661"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 04:58:02.071661+00	high	neutral	f	f	f	Test document 0	2026-01-02 12:58:02.072564+00	\N
1dfe9494-f0bb-4701-841a-80487e41a0dd	vaibhav.srivastava@jaiinfoway.com	test-1-1766995082.071661	zoom	document	test	{"title": "Document 1", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-29T13:28:02.071661"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 07:58:02.071661+00	low	neutral	f	f	f	Test document 1	2026-01-02 12:58:02.091847+00	\N
376b7a40-ebae-4270-844c-d4d7894edd85	vaibhav.srivastava@jaiinfoway.com	test-2-1767250682.071661	zoom	message	test	{"text": "Test message 2", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 06:58:02.071661+00	low	neutral	f	f	f	Test message 2	2026-01-02 12:58:02.094449+00	\N
038b4d71-624d-42d5-8347-482e0c395c94	vaibhav.srivastava@jaiinfoway.com	test-3-1767268682.071661	zoom	meeting	test	{"title": "Meeting 3", "end_time": "2026-01-01T18:28:02.071661", "start_time": "2026-01-01T17:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 11:58:02.071661+00	high	neutral	f	f	f	Test meeting 3	2026-01-02 12:58:02.096612+00	\N
84dd7d53-4f1b-412a-830c-ff398d5484f1	vaibhav.srivastava@jaiinfoway.com	test-4-1767124682.071661	zoom	meeting	test	{"title": "Meeting 4", "end_time": "2025-12-31T02:28:02.071661", "start_time": "2025-12-31T01:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 19:58:02.071661+00	low	neutral	f	f	f	Test meeting 4	2026-01-02 12:58:02.099471+00	\N
f5f4639a-9649-4548-84ec-c18b7ff15134	vaibhav.srivastava@jaiinfoway.com	test-5-1767070682.071661	slack	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 5", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 04:58:02.071661+00	normal	neutral	f	f	f	Test email 5	2026-01-02 12:58:02.102949+00	\N
70beeb21-8e1e-46f4-bebf-4ea298a52f56	vaibhav.srivastava@jaiinfoway.com	test-6-1766966282.071661	gmail	document	test	{"title": "Document 6", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-29T05:28:02.071661"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 23:58:02.071661+00	urgent	neutral	f	f	f	Test document 6	2026-01-02 12:58:02.1058+00	\N
edaf52d5-ef38-495e-9de9-c3ff8652f066	vaibhav.srivastava@jaiinfoway.com	test-7-1766883482.071661	gmail	task	test	{"title": "Task 7", "status": "in_progress", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-04T18:28:02.071661", "priority": "high"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 00:58:02.071661+00	high	neutral	f	f	f	Test task 7	2026-01-02 12:58:02.108463+00	\N
593d9800-33b6-4264-97e1-c3791d559b15	vaibhav.srivastava@jaiinfoway.com	test-8-1766757482.071661	slack	meeting	test	{"title": "Meeting 8", "end_time": "2025-12-26T20:28:02.071661", "start_time": "2025-12-26T19:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 13:58:02.071661+00	urgent	neutral	f	f	f	Test meeting 8	2026-01-02 12:58:02.111977+00	\N
0cf4f141-d4c4-465b-9884-e6b1e7cecbdb	vaibhav.srivastava@jaiinfoway.com	test-9-1767236282.071661	slack	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 9", "priority": "high", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 02:58:02.071661+00	high	neutral	f	f	f	Test email 9	2026-01-02 12:58:02.11513+00	\N
85644689-083b-45ba-bb69-82c43d89243a	vaibhav.srivastava@jaiinfoway.com	test-10-1766944682.071661	gmail	document	test	{"title": "Document 10", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-28T23:28:02.071661"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 17:58:02.071661+00	normal	neutral	f	f	f	Test document 10	2026-01-02 12:58:02.118462+00	\N
2f2227dd-a5e1-47a6-8de4-1fc09bb686c0	vaibhav.srivastava@jaiinfoway.com	test-11-1767351482.071661	zoom	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 11", "priority": "urgent", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 10:58:02.071661+00	urgent	neutral	f	f	f	Test email 11	2026-01-02 12:58:02.121731+00	\N
28a37a47-8360-4a86-a83d-33c284aca764	vaibhav.srivastava@jaiinfoway.com	test-12-1766991482.071661	clickup	task	test	{"title": "Task 12", "status": "done", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-06T18:28:02.071661", "priority": "normal"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 06:58:02.071661+00	normal	neutral	f	f	f	Test task 12	2026-01-02 12:58:02.124566+00	\N
10b07a97-0981-481c-8697-7c11f59c199d	vaibhav.srivastava@jaiinfoway.com	test-13-1766815082.071661	clickup	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 13", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 05:58:02.071661+00	normal	neutral	f	f	f	Test email 13	2026-01-02 12:58:02.127589+00	\N
a854d92a-a446-4da1-a417-3de2eca600fc	vaibhav.srivastava@jaiinfoway.com	test-14-1766923082.071661	gmail	task	test	{"title": "Task 14", "status": "done", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-15T18:28:02.071661", "priority": "low"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 11:58:02.071661+00	low	neutral	f	f	f	Test task 14	2026-01-02 12:58:02.129951+00	\N
ea77e9bd-648a-442d-a8ce-fedcea6d53f2	vaibhav.srivastava@jaiinfoway.com	test-15-1766951882.071661	zoho	meeting	test	{"title": "Meeting 15", "end_time": "2025-12-29T02:28:02.071661", "start_time": "2025-12-29T01:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 19:58:02.071661+00	low	neutral	f	f	f	Test meeting 15	2026-01-02 12:58:02.132222+00	\N
8abb60e7-8f33-461b-aeff-9690aa74a01a	vaibhav.srivastava@jaiinfoway.com	test-16-1766851082.071661	zoho	task	test	{"title": "Task 16", "status": "done", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-10T18:28:02.071661", "priority": "low"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 15:58:02.071661+00	low	neutral	f	f	f	Test task 16	2026-01-02 12:58:02.136038+00	\N
d294a06a-f29b-4a45-b511-c5fcb1c6f099	vaibhav.srivastava@jaiinfoway.com	test-17-1767351482.071661	slack	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 17", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 10:58:02.071661+00	normal	neutral	f	f	f	Test email 17	2026-01-02 12:58:02.138454+00	\N
faadbd31-3f4d-4278-959e-3db9baf3ce74	vaibhav.srivastava@jaiinfoway.com	test-18-1766840282.071661	gmail	task	test	{"title": "Task 18", "status": "done", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-06T18:28:02.071661", "priority": "high"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 12:58:02.071661+00	high	neutral	f	f	f	Test task 18	2026-01-02 12:58:02.140923+00	\N
7caa2a95-b7ec-4ecc-af0a-f9255a32e0aa	vaibhav.srivastava@jaiinfoway.com	test-19-1766771882.071661	clickup	meeting	test	{"title": "Meeting 19", "end_time": "2025-12-27T00:28:02.071661", "start_time": "2025-12-26T23:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 17:58:02.071661+00	high	neutral	f	f	f	Test meeting 19	2026-01-02 12:58:02.143081+00	\N
9a87e81f-8c79-452e-acb6-b619a0b1b8a8	vaibhav.srivastava@jaiinfoway.com	test-21-1767239882.071661	zoom	task	test	{"title": "Task 21", "status": "to_do", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-10T18:28:02.071661", "priority": "normal"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 03:58:02.071661+00	normal	neutral	f	f	f	Test task 21	2026-01-02 12:58:02.147304+00	\N
c519468f-5131-431e-bbcf-d878ba55837c	vaibhav.srivastava@jaiinfoway.com	test-22-1766894282.071661	zoho	meeting	test	{"title": "Meeting 22", "end_time": "2025-12-28T10:28:02.071661", "start_time": "2025-12-28T09:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 03:58:02.071661+00	low	neutral	f	f	f	Test meeting 22	2026-01-02 12:58:02.150189+00	\N
be220dbe-9ca6-4098-b900-b853c960689b	vaibhav.srivastava@jaiinfoway.com	test-23-1767045482.071661	zoom	document	test	{"title": "Document 23", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-30T03:28:02.071661"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 21:58:02.071661+00	urgent	neutral	f	f	f	Test document 23	2026-01-02 12:58:02.152349+00	\N
80469105-6c1b-48ea-81e0-1ee80999694a	vaibhav.srivastava@jaiinfoway.com	test-24-1767344282.071661	gmail	task	test	{"title": "Task 24", "status": "in_progress", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-11T18:28:02.071661", "priority": "urgent"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 08:58:02.071661+00	urgent	neutral	f	f	f	Test task 24	2026-01-02 12:58:02.155252+00	\N
ec738d18-a3f2-456c-80d1-ef85477a54f1	vaibhav.srivastava@jaiinfoway.com	test-25-1766966282.071661	zoom	meeting	test	{"title": "Meeting 25", "end_time": "2025-12-29T06:28:02.071661", "start_time": "2025-12-29T05:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 23:58:02.071661+00	urgent	neutral	f	f	f	Test meeting 25	2026-01-02 12:58:02.157396+00	\N
60361cfc-06c7-4882-9b16-033ae829ac6e	vaibhav.srivastava@jaiinfoway.com	test-26-1766926682.071661	gmail	message	test	{"text": "Test message 26", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 12:58:02.071661+00	normal	neutral	f	f	f	Test message 26	2026-01-02 12:58:02.159482+00	\N
cfdb7901-fe76-4430-8447-a6fb76804cf8	vaibhav.srivastava@jaiinfoway.com	test-27-1767315482.071661	zoho	task	test	{"title": "Task 27", "status": "to_do", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-16T18:28:02.071661", "priority": "high"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-02 00:58:02.071661+00	high	neutral	f	f	f	Test task 27	2026-01-02 12:58:02.161774+00	\N
ed0c129a-f0da-4a18-8578-57eb05f76ebc	vaibhav.srivastava@jaiinfoway.com	test-28-1766861882.071661	zoho	task	test	{"title": "Task 28", "status": "to_do", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-10T18:28:02.071661", "priority": "high"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 18:58:02.071661+00	high	neutral	f	f	f	Test task 28	2026-01-02 12:58:02.164254+00	\N
5f04cce7-1acf-4945-93f4-99dea5d4c083	vaibhav.srivastava@jaiinfoway.com	test-29-1767229082.071661	zoho	message	test	{"text": "Test message 29", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 00:58:02.071661+00	low	neutral	f	f	f	Test message 29	2026-01-02 12:58:02.166156+00	\N
f255f537-945c-43a8-9c17-44c1f5c4ee7f	vaibhav.srivastava@jaiinfoway.com	test-30-1766764682.071661	clickup	message	test	{"text": "Test message 30", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-26 15:58:02.071661+00	low	neutral	f	f	f	Test message 30	2026-01-02 12:58:02.168182+00	\N
b96797eb-9c3e-4a61-bb69-5b77e1727fdd	vaibhav.srivastava@jaiinfoway.com	test-31-1766933882.071661	zoho	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 31", "priority": "high", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 14:58:02.071661+00	high	neutral	f	f	f	Test email 31	2026-01-02 12:58:02.170719+00	\N
9ce20cc7-a497-4617-87b2-23292521bf3f	vaibhav.srivastava@jaiinfoway.com	test-32-1767070682.071661	zoho	message	test	{"text": "Test message 32", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 04:58:02.071661+00	low	neutral	f	f	f	Test message 32	2026-01-02 12:58:02.172592+00	\N
e599e0d5-77d6-4f2a-8217-8052d9f0234e	vaibhav.srivastava@jaiinfoway.com	test-33-1766926682.071661	gmail	task	test	{"title": "Task 33", "status": "to_do", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-09T18:28:02.071661", "priority": "normal"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 12:58:02.071661+00	normal	neutral	f	f	f	Test task 33	2026-01-02 12:58:02.174778+00	\N
0c836419-eaee-4adb-ad37-9f5d3d795e66	vaibhav.srivastava@jaiinfoway.com	test-34-1767135482.071661	zoho	meeting	test	{"title": "Meeting 34", "end_time": "2025-12-31T05:28:02.071661", "start_time": "2025-12-31T04:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 22:58:02.071661+00	urgent	neutral	f	f	f	Test meeting 34	2026-01-02 12:58:02.177355+00	\N
064c6418-bc58-4c24-a9d9-89e342fcf787	vaibhav.srivastava@jaiinfoway.com	test-35-1767149882.071661	slack	meeting	test	{"title": "Meeting 35", "end_time": "2025-12-31T09:28:02.071661", "start_time": "2025-12-31T08:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 02:58:02.071661+00	high	neutral	f	f	f	Test meeting 35	2026-01-02 12:58:02.179815+00	\N
58f58072-4e05-4263-af14-172dc9240fae	vaibhav.srivastava@jaiinfoway.com	test-36-1767160682.071661	clickup	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 36", "priority": "low", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 05:58:02.071661+00	low	neutral	f	f	f	Test email 36	2026-01-02 12:58:02.182042+00	\N
c5ae15aa-bfbf-42a9-a6f4-654508cd383e	vaibhav.srivastava@jaiinfoway.com	test-37-1767290282.071661	slack	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 37", "priority": "urgent", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2026-01-01 17:58:02.071661+00	urgent	neutral	f	f	f	Test email 37	2026-01-02 12:58:02.184395+00	\N
bdd77208-c911-4b22-a515-1fe867b2bbc7	vaibhav.srivastava@jaiinfoway.com	test-38-1767182282.071661	clickup	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 38", "priority": "high", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 11:58:02.071661+00	high	neutral	f	f	f	Test email 38	2026-01-02 12:58:02.186296+00	\N
db7c5c14-a9a6-40cc-9d4f-5dcfde4688dd	vaibhav.srivastava@jaiinfoway.com	test-39-1766915882.071661	zoom	message	test	{"text": "Test message 39", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 09:58:02.071661+00	low	neutral	f	f	f	Test message 39	2026-01-02 12:58:02.188499+00	\N
6ada3e2e-c529-47b9-8257-e9692816f51a	vaibhav.srivastava@jaiinfoway.com	test-40-1767193082.071661	gmail	message	test	{"text": "Test message 40", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-31 14:58:02.071661+00	low	neutral	f	f	f	Test message 40	2026-01-02 12:58:02.190952+00	\N
55e93450-6acc-48b1-ba40-e70fb70fecc2	vaibhav.srivastava@jaiinfoway.com	test-41-1766797082.071661	slack	message	test	{"text": "Test message 41", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 00:58:02.071661+00	high	neutral	f	f	f	Test message 41	2026-01-02 12:58:02.193375+00	\N
d58992a2-b1de-436f-97c3-fab0322c0090	vaibhav.srivastava@jaiinfoway.com	test-42-1766825882.071661	clickup	message	test	{"text": "Test message 42", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 08:58:02.071661+00	normal	neutral	f	f	f	Test message 42	2026-01-02 12:58:02.195813+00	\N
0408789d-636b-4683-8632-e01cc502ed3f	vaibhav.srivastava@jaiinfoway.com	test-43-1766894282.071661	slack	meeting	test	{"title": "Meeting 43", "end_time": "2025-12-28T10:28:02.071661", "start_time": "2025-12-28T09:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 03:58:02.071661+00	high	neutral	f	f	f	Test meeting 43	2026-01-02 12:58:02.198494+00	\N
8fef06f8-6ccb-4105-8d94-f8a81ac3e7ce	vaibhav.srivastava@jaiinfoway.com	test-44-1766951882.071661	zoom	meeting	test	{"title": "Meeting 44", "end_time": "2025-12-29T02:28:02.071661", "start_time": "2025-12-29T01:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 19:58:02.071661+00	urgent	neutral	f	f	f	Test meeting 44	2026-01-02 12:58:02.200722+00	\N
aef44d89-9399-49e3-8c1d-790db22060fc	vaibhav.srivastava@jaiinfoway.com	test-45-1766912282.071661	gmail	task	test	{"title": "Task 45", "status": "in_progress", "project": "Test Project", "assignee": {"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}, "due_date": "2026-01-14T18:28:02.071661", "priority": "low"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-28 08:58:02.071661+00	low	neutral	f	f	f	Test task 45	2026-01-02 12:58:02.203881+00	\N
44171f66-7759-416a-b73c-be465c084bc1	vaibhav.srivastava@jaiinfoway.com	test-46-1766865482.071661	clickup	message	test	{"text": "Test message 46", "user": {"id": "U123", "name": "Alice"}, "channel": "#engineering", "mentions": ["@bob"]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-27 19:58:02.071661+00	high	neutral	f	f	f	Test message 46	2026-01-02 12:58:02.206284+00	\N
09ed4faf-3a57-4062-a56c-07fbe66affcc	vaibhav.srivastava@jaiinfoway.com	test-47-1766980682.071661	zoom	meeting	test	{"title": "Meeting 47", "end_time": "2025-12-29T10:28:02.071661", "start_time": "2025-12-29T09:28:02.071661", "participants": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}]}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 03:58:02.071661+00	normal	neutral	f	f	f	Test meeting 47	2026-01-02 12:58:02.208408+00	\N
c2b4b563-816b-4c22-bf95-3b00cd984847	vaibhav.srivastava@jaiinfoway.com	test-48-1767023882.071661	zoho	email	test	{"to": [{"name": "vaibhav.srivastava@jaiinfoway.com", "email": "vaibhav.srivastava@jaiinfoway.com"}], "from": {"name": "John Doe", "email": "john@example.com"}, "subject": "Test Email 48", "priority": "normal", "body_preview": "This is a test email for dashboard visualization"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-29 15:58:02.071661+00	normal	neutral	f	f	f	Test email 48	2026-01-02 12:58:02.211633+00	\N
932d9566-04b0-458f-9224-7f81c8d8ebaa	vaibhav.srivastava@jaiinfoway.com	test-49-1767085082.071661	slack	document	test	{"title": "Document 49", "author": "Carol", "file_type": "pdf", "created_date": "2025-12-30T14:28:02.071661"}	{"people": [{"name": "Alice Johnson", "email": "alice@example.com"}, {"name": "Bob Smith", "email": "bob@example.com"}]}	2025-12-30 08:58:02.071661+00	high	neutral	f	f	f	Test document 49	2026-01-02 12:58:02.214007+00	\N
a122eea8-3914-4eb1-a1a1-4205b99d0797	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767360205332119000	zoho	email	communication	{"labels": [], "sender": "notifications@tasks.clickup.com", "is_read": false, "snippet": "VK Assigned to vishal kumar by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Deploy A/B Testing Framework complete View task Replies to this email will be added as comments © 2026 ClickUp | San Diego, CA Change email settings", "subject": "Deploy A/B Testing Framework", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:23:25.325+00	normal	neutral	f	f	f	Deploy A/B Testing Framework VK Assigned to vishal kumar by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Deploy A/B Testing Framework complete View task Replies to this email will be added as comments © 2026 ClickUp | San Diego, CA Change email settings notifications@tasks.clickup.com	2026-01-02 13:45:04.551598+00	\N
eab98e2a-b02a-464e-bed8-ea91081abd35	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767360201314110100	zoho	email	communication	{"labels": [], "sender": "notifications@tasks.clickup.com", "is_read": false, "snippet": "VK Assigned to vishal kumar by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Set up RAG Pipeline for multi-format document processing to do View task Replies to this email will be added as comments © 2026 ClickUp | San Diego,", "subject": "Set up RAG Pipeline for multi-format document processing", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:23:21.283+00	normal	neutral	f	f	f	Set up RAG Pipeline for multi-format document processing VK Assigned to vishal kumar by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Set up RAG Pipeline for multi-format document processing to do View task Replies to this email will be added as comments © 2026 ClickUp | San Diego, notifications@tasks.clickup.com	2026-01-02 13:45:04.551598+00	\N
0822984b-ff4b-4609-aee1-84395e90b019	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767360195120118200	zoho	email	communication	{"labels": [], "sender": "notifications@tasks.clickup.com", "is_read": false, "snippet": "VK Assigned to vishal kumar by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Build Dynamic Agent Builder for AI agents in progress View task Replies to this email will be added as comments © 2026 ClickUp | San Diego, CA Chang", "subject": "Build Dynamic Agent Builder for AI agents", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:23:15.093+00	normal	neutral	f	f	f	Build Dynamic Agent Builder for AI agents VK Assigned to vishal kumar by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Build Dynamic Agent Builder for AI agents in progress View task Replies to this email will be added as comments © 2026 ClickUp | San Diego, CA Chang notifications@tasks.clickup.com	2026-01-02 13:45:04.551598+00	\N
11aae6bb-a26b-4e38-889e-cd4f652295c7	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767360191124119001	zoho	email	communication	{"labels": [], "sender": "notifications@tasks.clickup.com", "is_read": false, "snippet": "VK Assigned to vishal kumar by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Develop Knowledge Graphs with entity extraction and Neo4j in progress View task Replies to this email will be added as comments © 2026 ClickUp | San", "subject": "Develop Knowledge Graphs with entity extraction and Neo4j", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:23:11.111+00	normal	neutral	f	f	f	Develop Knowledge Graphs with entity extraction and Neo4j VK Assigned to vishal kumar by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Develop Knowledge Graphs with entity extraction and Neo4j in progress View task Replies to this email will be added as comments © 2026 ClickUp | San notifications@tasks.clickup.com	2026-01-02 13:45:04.551598+00	\N
a7a183d5-252e-4c06-a450-060b1cfe100c	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767360089803119000	zoho	email	communication	{"labels": [], "sender": "notifications@tasks.clickup.com", "is_read": false, "snippet": "VK Task closed by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Integrate 20+ MCP services (GitHub, Slack, Jira, etc.) in progress complete View task Replies to this email will be added as comments © 2026 ClickUp | San Diego,", "subject": "Integrate 20+ MCP services (GitHub, Slack, Jira, etc.)", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:21:29.795+00	normal	neutral	f	f	f	Integrate 20+ MCP services (GitHub, Slack, Jira, etc.) VK Task closed by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Integrate 20+ MCP services (GitHub, Slack, Jira, etc.) in progress complete View task Replies to this email will be added as comments © 2026 ClickUp | San Diego, notifications@tasks.clickup.com	2026-01-02 13:45:04.551598+00	\N
649f27bf-d758-4a38-8732-2be7cea7d9b7	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767360083535119000	zoho	email	communication	{"labels": [], "sender": "notifications@tasks.clickup.com", "is_read": false, "snippet": "VK Status has been changed by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Establish Observability &amp; Monitoring (Sentry, session replay) in progress to do View task Replies to this email will be added as comments © 2026 ", "subject": "Establish Observability & Monitoring (Sentry, session replay)", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:21:23.526+00	normal	neutral	f	f	f	Establish Observability & Monitoring (Sentry, session replay) VK Status has been changed by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Establish Observability &amp; Monitoring (Sentry, session replay) in progress to do View task Replies to this email will be added as comments © 2026  notifications@tasks.clickup.com	2026-01-02 13:45:04.551598+00	\N
20e11b6a-b196-4e79-9e74-52093e7f1282	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767360081430118200	zoho	email	communication	{"labels": [], "sender": "notifications@tasks.clickup.com", "is_read": false, "snippet": "VK Task closed by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Deploy A/B Testing Framework in progress complete View task Replies to this email will be added as comments © 2026 ClickUp | San Diego, CA Change email settings", "subject": "Deploy A/B Testing Framework", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:21:21.401+00	normal	neutral	f	f	f	Deploy A/B Testing Framework VK Task closed by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Deploy A/B Testing Framework in progress complete View task Replies to this email will be added as comments © 2026 ClickUp | San Diego, CA Change email settings notifications@tasks.clickup.com	2026-01-02 13:45:04.551598+00	\N
7ce29131-64cf-466d-a58e-0d4c496b92b3	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767360079484119000	zoho	email	communication	{"labels": [], "sender": "notifications@tasks.clickup.com", "is_read": false, "snippet": "VK Status has been changed by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Set up RAG Pipeline for multi-format document processing in progress to do View task Replies to this email will be added as comments © 2026 ClickUp |", "subject": "Set up RAG Pipeline for multi-format document processing", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:21:19.474+00	normal	neutral	f	f	f	Set up RAG Pipeline for multi-format document processing VK Status has been changed by vishal kumar Team Space &gt; Intellibooks Studio - Project Management Set up RAG Pipeline for multi-format document processing in progress to do View task Replies to this email will be added as comments © 2026 ClickUp | notifications@tasks.clickup.com	2026-01-02 13:45:04.551598+00	\N
fc301bcb-8677-4045-b56d-be23fd4fadb9	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767355059082110100	zoho	email	communication	{"labels": [], "sender": "noreply@md.getsentry.com", "is_read": false, "snippet": "Set up in Slack 2 new alerts from javascript-nextjs Jan. 2, 2026, 5:22 p.m. IST to Jan. 2, 2026, 5:25 p.m. IST Mute this alert This email was triggered by Send a notification for high priority issues Issue error Error /_error ./​apps/​ui/​app/​compo", "subject": "JAVASCRIPT-NEXTJS-Y - 2 new alerts since Jan. 2, 2026, 5:22 p.m. IST", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 11:57:39.058+00	normal	neutral	f	f	f	JAVASCRIPT-NEXTJS-Y - 2 new alerts since Jan. 2, 2026, 5:22 p.m. IST Set up in Slack 2 new alerts from javascript-nextjs Jan. 2, 2026, 5:22 p.m. IST to Jan. 2, 2026, 5:25 p.m. IST Mute this alert This email was triggered by Send a notification for high priority issues Issue error Error /_error ./​apps/​ui/​app/​compo noreply@md.getsentry.com	2026-01-02 13:45:04.551598+00	\N
641b00c4-4ce2-4a98-9e8c-25ddec62c9fc	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767351125393119000	zoho	email	communication	{"labels": [], "sender": "noreply@md.getsentry.com", "is_read": false, "snippet": "Set up in Slack View on Sentry New issue We notified recently active members in the javascript-nextjs project of this issue Issue Error EPIPE: broken pipe, write ID: a77e7c56f0cf4a03b771047c98a887c3 Jan. 2, 2026, 4:15:55 p.m. IST Project javascript-", "subject": "JAVASCRIPT-NEXTJS-W - Error: EPIPE: broken pipe, write", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 10:52:05.381+00	normal	neutral	f	f	f	JAVASCRIPT-NEXTJS-W - Error: EPIPE: broken pipe, write Set up in Slack View on Sentry New issue We notified recently active members in the javascript-nextjs project of this issue Issue Error EPIPE: broken pipe, write ID: a77e7c56f0cf4a03b771047c98a887c3 Jan. 2, 2026, 4:15:55 p.m. IST Project javascript- noreply@md.getsentry.com	2026-01-02 13:45:04.551598+00	\N
5e11894c-0d9b-4ed0-8f80-fe838e7e14e2	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b73d29bbe75246	gmail	email	communication	{"labels": ["INBOX"], "sender": "My Application <notifications@accounts.dev>", "is_read": true, "snippet": "Your My Application verification code My Application Verification code Enter the following verification code when prompted: 678490 To protect your account, do not share this code. Didn&#39;t request", "subject": "[Development] 678490 is your verification code", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 04:22:19+00	normal	neutral	f	f	f	[Development] 678490 is your verification code Your My Application verification code My Application Verification code Enter the following verification code when prompted: 678490 To protect your account, do not share this code. Didn&#39;t request My Application <notifications@accounts.dev>	2026-01-02 13:45:04.551598+00	\N
b8489077-1eb0-49fb-8bd1-033ae7a8e89a	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7366f3adbbd79	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Paytm Travel <mail@info.paytm.com>", "is_read": false, "snippet": "Just kidding - watch your 2025 travel recap now! #Paytmkaro Paytm Travel Paytm Travel - Bus Tickets Paytm Travel - Train Tickets Flight Bus Train Hotel Follow Us Facebook Twitter Instagram Instagram", "subject": "Don’t open this until 2026. 🛑😜", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 02:24:44+00	normal	neutral	f	f	f	Don’t open this until 2026. 🛑😜 Just kidding - watch your 2025 travel recap now! #Paytmkaro Paytm Travel Paytm Travel - Bus Tickets Paytm Travel - Train Tickets Flight Bus Train Hotel Follow Us Facebook Twitter Instagram Instagram Paytm Travel <mail@info.paytm.com>	2026-01-02 13:45:04.551598+00	\N
f14eefbd-e574-4320-a63a-fa11923f1a49	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b732bba1021f43	gmail	email	communication	{"labels": ["IMPORTANT", "INBOX"], "sender": "My Application <noreply@accounts.dev>", "is_read": true, "snippet": "New sign in to your account My Application New sign in to your account A new device just signed in to your My Application account. If you don&#39;t recognize this device, please check your account for", "subject": "[Development] New device signed in to your My Application account", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 01:20:03+00	high	neutral	f	f	f	[Development] New device signed in to your My Application account New sign in to your account My Application New sign in to your account A new device just signed in to your My Application account. If you don&#39;t recognize this device, please check your account for My Application <noreply@accounts.dev>	2026-01-02 13:45:04.551598+00	\N
da75eb81-d20d-4825-8b32-0cb268f59abd	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b71492a02ae7ba	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "TCS iON <info.tcsionhub@tcsion.com>", "is_read": false, "snippet": "Don&#39;t miss your chance to get noticed by top recruiters www.tcsion.com Apply now- https://iur.ls/TCS_iON_NQT Warm regards, TCS iON To Unsubscribe Click here To Forward Click here", "subject": "Last few days for TCS iON NQT – Secure your spot now!", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-30 16:32:58+00	normal	neutral	f	f	f	Last few days for TCS iON NQT – Secure your spot now! Don&#39;t miss your chance to get noticed by top recruiters www.tcsion.com Apply now- https://iur.ls/TCS_iON_NQT Warm regards, TCS iON To Unsubscribe Click here To Forward Click here TCS iON <info.tcsionhub@tcsion.com>	2026-01-02 13:45:04.551598+00	\N
3100a8ad-6be5-486f-b263-b20198d68fee	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7012f74d231aa	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Google <no-reply@accounts.google.com>", "is_read": false, "snippet": "This is a copy of a security alert sent to vishal2002kumartxls@gmail.com. darkidentity2002@gmail.com is the recovery email for this account. If you don&#39;t recognize this account, remove it. A new", "subject": "Security alert for vishal2002kumartxls@gmail.com", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-30 10:54:07+00	normal	neutral	f	f	f	Security alert for vishal2002kumartxls@gmail.com This is a copy of a security alert sent to vishal2002kumartxls@gmail.com. darkidentity2002@gmail.com is the recovery email for this account. If you don&#39;t recognize this account, remove it. A new Google <no-reply@accounts.google.com>	2026-01-02 13:45:04.551598+00	\N
b1f9c984-0b26-4d91-bfb9-df780b3c88e6	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b6fb67cc8909c0	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Internshala Jobs <student@updates.internshala.com>", "is_read": false, "snippet": "Apply now ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏", "subject": "Update: Vishal, your application status update is here", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-30 09:13:08+00	normal	neutral	f	f	f	Update: Vishal, your application status update is here Apply now ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ Internshala Jobs <student@updates.internshala.com>	2026-01-02 13:45:04.551598+00	\N
3a8b779c-d998-4806-882f-7996fdc94471	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b6fa3343eaec6b	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Internshala Jobs <student@updates.internshala.com>", "is_read": false, "snippet": "Apply now ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏", "subject": "Update: Vishal, your application status update is here", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-30 08:52:03+00	normal	neutral	f	f	f	Update: Vishal, your application status update is here Apply now ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ Internshala Jobs <student@updates.internshala.com>	2026-01-02 13:45:04.551598+00	\N
ecb1c83c-1392-47a0-a0f4-6dfde1b5d730	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b70820d296ef3e	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Kaggle <noreply@kaggle.com>", "is_read": false, "snippet": "Hi vishalkumarlksdjfsd, You&#39;re now part of the world&#39;s largest data science community. Welcome, we&#39;re glad you&#39;re here! Whether you&#39;re new to machine learning or a renowned expert,", "subject": "You’re officially a Kaggler. Now what?", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-30 04:55:29+00	normal	neutral	f	f	f	You’re officially a Kaggler. Now what? Hi vishalkumarlksdjfsd, You&#39;re now part of the world&#39;s largest data science community. Welcome, we&#39;re glad you&#39;re here! Whether you&#39;re new to machine learning or a renowned expert, Kaggle <noreply@kaggle.com>	2026-01-02 13:45:04.551598+00	\N
e76013f2-8fca-4c94-a8d3-05e4aaf9f26b	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b83f779f2e5c6a	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Internshala Jobs <student@mail.internshala.com>", "is_read": false, "snippet": "tap to know more. ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏", "subject": "⚠️ ATTENTION: Your resume isn't reaching pharma interviews", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-03 07:36:30+00	normal	neutral	f	f	f	⚠️ ATTENTION: Your resume isn't reaching pharma interviews tap to know more. ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ Internshala Jobs <student@mail.internshala.com>	2026-01-05 10:46:06.507994+00	\N
6f6521d2-e7eb-4fe0-b979-71236646f362	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b832969e15abea	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Deepgram <devs@learn.deepgram.com>", "is_read": false, "snippet": "Go beyond transcription with our Speech Intelligence features. Check them out... deepgram-101014 Go beyond transcription... Speech Intelligence Features Hi Vishal, With Deepgram&#39;s speech-to-text", "subject": "Speech Intelligence features to try next... ", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 19:51:27+00	normal	neutral	f	f	f	Speech Intelligence features to try next...  Go beyond transcription with our Speech Intelligence features. Check them out... deepgram-101014 Go beyond transcription... Speech Intelligence Features Hi Vishal, With Deepgram&#39;s speech-to-text Deepgram <devs@learn.deepgram.com>	2026-01-05 10:46:06.507994+00	\N
42993d6f-ed94-4507-ac06-805261d92610	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b80bc0270eac4e	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Duolingo <hello@duolingo.com>", "is_read": false, "snippet": "It&#39;s been 17 days since your last lesson… ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌", "subject": "Duo’s waiting for a charming learner… 🌹", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 16:32:43+00	normal	neutral	f	f	f	Duo’s waiting for a charming learner… 🌹 It&#39;s been 17 days since your last lesson… ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ Duolingo <hello@duolingo.com>	2026-01-05 10:46:06.507994+00	\N
a20fcd25-640b-41bb-883c-d2c96600ea7f	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7f332f5069536	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Myntra <updates@myntra.com>", "is_read": false, "snippet": "Gear Up &amp; Own Your Goals 🏋️️ *T&amp;C Apply. Offers on Myntra marketplace are brought to you by participating seller/s at their discretion and may be revoked or suspended by them at any time. If", "subject": "2026 Fitness Kickstart 💪🔥", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 14:53:39+00	normal	neutral	f	f	f	2026 Fitness Kickstart 💪🔥 Gear Up &amp; Own Your Goals 🏋️️ *T&amp;C Apply. Offers on Myntra marketplace are brought to you by participating seller/s at their discretion and may be revoked or suspended by them at any time. If Myntra <updates@myntra.com>	2026-01-05 10:46:06.507994+00	\N
47572678-e550-44a0-82cb-259aa157df00	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767362877219110800	zoho	email	communication	{"labels": [], "sender": "no-reply-zNao8j8sqW1mxrB7q7Zm6I1L@slack.com", "is_read": false, "snippet": "Trouble getting into Slack? We can help with that.Looks like you tried signing into Slack, but weren’t able to. Here’s a fresh, one-time link to securely get you into the workspace you signed into most recently:MarketeqLast log in Oct 14, 2025Sign i", "subject": "Trying to sign in to Slack? Use this password-free link.", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 14:07:57.103+00	normal	neutral	f	f	f	Trying to sign in to Slack? Use this password-free link. Trouble getting into Slack? We can help with that.Looks like you tried signing into Slack, but weren’t able to. Here’s a fresh, one-time link to securely get you into the workspace you signed into most recently:MarketeqLast log in Oct 14, 2025Sign i no-reply-zNao8j8sqW1mxrB7q7Zm6I1L@slack.com	2026-01-05 10:46:06.507994+00	\N
25e6a7c2-bc02-4562-a811-6941fb23174f	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767348530449125600	zoho	email	communication	{"labels": [], "sender": "no-reply-7y6W4bHPawfHroxjrMrrJOw1@slack.com", "is_read": false, "snippet": "Welcome to your new workspace!Here are the details for your new Slack workspace, Petlinx.PPetlinxpetlinxworkspace.slack.comOpen SlackSetting up your workspaceIf you’ve used Slack before and have the basics down pat, here are a few ways to get even m", "subject": "Petlinx on Slack: New Account Details", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 10:08:50.402+00	normal	neutral	f	f	f	Petlinx on Slack: New Account Details Welcome to your new workspace!Here are the details for your new Slack workspace, Petlinx.PPetlinxpetlinxworkspace.slack.comOpen SlackSetting up your workspaceIf you’ve used Slack before and have the basics down pat, here are a few ways to get even m no-reply-7y6W4bHPawfHroxjrMrrJOw1@slack.com	2026-01-05 10:46:06.507994+00	\N
578d04bf-0f3f-4282-b453-60538a01f6b3	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767013727.184509	slack	message	communication	{"sender": "U07RVGSS5N0", "channel": "mcp", "content": "<@U07RVGSS5N0> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-29 13:08:47.184509+00	normal	neutral	f	f	f	<@U07RVGSS5N0> has joined the channel U07RVGSS5N0	2026-01-02 13:45:04.551598+00	\N
8cb655c9-a5cb-48b7-be70-63de08e2c5ac	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767602129904125600	zoho	email	communication	{"labels": [], "sender": "petlinx@app.petlinx.com", "is_read": false, "snippet": "Dear Kitty Just a friendly reminder of your daycare booking on 01/06/2026, in our Group 1 group. We look forward to seeing you then. Regards,The team.", "subject": "Daycare Reminder", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-05 08:35:29.901+00	normal	neutral	f	f	f	Daycare Reminder Dear Kitty Just a friendly reminder of your daycare booking on 01/06/2026, in our Group 1 group. We look forward to seeing you then. Regards,The team. petlinx@app.petlinx.com	2026-01-05 09:56:55.988527+00	\N
f396c8f4-557a-4496-9f2d-9116208bd737	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767602126269110800	zoho	email	communication	{"labels": [], "sender": "petlinx@app.petlinx.com", "is_read": false, "snippet": "Dear Kitty Just a friendly reminder that your next appointment with us is on 01/06/2026 at 11:00:00 AM, with . We look forward to seeing you then! Regards,The team at Jaiinfoway", "subject": "Groom Booking Reminder", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-05 08:35:26.256+00	normal	neutral	f	f	f	Groom Booking Reminder Dear Kitty Just a friendly reminder that your next appointment with us is on 01/06/2026 at 11:00:00 AM, with . We look forward to seeing you then! Regards,The team at Jaiinfoway petlinx@app.petlinx.com	2026-01-05 09:56:55.988527+00	\N
c47b370c-9e88-4ea9-8262-86ce4e51d6fb	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767602121524118200	zoho	email	communication	{"labels": [], "sender": "petlinx@app.petlinx.com", "is_read": false, "snippet": "Dear Kitty Just a friendly reminder of your upcoming booking from 01/06/2026 to 01/07/2026. Our check in time is at 2:00:00 PM. We look forward to seeing you then! Regards,The team at Jaiinfoway", "subject": "Board Booking Reminder", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-05 08:35:21.512+00	normal	neutral	f	f	f	Board Booking Reminder Dear Kitty Just a friendly reminder of your upcoming booking from 01/06/2026 to 01/07/2026. Our check in time is at 2:00:00 PM. We look forward to seeing you then! Regards,The team at Jaiinfoway petlinx@app.petlinx.com	2026-01-05 09:56:55.988527+00	\N
df983f72-8916-4f08-9f45-3e45c3bc8b79	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b8a8d228e11dc1	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Paytm <no-reply@paytm.com>", "is_read": false, "snippet": "#PaytmKaro Hi Vishal Kumar Your statement for December 2025 is attached with this email. You can always download your Paytm statement in both PDF and Excel formats from Balance &amp; History on the", "subject": "Your Paytm Statement - December 2025", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-04 19:47:42+00	normal	neutral	f	f	f	Your Paytm Statement - December 2025 #PaytmKaro Hi Vishal Kumar Your statement for December 2025 is attached with this email. You can always download your Paytm statement in both PDF and Excel formats from Balance &amp; History on the Paytm <no-reply@paytm.com>	2026-01-05 09:56:55.988527+00	\N
21a71d3f-27a0-4077-a512-abd3cbc39a6e	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767348510132125600	zoho	email	communication	{"labels": [], "sender": "no-reply-M8XxN76aQv0NgvHETupkmvMt@slack.com", "is_read": false, "snippet": "Confirm your email addressYour confirmation code is below — enter it in the browser window where you’ve started signing up for Slack.POS-9JVIf you didn’t request this email, there’s nothing to worry about — you can safely ignore it.Our Blog | Polici", "subject": "Slack confirmation code: POS-9JV", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 10:08:30.111+00	normal	neutral	f	f	f	Slack confirmation code: POS-9JV Confirm your email addressYour confirmation code is below — enter it in the browser window where you’ve started signing up for Slack.POS-9JVIf you didn’t request this email, there’s nothing to worry about — you can safely ignore it.Our Blog | Polici no-reply-M8XxN76aQv0NgvHETupkmvMt@slack.com	2026-01-05 10:46:06.507994+00	\N
b2392b73-68bf-43e1-940f-0bd3d483773c	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767348476459119000	zoho	email	communication	{"labels": [], "sender": "no-reply-60PDQp7EeHindEhz6HQ2A0RT@slack.com", "is_read": false, "snippet": "Confirm your email address Here’s your confirmation code. You can copy it into the open browser window or click the link below to confirm this email address. SZY-7B6Confirm and Sign InIf you didn’t request this email, there’s nothing to worry about ", "subject": "Slack confirmation code: SZY-7B6", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 10:07:56.437+00	normal	neutral	f	f	f	Slack confirmation code: SZY-7B6 Confirm your email address Here’s your confirmation code. You can copy it into the open browser window or click the link below to confirm this email address. SZY-7B6Confirm and Sign InIf you didn’t request this email, there’s nothing to worry about  no-reply-60PDQp7EeHindEhz6HQ2A0RT@slack.com	2026-01-05 10:46:06.507994+00	\N
e4952195-1cd8-4959-9c4d-a5f558fdc9ce	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767348434440110500	zoho	email	communication	{"labels": [], "sender": "notification@slack-mail.com", "is_read": false, "snippet": "Vaibhav Srivastava is waiting for your response in Slack P Petlinx11 membersVaibhav Srivastava January 2nd at 3:37 PM Hi Join Slack To Respond You can also respond by replying to this email You received this email because you were added as an Invite", "subject": "Vaibhav Srivastava sent you a message in Slack", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 10:07:14.389+00	normal	neutral	f	f	f	Vaibhav Srivastava sent you a message in Slack Vaibhav Srivastava is waiting for your response in Slack P Petlinx11 membersVaibhav Srivastava January 2nd at 3:37 PM Hi Join Slack To Respond You can also respond by replying to this email You received this email because you were added as an Invite notification@slack-mail.com	2026-01-05 10:46:06.507994+00	\N
d733a706-a3b4-4531-b09f-e5149fb9ef29	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767348353767125600	zoho	email	communication	{"labels": [], "sender": "no-reply-T06pnL2TdstIA5QlHz0SQ0oO@slack.com", "is_read": false, "snippet": "Vaibhav Srivastava has invited you to join SlackVaibhav Srivastava added you to 2 channels in a workspace called Petlinx.Join SlackThis invitation expires in 30 days. Once you join, you can always access your team’s workspace, Petlinx, at https://pe", "subject": "Vaibhav Srivastava has invited you to work with them in Slack", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 10:05:53.729+00	normal	neutral	f	f	f	Vaibhav Srivastava has invited you to work with them in Slack Vaibhav Srivastava has invited you to join SlackVaibhav Srivastava added you to 2 channels in a workspace called Petlinx.Join SlackThis invitation expires in 30 days. Once you join, you can always access your team’s workspace, Petlinx, at https://pe no-reply-T06pnL2TdstIA5QlHz0SQ0oO@slack.com	2026-01-05 10:46:06.507994+00	\N
68996579-e839-4020-bd25-431462b1afb7	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7efee25a44b17	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Internshala Trainings <jos@mail.internshala.com>", "is_read": false, "snippet": "Internshala (Scholiverse Educare Pvt. Ltd.) 901A and 901B, Iris Tech Park, Sector - 48, Sohna Road, Gurugram Don&#39;t want learning opportunities delivered to your inbox? Unsubscribe If you&#39;d like", "subject": "Update: You have been selected", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 08:26:30+00	normal	neutral	f	f	f	Update: You have been selected Internshala (Scholiverse Educare Pvt. Ltd.) 901A and 901B, Iris Tech Park, Sector - 48, Sohna Road, Gurugram Don&#39;t want learning opportunities delivered to your inbox? Unsubscribe If you&#39;d like Internshala Trainings <jos@mail.internshala.com>	2026-01-05 10:46:06.507994+00	\N
6c709e72-969a-4199-8239-0650a8c42cae	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_zoho_1767326312108108900	zoho	email	communication	{"labels": [], "sender": "addy@jaiinfoway.com", "is_read": false, "snippet": "🌅 MORNING: Starting the Day (7:00 AM - 9:00 AM) Scenario 1: The Morning Briefing ┌─────────────────────────────────────────────────────────────────────────┐ │ 👤 EMPLOYEE: &quot;Good morning, what do I need to know today?&quot; │ ├──────────────────", "subject": "Scenario", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 03:58:32.132+00	normal	neutral	f	f	f	Scenario 🌅 MORNING: Starting the Day (7:00 AM - 9:00 AM) Scenario 1: The Morning Briefing ┌─────────────────────────────────────────────────────────────────────────┐ │ 👤 EMPLOYEE: &quot;Good morning, what do I need to know today?&quot; │ ├────────────────── addy@jaiinfoway.com	2026-01-05 10:46:06.507994+00	\N
d9f4e635-4d1c-4701-ba2e-564a4f2af915	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7d58de4bb3351	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Internshala <student@mail.internshala.com>", "is_read": false, "snippet": "Thinking about working in Germany? Join this informational webinar by MOKSH Academy to understand career opportunities, work pathways, and the German visa process. Hi Vishal, If you are exploring", "subject": "Update: Vishal, You’re shortlisted for today’s Germany Webinar", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 00:45:33+00	normal	neutral	f	f	f	Update: Vishal, You’re shortlisted for today’s Germany Webinar Thinking about working in Germany? Join this informational webinar by MOKSH Academy to understand career opportunities, work pathways, and the German visa process. Hi Vishal, If you are exploring Internshala <student@mail.internshala.com>	2026-01-02 13:45:04.551598+00	\N
04afd11a-c8a8-468f-929f-f90a39d01586	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b89888089f88ad	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "TCS iON <info.tcsionhub@tcsion.com>", "is_read": false, "snippet": "One registration. Two power packed sessions. A future proof career. www.tcsion.com Register Now - https://iur.ls/IITRoparWebinar Warm Regards, TCS iON To Unsubscribe Click here To Forward Click here", "subject": "Your gateway to Cybersecurity excellence with IIT Ropar at no cost! Limited seats available", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-04 09:33:01+00	normal	neutral	f	f	f	Your gateway to Cybersecurity excellence with IIT Ropar at no cost! Limited seats available One registration. Two power packed sessions. A future proof career. www.tcsion.com Register Now - https://iur.ls/IITRoparWebinar Warm Regards, TCS iON To Unsubscribe Click here To Forward Click here TCS iON <info.tcsionhub@tcsion.com>	2026-01-05 09:56:55.988527+00	\N
2f244cb4-ab07-4fba-a655-65105eb044d2	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7cf3f9029c275	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "GitHub <notifications@github.com>", "is_read": false, "snippet": "1 repository in your GitHub account might be affected by a security vulnerability found in qs qs&#39;s arrayLimit bypass in its bracket notation allows DoS via memory exhaustion High severity qs CVE-", "subject": "[Dark-Identity] A security advisory on qs affects at least one of your repositories", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 14:55:21+00	normal	neutral	f	f	f	[Dark-Identity] A security advisory on qs affects at least one of your repositories 1 repository in your GitHub account might be affected by a security vulnerability found in qs qs&#39;s arrayLimit bypass in its bracket notation allows DoS via memory exhaustion High severity qs CVE- GitHub <notifications@github.com>	2026-01-02 13:45:04.551598+00	\N
81371b8a-dbf2-456e-9324-62090f798793	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7a8bcb7bb21b5	gmail	email	communication	{"labels": ["INBOX"], "sender": "Google <no-reply@accounts.google.com>", "is_read": true, "snippet": "This is a copy of a security alert sent to vkv9162871357@gmail.com. darkidentity2002@gmail.com is the recovery email for this account. If you don&#39;t recognize this account, remove it. A new sign-in", "subject": "Security alert for vkv9162871357@gmail.com", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 11:42:18+00	normal	neutral	f	f	f	Security alert for vkv9162871357@gmail.com This is a copy of a security alert sent to vkv9162871357@gmail.com. darkidentity2002@gmail.com is the recovery email for this account. If you don&#39;t recognize this account, remove it. A new sign-in Google <no-reply@accounts.google.com>	2026-01-02 13:45:04.551598+00	\N
0e9f6c08-cb93-4572-896d-3497322a8025	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7a5dab989c351	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Zoom App Marketplace <noreply-marketplace@zoom.us>", "is_read": false, "snippet": "Explore Apps on Zoom App Marketplace From calendar integration to hybrid collaboration View Apps Zoom Marketplace Team twitter logo linkin logo subtract logo +1.888.799.9666 ©2025 Zoom | All Rights", "subject": "You have apps approved and ready to use with Zoom", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 10:51:55+00	normal	neutral	f	f	f	You have apps approved and ready to use with Zoom Explore Apps on Zoom App Marketplace From calendar integration to hybrid collaboration View Apps Zoom Marketplace Team twitter logo linkin logo subtract logo +1.888.799.9666 ©2025 Zoom | All Rights Zoom App Marketplace <noreply-marketplace@zoom.us>	2026-01-02 13:45:04.551598+00	\N
13c762ea-fcef-41c2-95d8-786e9852cf57	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7a5da66c688b3	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Zoom App Marketplace <noreply-marketplace@zoom.us>", "is_read": false, "snippet": "Explore Apps on Zoom App Marketplace From calendar integration to hybrid collaboration View Apps Zoom Marketplace Team twitter logo linkin logo subtract logo +1.888.799.9666 ©2025 Zoom | All Rights", "subject": "You have apps approved and ready to use with Zoom", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 10:51:55+00	normal	neutral	f	f	f	You have apps approved and ready to use with Zoom Explore Apps on Zoom App Marketplace From calendar integration to hybrid collaboration View Apps Zoom Marketplace Team twitter logo linkin logo subtract logo +1.888.799.9666 ©2025 Zoom | All Rights Zoom App Marketplace <noreply-marketplace@zoom.us>	2026-01-02 13:45:04.551598+00	\N
c1f76777-57b9-4648-bbf2-046d4c85442e	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxeup	clickup	task	work	{"title": "Set up RAG Pipeline for multi-format document processing", "sprint": null, "status": "to do", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": "vishal kumar", "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:23:13.036+00	\N	neutral	f	f	f	Set up RAG Pipeline for multi-format document processing to do	2026-01-02 13:45:04.551598+00	\N
18b0de66-a1a7-4ab1-9c1b-3d1cc3c328aa	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7a189afbd6fdf	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "TCS iON <info.tcsionhub@tcsion.com>", "is_read": false, "snippet": "Train with IIT-led learning and power your tech ambition www.tcsion.com Apply Now- 1. Cyber Security Essentials by IIT Ropar. https://iur.ls/IIT_Ropar 2. AI in FinTech Certificate Programme by TIH TIDF", "subject": "AI and cybersecurity are among the top 10 skills wanted by recruiters. Your chance to master them now!", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 09:36:31+00	normal	neutral	f	f	f	AI and cybersecurity are among the top 10 skills wanted by recruiters. Your chance to master them now! Train with IIT-led learning and power your tech ambition www.tcsion.com Apply Now- 1. Cyber Security Essentials by IIT Ropar. https://iur.ls/IIT_Ropar 2. AI in FinTech Certificate Programme by TIH TIDF TCS iON <info.tcsionhub@tcsion.com>	2026-01-02 13:45:04.551598+00	\N
1ce48b40-97b1-469c-bdec-e81209eccfb7	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7b01d54398da1	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Kaggle <noreply@kaggle.com>", "is_read": false, "snippet": "Hi Vishal Kumar, Are you here to learn data science or improve your current skills? Our hands-on courses are the fastest path to a data science career. In only a few hours, you&#39;ll gain practical", "subject": "Our free, hands-on data science courses", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 05:51:16+00	normal	neutral	f	f	f	Our free, hands-on data science courses Hi Vishal Kumar, Are you here to learn data science or improve your current skills? Our hands-on courses are the fastest path to a data science career. In only a few hours, you&#39;ll gain practical Kaggle <noreply@kaggle.com>	2026-01-02 13:45:04.551598+00	\N
bb0cc852-aad3-44fa-9745-6f8289e0e6af	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b786b264261b07	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Paytm Travel <mail@info.paytm.com>", "is_read": false, "snippet": "Happy New Year, travellers! Cheers to a year full of miles &amp; smiles 🥂 #Paytmkaro Paytm Travel Paytm Travel - Bus Tickets Paytm Travel - Train Tickets Flight Bus Train Hotel Follow Us Facebook", "subject": "Error 404: 2025 Not Found. 😜", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 01:47:26+00	normal	neutral	f	f	f	Error 404: 2025 Not Found. 😜 Happy New Year, travellers! Cheers to a year full of miles &amp; smiles 🥂 #Paytmkaro Paytm Travel Paytm Travel - Bus Tickets Paytm Travel - Train Tickets Flight Bus Train Hotel Follow Us Facebook Paytm Travel <mail@info.paytm.com>	2026-01-02 13:45:04.551598+00	\N
b60b67ce-7e04-4819-a3f2-06e2663c930f	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b75c9a20b6464a	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Toni from StackAI <toni@mail.stack-ai.com>", "is_read": false, "snippet": "Wishing you a joyous 2026. ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌", "subject": "Happy New Year!", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 13:31:19+00	normal	neutral	f	f	f	Happy New Year! Wishing you a joyous 2026. ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ ‌ Toni from StackAI <toni@mail.stack-ai.com>	2026-01-02 13:45:04.551598+00	\N
525fa7a4-a311-4dd3-a307-19cd91f614cc	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b746d7d38cff26	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Internshala Jobs <student@updates.internshala.com>", "is_read": false, "snippet": "Apply now ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏", "subject": "Update: Vishal, you missed your application update", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 07:10:57+00	normal	neutral	f	f	f	Update: Vishal, you missed your application update Apply now ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ ﻿ ͏ Internshala Jobs <student@updates.internshala.com>	2026-01-02 13:45:04.551598+00	\N
8eeb26b8-9f36-4de5-8c80-52aab3a4b092	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b7453a3e9d7216	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Internshala <student@mail.internshala.com>", "is_read": false, "snippet": "Thinking about working in Germany? Join this informational webinar by MOKSH Academy to understand career opportunities, work pathways, and the German visa process. Hi Vishal, If you are exploring", "subject": "Update: Vishal, You’re shortlisted for the Webinar on Working in Germany (Jan 2)", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 06:43:16+00	normal	neutral	f	f	f	Update: Vishal, You’re shortlisted for the Webinar on Working in Germany (Jan 2) Thinking about working in Germany? Join this informational webinar by MOKSH Academy to understand career opportunities, work pathways, and the German visa process. Hi Vishal, If you are exploring Internshala <student@mail.internshala.com>	2026-01-02 13:45:04.551598+00	\N
86f93efa-4c6c-40db-921b-fe9acab89d83	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b73d2fb9bfc2ae	gmail	email	communication	{"labels": ["IMPORTANT", "INBOX"], "sender": "My Application <noreply@accounts.dev>", "is_read": true, "snippet": "New sign in to your account My Application New sign in to your account A new device just signed in to your My Application account. If you don&#39;t recognize this device, please check your account for", "subject": "[Development] New device signed in to your My Application account", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 04:22:44+00	high	neutral	f	f	f	[Development] New device signed in to your My Application account New sign in to your account My Application New sign in to your account A new device just signed in to your My Application account. If you don&#39;t recognize this device, please check your account for My Application <noreply@accounts.dev>	2026-01-02 13:45:04.551598+00	\N
008c4726-74c0-405c-be1b-550fb8aa965f	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767348525.744399	slack	message	communication	{"sender": "U0A6CARR9RT", "channel": "mcp", "content": "<@U0A6CARR9RT> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 10:08:45.744399+00	normal	neutral	f	f	f	<@U0A6CARR9RT> has joined the channel U0A6CARR9RT	2026-01-02 13:45:04.551598+00	\N
9af370c2-2386-492f-879d-7d53952ef901	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767348517.889989	slack	message	communication	{"sender": "U06PPR2DU5S", "channel": "mcp", "content": "<@U06PPR2DU5S> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 10:08:37.889989+00	normal	neutral	f	f	f	<@U06PPR2DU5S> has joined the channel U06PPR2DU5S	2026-01-02 13:45:04.551598+00	\N
fa71f80c-87a3-45b7-b92d-524d68d0a665	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767183707.190989	slack	message	communication	{"sender": "U07RVGSS5N0", "channel": "mcp", "content": "added an integration to this channel: <https://petlinxworkspace.slack.com/services/B0A66NKJZ0W|NangoDevelopersOnlyNotForProduction>", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 12:21:47.190989+00	normal	neutral	f	f	f	added an integration to this channel: <https://petlinxworkspace.slack.com/services/B0A66NKJZ0W|NangoDevelopersOnlyNotForProduction> U07RVGSS5N0	2026-01-02 13:45:04.551598+00	\N
f2f08463-5239-48ff-a2e8-1dc49a9773c9	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173571.519849	slack	message	communication	{"sender": "U07RVGSS5N0", "channel": "mcp", "content": "Hi <@U0A26QDFYEB>", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:32:51.519849+00	normal	neutral	f	f	f	Hi <@U0A26QDFYEB> U07RVGSS5N0	2026-01-02 13:45:04.551598+00	\N
cbefa0fa-a9e9-4c0d-b057-dd4e9d0894d8	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173499.608149	slack	message	communication	{"sender": "U0A5UKLQYR3", "channel": "mcp", "content": "<@U0A5UKLQYR3> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:31:39.608149+00	normal	neutral	f	f	f	<@U0A5UKLQYR3> has joined the channel U0A5UKLQYR3	2026-01-02 13:45:04.551598+00	\N
d4fcaba5-8413-4737-a916-bf628f9fe9ce	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173439.210279	slack	message	communication	{"sender": "U09UT3J7P3M", "channel": "mcp", "content": "<@U09UT3J7P3M> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:30:39.210279+00	normal	neutral	f	f	f	<@U09UT3J7P3M> has joined the channel U09UT3J7P3M	2026-01-02 13:45:04.551598+00	\N
a343d3f4-6695-40f2-98ed-0de7124c735b	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173439.148349	slack	message	communication	{"sender": "U08MBHECWGM", "channel": "mcp", "content": "<@U08MBHECWGM> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:30:39.148349+00	normal	neutral	f	f	f	<@U08MBHECWGM> has joined the channel U08MBHECWGM	2026-01-02 13:45:04.551598+00	\N
a03e04e5-ff60-47c8-b370-9cae0a96766e	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173439.086639	slack	message	communication	{"sender": "U06PK4G6LUX", "channel": "mcp", "content": "<@U06PK4G6LUX> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:30:39.086639+00	normal	neutral	f	f	f	<@U06PK4G6LUX> has joined the channel U06PK4G6LUX	2026-01-02 13:45:04.551598+00	\N
04b9c3c8-1a17-4ba6-b73b-332c25c38395	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173439.024389	slack	message	communication	{"sender": "U08AGE8DBNV", "channel": "mcp", "content": "<@U08AGE8DBNV> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:30:39.024389+00	normal	neutral	f	f	f	<@U08AGE8DBNV> has joined the channel U08AGE8DBNV	2026-01-02 13:45:04.551598+00	\N
eb595a9b-57ae-467a-b7dd-ee87cf4eecf1	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173438.947589	slack	message	communication	{"sender": "U0A26QDFYEB", "channel": "mcp", "content": "<@U0A26QDFYEB> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:30:38.947589+00	normal	neutral	f	f	f	<@U0A26QDFYEB> has joined the channel U0A26QDFYEB	2026-01-02 13:45:04.551598+00	\N
b2ea51ab-245e-4ea9-b8bb-7e11ee3bc6a6	user_3746WAdU5Cv28JFRU9jnxYt5Jda	email_gmail_19b882262b40e97f	gmail	email	communication	{"labels": ["UNREAD", "INBOX"], "sender": "Myntra <updates@myntra.com>", "is_read": false, "snippet": "Spot What&#39;s Hot This Year 🔥 *T&amp;C Apply. Offers on Myntra marketplace are brought to you by participating seller/s at their discretion and may be revoked or suspended by them at any time. If you", "subject": "2026 Style Check 😍", "recipients": [], "has_attachments": false}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-04 08:31:53+00	normal	neutral	f	f	f	2026 Style Check 😍 Spot What&#39;s Hot This Year 🔥 *T&amp;C Apply. Offers on Myntra marketplace are brought to you by participating seller/s at their discretion and may be revoked or suspended by them at any time. If you Myntra <updates@myntra.com>	2026-01-05 09:56:55.988527+00	\N
433c047f-8e17-47d2-8319-58a5c65849eb	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173365.265139	slack	message	communication	{"sender": "U07RVGSS5N0", "channel": "mcp", "content": "hi", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:29:25.265139+00	normal	neutral	f	f	f	hi U07RVGSS5N0	2026-01-02 13:45:04.551598+00	\N
59f8127c-f20d-45c9-a1c2-37db1bf669ac	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767173312.399959	slack	message	communication	{"sender": "U0A61QJ0RQB", "channel": "mcp", "content": "<@U0A61QJ0RQB> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:28:32.399959+00	normal	neutral	f	f	f	<@U0A61QJ0RQB> has joined the channel U0A61QJ0RQB	2026-01-02 13:45:04.551598+00	\N
6d720bcc-5785-4cdd-a74a-7293c9225a72	user_3746WAdU5Cv28JFRU9jnxYt5Jda	message_slack_1767172976.271679	slack	message	communication	{"sender": "U0A69H9EAL9", "channel": "mcp", "content": "<@U0A69H9EAL9> has joined the channel", "reactions": [], "thread_id": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:22:56.271679+00	normal	neutral	f	f	f	<@U0A69H9EAL9> has joined the channel U0A69H9EAL9	2026-01-02 13:45:04.551598+00	\N
7e96e4df-4dbf-4ca8-a8ba-03203b033bb3	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxeum	clickup	task	work	{"title": "Build Dynamic Agent Builder for AI agents", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": "vishal kumar", "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:23:08.417+00	\N	neutral	f	f	f	Build Dynamic Agent Builder for AI agents in progress	2026-01-02 13:45:04.551598+00	\N
2022a990-cf9f-4a3a-917e-b1efb008aa2c	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxeuq	clickup	task	work	{"title": "Develop Knowledge Graphs with entity extraction and Neo4j", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": "vishal kumar", "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:23:04.021+00	\N	neutral	f	f	f	Develop Knowledge Graphs with entity extraction and Neo4j in progress	2026-01-02 13:45:04.551598+00	\N
242bedf5-d587-4c4c-bc19-12b09a0a807a	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxeur	clickup	task	work	{"title": "Establish Observability & Monitoring (Sentry, session replay)", "sprint": null, "status": "to do", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 13:21:16.841+00	\N	neutral	f	f	f	Establish Observability & Monitoring (Sentry, session replay) to do	2026-01-02 13:45:04.551598+00	\N
85fd1e8f-d96f-45da-921e-c2370e658fa7	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxey3	clickup	task	work	{"title": "Set up development environment and CI/CD pipelines", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Set up development environment and CI/CD pipelines in progress	2026-01-02 13:45:04.551598+00	\N
3d0b66ec-250d-4caa-b993-d35c45e07756	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxey2	clickup	task	work	{"title": "Testing strategy and QA setup", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Testing strategy and QA setup in progress	2026-01-02 13:45:04.551598+00	\N
bd243ed0-df73-443c-b610-752caf439f2c	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxey1	clickup	task	work	{"title": "Deployment and release management", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Deployment and release management in progress	2026-01-02 13:45:04.551598+00	\N
ab375192-a54f-4368-bdac-79502ee89762	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxey0	clickup	task	work	{"title": "User documentation and onboarding guides", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	User documentation and onboarding guides in progress	2026-01-02 13:45:04.551598+00	\N
058a38a8-4005-45fb-b9cd-f092316695c3	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxexz	clickup	task	work	{"title": "Requirements gathering and documentation", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Requirements gathering and documentation in progress	2026-01-02 13:45:04.551598+00	\N
a589f3e2-e470-4242-a8f8-cd0d402d2af2	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxexx	clickup	task	work	{"title": "Create detailed implementation plan for each feature", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Create detailed implementation plan for each feature in progress	2026-01-02 13:45:04.551598+00	\N
c456cd61-c9b2-48fe-a5e2-11a9671be770	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxexy	clickup	task	work	{"title": "Design project roadmap and milestones", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Design project roadmap and milestones in progress	2026-01-02 13:45:04.551598+00	\N
17d65057-e5f6-40db-9769-e551d301b2c9	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxexw	clickup	task	work	{"title": "Post-launch monitoring and support setup", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Post-launch monitoring and support setup in progress	2026-01-02 13:45:04.551598+00	\N
e9295f75-5329-4c02-9c34-e70824a86a70	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxexv	clickup	task	work	{"title": "Architecture design and technology stack selection", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Architecture design and technology stack selection in progress	2026-01-02 13:45:04.551598+00	\N
7ae57c9d-8a65-48fa-bfc0-90c5daee739c	user_3746WAdU5Cv28JFRU9jnxYt5Jda	document_local_doc-1767187285969	local	document	work	{"url": null, "name": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "type": "docx", "size_bytes": 4603, "modified_by": "User"}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 08:14:23.292476+00	normal	neutral	f	f	f	jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx	2026-01-02 13:45:04.551598+00	\N
8dd5e56b-9103-479c-b548-1ba980bd7450	user_3746WAdU5Cv28JFRU9jnxYt5Jda	document_local_doc-1767187313610	local	document	work	{"url": null, "name": "mcp-platform-architecture.docx", "type": "docx", "size_bytes": 28406, "modified_by": "User"}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 08:14:23.292476+00	normal	neutral	f	f	f	mcp-platform-architecture.docx	2026-01-02 13:45:04.551598+00	\N
8134e24d-b3ad-4acd-8472-5e24d8dc43b6	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxeuw	clickup	task	work	{"title": "Provision Production Infrastructure (Docker, databases, Ray)", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Provision Production Infrastructure (Docker, databases, Ray) in progress	2026-01-02 13:45:04.551598+00	\N
4f60e180-0e97-4c2b-bb5d-48eac379c52c	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxeuv	clickup	task	work	{"title": "Set up Batch Processing with Apache Airflow", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Set up Batch Processing with Apache Airflow in progress	2026-01-02 13:45:04.551598+00	\N
ae8b4210-c575-4d99-bf9d-f8d19ccea8d0	user_3746WAdU5Cv28JFRU9jnxYt5Jda	task_clickup_86d1dxeuu	clickup	task	work	{"title": "Implement Real-time Communication with WebSocket", "sprint": null, "status": "in progress", "project": "Jaiinfoway / Intellibooks Studio - Project Management", "assignee": null, "due_date": null}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2025-12-31 09:44:29.276+00	\N	neutral	f	f	f	Implement Real-time Communication with WebSocket in progress	2026-01-02 13:45:04.551598+00	\N
bd1c72e3-8632-4a2d-be1d-939bbe27b5de	user_3746WAdU5Cv28JFRU9jnxYt5Jda	meeting_zoom_95307579836	zoom	meeting	collaboration	{"title": "Vaibhav Srivastava's Zoom Meeting", "end_time": null, "start_time": "2026-01-01T08:00:00", "participants": [], "recording_url": null, "duration_minutes": 30}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 02:30:00+00	normal	neutral	f	f	f	Vaibhav Srivastava's Zoom Meeting	2026-01-02 13:45:04.551598+00	\N
06e1780a-7e0e-4fc5-b57a-1029b51c2bfb	user_3746WAdU5Cv28JFRU9jnxYt5Jda	meeting_zoom_95222840220	zoom	meeting	collaboration	{"title": "Vaibhav Srivastava's Zoom Meeting", "end_time": null, "start_time": "2026-01-01T13:00:00", "participants": [], "recording_url": null, "duration_minutes": 30}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-01 07:30:00+00	normal	neutral	f	f	f	Vaibhav Srivastava's Zoom Meeting	2026-01-02 13:45:04.551598+00	\N
c1ea06c5-0df0-4c32-a912-4cfcc028a988	user_3746WAdU5Cv28JFRU9jnxYt5Jda	meeting_zoom_93408101057	zoom	meeting	collaboration	{"title": "Vaibhav Srivastava's Zoom Meeting", "end_time": null, "start_time": "2026-01-02T13:00:00", "participants": [], "recording_url": null, "duration_minutes": 30}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 07:30:00+00	normal	neutral	f	f	f	Vaibhav Srivastava's Zoom Meeting	2026-01-02 13:45:04.551598+00	\N
a2fe736d-332b-4883-bae5-142f39cbc311	user_3746WAdU5Cv28JFRU9jnxYt5Jda	document_local_doc-1767187311565	local	document	work	{"url": null, "name": "MCP-Complete-Guide.docx", "type": "docx", "size_bytes": 6318, "modified_by": "User"}	{"people": [], "topics": [], "clients": [], "projects": [], "task_references": []}	2026-01-02 08:14:23.292476+00	normal	neutral	f	f	f	MCP-Complete-Guide.docx	2026-01-02 13:45:04.551598+00	\N
\.


--
-- Data for Name: agent_connections; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.agent_connections (agent_id, user_id, mcp_server_name, nango_provider_key, nango_connection_id, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: agent_credential_requirements; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.agent_credential_requirements (agent_id, requirement_type, requirement_name, requirement_label, requirement_description, is_required, is_sensitive, input_type, validation_regex) FROM stdin;
\.


--
-- Data for Name: agent_credentials; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.agent_credentials (agent_id, user_id, credential_type, credential_name, credential_value_encrypted, encryption_key_id, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: agent_skills; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.agent_skills (agent_id, skill_name, skill_description, confidence_score, input_types, output_types) FROM stdin;
\.


--
-- Data for Name: agent_subagents; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.agent_subagents (agent_id, subagent_index, subagent_config) FROM stdin;
\.


--
-- Data for Name: agent_tool_usage; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.agent_tool_usage (agent_id, tool_id, tool_name, is_forked, user_fork_id, created_at) FROM stdin;
\.


--
-- Data for Name: agent_tools; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.agent_tools (agent_id, tool_name, tool_type, tool_server, tool_description, requires_credentials) FROM stdin;
\.


--
-- Data for Name: agent_workflows; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.agent_workflows (workflow_id, user_id, state, original_prompt, plan_json, created_at, updated_at, agent_id) FROM stdin;
\.


--
-- Data for Name: chat_messages; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.chat_messages (id, message_id, session_id, role, content, sources, intent, intent_confidence, rag_used, processing_time_ms, metadata, created_at) FROM stdin;
95f036de-e259-4cdc-8a5f-7f3592408016	user-1767096540238-127d4151	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	hiii	[]	\N	\N	f	\N	{}	2025-12-30 12:09:00.242861+00
4659ffca-d97a-4b79-a6ca-c1f5882fc04e	d08e2184-e5f9-45f4-b7bc-9f19ba7b5117	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I encountered an error: Deep Agents not available. Install with: pip install deepagents. Please try again.	[]	\N	\N	f	24.22165870666504	{"error": true, "intent": "knowledge_query"}	2025-12-30 12:09:00.266639+00
c22378a6-f068-483f-abc8-85f012a85976	user-1767096562134-a00a5023	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	hi	[]	\N	\N	f	\N	{}	2025-12-30 12:09:22.13925+00
a46a002f-23bc-4520-8d0a-81dd7043ea53	b7e7b7a5-3d9f-4484-9517-af6563ec2c71	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I encountered an issue processing your message. Please try again.	[]	general_chat	0.9	f	8431.070566177368	{"error": true, "intent": "general_chat", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2025-12-30 12:09:30.570654+00
48fcdd7b-e05f-427f-99ed-12835eebb4d2	user-1767099663510-6a2b3ce2	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.	[]	\N	\N	f	\N	{}	2025-12-30 13:01:03.555602+00
cec2a13d-844c-4225-a7c6-e0aac50d458e	8bc646b0-af5d-4f7f-abf7-8cfc32805d71	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I'd be happy to help you plan a productive day! However, I don't currently have access to your meetings, tasks, or messages data. \n\nTo create an effective schedule, I would need information about:\n- Your upcoming meetings and their priorities\n- Your task list and deadlines\n- Any urgent messages requiring responses\n- Your preferred work patterns (when you're most productive)\n\nCould you share some of these details, or would you like me to guide you through a general productivity planning framework instead?	[]	general_chat	0.9	f	6069.028615951538	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2025-12-30 13:01:09.583246+00
b1203c64-9ccf-4f46-a9ad-c7b0135cd942	user-1767099684514-641cae45	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	show my emails from google	[]	\N	\N	f	\N	{}	2025-12-30 13:01:24.519169+00
073d4b05-4dde-4a0e-9e85-d156dc172954	9581691e-c0bd-4666-bf8a-19b3cdcec24e	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	Here are your 10 most recent Gmail messages:\n\n**Recent Activity Summary:**\n- **Relevance AI emails** (4 messages): Onboarding sequence about building AI agents and workforce\n- **Proton VPN setup** (4 messages): Welcome emails and verification codes from your new Proton account\n- **Google security alerts** (2 messages): Notifications about account access and recovery email changes\n\n**Key Messages:**\n1. **Relevance AI progression**: You're getting guided through their AI agent platform\n2. **Proton VPN**: You recently signed up and received verification codes\n3. **Google Security**: Some account changes were made (Pipedream access granted, recovery email changed)\n\nWould you like me to:\n- Show more emails (I can fetch up to 100+)\n- Search for specific emails (e.g., from a particular sender)\n- Look for emails with specific keywords in the subject or content?\n\nJust let me know what you'd like to explore further!	[]	knowledge_query	0.95	t	43949.63335990906	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "mcp_tools": ["list_gmail_messages"], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-30 13:02:08.473977+00
74507f0f-e498-4f55-bd81-a014a78914c8	user-1767100541723-6d0b9b23	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.	[]	\N	\N	f	\N	{}	2025-12-30 13:15:41.787936+00
8ca5d767-216c-48a8-8167-18afbeae41df	eb6bf4ab-8c52-4ae4-908e-1298c5803a11	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I'd be happy to help you plan a productive day! However, I don't currently have access to your meetings, tasks, or messages data.\n\nTo create an effective schedule, could you share:\n- Your upcoming meetings and their priorities\n- Your current task list\n- Any urgent messages or deadlines\n- Your preferred work hours and break times\n\nOnce you provide this information, I can help you organize everything into a time-blocked schedule that maximizes your productivity and ensures nothing important gets missed.	[]	general_chat	0.9	f	3747.4775314331055	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2025-12-30 13:15:45.476963+00
4cde10f2-0307-456c-b8af-bf3fb321926a	user-1767105066398-d7c2aa33	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	Help me draft a response to the email from Amy from Relevance AI <support@relevanceai.com> about "Keep growing your AI Workforce"	[]	\N	\N	f	\N	{}	2025-12-30 14:31:06.472128+00
9836eeac-627d-4ddd-bcf5-47552dd02b19	2fad6bf9-90f2-489f-8b12-2a7544cec04b	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I don't have access to the specific email from Amy at Relevance AI that you're referring to. To help you draft an appropriate response, could you share the key points from her email or let me know what type of response you're looking for?\n\nFor example, are you interested in their AI workforce solutions, need more information, or looking to politely decline? Once I understand the context, I can help you craft a professional response.	[]	general_chat	0.9	f	7848.587274551392	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2025-12-30 14:31:14.253095+00
e4c54faf-8990-45cc-92c1-a6f28297fffa	user-1767160721769-bebf4be4	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	can you bring recent 5 emails from zoho	[]	\N	\N	f	\N	{}	2025-12-31 05:58:41.777337+00
86d57ad3-edff-4a45-b588-e83589d249eb	425c95b8-e65b-4f35-932e-8420ab0e64b9	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	Here are your 5 most recent emails from Zoho Mail:\n\n1. **Your single-use code** (Dec 30, 2025)\n   - From: Microsoft Account Security\n   - A single-use verification code for your Microsoft account\n\n2. **You have apps approved and ready to use with Zoom** (Dec 29, 2025)\n   - From: Zoom Marketplace\n   - Information about approved Zoom apps and marketplace integrations\n\n3. **You have apps approved and ready to use with Zoom** (Dec 29, 2025)\n   - From: Zoom Marketplace  \n   - Another notification about Zoom app approvals\n\n4. **Your single-use code** (Dec 29, 2025)\n   - From: Microsoft Account Security\n   - Another verification code from Microsoft\n\n5. **Verify your email address** (Dec 29, 2025)\n   - From: Microsoft Account Security\n   - Email verification request for Microsoft account setup\n\nMost of your recent emails appear to be security-related notifications from Microsoft and app approval notifications from Zoom. Is there anything specific you'd like me to help you with regarding these emails?	[]	knowledge_query	0.95	t	49542.0925617218	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "mcp_tools": ["list_zoho_messages"], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-31 05:59:31.316083+00
b62bd492-1bd1-42bd-95a8-a207f38a46a1	user-1767167810626-a9c9ba66	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	show me my local files	[]	\N	\N	f	\N	{}	2025-12-31 07:56:50.637027+00
484d3d75-b8a4-46d8-9327-18996f5c31b5	d9e60f8c-abe9-4438-aeb4-e47123b99aaa	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I couldn't find any relevant information in the knowledge base.	[]	knowledge_query	0.95	t	144731.7087650299	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": false, "rag_used": true, "mcp_tools": [], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-31 07:59:15.367648+00
e8b57365-8c2a-4246-8f5c-63040a5b90af	user-1767172656332-74ec5449	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	can you bring my slack messages	[]	\N	\N	f	\N	{}	2025-12-31 09:17:36.421623+00
acedc8de-639e-4392-b2fa-ce8534b5f97c	a8cf6444-5b7a-4d3c-a9c1-06fd36809929	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	It looks like either you don't have any recent Slack messages, or your Slack account isn't connected to the platform yet. \n\nIf you haven't connected your Slack account, you'll need to:\n1. Go to `/studio` → **Integrations** \n2. Find Slack in the list\n3. Click **Connect** to authorize access\n\nOnce connected, I'll be able to retrieve your Slack messages, channels, and help you search through your conversations.\n\nWould you like me to also check what Slack channels you have access to, or would you prefer to connect your account first?	[]	knowledge_query	0.95	t	21902.798891067505	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "mcp_tools": ["list_slack_messages"], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-31 09:17:58.239715+00
cd9bb398-04a7-4ee8-a388-83ee860b35c7	user-1767173624854-cf827997	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	show me my recent slack messages	[]	\N	\N	f	\N	{}	2025-12-31 09:33:44.859858+00
e971b9f3-e211-4049-923f-f693fd70668e	8520d6b2-8a89-4242-b2a4-d1312b82938b	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	Here are your recent Slack messages from the **#mcp** channel:\n\n**Latest Messages:**\n1. **Hi @U0A26QDFYEB...** - from user U07RVGSS5N0 (most recent)\n2. **U0A5UKLQYR3 has joined the channel** - join notification\n3. **U09UT3J7P3M has joined the channel** - join notification  \n4. **U08MBHECWGM has joined the channel** - join notification\n5. **U06PK4G6LUX has joined the channel** - join notification\n\nIt looks like there's been recent activity in your #mcp channel with several new members joining and at least one direct message. The timestamps show these are very recent messages.\n\nWould you like me to:\n- Show messages from a specific channel?\n- Get more message details?\n- List all your available Slack channels?	[]	knowledge_query	0.95	t	17883.352518081665	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "mcp_tools": ["list_slack_messages"], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-31 09:34:02.742357+00
fc02dc33-f159-4f2a-ac22-97f52b1ee27a	user-1767173665518-07fb23cf	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	show me general channel messages	[]	\N	\N	f	\N	{}	2025-12-31 09:34:25.528148+00
3fb970d0-a215-4101-b13d-d56d2db562a0	49ccb4d0-05c6-4795-b5d1-8eccf912ce16	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I couldn't find any relevant information in the knowledge base.	[]	knowledge_query	0.95	t	122701.36833190918	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": false, "rag_used": true, "mcp_tools": [], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-31 09:36:28.223025+00
db410d63-44b4-4452-b47c-dfc14c586078	user-1767174081972-3501ad01	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	show me general channel messages from slack	[]	\N	\N	f	\N	{}	2025-12-31 09:41:21.981477+00
971f21ee-96c1-408e-ba31-8fff4fec29df	80944343-ed3e-415a-847b-a6625d2eb613	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	Based on the results, it appears that:\n\n1. ✅ **Your Slack is connected** and working properly\n2. ✅ **The #general channel exists** (I can see it in your channel list)\n3. ❌ **No recent messages in #general** - The channel appears to be empty or has no recent activity\n\nThe recent activity is happening in the **#mcp** channel, where I can see several users have joined recently. Would you like me to:\n\n1. Show you messages from the #mcp channel instead?\n2. Show you messages from the #random channel?\n3. Show you all recent messages across all channels?\n\nLet me know which option you'd prefer!	[]	knowledge_query	0.95	t	43969.6581363678	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "mcp_tools": ["list_slack_messages", "list_slack_channels"], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-31 09:42:05.940778+00
b1efdbd0-736d-4254-ae7b-7f9209cb870e	user-1767175085830-4ff260d1	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	can you show me tasksfrom clickup	[]	\N	\N	f	\N	{}	2025-12-31 09:58:05.878306+00
4e4cf112-cf1e-477d-9ee6-882393f5a2da	e421c11a-8455-4239-ae9e-b7cfe7445c22	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I don't have access to a ClickUp integration tool in my current toolkit. The available integrations I can access are:\n\n**📧 Email:** Gmail, Zoho Mail\n**💬 Messaging:** Slack, Microsoft Teams  \n**🐙 Code:** GitHub repositories\n**📁 Files:** Google Drive\n**🎥 Meetings:** Zoom meetings and recordings\n**🗄️ Databases:** PostgreSQL, Neo4j\n**📚 Knowledge:** Document search and RAG\n\nTo access your ClickUp tasks, you would need:\n1. A ClickUp integration to be added to the platform\n2. Your ClickUp account to be connected via OAuth\n\n**Alternative approaches I can help with:**\n- If you have ClickUp data exported/saved locally, I can read those files\n- If you have ClickUp tasks mentioned in emails, Slack messages, or documents, I can search for those\n- If you have task information stored in the knowledge base or databases, I can query those\n\nWould you like me to search for any ClickUp-related information in your connected services, or would you prefer to export your ClickUp data for me to analyze?	[]	knowledge_query	0.95	t	13618.43729019165	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": false, "rag_used": true, "mcp_tools": [], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-31 09:58:19.456148+00
e3650e22-1d40-4f07-b63e-d56998b4ff80	user-1767184608322-75ec9119	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	can you show my local files?	[]	\N	\N	f	\N	{}	2025-12-31 12:36:48.43215+00
eed118b4-189a-4572-9512-2d1150b13fe8	89b5b42a-e179-4deb-be10-166c96c549e8	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	Here are your local files! I can see several directories and one database file:\n\n**Directories:**\n- `audio/` - Likely contains audio files\n- `audio_output/` - Probably processed audio files\n- `chroma_db/` - Vector database storage\n- `memories/` - Your persistent memory storage\n- `uploads/` - Uploaded files\n- `video_output/` - Processed video files\n\n**Files:**\n- `transcriptions.db` (84.0KB) - Database containing transcription data\n\nWould you like me to explore any of these directories in more detail? For example, I could show you what's in your `memories/` folder or any of the other directories.	[]	knowledge_query	0.95	t	44870.52512168884	{"intent": "knowledge_query", "sources": [], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "mcp_tools": ["list_local_files"], "confidence": 0.0, "sources_count": 0, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2025-12-31 12:37:33.2037+00
034552f1-d295-4021-b910-b686430c637e	user-1767190293583-0f20ebfb	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.	[]	\N	\N	f	\N	{}	2025-12-31 14:11:33.649594+00
c7c0c5ee-f646-4847-82eb-33225a462db6	e4dcafca-90f9-4f57-8deb-9d5ed8d387db	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I'd be happy to help you plan a productive day! However, I don't currently have access to your meetings, tasks, or messages data. \n\nTo create an effective schedule, I would need you to share:\n- Your upcoming meetings and their priorities\n- Current tasks and deadlines\n- Important messages requiring responses\n- Your preferred work hours and break times\n\nOnce you provide this information, I can help you organize everything into a time-blocked schedule that maximizes your productivity and ensures nothing important gets missed.	[]	general_chat	0.9	f	6785.5470180511475	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2025-12-31 14:11:40.37239+00
e45eb56f-1b3d-465b-b7e3-31501009050b	user-1767190419213-96adf62e	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	Help me draft a response to the email from help@sentry.io about "Welcome to your Sentry trial"	[]	\N	\N	f	\N	{}	2025-12-31 14:13:39.21912+00
0910b1ab-789e-4424-8aa7-6bb82a4ff38b	05b907f0-ea76-4018-b17d-38f25269a027	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I'd be happy to help you draft a response! However, I don't have access to the specific email content you're referring to. \n\nCould you please share the key points from the Sentry trial welcome email that you'd like to address in your response? For example, are you looking to:\n- Acknowledge receipt and express interest\n- Ask specific questions about features\n- Request a demo or setup assistance\n- Decline the trial\n\nOnce you provide those details, I can help you craft an appropriate response.	[]	general_chat	0.9	f	4815.3977394104	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2025-12-31 14:13:44.03293+00
82418c08-a0b5-4478-970a-f14db54e0f5c	user-1767358844203-c84b3839	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	what are my recent emails?	[]	\N	\N	f	\N	{}	2026-01-02 13:00:44.21662+00
713409ca-512b-414d-8085-049ec9fd7cda	bc711f32-cd3e-4b25-9733-029595b5b126	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	Great! I was able to access both your Gmail and Zoho Mail accounts. Here's a summary of your recent emails:\n\n## 📧 Gmail (10 most recent messages)\n\n**Recent highlights:**\n- **Germany Webinar Invitation** - Internshala shortlisted you for a Germany work webinar\n- **GitHub Security Alert** - Security advisory about a vulnerability in the 'qs' package affecting your repositories\n- **Learning Opportunities** - Kaggle data science courses and TCS iON cybersecurity/AI training\n- **Security Alert** - Google security notification for your account\n- **Zoom Apps** - Notifications about approved Zoom marketplace apps\n- **New Year Messages** - Holiday greetings from Paytm Travel and StackAI\n\n## 📬 Zoho Mail (10 most recent messages)\n\n**Recent highlights:**\n- **Azure DevOps Invitations** - Multiple invitations to join Azure DevOps projects\n- **Work Communication** - Email from [REDACTED_EMAIL] with morning scenario details\n- **ClickUp Notifications** - Updates about RAG Pipeline tasks being completed\n- **Platform Setup** - Slack email confirmation and Zoom app authorizations for Intellibooks Studio\n- **Microsoft Security** - Single-use code from Microsoft account security\n\n## 📊 Summary\nYou have active emails from both accounts with a mix of:\n- **Professional**: Work invitations, project updates, security alerts\n- **Educational**: Learning opportunities and webinars\n- **Platform**: Service notifications and confirmations\n- **Security**: Various security alerts and confirmations\n\nWould you like me to help you with any specific emails, search for particular topics, or check for emails from specific senders?	[{"id": "doc-1767187311565_chunk_2", "score": 0.10483277589082718, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "is where the magic happens. The MCP Server:\\n\\nRetrieves your encrypted Slack OAuth token from secure storage\\n\\nDecrypts the token (AES-256 encryption)\\n\\nValidates you have permission to post to #general\\n..."}, {"id": "doc-1767187311565_chunk_3", "score": 0.08519763499498367, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "jsonrpc\\": \\"2.0\\",\\n  \\"method\\": \\"tools/call\\",\\n  \\"params\\": {\\n    \\"name\\": \\"slack_send_message\\",\\n    \\"arguments\\": {\\n      \\"channel\\": \\"general\\",\\n      \\"text\\": \\"Hello team!\\"\\n    }\\n  }\\n}\\n\\nResponse from Server:..."}, {"id": "doc-1767187311565_chunk_1", "score": 0.07636639185943572, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 1, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "Hub, databases, calendars - anything\\n\\nWhy Does This Matter?\\n\\n2. How MCP Works - Step by Step\\n\\nLet's walk through a real example: You ask Claude to \\"Send a Slack message to #general saying Hello team!\\"..."}, {"id": "doc-1767187311565_chunk_4", "score": 0.05590030178427696, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 4, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "ndlers\\n\\nComponent 2: OAuth Gateway\\n\\nWhat it does: Connects users to 2000+ services securely\\n\\nOAuth 2.0 flows for Slack, Google, GitHub, etc.\\n\\nHandles authorization codes, access tokens, refresh tokens..."}, {"id": "doc-1767187285969_chunk_3", "score": 0.05565161712150413, "metadata": {"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187285969", "total_chars": 4603}, "content_preview": "6. Regulatory Compliance\\n\\n6.1 Compliance Frameworks Supported\\n\\n6.2 Audit & Logging\\n\\nImmutable Audit Logs: Append-only, cryptographically chained\\n\\nRetention: Configurable 1-7 years, regulatory defaults..."}]	knowledge_query	0.95	t	38703.547954559326	{"intent": "knowledge_query", "sources": [{"id": "doc-1767187311565_chunk_2", "score": 0.10483277589082718, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "is where the magic happens. The MCP Server:\\n\\nRetrieves your encrypted Slack OAuth token from secure storage\\n\\nDecrypts the token (AES-256 encryption)\\n\\nValidates you have permission to post to #general\\n..."}, {"id": "doc-1767187311565_chunk_3", "score": 0.08519763499498367, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "jsonrpc\\": \\"2.0\\",\\n  \\"method\\": \\"tools/call\\",\\n  \\"params\\": {\\n    \\"name\\": \\"slack_send_message\\",\\n    \\"arguments\\": {\\n      \\"channel\\": \\"general\\",\\n      \\"text\\": \\"Hello team!\\"\\n    }\\n  }\\n}\\n\\nResponse from Server:..."}, {"id": "doc-1767187311565_chunk_1", "score": 0.07636639185943572, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 1, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "Hub, databases, calendars - anything\\n\\nWhy Does This Matter?\\n\\n2. How MCP Works - Step by Step\\n\\nLet's walk through a real example: You ask Claude to \\"Send a Slack message to #general saying Hello team!\\"..."}, {"id": "doc-1767187311565_chunk_4", "score": 0.05590030178427696, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 4, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "ndlers\\n\\nComponent 2: OAuth Gateway\\n\\nWhat it does: Connects users to 2000+ services securely\\n\\nOAuth 2.0 flows for Slack, Google, GitHub, etc.\\n\\nHandles authorization codes, access tokens, refresh tokens..."}, {"id": "doc-1767187285969_chunk_3", "score": 0.05565161712150413, "metadata": {"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187285969", "total_chars": 4603}, "content_preview": "6. Regulatory Compliance\\n\\n6.1 Compliance Frameworks Supported\\n\\n6.2 Audit & Logging\\n\\nImmutable Audit Logs: Append-only, cryptographically chained\\n\\nRetention: Configurable 1-7 years, regulatory defaults..."}], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "mcp_tools": ["list_gmail_messages", "list_zoho_messages"], "confidence": 0.10483277589082718, "sources_count": 5, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2026-01-02 13:01:22.9136+00
3961287b-a174-4a65-a97a-8f2e75a09ae9	user-1767359567775-dbfa71e8	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	What are my recent emails?	[]	\N	\N	f	\N	{}	2026-01-02 13:12:47.785034+00
8cfd65a4-a991-4bc6-bd3d-d816a53581b9	dd549a46-0882-4236-9c40-b366c23471cc	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	Great! I was able to access both your Gmail and Zoho Mail accounts. Here's a summary of your recent emails:\n\n## 📧 Gmail (10 recent messages)\n\n**Most Recent:**\n1. **Internshala** - Germany Webinar shortlist notification (Jan 2, 2026)\n2. **GitHub** - Security advisory about a vulnerability in one of your repositories (Jan 1, 2026)\n3. **Kaggle** - Free data science courses promotion (Jan 1, 2026)\n4. **Google** - Security alert for your account (Jan 1, 2026)\n5. **Zoom** - Apps approved and ready to use (Jan 1, 2026)\n\n**Other Notable Emails:**\n- TCS iON - AI and cybersecurity skills training\n- Paytm Travel - New Year greeting\n- StackAI - New Year wishes from Toni\n- Internshala Jobs - Missed application update\n\n## 📧 Zoho Mail (10 recent messages)\n\n**Most Recent:**\n1. **Microsoft Azure DevOps** - Project invitations (Jan 2, 2026) - 2 emails\n2. **[REDACTED_EMAIL]** - "Scenario" email with morning briefing content (Jan 2, 2026)\n3. **ClickUp** - Product onboarding guide (Dec 31, 2025)\n4. **Slack** - Email confirmation request (Dec 31, 2025)\n\n**Project-Related:**\n- ClickUp notifications about RAG Pipeline tasks being completed\n- Zoom app authorizations for Intellibooks Studio\n- Microsoft security code\n\n## 🔍 Key Observations:\n\n1. **Security Alerts**: You have security notifications from both GitHub and Google that may need attention\n2. **Work Projects**: Several emails related to Intellibooks Studio, ClickUp tasks, and Azure DevOps invitations\n3. **Career/Learning**: Opportunities from Internshala, Kaggle, and TCS iON for skill development\n4. **App Integrations**: Multiple confirmations for Zoom, Slack, and other service integrations\n\nWould you like me to help you with any specific emails, such as the security alerts or work-related messages?	[{"id": "doc-1767187313610_chunk_15", "score": 0.03238125048931695, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 15, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "eeks): Implement core JSON-RPC 2.0 server with SSE transport, initialize/tools/list/tools-call handlers\\n\\nOAuth Gateway MVP (3 weeks): Build OAuth 2.0 flow for top 20 apps (Slack, GitHub, Google, etc.)..."}, {"id": "doc-1767187313610_chunk_11", "score": 0.03183234672739188, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 11, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "───────────────────┘                           │\\n│                                                                         │\\n└─────────────────────────────────────────────────────────────────────────┘..."}, {"id": "doc-1767187311565_chunk_6", "score": 0.03105329255918543, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 6, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "onth)\\n\\nPhase 2: Scale (Months 4-6) - $25-40K\\n\\nExpand to 500+ tools: Add popular SaaS integrations\\n\\nMulti-tenant architecture: B2B customer isolation\\n\\nBilling system: Stripe integration, usage metering..."}, {"id": "doc-1767187313610_chunk_16", "score": 0.025035098941180056, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 16, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "tion, audit logging, SOC 2 prep\\n\\nBilling & Metering (2 weeks): Stripe integration, usage tracking, quota enforcement\\n\\nAdmin Dashboard (3 weeks): Customer portal for managing connections, viewing usage..."}, {"id": "doc-1767187313610_chunk_12", "score": 0.022545036600382207, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 12, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "$0-20\\n├── Secrets Manager                $0\\n├── Domain + SSL                   $15\\n├── Monitoring                     $0\\n└── TOTAL                          $80-150/month\\n\\nGrowth (1,000-10,000 users)\\n\\n..."}]	knowledge_query	0.95	t	32749.712467193604	{"intent": "knowledge_query", "sources": [{"id": "doc-1767187313610_chunk_15", "score": 0.03238125048931695, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 15, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "eeks): Implement core JSON-RPC 2.0 server with SSE transport, initialize/tools/list/tools-call handlers\\n\\nOAuth Gateway MVP (3 weeks): Build OAuth 2.0 flow for top 20 apps (Slack, GitHub, Google, etc.)..."}, {"id": "doc-1767187313610_chunk_11", "score": 0.03183234672739188, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 11, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "───────────────────┘                           │\\n│                                                                         │\\n└─────────────────────────────────────────────────────────────────────────┘..."}, {"id": "doc-1767187311565_chunk_6", "score": 0.03105329255918543, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 6, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "onth)\\n\\nPhase 2: Scale (Months 4-6) - $25-40K\\n\\nExpand to 500+ tools: Add popular SaaS integrations\\n\\nMulti-tenant architecture: B2B customer isolation\\n\\nBilling system: Stripe integration, usage metering..."}, {"id": "doc-1767187313610_chunk_16", "score": 0.025035098941180056, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 16, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "tion, audit logging, SOC 2 prep\\n\\nBilling & Metering (2 weeks): Stripe integration, usage tracking, quota enforcement\\n\\nAdmin Dashboard (3 weeks): Customer portal for managing connections, viewing usage..."}, {"id": "doc-1767187313610_chunk_12", "score": 0.022545036600382207, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 12, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "$0-20\\n├── Secrets Manager                $0\\n├── Domain + SSL                   $15\\n├── Monitoring                     $0\\n└── TOTAL                          $80-150/month\\n\\nGrowth (1,000-10,000 users)\\n\\n..."}], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "mcp_tools": ["list_gmail_messages", "list_zoho_messages"], "confidence": 0.03238125048931695, "sources_count": 5, "detected_intent": "knowledge_query", "intent_confidence": 0.95}	2026-01-02 13:13:20.531036+00
6745dcd2-feac-4868-9ed5-77b3695adc64	user-1767359863644-86cbc84e	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	What are my recent emails?	[]	\N	\N	f	\N	{}	2026-01-02 13:17:43.600082+00
8a1abf16-acfe-4179-a63b-ec16a3de30f4	39f21e41-08b8-428f-95f0-0054b3aa232a	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	Great! I was able to access both your Gmail and Zoho Mail accounts. Here's a summary of your recent emails:\n\n## 📧 Gmail (10 recent messages)\n\n**Most Recent:**\n1. **Germany Webinar Shortlist** - Internshala (Jan 2, 2026)\n   - You've been shortlisted for a Germany work webinar by MOKSH Academy\n\n2. **GitHub Security Alert** - GitHub (Jan 1, 2026)\n   - Security vulnerability found in 'qs' library affecting one of your repositories\n\n3. **Data Science Courses** - Kaggle (Jan 1, 2026)\n   - Free hands-on data science courses available\n\n4. **Security Alert** - Google (Jan 1, 2026)\n   - Security alert for your Gmail account\n\n5. **Zoom Apps Ready** - Zoom (Jan 1, 2026)\n   - Apps approved and ready to use with Zoom\n\n**Other emails include:** TCS iON cybersecurity training, Paytm New Year message, StackAI New Year wishes, and Internshala job application updates.\n\n## 📧 Zoho Mail (10 recent messages)\n\n**Most Recent:**\n1. **Azure DevOps Invitations** - Microsoft (Jan 2, 2026)\n   - Two invitations to join Azure DevOps projects at iLinxSolutions\n\n2. **Scenario Email** - [REDACTED_EMAIL] (Jan 2, 2026)\n   - Morning briefing scenario content\n\n3. **ClickUp Onboarding** - ClickUp (Dec 31, 2025)\n   - "From zero to ready in 30 minutes" guide\n\n4. **Slack Confirmation** - Slack (Dec 31, 2025)\n   - Email confirmation for Slack workspace\n\n5. **ClickUp Task Updates** - ClickUp (Dec 31, 2025)\n   - RAG Pipeline task status changes and completion\n\n**Other emails include:** Zoom app authorizations and Microsoft security codes.\n\n## 📊 Summary\n- **Total emails:** 20 recent messages across both accounts\n- **Key themes:** Work invitations (Azure DevOps), security alerts, learning opportunities, and project management updates\n- **Action items:** You may want to check the GitHub security alert and respond to the Azure DevOps invitations\n\nWould you like me to help you with any specific emails or search for particular topics in your email history?	[{"id": "doc-1767187311565_chunk_3", "score": 0.07575023625792499, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "jsonrpc\\": \\"2.0\\",\\n  \\"method\\": \\"tools/call\\",\\n  \\"params\\": {\\n    \\"name\\": \\"slack_send_message\\",\\n    \\"arguments\\": {\\n      \\"channel\\": \\"general\\",\\n      \\"text\\": \\"Hello team!\\"\\n    }\\n  }\\n}\\n\\nResponse from Server:..."}, {"id": "doc-1767187313610_chunk_8", "score": 0.07451924001081855, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 8, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "───────────────────────────────────────────┘\\n\\nSupported Authentication Methods\\n\\n2.3 Tool Registry\\n\\nThe Tool Registry manages the catalog of available actions and their schemas.\\n\\nTool Definition Schema..."}, {"id": "doc-1767187311565_chunk_2", "score": 0.06073653687456482, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "is where the magic happens. The MCP Server:\\n\\nRetrieves your encrypted Slack OAuth token from secure storage\\n\\nDecrypts the token (AES-256 encryption)\\n\\nValidates you have permission to post to #general\\n..."}, {"id": "doc-1767187313610_chunk_2", "score": 0.0436609450674621, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "per customer\\n\\nAnalytics & Billing: Usage tracking, metering, and subscription management\\n\\n1.2 High-Level Architecture Diagram\\n\\nThe platform follows a microservices architecture deployed on Kubernetes:..."}, {"id": "doc-1767187313610_chunk_18", "score": 0.03216993627965081, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 18, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "Competitive with Pipedream)\\n\\nRevenue Projections\\n\\n6. Technology Stack Recommendations\\n\\n6.1 Backend Stack\\n\\n6.2 Frontend Stack\\n\\n6.3 DevOps & Infrastructure\\n\\n7. Security Architecture\\n\\n7.1 Security Layers..."}]	intelligence_query	0.95	t	45071.34509086609	{"intent": "knowledge_query", "sources": [{"id": "doc-1767187311565_chunk_3", "score": 0.07575023625792499, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "jsonrpc\\": \\"2.0\\",\\n  \\"method\\": \\"tools/call\\",\\n  \\"params\\": {\\n    \\"name\\": \\"slack_send_message\\",\\n    \\"arguments\\": {\\n      \\"channel\\": \\"general\\",\\n      \\"text\\": \\"Hello team!\\"\\n    }\\n  }\\n}\\n\\nResponse from Server:..."}, {"id": "doc-1767187313610_chunk_8", "score": 0.07451924001081855, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 8, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "───────────────────────────────────────────┘\\n\\nSupported Authentication Methods\\n\\n2.3 Tool Registry\\n\\nThe Tool Registry manages the catalog of available actions and their schemas.\\n\\nTool Definition Schema..."}, {"id": "doc-1767187311565_chunk_2", "score": 0.06073653687456482, "metadata": {"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187311565", "total_chars": 6318}, "content_preview": "is where the magic happens. The MCP Server:\\n\\nRetrieves your encrypted Slack OAuth token from secure storage\\n\\nDecrypts the token (AES-256 encryption)\\n\\nValidates you have permission to post to #general\\n..."}, {"id": "doc-1767187313610_chunk_2", "score": 0.0436609450674621, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "per customer\\n\\nAnalytics & Billing: Usage tracking, metering, and subscription management\\n\\n1.2 High-Level Architecture Diagram\\n\\nThe platform follows a microservices architecture deployed on Kubernetes:..."}, {"id": "doc-1767187313610_chunk_18", "score": 0.03216993627965081, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 18, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "Competitive with Pipedream)\\n\\nRevenue Projections\\n\\n6. Technology Stack Recommendations\\n\\n6.1 Backend Stack\\n\\n6.2 Frontend Stack\\n\\n6.3 DevOps & Infrastructure\\n\\n7. Security Architecture\\n\\n7.1 Security Layers..."}], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "fast_path": false, "mcp_tools": ["list_gmail_messages", "list_zoho_messages"], "confidence": 0.07575023625792499, "sources_count": 5, "detected_intent": "intelligence_query", "intent_confidence": 0.95}	2026-01-02 13:18:28.72807+00
0281cebd-0b19-4307-a638-57b1712b3d72	user-1767360049225-39954c5b	9c0e83d3-e57a-42cc-a510-01cf9c219d16	user	Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.	[]	\N	\N	f	\N	{}	2026-01-02 13:20:49.230971+00
14fce7c3-9b45-4e31-b36c-f0f1be7c2e4e	8079087d-80f6-4c51-b28a-e1eaea413601	9c0e83d3-e57a-42cc-a510-01cf9c219d16	assistant	I'd be happy to help you plan a productive day! However, I don't currently have access to your meetings, tasks, or messages data.\n\nTo create an effective schedule, could you share:\n- Your upcoming meetings and their priorities\n- Your current task list\n- Any urgent messages or deadlines\n- Your preferred work hours and break times\n\nOnce you provide this information, I can suggest an optimized schedule that balances your commitments and maximizes your productivity!	[]	general_chat	0.9	f	4692.69871711731	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2026-01-02 13:20:53.921745+00
d4b80a41-144c-4d67-a071-c32b94de089e	user-1767360569670-68e87fdf	674f04ff-06ec-47f2-a1ce-141590502894	user	What are my recent emails?	[]	\N	\N	f	\N	{}	2026-01-02 13:29:29.684248+00
36da91d4-68b6-4398-af3c-61746879314b	550e2a39-a848-4231-8bd7-f22f5996e7de	674f04ff-06ec-47f2-a1ce-141590502894	assistant	Great! I was able to access both your Gmail and Zoho Mail accounts. Here's a summary of your recent emails:\n\n## 📧 Gmail (10 recent messages)\n\n**Most Recent:**\n1. **Germany Webinar Shortlist** - From Internshala (Jan 2, 2026)\n   - You've been shortlisted for a Germany work webinar by MOKSH Academy\n\n2. **GitHub Security Alert** - From GitHub (Jan 1, 2026)\n   - Security vulnerability found in the "qs" package affecting one of your repositories\n\n3. **Data Science Courses** - From Kaggle (Jan 1, 2026)\n   - Free hands-on data science courses available\n\n**Other Notable Emails:**\n- Google security alert for your account\n- Zoom App Marketplace notifications (2 emails)\n- TCS iON cybersecurity and AI skills training\n- Paytm Travel New Year message\n- StackAI New Year wishes\n- Internshala job application update\n\n## 📧 Zoho Mail (10 recent messages)\n\n**Most Recent:**\nYour Zoho inbox is primarily filled with **ClickUp project notifications** from the "Intellibooks Studio - Project Management" workspace:\n\n1. **Deploy A/B Testing Framework** - Assigned to you (Jan 2, 2026)\n2. **Set up RAG Pipeline** - For multi-format document processing (Jan 2, 2026)\n3. **Build Dynamic Agent Builder** - For AI agents (Jan 2, 2026)\n4. **Develop Knowledge Graphs** - With entity extraction and Neo4j (Jan 2, 2026)\n\n**Completed Tasks:**\n- "Integrate 20+ MCP services" - Marked as closed\n- "Deploy A/B Testing Framework" - Previously closed\n- "Establish Observability & Monitoring" - Status changed\n\n**Other:**\n- 2 Azure DevOps project invitations from iLinxSoft (Jan 2, 2026)\n\n## 📊 Summary\nYou have a mix of:\n- **Professional development** (webinars, courses, security alerts)\n- **Active project work** (ClickUp tasks for Intellibooks Studio)\n- **Platform invitations** (Azure DevOps)\n- **Holiday/promotional** messages\n\nThe ClickUp notifications suggest you're actively working on an AI/ML platform with features like RAG pipelines, knowledge graphs, and agent builders. Would you like me to look deeper into any specific emails or help you with the ClickUp project tasks?	[{"id": "doc-1767187313610_chunk_4", "score": 0.08261281005702026, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 4, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": ")\\n\\nFramework: Fastify (Node.js) or Fiber (Go) for high-performance HTTP\\n\\nProtocol: JSON-RPC 2.0 over HTTP/SSE and STDIO\\n\\nSDK: Official MCP TypeScript/Python SDKs as reference\\n\\nKey Implementation Files..."}, {"id": "doc-1767187313610_chunk_3", "score": 0.07385542023612823, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "RNAL APIs (2,000+)                              │\\n│  Slack  │  GitHub  │  Google  │  Salesforce  │  Notion  │  ...         │\\n└─────────────────────────────────────────────────────────────────────────┘..."}, {"id": "doc-1767187285969_chunk_2", "score": 0.05980731368639158, "metadata": {"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187285969", "total_chars": 4603}, "content_preview": "0 Users\\n\\n3.2 GPU Infrastructure Options\\n\\n3.3 Pre-Configured Appliance: jAI Box\\n\\nTurnkey hardware appliance for rapid deployment:\\n\\n4. On-Premises AI/ML Stack\\n\\n4.1 Local LLM Options\\n\\n4.2 Inference Stack..."}, {"id": "doc-1767187285969_chunk_3", "score": 0.05647256705655457, "metadata": {"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187285969", "total_chars": 4603}, "content_preview": "6. Regulatory Compliance\\n\\n6.1 Compliance Frameworks Supported\\n\\n6.2 Audit & Logging\\n\\nImmutable Audit Logs: Append-only, cryptographically chained\\n\\nRetention: Configurable 1-7 years, regulatory defaults..."}, {"id": "doc-1767187313610_chunk_16", "score": 0.05609449409875322, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 16, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "tion, audit logging, SOC 2 prep\\n\\nBilling & Metering (2 weeks): Stripe integration, usage tracking, quota enforcement\\n\\nAdmin Dashboard (3 weeks): Customer portal for managing connections, viewing usage..."}]	intelligence_query	0.95	t	36847.362756729126	{"intent": "knowledge_query", "sources": [{"id": "doc-1767187313610_chunk_4", "score": 0.08261281005702026, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 4, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": ")\\n\\nFramework: Fastify (Node.js) or Fiber (Go) for high-performance HTTP\\n\\nProtocol: JSON-RPC 2.0 over HTTP/SSE and STDIO\\n\\nSDK: Official MCP TypeScript/Python SDKs as reference\\n\\nKey Implementation Files..."}, {"id": "doc-1767187313610_chunk_3", "score": 0.07385542023612823, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "RNAL APIs (2,000+)                              │\\n│  Slack  │  GitHub  │  Google  │  Salesforce  │  Notion  │  ...         │\\n└─────────────────────────────────────────────────────────────────────────┘..."}, {"id": "doc-1767187285969_chunk_2", "score": 0.05980731368639158, "metadata": {"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187285969", "total_chars": 4603}, "content_preview": "0 Users\\n\\n3.2 GPU Infrastructure Options\\n\\n3.3 Pre-Configured Appliance: jAI Box\\n\\nTurnkey hardware appliance for rapid deployment:\\n\\n4. On-Premises AI/ML Stack\\n\\n4.1 Local LLM Options\\n\\n4.2 Inference Stack..."}, {"id": "doc-1767187285969_chunk_3", "score": 0.05647256705655457, "metadata": {"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187285969", "total_chars": 4603}, "content_preview": "6. Regulatory Compliance\\n\\n6.1 Compliance Frameworks Supported\\n\\n6.2 Audit & Logging\\n\\nImmutable Audit Logs: Append-only, cryptographically chained\\n\\nRetention: Configurable 1-7 years, regulatory defaults..."}, {"id": "doc-1767187313610_chunk_16", "score": 0.05609449409875322, "metadata": {"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 16, "document_id": "doc-1767187313610", "total_chars": 28406}, "content_preview": "tion, audit logging, SOC 2 prep\\n\\nBilling & Metering (2 weeks): Stripe integration, usage tracking, quota enforcement\\n\\nAdmin Dashboard (3 weeks): Customer portal for managing connections, viewing usage..."}], "agent_id": "research-agent", "mcp_used": true, "rag_used": true, "fast_path": false, "mcp_tools": ["list_gmail_messages", "list_zoho_messages"], "confidence": 0.08261281005702026, "sources_count": 5, "detected_intent": "intelligence_query", "intent_confidence": 0.95}	2026-01-02 13:30:06.52526+00
9ee80e11-45d7-4f4c-8f2b-326aabc83fba	user-1767360709625-47f7b69e	674f04ff-06ec-47f2-a1ce-141590502894	user	Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.	[]	\N	\N	f	\N	{}	2026-01-02 13:31:49.630516+00
0ac3ac49-80a9-48c3-bd48-21d86d436224	4774656c-7e30-425e-9c74-ba497abc3972	674f04ff-06ec-47f2-a1ce-141590502894	assistant	I'd be happy to help you plan a productive day! However, I don't currently have access to your specific meetings, tasks, or messages from the Audio Insight Platform.\n\nTo create an effective schedule, I would need you to share:\n- Your upcoming meetings/appointments\n- Priority tasks or deadlines\n- Any important messages requiring responses\n\nOnce you provide these details, I can help you organize them by priority, suggest optimal time blocks, and recommend breaks to maximize your productivity throughout the day.	[]	general_chat	0.9	f	4970.127582550049	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2026-01-02 13:31:54.609001+00
85d81343-eedb-40d3-a953-ae06a4d8a7df	user-1767365265538-0d0765ab	674f04ff-06ec-47f2-a1ce-141590502894	user	Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.	[]	\N	\N	f	\N	{}	2026-01-02 14:47:45.550006+00
fcbfd6a6-848f-487e-9151-15d7fb8bc45a	96c7ad13-486e-46d3-b61b-6aea861129b3	674f04ff-06ec-47f2-a1ce-141590502894	assistant	I'd be happy to help you create a productive daily schedule! However, I don't currently have access to your specific meetings, tasks, and messages data.\n\nTo create an effective schedule for you, I would need information like:\n- Your existing meetings and their times\n- Priority tasks and deadlines\n- Important messages requiring responses\n- Your preferred work patterns (morning vs. afternoon productivity)\n\nCould you share some of these details, or would you like me to guide you through a general framework for organizing your day based on productivity best practices?	[]	general_chat	0.9	f	7066.246032714844	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9}	2026-01-02 14:47:52.609825+00
9a235aa3-1fcc-40e6-861a-59de858e0898	user-1767614066763-0.7794541354313413	1c030b85-cb9c-46c4-8b7b-dbd157717c7b	user	Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.	[]	\N	\N	f	\N	{}	2026-01-05 11:54:27.023033+00
f7df447f-88ce-4f41-b135-56ee82fb5679	670d7122-14a8-4d75-bdf4-2e7fa460f408	1c030b85-cb9c-46c4-8b7b-dbd157717c7b	assistant	I'd be happy to help you plan a productive day! However, I don't currently have access to your specific meetings, tasks, and messages data from the platform.\n\nTo create an effective schedule, could you share:\n- Your key meetings/appointments today\n- Priority tasks that need completion\n- Any urgent messages requiring responses\n\nOnce you provide these details, I can suggest an optimized daily schedule that balances your commitments and maximizes productivity.	[]	general_chat	0.9	f	7144.789218902588	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9, "custom_agent_requested": false}	2026-01-05 11:54:33.916535+00
0ce7a6b6-ba78-4011-bd20-1d0554b18ae4	user-1767614625875-0.047320075706631326	1feffa54-09c3-447f-9f2e-ad7b527ad378	user	Based on my meetings, tasks, and messages, help me plan my day. Create a schedule that maximizes my productivity.	[]	\N	\N	f	\N	{}	2026-01-05 12:03:45.887335+00
64ef8f12-94f0-4f88-b040-05e34f8188bc	8f6bb0cd-151e-4d81-a42b-01c257da06af	1feffa54-09c3-447f-9f2e-ad7b527ad378	assistant	I'd be happy to help you plan a productive day! However, I don't currently have access to your meetings, tasks, or messages data.\n\nTo create an effective schedule, I would need you to share:\n- Your upcoming meetings and their priorities\n- Your task list with deadlines\n- Any urgent messages requiring responses\n- Your preferred work hours and break times\n\nOnce you provide this information, I can suggest an optimized schedule that balances your commitments and maximizes your productivity!	[]	general_chat	0.9	f	3373.6915588378906	{"intent": "general_chat", "agent_id": "chat-agent", "rag_used": false, "detected_intent": "general_chat", "intent_confidence": 0.9, "custom_agent_requested": false}	2026-01-05 12:03:49.256287+00
\.


--
-- Data for Name: chat_session_permissions; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.chat_session_permissions (id, session_id, user_id, role, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: chat_sessions; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.chat_sessions (id, session_id, user_id, title, is_active, created_at, updated_at, last_message_at, is_public, share_token) FROM stdin;
9c0e83d3-e57a-42cc-a510-01cf9c219d16	session-1767094627140	test_user_123	Test Session	t	2025-12-30 11:37:07.140555+00	2026-01-02 13:20:53.924779+00	2026-01-02 13:20:53.924779+00	f	\N
674f04ff-06ec-47f2-a1ce-141590502894	session-1767360562139-ugzdsroqe	anonymous	New Notebook	t	2026-01-02 13:29:29.671945+00	2026-01-02 14:47:52.613914+00	2026-01-02 14:47:52.613914+00	f	\N
e0c100c5-2e39-4443-8976-62743d264803	session-1767607895009-4wb6wsknf	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:11:35.016583+00	2026-01-05 10:11:35.016583+00	\N	f	\N
8f940b0d-4522-4f50-b18d-8b0d0b25d279	session-1767607895018-bgwjs1xpi	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:11:35.121932+00	2026-01-05 10:11:35.121932+00	\N	f	\N
158105c0-c175-4c8a-826e-5fc34f26b354	session-1767608284965-w8h4rb5dz	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:18:04.971176+00	2026-01-05 10:18:04.971176+00	\N	f	\N
23c9adf0-8797-4722-9650-da4281535b89	session-1767608843031-83h6dj03q	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:27:23.036226+00	2026-01-05 10:27:23.036226+00	\N	f	\N
fcbd9f2b-2fdb-4d26-9b5b-6ab032bfbd97	session-1767609560580-zhhpwcn43	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:39:20.582195+00	2026-01-05 10:39:20.582195+00	\N	f	\N
f50c7470-8d48-494d-96f3-4deb396e963e	session-1767609560569-qvuhjfpnq	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:39:20.634078+00	2026-01-05 10:39:20.634078+00	\N	f	\N
d5c96c24-4ead-497f-8d81-c8ed9568cb19	session-1767609629174-p4gq1uy62	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:40:29.179484+00	2026-01-05 10:40:29.179484+00	\N	f	\N
8ad5a945-68f4-4451-9b64-0735f13f89a2	session-1767609629180-q4xmi6qwd	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:40:29.183365+00	2026-01-05 10:40:29.183365+00	\N	f	\N
97192fa8-094e-4117-9f66-91e81d26f8d6	session-1767610613017-imdth9kow	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:56:53.022631+00	2026-01-05 10:56:53.022631+00	\N	f	\N
9d098a8a-a15b-4270-b00f-b7fecb7f8be5	session-1767610613030-8cvww1tfd	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:56:53.032319+00	2026-01-05 10:56:53.032319+00	\N	f	\N
76887a8d-90dc-4565-95e2-847deb691123	session-1767610664292-pbyxcr4t6	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:57:44.300491+00	2026-01-05 10:57:44.300491+00	\N	f	\N
ab9c8685-f7b8-4438-a71e-d558e79ad197	session-1767610664304-qiyagwzpn	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 10:57:44.31069+00	2026-01-05 10:57:44.31069+00	\N	f	\N
aa302335-1e05-4e5a-a8e3-b8571e6f8dfd	session-1767610899218-85sh2j3e5	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:01:39.224932+00	2026-01-05 11:01:39.224932+00	\N	f	\N
a70fa376-979c-4e9b-ac00-4695b1334722	session-1767610899226-f7h1vh1n5	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:01:39.228787+00	2026-01-05 11:01:39.228787+00	\N	f	\N
a5064166-f8ad-4853-a314-203c9ba24982	session-1767611104461-y0cmilm5n	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:05:04.472328+00	2026-01-05 11:05:04.472328+00	\N	f	\N
8d5811c7-cda8-43c4-ad00-9b2aaf6cb8b8	session-1767611104470-qrkmgj0os	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:05:04.481405+00	2026-01-05 11:05:04.481405+00	\N	f	\N
5172a213-f4e4-4d0a-ae9f-2e20ab6a67f7	session-1767611224000-y1s4q7raq	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:07:04.014298+00	2026-01-05 11:07:04.014298+00	\N	f	\N
41b517cd-8606-4722-8dfe-9bb8ca89a11a	session-1767611224010-sns2nqb9t	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:07:04.028262+00	2026-01-05 11:07:04.028262+00	\N	f	\N
5a1b51ef-d54d-48c6-812d-fd04fbbb7569	session-1767611248319-xxbkbwyvd	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:07:28.326983+00	2026-01-05 11:07:28.326983+00	\N	f	\N
848dfa4c-e60f-4649-95b9-d77f8e5629dc	session-1767611248327-oma7bbrmx	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:07:28.330301+00	2026-01-05 11:07:28.330301+00	\N	f	\N
c27d9b64-935d-49d2-b369-456071bba40a	session-1767613745217-isd2pz9yv	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:49:05.227095+00	2026-01-05 11:49:05.227095+00	\N	f	\N
1c030b85-cb9c-46c4-8b7b-dbd157717c7b	session-1767613745225-shkc0py1h	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 11:49:05.239334+00	2026-01-05 11:54:33.919102+00	2026-01-05 11:54:33.919102+00	f	\N
c45a5f10-8516-4f37-b1b3-ba0fb531bcda	session-1767614506845-9fnkwln8t	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:01:46.852475+00	2026-01-05 12:01:46.852475+00	\N	f	\N
1feffa54-09c3-447f-9f2e-ad7b527ad378	session-1767614506854-nipwpycp9	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:01:46.941423+00	2026-01-05 12:03:49.259531+00	2026-01-05 12:03:49.259531+00	f	\N
30019dce-2784-436d-be79-e421dcc7c8ea	session-1767614690449-c2nojq8ym	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:04:50.454986+00	2026-01-05 12:04:50.454986+00	\N	f	\N
c3bf816b-a252-4b52-a423-0050fb65161f	session-1767614690455-msdijpxf9	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:04:50.459001+00	2026-01-05 12:04:50.459001+00	\N	f	\N
003267df-a871-4662-9154-c5a0aa1e5ade	session-1767616315171-24ufw7beg	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:31:55.178407+00	2026-01-05 12:31:55.178407+00	\N	f	\N
a411ac33-f051-4c14-b218-81bccb0adf01	session-1767616315178-5n6yfnfkl	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:31:55.249191+00	2026-01-05 12:31:55.249191+00	\N	f	\N
3ad014dc-8103-4469-a8c1-71c54a5fbf71	session-1767616994589-a8z38a4at	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:43:14.595829+00	2026-01-05 12:43:14.595829+00	\N	f	\N
0453e340-1dc5-4c51-afde-0bae1f2ced92	session-1767616994595-tku3ldoek	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:43:14.659824+00	2026-01-05 12:43:14.659824+00	\N	f	\N
46042cac-8592-40af-9bc9-c6a2fb10a415	session-1767617831679-aypqve1ss	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:57:11.687435+00	2026-01-05 12:57:11.687435+00	\N	f	\N
3b8135de-af41-4233-9edd-473da55d98a5	session-1767617831688-ceh9bl0p6	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 12:57:11.748106+00	2026-01-05 12:57:11.748106+00	\N	f	\N
4de01d37-841c-4b7e-bbd3-de9178cd3bf4	session-1767620626787-ivq3iag9m	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 13:43:46.791732+00	2026-01-05 13:43:46.791732+00	\N	f	\N
a25e633a-c04d-470d-9e83-0c7ada66016f	session-1767620626772-r64u2q9d8	user_3746WAdU5Cv28JFRU9jnxYt5Jda	New Notebook	t	2026-01-05 13:43:46.847339+00	2026-01-05 13:43:46.847339+00	\N	f	\N
\.


--
-- Data for Name: conversation_permissions; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.conversation_permissions (id, conversation_id, user_id, role, created_at) FROM stdin;
4cd8040e-2e42-4a84-af1c-37f8bad10da6	9a222645-cd34-45c0-be91-c25e4739a2d3	user_37Z0xxfAlICt2QEQ3dWpSLbNmcW	editor	2025-12-30 12:06:51.395961
\.


--
-- Data for Name: conversations; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.conversations (id, user_id, title, document_ids, is_public, share_token, created_at, updated_at) FROM stdin;
588c6f44-aae0-4102-94ed-d9680139a82c	user_3746WAdU5Cv28JFRU9jnxYt5Jda	Shared Chat	[]	f	\N	2025-12-30 12:06:33.354868	2025-12-30 12:06:33.354874
88476901-379c-44a7-bce9-8ff14b7e7e46	user_3746WAdU5Cv28JFRU9jnxYt5Jda	Shared Chat	[]	f	\N	2025-12-30 12:06:33.376396	2025-12-30 12:06:33.376402
2ee34bb8-a964-4de6-98a7-993ab838a4aa	user_3746WAdU5Cv28JFRU9jnxYt5Jda	Shared Chat	[]	f	\N	2025-12-30 12:06:36.462906	2025-12-30 12:06:36.46291
9a222645-cd34-45c0-be91-c25e4739a2d3	user_3746WAdU5Cv28JFRU9jnxYt5Jda	Shared Chat	[]	f	\N	2025-12-30 12:06:36.510704	2025-12-30 12:06:36.51071
\.


--
-- Data for Name: daily_briefings; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.daily_briefings (id, user_id, briefing_date, time_range_start, time_range_end, summary, data_snapshot, insights, status, processing_time_ms, error_message, created_at, updated_at) FROM stdin;
719df45d-128b-4329-b05b-3c4b1ca71215	demo@intellibooks.com	2026-01-02	2025-12-26 12:11:26.456555+00	2026-01-02 12:11:26.456555+00	{"counts": {"tasks": 0, "emails": 0, "meetings": 0, "messages": 0, "documents": 0, "total_activities": 0}, "time_range": {"end": "2026-01-02T18:20:19.279565", "hours": 168, "start": "2025-12-26T18:20:19.279565"}}	{"sources": [], "activity_ids": [], "collection_timestamp": "2026-01-02T18:20:19.849849"}	{}	ready	\N	\N	2026-01-02 12:11:27.056658+00	2026-01-02 12:50:19.891869+00
8e8dfe3c-8b4a-42ec-b692-64963c424822	vaibhav.srivastava@jaiinfoway.com	2026-01-02	2026-01-01 12:58:02.071661+00	2026-01-02 12:58:02.071661+00	{"counts": {"tasks": 11, "emails": 10, "meetings": 12, "messages": 11, "documents": 6, "total_activities": 50}}	{"activity_ids": ["test-0-1767329882.071661", "test-1-1766995082.071661", "test-2-1767250682.071661", "test-3-1767268682.071661", "test-4-1767124682.071661", "test-5-1767070682.071661", "test-6-1766966282.071661", "test-7-1766883482.071661", "test-8-1766757482.071661", "test-9-1767236282.071661", "test-10-1766944682.071661", "test-11-1767351482.071661", "test-12-1766991482.071661", "test-13-1766815082.071661", "test-14-1766923082.071661", "test-15-1766951882.071661", "test-16-1766851082.071661", "test-17-1767351482.071661", "test-18-1766840282.071661", "test-19-1766771882.071661", "test-20-1767117482.071661", "test-21-1767239882.071661", "test-22-1766894282.071661", "test-23-1767045482.071661", "test-24-1767344282.071661", "test-25-1766966282.071661", "test-26-1766926682.071661", "test-27-1767315482.071661", "test-28-1766861882.071661", "test-29-1767229082.071661", "test-30-1766764682.071661", "test-31-1766933882.071661", "test-32-1767070682.071661", "test-33-1766926682.071661", "test-34-1767135482.071661", "test-35-1767149882.071661", "test-36-1767160682.071661", "test-37-1767290282.071661", "test-38-1767182282.071661", "test-39-1766915882.071661", "test-40-1767193082.071661", "test-41-1766797082.071661", "test-42-1766825882.071661", "test-43-1766894282.071661", "test-44-1766951882.071661", "test-45-1766912282.071661", "test-46-1766865482.071661", "test-47-1766980682.071661", "test-48-1767023882.071661", "test-49-1767085082.071661"], "collection_timestamp": "2026-01-02T18:28:02.216239"}	{}	ready	\N	\N	2026-01-02 12:58:02.216701+00	2026-01-02 12:58:02.216701+00
3b418de7-6422-4342-b004-801d591d9f54	user_3746WAdU5Cv28JFRU9jnxYt5Jda	2026-01-02	2026-01-01 13:21:23.785786+00	2026-01-02 13:21:23.785786+00	{"counts": {"task": 16, "email": 30, "meeting": 3, "message": 14, "document": 3}, "time_range": {"end": "2026-01-02T19:15:04.782523", "hours": 168, "start": "2025-12-26T19:15:04.782523"}, "entity_counts": {"people": 0, "topics": 0, "clients": 0, "projects": 0}, "insight_count": 0, "correlation_count": 0}	{"sources": ["slack", "local", "zoom", "clickup", "gmail", "zoho"], "activity_ids": ["email_zoho_1767360205332119000", "email_zoho_1767360201314110100", "email_zoho_1767360195120118200", "email_zoho_1767360191124119001", "email_zoho_1767360089803119000", "email_zoho_1767360083535119000", "email_zoho_1767360081430118200", "email_zoho_1767360079484119000", "email_zoho_1767355059082110100", "email_zoho_1767351125393119000", "email_gmail_19b7d58de4bb3351", "email_gmail_19b7cf3f9029c275", "email_gmail_19b7a8bcb7bb21b5", "email_gmail_19b7a5dab989c351", "email_gmail_19b7a5da66c688b3", "email_gmail_19b7a189afbd6fdf", "email_gmail_19b7b01d54398da1", "email_gmail_19b786b264261b07", "email_gmail_19b75c9a20b6464a", "email_gmail_19b746d7d38cff26", "email_gmail_19b7453a3e9d7216", "email_gmail_19b73d2fb9bfc2ae", "email_gmail_19b73d29bbe75246", "email_gmail_19b7366f3adbbd79", "email_gmail_19b732bba1021f43", "email_gmail_19b71492a02ae7ba", "email_gmail_19b7012f74d231aa", "email_gmail_19b6fb67cc8909c0", "email_gmail_19b6fa3343eaec6b", "email_gmail_19b70820d296ef3e", "message_slack_1767348525.744399", "message_slack_1767348517.889989", "message_slack_1767183707.190989", "message_slack_1767173571.519849", "message_slack_1767173499.608149", "message_slack_1767173439.210279", "message_slack_1767173439.148349", "message_slack_1767173439.086639", "message_slack_1767173439.024389", "message_slack_1767173438.947589", "message_slack_1767173365.265139", "message_slack_1767173312.399959", "message_slack_1767172976.271679", "message_slack_1767013727.184509", "task_clickup_86d1dxeup", "task_clickup_86d1dxeum", "task_clickup_86d1dxeuq", "task_clickup_86d1dxeur", "task_clickup_86d1dxey3", "task_clickup_86d1dxey2", "task_clickup_86d1dxey1", "task_clickup_86d1dxey0", "task_clickup_86d1dxexz", "task_clickup_86d1dxexx", "task_clickup_86d1dxexy", "task_clickup_86d1dxexw", "task_clickup_86d1dxexv", "task_clickup_86d1dxeuw", "task_clickup_86d1dxeuv", "task_clickup_86d1dxeuu", "meeting_zoom_95307579836", "meeting_zoom_95222840220", "meeting_zoom_93408101057", "document_local_doc-1767187313610", "document_local_doc-1767187311565", "document_local_doc-1767187285969"], "processing_summary": {"by_type": {"task": 16, "email": 30, "meeting": 3, "message": 14, "document": 3}, "by_source": {"zoho": 10, "zoom": 3, "gmail": 20, "local": 3, "slack": 14, "clickup": 16}, "entity_counts": {"people": 0, "topics": 0, "clients": 0, "projects": 0}, "insight_count": 0, "total_activities": 66, "correlation_count": 0}, "collection_timestamp": "2026-01-02T19:15:04.782523"}	{}	ready	\N	\N	2026-01-02 13:21:23.786224+00	2026-01-02 13:45:04.783704+00
31cbf697-08e9-4df2-934d-236c75ce79bf	user_3746WAdU5Cv28JFRU9jnxYt5Jda	2026-01-05	2026-01-04 09:56:56.832223+00	2026-01-05 09:56:56.832223+00	{"counts": {"task": 16, "email": 30, "meeting": 3, "message": 14, "document": 3}, "time_range": {"end": "2026-01-05T16:16:06.741267", "hours": 168, "start": "2025-12-29T16:16:06.741267"}, "entity_counts": {"people": 0, "topics": 0, "clients": 0, "projects": 0}, "insight_count": 0, "correlation_count": 0}	{"sources": ["local", "clickup", "slack", "zoho", "zoom", "gmail"], "activity_ids": ["email_zoho_1767602129904125600", "email_zoho_1767602126269110800", "email_zoho_1767602121524118200", "email_gmail_19b8a8d228e11dc1", "email_gmail_19b89888089f88ad", "email_gmail_19b882262b40e97f", "email_gmail_19b83f779f2e5c6a", "email_gmail_19b832969e15abea", "email_gmail_19b80bc0270eac4e", "email_gmail_19b7f332f5069536", "email_zoho_1767362877219110800", "email_zoho_1767348530449125600", "email_zoho_1767348510132125600", "email_zoho_1767348476459119000", "email_zoho_1767348434440110500", "email_zoho_1767348353767125600", "email_gmail_19b7efee25a44b17", "email_zoho_1767326312108108900", "email_gmail_19b7d58de4bb3351", "email_gmail_19b7cf3f9029c275", "email_gmail_19b7a8bcb7bb21b5", "email_gmail_19b7a5dab989c351", "email_gmail_19b7a5da66c688b3", "email_gmail_19b7a189afbd6fdf", "email_gmail_19b7b01d54398da1", "email_gmail_19b786b264261b07", "email_gmail_19b75c9a20b6464a", "email_gmail_19b746d7d38cff26", "email_gmail_19b7453a3e9d7216", "email_gmail_19b73d2fb9bfc2ae", "message_slack_1767348525.744399", "message_slack_1767348517.889989", "message_slack_1767183707.190989", "message_slack_1767173571.519849", "message_slack_1767173499.608149", "message_slack_1767173439.210279", "message_slack_1767173439.148349", "message_slack_1767173439.086639", "message_slack_1767173439.024389", "message_slack_1767173438.947589", "message_slack_1767173365.265139", "message_slack_1767173312.399959", "message_slack_1767172976.271679", "message_slack_1767013727.184509", "task_clickup_86d1dxeup", "task_clickup_86d1dxeum", "task_clickup_86d1dxeuq", "task_clickup_86d1dxeur", "task_clickup_86d1dxey3", "task_clickup_86d1dxey2", "task_clickup_86d1dxey1", "task_clickup_86d1dxey0", "task_clickup_86d1dxexz", "task_clickup_86d1dxexx", "task_clickup_86d1dxexy", "task_clickup_86d1dxexw", "task_clickup_86d1dxexv", "task_clickup_86d1dxeuw", "task_clickup_86d1dxeuv", "task_clickup_86d1dxeuu", "meeting_zoom_95307579836", "meeting_zoom_95222840220", "meeting_zoom_93408101057", "document_local_doc-1767187285969", "document_local_doc-1767187311565", "document_local_doc-1767187313610"], "processing_summary": {"by_type": {"task": 16, "email": 30, "meeting": 3, "message": 14, "document": 3}, "by_source": {"zoho": 10, "zoom": 3, "gmail": 20, "local": 3, "slack": 14, "clickup": 16}, "entity_counts": {"people": 0, "topics": 0, "clients": 0, "projects": 0}, "insight_count": 0, "total_activities": 66, "correlation_count": 0}, "collection_timestamp": "2026-01-05T16:16:06.741267"}	{}	ready	\N	\N	2026-01-05 09:56:56.83215+00	2026-01-05 10:46:06.747186+00
\.


--
-- Data for Name: document_embeddings; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.document_embeddings (id, document_id, chunk_id, session_id, content, embedding, metadata, created_at, updated_at) FROM stdin;
c9b1a5b1-63e4-48b6-bcca-1fed3901fbca	doc-1767187285969	doc-1767187285969_chunk_0	default	jAI\n\nUnified Intelligence Portal\n\nDocument 3: On-Premises Deployment\n\n& Hardware Architecture\n\nAIR-GAPPED • HARDWARE-ATTACHED • REGULATED INDUSTRIES\n\nBanking • Insurance • Healthcare • Government • Defense\n\nVersion 1.0 | December 2024 | Jai Infoway\n\n1. Executive Summary: The On-Prem Moat\n\njAI's on-premises deployment capability is the definitive competitive moat for regulated industries. While competitors like Glean, Notion AI, and Microsoft Copilot are cloud-only or have limited on-prem options, jAI offers:\n\n100% Air-Gapped Operation: Zero data leaves customer premises\n\nCustomer-Owned Hardware: Full control over compute and storage\n\nLocal LLM Inference: On-premises GPU clusters running Llama, Mistral, or fine-tuned models\n\nHardware Security Modules: FIPS 140-2/3 validated encryption\n\nRegulatory Compliance: HIPAA, PCI-DSS, FedRAMP, SOX, GDPR, CCPA built-in\n\n1.1 Competitive Differentiation\n\n1.2 Target Industries & Use Cases\n\n2. Deployment Models\n\n2.1 Deployment Options Matrix	[-0.01519087,-0.04928969,-0.037862513,-0.060450684,0.091928124,-0.07642217,-0.029907504,-0.00633242,-0.047809504,-0.02407967,-0.010593221,0.043092273,0.025460897,-0.043464065,0.103590496,-0.061046887,0.081767164,-0.121935,-0.034955353,-0.112997994,-0.05139971,-0.034597743,-0.0077333357,-0.04097134,-0.041295763,0.017145457,0.017787877,-0.028984943,-0.031822275,-0.0744734,-0.06237274,0.04348023,0.012021592,0.0052578673,-0.038746767,-0.010512213,0.03172529,0.06996945,-0.056712057,-0.10204758,-0.015544109,-0.120731205,-0.045572385,0.015827151,0.015494629,-0.08044567,-0.015331125,-0.030524163,0.0034448272,0.02585273,-0.06438155,0.021009976,-0.00936611,0.07450436,-0.08242826,-0.028227812,0.02791104,0.010924606,-0.028835783,0.0024935673,-0.011902751,-0.035781436,0.010870591,0.06356582,-0.0037875702,-0.008121648,0.07333605,0.0036029913,0.03402425,-0.0049261716,0.021028785,-0.028251538,-0.01569969,0.011225188,-0.016003055,0.0507078,0.068753675,0.031607937,0.18064459,-0.033922225,0.036240194,0.018185865,0.00046955975,0.04869453,-0.092635624,-0.051177237,-0.031996332,0.011826949,-0.0016221778,-0.001156184,0.09307146,0.042377144,0.012172654,0.03949574,0.00944553,-0.013257665,0.009366569,-0.016763916,-0.027137306,0.018289868,0.018679682,-0.024707433,0.012026029,-0.02342636,-0.03263163,0.008416803,-0.024612956,-0.023862245,0.115064204,0.011924847,-0.024843918,0.06318613,-0.00026810303,-0.08401764,-0.05970831,0.025579408,-0.082446076,0.02684814,0.09573267,0.0336377,-0.01825643,0.041025348,0.049045824,-0.043680076,0.038851596,0.0028018812,-0.16155973,5.2084263e-33,-0.08789999,-0.037461717,-0.00084763166,-0.053234287,-0.00834136,-0.07760632,0.012791983,-0.03792328,-0.0916148,0.06729855,-0.09416331,0.023102935,-0.042891614,0.0075674593,0.17073348,-0.07716148,-0.012487755,-0.032992613,0.051256187,-0.042262007,0.076417305,-0.036897454,-0.004981595,0.022030726,0.15511191,0.016004646,0.029566832,0.056793727,0.02895197,0.10547146,-0.0456367,-0.018500507,0.019922765,0.0077848607,0.002384543,0.034473952,-0.06342399,-0.08190478,-0.029068703,-0.046108827,-0.009040353,0.040718026,-0.023230202,-0.10522479,-0.04188235,-0.08180018,-0.04071354,0.0047078673,0.0040621287,0.09904616,-0.05272563,0.02221781,0.020095807,-0.028378181,0.011434517,0.014397297,-0.0064920583,-0.061521646,0.076956674,0.045595504,-0.064182885,-0.025727892,-0.064509615,0.021163832,-0.032337952,0.05188135,0.036191553,-0.01961989,-0.0067175017,0.07994728,-0.015371323,0.03192235,0.005521435,-0.025882823,0.0037716895,-0.03407248,0.02646181,0.05245851,-0.019631673,-0.035207685,-0.0333713,0.064201795,-0.0011984502,0.037853684,0.018119141,0.0014751246,0.0068209525,0.042751834,-0.10560759,0.00290361,-0.021458102,0.040523928,0.09409134,0.05097583,-0.05778842,-5.4265775e-33,-0.040838774,-0.029822076,0.001254136,0.06952036,0.007815849,0.01666705,0.060257234,-0.012703315,0.029045597,-0.0151792625,-0.104408875,0.027216805,0.035445213,-0.053583033,0.041366555,-0.021287825,-0.067612775,-0.05126399,0.009282125,0.05373964,0.007095776,0.01112312,-0.013042582,0.05640246,-0.0094572175,-0.014009659,-0.10509743,0.060387943,0.009341732,0.012489251,-0.020402877,-0.044258717,-0.025009237,0.06252738,-0.010173514,-0.11155766,0.108376235,-0.008248728,-0.011321823,-0.0011237221,0.039171945,0.052919276,-0.09210256,0.032273013,-0.014235343,0.07164965,0.0076577878,0.009525436,-0.029120596,-0.120180644,0.0031500044,0.018146146,0.0028434526,0.08731365,-0.011658247,0.029383663,0.09880979,0.09004088,-0.10861735,0.043970138,0.07655229,-0.050180007,0.032368384,0.017796338,0.07123979,0.028419772,0.034501538,0.06759448,-0.07487776,-0.036373004,0.012507258,-0.04795059,-0.028041523,0.0002356751,0.021884099,0.015389953,-0.02801889,-0.061781436,-0.05052801,0.076896906,0.051632304,-0.003966548,-0.040999386,0.06370536,0.0662591,-0.017403912,0.06648762,-0.033919495,0.04527077,0.041318696,-0.13521144,-0.0031144738,-0.051165063,0.042064007,-0.022809854,-5.5053736e-08,-0.019929381,0.00498172,0.031350832,0.013258481,-0.019773647,0.001696431,-0.017786713,-0.024742778,0.040991183,0.0010393702,0.07739661,-0.029858282,-0.06190875,-4.1940482e-05,0.0045908703,0.042115692,-0.034144446,0.08242434,-0.023730766,-0.001074072,0.0015081214,0.04049011,-0.019985931,0.008600008,0.058585554,-0.0076468806,-0.03786351,-0.0048281923,0.08311904,0.043166697,-0.17087081,-0.016912328,0.0654958,-0.033834692,-0.028034722,-0.02428778,0.061686896,0.02096917,0.068429485,0.06413538,0.011957832,-0.022020822,-0.029487286,-0.029120585,0.04373464,0.016720964,-0.075299546,-0.03756863,-0.029088775,0.012337293,0.048426077,0.019671679,-0.006199266,0.053571053,0.058175605,-0.00037955266,-0.012017091,0.0036891592,0.08350662,0.044722464,0.10542249,-0.036098797,0.048438244,-0.018629411]	{"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 0, "document_id": "doc-1767187285969", "total_chars": 4603}	2025-12-31 13:21:42.581378+00	2025-12-31 13:21:42.581378+00
7b25683f-aff3-4bf3-b112-6ea079387793	doc-1767187285969	doc-1767187285969_chunk_1	default	ption\n\nRegulatory Compliance: HIPAA, PCI-DSS, FedRAMP, SOX, GDPR, CCPA built-in\n\n1.1 Competitive Differentiation\n\n1.2 Target Industries & Use Cases\n\n2. Deployment Models\n\n2.1 Deployment Options Matrix\n\n2.2 Full On-Premises Architecture\n\nComplete infrastructure deployed within customer's data center with no external dependencies.\n\n2.3 Air-Gapped Deployment\n\nFor classified environments and maximum security:\n\nOffline Installation: USB/DVD media with signed packages\n\nModel Delivery: Physical shipment of encrypted model weights\n\nUpdate Process: Quarterly update packages via secure courier\n\nLicense Validation: Offline license file, no phone-home\n\nSupport: On-site personnel or secure remote (Tempest-certified)\n\n3. Hardware Specifications\n\n3.1 Reference Architecture: 1,000 Users\n\n3.2 GPU Infrastructure Options\n\n3.3 Pre-Configured Appliance: jAI Box\n\nTurnkey hardware appliance for rapid deployment:\n\n4. On-Premises AI/ML Stack\n\n4.1 Local LLM Options\n\n4.2 Inference Stack	[-0.05252325,-0.059329845,0.024674546,-0.09124284,0.0076523465,0.00960043,-0.013430693,0.04606369,-0.099632904,0.037878968,0.035922308,-0.006519288,-0.02986609,-0.0153047545,0.045548428,-0.073209845,0.08686032,-0.06750849,-0.00054670894,-0.03081464,-0.009673804,0.029983912,-0.040607344,-0.01393502,-0.073310785,0.019973015,0.036409922,0.025547694,-0.044366866,-0.057256896,-0.06849795,0.013006149,0.028498989,0.008230482,0.020191606,-0.031569686,0.08251626,-0.013857961,0.0030938156,-0.07973692,0.016521381,-0.11855303,-0.057170466,0.058711357,0.04920887,-0.08484877,0.06510484,-0.03969856,0.014256656,-0.026805881,-0.02345178,-0.030836213,0.008021564,0.07165903,-0.10585152,-0.05493052,0.034297813,0.01055074,0.023502737,-0.070231035,0.019125083,-0.01999884,-0.08751654,0.09977605,0.0034646173,-0.0053710435,0.0054575186,-0.0025113781,0.09066122,-0.049785655,-0.07611792,0.01710302,0.05116229,0.05297967,-0.065996915,0.05181425,0.049687427,-0.066743575,0.12226437,-0.047771145,0.02807515,0.02969571,-0.014091008,0.031244874,-0.01856335,-0.020063162,-0.03430622,0.042202767,-0.015238172,-0.07890447,0.09815026,0.028958714,0.049918287,0.0153916655,-0.025587788,0.0047571016,-0.0008262975,-0.046139926,-0.04729317,0.021380642,0.0015920006,-0.012959219,-0.025494803,0.022899635,-0.077651,0.014119958,-0.040202804,-0.006964197,0.065649055,0.015158333,-0.06338812,0.07988396,-0.07432358,-0.105129816,-0.039303064,0.020117868,-0.112102345,0.025694055,0.12284049,0.026863068,-0.026822714,-0.08444939,0.008456158,-0.047434818,0.068959184,0.016846577,-0.00550163,9.937065e-33,-0.052437063,0.07344568,-0.051661443,-0.00024158337,0.016104149,0.013002881,-0.018578462,-0.021794133,-0.032467723,0.04533243,-0.024240466,0.0659626,-0.056192167,0.0349648,0.14916052,-0.045113117,-0.05906676,0.0970131,0.05465033,0.039017756,0.01830204,-0.067187615,0.01886399,0.08675116,0.114377856,0.07251822,0.0050172852,-0.0016291685,0.041928075,0.058988303,-0.0018176666,0.007597942,0.061560884,-0.008735613,0.0055785505,-0.0013962652,-0.10855244,-0.10840237,-0.009383651,-0.011370448,-0.040019955,0.02141694,-0.019393856,-0.008287513,0.024827177,-0.067677304,-0.0014119764,-0.015637873,0.030314814,0.05004804,-0.041807227,-0.0046648965,-0.054827742,-0.022364933,0.015049363,-0.013275373,0.008219861,-0.05703191,0.07487968,0.09242931,-0.030898523,0.007171063,-0.0075934776,-0.011112034,0.025365464,-0.009646527,-0.00886723,-0.06429819,0.05856729,0.03232888,-0.044942487,-0.0022420494,0.033959635,0.0013024549,0.047987558,-0.002480725,-0.033493627,0.028126033,-0.04802286,-0.063533455,-0.153542,0.054936726,0.0012359681,0.13089326,0.073533304,-0.011067216,-0.017694918,0.03154117,-0.08314473,0.01740656,0.004174828,0.042184435,0.0006687432,0.0480136,-0.060707606,-9.237378e-33,-0.05579215,0.007275286,-0.03129641,0.03487101,-0.027301067,-0.043990996,-0.0024459998,0.025411306,0.07138118,0.008647617,-0.01113508,-0.013451315,0.06384499,-0.01603269,-0.0032784545,-0.0014235625,-0.06673356,-0.05249593,0.0016973853,0.021156557,0.08476997,0.019078568,-0.055178452,0.094126984,0.01936823,-0.0019522046,-0.11306614,0.0028046952,0.067325115,-0.0072921044,-0.024501493,0.01010611,0.02867871,0.057026096,-0.05665233,-0.037928846,0.088590056,0.048244786,0.030627009,0.042921588,0.108412,-0.018218746,-0.10624619,0.0010829382,-0.059852824,-0.06126644,0.037275273,0.0041148933,-0.026371388,-0.058406398,-0.05885258,-0.054652363,0.024329312,0.019291218,-0.005635158,0.017108427,0.059808657,0.02055038,-0.06400541,0.041105673,0.121230796,0.014478875,0.042308357,0.02610217,0.026499035,0.0024976274,0.06738884,0.06422193,-0.09244172,0.039763216,-0.012747593,-0.05764305,0.018223966,-0.04747217,-0.0039738244,-0.05808102,-0.03697521,-0.09077955,-0.06613827,0.016959691,-0.063730694,-0.012526602,-0.031746414,0.06522146,0.07820956,0.0015189457,0.08154326,-0.09453195,0.02089718,0.034708764,-0.12851974,-0.010970357,-0.03484025,0.034873415,-0.025537785,-6.4378355e-08,0.0015458035,0.04051581,0.0076257824,0.02933243,-0.023541315,0.0007380106,0.011910965,0.0023892054,0.030230131,-0.0051008714,0.09400082,-0.08660234,-0.05836083,0.024571724,0.022975467,0.07023623,-0.049030025,0.06952727,-0.100693904,-0.048347175,-0.01502891,0.0390305,0.008448884,-0.0027670972,0.042121682,0.03321308,0.0094088,0.039880875,0.0710576,0.056984313,-0.057202805,-0.028155247,0.036042064,-0.018157266,-0.020958556,0.016692221,0.015375835,0.004708372,0.07861582,0.04651376,-0.04217055,-0.044622865,-0.06308574,0.02463594,0.095024385,-0.008775596,-0.12833218,-0.05526146,-0.0056103603,-0.022868263,-0.0007280396,-0.0046649505,-0.056441527,0.051716298,0.036274306,0.07854121,-0.007385669,-0.004161105,0.07061213,0.055226076,0.0857063,-0.046256322,0.000917514,-0.027540566]	{"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 1, "document_id": "doc-1767187285969", "total_chars": 4603}	2025-12-31 13:21:42.590174+00	2025-12-31 13:21:42.590174+00
2d0bd578-e7c5-4181-8ebd-1eddeaa9d978	doc-1767187285969	doc-1767187285969_chunk_2	default	0 Users\n\n3.2 GPU Infrastructure Options\n\n3.3 Pre-Configured Appliance: jAI Box\n\nTurnkey hardware appliance for rapid deployment:\n\n4. On-Premises AI/ML Stack\n\n4.1 Local LLM Options\n\n4.2 Inference Stack\n\n4.3 Voice Processing (On-Prem)\n\n5. Security Architecture\n\n5.1 Hardware Security Module (HSM) Integration\n\nAll cryptographic operations use FIPS 140-2 Level 3 (or higher) validated HSMs:\n\n5.2 Network Security\n\nNetwork Segmentation: Separate VLANs for GPU, app, data, management\n\nMicro-segmentation: Calico or Cilium network policies in Kubernetes\n\nEast-West Firewall: All inter-service traffic inspected\n\nmTLS Everywhere: Service mesh (Istio/Linkerd) with mandatory mTLS\n\nZero Trust: No implicit trust, continuous verification\n\nDDoS Protection: On-prem WAF (F5 ASM, Imperva)\n\n5.3 Data Protection\n\n6. Regulatory Compliance\n\n6.1 Compliance Frameworks Supported\n\n6.2 Audit & Logging\n\nImmutable Audit Logs: Append-only, cryptographically chained\n\nRetention: Configurable 1-7 years, regulatory defaults	[-0.0171789,-0.0096636005,0.03835767,-0.03875906,0.028547721,-0.05432403,-0.04728808,-0.0033691865,-0.00405236,0.024072079,-0.023646368,-0.030754501,-0.007266973,-0.012564874,0.072261624,-0.032591194,0.08909285,-0.023779036,-0.014882964,-0.09215479,0.022198899,-0.036112588,-0.026096672,-0.026858337,-0.054361988,-0.020361736,0.040108968,0.014655524,-0.052826118,-0.073321946,-0.041586377,0.018018732,0.016426966,-0.0021550742,-0.07092505,0.015931593,0.0622795,-0.07772759,-0.046503674,-0.03399612,0.01285108,-0.13747744,-0.05909945,0.013231058,-0.0201071,-0.07891889,0.025622943,-0.06670042,0.020489177,-0.024792379,0.041127585,0.0040089977,0.029834181,0.057483956,-0.08179699,-0.053832494,-0.02548075,0.015759226,0.10004485,0.005843322,0.009532586,-0.02803623,-0.04104436,0.08550458,-0.058106337,0.016680943,0.043708354,-0.019886458,0.05925115,0.03483909,-0.018821646,0.001983842,-0.0017126001,-0.026641194,-0.025075559,0.057472814,0.036531433,-0.03510448,0.08834565,-0.039385807,0.01288777,0.04527851,0.022555625,0.0075060884,-0.042555872,-0.007909745,-0.048061393,0.003802349,0.010797689,-0.047075454,0.07638878,0.040031943,0.0039434773,0.012819155,0.08410787,0.0052474667,-0.071813546,-0.050303243,-0.07607996,0.024264473,-0.011603856,-0.0533941,0.0055421623,0.036025546,0.034801513,0.029913718,-0.04109097,0.01602682,-0.008565345,0.014185311,-0.005418348,0.057820927,-0.021496534,-0.0045579276,0.041771803,0.016921874,-0.045729384,-0.039269693,0.10011645,0.08536892,-0.034080457,-0.042950556,0.03150266,-0.039042573,0.006618517,0.054246195,-0.05854864,1.120375e-32,-0.03193635,0.02535796,-0.015339152,-0.06840061,0.034635104,-0.065567434,0.032078914,-0.03610171,-0.05292533,-0.021060111,-0.071365334,0.10622934,-0.004971766,-0.009394817,0.14877069,-0.031414352,-0.03396804,0.0009847437,0.09578047,0.026225977,0.032479603,-0.07302183,0.05179514,0.02007312,0.10363619,0.058152143,-0.0044236253,-0.020674592,0.019292023,0.07389208,-0.07259665,-0.048369057,0.02189542,0.0052413973,-0.06684809,0.06653048,-0.081622146,-0.053765334,-0.06058278,-0.026301468,-0.008339492,-0.009341617,-0.020716213,-0.057365485,-0.023347327,-0.058143143,-0.017338293,0.017855715,-0.027908295,0.095096074,-0.071438834,0.0028172527,-0.003264354,-0.04274937,0.053857833,-0.015940085,0.08099478,-0.005242011,0.0061063995,0.12602125,-0.046438757,0.0021955187,-0.029830934,0.00742448,-0.0060468772,-0.0001154511,-0.036042776,0.00068420486,-0.018822638,0.0031231432,-0.053485777,0.011088439,0.06179507,0.07648955,0.014614074,-0.018553017,-0.016886089,0.009630492,-0.058551542,0.014797973,-0.039954666,0.03692908,0.0139158415,0.07785555,0.01778567,-0.024325619,0.016289711,0.013071956,-0.086210035,0.056644186,-0.037347548,0.0039207293,0.12900609,0.0965101,-0.12421844,-1.01813775e-32,-0.01753434,0.029415768,0.048233375,0.10830989,-0.039885953,0.0049683996,0.06280342,0.0060269088,0.059967626,-0.014847583,-0.0071698027,-0.00015488673,0.11590107,-0.03806769,0.0041623274,-0.06832464,-0.06401246,-0.060283095,-0.016535578,-0.0011478444,0.020100186,0.10327143,-0.039391022,0.063983224,-0.05169731,0.024034934,-0.06478082,-0.03426946,-0.062436003,0.00699897,-0.022224741,-0.04056328,0.03888653,0.0053000054,0.03222515,-0.07167918,0.1332358,0.07990536,0.06087529,-0.01377216,0.09804185,0.06134236,0.005499214,0.009221454,-0.044422098,0.007856703,0.0181758,0.008777096,-0.051962685,-0.09606783,-0.08435287,-0.024418078,-0.023172487,0.09277783,-0.061834455,0.020472925,0.06818402,0.08581988,-0.044262577,0.07342128,0.06093366,-0.07933667,0.04261407,0.04139035,0.106654495,-0.00079572166,-0.016879654,0.049868733,-0.034104083,0.036250126,-0.020232346,-0.06384077,-0.029380284,-0.03735633,0.011456725,-0.042132035,-0.058640517,-0.092237875,-0.032048203,0.018076638,-0.0069987574,-0.006325812,-0.10756543,0.023293229,0.087830216,-0.031786233,0.08686552,-0.071686216,0.092837326,-0.026688188,-0.113435306,-0.012021452,-0.071623884,0.0938833,-0.030454917,-6.543854e-08,0.05215664,0.018218279,0.010485802,0.031040194,0.03792307,0.02835053,-0.018766265,-0.083400615,0.038785525,0.026009174,0.033095594,-0.039044607,-0.08511936,-0.03695297,0.03511363,0.018051079,-0.03286088,0.08216026,-0.015921487,-0.06327544,-0.013238784,-0.0103064645,-0.015672531,0.005099298,0.080234185,0.013843315,0.061877284,0.00095873553,0.07350173,0.11249758,-0.13228466,-0.026651809,-0.01645883,0.017344004,-0.030119007,0.044612363,-0.06876303,0.04849415,0.074113764,0.07335326,-0.04756108,-0.029689582,-0.02189464,-0.014876153,-0.03844228,0.04623507,-0.094365835,-0.006467942,-0.023322184,-0.02347508,0.006289572,0.0033501366,-0.024410771,0.07628542,0.041129638,0.023902731,0.021195725,-0.07404967,0.11046522,0.019889938,0.079702646,-0.024609786,-0.057547808,-0.036511764]	{"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187285969", "total_chars": 4603}	2025-12-31 13:21:42.592842+00	2025-12-31 13:21:42.592842+00
9816377f-259b-4fcb-a6a8-d5057cc5e4a4	doc-1767187285969	doc-1767187285969_chunk_3	default	6. Regulatory Compliance\n\n6.1 Compliance Frameworks Supported\n\n6.2 Audit & Logging\n\nImmutable Audit Logs: Append-only, cryptographically chained\n\nRetention: Configurable 1-7 years, regulatory defaults\n\nSIEM Integration: Splunk, QRadar, Sentinel, Elastic SIEM\n\nUser Activity: Every action logged with user, timestamp, IP\n\nAI Decisions: Full reasoning trace for explainability\n\nData Access: Who accessed what data, when, why\n\n6.3 Industry-Specific Configurations\n\n7. High Availability & Disaster Recovery\n\n7.1 HA Architecture\n\n7.2 SLA Targets\n\n7.3 Disaster Recovery Options\n\nSingle Site: Local backups, manual recovery (RTO 4-8 hrs)\n\nWarm Standby: Secondary site with replicated data, manual failover (RTO 1-2 hrs)\n\nHot Standby: Active-passive, synchronous replication (RTO < 15 min)\n\nActive-Active: Multi-site, automatic failover (RTO < 1 min)\n\n8. Pricing & Licensing Model\n\n8.1 Software Licensing\n\n8.2 Hardware + Software Bundles (jAI Box)\n\n8.3 Professional Services\n\n9. Implementation Timeline	[-0.04087689,-0.052851427,-0.03608006,-0.0021725246,0.049094867,0.01361878,-0.04491234,0.011127924,-0.041116238,0.08206624,0.007601961,0.07251262,-0.024984779,-0.007499489,0.059188128,-0.050622623,0.01058301,-0.03382103,-0.027947992,-0.02007182,0.010778857,0.005352563,-0.04865784,0.0137934,-0.01978446,-0.014431721,-0.025476916,0.01709792,-0.020350713,-0.05087556,-0.03036692,-0.028021997,0.022817913,0.025003301,0.022174293,0.021133784,0.06301662,-0.080335855,-0.056095596,-0.0010332214,-0.022193842,-0.0708017,-0.053274505,-0.050014652,-0.03384663,-0.090014495,-0.000254288,-0.053940304,0.0018496476,0.009167002,0.047876418,-0.045864582,0.04445732,0.061169114,-0.01967576,0.03807831,0.00020288619,-0.060874525,0.02549134,-0.042185213,0.064040676,0.010318203,-0.09092286,0.03491588,0.034133073,-0.002495532,0.06709996,-0.01327455,0.08518337,0.009260073,-0.17102866,-0.051957443,-0.022163473,0.015511489,-0.018147541,-0.002207119,0.036039792,0.020209933,0.05362177,-0.063119344,-0.023531131,0.009054746,0.02103979,0.07803907,-0.0517636,-0.026803037,-0.030384136,0.042780306,0.08271251,-0.003239598,0.08058148,0.04993612,0.1470149,-0.062422123,-0.0037488241,-0.003763199,-0.044006236,0.04805431,0.06737275,-0.017202092,0.054052044,-0.02535506,-0.009444777,-0.019843228,0.0266077,-0.045987867,-0.030608628,-0.01813267,0.043492183,0.07744316,-0.06968328,0.09910128,0.043477383,-0.04714984,0.072484076,0.07139263,-0.08100997,-0.008305584,0.023076333,0.015182074,0.04542633,-0.01962137,0.117698126,-0.07247784,0.09861939,0.070673585,0.020402662,7.649416e-33,0.027408248,0.048443,-0.057808716,-0.041066572,0.04894303,-0.018052818,-0.046256058,-0.040181115,-0.11752696,0.015218683,0.008452256,0.101637185,-0.038535643,-0.02044997,0.07165926,-0.0032610376,0.03454886,0.08734483,0.069547854,0.0121570155,0.0071815774,-0.123138145,0.047694914,0.05763103,0.11556489,0.046151567,0.053832766,0.035401292,0.0047537545,0.013263581,-0.05427486,-0.024734441,0.053812444,0.0014770722,-0.008392394,-0.012727406,-0.07907514,-0.029448193,-0.06579758,-0.034860283,-0.042166363,0.050592184,-0.048362188,-0.023295298,0.05464718,-0.0290755,0.0057390276,-0.013979864,0.096736856,0.016079295,-0.047092244,0.004175714,-0.0017764457,-0.02099612,0.013631575,0.039896805,0.02240355,-0.018617865,0.024139237,0.058197845,-0.011304013,-0.0353154,0.014221629,-0.0289878,0.047041643,0.037367433,-0.038501337,-0.04375119,0.0053356034,0.02851365,-0.038681157,-0.039244063,0.0022522223,0.03169868,-0.053972363,-0.048974823,0.0036293494,0.014447082,-0.020046826,0.027161757,-0.14197105,0.026098538,-0.018384397,0.06789275,-0.022843186,-0.06975506,0.014792256,0.0022813543,-0.12163685,-0.030402822,-0.05157423,-0.037647888,0.06354557,-0.01129828,-0.011081304,-6.999713e-33,-0.021669457,-0.017615613,0.013619328,0.050440397,-0.0005890107,0.0068185315,-0.026263522,0.022124443,0.0015511995,0.013857256,-0.031009926,-0.050028585,0.010242846,-0.02555984,-0.040002447,-0.025386296,0.003791368,-0.109540366,-0.0014422252,0.014285304,0.08586974,0.017042147,-0.06400612,0.028201533,0.02814825,0.0017414415,-0.056601748,0.014451978,-0.017626092,-0.066878736,0.01640565,-0.070409365,0.029972233,0.030260675,-0.0012826801,-0.07563521,0.04519696,0.07607271,-0.031812944,-0.002802355,0.10925093,0.01888087,-0.042616926,0.0026269013,-0.0015934395,0.050754506,-0.027423097,0.022309825,-0.08682502,-0.036318775,-0.027880186,-0.08094164,0.002430031,0.04636292,-0.022135923,0.005963321,0.06252254,0.034204382,-0.15112159,0.04389881,0.046060104,0.043326978,-0.008190156,0.09753515,0.036031768,0.010214535,0.059802108,0.030299282,-0.13848923,-0.057064172,-0.0012495291,-0.029546393,-0.024434084,-0.039937664,0.07087102,-0.030985015,-0.07977192,-0.0617632,-0.041962624,0.0039474415,-0.111364834,0.03460254,-0.07129347,0.07703511,0.08168529,0.02582369,0.08447852,-0.013189479,0.104615636,0.030079465,-0.113266975,-0.010983157,-0.12609552,0.06769874,-0.022163536,-5.4932606e-08,-0.041088335,0.005395089,0.016755601,-0.0049556745,0.06551003,0.00048053975,0.01578706,-0.04259137,-0.034383822,0.053147744,0.00024975007,-0.05030211,-0.060028076,-0.009789096,0.02193856,-0.057403814,0.017424293,0.082948945,-0.08577893,0.019130632,0.04526186,0.004047093,0.018477751,-0.010122137,0.0691224,-0.014825592,-0.0028877605,0.054267257,0.049583077,0.0135477455,0.0100464765,-0.0184225,0.06407417,-0.012950546,-0.054400306,0.014079647,0.012751244,-0.032510806,0.04272506,0.026731057,0.019760694,-0.0030553269,0.029616995,0.02557193,0.0054481635,0.022214375,-0.1207331,-0.02888089,0.04584356,-0.045648634,-0.046459086,-0.05240218,0.018528141,0.10343133,0.085461326,0.019126121,0.058859937,-0.019729806,0.124759965,0.048206106,0.18912186,-0.06529431,-0.040465165,-0.015697883]	{"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187285969", "total_chars": 4603}	2025-12-31 13:21:42.595021+00	2025-12-31 13:21:42.595021+00
a5443901-fe63-4ff3-a13b-3085247928e7	doc-1767187285969	doc-1767187285969_chunk_4	default	ve: Multi-site, automatic failover (RTO < 1 min)\n\n8. Pricing & Licensing Model\n\n8.1 Software Licensing\n\n8.2 Hardware + Software Bundles (jAI Box)\n\n8.3 Professional Services\n\n9. Implementation Timeline\n\n9.1 Standard On-Prem Deployment (8-12 Weeks)\n\n9.2 Air-Gapped Deployment (16-20 Weeks)\n\nAdditional time required for:\n\nSecurity clearance processing for installation team\n\nPhysical media preparation and chain-of-custody\n\nOn-site installation without remote access\n\nSecurity control validation and ATO support\n\nClassified network integration and testing\n\n10. Why jAI On-Prem is Your Moat\n\n10.1 Unmatched Competitive Advantages\n\nComplete Data Sovereignty: Zero data ever leaves customer control, unlike any cloud AI\n\nTrue Air-Gap Capability: Fully functional without any network connectivity\n\nLocal AI Processing: On-prem LLMs matching cloud quality (Llama 3, Mistral)\n\nHardware Integration: HSM, TPM, secure enclaves for maximum security	[0.0028659687,-0.028758043,0.0366471,-0.03083693,0.101039,-0.007215412,-0.058885846,0.036703706,-0.060867388,0.0025683611,0.013656498,0.019785382,-0.011765065,-0.05810972,0.10844938,-0.028943745,0.10364855,-0.16945437,-0.028889893,-0.11069262,-0.07434204,-0.06820699,-0.019114254,-0.03578944,0.009204034,0.024677705,-0.02076738,0.0130749615,-0.008407111,-0.06770295,0.024769776,0.041757356,0.017791964,0.036209516,-0.07406482,-0.006400085,0.020395003,0.030123126,-0.06130786,-0.050286397,0.004759818,-0.12925571,-0.007781567,-0.0048066503,0.015233671,-0.032227315,-0.003987912,-0.02173099,0.068302445,0.031464025,-0.029778818,-0.024619829,-0.019577136,0.054185662,-0.09391788,0.02417999,0.02429668,0.022369629,-0.053058263,-0.010685434,-0.012863662,-0.011463459,0.014394593,0.077961415,0.04187151,-0.033953983,0.046141654,-0.016810633,0.045607667,-0.012026477,0.03798146,-0.010991107,-0.028214484,0.030385563,-0.028582858,0.040999625,0.09634976,0.014920018,0.113819726,-0.039540365,0.04834695,0.087086074,-0.06431536,0.051820993,-0.124508895,-0.0667525,-0.00073526544,-0.017611299,-0.010620439,0.0029306263,0.12538296,0.04721415,0.02370272,0.06008286,0.03311762,0.02621837,0.016643768,0.0057598073,-0.03626321,0.023200724,0.035119046,-0.030912219,-0.001388884,-0.00028850156,-0.021777833,0.023801817,0.014011475,-0.062084798,0.08468032,-0.019636832,-0.0662957,-0.00513823,-0.017537985,-0.05696056,-0.0437653,-0.002857777,-0.036111984,0.011090574,0.091517255,0.007972356,0.001724103,-0.006763225,0.072934814,-0.028661175,0.062348332,0.008657809,-0.11705401,6.986723e-33,-0.08780053,-0.030730687,-0.039251186,-0.019340456,0.02728999,-0.07748864,0.004723356,-0.014169817,-0.1182547,0.05261867,-0.11113873,0.0010609081,-0.05038215,-0.05256292,0.18644708,-0.11168377,-0.0044192392,-0.048833083,0.066504955,-0.036215752,-0.0016253889,-0.07443652,0.020900562,0.046271972,0.12217157,0.010186702,0.06957534,0.015955968,0.027544226,0.058608185,-0.05450059,-0.019523632,0.0050728335,0.007814081,-0.020907337,0.051808868,-0.08011916,-0.09169217,-0.03255391,-0.018598778,-0.047355387,0.04762519,-0.045138482,-0.06559319,0.012008051,-0.09245621,-0.033194344,-0.011983651,0.06265427,0.045666482,-0.058345545,0.028212825,0.013611662,-0.0050685047,0.053644784,0.012599584,-0.0040672896,-0.041610785,0.044444315,0.031827454,-0.030337794,-0.073452085,-0.06809887,0.05679461,-0.049362253,0.04281019,0.026599534,-0.015879218,0.053842694,0.0075132516,-0.024593767,-0.0034481732,0.018291604,-0.027508233,-0.009398091,0.009238798,-0.020691253,-0.032188047,0.04301772,0.013230495,-0.032820076,0.10555512,0.004184603,0.04711951,0.019816406,-0.027229868,0.042051125,0.024269722,-0.08866616,0.038234733,-0.021855019,-0.00048977963,0.07632182,0.04573499,-0.0024391026,-5.994505e-33,-0.03282028,-0.05472476,-0.01976738,0.055289764,0.033125114,0.03062847,0.055907488,0.016118476,-0.020405766,0.04545752,-0.07670426,0.035888325,0.052315257,-0.0676284,-0.011480201,-0.035121027,0.01575065,-0.10128071,0.044294164,0.03434727,0.072881095,0.046719134,-0.024302477,0.019711955,-0.027181746,-0.02330363,-0.08171661,0.07116719,-0.04490567,0.03455768,0.036837615,-0.049078517,-0.008276175,0.0547703,0.039672714,-0.045839958,0.050099906,0.00725356,-0.038686678,0.00934688,0.043477807,-0.008289211,-0.07272313,-0.04843831,-0.0506697,0.11587024,-0.049337164,0.008461447,-0.07009372,-0.09722581,0.026102768,-0.014039738,-0.008918397,0.03663506,0.0040586093,-0.012190394,0.030345054,0.103409894,-0.12337771,0.053802647,0.088319264,-0.0345436,0.049619105,-0.004461554,0.0151560595,0.051026974,0.056690887,0.109838404,-0.11022721,-0.051824328,-0.05145865,-0.036236197,-0.045601513,0.004551561,0.009025798,0.0012915821,-0.008905475,0.0053164028,0.018427288,0.04386656,-0.09445869,0.029750895,-0.07917557,0.045473404,0.04263055,0.02703994,0.06163781,-0.04844277,0.061133493,0.018682739,-0.02403086,0.010116142,-0.059993345,0.034047686,0.026086032,-5.267347e-08,-0.015740076,-0.02531301,0.10013636,-0.018533833,0.011667598,-0.02030674,0.018334039,-0.019397195,0.05821247,0.055506118,0.060309812,-0.058116622,-0.076854266,0.024187146,0.028052028,0.020135378,-0.061237175,0.11189917,-0.015353897,0.0071722204,0.026667975,0.028889477,-0.018889049,-0.056536786,0.034244712,-0.0028321056,-0.033945166,-0.020938082,0.040331353,0.010895767,-0.12607677,-0.030659914,0.0126896715,-0.02864655,-0.012089161,0.03553373,0.030068994,-0.006829507,0.0072013945,0.03792518,0.020372998,0.020546421,0.031810954,-0.029836614,0.03734624,0.00886097,-0.10040206,-0.0067394343,-0.03104754,-0.024336828,0.02215508,0.036032844,-0.036137074,0.044616677,0.093885936,-0.048526365,0.035468735,-0.020341896,0.081643,0.0967913,0.12537591,-0.032507084,-0.05529847,0.028486658]	{"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 4, "document_id": "doc-1767187285969", "total_chars": 4603}	2025-12-31 13:21:42.597123+00	2025-12-31 13:21:42.597123+00
bca447fc-9cad-46b1-8c62-7da5bc7d8953	doc-1767187285969	doc-1767187285969_chunk_5	default	ty: Fully functional without any network connectivity\n\nLocal AI Processing: On-prem LLMs matching cloud quality (Llama 3, Mistral)\n\nHardware Integration: HSM, TPM, secure enclaves for maximum security\n\nRegulatory Pre-Compliance: Pre-built controls for HIPAA, PCI, FedRAMP, CMMC\n\nTurnkey Appliances: jAI Box eliminates integration complexity\n\nVoice Without Cloud: Whisper-based STT running locally\n\nClassified Environment Ready: SCIF, TEMPEST, IL4/IL5 compatible\n\n10.2 Market Opportunity\n\nTotal Addressable Market for On-Prem Enterprise AI: $7B+ annually\n\nEnd of Document 3: On-Premises Deployment Architecture\n\nThe Definitive Moat for Regulated Industries\n\n© 2024 Jai Infoway. All rights reserved. CONFIDENTIAL.	[0.04308145,-0.035534546,0.030340783,-0.060701326,0.056145426,-0.027100632,-0.04285307,-0.053070787,-0.012975127,-0.0052212854,-0.0532005,0.043519437,-0.026636701,-0.08527076,0.07043596,-0.011610778,0.14714886,-0.0766784,-0.0044657434,-0.063253626,-0.0434581,-0.017368631,-0.06336778,-0.026796954,-0.010771249,0.03262863,0.0052493974,-0.0074128956,-0.019838946,-0.05212101,-0.011747885,0.034843657,0.04140127,-0.0036699318,-0.03454924,0.008084646,-0.0001270562,-0.015250286,0.021301858,-0.060606048,0.09044791,-0.105980374,-0.066049226,-0.02796675,0.053855877,-0.050535694,0.005909343,-0.05150224,-0.022514228,0.009542213,-0.02427782,-0.01894875,-0.004597912,0.048782382,-0.114969544,0.029027555,0.03991122,0.029056242,0.0032646374,0.03501567,0.034113348,-0.025634494,0.044542316,0.050084386,0.029186402,0.05637515,0.0077272323,0.03720947,0.028861053,-0.11547222,0.025181165,-0.03958099,-0.020679487,0.039172288,-0.061941564,0.028191028,0.030500822,-0.021052483,0.17950721,0.01836615,0.023696302,0.05683537,-0.035860352,0.034556177,-0.051935922,-0.029775208,-0.038564507,-0.009200853,0.02820364,-0.0035955196,0.035646636,0.011724992,-0.010946192,0.034708384,0.06783283,0.00087797304,-0.022983141,-0.07145664,-0.0661881,0.033221137,-0.0055557946,0.007931772,-0.027986342,-0.0042289128,-0.033197265,0.014096375,-0.022755079,-0.037072968,0.08152039,-0.017748103,-0.047495212,0.0046972074,0.029706808,-0.03994155,0.020086342,0.027663767,-0.030435236,0.014642404,0.07378926,0.0076527675,-0.06769841,-0.05204826,0.007960579,-0.03543661,0.06497463,0.015017292,-0.13623592,7.4962935e-33,-0.09109589,0.0028448973,-0.0044901604,-0.02591968,0.060226984,-0.04641941,0.030417476,-0.01840199,-0.08882679,0.061966844,-0.07323778,0.004275247,-0.03543967,0.015425048,0.111102745,-0.10377545,0.023803994,0.007959715,0.103757344,-0.055129725,0.003043197,-0.088938996,0.034926265,-0.0143986745,0.15069005,0.0012452083,0.050423723,-0.007934611,0.12816061,0.07509774,-0.05757777,0.006161716,0.06801115,-0.019705066,0.013046871,0.02380318,-0.14247733,-0.04850739,0.016081825,0.050807808,0.005774146,0.050355803,-0.036904894,-0.08464737,-0.046652373,0.0032166627,-0.030729936,-0.03683783,0.037021607,0.009707023,-0.051381715,0.033547495,-0.030982291,-0.00548811,0.050743375,-0.015121476,-0.008868737,0.01881358,0.057905667,0.067337066,-0.058943097,-0.03405308,-0.10310222,0.04543732,0.032577146,0.047529574,0.018135574,0.04280984,0.026976151,-0.018991781,0.029135678,-0.00781303,0.03028618,0.01403612,-0.02906995,-0.022259884,-0.07094845,0.019802917,0.022144958,-0.015927648,-0.028815035,0.07817108,-0.042374395,0.076341204,0.08381017,-0.012741849,-0.0024778226,-0.0018971966,-0.067795835,0.05020595,0.017029537,0.014632939,0.04863815,0.0913539,-0.08544,-6.8191676e-33,-0.09158113,-0.062002137,-0.044585206,0.05747579,-0.010151692,-0.011470936,0.022643143,-0.008682864,0.02438007,0.09282609,-0.022910101,0.0028933699,0.011881773,-0.05216053,0.016590863,-0.047870234,-0.023657143,-0.060981926,0.026187643,0.02866067,0.09079276,-0.052961536,0.0063274456,0.030928707,-0.034585603,0.065684155,-0.1052031,0.06941746,0.016699994,0.0092065595,-0.01151675,0.0008776861,-0.021739919,0.03384149,-0.0152541585,-0.022512915,0.09723071,0.03344683,-0.0060257916,-0.07861052,0.05875298,-0.032614253,-0.09293638,-0.008788545,-0.033991497,0.0029505452,-0.02573071,0.0007709244,-0.010863049,-0.09920291,-0.0034212535,-0.00029077576,0.0046050586,0.060091343,-0.08925359,-0.0020581707,0.07539867,0.07711056,-0.0955556,0.02622904,0.07671673,-0.036482036,0.05836236,-0.02069694,0.029437965,0.015377024,0.07507596,0.10285473,-0.04826585,-0.05029824,0.025802083,-0.053007808,-0.058470853,-0.03376632,-0.011595793,0.029412767,-0.06322403,-0.07178706,-0.018107105,0.04916955,-0.015125982,0.018168254,-0.07053409,0.027492354,0.11983991,-0.0307269,0.08775495,-0.04928514,0.036468066,0.045161627,-0.09915597,-0.0050747455,-0.09572058,0.027121322,-0.04969098,-5.416249e-08,-0.05832071,-0.027888926,0.0013957062,0.013239925,-0.023308653,-0.014340684,0.028413858,-0.015428253,0.062100645,0.020975597,0.06423942,-0.12348995,-0.069074646,0.01351203,0.063797146,-0.0073865755,-0.063692756,0.05688549,-0.019317318,-0.05220069,0.035046957,0.037543233,0.01975468,0.007058758,0.04768498,-0.047865964,0.004307273,0.03232396,0.013596042,0.13333718,-0.10325681,-0.025537075,0.05618331,0.021314893,-0.014924115,0.00094722176,0.011118791,-0.04672301,-0.00469654,0.006309006,-0.022447579,-0.03378353,-0.050115522,-0.03606424,0.036690887,-0.027106218,-0.057252962,-0.026889617,0.02029541,-0.021549871,0.07093724,0.015261528,-0.0038398395,0.0737698,0.1180374,-0.010720785,0.031060152,-0.024619471,0.05806917,0.12489547,0.08223697,-0.07804088,0.021399261,-0.038220897]	{"filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx", "file_type": "docx", "chunk_index": 5, "document_id": "doc-1767187285969", "total_chars": 4603}	2025-12-31 13:21:42.600294+00	2025-12-31 13:21:42.600294+00
4037d6fa-5c3d-4a09-b189-d5474dcb24b6	doc-1767187311565	doc-1767187311565_chunk_0	default	MCP\n\nModel Context Protocol\n\nThe Complete Technical Guide\n\nHow AI Connects to the Real World\n\nPrepared for Jai Infoway\n\nDecember 2024\n\n1. What is MCP?\n\nMCP (Model Context Protocol) is a standardized way for AI assistants (like Claude, ChatGPT, or your own AI agents) to connect to and use external tools and services.\n\nThe Simple Analogy: MCP is USB for AI\n\nThink about USB (Universal Serial Bus):\n\nBefore USB: Every device had a different connector (serial, parallel, PS/2, etc.)\n\nAfter USB: ONE standard port connects to mice, keyboards, cameras, drives, phones - everything\n\nMCP does the same thing for AI:\n\nBefore MCP: Every AI-to-service integration needed custom code (Slack API, Gmail API, GitHub API - all different)\n\nAfter MCP: ONE protocol lets AI connect to Slack, Gmail, GitHub, databases, calendars - anything\n\nWhy Does This Matter?\n\n2. How MCP Works - Step by Step\n\nLet's walk through a real example: You ask Claude to "Send a Slack message to #general saying Hello team!"	[-0.07543721,-0.10046561,0.08173907,-0.011122195,0.05008734,-0.0033127589,-0.00013322124,0.057889093,0.04830895,0.025221182,0.009272048,0.00811707,0.059564386,0.003894298,0.09128228,-0.053464346,0.10172828,-0.08319911,-0.0013376172,0.0073151626,0.013086517,-0.10787916,-0.03828648,-0.03607693,-0.101414286,0.0052684196,0.09243187,-0.06529342,-0.040197756,0.025461238,-0.004517385,0.024633944,0.016835831,0.011636655,0.010765911,0.06750244,0.023273524,0.01494794,-0.12021034,-0.04098257,-0.036253966,-0.11394931,0.010423431,0.026412943,0.091911115,-0.011458192,-0.011186246,-0.0010078539,-0.07638581,-0.033251196,-0.06779592,0.008942818,-0.0032900758,0.061974723,0.0345727,0.05032584,-0.026070427,0.02566828,0.032191534,0.023650743,-0.016020881,-0.05171216,-0.062614016,0.010745088,0.0431341,0.00897394,0.0014249537,0.022318922,0.10035992,-0.038352527,-0.0332012,-0.05406362,-0.070123166,0.020047484,0.061133977,-0.01404214,0.04828075,0.018329151,0.06405694,-0.044268247,-0.046684213,0.09541125,0.014974024,-0.016130555,-0.018685693,0.028931059,0.037173703,0.01251722,-0.01147781,0.046417993,0.032318972,0.021564534,-0.05645148,0.031082202,0.047010407,0.049569856,-0.07382696,-6.0209477e-05,-0.03424306,0.035322726,-0.025553992,0.038060598,0.0036502318,-0.041505888,0.026778623,-0.031684883,-0.010042229,-0.07264545,0.0768711,0.054368448,-0.052009977,0.010927546,-0.019557424,-0.03218529,0.025506724,0.06376516,0.020293359,0.10441383,0.091264315,0.05994871,-0.06349948,-0.03732178,0.011168562,0.017418936,-0.04247202,0.04155562,-0.015989078,3.6758935e-33,-0.046620935,-0.032586843,0.070977926,0.00048574127,0.022211578,-0.041987445,0.0018452547,-0.060596578,0.0026485051,-0.01911191,-0.048376206,0.04786455,-0.03490554,0.063426115,0.009861679,-0.041022103,-0.0918334,0.053669617,0.10405101,0.039992303,-0.019370964,0.047225066,0.06559945,-0.021720296,0.14258957,0.09955853,-0.023036249,-0.021925595,0.106638074,0.016840529,-0.049528547,-0.020693082,-0.055756524,0.036962464,-0.031353846,-0.017574653,-0.0117342975,-0.13251261,-0.0785612,-0.016638184,-0.04410012,-0.01696086,-0.039101478,-0.04374691,-0.08931097,-0.06530094,-0.04847087,-0.07249199,0.020867208,0.002498624,0.06777323,-0.013585912,0.028073486,-0.07084797,0.024790574,-0.07951001,-0.034203045,-0.011040224,0.024287345,0.027861824,0.038480427,-0.043392643,0.073592745,0.06576975,0.11903505,0.040793717,-0.05444533,0.045211956,0.09763606,-0.02929124,-0.038417265,0.04064702,-0.038799457,-0.03449108,-0.054452788,-0.0189757,-0.027308803,0.008410525,0.009874036,0.10040721,-0.10898817,0.020740801,-0.049096435,0.056807403,0.013324255,0.031289898,-0.051312495,0.0060821814,0.024233766,-0.007929406,-0.038240768,0.044177238,-0.0071998863,0.120533116,-0.053108,-5.0032757e-33,0.04188877,-0.07091804,-0.070210524,0.06621683,-0.027186185,-0.044265617,0.009815643,-0.079846695,0.011942992,0.0013584229,-0.046075687,-0.07112693,-0.007986409,-0.056001447,0.05707983,-0.04298304,-0.011421604,-0.031207493,-0.012067076,0.04161175,-0.011389901,0.046275977,-0.052369196,-0.038852185,-0.018194705,-0.019064307,-0.065970875,0.048846424,0.005234839,-0.051003072,0.051557705,0.02126073,-0.052382864,0.042532515,0.018313609,0.05450348,0.019232305,0.10191786,0.031682737,-0.013960073,0.09516403,-0.032090582,-0.06955404,0.0069123236,5.8494777e-05,0.03209821,-0.029000346,-0.012266147,-0.059309367,-0.036038704,-0.012975752,-0.04769456,-0.035582826,-0.07032281,-0.13388136,0.05404443,0.03993635,0.053270858,0.016578404,0.033202402,0.0127324,-0.090233855,0.03914677,0.033410314,-0.0064509003,0.06423531,0.032699615,-0.030724857,-0.06406566,-0.04698045,0.0015091295,-0.014040041,0.0030847334,0.03473002,0.04968453,0.065020785,-0.00038733246,-0.041772235,-0.009790274,-0.03407506,-0.04032913,0.05350377,-0.010201528,0.047640488,-0.040430997,0.028633393,0.04169452,0.058858305,0.08187769,-0.029438395,-0.016360318,0.0038889227,-0.026492126,0.107337296,-0.113134354,-4.6425402e-08,0.010284986,0.012497365,0.015301995,0.0010341057,-0.019135721,0.028711287,-0.08657845,-0.032500647,0.08051936,0.04321942,0.026077546,-0.030358145,-0.088225916,-0.03188387,0.07638162,0.044375274,0.022507176,-0.0072824047,-0.0062042987,-0.039252397,-0.013194582,-0.012334879,-0.067319624,0.021805188,0.024366725,-0.025916323,-0.0025170434,0.13729005,-0.07854741,-0.034205195,-0.013949991,-0.022928188,-0.03861577,0.06871055,-4.8571037e-05,0.018759616,-0.0033522458,-0.11572229,0.026985466,-0.033210814,-0.009683461,-0.05478595,-0.03576722,-0.07460881,0.0228153,0.09488799,-0.019574378,-0.06755763,-0.06621482,0.10635018,-0.0707128,0.029828621,-0.018990768,0.046080254,0.079028755,0.018476924,0.05822374,-0.09255182,0.071733855,0.018487193,-0.07022837,0.081700854,0.002720732,-0.022173699]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 0, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.040085+00	2025-12-31 13:21:52.040085+00
c44aecc8-756f-4757-aeb2-fc6bb7371dc0	doc-1767187311565	doc-1767187311565_chunk_1	default	Hub, databases, calendars - anything\n\nWhy Does This Matter?\n\n2. How MCP Works - Step by Step\n\nLet's walk through a real example: You ask Claude to "Send a Slack message to #general saying Hello team!"\n\nThe 5 Steps of MCP\n\nStep 1: You Make a Request\n\nYou tell the AI what you want in plain English: "Send a message to #general saying Hello team!"\n\nStep 2: AI Discovers Available Tools\n\nThe AI asks the MCP Server: "What tools do I have?" (via tools/list)\n\nThe server responds with a list of available tools like slack_send_message, gmail_send, github_create_issue, etc.\n\nStep 3: AI Calls the Right Tool\n\nThe AI sends a tools/call request to execute slack_send_message with the channel and message text.\n\nStep 4: MCP Server Does the Heavy Lifting\n\nThis is where the magic happens. The MCP Server:\n\nRetrieves your encrypted Slack OAuth token from secure storage\n\nDecrypts the token (AES-256 encryption)\n\nValidates you have permission to post to #general	[-0.025305294,-0.076533005,0.066189945,0.04564048,0.023072194,-0.0675305,0.009675022,0.03268805,0.05178547,0.006245132,-0.033478074,-0.005435695,0.060413055,-0.011227803,0.06561461,0.011472642,0.077626504,-0.11312782,-0.016250534,-0.033267077,0.026624821,-0.079925686,-0.0074185254,0.03128862,-0.045722604,-0.0490569,0.053714138,0.019084956,-0.041770082,0.025438035,0.014179134,-0.012251726,0.036838565,0.04273359,0.012486503,0.14137182,0.053351376,-0.0335945,-0.052585226,-0.07327212,0.00064716523,-0.13634323,-0.0121733695,0.038515765,0.043857753,0.034393694,0.021370642,-0.033067662,-0.064673156,-0.007949334,-0.021410182,-0.06114387,-0.009375052,0.11351506,-0.025510922,0.07206111,-0.08716048,0.06765926,0.04626538,-0.019985424,0.0064606816,-0.052739456,-0.0072040837,0.01483989,0.016466584,0.023777017,0.0020861123,0.020599442,0.030306518,-0.06379365,-0.017780418,-0.04148031,-0.10614923,0.047445737,0.044103183,-0.02410159,0.021740235,0.025587907,0.031222913,-0.06695228,-0.046794266,0.04322419,0.009935791,0.032939125,-0.057575,0.043344904,0.083099514,0.011683618,0.039123617,0.06501728,0.0361266,-0.004759951,-0.037138768,0.02827258,0.019661525,0.046008445,-0.05986762,0.007391185,-0.06476265,0.057075154,-0.02714319,0.035527587,0.0106413085,-0.053533074,0.029902602,-0.024213197,0.021869777,-0.067013234,0.030829232,0.06807001,-0.031612292,0.024907468,-0.002932418,-0.012048819,0.055959195,0.077758744,0.011219267,0.12519072,0.05923031,0.05406883,-0.013487722,-0.0079247495,0.040443838,0.08606929,-0.012275697,0.08106125,-0.006849975,5.3677186e-33,0.005185988,-0.010495601,0.05926145,0.031853538,0.0135159455,-0.0043684402,-0.0019062563,-0.0064337244,-0.019944172,-0.011501465,-0.05411162,-0.001561537,0.08249343,0.018152565,0.04586352,-0.058409236,-0.039386217,0.026880894,0.104101844,0.030480217,-0.037616167,0.0013375223,0.018786248,0.03140934,0.073841654,0.037321318,0.039326824,-0.03144166,0.09490591,-0.007296608,-0.06850817,-0.054536182,-0.014557594,0.032998778,0.003361868,0.027892312,0.012668961,-0.08964844,-0.025850024,0.013357859,-0.0041815126,-0.025027484,-0.04207214,-0.09218418,-0.0595987,-0.017028105,-0.06896094,-0.057560936,0.0907201,0.008662012,0.038104635,-0.024100369,0.03888318,-0.032418676,0.057209488,-0.103709996,-0.018579653,-0.051270343,0.026180651,0.02280307,0.021632427,-0.058517367,0.07245152,0.041058466,0.06969805,0.043760803,-0.032668423,0.04256875,0.081659466,-0.05193372,-0.05656598,0.0011443124,-0.030358078,-0.02700998,-0.06352041,0.00089460524,-0.02616614,-0.017250214,0.0589742,0.031492095,-0.037604533,-0.020911872,-0.021927182,0.07862321,-0.011531183,0.029565727,-0.07388047,0.005454927,0.03222027,0.014037628,-0.07047885,0.03581231,-0.0061722742,0.13255912,-0.09810958,-5.537546e-33,0.007617451,-0.05746514,-0.0945154,0.060253624,0.0042597093,0.016214995,-0.022425674,-0.10084746,0.015742244,0.02957873,-0.085755244,-0.06657981,-0.060061365,-0.04357242,0.06750954,-0.055881903,-0.016476873,-0.034029517,0.0033182765,0.023653282,-0.10267662,0.055444643,-0.05550295,-0.014436228,0.019178143,0.03545272,-0.053527668,0.09452605,0.031708494,-0.06312504,0.026432855,0.029568015,-0.059499793,0.032167256,-0.014677327,0.011088908,0.012911391,0.10374419,0.029519865,0.017856931,0.100368224,-0.04067033,-0.10683269,0.018818652,-0.03161893,0.052198667,-0.021155553,0.001398373,-0.06457739,0.04118133,0.040051054,-0.050832935,0.020354694,-0.058019575,-0.10849008,0.080113195,0.023868911,0.03614284,0.028296437,-0.0053414004,0.01078382,-0.06370748,0.046560526,0.008601215,-0.02224058,0.039128896,0.029812025,0.0070881867,-0.060888555,-0.020479482,0.012113705,-0.09069794,-0.009423329,-0.060488433,0.06319807,0.0861612,0.029700896,-0.09141165,-0.08142834,-0.0335839,-0.03893122,0.046073984,0.0018822898,0.07066578,-0.08437785,-0.0113421995,0.017435184,0.032284394,0.029904434,-0.005343241,-0.0053357254,-0.0058351364,-0.03259493,0.09629006,-0.031863045,-5.3778233e-08,0.0003066766,-0.026394485,-0.043055687,0.030387038,0.02530791,0.06450742,-0.059363693,-0.04583833,0.05653852,-0.0024489409,0.03252255,-0.11260633,-0.11188019,0.0019707987,0.04797223,-0.002177307,-0.017714813,-0.03374817,-0.035209168,-0.09490388,-0.039997034,-0.036130764,-0.06729538,-0.026330074,8.463761e-05,-0.029330982,0.00072948495,0.20126404,-0.11756571,0.02058104,0.012161154,-0.012774243,0.014878769,0.041120227,-0.001093061,-0.0036377271,-0.082471125,-0.09393848,0.053132884,0.021631462,-0.008560883,0.026179211,0.019682178,-0.041485343,-0.027676035,0.03442194,-0.028711118,-0.081574865,0.0039029801,0.055012282,-0.065020986,-0.013598015,0.005710443,0.110940255,0.044576854,0.0345059,0.038099818,-0.092331044,0.078473195,0.03744442,-0.04752106,0.037664227,-0.040726982,-0.09370673]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 1, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.045157+00	2025-12-31 13:21:52.045157+00
a77732fa-f429-4969-9df9-dfb46616ca9b	doc-1767187311565	doc-1767187311565_chunk_2	default	is where the magic happens. The MCP Server:\n\nRetrieves your encrypted Slack OAuth token from secure storage\n\nDecrypts the token (AES-256 encryption)\n\nValidates you have permission to post to #general\n\nMakes the actual Slack API call with proper authentication\n\nHandles rate limits, retries, and errors automatically\n\nStep 5: Result Returns to AI\n\nThe MCP Server returns success/failure to the AI, which then tells you: "Done! I sent 'Hello team!' to #general."\n\n3. The MCP Protocol - Technical Details\n\nMCP uses JSON-RPC 2.0 - a simple, standardized way to send requests and receive responses.\n\nThe Four Core Message Types\n\nWhat a tools/call Request Looks Like\n\nRequest from AI:\n\n{\n  "jsonrpc": "2.0",\n  "method": "tools/call",\n  "params": {\n    "name": "slack_send_message",\n    "arguments": {\n      "channel": "general",\n      "text": "Hello team!"\n    }\n  }\n}\n\nResponse from Server:	[-0.048464958,-0.02653451,0.08149126,0.03192972,-0.008589036,-0.09826067,-0.018677145,0.05115602,0.016375748,0.047260623,-0.014422838,-0.0030837276,0.0050951443,0.06996898,0.083927915,-0.010085533,0.081830464,-0.083439544,-0.02302475,-0.048651572,0.05153223,-0.04165195,0.022391291,0.037606455,0.0011476933,-0.08704734,0.062067665,0.05678877,-0.05005083,0.050404605,-0.01947555,-0.08992303,0.04659754,0.025165327,0.02939474,0.12232979,0.022652768,-0.054421153,0.0020538976,-0.017958311,-0.044311427,-0.07784235,-0.030680558,0.04871622,0.05976548,0.02936607,0.032318104,-0.032207005,-0.03875082,0.022116696,0.01728818,0.0016978491,0.04170282,0.09359397,-0.054233823,-0.016588375,-0.10160981,0.06870209,0.052845377,-0.0320335,-0.0033151116,-0.06382893,0.042167928,-0.0052147796,-0.0075652697,0.054195736,-0.008230682,0.0031406211,0.036121972,-0.029570093,0.057159267,-0.06682422,-0.10353645,-0.016840853,0.05505422,-0.0009862426,0.05306745,0.0022587148,0.0275655,0.003066139,-0.002514659,0.0131929405,-0.037094686,0.045086518,-0.082907416,0.026950425,0.097024545,-0.028730113,0.025398018,0.049447984,0.021656416,-0.012155006,-0.10255392,0.033065274,0.00152929,0.009225494,-0.035846446,0.021710996,-0.1205508,0.026890304,-0.01643224,0.028601527,-0.0029801237,-0.06027772,0.09745,-0.004009801,0.031345706,-0.029875558,0.07539995,0.10796439,-0.026600828,0.064915314,-0.049769368,0.034385815,0.09524918,0.089294754,0.0075073945,0.08640193,0.01898405,0.059532113,0.04870036,-0.060007546,0.046962783,0.10042273,-0.0001758119,0.054605827,-0.011024056,5.8201095e-33,0.007741029,-0.025687722,0.043581735,0.05185897,-0.023386491,-0.06191633,0.0056470567,-0.01756776,-0.025679503,-0.006767537,-0.083329596,-0.022599647,0.100111224,0.034066632,-0.01395392,-0.04785717,-0.048559416,-0.04934801,0.06637832,0.08470782,-0.068860635,0.017346261,0.050019957,-0.018795414,0.011456006,0.0133732315,-0.0018569997,-0.0101021,0.06387146,-0.008167521,-0.029824689,0.00039369665,0.009957832,-0.0053747217,-0.017008737,-0.016341409,0.0650964,-0.06365745,-0.016381644,0.021106344,-0.0073141633,-0.010964085,-0.041042197,-0.062453967,-0.038572725,-0.061644625,-0.052957,-0.07055505,0.057842735,0.035728797,-0.002417832,0.03883708,0.046428237,-0.0035282166,0.082233995,-0.123784095,-0.016078582,0.0074955653,-0.034760263,-0.016215045,0.0418956,-0.05006346,0.037769925,-0.02811772,0.06843155,0.07975367,-0.02928676,0.06962858,0.041147187,-0.052784342,-0.06700556,-0.013263965,-0.028221799,-0.030564973,-0.09733881,-0.047148332,0.02648556,0.06352584,0.1299078,0.03138489,-0.0038593558,0.002854478,0.0023203378,0.05572072,-0.0046426323,0.06197444,-0.032574084,-0.037099894,0.03694095,0.01570918,-0.032917473,0.04845306,-0.018215053,0.08423633,-0.092035376,-4.8543942e-33,0.033233024,-0.025083533,-0.09399825,0.05505137,-0.0075344085,-0.024003943,-0.019853942,-0.036720928,0.025770463,0.061051905,-0.024846502,-0.0910217,-0.06563875,-0.0132308975,0.06362527,-0.059825584,-0.035577968,0.018118748,0.006240151,0.020514566,-0.058655705,-0.020577481,-0.012511805,-0.070362136,0.04056486,0.045083135,-0.05471963,0.08226959,0.007148781,-0.15274647,0.07001684,0.06929723,-0.03265388,0.019095257,0.011703283,-0.027670303,0.02588668,0.11797144,-0.0045902855,-0.032782342,0.08442015,-0.022576967,-0.062920175,-0.008486687,-0.016499816,0.017173989,0.014909896,0.004428485,-0.108171284,0.046738807,0.053585656,-0.039473083,-0.01427378,-0.016294735,-0.08735645,0.03357469,0.01187468,0.018446796,0.002515114,-0.034987405,0.016143203,-0.060772315,0.03684875,0.01729495,0.048063613,0.033707466,0.030403504,-0.023944907,-0.08756065,0.02537138,0.015536852,-0.0899065,0.023045573,-0.031016456,0.08850756,0.014320638,-0.045800805,-0.07891704,-0.04462269,-0.01596312,0.0039920476,0.034352034,0.0018069104,0.11682332,-0.025133312,0.043286152,0.03181081,0.08047099,0.028108304,-0.02529896,0.020079847,-0.04522554,0.024859505,0.074833944,0.004977893,-5.608795e-08,0.014241378,0.013286539,-0.05708082,0.045117967,0.0040509254,0.086133786,-0.08153524,-0.10628427,0.0115009565,0.01369105,0.031810794,-0.043459877,-0.1033311,-0.037760593,-0.00072721904,-0.057442375,-0.049341813,-0.007499489,0.013974177,-0.09020015,-0.073400825,-0.047587223,-0.11361732,0.018806875,-0.00025252358,0.0044574277,-0.008820667,0.16856281,-0.099012285,-0.043801516,-0.030595435,-0.04362434,0.040883835,0.017652364,-0.011762335,-0.009354166,-0.015776858,-0.10326047,0.030552663,0.047852155,-0.004691525,0.023762507,-0.00017716779,-0.04995556,0.00028238844,0.088625826,-0.004751358,-0.010488179,-0.016245276,0.04429297,-0.027528366,-0.034721576,-0.05780196,0.09888183,0.007869397,-0.020882513,0.0070971493,-0.08083934,0.041777547,0.03756521,0.025224213,0.011185741,-0.076188445,-0.07346698]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.048185+00	2025-12-31 13:21:52.048185+00
486ef3a7-c971-4ad3-b355-3e924c0f3ea9	doc-1767187311565	doc-1767187311565_chunk_3	default	jsonrpc": "2.0",\n  "method": "tools/call",\n  "params": {\n    "name": "slack_send_message",\n    "arguments": {\n      "channel": "general",\n      "text": "Hello team!"\n    }\n  }\n}\n\nResponse from Server:\n\n{\n  "jsonrpc": "2.0",\n  "result": {\n    "success": true,\n    "message_id": "1234567890.123456",\n    "channel": "general",\n    "timestamp": "2024-12-25T10:30:00Z"\n  }\n}\n\nTransport Options\n\nMCP messages can travel over different channels:\n\n4. The Key Components of an MCP Platform\n\nWhen building a platform like Pipedream, you need these core components:\n\nComponent 1: MCP Protocol Server\n\nWhat it does: Speaks the MCP language (JSON-RPC 2.0)\n\nHandles initialize, tools/list, tools/call requests\n\nManages connections over SSE/STDIO/WebSocket\n\nRoutes requests to the right tool handlers\n\nComponent 2: OAuth Gateway\n\nWhat it does: Connects users to 2000+ services securely\n\nOAuth 2.0 flows for Slack, Google, GitHub, etc.\n\nHandles authorization codes, access tokens, refresh tokens	[-0.024748769,-0.06485984,-0.015839951,0.026412686,-0.06411348,-0.061225835,0.0012638785,0.09337111,0.010566677,-0.045512512,0.007296263,-0.016301066,-0.04469017,0.09717962,0.12142765,-0.011161038,0.033824738,-0.05511369,0.00972836,-0.08615551,0.050871857,0.009319399,0.011839293,0.022161623,-0.024945898,-0.04654643,0.06990637,0.0536074,-0.04109714,0.03186869,0.010399634,-0.041304577,-0.007956751,0.038274955,0.024566695,0.1154127,0.08658806,-0.027113603,-0.0500627,-0.004181567,0.0003311004,-0.04115959,-0.06785134,-0.014493726,0.02890058,-0.047884546,-0.013791894,0.023929471,-0.031055914,0.030763585,-0.02615519,-0.010776625,0.0090043675,0.16193287,-0.00030812516,0.0021540136,-0.119676046,0.05926052,0.037198387,-0.04511788,-0.05840836,-0.03898842,0.02306179,-0.006948988,-0.03680858,-0.0091209635,-0.004651679,0.019484166,0.04970756,0.0065724407,-0.03532893,-0.07473467,-0.09212109,-0.028626086,0.04637981,0.0072436887,0.0713749,0.026530238,-0.04693643,-0.0021126596,-0.00039699845,-0.014921924,-0.109541915,0.039239913,-0.0946525,0.06651853,-0.00726003,-0.016462278,-0.0012348085,0.027858367,0.010891255,-0.04025112,-0.07097029,0.04188307,0.01901569,-0.0015779774,-0.045643356,0.02461286,-0.051942296,0.042601068,-0.042324115,-0.02438416,0.048132937,-0.009245496,0.071271,-0.027385095,-0.009454071,-0.021548769,0.0434753,0.042438306,-0.05070555,0.04155956,-0.05976492,0.031603,0.047873363,0.074501276,0.037526242,0.0396581,0.002270898,0.04589137,0.010886832,-0.09019247,-0.001271881,0.099128574,0.017917173,0.03506091,-0.011573474,7.0774656e-33,0.035026807,-0.03589693,0.010439742,0.044638954,0.013173224,-0.00924944,0.050573368,-0.039396178,0.011164481,-0.01234362,-0.08590107,-0.023618784,0.05915825,0.041909747,-0.02851064,-0.076765716,-0.027294751,0.015987804,0.080133446,0.048880544,-0.04485413,0.031769164,0.057053715,-0.04070517,0.069760755,0.0053655896,-0.017348643,-0.039712407,-0.018485421,0.005634306,-0.0016861894,0.056222174,0.020956468,0.061522204,0.038962387,-0.04899961,0.010847072,-0.084441364,-0.04249829,-0.0017769617,-0.055923622,-0.019028492,-0.0827023,-0.026827263,-0.034505904,-0.121995166,-0.041382432,-0.024817226,0.06699869,0.015099667,0.013000282,0.06045642,0.048518732,0.04216718,0.08244935,-0.14627147,0.0035410745,0.01300773,0.017417656,0.0091440035,-0.016842002,0.021262454,0.056039687,-0.04830243,0.15364544,0.062584564,-0.09019109,0.056116004,0.012889547,-0.031226777,-0.031947687,-0.01943395,-0.041212987,0.030008866,-0.05515753,-0.04820815,0.025932448,0.0768627,0.10943908,0.016866416,-0.02252636,0.0066832565,-0.019603694,0.03976007,0.021891547,0.0724964,0.025827764,-0.047840063,0.015858777,-0.014930771,-0.08659462,0.10124917,-0.005415113,0.07160854,-0.03589441,-7.60314e-33,0.018979162,0.005418476,-0.09227759,0.082366794,-0.038524024,-0.051131308,0.032856792,-0.06831402,0.024802938,0.06334121,-0.045397446,-0.08401466,-0.01063529,-0.015075481,0.08113534,-0.038816284,0.008361113,-0.038914792,0.04074197,-0.0071056974,-0.06587503,-0.004152324,-0.031855337,-0.09861913,-0.01222713,-0.026900422,0.009380002,0.026598116,-0.032242116,-0.1230541,-0.0014117578,0.071317576,-0.0011017154,-0.028941734,0.025459457,-0.005342202,0.009402824,0.12600905,0.068131335,-0.05802889,0.1019265,0.0006395612,-0.06261967,0.02333452,-0.031853065,0.051033605,0.011929445,0.034766406,-0.1155124,0.022038028,0.07048999,0.0031801895,0.015379017,0.042442333,-0.043289922,0.0642408,0.022097265,-0.00019663044,0.02308524,-0.09813687,0.01362911,-0.0801941,0.011734424,-0.008807393,0.08828746,-0.015447695,-0.0044695535,-0.06928951,-0.05116577,-0.037803456,-0.020932488,-0.111286595,0.023108605,-0.0065869913,0.050215587,-0.017692067,-0.06540738,-0.017450796,0.00976398,0.028410127,-0.023058474,0.100588836,-0.0169173,0.06870539,0.045626316,0.036516737,0.0312577,0.13516429,0.039565314,-0.03627561,0.057817515,0.02251264,-0.002266073,0.05510661,0.040414523,-6.5385706e-08,-0.021493908,-0.029388715,-0.12121797,0.02004339,0.0044581546,0.018495576,-0.037219983,-0.055386625,0.048163302,0.046392865,0.029769024,0.038704753,-0.066823706,-0.06989724,0.0016185729,-0.026906727,-0.06839204,0.016089337,0.0057696938,-0.05944753,0.007483168,-0.057528682,-0.070172995,0.083287805,-0.013008176,-0.013666737,0.040961795,0.11978112,-0.11758107,-0.07490451,-0.01261974,-0.06361708,-0.012837119,0.009091381,0.0016292097,0.006610077,-0.051763464,-0.042046696,0.028186798,0.07807356,-0.054366894,-0.024847606,-0.048699178,-0.014197984,-0.026054502,0.068574704,-0.091131516,0.03971732,-0.08162814,0.049932063,-0.036342166,0.007856749,0.010114926,-0.016947744,0.029982768,-0.034106836,0.030748315,-0.10824825,0.007518736,0.02809975,-0.0067201294,0.05015046,-0.076118834,-0.05001489]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.057102+00	2025-12-31 13:21:52.057102+00
8975c957-bd71-4284-885e-13e60367df16	doc-1767187311565	doc-1767187311565_chunk_4	default	ndlers\n\nComponent 2: OAuth Gateway\n\nWhat it does: Connects users to 2000+ services securely\n\nOAuth 2.0 flows for Slack, Google, GitHub, etc.\n\nHandles authorization codes, access tokens, refresh tokens\n\nAutomatically refreshes expired tokens\n\nComponent 3: Credential Vault\n\nWhat it does: Stores OAuth tokens and API keys securely\n\nAES-256 encryption for all credentials\n\nPer-user isolation (User A can't see User B's tokens)\n\nHashiCorp Vault or similar for enterprise security\n\nComponent 4: Tool Registry\n\nWhat it does: Catalog of 10,000+ pre-built actions\n\nTool definitions with names, descriptions, parameters\n\nJSON Schema validation for input/output\n\nVersion control for backwards compatibility\n\nComponent 5: Execution Engine\n\nWhat it does: Runs tool code safely in isolated sandboxes\n\nAWS Lambda, Firecracker, or Docker containers\n\nResource limits (memory, CPU, timeout)\n\nNetwork isolation for security\n\nComponent 6: API Proxy\n\nWhat it does: Handles the actual API calls to external services	[-0.054203745,-0.01034839,-0.06086612,-0.02739676,0.00654258,-0.021280209,-0.001376771,0.014311417,0.028126499,-0.06307829,-0.021238746,0.032313652,0.014154995,-0.054760166,0.07097538,0.031210158,0.085267276,-0.04375313,-0.08364147,-0.09129438,0.000511855,-0.030588824,-0.034558658,-0.029766772,-0.08905134,-0.03137048,0.022455188,-0.053614363,-0.0133599145,-0.07849244,0.005440159,-0.02925291,-0.054654676,0.03581639,-0.021732673,0.03014276,0.09821854,0.0014427428,-0.09174784,-0.05674113,-0.01084782,-0.06436458,-0.11207358,-0.044629272,0.007509746,0.011763807,-0.011724556,-0.10891477,-0.047817215,0.009168068,0.0020964416,-0.06493603,0.021924997,0.12853187,-0.046197575,0.004115492,-0.047705922,-0.0074921735,0.005989232,0.009344303,-0.007969222,-0.010018144,0.017139459,0.06530033,0.012204372,-0.019285617,0.0005842179,-0.08158232,0.04391141,-0.08954654,-0.11339156,-0.036253896,-0.025007093,-0.029809488,0.0037718113,-0.048035856,-0.032393467,-0.013373526,0.027912,-0.11652503,0.03767098,0.09082328,-0.039307557,0.04763418,-0.03434912,0.078441575,0.0058539957,-0.005645514,0.07377157,0.07561034,0.00032189811,-0.043785717,0.12972923,-0.02704314,0.07739748,0.02360699,-0.01940275,-0.0009300204,-0.033367738,0.03996101,-0.027466737,0.015113033,0.035682637,0.0047101127,0.041070975,0.034827523,-0.017019518,0.011359129,0.06587445,0.06940011,0.014331325,-0.031577043,-0.04135822,-0.041860737,0.004516756,0.0058383923,-0.03510608,0.0006088731,0.054193467,0.076658234,0.05292233,0.03562152,0.092503764,-0.011114899,-0.016046034,0.073065035,-0.08403417,8.057385e-33,-0.054295957,-0.030466849,-0.057353612,0.02613989,0.052746747,0.010021393,0.040481333,-0.00599156,-0.0018429747,0.015869651,-0.023940546,0.07256753,-0.0016776394,0.090745375,0.11425309,-0.04677392,-0.035565067,0.08099193,0.05308833,0.032930933,0.054500364,0.037305247,-0.0065590036,0.05279686,0.11566215,-0.030241074,0.0293343,-0.012998419,-0.020329935,0.01153785,-0.0019015897,-0.003031822,0.0029572598,0.01988858,0.042654082,0.033701614,-0.03269417,-0.08289976,0.0033219599,-0.07956219,-0.066532835,0.015759388,-0.046938557,-0.033714626,-0.018309383,-0.11096969,-0.032998208,0.072715886,0.09801304,0.05511322,-0.016458249,0.04547898,0.032720175,0.009703299,0.011923032,-0.0828922,-0.029994147,-0.003376257,-0.0067313067,0.039098877,-0.053042896,-0.031379025,-0.024253827,0.02983702,-0.012527339,0.019435303,0.03797205,0.053136855,-0.0008099821,0.021042807,-0.08223472,0.03169812,0.036434725,0.0059633516,-0.062172152,-0.07424615,0.01226152,-0.0014214343,0.015144812,-0.02021292,-0.008066212,0.03302156,0.03992589,0.10014198,-0.09319455,0.0027086143,0.001843889,-0.024056168,-0.020236174,-0.03679378,0.029488735,-0.032483425,-0.014261123,0.065356396,-0.03796407,-8.2471104e-33,0.031802878,-0.045708887,-0.0238398,0.06740438,-0.022029374,0.00257691,-0.033263233,0.0238902,-0.03901339,0.011379294,-0.05979225,0.050023563,0.09205581,-0.0018224074,0.055316985,-0.033105604,-0.0419116,-0.047266066,0.06340764,-0.021524606,-0.03612137,0.047263224,-0.010570395,-0.022541918,-0.006006228,0.033959657,-0.05271248,-0.02741984,0.0024514566,-0.040159024,0.016966647,0.0035203109,0.02688399,-0.026127666,-0.016638275,-0.085400574,0.065794684,0.019891437,-0.024261937,-0.1056267,0.07243994,-0.039967194,0.024608511,0.0029114673,-0.044975504,0.06383739,-0.07410493,0.053158782,-0.062386,-0.024003098,0.007217705,0.0060068043,-0.0049364953,0.033730257,-0.031394362,0.022392772,0.053255007,0.030451406,-0.02308163,-0.009559873,0.10077213,-0.005689783,0.050655965,0.15153982,-0.017079558,-0.012575285,-0.04482236,0.02778364,-0.11155057,0.02121959,0.02959557,-0.09288865,0.017066997,-0.095394,0.01608996,-0.043657925,0.01996302,-0.17928652,-0.022246411,0.02651728,-0.072269276,-0.0010866801,-0.00686046,0.043661587,-0.0198121,-0.036015652,0.040558156,0.05189521,0.054905284,0.06388541,-0.06616681,-0.033554126,-0.10872759,0.07656397,0.017401312,-5.3435613e-08,0.051877145,0.009174333,-0.031772554,-0.01766046,-0.006384187,0.0013124616,-0.04249947,0.055406533,-0.017196197,0.059209812,0.09425445,-0.03910369,-0.11321834,-0.072003886,0.031865973,0.079825945,-0.002364988,0.037072416,-0.04413011,-0.08512617,-0.057454042,-0.010655188,0.007118902,-0.011147588,-0.051244307,0.027272375,0.066009894,0.112635806,0.051219385,0.015720066,-0.08579599,0.010281644,0.082535714,-0.071421504,-0.04736577,0.05045006,-0.09537403,-0.054439306,0.03378963,0.07361904,-0.03276566,-0.02365033,0.064839795,0.0011838451,0.008492881,0.025876667,-0.08313911,0.0038643444,-0.011090972,0.0050094924,-0.042277846,-0.0031834026,-0.022960393,0.12807362,-0.013987607,0.012578645,-0.009889981,-0.088359244,0.15958343,0.025328035,0.030453276,0.013334662,0.082462855,-0.012114052]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 4, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.060953+00	2025-12-31 13:21:52.060953+00
4276bb0a-cb7c-4c40-8320-a35b9f7fa0e6	doc-1767187311565	doc-1767187311565_chunk_5	default	mbda, Firecracker, or Docker containers\n\nResource limits (memory, CPU, timeout)\n\nNetwork isolation for security\n\nComponent 6: API Proxy\n\nWhat it does: Handles the actual API calls to external services\n\nRate limiting to avoid hitting API limits\n\nAutomatic retries with exponential backoff\n\nResponse caching for performance\n\n5. Building Your MCP Platform - What Jai Infoway Needs\n\nHere's the practical roadmap for building a Pipedream-like platform:\n\nPhase 1: MVP (Months 1-3) - $15-25K\n\nMCP Protocol Server: Node.js + Fastify implementing JSON-RPC 2.0\n\nOAuth Gateway: Top 20 integrations (Slack, Google, GitHub, etc.)\n\nTool Registry: 100 core actions with JSON Schema\n\nExecution: AWS Lambda for tool execution\n\nInfrastructure: DigitalOcean App Platform (~$100/month)\n\nPhase 2: Scale (Months 4-6) - $25-40K\n\nExpand to 500+ tools: Add popular SaaS integrations\n\nMulti-tenant architecture: B2B customer isolation\n\nBilling system: Stripe integration, usage metering	[-0.0066750706,-0.004817784,0.013315011,-0.05660071,-0.011141398,-0.03687478,-0.05659579,0.055426624,-0.05766471,-0.0020768724,-0.07984212,0.009712892,0.013783043,-0.06491515,0.09826949,-0.012377339,0.11562008,-0.026403083,-0.009806677,-0.10571169,-0.015454618,-0.042398293,-0.028223213,-0.01176999,-0.08882605,0.013626942,0.06367543,-0.038025342,-0.031890657,-0.07284038,0.015375847,-0.013334995,-0.04044501,0.0031203679,-0.001781247,0.06223057,0.06222141,0.012974303,-0.07812509,-0.05493992,-0.0040139877,-0.052127175,-0.021758664,-0.0326772,0.06473764,-0.09520696,-0.03194794,-0.05909723,-0.017314205,0.06106425,0.005262512,-0.049148295,-0.013419753,0.05746408,-0.009044738,-0.040827695,-0.029649677,0.0049675293,-0.032317113,0.00360374,-0.03696262,-0.071049236,-0.0037683053,0.054719284,-0.009076361,-0.016409742,0.04897433,-0.0054944037,0.07566047,0.033009768,-0.034865785,-0.05777599,-0.04939525,-0.05662141,-0.04052994,-0.007510661,0.043397155,-0.019768557,0.072488986,-0.033066493,-0.024543991,0.07141868,-0.06715435,0.053378943,-0.12058515,-0.0056739408,0.0006907448,0.042528644,-0.0005421537,0.0167368,0.11636812,0.04316764,0.042244602,-0.011651224,0.06793284,0.034002364,-0.087075464,-0.057063248,-0.040549573,0.012034984,-0.02917766,0.026633644,0.0770065,-0.004008026,0.062451556,-0.03900492,-0.003632865,0.002038686,0.049301464,0.07213538,-0.014202756,-0.0014548237,-0.047499903,-0.007912134,0.015495898,0.013069646,0.027406316,-0.056947436,0.037141193,0.065071106,0.039981317,0.053943064,0.028718727,-0.061506063,-0.046548683,0.07264397,-0.0924761,8.6667905e-33,-0.06521052,-0.007817376,0.056855578,-0.05214334,0.10179146,-0.06282984,0.051768377,-0.04200795,-0.08851703,0.029007155,-0.045022056,0.06332027,-0.019149235,0.039346732,0.09476838,-0.094979644,-0.023930633,0.049924675,0.08723766,0.012961591,0.008633145,-0.04261657,0.006899854,0.0019402418,0.15226835,0.021921758,0.06790899,0.030199412,-0.0011297093,0.030210553,0.013376633,-0.035323698,-0.027151756,-9.87809e-05,0.030111937,-0.056951758,-0.047968738,-0.086727805,-0.03957672,-0.02646126,-0.091403365,0.015904281,-0.05047072,-0.0333071,-0.040141687,-0.06262037,-0.02725664,0.011179639,0.016934467,0.06555991,0.034582373,-0.0023397522,0.022151014,0.062325142,0.047064345,-0.049307626,-0.007966886,-0.030119514,0.02954943,0.09981653,-0.08296018,-0.054369558,0.045375388,0.0419158,0.05293788,0.05442723,-0.011736351,0.041936375,0.009493061,0.028553164,0.007051288,0.007300212,0.056440756,0.006840854,-0.02461668,-0.04795021,0.036395233,-0.002817541,-0.0406191,0.056418817,-0.02184969,0.016674975,0.04036502,0.05955367,0.026692582,-0.0053218855,0.01517063,0.08448591,-0.038388196,0.059118066,0.013372933,0.03153602,0.02969396,0.020226648,-0.10762595,-8.4902636e-33,0.028731119,-0.0466452,-0.0046265246,0.09324151,0.021430051,-0.04797125,0.039532483,0.025661433,0.0014560801,-0.029867424,-0.12961826,0.01401576,0.11753243,-0.047880724,-0.029785078,-0.033977456,-0.000321701,-0.047826428,0.072618864,-0.008922648,-0.07024809,0.026125222,-0.004427358,-0.017505469,-0.05685268,-0.00028835345,-0.09620911,-0.027442867,-0.06761026,-0.05821314,-0.014865336,-0.00970037,0.0034137098,0.0023960054,0.0046873335,-0.054688327,0.06568699,0.16255097,0.03378192,-0.033705786,0.07217209,-0.04393456,-0.042659458,0.008270398,-0.0024986565,0.018509146,-0.09789016,0.041265804,-0.045989428,-0.025160095,-0.06467142,-0.02314113,0.004209127,0.0637074,-0.01708752,-0.003406422,0.014651291,0.06161219,0.002323657,0.04951341,0.077108,-0.0586252,-0.01119354,0.08775896,0.0690384,0.017725093,0.016975828,-0.014445977,-0.0998456,-0.008405751,0.013723287,-0.06500615,0.016265363,0.019086406,-0.026788862,-0.015086692,0.008838376,-0.09188271,0.021426106,0.053063672,-0.04987714,0.10038008,-0.018089889,0.025955822,0.014019243,-0.037014894,0.046738837,-0.0019556666,0.10605517,0.04058728,-0.094633475,-0.008665762,-0.12229124,0.061430547,-0.012356348,-5.8057164e-08,0.03739498,-0.009610634,-0.043191403,0.02149091,-0.012814175,0.014448035,-0.019005204,0.033423997,0.08614167,0.0864554,0.10643898,-0.03925361,-0.09197314,0.0101538645,0.011673995,0.030326055,0.02078804,0.054897632,-0.039426,-0.07222525,-0.08609795,0.036343545,-0.017346576,-0.014645564,-0.01137865,0.003818909,0.06288341,0.07610194,0.0077104517,-0.028241778,-0.101618715,-0.05826613,-0.06841725,-0.0052135666,-0.03825926,-0.029839993,-0.10643766,0.0072281067,0.050391097,0.09071987,-0.036160585,-0.06363591,0.051603876,-0.05305023,-0.00011400281,0.040368024,-0.17099705,0.04863405,-0.033412147,0.044507556,0.016531399,0.02710844,0.016631946,0.03440592,0.07491613,0.02309626,0.05135823,-0.038780972,0.077276364,0.058214214,0.041234814,-0.038417693,0.003976301,0.01932567]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 5, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.065504+00	2025-12-31 13:21:52.065504+00
e3a26453-95ee-4345-a789-3aa42d9e24a1	doc-1767187311565	doc-1767187311565_chunk_6	default	onth)\n\nPhase 2: Scale (Months 4-6) - $25-40K\n\nExpand to 500+ tools: Add popular SaaS integrations\n\nMulti-tenant architecture: B2B customer isolation\n\nBilling system: Stripe integration, usage metering\n\nAdmin dashboard: Customer management, analytics\n\nInfrastructure: AWS/GCP (~$500/month)\n\nPhase 3: Enterprise (Months 7-12) - $50-80K\n\n2000+ integrations: Full enterprise coverage\n\nSOC 2 certification: Enterprise security compliance\n\nCustom tool builder: Let users create their own tools\n\nWhite-label option: B2B reseller platform\n\nInfrastructure: Kubernetes cluster (~$2,000/month)\n\n6. Revenue Model\n\nMCP platforms make money through usage-based pricing:\n\nRevenue Projections\n\nMonth 6: 100 users × $30 avg = $3,000 MRR ($36K ARR)\n\nMonth 12: 500 users × $40 avg = $20,000 MRR ($240K ARR)\n\nMonth 18: 2,000 users × $50 avg = $100,000 MRR ($1.2M ARR)\n\nMonth 24: 5,000 users × $60 avg = $300,000 MRR ($3.6M ARR)\n\n7. Summary - The Big Picture\n\nWhat MCP Is	[-0.00014751275,-0.05878887,-0.032774735,-0.0004541565,-0.02712754,0.007086546,-0.04862914,0.054919485,0.022439467,0.058161873,-0.04118429,-0.040338542,0.050241675,-0.06742172,0.058755726,0.010567655,0.080164544,-0.06878201,0.037509914,-0.050056323,-0.0053785383,-0.04332267,-0.07590676,-0.050618388,0.00867318,0.014978953,0.019164111,0.021238934,0.031631466,-0.018310286,-0.019795613,0.014554414,0.049485054,0.013625289,0.049514044,-0.022149691,0.011753711,-0.037634764,-0.065491565,-0.027574917,0.017638583,-0.045550957,-0.109226115,-0.05980081,0.06581451,-0.038048793,-0.025681362,0.025588002,-0.01589158,0.06144088,0.06980389,-0.082730986,0.0047769216,0.030994365,-0.021286702,0.032889184,-0.016726151,-0.05308185,0.06793056,-0.03157831,-0.033266198,-0.07029655,-0.026102683,0.035366323,0.02357852,0.029839508,-0.017912878,0.0076046013,-0.037075773,-0.028233593,-0.019555185,-0.12048508,-0.045197755,-0.0488138,0.0060254075,-0.010752702,0.06612993,0.048963536,0.11410839,-0.029345522,-0.01778515,0.035979785,-0.092454724,0.024716647,-0.06998803,-0.04446609,0.05512108,-0.029378092,0.039427597,-0.023579769,0.08955333,0.07862491,0.017946396,-0.060972244,-0.0031716365,0.015301416,-0.123557545,-0.0184257,0.050878014,-0.009616913,0.007763428,0.04587319,0.038878318,-0.10915145,-0.03761171,-0.044031627,0.024374945,0.057450637,0.048246797,0.062639505,-0.0047363206,0.029832128,-0.03519831,-0.048383947,0.100171246,0.03267623,0.00091266364,-0.054408893,0.1212952,0.04718654,0.040998742,0.018416958,0.00013583497,-0.048243854,-0.030032916,0.068906896,-0.054730404,8.45321e-33,-0.06917596,0.025766982,0.012396338,-0.103452906,0.017921636,0.04158336,0.024276163,0.038642876,-0.046781186,-0.006483842,-0.04623762,0.05221768,-0.023711527,0.04410033,0.10671522,-0.10230453,0.022150133,0.054176252,0.084646255,0.028997248,0.0050561014,-0.040247865,0.056839816,0.020716954,0.12579884,-0.019297956,0.04547232,-0.04212173,0.07859432,0.025140405,0.039663225,-0.010412543,0.0407346,0.021002255,-0.13658117,-0.0029833498,-0.036040023,-0.03680763,-0.017047482,0.033388916,-0.09303428,0.020721678,0.031703427,-0.05102922,-0.07412586,0.030015776,0.063643835,-0.046121128,0.07765218,0.037597615,-0.04256972,-0.03442834,0.022851981,0.041681897,0.056771483,0.006708842,0.041430306,-0.11243854,-0.013936797,0.009712748,-0.115302615,-0.028171852,0.008284213,0.036575213,-0.019695533,0.03785333,0.006699238,0.04315993,0.020868683,-0.0013357374,0.0141572,-0.023489002,0.03449735,-0.03076631,-0.0025612717,-0.10044303,-0.0068099066,0.061072316,-0.005442421,0.10231573,-0.09073106,0.011417796,0.03213924,0.033543848,0.027887652,0.03567963,0.07663001,0.020336214,-0.0387442,-0.0022213135,-0.04700763,0.0067572636,-0.053291626,0.07014071,-0.01508749,-9.145876e-33,0.0034754793,0.06688929,0.032458026,0.09386523,-0.010554496,-0.024769764,0.047443658,0.024080332,0.027233722,0.01885772,-0.063282095,0.04585716,-0.0044896156,-0.018381977,0.01065509,-0.07568495,-0.020403793,-0.028203476,0.072834186,-0.015291957,0.0024235763,0.051219754,0.03549416,0.027055847,0.019038817,-0.0037702555,-0.06648686,0.0029119467,0.03128391,-0.027454184,-0.053141493,-0.018133702,-0.012902682,-0.029354978,-0.043943714,-0.05149423,-0.022949174,0.06741424,0.039197795,-0.03197476,0.0437587,-0.024621151,-0.06334246,-0.03524732,0.014283982,-0.007505892,0.028556425,0.0040463796,0.01997854,-0.10548569,-0.111864835,-0.021473374,-0.028858384,0.05367793,-0.107740685,-0.023373306,0.028002227,0.040408976,-0.09035479,-0.008976716,0.06751534,0.026103131,0.011422052,0.054729763,0.01318867,0.002845382,0.09664781,-0.03583495,-0.057412803,-0.040235806,-0.07195334,-0.063866295,0.0047375998,-0.051078428,-0.04598661,0.050013296,-0.01923751,-0.094705805,0.06100229,-0.0536671,-0.072633535,0.0599073,-0.023312258,0.031480234,-0.050468396,-0.065129414,0.017829513,-0.032095425,0.029227138,0.08120158,-0.19495635,-0.03551664,-0.024785213,0.06297901,-0.029225973,-5.985474e-08,0.0012353408,0.061950594,0.037167795,0.033200454,0.024849173,-0.0423516,-0.042607293,0.031424515,0.025529472,0.06852792,0.035872333,-0.080074534,-0.07207254,0.011974572,-0.036291614,0.07223313,0.033400696,0.04229692,-0.016020989,-0.108754456,-0.027732428,0.042496633,0.016623309,-0.07693161,-0.00922152,0.048785344,-0.058693305,0.054021783,0.032609493,0.00234224,0.0010791834,-0.026325155,0.012232495,0.06631479,0.01373754,-0.08589923,-0.111271285,0.055210914,0.05712241,0.070744485,0.0060190093,0.002924853,0.019316493,-0.025950227,-0.027847786,-0.0010946239,-0.16056114,0.011317074,0.012871686,0.01270282,0.044511266,0.019131966,-0.019060913,0.052603964,0.052696466,-0.06079192,0.038582638,-0.050492972,0.023581186,0.06755898,0.0062102396,-0.14447111,-0.062935464,-0.004609684]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 6, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.069198+00	2025-12-31 13:21:52.069198+00
cb0aaf19-c44f-49a1-9f39-a665ef9e6a7a	doc-1767187311565	doc-1767187311565_chunk_7	default	s × $40 avg = $20,000 MRR ($240K ARR)\n\nMonth 18: 2,000 users × $50 avg = $100,000 MRR ($1.2M ARR)\n\nMonth 24: 5,000 users × $60 avg = $300,000 MRR ($3.6M ARR)\n\n7. Summary - The Big Picture\n\nWhat MCP Is\n\nMCP is a universal language that lets AI talk to any external service. It's like USB but for AI - one standard that works everywhere.\n\nHow It Works\n\nAI discovers available tools (tools/list), calls them with parameters (tools/call), and the MCP server handles all the hard stuff (OAuth, API calls, errors).\n\nWhat You're Building\n\nA platform that hosts an MCP server, manages OAuth connections for 2000+ services, stores credentials securely, and executes tool code in sandboxes.\n\nWhy It Matters for jAI\n\nThis MCP platform becomes the integration backbone for your jAI Agent Framework - letting your AI agents connect to any enterprise system (insurance databases, banking APIs, CRM systems) through one standardized interface.\n\n━━━━━━━━━━━━━━━━━━━━━━━━\n\nEnd of Document	[-0.011911262,-0.05293596,-0.010525161,-0.016293779,0.0019510816,-0.04085658,0.019693485,0.057648696,0.03041121,0.03578939,-0.038895342,0.01732614,0.06982703,-0.04322667,0.036256168,-0.0522046,0.06705507,-0.07489672,0.06982932,-0.0699547,-0.05632574,-0.05560892,-0.07788385,-0.05942465,-0.071496904,0.023593556,0.07780766,-0.05934851,-0.06842632,-0.056336828,0.03378008,0.034522273,0.005900844,-0.023669459,-0.032471858,0.06294857,-0.031680875,0.029491663,-0.12204635,-0.09251065,-0.034969885,-0.057897784,-0.010685496,-0.05997384,0.03423487,-0.035891186,-0.009981915,-0.0059288624,0.007003528,0.028389588,-0.047540072,-0.008908281,-0.027318047,0.020257203,0.0006212281,-0.0009648787,-0.0043841377,-0.02681412,-0.03924995,-0.0019242776,-0.055915512,-0.027004048,0.018471522,0.00505812,0.045881327,-0.019726243,0.05072891,-0.0014781506,0.01245613,-0.03705292,-0.037718758,-0.05934709,-0.061584625,0.0066344608,-0.018749114,0.011918476,0.022236945,0.024360634,0.18563278,-0.034999177,0.010702539,0.06864368,-0.020443274,0.012167649,-0.04333753,0.021444215,0.03606084,-0.0029489358,0.044472918,0.051356565,0.12448772,0.059291855,-0.027908845,0.0037577038,0.10018108,0.034787916,-0.07295844,-0.010343825,-0.02623788,0.020073306,0.040527828,0.004029673,0.04460632,-0.06491387,0.015315573,0.0019295075,0.056946374,-0.04450001,0.10422219,0.058221802,-0.045316093,0.04520293,-0.03609768,-0.026684087,0.06310402,0.041582886,0.01391006,0.042409528,0.061781038,0.06359414,-0.029926965,0.033828948,0.03491337,-0.016861537,0.02869493,0.071493946,-0.04875793,6.1977984e-33,-0.0985983,-0.010985603,0.07088835,-0.09485605,0.019934151,-0.07598287,0.10006936,-0.0075498084,-0.04556897,-0.052606918,-0.07237113,0.071280494,0.005099029,0.06182924,0.09750233,-0.079786144,-0.017532581,0.029730778,0.058810797,0.00020520006,0.00051032996,0.024464026,0.015802214,0.018037764,0.14508845,0.016594334,-0.007643152,0.0038323698,0.06209119,0.0047367085,-0.026563842,-0.0210543,-0.02620552,0.033524524,-0.014831759,-0.027450757,-0.012054802,-0.08076437,-0.051382843,-0.055929203,-0.08793729,0.008636941,-0.006699015,-0.01690322,-0.12823646,-0.051514246,-0.067531824,-0.03259424,-0.031291448,0.05386155,0.0055791102,0.0074387467,0.021354707,0.033363644,0.025259359,-0.011713585,0.008669802,-0.050044578,0.025759483,-0.0042230543,-0.03836819,-0.06843325,0.05302243,0.08185804,0.039398678,0.026140116,0.047430433,0.029421316,0.06909845,0.04646136,0.03498183,0.021945145,0.08105298,-0.08498367,-0.046533253,-0.018407246,-0.0051421793,0.030613381,-0.000546508,0.05231572,-0.052446656,0.037732888,0.0070102178,0.029834026,0.039197743,0.052171122,-0.0018744231,0.037314363,0.011421405,0.039578415,0.054087386,0.037814967,-0.0027433326,0.09878196,-0.07446613,-6.371257e-33,-0.0060878354,-0.041284356,0.006922611,0.085248806,-0.040891226,-0.006291794,-0.003726168,0.02681013,-0.0020367755,-0.03566541,-0.15781985,-0.036957275,0.05832497,-0.054632295,0.0709062,-0.100386344,-0.0080528,0.04547204,0.038138002,0.05157116,-0.07672925,0.109753855,0.011681061,0.009447293,-0.034059893,-0.006103326,-0.11039818,0.010465097,-0.03302539,-0.048637368,0.06620924,-0.029968102,-0.05448365,0.0066883834,0.018305996,-0.06871371,0.039294716,0.11311848,0.019228682,0.025660546,0.06753448,-0.023242421,-0.111756936,-0.011375785,-0.0057432293,-0.0034939654,-0.060510363,0.018155325,-0.0104969125,-0.1056056,-0.024081286,-0.08562923,0.012386337,-0.014717376,-0.13278791,0.026636232,0.033260025,0.03762987,0.015645387,0.0744685,0.030953621,-0.027710365,0.023576647,0.0972665,-0.010233547,0.06686132,0.03441753,-0.016748628,-0.08395839,-0.045811124,-0.007070008,-0.05036123,0.0054289564,0.058663983,0.076696314,0.06649227,0.017769257,-0.009124925,0.023624333,0.0075682993,-0.01369012,0.05859961,-0.048103753,0.024142418,-0.11119022,-0.056973983,0.032438133,-0.009717162,0.064918436,0.03145704,-0.063390136,-0.008055669,-0.027301198,0.03304294,-0.04272741,-5.423863e-08,0.011503348,0.013195132,0.023732867,0.02165822,-0.0679612,0.014253408,-0.059909932,-0.015759127,0.07661632,0.09435551,0.06841003,-0.104046606,-0.08998721,-0.0330335,-0.017066162,0.08086511,0.003846858,0.042735364,-0.024989266,-0.036620624,0.0063417773,0.01034983,0.011115054,-0.037939306,0.024305318,0.015716167,-0.0033005876,0.0955782,-0.069159925,0.007089546,-0.07360942,-0.022344109,-0.004395666,0.052682087,-0.01670585,-0.02323726,-0.035518367,-0.0636043,0.040439487,0.048896343,-0.05968861,-0.027352508,0.035326887,-0.09267202,0.0054806583,0.025892504,-0.15346242,-0.06410003,-0.003116128,-0.0030180423,0.0020874804,0.05563872,0.008474061,0.04752869,0.10644373,-0.044062167,0.071076185,-0.044377305,0.083819546,0.01887305,0.0013030188,-0.017332174,-0.018654099,-0.010247034]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 7, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.07343+00	2025-12-31 13:21:52.07343+00
55255eae-c3e4-4f52-bcbe-a26c72164329	doc-1767187311565	doc-1767187311565_chunk_8	default	gent Framework - letting your AI agents connect to any enterprise system (insurance databases, banking APIs, CRM systems) through one standardized interface.\n\n━━━━━━━━━━━━━━━━━━━━━━━━\n\nEnd of Document\n\n© 2024 Jai Infoway | info@jaiinfoway.com	[-0.022467233,-0.004465322,-0.06280522,-0.043752138,0.04007591,0.01679478,0.04926679,0.06728464,-0.006502033,-0.046270262,0.01708699,0.0015412739,0.051330745,-0.018220024,0.022130296,-0.010465162,0.03169003,-0.032797202,0.049808178,-0.059704717,-0.10841667,0.041264523,-0.029905394,-0.08138553,-0.035376217,-0.034403633,0.054959703,-0.01733244,-0.012222218,0.027934838,0.052945647,0.039094813,-0.023163192,0.07950462,-0.06340704,0.0055844984,-0.03412898,-0.02234408,-0.036673047,-0.039864775,0.0072478997,-0.026837721,-0.07958561,-0.02286493,0.11140891,0.020802878,-0.100550145,-0.041865934,0.0020085236,0.054326773,-0.1167641,-0.031873677,0.055585943,0.029271245,0.04468505,0.033150457,0.04284554,-0.026868831,-0.05239523,-0.044062514,0.06131259,-0.008166405,-0.025658362,-0.0032652323,0.017576054,0.09234135,0.0015539418,0.0429984,-4.8326114e-05,-0.20473413,-0.040797014,-0.040504254,-0.0978904,0.04832583,-0.038092386,0.067662455,-0.01969369,0.004212084,0.08905192,-0.02522116,-0.07427307,0.07984772,0.041129466,0.060910847,-0.045703392,0.001013711,0.08160503,-0.003232272,0.08999938,0.04440892,-0.015953526,-0.0667773,0.072512366,0.034202002,0.011328042,0.03658511,-0.041031457,-0.11996256,-0.019838449,0.037143983,-0.066684626,0.037722185,-0.015613258,0.06950908,-0.09692736,0.01365576,0.06590298,-0.036720224,0.0425969,-0.03856267,-0.039091352,0.0017195137,0.052650113,-0.06777126,-0.029171716,0.017580116,-0.073241115,0.09539622,0.12150864,0.0028569263,0.0075703445,0.008322593,-0.03165105,-0.010045288,0.06970541,0.10852233,-0.084572434,4.266267e-33,-0.074525304,0.003595602,0.042056523,0.030855985,0.0046280394,0.04278645,0.005005039,-0.029964278,-0.002917226,-0.02979885,-0.090830095,0.056857347,-0.044337053,-0.0044896626,0.001837148,-0.044354383,-0.028569225,0.08069729,0.059542343,0.04776879,0.010583497,-0.0045216503,0.058865134,-0.06284684,0.11834585,0.022009749,-0.02826173,-0.042021483,0.10914657,0.030764824,-0.056715775,0.049924422,-0.04302161,0.06516586,-0.058519434,0.006611587,-0.056762513,-0.07857367,0.00897263,0.055752974,-0.07556854,0.033753704,0.055744123,-0.07324232,-0.033880323,0.020997263,0.013971705,0.047146328,-0.016240804,0.0056575444,-0.08080266,0.05519312,-0.058595728,-0.044184428,0.020270262,0.045061536,-0.054355554,0.013362742,-0.03601198,-0.020085882,-0.03338887,-0.045551557,-0.017441468,0.047790833,0.047188234,0.0401145,-0.025326382,-0.021966476,0.104186535,0.044558357,0.0026422834,0.020801915,0.0037138334,0.009516973,-0.107296385,-0.07469749,0.05308823,0.006644927,0.00058176764,0.005111366,-0.08451879,0.034019314,-0.048854273,0.0070253615,0.106990084,-0.042089574,-0.0391417,0.017441995,-0.027505673,-0.03652678,-0.07333817,0.016509311,0.0034839497,0.09340761,-0.055868965,-5.7674697e-33,-0.034777332,-0.04223033,-0.02064176,-0.0322829,0.024212312,-0.043712843,-0.021613011,0.010601058,-0.031471632,0.067515716,0.017153038,-0.029918263,0.028898887,-0.07570248,-0.011507777,-0.0700739,-0.00986735,-0.07827078,-0.014572721,0.038032766,-0.014302292,0.077024944,-0.030217204,-0.0068117157,0.06244826,-0.0025767547,-0.07094588,0.07496668,-0.024893953,-0.042432178,-0.011347773,-0.0096903425,-0.018273303,0.0482461,0.027423881,0.04316764,0.13537781,0.0085025,-0.035689436,-0.002669588,0.0104174875,-0.032575663,-0.12525217,0.011667896,-0.026933258,0.028416852,-0.08465027,0.06409447,0.030368034,-0.07270774,-0.032115195,0.01326078,-0.004251662,-0.06622028,-0.13848473,0.037127513,0.16076316,0.019622177,-0.06261315,0.03501028,0.02632544,-0.049045045,0.0841702,0.08237077,-0.01808897,-0.06401465,-0.053392846,-0.015571376,0.01842075,-0.038099166,-0.00416928,-0.038231257,0.035210773,0.018066587,0.024323337,-0.014108215,-0.06826759,-0.0253523,0.05625276,-0.025665214,0.014683263,0.012853448,0.04250959,0.030873813,0.05676673,-0.012963835,0.0037792549,0.010455746,0.044877373,0.0375787,-0.095606215,-0.0010694268,-0.04421227,0.108354345,-0.069457725,-4.0372335e-08,0.04543217,-0.01168012,0.050417244,-0.005403288,-0.04241326,-0.048215665,-0.06448741,0.017327318,-0.00780927,0.027770227,-0.029932851,0.02941278,-0.08425407,0.056739133,0.06897154,0.011619109,-0.008033367,0.0047430214,-0.060431585,0.035629462,0.04784909,-0.0059044156,-0.013778794,0.04008948,0.04243617,-0.06621135,0.02689708,0.041177884,-0.01474598,0.08125682,-0.045774303,-0.0016370015,0.015452246,0.030377002,-0.016872365,0.060548883,0.012412487,-0.016130071,-0.013073643,-0.04752469,0.010791601,-0.017517706,-0.012230367,-0.03373093,0.032042343,-0.0194008,-0.0083316965,-0.089303896,0.072773,-0.0044992655,0.009858372,-0.017581994,0.024283687,0.057400465,0.085923925,0.010108793,-0.00096655556,-0.07498494,0.07066032,0.064628124,-0.029123897,0.006420544,0.092638135,-0.045520198]	{"filename": "MCP-Complete-Guide.docx", "file_type": "docx", "chunk_index": 8, "document_id": "doc-1767187311565", "total_chars": 6318}	2025-12-31 13:21:52.082891+00	2025-12-31 13:21:52.082891+00
87153d95-1cc3-4ddd-88ff-4a5492216adc	doc-1767187313610	doc-1767187313610_chunk_0	default	Building a Pipedream-like MCP Platform\n\nComplete Technical Architecture & Cost Analysis\n\nPrepared for: Jai Infoway\n\nDecember 2025\n\nVersion 1.0\n\nExecutive Summary\n\nThis document provides a comprehensive technical blueprint for building an enterprise-grade MCP (Model Context Protocol) platform similar to Pipedream. The platform will enable AI assistants to securely interact with thousands of APIs through a standardized protocol, with fully managed OAuth authentication and credential storage.\n\nTarget Investment: $15,000 - $45,000 initial + $3,000 - $8,000/month operational\n\nDevelopment Timeline: 6-9 months for MVP, 12-18 months for full platform\n\nRevenue Potential: $50,000 - $500,000+ ARR within 24 months\n\n1. Platform Architecture Overview\n\n1.1 Core Components\n\nThe platform consists of seven primary layers:\n\nMCP Protocol Server: Implements JSON-RPC 2.0 based MCP specification for tool discovery, execution, and notifications	[-0.038330797,-0.026471892,0.031197539,-0.06473852,-0.03935035,-0.064412534,-0.016558766,0.07644677,-0.0084967725,0.011834391,-0.050793737,-0.03442391,-0.00037427916,-0.0057554245,0.0219239,0.0070393216,0.08711707,-0.018300278,0.08659516,-0.088205196,-0.04289552,0.016783485,-0.019165253,-0.06471761,-0.048375428,0.025940426,0.10672464,-0.04850142,-0.03555036,-0.035744596,0.019639008,-0.005762079,0.01006248,0.01659826,-0.008719404,0.05757082,0.07060378,0.015048546,-0.10740155,-0.092485644,-0.017009972,-0.056187145,-0.040416833,-0.009292142,0.04409228,0.006819676,-0.041346505,-0.010782373,-0.012945849,0.066619754,-0.030249102,-0.043561533,0.018186528,0.034413703,-0.033501983,0.0054291156,-0.026809532,-0.038218193,-0.00015038726,0.03322722,-0.05809364,-0.02834599,-0.017521705,0.02734931,0.029232683,-0.009474615,0.065472156,0.03477198,0.09090891,-0.014211413,-0.026584301,-0.02385051,-0.08275216,-0.038140927,-0.05483876,0.052225985,0.053126756,-0.03097886,0.11127688,-0.014037174,-0.026332043,0.05719836,-0.051150847,0.02584662,-0.07590069,0.03509371,-0.001345749,0.05691152,-0.0050966814,0.015239716,0.06461739,-0.0060829534,-0.00041052522,-0.011186721,0.10076403,0.053265773,-0.091460176,-0.041294638,-0.091679886,0.039700754,-0.04043248,0.05241764,0.024692353,-0.08135491,0.004169168,-0.0024761336,0.021626709,-0.03077946,0.055056073,0.037534736,-0.03350005,-0.06363554,-0.06088437,-0.072831586,0.02158053,0.08966619,-0.038502734,0.014103777,0.039719675,0.06847542,-0.029156953,-0.021331543,0.0046253107,0.039368913,-0.0547015,-0.026443608,-0.074152455,6.321475e-33,-0.06790037,0.054261632,0.031638913,-0.031578932,0.045121595,-0.03789289,0.15024084,-0.01768323,-0.0862645,-0.029924588,-0.01991196,0.045749992,-0.0405859,0.04562648,0.0760329,-0.12525184,-0.009308609,0.09425128,0.047551714,0.012849663,-0.03292265,-0.007034812,0.053497326,-0.05061653,0.15509318,0.047401607,0.03645005,0.0058886106,0.031494558,0.03660397,-0.004775411,-0.016680488,-0.034120344,0.015856933,-0.0053490032,-0.05518806,0.0025714342,-0.10345249,-0.022806173,-0.02744128,-0.06715544,0.016167779,-0.04430989,-0.038864892,-0.120114245,-0.11350501,-0.068948016,-0.043756798,-0.015296074,0.03500316,0.044876903,0.025551738,-0.017889991,-0.007134038,0.052063413,-0.13932072,-0.025162239,-0.004986539,0.08016272,0.092027426,-0.031849787,0.043424908,0.036991984,0.053728078,0.03298424,0.036013562,0.008386694,0.022780538,0.07246032,0.05819107,0.019622607,-0.0049757543,0.05852675,-0.018876957,9.951163e-06,-0.0014707537,-0.0110244285,-0.0021421856,0.015147107,0.093843326,-0.038571313,0.05342041,0.024187997,0.09040768,0.07888342,0.015966473,-0.015927853,0.07640566,-0.042769875,0.049925085,0.04513525,0.042512197,-0.011596316,0.062390607,-0.046725895,-6.816428e-33,0.033597074,-0.027241897,-0.068174414,0.066214085,-0.015381448,-0.0681628,0.028308004,-0.022239465,0.006977143,0.014009453,-0.077940345,-0.0021969443,0.08710217,-0.022546034,0.08273706,-0.05216393,-0.04975906,-0.0397271,0.055090077,-0.024776554,-0.040094644,0.04344233,-0.008403777,-0.022521429,-0.06851263,-0.0041497177,-0.07020544,-0.009096528,-0.012567401,-0.012516733,-0.010974659,0.0035801057,-0.040798526,-0.004262623,-0.0009708536,0.014070643,0.08800758,0.15571545,0.0398254,-0.033321887,0.113339685,-0.03670809,-0.04290003,-0.026300967,-0.0022018973,-0.03486421,0.0005176029,0.054005083,0.012980729,-0.09422735,-0.026638655,-0.013056252,0.026039045,-0.026472157,-0.07845221,0.055844925,0.015495523,0.0793925,-0.004600138,0.027324889,0.038416367,-0.06058309,0.022427298,0.056831084,0.05424246,0.039167915,0.047163654,-0.03207126,-0.11046208,-0.09116751,0.010049898,-0.055149794,0.014191444,0.053912822,0.06384426,-0.0014908287,0.025538974,-0.01920065,0.089862674,0.03477121,-0.017909857,0.10411586,-0.055119954,0.029345578,0.06375684,-0.056793112,0.015886419,0.018606763,0.03486721,0.054591462,-0.06292397,0.037967395,-0.056935895,0.03482626,-0.022889724,-5.450367e-08,0.008909202,0.029513942,0.025660815,0.025567876,-0.022477103,0.021961039,-0.043902438,-0.0013921235,0.09318719,0.043026797,0.06757343,-0.058005963,-0.058633763,-0.022867987,0.0042780954,0.033144254,-0.01654184,0.021436518,-0.03158479,-0.07421942,0.00877586,0.01434959,-0.0005667733,-0.032352302,-0.04505287,-0.03959184,0.03204989,0.089152195,-0.05746241,0.0005078159,-0.07535018,-0.030634321,-0.031662527,-0.017887546,0.023490658,-0.0007888341,-0.08353119,-0.015469576,0.027492037,0.01414256,-0.07419443,-0.0728077,-0.0138876075,-0.062251035,-0.0071804295,0.08051549,-0.1310854,-0.07337623,-0.07752489,0.04483697,-0.006261869,0.06460308,0.047894053,0.045780648,0.051214885,0.0499433,0.05138739,-0.13857943,0.077356264,0.040278446,0.04181701,-0.03593831,-0.049386233,0.029159846]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 0, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.549213+00	2025-12-31 13:21:54.549213+00
7f117158-565d-4940-bdd2-e78170eaaa20	doc-1767187313610	doc-1767187313610_chunk_1	default	ure Overview\n\n1.1 Core Components\n\nThe platform consists of seven primary layers:\n\nMCP Protocol Server: Implements JSON-RPC 2.0 based MCP specification for tool discovery, execution, and notifications\n\nAuthentication Gateway: Manages OAuth 2.0 flows, API key storage, and credential lifecycle for 2,000+ integrations\n\nTool Registry: Dynamic catalog of 10,000+ pre-built actions with JSON Schema validation\n\nExecution Engine: Serverless runtime for executing tool actions with isolated sandboxing\n\nAPI Proxy Layer: Secure proxy for all outbound API calls with rate limiting and caching\n\nMulti-Tenant User Management: B2B architecture supporting end-user authentication per customer\n\nAnalytics & Billing: Usage tracking, metering, and subscription management\n\n1.2 High-Level Architecture Diagram\n\nThe platform follows a microservices architecture deployed on Kubernetes:	[-0.038264837,-0.04009906,0.077546164,-0.039364222,-0.039907757,0.017118938,-0.043258283,0.058235366,-0.0055456012,0.015975904,-0.05444748,-0.024783725,-0.006179996,-0.009157937,0.057020083,0.023098852,0.14295931,-0.023055073,0.05276808,-0.07788979,-0.019005053,-0.00835844,-0.053018175,-0.011299214,-0.061471183,0.0058708945,0.016004674,-0.032571025,-0.046836328,-0.04038301,0.048019182,-0.03160203,0.022959813,0.05064206,-0.018375957,0.020708784,0.1093842,-0.056804456,-0.08760975,-0.043085337,-0.01814536,-0.060092963,-0.053497825,0.0044252,0.034667272,0.024864558,-0.049041737,-0.03639188,-0.0538044,0.03446475,0.02487217,-0.108019695,0.001712789,0.10866416,0.016037552,0.038755894,-0.09989272,0.00040641226,0.050673164,-0.012279928,0.006315856,-0.025231892,0.0029433076,0.053630535,-0.0097681675,-0.024148589,-0.012083616,-0.020572294,0.10137349,-0.11068032,-0.032509293,-0.082518145,-0.085970975,-0.0064742356,-0.04310299,0.028357657,0.007529411,-0.015032738,0.06417154,-0.07728999,0.029489098,0.0856032,-0.011369874,0.056019504,-0.06075929,-0.008022384,0.014906871,0.012432654,-0.057038877,-0.0028122312,0.09093074,0.045057066,0.035753407,-0.081103556,0.07377766,-0.005026492,-0.110549785,-0.030262176,-0.056985356,0.027455557,-0.04203888,0.01382553,0.039172154,-0.01495513,0.02328193,-0.053733494,0.007961472,0.055099115,0.077947594,0.04280473,-0.038061284,-0.0017226936,-0.04032801,-0.04327991,0.042273626,0.0131054595,0.06137989,0.011343962,0.07581634,0.06547611,0.016824717,-0.031788025,0.0030083936,-0.05444811,-0.029047674,0.06609302,-0.035993617,9.182208e-33,0.004021856,0.04906186,0.009053278,-0.01998214,0.022885706,-0.06754818,0.09476772,-0.06397866,-0.027787844,-0.06680962,-0.05081123,0.085963026,-0.017365143,0.057903316,0.0790986,-0.08893782,-0.019477626,0.0668676,0.14427774,-0.00096986635,-0.05593768,0.04481085,0.06176274,0.039817113,0.14856121,-0.043004677,0.051956553,-0.031355858,-0.0016915849,0.005973085,-0.02213782,0.0129948165,-0.062182248,0.023305299,-0.079042405,-0.019410213,-0.0021543694,-0.11072541,-0.071790755,-0.039911125,-0.115350805,0.0065128277,-0.021025116,-0.0396556,-0.03439299,-0.07489167,-0.07865115,-0.030106733,0.08550972,0.03689686,0.014038352,-0.0029027357,0.057201672,0.059034977,0.04485001,-0.026392909,0.05436041,-0.010845689,-0.013416639,0.050350457,-0.018950248,-0.0006815221,0.008164575,-0.012193644,0.017797392,0.0015310592,-0.02852862,0.013165972,0.021090467,0.03904701,0.021861179,-0.0008847169,0.11499297,0.00064830563,-0.050747395,-0.049854904,-0.061174102,-0.016533146,-0.060639996,0.076928094,-0.048251957,0.030557802,0.054367848,0.10467533,0.037894476,-0.0011547378,0.04415781,0.029407019,-0.007091601,0.019925002,0.003763987,-0.0050679627,0.02510617,0.08661145,-0.094421335,-7.6022166e-33,0.007516035,-0.018867368,-0.011723167,0.07932359,-0.035333466,0.003059104,0.004121881,0.019656455,-0.037634354,0.017916655,-0.019084504,-0.028105428,0.07105121,-0.04767073,0.013728818,-0.027618164,-0.04151948,-0.06823788,0.014759488,-0.019614574,-0.029592488,0.047064014,-0.013699118,0.022599546,-0.02099744,0.0020074737,-0.029166486,-0.0013136764,0.012476749,-0.09933256,0.0084164515,-0.018381365,0.042133223,-0.047290187,0.010848108,-0.011117816,0.01739273,0.10350915,0.017266756,-0.062910266,0.06437503,-0.04814419,-0.0453499,0.0261363,-0.0066922638,-0.0037496088,-0.038737915,0.069883265,-0.04923003,-0.082827546,-0.11455852,-0.038837697,0.026433907,-0.0071547916,-0.049953066,0.052133527,-0.01964011,0.08702289,-0.011019391,0.04139816,0.08064398,-0.038298737,0.033117697,0.117931955,0.017464707,0.013777639,-0.0086003635,0.026383212,-0.13268471,0.0010206475,-0.02693711,-0.064128116,0.021740148,-0.028092286,0.02410721,-0.09269686,0.025230836,-0.06749595,0.04946584,0.022687474,-0.056587417,0.07944829,-0.06407307,0.03858801,0.06161055,-0.031736083,0.027146043,-0.00880067,0.03414215,0.0053342916,-0.08911184,0.026123947,-0.073287055,0.096889384,-0.016827065,-5.423076e-08,0.05606537,-0.033479482,0.020813243,0.0014422575,0.0015275618,0.02541901,0.011475167,0.059362154,0.053154558,0.09848832,0.03159173,-0.04857455,-0.13583855,-0.049310964,0.039377887,0.10189296,0.011576464,0.06075323,0.0045117815,-0.073142275,0.0063928673,0.032777235,-0.011968054,-0.052610617,0.0027941284,0.034820452,0.05644296,0.09734289,-0.017626699,0.03343994,-0.044153295,-0.011353472,-0.010853725,-0.01023341,-0.010530094,0.055307426,-0.08239595,0.0009106268,0.034576397,0.025230609,-0.044337112,-0.031460952,0.053389322,-0.004566948,-0.0061857398,0.030115629,-0.10750777,0.056026477,-0.041037,-0.027273718,-0.031737935,-0.0015068579,0.003823351,0.07587066,0.011287812,0.034328334,0.06340196,-0.107887276,0.14607733,0.029776268,0.060615946,-0.017366795,-0.014136664,0.029914623]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 1, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.553051+00	2025-12-31 13:21:54.553051+00
1a331606-38d1-4c7e-9bce-7767e8d5e17a	doc-1767187313610	doc-1767187313610_chunk_2	default	per customer\n\nAnalytics & Billing: Usage tracking, metering, and subscription management\n\n1.2 High-Level Architecture Diagram\n\nThe platform follows a microservices architecture deployed on Kubernetes:\n\n┌─────────────────────────────────────────────────────────────────────────┐\n│                         CLIENT LAYER                                     │\n│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                  │\n│  │ Claude/GPT   │  │ Cursor/VSCode│  │ Custom Apps  │                  │\n│  │ MCP Client   │  │ MCP Client   │  │ MCP Client   │                  │\n│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘                  │\n└─────────┼─────────────────┼─────────────────┼───────────────────────────┘\n          │                 │                 │\n          ▼                 ▼                 ▼\n┌─────────────────────────────────────────────────────────────────────────┐\n│                      API GATEWAY (Kong/AWS API Gateway)                  │\n│  • Rate Limiting  • Authentication  • Load Balancing  • SSL Termination │\n└─────────────────────────────────────────────────────────────────────────┘\n          │\n          ▼\n┌─────────────────────────────────────────────────────────────────────────┐\n│                         MCP PROTOCOL SERVER                              │\n│  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐            │\n│  │ SSE Transport  │  │ STDIO Transport│  │ WebSocket      │            │\n│  │ (Remote)       │  │ (Local)        │  │ (Real-time)    │            │\n│  └────────┬───────┘  └────────┬───────┘  └────────┬───────┘            │\n│           └───────────────────┴───────────────────┘                     │\n│                               │                                         │\n│  ┌────────────────────────────┴────────────────────────────────┐       │\n│  │              JSON-RPC 2.0 Handler                            │       │\n│  │  • initialize  • tools/list  • tools/call  • notifications  │       │\n│  └──────────────────────────────────────────────────────────────┘       │\n└─────────────────────────────────────────────────────────────────────────┘\n          │\n          ▼\n┌─────────────────────────────────────────────────────────────────────────┐\n│                         CORE SERVICES                                    │\n│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │\n│  │ Auth Service    │  │ Tool Registry   │  │ User Service    │         │\n│  │ • OAuth Manager │  │ • Action Catalog│  │ • Multi-tenant  │         │\n│  │ • Token Vault   │  │ • Schema Valid. │  │ • Permissions   │         │\n│  │ • Refresh Mgr   │  │ • Version Ctrl  │  │ • Quotas        │         │\n│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘         │\n└───────────┼────────────────────┼────────────────────┼────────────────────┘\n            │                    │                    │\n            ▼                    ▼                    ▼\n┌─────────────────────────────────────────────────────────────────────────┐\n│                       EXECUTION ENGINE                                   │\n│  ┌─────────────────────────────────────────────────────────────┐       │\n│  │              Serverless Runtime (AWS Lambda / Firecracker)   │       │\n│  │  • Isolated Sandboxes  • Resource Limits  • Timeout Control  │       │\n│  └─────────────────────────────────────────────────────────────┘       │\n│  ┌─────────────────────────────────────────────────────────────┐       │\n│  │                    API Proxy Layer                           │       │\n│  │  • Rate Limiting  • Caching  • Retry Logic  • Circuit Breaker│       │\n│  └─────────────────────────────────────────────────────────────┘       │\n└─────────────────────────────────────────────────────────────────────────┘\n          │\n          ▼\n┌─────────────────────────────────────────────────────────────────────────┐\n│                        DATA LAYER                                        │\n│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐  │\n│  │ PostgreSQL   │  │ Redis        │  │ Vault        │  │ S3/MinIO   │  │\n│  │ (Primary DB) │  │ (Cache/Queue)│  │ (Secrets)    │  │ (Files)    │  │\n│  └──────────────┘  └──────────────┘  └──────────────┘  └────────────┘  │\n└─────────────────────────────────────────────────────────────────────────┘\n          │\n          ▼\n┌─────────────────────────────────────────────────────────────────────────┐\n│                      EXTERNAL APIs (2,000+)                              │\n│  Slack  │  GitHub  │  Google  │  Salesforce  │  Notion  │  ...         │\n└─────────────────────────────────────────────────────────────────────────┘	[-0.026780823,-0.03681113,-0.010531272,0.008432289,-0.018756924,-0.044415727,0.008822439,-0.0073490688,0.08891381,0.040974535,-0.018288888,-0.052092697,0.040689744,-0.009889209,0.044780016,-0.024833223,0.066193625,-0.06371919,0.010566733,-0.08888427,-0.062497824,-0.0077151936,-0.088038355,0.018424345,-0.04841537,0.0072106514,-0.0020970844,0.030521588,-0.023038544,-0.031307787,-0.008364211,0.008799845,0.0488553,0.031834774,-0.016181283,0.04996485,0.06875673,-0.08812369,-0.048964184,0.04506088,0.016977876,-0.057615902,-0.041494377,-0.005730046,0.037972268,-0.052571904,-0.061920922,-0.05456926,-0.051403366,0.024770247,-0.0069023967,-0.091995776,0.021205256,0.07129794,0.021729251,0.034624893,-0.03243323,-0.0017041893,0.0387334,-0.008987428,-0.025837703,-0.056444325,-0.027980283,0.057871077,-0.025970679,0.066792004,-0.057456564,0.027958589,0.000157355,-0.024877701,-0.0048217694,-0.07937995,-0.09396537,-0.06267031,0.00830038,0.018666584,0.012627041,0.0025385695,0.061237223,-0.123046026,-0.02886955,0.041367695,-0.04980854,0.09287463,-0.07505176,-0.004051163,-0.0148479715,-0.07484413,-0.009565006,-0.041319218,0.07524386,0.02210887,0.013900943,-0.07383137,0.039682373,0.019364757,-0.108423196,-0.034514043,0.03095227,0.00043157555,0.002821126,0.045195885,0.04360008,0.09105701,0.024586178,-0.098909974,-0.01526354,0.12251846,-0.015819086,0.022667699,-0.035890713,0.02552457,-0.016973399,-0.035091236,0.08287179,0.057015616,0.0018434571,-0.03834909,0.049731504,0.12773958,0.009229725,-0.02370921,-0.03983989,-0.02351541,0.012260613,0.14355509,-0.036386997,2.8573072e-33,-0.038973194,-0.0046742395,0.018795282,-0.06760685,0.07180579,-0.023935808,-0.056549083,-0.034020256,0.017964631,0.012395938,-0.023512594,0.10724833,0.0016877587,0.014941385,0.04486083,-0.05367283,-0.048931666,0.08536783,0.07469123,-0.0333107,-0.010042308,-0.020688074,0.020705838,0.02476709,0.10166473,0.01350049,0.06924317,0.033260036,0.008284873,0.021144507,0.054351617,0.006071007,-0.020558815,0.025464434,-0.11722863,-0.054722026,-0.037938703,-0.032091834,-0.0617707,0.007177941,-0.10848351,0.009951953,-0.06809554,-0.039990168,-0.047512136,-0.017539969,-0.042590786,-0.07554472,0.08181519,0.016761335,-0.042544544,-0.011849084,0.07045897,0.06382919,0.047621533,0.0089884,0.07614374,-0.08446777,-0.042072274,0.029083258,-0.05035842,-0.051117137,0.0007797601,-0.02167171,0.06387967,-0.004309255,-0.055742726,0.037102863,-0.01680067,0.04100811,0.0079033915,0.02013664,0.051200308,0.027313838,0.029140865,-0.09787424,-0.014040449,0.060075212,-0.07556306,0.0072164065,-0.11653487,-0.027619364,-0.0019395775,0.028565953,0.038997542,0.0020708067,0.04014019,0.0070921355,-0.051018324,0.05124556,-0.032431964,0.008533204,-0.03923495,0.032736894,-0.07364112,-6.1220675e-33,-0.025480766,0.05100191,-0.026734242,0.011812398,-0.027164945,-0.024880325,-0.0004508538,0.0047453516,0.026418967,0.04960186,-0.052629296,0.0068776137,-0.050521277,-0.039153345,0.02188384,-0.025901126,0.002454938,-0.10752913,-0.0015218613,0.00047405076,-0.028929863,0.028105482,-0.05328493,-0.0032013098,-0.020559791,0.029923825,-0.054534372,0.023222059,-0.0025699583,-0.095490254,-0.060414687,-0.05221327,0.0003147256,0.0394538,0.0049271053,-0.08037312,0.016096143,0.16656643,0.012248639,-0.0071447226,0.037199285,-0.058768682,-0.036999196,0.00638298,0.0027179108,0.09334421,0.014205302,-0.0080480855,-0.08040592,-0.10774451,-0.14176883,-0.030892288,-0.009934976,0.06943752,-0.119700655,0.06789964,0.10741562,0.06506333,-0.0031856832,-0.041931935,0.08876381,-0.092847556,0.038129188,0.023037184,0.002008922,-0.026368577,0.032309294,-0.0097409515,-0.039551057,0.012969253,-0.067720264,-0.036134847,-0.06401722,-0.0470326,-0.04791664,0.0016631208,-0.022590322,-0.07895484,0.0037058336,-0.02196775,-0.096754946,0.04495421,-0.053376842,0.0037977255,-0.0025036635,-0.05468493,0.040537752,0.024441563,0.07081442,0.043079223,-0.12227053,0.0014959853,-0.08837245,0.027633967,-0.052504554,-6.159956e-08,-0.0379289,-0.033166565,-0.017276447,0.03336771,0.05930576,-0.0030492165,0.0043752077,0.102225155,0.025647646,0.05805118,0.03315123,0.02548958,-0.10160909,-0.010862042,0.03311803,0.011292575,0.0287919,-0.009703501,-0.02124894,-0.058843862,-0.040245086,0.06965263,-0.007924692,-0.034675855,-0.010924202,0.05593811,0.05071992,0.06324477,0.00368249,-0.007831634,0.00035175157,0.0019573106,-0.024513664,0.025759239,0.0037250542,0.0029754129,-0.07309475,-0.02367866,0.023255324,0.056345373,-0.02125085,-0.034588598,-0.032633185,0.063851774,0.058056194,0.017964717,-0.12254578,0.07344932,0.0494627,0.004136716,-0.034729674,-0.04863874,0.003483981,0.118979484,0.015859304,-0.055770714,0.07552008,-0.12186072,0.05884382,0.11217108,0.017390514,0.023466121,-0.0064555397,-0.013491433]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 2, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.599102+00	2025-12-31 13:21:54.599102+00
b40ff47c-5487-401d-9922-25325f629b3b	doc-1767187313610	doc-1767187313610_chunk_3	default	RNAL APIs (2,000+)                              │\n│  Slack  │  GitHub  │  Google  │  Salesforce  │  Notion  │  ...         │\n└─────────────────────────────────────────────────────────────────────────┘\n\n2. Detailed Component Design\n\n2.1 MCP Protocol Server\n\nThe MCP Protocol Server is the heart of the platform, implementing the Model Context Protocol specification.\n\nTechnology Stack\n\nRuntime: Node.js 20 LTS or Go 1.21+ (Go recommended for performance)\n\nFramework: Fastify (Node.js) or Fiber (Go) for high-performance HTTP\n\nProtocol: JSON-RPC 2.0 over HTTP/SSE and STDIO\n\nSDK: Official MCP TypeScript/Python SDKs as reference\n\nKey Implementation Files	[-0.068479046,-0.05190117,0.0330231,-0.025143193,-0.004283002,0.005797375,-0.048920233,0.07224659,-0.024202045,0.008000389,-0.034915823,0.059640303,-0.013340842,0.0177281,0.04660172,0.008919241,0.07014541,-0.012649131,0.08742593,-0.09386623,-0.0128089525,-0.007153147,0.0033008675,-0.0028176922,-0.07428777,0.0366693,0.018332927,-0.033324894,-0.012451529,-0.02452403,-0.00016753469,-0.018069657,0.021721339,0.017445918,-0.047299117,0.09342841,0.07721325,-0.09188527,-0.06846693,-0.02054184,0.027260428,-0.016032273,-0.030076817,0.04509435,-0.019926852,-0.032151964,-0.011954839,-0.024433535,-0.050580826,-0.042951576,-0.027259886,-0.014443178,-0.039386503,-0.021830164,0.05517619,0.027442826,-0.060918275,0.013970578,-0.0019535262,-0.0052382587,-0.010195779,-0.06878038,-0.047182444,0.018911744,0.0034059759,0.007291778,-0.023732172,0.033814523,0.16414809,-0.04204339,-0.10079406,-0.03536223,-0.04585132,0.07186149,-0.08760639,-0.05110756,0.05017798,-0.020969857,0.05308311,-0.027754938,-0.051018562,-0.0019597635,-0.039554853,0.07111834,-0.052233983,0.060318492,-0.038422827,0.074277595,-0.003645977,0.026251296,0.034966227,0.025143204,0.022716202,-0.0042802854,0.04085456,0.07002151,-0.05576543,-0.047251347,-0.053569492,-0.0017953514,-0.047996957,0.012262594,0.03173955,-0.025964104,0.0046510403,-0.030903304,-0.02402399,-0.029133264,0.080238715,0.051149815,-0.052402016,0.055420615,-0.09564233,-0.052372564,-0.030201629,0.042794317,0.026739188,-0.003500597,0.076921776,0.077456936,-0.034075342,-0.044657,-0.03930033,0.0044725714,-0.057107106,-0.037332438,-0.009823661,7.574706e-33,-0.06617334,0.039178472,0.012668865,0.030096555,0.06546051,-0.04076346,0.08045391,-0.08396371,-0.09330187,-0.06625028,-0.027379049,0.020692466,-0.08340511,0.059221458,0.028029101,-0.11425214,-0.04661197,0.10794463,0.07510147,-0.0017195642,-0.04930746,0.08641081,0.054886855,0.059043694,0.09479469,0.02149751,-0.0077893194,-0.045983385,0.054764017,0.00029366472,0.027765684,-0.008537048,-0.030916605,0.04519019,0.025387462,-0.045420464,-0.017737411,-0.08673631,-0.03410315,0.008855894,-0.04126021,0.00606493,-0.067818604,0.04005052,-0.052300837,-0.051654577,-0.09055803,-0.0008953633,0.025084158,0.026363656,0.045813695,-0.0131175835,0.039026026,-0.014406094,0.057652656,-0.091210894,0.030545205,0.003612061,0.009338982,0.100847185,0.0010547751,-0.0064411657,0.062748514,-0.046713214,0.11319887,0.014635992,-0.10746591,-0.11866166,0.045929134,0.11554418,0.0343576,0.09194844,0.06474678,-0.0024501905,-0.051185448,0.0038510559,-0.051478926,-0.0050828643,-0.023008369,0.11078175,-0.08905609,0.008400697,-0.05537018,0.08186125,0.023788078,0.009429685,-0.044686053,0.014918872,0.07549301,0.024006847,-0.0351885,-0.03381247,0.06823085,-0.0041388976,-0.0668826,-7.564355e-33,0.011543344,-0.06324009,-0.02076945,0.116632536,-0.048525818,-0.08028585,-0.052256916,-0.062448446,0.02237888,0.06993807,0.005482428,-0.013317429,0.07705764,-0.005317792,0.014990247,-0.015065574,-0.04763265,-0.06229226,0.030167812,-0.0061242464,-0.045685213,0.028702606,0.008081094,0.04153711,0.03819823,0.0063585467,-0.037163537,-0.005862422,-0.039122596,-0.107769094,-0.008964508,0.024836216,0.00267638,-0.016055316,0.030568618,0.039912395,0.028271396,0.120047756,0.0717139,-0.07610067,0.08336425,0.015121073,-0.070999086,0.04707187,-0.014457523,-0.003226423,-0.052301634,0.10237574,0.010143447,-0.06406762,-0.06814109,-0.052949954,0.030616002,-0.044152874,-0.05039174,0.023065506,-0.0009528706,0.049667463,0.036000676,0.006527958,0.005288486,-0.11092902,-0.0018678609,0.098856084,0.011235062,0.0019849474,-0.049298987,0.00456931,-0.075483724,-0.02860518,-0.013221291,-0.029026492,0.029366655,0.03747886,0.026030585,-0.045630697,0.0064914864,0.0024215207,0.000976323,0.074884966,-0.032478698,0.13457017,-0.034584597,0.037606798,0.050169628,0.013304383,0.028991967,0.035102677,0.025312815,-0.015699489,-0.040499408,0.08436167,-0.07291478,0.097169265,0.010183077,-5.3501196e-08,-0.020759141,-0.0075537837,-0.040878933,-0.040951386,0.056359533,0.09453152,-0.055631522,0.040004298,0.12499835,0.080784656,-0.0032092596,-0.053746592,-0.070240036,-0.07155094,0.064383596,0.0792205,-0.07396005,0.030903127,0.00019410494,-0.08065983,0.015426509,0.06148247,-0.03617315,-0.021337947,-0.03163652,-0.002092358,0.115463376,0.100977026,-0.037866082,-0.04445896,-0.028835645,-0.0010568677,0.012212078,-0.008935321,0.017656403,0.029819133,-0.03146463,0.016064128,0.037943047,0.04251663,-0.057151165,0.005991753,-0.014778703,0.0074200537,-0.043304194,0.034286972,0.006654749,0.049873658,-0.048840452,0.00894669,-0.027806096,0.03629943,-0.06399212,-0.007728874,-0.031877212,0.069006495,-0.031583752,-0.11253734,0.019026887,-0.0027277912,-0.027495166,0.0038472344,0.04297687,0.04015086]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 3, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.605481+00	2025-12-31 13:21:54.605481+00
e077dfda-9b91-4c7c-9b08-0b610401361f	doc-1767187313610	doc-1767187313610_chunk_4	default	)\n\nFramework: Fastify (Node.js) or Fiber (Go) for high-performance HTTP\n\nProtocol: JSON-RPC 2.0 over HTTP/SSE and STDIO\n\nSDK: Official MCP TypeScript/Python SDKs as reference\n\nKey Implementation Files\n\nsrc/\n├── server/\n│   ├── mcp-server.ts          # Main MCP server implementation\n│   ├── transports/\n│   │   ├── sse.ts             # Server-Sent Events for remote clients\n│   │   ├── stdio.ts           # Standard I/O for local clients\n│   │   └── websocket.ts       # WebSocket for real-time bidirectional\n│   ├── handlers/\n│   │   ├── initialize.ts      # Connection initialization & capability negotiation\n│   │   ├── tools-list.ts      # Tool discovery endpoint\n│   │   ├── tools-call.ts      # Tool execution endpoint\n│   │   └── notifications.ts   # Real-time update handlers\n│   └── middleware/\n│       ├── auth.ts            # JWT/API key validation\n│       ├── rate-limit.ts      # Per-user rate limiting\n│       └── logging.ts         # Request/response logging	[-0.121744126,-0.045310117,-0.0063577024,0.0480206,0.0082250405,-0.033754647,-0.0042656963,0.08675489,-0.019492026,0.051085655,-0.037310444,0.06885246,-0.08128928,0.024035774,0.10343368,-0.033228546,0.110927016,0.012418969,0.07242025,-0.1044601,-0.04881742,-0.058255803,0.017392496,0.026409201,0.006085384,-0.040633067,-0.004784077,-0.04846633,-0.0024242674,0.04345343,-0.022835318,-0.079990685,-0.029551728,0.018984199,-0.0762662,0.09207578,0.06963899,-0.07416712,-0.06837486,-0.009118912,0.03877751,-0.026179835,-0.049441792,-0.010514907,0.0049017407,-0.06357476,-0.043004017,-0.013728923,-0.10514795,-0.05951865,-0.052965313,-0.029147437,-0.083651856,0.041334525,0.053398844,-0.034947407,-0.0867343,0.038545206,0.0714411,0.030725626,0.0051935916,-0.05661932,0.041480877,-0.008063228,0.012520018,0.040752564,0.0061948006,0.07096743,0.10836252,-0.030545158,-0.0638889,-0.0043790224,-0.08700834,0.034409825,-0.060521208,-0.094450265,0.0098642185,-0.010039384,-0.039189566,0.016690562,-0.023520015,-0.012099675,-0.027921988,0.079877615,-0.03748788,0.04304766,0.012116405,0.030614842,-0.029247545,-0.031880315,0.045559578,0.05515272,0.020421468,-0.0094483225,-0.013622603,0.046186283,-0.055199992,-0.006651645,-0.048003454,0.027687538,-0.028243052,-0.033264726,0.01613922,0.027396487,0.028349923,-0.038160317,-0.011307733,-0.006058175,0.07910012,0.021052735,-0.06972865,0.055851247,-0.07510027,-0.052468278,-0.05732635,0.020141346,0.00058173673,0.016055021,0.04892103,0.1207863,0.018573456,0.018698748,-0.032230664,0.025615009,0.0076906006,0.006970945,0.040958814,9.122441e-33,-0.06194328,0.087040536,-0.019041255,-0.045657337,0.034277324,-0.06452332,0.05024788,-0.08502884,-0.06435526,0.0025828953,-0.038640685,0.038031347,-0.035220437,0.04641007,0.06757321,-0.1710832,-0.013366152,0.08242968,0.14380462,0.0140068475,-0.024305962,0.01823302,0.042849924,0.054852318,0.11565119,-0.03903838,0.008914372,0.052326687,-0.005029478,0.0029760296,0.052797895,0.021695381,-0.0072829365,0.036466833,-0.0015640189,-0.10282668,-0.05739172,-0.09556236,-0.034643948,-0.017488465,-0.058775917,0.018084323,-0.14884959,0.049818084,-0.047320288,-0.09623695,-0.1005145,-0.02710371,0.059088908,0.017171094,-0.022472864,0.037935,0.0550985,0.040734716,0.036422934,-0.028036922,0.069790445,0.017087322,0.052452926,0.046495598,0.006978701,-0.064023174,0.03675196,-0.11255699,0.09445189,0.032516338,-0.034989182,-0.04979431,0.037229426,0.011884228,0.008791888,0.04494098,0.04247951,0.0032842667,0.0057332395,0.0059955325,-0.042465527,0.04287832,-0.02631364,-0.019660907,-0.093184635,-0.015496214,-0.019641146,0.09689289,0.07032104,-0.021760127,-0.06237881,0.036955003,-0.011901537,0.010885255,-0.034365572,0.007568658,0.06976621,-0.02262298,-0.0874899,-7.447116e-33,0.042438455,-0.014571936,-0.08192023,0.12584715,-0.05511905,-0.07111975,-0.03526694,-0.04316102,0.025165187,0.046749413,0.035268504,-0.070264824,0.038440213,-0.022122828,-0.020864025,0.041963335,0.008070303,-0.09537264,0.05409333,-0.078609854,-0.036638357,0.011367643,0.018538194,0.0137751335,-0.030462744,0.041000973,-0.012082191,0.013170601,-0.08861515,-0.08802718,-0.014023508,0.03846676,0.0013717291,-0.010197509,-0.009079441,0.009096075,0.07444924,0.11455186,0.08074844,-0.0416726,0.10814518,-0.02004393,0.017762681,0.077607974,-0.034158494,0.038656652,-0.0685565,0.06244556,-0.043319874,-0.025639145,-0.04641584,0.00083220203,-0.010959106,-0.03790051,-0.05223343,0.005059126,0.044602886,-0.016682802,-0.06320229,-0.012287961,0.059680935,-0.07183797,0.030240323,0.08461037,0.03174937,0.0025182005,-0.08868401,-0.04328106,0.01946183,0.021803603,-0.011937422,9.130243e-05,0.0022282277,0.00030249564,-0.022806281,-0.0064929295,0.042376343,-0.01786762,0.036738012,0.05863055,-0.06145969,0.14962861,-0.0009879831,0.0022402792,-0.0412734,0.026295666,-0.02284291,-0.030836498,0.06668289,-0.019168178,-0.044025663,0.04348669,-0.051090896,0.05883779,0.03577907,-5.7762186e-08,-0.014216915,-0.008834539,-0.052796286,-0.006166852,0.03600963,0.05595674,-0.05087078,0.020484515,0.07595654,0.029841242,-0.021184374,-0.048580255,-0.051599216,-0.062974505,0.09482498,0.0007221168,-0.00796013,0.037284695,-0.02245128,-0.067626625,0.078125745,0.043464806,0.013516549,-0.015024487,0.028687967,0.008795067,0.08508366,0.06172672,-0.06874401,-0.025088983,-0.039977025,-0.024827618,-0.014573145,0.023652377,0.058216337,0.02621572,-0.09219264,-0.0041413177,0.017178968,0.07309076,0.0009209428,0.03929191,-0.052739125,0.0314386,0.01822104,0.041999236,-0.025387773,0.04303887,-0.012437365,-0.017624691,0.019087449,-0.013454366,-0.06874646,0.0003875898,0.03207538,0.05594442,0.013637911,-0.081247784,0.0046028793,0.027696643,-0.018356865,-0.011917044,0.00906586,0.020324277]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 4, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.608977+00	2025-12-31 13:21:54.608977+00
857b1292-b5c3-4dc8-9f10-246c6cfb2938	doc-1767187313610	doc-1767187313610_chunk_5	default	e handlers\n│   └── middleware/\n│       ├── auth.ts            # JWT/API key validation\n│       ├── rate-limit.ts      # Per-user rate limiting\n│       └── logging.ts         # Request/response logging\n\n2.2 Authentication Gateway\n\nThe Authentication Gateway manages OAuth flows for 2,000+ third-party services.\n\nOAuth Flow Architecture	[-0.0865078,0.0031015363,-1.7460312e-05,-0.036309097,0.04457481,-0.079086535,0.036413915,0.038486112,0.06570792,0.023507338,-0.044044342,0.005355047,0.004297853,-0.01471209,0.05539422,0.06297425,-0.024121167,0.02034552,-0.039680004,-0.122176185,0.06487415,-0.015219716,-0.02443865,0.021106243,-0.031829648,-0.08300809,0.011288449,-0.012859516,0.0031493742,-0.0043554627,-0.010662256,-0.033039585,-0.10474094,0.035502434,-0.12198514,-0.02044058,0.0597675,-0.02646708,0.01648064,-0.046103872,0.03609478,0.0140704755,-0.0608398,-0.014050205,0.0065285964,-0.022397617,-0.06657161,-0.057593025,-0.10552762,0.052620783,0.01892579,-0.029541379,-0.042111512,0.024155684,-0.032270506,-0.08433659,-0.073793255,-0.051907122,0.042485956,0.067349374,-0.008890051,-0.08213786,0.031908482,0.0149931125,0.001237295,-0.05599784,-0.045309294,-0.01880417,0.025585266,-0.053460542,-0.046794392,-0.039278664,-0.100460544,-0.039665915,0.047757506,-0.07225082,-0.0416432,0.026409945,0.021627357,-0.07776762,0.029602218,0.053029858,0.063675225,0.077461936,0.024734931,0.059723552,-0.02037759,0.013816377,0.029527664,0.09137222,-0.016171569,-0.020706076,-0.0072488333,0.019773293,0.056332022,0.052655738,-0.11196537,-0.031473413,-0.06906031,0.029843502,-0.057530217,0.032651704,0.0058299573,0.051058453,0.044979393,-0.02097858,0.020652896,0.011267481,0.066501245,0.06019136,-0.0029884598,-0.00876367,0.0034603758,-0.056819748,-0.03067174,0.029190943,-0.009134794,0.016280623,0.052302267,0.10346107,0.022998136,0.025078643,-0.009153685,-0.09276995,0.010987362,0.0035212731,0.030868368,6.82627e-33,-0.05617733,0.082850724,-0.014026712,0.002888002,0.0122170355,-0.016051598,0.012023454,-0.034567397,-0.042211737,0.010614602,-0.07467298,0.067849495,-0.009431515,0.026860427,0.0868195,-0.09599604,0.008433541,0.029689867,0.063477546,0.009428541,0.029720793,-0.08278397,0.0208101,0.08368662,0.053883072,-0.018283756,0.020878138,0.050192785,-0.026559709,0.025996806,0.0877359,-0.003565184,-0.015405973,0.042524967,0.008478039,0.0005404614,0.058978185,-0.03510674,-0.006629451,-0.042732976,-0.105344556,0.02642477,-0.12023768,0.06791002,-0.12500624,-0.08328346,-0.052140873,0.004847423,0.11200129,0.06725999,-0.0642435,0.061745647,0.050424352,-0.040666096,0.059253093,-0.048154324,-0.021869741,0.07833871,0.008584587,0.004187796,0.035264514,-0.04656217,-0.028616829,-0.013154498,0.069424026,0.054549713,-0.02635177,0.0156234475,0.0014663691,-0.009515077,-0.019550774,0.042867508,0.035560586,-0.011180905,-0.06244339,-0.046071913,0.044190492,0.07105082,0.019750196,-0.022736505,-0.05976475,-0.035512287,-0.025722494,0.09807137,0.03940593,-0.021294547,0.0010422299,-0.0017197783,-0.006096155,0.029480988,0.00884834,0.005398488,0.017883714,0.08203548,-0.09503138,-5.9139775e-33,-0.011654461,0.031202065,-0.026677249,0.045758765,-0.058585007,0.018516285,0.004166415,0.044498462,0.029453564,0.09161829,0.010060086,0.034098208,0.09830508,-0.0032574746,0.03898245,-0.044628866,-0.017782463,0.017441828,0.036260568,-0.03411419,0.019691095,0.04278183,-0.021945903,-0.01832562,-0.04208372,0.06464755,-0.016852401,0.0070808306,-0.06205097,-0.04378212,0.0358626,-0.013167022,0.018644392,0.013674016,-0.040398993,-0.11388197,0.08336824,0.11481549,0.009535645,-0.009674544,0.05001208,-0.028384127,0.014052179,0.017779814,-0.022786612,0.020641899,-0.060463797,-0.009593176,-0.02063554,-0.067334406,-0.007388613,0.014110523,0.019655598,0.029820688,-0.050813697,0.050477415,0.11736788,-0.018523525,0.06430555,-0.08825432,0.06984106,-0.008632594,-0.005641181,0.15615137,0.016867135,-0.023467269,0.006817218,0.013656097,-0.042108476,0.04861633,-0.006860508,-0.0133969225,0.013215932,-0.011596478,0.06089996,-0.01984842,0.026319517,-0.124655895,-0.004748541,-0.0079320865,-0.046787646,-0.00032583222,0.031420194,-0.014140973,-0.04235052,-0.08946608,0.005590742,0.023515139,0.10096752,0.052533276,0.027253764,0.009033177,-0.07002212,-0.006264633,-0.0013809921,-3.82979e-08,-0.037838083,-0.0727329,0.033839326,-0.008612882,0.022761432,0.08237671,-0.007950075,0.03786902,0.015609786,-0.0071542575,0.018266624,0.046438962,-0.020911204,-0.076115325,0.065376915,-0.004105195,-0.008781733,0.037085794,-0.019042956,-0.06043405,-0.091690175,0.018587094,0.0829679,-0.071135044,0.00090296456,-0.009978852,0.07161552,0.090671025,-0.053626888,-0.061698493,-0.107711315,0.044071823,0.028393408,-0.11659446,-0.13117076,0.066369705,-0.062212605,-0.026279714,-0.022862192,0.006899734,-0.021770589,-0.07993793,0.037676986,-0.00787877,0.04348766,0.11438517,-0.058360927,0.06498745,0.036149338,-0.08131797,-0.012425446,0.004744259,-0.029554566,0.09442812,-0.09280377,-0.0067094686,-0.034682065,-0.05040614,0.053488918,-0.09994854,0.049915865,0.060657427,0.08832293,-0.06470635]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 5, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.612404+00	2025-12-31 13:21:54.612404+00
a6402114-e648-4796-8037-a63b328f43a5	doc-1767187313610	doc-1767187313610_chunk_6	default	limiting\n│       └── logging.ts         # Request/response logging\n\n2.2 Authentication Gateway\n\nThe Authentication Gateway manages OAuth flows for 2,000+ third-party services.\n\nOAuth Flow Architecture\n\n┌─────────────────────────────────────────────────────────────────────────┐\n│                        OAUTH FLOW SEQUENCE                               │\n├─────────────────────────────────────────────────────────────────────────┤\n│                                                                         │\n│  1. User clicks "Connect Slack"                                        │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  Auth Gateway generates state token     │                           │\n│  │  • state = encrypt(user_id, app, nonce) │                           │\n│  │  • Store in Redis (5 min TTL)           │                           │\n│  └────────────────┬────────────────────────┘                           │\n│                   │                                                     │\n│     2. Redirect to Provider                                            │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  Slack Authorization Server             │                           │\n│  │  https://slack.com/oauth/v2/authorize   │                           │\n│  │  ?client_id=YOUR_CLIENT_ID              │                           │\n│  │  &scope=chat:write,channels:read        │                           │\n│  │  &redirect_uri=YOUR_CALLBACK            │                           │\n│  │  &state=ENCRYPTED_STATE                 │                           │\n│  └────────────────┬────────────────────────┘                           │\n│                   │                                                     │\n│     3. User Authorizes                                                 │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  Callback Handler                       │                           │\n│  │  • Validate state token                 │                           │\n│  │  • Exchange code for tokens             │                           │\n│  │  • Encrypt tokens with AES-256-GCM      │                           │\n│  │  • Store in Vault                       │                           │\n│  └────────────────┬────────────────────────┘                           │\n│                   │                                                     │\n│     4. Tokens Stored                                                   │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  Credential Vault                       │                           │\n│  │  • HashiCorp Vault / AWS Secrets Manager│                           │\n│  │  • Per-user encryption keys             │                           │\n│  │  • Automatic token refresh              │                           │\n│  └─────────────────────────────────────────┘                           │\n│                                                                         │\n└─────────────────────────────────────────────────────────────────────────┘	[-0.0820202,-0.0023135801,0.03151376,0.018069448,0.025459073,-0.11751465,0.068876535,-0.02276114,0.050219513,0.05309382,-0.05925879,-0.013318873,-0.0040640347,0.058123164,0.05486771,0.019332713,-0.02036551,-0.006154361,-0.0387724,-0.10236298,0.12051114,-0.010767292,0.018416297,0.06522728,0.0038759056,-0.12718712,0.042721882,-0.032008555,-0.016563741,-0.008451433,-0.0028740875,-0.04008001,-0.065928586,0.02768319,0.00022181976,-0.0060560377,0.069815874,-0.018790545,0.026253464,0.0048626014,0.0077333576,0.007505617,-0.016761588,-0.0031998556,0.014362856,-0.076216765,-0.03149674,-0.062363125,-0.019357134,0.033357643,0.0133871995,0.07496599,-0.037057042,0.06937869,-0.051618163,-0.06735922,-0.059810787,0.042072847,0.020924484,-0.020271279,-0.013702586,-0.08657509,0.030171597,-0.056665845,-0.02550959,0.04729857,-0.052125357,0.020033645,-0.028307762,0.05612266,-0.019757826,-0.024377344,-0.1251573,-0.077700794,0.08604921,-0.07318296,-0.023579607,0.036281638,-0.05125968,-0.114129856,0.008346335,0.03037053,0.024322242,0.06431267,-0.07854191,0.013970622,0.0060971007,-0.049912564,0.037641603,-0.006877866,-0.0029255776,0.0130705,0.026314585,0.0379497,0.05312177,-0.01879468,-0.06351891,0.016081538,-0.051560927,0.041567087,-0.03981328,0.0075780773,0.031520076,0.009834011,0.06722203,-0.021483278,0.018313635,-0.042891912,0.033230513,0.05599754,0.011405985,0.10827506,0.0386347,0.034937434,0.045922987,0.06515785,-0.008700775,0.003167111,-0.021847995,0.10638478,0.08772943,0.0034011528,-0.010541442,0.017313246,0.053500813,0.020644818,0.05063855,9.3844335e-33,-0.0015300189,0.078622825,-0.011120817,0.03800651,0.01923511,0.03515826,0.01793439,-0.06729036,-0.047020283,0.04863619,-0.13310426,-0.0164726,0.031764943,-0.0070230793,0.060044527,-0.079285555,0.0067122583,0.015156288,0.060400646,0.094720565,-0.008069974,-0.062274437,0.036317967,0.022796182,0.053939722,-0.03663343,0.017683106,-0.013463441,-0.022669872,0.005021515,0.043305892,0.02008082,0.04720134,0.046454627,0.022088714,-0.06427218,0.073780894,-0.011300966,-0.02011907,-0.034646094,-0.08389305,0.053346507,-0.07757929,0.03295543,-0.036509175,-0.102376886,-0.060853776,0.016417395,0.102071464,0.041551083,-0.06476853,0.1019048,0.03622457,-0.02395992,0.058947884,-0.14147936,-0.053485163,0.026417743,0.01140764,-0.0072835437,0.058443207,-0.08937727,-0.024114897,-0.030661596,0.055879503,0.028723681,-0.03456145,0.048358563,0.01670919,-0.04551825,-0.05550905,0.013901467,0.00032798832,-0.032631792,-0.08585908,-0.050296783,0.09015422,0.097930335,0.09288082,-0.06330952,-0.042082474,-0.06412667,-0.04778353,0.07064502,0.022660503,-0.039023522,-0.010084975,-0.022687512,-0.09417019,0.017726189,-0.028900899,0.026536848,0.047448266,0.0120526645,-0.057449244,-8.595216e-33,0.037231892,-0.009754027,-0.006989622,-0.016872624,0.00786355,-0.0010198697,0.059599087,0.025773315,0.013161268,0.047966324,0.051557764,0.009545267,0.054913074,0.07512536,0.0724347,-0.01571792,0.008075047,0.029181354,0.017722933,-0.054583177,-0.004007255,0.059928034,-0.06825397,-0.014828446,0.006771081,0.07871637,-0.08522925,0.04203873,-0.016705059,-0.10097501,-0.012845411,0.005068456,-0.09439455,-0.04174698,-0.006181834,-0.07495645,0.03807954,0.14152904,-0.0580968,0.027525794,0.036194935,-0.04608234,-0.015796103,-0.020728977,-0.015922796,-0.015364727,0.012000392,-0.024664605,-0.11383644,0.015026449,0.016835056,-0.009021513,0.06054904,0.033688676,-0.033889588,-0.018217145,0.084782615,-0.060138136,0.008407349,-0.10645592,0.037572484,0.010130214,0.02753688,0.1010422,0.06049986,-0.06961346,-0.021196153,0.066156626,0.008901496,0.0401134,0.03167825,-0.06551368,0.004833155,0.016264921,0.06084725,-0.026838854,-0.021499636,-0.12102964,0.018494334,0.031644758,-0.10349621,0.0006941301,-0.0032380947,0.07231178,-0.0003262682,-0.022366373,-0.020394877,0.05205909,0.08265455,0.040909484,-0.0021884844,-0.082304664,-0.08651723,0.027976137,0.002035749,-5.9536532e-08,-0.04676797,-0.060530882,-0.060431633,0.027569376,0.09222259,0.06796253,-0.03798741,0.009223752,-0.0630863,-0.012793317,-0.01468605,0.04603457,-0.008395728,-0.0921645,0.025115523,-0.019678084,-0.05822127,-0.0576942,-0.041314263,-0.09166526,-0.081826486,0.007845261,-0.09252919,-0.017586397,-0.062051002,-0.024432823,0.07545024,0.05939322,-0.023854135,-0.037237898,-0.062261403,-0.008522578,-0.0056221085,-0.037517898,-0.07324522,0.01279983,-0.046635102,0.017326573,-0.031432386,-0.0042406423,-0.010464752,-0.02876796,0.09346879,0.007397539,0.02300222,0.017992182,-0.039884035,-0.010858015,0.076330714,-0.071818136,-0.09757035,-0.014760812,-0.02458275,0.10930433,-0.026875552,-0.015214745,-3.8852184e-05,-0.02152373,0.05453539,-0.011039054,0.06870924,0.034594957,-0.014586065,-0.009144231]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 6, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.615965+00	2025-12-31 13:21:54.615965+00
280ea872-0a7a-456d-b2a0-a521b31834b9	doc-1767187313610	doc-1767187313610_chunk_7	default	───────────────────┘                           │\n│                                                                         │\n└─────────────────────────────────────────────────────────────────────────┘\n\nSupported Authentication Methods\n\n2.3 Tool Registry\n\nThe Tool Registry manages the catalog of available actions and their schemas.\n\nTool Definition Schema	[-0.03672067,-0.07814182,-0.0985099,0.0046170824,0.0038026012,0.010560547,0.048740406,-0.015418764,-0.02322243,0.017391747,0.12138656,-0.04339594,0.008270666,0.04293131,0.06709865,0.07835376,0.008820058,-0.032414064,0.043601252,-0.021658078,-0.004401192,0.028590634,0.03272709,0.051932298,0.020106174,-0.044616226,-0.04793596,-0.0831833,-0.047012426,0.014062999,0.013501078,0.0030584508,0.0104569,0.013256134,0.067432195,0.082353815,0.066636704,-0.02009883,-0.016003104,-0.07833694,-0.056966297,-0.024342071,-0.0440572,-0.0357645,-0.097964466,0.011012284,-0.02892151,-0.04623358,-0.08063622,0.02709258,-0.024180427,-0.018424338,-0.035642613,0.013564217,0.042418696,0.047306925,-0.07382392,0.01674896,0.017677747,0.050088298,-0.0055844705,0.016834838,-0.0713357,0.03126353,-0.08230749,0.05164504,0.023294346,-0.041632902,0.037436165,-0.060684036,-0.08374149,-0.04732476,-0.08782695,0.012227626,0.06101997,-0.052622654,0.022684552,-0.02321573,-0.021141693,-0.16419326,-0.0794308,0.044074606,0.027794473,0.09801807,0.014750863,0.09961952,-0.03782909,-0.045778867,0.07509635,0.05911263,0.013260062,-0.08323811,-0.03477809,-0.040512268,-0.009345406,-0.049272522,-0.03150911,0.04076784,-0.04185127,0.009210451,0.019314623,-0.029177796,-0.050083186,-0.035419304,0.041007593,0.020035455,-0.054289293,-0.1133723,0.012357244,0.076610394,-0.050046667,-0.04463366,-0.007993602,-0.11325077,-0.0020308287,-0.00087231514,-0.07099976,-0.017380824,0.038917504,-0.010276693,0.06538083,0.032683317,0.07169813,-0.06446051,0.03747489,0.0071203145,-0.015865676,5.524742e-34,0.009238806,0.007907052,-0.028141288,0.07400745,0.0011987325,-0.011085401,0.07177753,-0.0043616653,-0.07655048,0.048249185,0.012355542,0.04572299,-0.066858016,0.022486273,0.058380734,0.03648268,0.022514967,0.037041005,0.04508098,0.02324862,-0.014552233,0.03566761,-0.03169083,0.073709,-0.015159304,0.0029765524,0.029783059,0.030987622,0.021362845,0.061182395,0.00498608,-0.031503793,0.012686769,0.07836085,0.033850133,0.07014464,0.008818528,-0.041943137,-0.009691516,-0.053023268,0.004252934,0.0025314728,-0.06066536,-0.067307584,0.016718319,-0.028308066,-0.03696159,0.033881027,0.105910845,0.03515925,-0.021556351,0.023348749,0.14241229,0.045532327,-0.023026653,-0.06657463,-0.066309765,0.083392344,0.025126487,-0.006802073,-0.007927108,0.04919599,-0.034656912,-0.012067682,-0.01582827,-0.10026642,-0.058512263,0.019627327,0.039155208,0.019331643,-0.053042483,0.06280433,-0.006227984,-0.008683845,-0.0304394,-0.1326302,0.03347999,-0.01868813,0.03398195,-0.0028557281,-0.12252598,-0.07450326,-0.04963053,0.015348721,0.026780521,0.01786206,0.027761983,-0.012261328,-0.03690663,-0.04980334,-0.041626625,-0.050085973,-0.09028372,0.10080158,0.0013143751,-4.004854e-33,0.08234477,-0.04488586,-0.0040106406,0.015642114,-0.0634466,0.008820202,0.012915317,-0.03373167,0.022203049,-0.064425215,0.025395779,0.01652873,0.030284997,-0.03960189,0.14980498,-0.014002529,-0.12279038,-0.028409235,0.0166706,0.041167565,-0.008235339,-0.014378932,-0.029327806,0.09145044,-0.0028532434,-0.0776228,0.034218874,0.0554442,0.048955206,-0.031438798,0.033977807,0.04938995,-0.08051969,0.014801667,-0.049534403,-0.0750592,0.054358475,0.022057347,0.012990264,-0.0028182846,0.021819094,0.062497754,-0.03639864,0.044103373,0.047734603,0.06933863,0.0034164249,-0.008539879,-0.0047183014,-0.027925063,0.050511114,-0.052435074,0.038963843,-0.06806637,-0.008153031,0.08152812,0.047525186,-0.015307916,0.023454588,-0.013861247,0.0018712134,0.048339956,-0.047933854,0.10079474,-0.0055970624,0.025447516,-0.073609605,0.044114843,-0.104751214,-0.02101158,0.01705152,-0.016944299,-0.03437385,-0.06503365,0.044890117,-0.06498786,-0.058632523,-0.07957958,-0.02155322,0.0057314765,0.056937516,0.0060151196,0.05258871,-0.008030849,-0.031696316,-0.086833894,-0.034404397,0.11296771,-0.016937193,0.021095604,0.004945475,0.07705766,-0.02984937,0.040998034,-0.03588539,-2.9201695e-08,-0.03967396,-0.014728376,0.055013787,-0.11668417,0.100018315,0.1191326,-0.009165008,0.08207471,0.01220894,-0.03676625,0.059733704,-0.02682503,-0.060555216,-0.036669564,0.0005798924,-0.022775406,-0.037368752,0.064525016,-0.0392368,-0.0024727683,0.031623136,-0.01898981,0.049512293,-0.047894813,-0.03675986,0.04404353,-0.054002814,0.110070646,-0.02949849,0.04570453,0.033330303,-0.001959607,0.049237695,-0.02330702,0.0069504566,0.056357436,0.0034282554,-0.009794009,0.012714257,-0.0059682527,-0.059438966,-0.111954674,-0.009100746,-0.006806862,-0.021752572,0.06781147,-0.007231829,0.006632227,0.005182084,-0.0564279,-0.07417163,0.018336082,-0.015628124,0.12872152,-0.075783506,0.07830755,0.055382233,-0.061672747,0.078339845,-0.06437529,0.022623729,0.033524003,0.070625864,0.009380921]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 7, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.619023+00	2025-12-31 13:21:54.619023+00
61efc104-622e-49ee-a024-1d55050519f6	doc-1767187313610	doc-1767187313610_chunk_8	default	───────────────────────────────────────────┘\n\nSupported Authentication Methods\n\n2.3 Tool Registry\n\nThe Tool Registry manages the catalog of available actions and their schemas.\n\nTool Definition Schema\n\n// Example Tool Definition\n{\n  "name": "slack_send_message",\n  "title": "Send Slack Message",\n  "description": "Send a message to a Slack channel or user",\n  "version": "1.2.0",\n  "app": "slack",\n  "category": "messaging",\n  "inputSchema": {\n    "type": "object",\n    "required": ["channel", "text"],\n    "properties": {\n      "channel": {\n        "type": "string",\n        "description": "Channel ID or name (e.g., #general or C1234567890)"\n      },\n      "text": {\n        "type": "string",\n        "description": "Message text (supports Slack markdown)",\n        "maxLength": 40000\n      },\n      "thread_ts": {\n        "type": "string",\n        "description": "Thread timestamp for replies"\n      },\n      "blocks": {\n        "type": "array",\n        "description": "Block Kit UI components"\n      }\n    }\n  },\n  "outputSchema": {\n    "type": "object",\n    "properties": {\n      "ok": { "type": "boolean" },\n      "ts": { "type": "string" },\n      "channel": { "type": "string" }\n    }\n  },\n  "rateLimit": {\n    "requests": 50,\n    "window": "60s"\n  },\n  "authentication": {\n    "type": "oauth2",\n    "scopes": ["chat:write", "chat:write.public"]\n  }\n}	[-0.05353424,-0.07791671,-0.046299778,0.012520165,-0.052794762,-0.006752114,0.052828785,0.020553632,0.002970761,0.07018705,0.043379337,-0.052926086,0.06586194,0.082148775,0.12074793,0.08634123,0.036307186,-0.08586406,-0.022069134,-0.012406821,0.048487242,0.01617599,0.049579747,0.08807503,0.007956009,-0.121804215,-0.016503561,0.029196903,-0.0461441,0.07107922,0.022257207,-0.06631447,0.024680397,0.058550037,0.051991668,0.09541596,0.062807314,-0.021359744,0.008827056,0.010757157,-0.08522864,-0.08470704,-0.054565735,-0.0314023,-0.009827253,-0.05589257,0.018847125,-0.030603321,-0.03455579,0.02456271,0.007725552,-0.009450129,0.03652421,0.07342101,0.0106482385,0.007260181,-0.08310569,0.07608689,0.06693969,-0.002784561,0.03604524,-0.035456646,0.01766151,-0.008346677,-0.054541998,0.06630184,-0.017373387,-0.031760234,0.039492637,-0.033590734,-0.0643193,-0.0335074,-0.09607617,-0.026747748,0.055160385,-0.0084175635,0.0548429,0.026053574,-0.046301465,-0.13039827,-0.064093575,0.025427252,-0.04605624,0.050210617,-0.03464846,0.08861244,0.0017205664,-0.03288783,0.019441228,0.037104238,0.010402977,-0.070415705,-0.03926615,-0.014375783,-0.03987104,-0.022597944,-0.027508402,0.06375053,-0.07807101,0.054691184,-0.0017323447,-0.012977407,-0.028034333,-0.08559069,0.115713194,0.017786909,-0.0029940845,-0.077831626,0.011810971,0.048956484,-0.03751935,0.0241792,-0.03465187,-0.012522762,0.04323449,0.05665088,0.007201888,0.009021076,0.020057032,0.022199085,0.09185181,-0.054874025,0.014397664,0.009998646,0.03936932,0.048427284,0.02829398,3.9779996e-33,0.030181082,0.022449525,-0.007891747,0.06867367,-0.015412282,-0.029349575,0.008738571,-0.019428609,-0.04095337,0.012925116,-0.06361104,-0.008360005,0.023178501,0.007959302,0.04124847,0.013652518,-0.049796462,0.0029602172,0.08624943,0.05925604,-0.043373987,-0.03112787,-0.010477458,0.00777155,0.02112394,0.014007003,0.0600332,-0.0068982835,0.0024961485,0.0125555815,-0.015418071,-0.011249372,0.042417917,0.047278408,-0.008082525,-0.014771204,0.01135526,0.009317027,-0.0017661491,-0.02549335,0.070985205,-0.03161267,-0.055861205,-0.0782779,-0.022198929,-0.037939075,0.0025111423,0.00792679,0.12835696,-0.015770037,0.008907814,0.03745835,0.055600286,0.006040092,0.06109792,-0.11244564,-0.03986339,0.05528383,-0.011858291,-0.02510573,-0.040252265,0.013878957,0.040354613,-0.010734133,0.04431314,-0.017049585,-0.003814431,0.02863978,0.00036775132,-0.082350604,-0.08845314,0.040114976,-0.086206555,0.01111417,-0.09742817,-0.116250336,0.06967409,0.08901277,0.105918646,0.03187768,-0.032606386,-0.05798946,-0.023134485,0.06714376,-0.06646541,0.010024281,0.023806604,-0.072001204,-0.029603701,-0.06436959,-0.06960148,0.009320215,-0.030553924,0.05604238,-0.028508605,-5.123774e-33,0.017787442,-0.024993053,-0.012898581,0.031840745,-0.012658217,0.0077822856,0.038194217,-0.034800977,-0.007387996,0.055520132,0.029210838,-0.068865456,-0.074460186,-0.03843065,0.09398685,-0.055946134,-0.07601441,-0.05295387,0.000767919,-0.016629826,-0.038882397,0.055772506,-0.046471495,-0.007366283,0.04284982,-0.04105876,-0.0018499503,0.07860868,-0.013841107,-0.11514994,0.055891022,0.041802626,-0.06353746,-0.020713862,-0.05590549,-0.13046345,0.06442742,0.11340041,-0.023947911,0.012713877,0.0786409,0.032715544,-0.07698181,0.003820204,0.022542266,0.068579905,0.01348421,-0.07422939,-0.112800375,0.079108745,0.08669353,-0.06653968,0.0765237,-0.018833788,-0.051446766,0.040896427,0.05638237,-0.061386846,0.011368504,-0.09271524,0.009442712,-0.030331008,0.032587595,0.07291246,0.079924636,-0.03301948,-0.014012409,0.011205026,-0.12334793,-0.017903632,0.03854116,-0.12072539,-0.010397418,-0.04005606,0.0984366,-0.025727002,-0.0776245,-0.09375926,-0.05363922,-0.0046646567,0.0021611906,0.047388583,0.042645246,0.06480539,-0.0020547728,-0.001749685,-0.029251892,0.15244055,-0.013728985,0.019709049,-0.026802586,0.008133113,0.009874565,0.013697461,-0.006980697,-5.9247714e-08,-0.036897667,0.016280912,-0.07829139,-0.043525703,0.0031078255,0.09811132,-0.050926708,-0.038035262,0.022381328,-0.01039196,0.017860603,0.0033975102,-0.06114744,-0.0357557,-0.065900415,-0.10293519,-0.072487526,0.02916994,-0.026250152,-0.0047640656,0.052788727,0.0032981767,-0.03631354,0.01658073,-0.0019672601,0.037110362,-0.035239164,0.1394593,-0.032804426,-0.007010707,-0.0029250786,-0.027198939,0.08573024,-0.027244117,-0.034408104,0.044411436,-0.021308292,-0.032725554,0.009221125,0.0638379,0.0023173224,-0.048210982,-0.03362469,-0.04132786,0.003286721,0.039846953,-0.02856084,-0.028515166,0.0754522,0.031327263,-0.032756977,-0.018964944,0.008688029,0.08183236,-0.05138068,0.018458663,0.03800087,-0.022358889,0.08907392,-0.022201426,0.056526158,-0.006805346,-0.03562655,-0.008422088]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 8, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.622489+00	2025-12-31 13:21:54.622489+00
ed757252-7324-40ec-bd22-06f3c20f5f7f	doc-1767187313610	doc-1767187313610_chunk_9	default	nnel": { "type": "string" }\n    }\n  },\n  "rateLimit": {\n    "requests": 50,\n    "window": "60s"\n  },\n  "authentication": {\n    "type": "oauth2",\n    "scopes": ["chat:write", "chat:write.public"]\n  }\n}\n\nTool Categories (Initial MVP)\n\n2.4 Execution Engine\n\nThe Execution Engine runs tool actions in isolated, secure sandboxes.\n\nSandbox Architecture Options\n\nExecution Flow	[0.00023240395,0.09031482,-0.05661032,0.04559479,-0.026278716,-0.0634152,-0.017496418,-0.050307088,-0.004701671,-0.033761322,-0.0020911102,-0.026453387,-0.038324043,0.008368041,0.0786943,0.067869164,0.08584167,-0.0750918,0.03473216,-0.04647777,0.06441442,0.027807632,0.00014919057,-0.08523108,-0.04778508,-0.05215977,-0.069264725,-0.02971754,0.015779924,-0.028238516,0.0987037,-0.012579784,-0.07013009,0.046902414,0.046771444,0.03304502,-0.009658818,-0.06004311,-0.03169991,0.018212928,0.017421545,-0.013425667,-0.13866861,-0.037320517,-0.018578038,-0.091030486,-0.05099369,-0.07654205,-0.03501594,0.030935416,-0.018431108,-0.063200906,0.0006356488,0.034706343,0.04082191,0.0077364496,-0.09876243,-0.004703407,0.020671489,0.013984517,0.02466245,-0.01953018,0.010808153,-0.02666005,0.023601841,0.021978855,0.06270552,0.019310573,-0.010473022,-0.03897516,-0.02490418,-0.008564969,-0.07441146,-0.033446155,0.0428139,-0.04975716,-0.07158759,-0.0007566406,0.021234196,-0.08774695,0.00073555426,-0.008637648,-0.018598545,0.0458392,-0.042174626,0.096223295,0.013168921,0.05553761,0.07002456,0.10536558,-0.05332265,-0.054774284,-0.017429084,0.016812487,0.09393775,-0.06496256,-0.044679135,-0.007272375,-0.07286538,0.018059729,0.0051664314,-0.03858563,0.0059040803,-0.03893133,0.02375102,0.02646193,0.024320973,0.023049533,-0.009068359,0.07303604,-0.050138965,0.031876214,0.009879683,-0.038185976,0.008084012,0.020149758,-0.023127941,-0.035734143,0.046512302,0.08908217,0.11294174,-0.078687124,-0.018252328,0.013890473,0.023427181,0.0724535,0.00020893264,2.3243469e-33,0.07830779,-0.07667171,-0.07190299,0.04716465,0.08772015,-0.009183044,0.035043024,0.013294493,-0.04882631,-0.04626376,-0.022726122,0.016598478,-0.0005555107,0.067094244,0.078936376,-0.09726713,-0.0022507876,0.092264734,0.08743031,0.025102483,-0.0683001,0.022093987,-0.07971803,0.06288991,0.002480824,0.05453294,-0.0015045266,-0.07144425,-0.019332474,0.017212536,0.0542114,0.021016853,0.019156037,0.09185348,0.015448254,0.020697452,-0.009936642,0.00711121,-0.027201109,-0.06746926,-0.026328767,-0.010889512,-0.0659617,-0.014791261,-0.07715265,-0.091841154,-0.095100045,0.03294335,0.07017161,-0.0060589192,-0.009301769,0.07832388,0.03133682,0.014079167,0.07126709,-0.106553294,-0.059923284,0.03724328,-0.0509201,0.052812185,-0.030863572,-0.0032860483,-0.026841857,-0.018320356,0.054610364,0.008057645,-0.044295527,0.03838578,0.00920538,0.022088079,-0.042598613,0.05178109,0.05718975,0.061682068,-0.060908996,-0.077498496,0.046671227,0.05190037,0.0013041849,-0.036429435,0.004433624,0.048677273,0.025614936,-0.03931533,-0.025036566,-0.009642657,0.036951132,-0.002440827,0.016880529,-0.021534257,-0.0038682693,0.0036688915,-0.00014952311,0.0103015825,-0.08722371,-3.0896896e-33,0.0013121612,-0.0172979,-0.10678546,0.07073506,-0.016545473,0.054472793,0.036519144,-0.02102485,0.014810022,0.05041728,0.011402949,0.028684508,0.04838726,-0.011628589,0.10490669,-0.062136807,-0.07918004,-0.06783952,0.047972154,-0.04651819,-0.047939166,0.043363284,-0.0032085541,0.03823649,-0.017740041,-0.07018759,-0.034439016,0.014415612,-0.018667473,-0.070921294,0.04910932,0.023243934,-0.05106768,0.02940616,0.050345503,-0.00080791133,0.10043835,0.0922689,-0.039366636,0.008275244,0.072500035,-0.03426588,-0.12404495,0.024215044,0.009555784,0.07127927,-0.03265058,-0.0033429696,-0.03364667,-0.02399805,0.07811587,-0.027654322,0.08002941,0.0031383773,-0.03889956,0.011720505,0.063660026,-0.08161074,0.05525456,0.025259655,0.0791614,-0.04859434,0.0006478539,0.057642095,0.03031627,-0.0985097,-0.036780253,0.062814996,-0.102278166,0.02626002,0.01213127,-0.041437823,-0.011113622,0.03018567,0.01840205,-0.07057936,0.03457922,-0.10744025,-0.037972808,0.055172104,-0.06415433,0.06936566,0.0146125015,0.0023576648,0.00978425,-0.045654487,0.031136874,0.078636736,0.0014176052,0.046832163,-0.033345096,-0.057943936,-0.07695077,0.09034038,-0.027284566,-4.984501e-08,-0.012722392,0.042892653,-0.043549437,0.05841414,0.033768993,0.10291492,-0.011475604,0.060631074,0.030694498,-0.028927622,0.059363574,-0.006089751,-0.04590743,-0.0350075,0.078041844,-0.022104753,-0.046832953,0.029484311,0.009899026,-0.096738815,0.0062525515,-0.006094354,-0.01106323,0.009866841,-0.064689614,0.017029837,0.09992692,0.088044815,-0.05160128,0.036824573,-0.14233455,0.026912188,0.039393574,-0.09717348,-0.034438588,0.09864763,-0.047048397,0.008698475,0.08465165,0.07175055,0.006744035,-0.019820722,-0.02953487,-0.064052954,0.00080032,0.04687941,-0.086606346,0.0082214605,0.007978343,-0.008917754,0.0055086394,0.035355654,-0.019124057,0.082206994,-0.03399765,-0.020539995,0.02835736,-0.12195639,0.07309101,0.008810798,0.060902935,0.032387823,0.058410186,0.03621293]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 9, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.625186+00	2025-12-31 13:21:54.625186+00
f924cd34-6894-4052-bcde-fd8f96489679	doc-1767187313610	doc-1767187313610_chunk_10	default	e", "chat:write.public"]\n  }\n}\n\nTool Categories (Initial MVP)\n\n2.4 Execution Engine\n\nThe Execution Engine runs tool actions in isolated, secure sandboxes.\n\nSandbox Architecture Options\n\nExecution Flow\n\n┌─────────────────────────────────────────────────────────────────────────┐\n│                        TOOL EXECUTION FLOW                               │\n├─────────────────────────────────────────────────────────────────────────┤\n│                                                                         │\n│  1. tools/call Request                                                 │\n│     │  { "name": "slack_send_message", "arguments": {...} }            │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  Input Validation                       │                           │\n│  │  • JSON Schema validation               │                           │\n│  │  • Sanitize inputs                      │                           │\n│  │  • Check user permissions               │                           │\n│  └────────────────┬────────────────────────┘                           │\n│                   │                                                     │\n│     2. Credential Retrieval                                            │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  Credential Service                     │                           │\n│  │  • Fetch from Vault                     │                           │\n│  │  • Decrypt with user key                │                           │\n│  │  • Refresh if expired                   │                           │\n│  └────────────────┬────────────────────────┘                           │\n│                   │                                                     │\n│     3. Sandbox Execution                                               │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  Serverless Runtime                     │                           │\n│  │  • Isolated execution environment       │                           │\n│  │  • 256MB-1GB memory limit               │                           │\n│  │  • 30s-300s timeout                     │                           │\n│  │  • Network egress only to API proxy     │                           │\n│  └────────────────┬────────────────────────┘                           │\n│                   │                                                     │\n│     4. API Request via Proxy                                           │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  API Proxy                              │                           │\n│  │  • Rate limiting (per user & global)    │                           │\n│  │  • Request/response logging             │                           │\n│  │  • Retry with exponential backoff       │                           │\n│  │  • Circuit breaker pattern              │                           │\n│  └────────────────┬────────────────────────┘                           │\n│                   │                                                     │\n│     5. Response Handling                                               │\n│     │                                                                   │\n│     ▼                                                                   │\n│  ┌─────────────────────────────────────────┐                           │\n│  │  Response Processor                     │                           │\n│  │  • Format according to outputSchema     │                           │\n│  │  • Redact sensitive data                │                           │\n│  │  • Log for analytics                    │                           │\n│  │  • Return to MCP client                 │                           │\n│  └─────────────────────────────────────────┘                           │\n│                                                                         │\n└─────────────────────────────────────────────────────────────────────────┘	[-0.028566143,-0.053245217,-0.06842694,0.03208637,-0.006084463,-0.08064632,0.0017386999,0.005110816,-0.0085218195,0.025093177,0.03339276,-0.058990918,0.04025966,-0.02359976,0.06708437,0.058599286,0.017339338,-0.11146407,0.00077036006,-0.06111667,0.019710593,0.017579274,0.025374793,0.00010739766,-0.03851142,-0.06652037,-0.02944409,0.022316644,-0.0798642,-0.018461527,0.05194257,-0.043387175,0.015242005,0.05288908,0.09223567,0.13092215,0.03376973,-0.07103936,-0.011347456,-0.020661896,-0.014366757,-0.06802255,-0.085513756,-0.05326913,-0.018544203,-0.11327228,-0.020269044,-0.11594285,-0.004496489,-0.004476268,-0.0108371265,-0.058309395,0.010493832,0.07811405,-0.008144222,0.012894706,-0.046957493,0.04046981,0.008556711,0.0040021637,-0.009907325,0.042132508,-0.004243016,0.0053734896,-0.024310747,0.0254073,0.01783526,-0.03345379,-0.0058156755,-0.057714492,-0.05553398,-0.0037118357,-0.14834966,-0.038389098,-0.0008945954,-0.040233556,-0.007070948,-0.039151356,-0.06540318,-0.10118238,-0.042798705,-0.0018237411,-0.06718363,0.030155562,-0.07079702,0.101290695,0.03220701,-0.04477877,0.08021343,0.04711822,-0.0010216486,-0.09000756,-0.007544872,0.045911092,0.03376455,-0.0014522161,0.018237272,0.046461508,-0.041170638,0.043066077,-0.0109128,-0.010156537,-0.0009645034,-0.062744424,0.09408722,0.053955227,0.029682428,-0.0077875047,-0.06327881,-0.027909411,-0.0850374,0.05297224,0.005517984,-0.042972576,0.080476396,0.02534532,-0.008665047,-0.0026830207,-0.00045214657,0.08485055,0.12521715,-0.020020409,0.02342971,0.04180429,0.02542241,0.07227599,-0.027208548,8.075755e-34,0.06598312,-0.08976271,-0.03393878,0.09034934,0.07212876,-0.016707156,-0.0005153277,0.022393266,-0.042033926,0.035892133,-0.04452306,-0.08098581,0.026038464,0.004283907,0.06510174,-0.06448427,-0.024627514,0.024888704,0.062682174,-0.0031112218,-0.07069225,0.020322762,-0.058541387,0.05772109,-0.0051963874,0.09101521,0.05065552,-0.020463185,0.023720222,0.019111486,0.012513226,-0.00392599,0.0005893347,0.06724719,0.011222982,-0.006894812,-0.02166085,-0.003605928,-0.021192044,0.03050374,-0.0028498692,-0.009385886,-0.02449137,-0.07936669,0.037825767,-0.09359202,-0.0929276,0.05689835,0.10761898,0.014696574,-0.039141,0.03619947,0.14585863,0.057354007,0.012428485,-0.10161018,-0.019624542,-0.026545852,-0.007261874,0.065444924,-0.026446106,0.010086496,-0.03388798,-0.009569362,0.05758301,-0.011134151,-0.030849876,0.006457056,0.007668886,-0.00056661107,-0.093945295,0.008826768,0.04003569,0.012396383,-0.06268614,-0.0988643,0.03132432,0.013648207,0.04174884,-0.04196427,-0.053298395,-0.0062835603,-0.041035537,-0.010476476,0.0027083901,0.011215987,-0.017738556,-0.0053118714,-0.025257582,0.017695522,-0.04079843,0.018724741,-0.016152568,0.0059257266,-0.08007487,-5.208042e-33,0.02103137,-0.0060155797,-0.09571392,0.046405517,0.016351983,0.04029277,0.021438727,-0.066953324,-0.016572768,0.06255081,-0.07787566,0.038373202,0.05472207,-0.018178398,0.1321594,-0.016011637,-0.067327015,-0.051491406,-0.006337365,-0.019650519,-0.026366664,0.12304414,-0.043546233,0.04409955,-0.005203554,-0.07432273,-0.09828765,0.076600604,-0.025129696,-0.05834866,0.02365478,0.040303107,-0.08010166,0.03126457,-0.008951118,-0.07515927,0.054542854,0.060811978,-0.0040914747,0.050599374,0.052363798,-0.024300015,-0.09049757,0.012900302,0.03842466,0.10097816,-0.015518585,-0.06245492,-0.11164398,0.062113777,-0.012316253,-0.029146938,0.029559469,-0.03723824,-0.015800433,0.015710197,0.03532114,-0.039983608,0.011605762,-0.030081345,0.059838913,-0.023529429,0.014499436,0.053618263,0.054273024,-0.074178256,-0.036211714,0.04822152,-0.11842412,-0.03479403,0.022937708,-0.06853379,-0.060869575,-0.05931956,0.03334876,-0.02610068,-0.06343615,-0.10539752,-0.049654663,0.085978456,-0.033785205,0.024971148,0.009230284,0.036331154,-0.05549628,-0.022048164,0.007853584,0.077732295,-0.040249333,-0.05180267,-0.022817483,-0.045639012,-0.008138363,0.031777173,-0.019850755,-6.1104444e-08,0.014483683,0.015971936,-0.059627403,0.06872817,0.10432178,0.04951694,-0.047047958,0.06452672,0.018594567,0.011730255,0.045686375,-0.026178708,-0.06098189,0.0075869695,0.011478857,-0.039698627,-0.11019178,0.021267174,-0.032344498,-0.11377738,0.044576142,0.010730521,-0.066580996,0.002719147,-0.019166376,-0.043142203,0.03748339,0.110107146,-0.059513986,0.021547936,-0.034159176,-0.044138383,0.018876882,-0.028752355,-0.03403953,0.08031707,-0.02318172,0.009411618,0.01693684,0.07301287,-0.007201502,0.004740228,0.031401306,-0.036938276,-0.023622232,0.052482903,-0.101134405,0.008161784,0.03314287,-0.053010248,-0.03923033,0.027839355,-0.008238307,0.12109251,0.034642812,0.0029132136,0.06977769,-0.06652443,0.08692408,0.045638375,0.023236558,0.059714742,-0.017370092,-0.014106899]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 10, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.628913+00	2025-12-31 13:21:54.628913+00
ae51a5b7-fc79-4abe-a723-99f58f87e7e0	doc-1767187313610	doc-1767187313610_chunk_11	default	───────────────────┘                           │\n│                                                                         │\n└─────────────────────────────────────────────────────────────────────────┘\n\n3. Infrastructure & Hosting Options\n\n3.1 Cloud Provider Comparison\n\n3.2 Recommended Architecture by Scale\n\nMVP / Startup (0-1,000 users)\n\nInfrastructure Stack:\n• Compute: DigitalOcean App Platform or Fly.io Machines\n• Database: Managed PostgreSQL (DigitalOcean/Supabase)\n• Cache: Upstash Redis (serverless)\n• Secrets: Doppler or Infisical (free tier)\n• CDN/WAF: Cloudflare (free tier)\n• Monitoring: Grafana Cloud (free tier)\n\nMonthly Cost Breakdown:\n├── App Platform (2 services)      $50-100\n├── PostgreSQL (1GB)               $15\n├── Redis (Upstash)                $0-20\n├── Secrets Manager                $0\n├── Domain + SSL                   $15\n├── Monitoring                     $0\n└── TOTAL                          $80-150/month\n\nGrowth (1,000-10,000 users)	[-0.024415497,-0.06683933,-0.055448093,0.018721327,-0.047898203,-0.07635108,-0.03800705,-0.0014499172,0.021917945,0.11402986,-0.034765426,-0.040153727,0.0051735984,-0.07072333,0.03042338,0.00035903364,0.07554526,-0.09558502,0.00460007,-0.094021894,-0.06263358,-0.07038891,-0.07249583,-0.00382622,0.02651515,0.010946358,-0.07076712,0.013304664,-0.0318114,-0.027728364,-0.06551665,-0.027889052,0.04421915,0.08996315,-0.04435081,0.071822025,0.06894798,-0.062275503,-0.071444355,-0.052686375,0.065125324,-0.06586504,-0.09491381,-0.001858034,0.01736539,-0.02986066,-0.036334798,0.021827577,-0.004372037,-0.011105836,0.01651706,-0.037630714,0.0062004263,0.080708444,-0.052043937,0.026282135,-0.01670824,-0.045997627,0.036302935,-0.022103176,-0.023259977,-0.048837986,-0.053204868,0.030843634,-0.03580681,-0.0026685172,0.0042304923,-0.0050884797,0.0068425727,-0.034491133,0.0044655204,-0.035388142,-0.016442018,-0.02288188,-0.07208077,-0.004144364,0.07682332,0.0007915823,0.024204448,0.002327971,0.043926798,0.073062815,-0.06286143,0.12122434,-0.10336247,0.008446279,-0.017250953,-0.019171927,-0.009731289,-0.11429271,0.0844572,0.07224059,0.047879174,0.0028901936,-0.0029294244,0.015382855,0.015824147,-0.048123777,-0.046959605,0.0002093389,0.060528237,-0.007276292,0.08896168,-0.015025822,-0.091608085,-0.008061818,-0.030389348,0.03837306,0.039886978,0.04843416,-0.030495003,-0.042200033,-0.013928689,0.00042937152,0.016042076,0.030273639,-0.08149688,-0.0084368875,0.02740574,-0.005989526,0.04865577,-0.017957505,0.010761607,-0.07466823,-0.022489054,-0.0069986046,-0.068882406,6.223132e-33,0.021209616,0.092886575,0.067647904,-0.08335369,0.06441433,-0.0024596474,-0.013811865,0.02503361,-0.06529897,0.016473964,-0.03664364,0.10947775,-0.04525887,0.046979927,0.11625729,-0.035527583,0.04490593,0.05862995,0.112097636,-0.013177122,0.039619863,-0.040119465,-0.043090273,0.063662745,0.119551435,-0.068320446,0.058629554,-0.06692348,0.036708944,-0.00028183998,0.00870146,-0.009469456,0.013577021,0.010647925,-0.0385776,-0.0028139697,-0.06960352,-0.022836277,-0.056274604,0.014827207,-0.05169546,0.0843992,-0.031303745,-0.035934087,0.01199661,0.0025149921,0.045858525,-0.021143908,0.07940865,0.03866822,-0.056620162,0.010957987,-0.0069390787,0.07908105,0.012204768,0.05383131,0.07670514,-0.029089916,0.03518879,0.06428702,-0.07381015,-0.10625179,-0.03715013,-0.0014636818,-0.014313307,-0.027539903,-0.01657165,0.05528673,0.017349694,0.06795102,-0.02575352,0.018154258,0.052484546,0.059161764,0.016489893,-0.020639163,-0.0660377,-0.007052566,-0.08178157,0.02544774,-0.07373786,0.009091996,-0.059877194,0.06720829,-0.027509695,0.042033903,0.0714908,0.10023086,-0.0917828,0.03451001,-0.06753996,0.015608007,0.0820869,-0.046950735,-0.0641038,-7.647194e-33,-0.07791664,-0.04594351,-0.046280436,0.085322715,0.1135731,-0.04269274,0.06583225,0.07728702,0.035165515,-0.009582812,-0.0782646,0.022309437,0.04587753,0.016809102,0.001656185,0.030022418,-0.056326933,-0.07936325,-0.056887526,0.01127066,-0.071575575,0.086652674,-0.011556458,0.0121680135,0.004682028,0.030506793,-0.039350644,0.0046948027,-0.021338155,0.000111576715,-0.0005599596,0.0026264547,-0.05401052,0.045690063,-0.06516188,-0.019678889,0.04656354,0.041323256,-0.014443967,0.021278694,0.02883251,-0.041077167,0.026482992,-0.051184434,0.011911167,0.039701093,-0.074693784,0.0054407315,-0.080053724,-0.07637019,-0.032183316,0.0045066886,-0.039524693,0.03582794,0.03054096,-0.04366705,-0.0057178442,0.108620785,-0.09823162,-0.023976922,0.057627548,0.00071501447,-0.013078536,0.13476968,-0.008498451,-0.004294728,0.0954687,-0.006751218,-0.054121263,-0.055683527,-0.056055393,-0.004557004,-0.046625413,-0.056098796,-0.058013033,0.032596957,-0.055368952,-0.050373115,0.030805416,0.014920841,-0.04851169,0.018900195,0.02478214,-0.001632396,0.016801156,-0.03725857,0.06487454,-0.083656356,-0.0055512744,0.043857913,-0.12386079,-0.0026644997,-0.08283562,0.031783253,0.03183579,-5.188155e-08,0.06975877,0.011833622,0.007852906,0.010957256,0.0099951895,-0.007863102,0.06349713,0.068585575,0.028648527,0.038372282,-0.0024289126,-0.13173267,-0.044160243,0.028034166,-0.016657548,0.014711974,0.02983704,0.07692359,-0.009715203,-0.061136257,-0.03947678,0.099182196,-0.053602953,-0.08123969,0.012905635,0.00042275482,0.06880643,-0.01974086,-0.026267968,0.00260811,-0.0004584692,-0.066097535,0.035225213,-0.071410455,0.04629496,-0.040194456,-0.0526983,0.019614907,0.039892253,0.02910767,0.02578774,0.017458757,0.025467677,-0.0010136837,0.008406941,-0.031620786,-0.117587805,-0.0012091611,0.05745877,0.0243424,-0.0018665339,-0.0059710764,0.029752167,0.03271857,0.10475718,0.0031524876,-0.005435543,0.015596084,0.03466646,0.13840123,0.096539274,-0.061119936,-0.011584875,0.004464034]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 11, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.63293+00	2025-12-31 13:21:54.63293+00
c45ad9e8-a3e0-4909-9ccb-64afa5e053c8	doc-1767187313610	doc-1767187313610_chunk_12	default	$0-20\n├── Secrets Manager                $0\n├── Domain + SSL                   $15\n├── Monitoring                     $0\n└── TOTAL                          $80-150/month\n\nGrowth (1,000-10,000 users)\n\nInfrastructure Stack:\n• Compute: AWS ECS Fargate or GKE Autopilot\n• Database: AWS RDS PostgreSQL or Cloud SQL\n• Cache: AWS ElastiCache or Cloud Memorystore\n• Secrets: AWS Secrets Manager or HashiCorp Vault\n• Serverless: AWS Lambda for tool execution\n• CDN/WAF: Cloudflare Pro\n• Monitoring: Datadog or Grafana Cloud\n\nMonthly Cost Breakdown:\n├── ECS Fargate (4 services)       $300-500\n├── RDS PostgreSQL (db.t3.medium)  $100-150\n├── ElastiCache (cache.t3.micro)   $25-50\n├── Lambda (1M invocations)        $50-100\n├── Secrets Manager                $20-40\n├── Cloudflare Pro                 $20\n├── Monitoring                     $50-100\n├── Data Transfer                  $50-100\n└── TOTAL                          $600-1,100/month\n\nScale (10,000+ users)	[0.007523244,-0.04167011,-0.033338543,0.0302707,-0.0092182495,-0.042033054,-0.029805586,0.00247546,0.048795402,0.11615966,-0.037881553,-0.04077054,0.030601645,-0.063026235,0.005067386,-0.03147439,0.04474357,-0.086078025,-0.036232702,-0.084921956,-0.07813611,-0.036170598,-0.036470965,-0.040346,-0.03595237,0.017900666,-0.02294836,-0.024676332,-0.02395459,-0.025514994,-0.05482213,-0.06486295,-0.016211784,0.070496,-0.04892847,0.027998406,0.019552764,-0.04061905,-0.02740355,-0.011300763,0.024576351,-0.08019526,-0.120503515,-0.046527848,-0.0073721125,-0.0060431133,0.009132308,0.02441993,0.034828972,0.0067704143,0.042580314,-0.06579594,0.03276512,0.06733095,-0.09219455,0.02440167,0.0074908673,-0.04847207,0.055271015,-0.011692124,-0.019051177,-0.07771596,-0.0020804727,0.018064572,-0.01857174,-0.0016922281,0.023226406,-0.009757573,0.049198423,-0.02618058,-0.078869775,-0.08014886,-0.041577857,-0.019538647,-0.04570439,0.038465876,0.09581358,-0.030097436,0.058678675,0.00023154702,0.017186554,0.017047035,-0.07463741,0.05274135,-0.044781566,-0.015241932,0.03608477,0.015968502,0.031022612,-0.06411074,0.08229587,0.0044892738,0.05006267,0.023958879,-0.031509437,0.0013614034,0.008130302,0.04294914,-0.055370066,-0.03086674,0.05957906,-0.01941646,0.08009543,-0.017302005,-0.05085352,0.020548377,-0.032727607,0.055618443,0.009044447,0.017342562,-0.024728557,-0.037625182,-0.022411045,-0.00020989355,0.036258876,0.0152617125,-0.06973067,-0.0500136,0.031724367,0.059421245,0.092437245,0.029436309,0.04345715,-0.023664678,-0.0582419,0.020174399,-0.07596114,6.2120865e-33,0.011494888,0.12289697,-0.0018129594,-0.1317561,0.05425164,0.041528452,0.0233478,0.052879952,-0.05025889,0.024953876,-0.066304065,0.0620703,-0.06454611,0.02344694,0.065473326,-0.021471038,0.042356778,0.035262026,0.06989553,-0.027742526,0.0386603,-0.00059550814,-0.023331191,0.02116172,0.14081873,-0.036367137,0.054071747,-0.04229812,0.0388167,0.008995136,-0.01862368,-0.0098531665,0.05030989,-0.006494216,-0.026504444,-0.010429095,-0.042857826,-0.0470338,0.0148748215,-0.008723429,-0.05238855,0.06824511,0.006011285,-0.074824266,-0.01879937,0.016936544,0.028147101,0.013310547,0.049817562,0.030492721,-0.06362138,-0.029840965,-0.020385267,0.0735791,0.017087625,0.022994423,0.110330984,-0.06546834,0.059446793,0.09168774,-0.15239403,-0.045976065,-0.0109637035,0.04362998,-0.03427923,-0.017294044,0.02702827,0.07968146,-0.020518078,0.02386618,-0.027466277,0.02859177,0.11808138,0.0019490187,0.039752804,-0.034959264,-0.042947203,-0.028250117,-0.047550842,0.056053597,-0.051137116,0.0051082694,-0.0057361913,0.07963201,-0.0453813,0.049115054,0.025623776,0.10726334,-0.06291893,0.023200499,-0.09755921,-0.022073092,0.05539302,-0.04317329,-0.046962507,-6.971688e-33,-0.076782815,0.0023096113,0.004338153,0.09936694,0.082499385,0.0077259666,0.04549497,0.07386106,-0.041475575,0.030071614,-0.12664008,0.01248424,0.013883885,-0.009086681,-0.019993221,-0.022189481,-0.03901572,-0.103059605,-0.009363786,-0.02406248,-0.09479106,0.049503952,-0.015404367,0.020686544,0.027887477,0.030076683,-0.019755835,0.0148452325,0.032679778,0.015765598,-0.017603848,0.027514141,-0.008438236,0.007965365,-0.06502487,-0.04109445,0.077942714,0.059166376,0.012616118,-0.03388846,0.033165354,-0.05784448,0.030642757,-0.077573106,-0.023456695,0.041992255,-0.10174764,-0.009124626,-0.044659313,-0.061462443,-0.056422397,0.021257088,-0.03828529,0.065017186,-0.036062494,-0.022180196,-0.006436326,0.07316922,-0.092853054,-0.059353907,0.027573464,0.042059347,0.010940742,0.041966043,0.0064275595,0.030967912,0.03899657,-0.005103653,-0.04890587,-0.03962027,-0.012390406,-0.018985692,0.023947528,-0.07269635,-0.010258873,0.07714874,-0.021076173,-0.09971742,0.064766146,0.023317939,-0.0048604985,-0.0065097027,0.046976753,-0.031745277,0.011085628,-0.015314169,0.01584461,-0.021745425,-0.00062607374,0.08349304,-0.15154108,-0.060497522,-0.030725157,-0.0066877515,0.07309686,-4.365454e-08,0.02903251,0.054823287,0.06558341,0.029514574,-0.0036205498,-0.02810459,0.056279987,0.10955405,0.03651191,0.07589437,0.031423263,-0.12066889,-0.043727554,0.009212131,-0.052040543,0.034568705,0.040583123,0.04624875,0.014800397,-0.054095104,-0.060141854,0.09560417,-0.051640224,-0.0653335,0.02859837,0.0053632967,0.041830063,0.04341436,-0.050812554,4.5896235e-05,-0.046819266,-0.10142408,0.080136605,0.0044461815,0.012332169,-0.082924925,-0.12866499,-0.030671718,-0.0067151785,0.06725233,0.010130425,0.025548277,-0.00901737,0.009044569,0.007597812,-0.061459783,-0.13061616,-0.0018083457,0.037866943,0.029587608,0.032201115,-0.023280611,0.02328751,0.09502611,0.078741804,0.028992234,-0.004117573,-0.0262438,0.029695546,0.13868949,0.037389476,-0.1276845,-0.035474543,-0.019676905]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 12, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.637133+00	2025-12-31 13:21:54.637133+00
6e3defb0-12cb-4184-9939-baa9dff5258e	doc-1767187313610	doc-1767187313610_chunk_13	default	├── Cloudflare Pro                 $20\n├── Monitoring                     $50-100\n├── Data Transfer                  $50-100\n└── TOTAL                          $600-1,100/month\n\nScale (10,000+ users)\n\nInfrastructure Stack:\n• Compute: Kubernetes (EKS/GKE) with spot instances\n• Database: Aurora PostgreSQL Serverless v2 or CockroachDB\n• Cache: Redis Cluster (self-managed or ElastiCache)\n• Secrets: HashiCorp Vault (self-hosted)\n• Execution: Custom Firecracker-based sandbox\n• CDN/WAF: Cloudflare Enterprise or AWS CloudFront + WAF\n• Monitoring: Self-hosted Prometheus/Grafana + PagerDuty	[0.020176945,-0.07345766,-0.029401682,0.011255428,0.026238032,-0.05021732,0.04510856,-0.04754002,0.040105887,0.105883844,-0.016450083,-0.04114755,-0.017372586,-0.07545815,-0.06833634,-0.07052252,0.08135123,-0.10600093,-0.03197089,-0.09031767,-0.13068116,-0.06383139,-0.0004740273,-0.019970037,-0.042026017,0.06875329,-0.04346459,-0.01682518,-0.027970012,-0.048040457,0.0003657614,-0.015516737,-0.020133983,0.0754741,-0.02428035,0.030442197,0.026094139,-0.054684427,-0.052655578,-0.011427327,0.07283363,-0.102555655,-0.077768475,-0.049411833,-0.018253721,-0.0050314637,0.015702905,0.026590018,0.044853166,0.04179909,0.036052775,-0.09048529,0.031716768,0.09851112,-0.046247415,0.022526843,0.020968292,-0.053844497,0.0498669,-0.008559352,-0.015475783,-0.030776823,-0.0074270437,0.0030209946,-0.040476814,-0.010222926,-0.0049509555,0.018849188,0.007129637,-0.024457019,-0.04378166,0.033078194,-0.032945782,-0.0036578719,-0.018527476,0.043674998,0.02855714,-0.0199267,0.048001293,-8.182688e-05,0.03996671,0.0005099182,0.0046972884,0.04811398,-0.07418893,-0.014839208,0.04345941,0.026285924,-0.003937859,-0.08611629,0.05217667,0.09256935,0.07269405,-0.005024807,-0.058507428,0.027490065,-0.0161004,0.018679187,-0.03439636,0.019903341,0.039039705,-0.0024810736,0.089409985,0.015987359,-0.058657985,-0.04595015,-0.040413573,0.0143302055,0.012390141,0.054230142,-0.021079978,-0.016846254,0.0014468711,-0.04267352,0.034502827,0.03869508,-0.1142338,-0.009921737,-0.032808997,-0.0048552966,0.09127495,-0.028389271,0.036510188,-0.041740876,-0.01595518,0.035908923,-0.07115939,7.815913e-33,0.025509086,0.13042969,0.03578676,-0.11448228,0.024651453,-0.026275093,-0.0024047156,0.015088789,-0.033107348,-0.008678687,-0.0964314,0.090250485,-0.050651696,0.03854654,0.06253497,-0.016320407,0.027116159,0.044461727,0.09773204,-0.013618933,0.06406557,-0.053531457,-0.012106268,0.062026627,0.11403809,-0.008867323,0.032477565,-0.055102136,0.08287822,0.015537319,-0.010758426,-0.0030492812,0.058639213,-0.004223898,-0.06446573,-0.050838582,-0.06882797,-0.0755256,-0.05436818,0.0016499339,-0.02841032,0.021741537,-0.035776183,-0.060853373,-0.020309959,-0.017383797,0.045939773,-0.05732912,0.083267756,0.042432163,-0.057693087,-0.022600789,0.022885224,0.016185353,0.0074722203,0.07226438,0.07086786,-0.05764239,0.039029848,0.08506527,-0.07141831,-0.044176083,-0.0006763381,-0.04496579,-0.041245792,0.0068682805,0.037198056,0.07175801,0.015278155,0.03186149,-0.026253574,0.039815962,0.08194607,0.013593319,0.074062325,-0.016355757,-0.048863597,-0.037872262,-0.07038507,0.007858724,-0.06037967,-0.031385485,0.0030413426,0.080285795,-0.03082808,0.014277895,-0.009284487,0.09622736,-0.093988866,0.053803634,-0.05782529,0.016127888,0.049964752,-0.04485305,-0.045095097,-7.3332524e-33,-0.06492847,-0.023936396,-0.06495751,0.1202924,0.09880059,-0.0171191,0.051843874,0.082453534,-0.015080519,0.038431466,-0.1028558,-0.029697513,0.02470215,-0.010424244,-0.04052441,-0.02889972,0.008762264,-0.1336662,-0.034336574,-0.016153734,-0.06968209,0.040502816,0.032661952,0.009633321,-0.022120725,0.05589576,0.010716944,0.008922371,-0.0072390875,0.014013635,-0.008104642,0.030034587,0.014211142,0.033753853,-0.043811355,-0.04737848,0.098356366,0.07938629,-0.008342234,-0.023615254,0.018547082,-0.0098275235,0.019970242,-0.06328741,-0.02296548,0.054430827,-0.110883825,0.020957094,-0.039882023,-0.072730444,-0.09481605,0.03236146,-0.059076898,0.05788225,0.0010888971,0.009318431,0.034005873,0.08437215,-0.0990039,0.0115845455,0.012806264,-0.035797473,-0.016555864,0.11153771,0.06399118,0.028129285,0.07650088,-0.01174861,-0.057696532,-0.010554882,0.0011005865,0.022107104,-0.02587921,-0.03995298,-0.007800408,0.070568785,-0.023154346,-0.064737864,0.029699564,0.030288655,-0.0071566454,0.019223068,-0.0026710327,-0.06139802,0.06741375,-0.021842085,0.02281988,-0.064884804,-0.022855451,0.034698185,-0.114056334,-0.035466988,-0.07389385,-0.020704087,0.027630754,-5.1487355e-08,-0.019596243,0.06073383,0.05341217,0.024447668,0.018904058,-0.014678823,0.07589908,0.07654641,0.0486025,0.034837384,-0.042791307,-0.11172583,-0.005131156,0.03525297,0.017179107,-0.0012651712,0.017917668,0.02295592,-0.02384471,-0.071774036,-0.035188902,0.08872707,-0.060194917,-0.060388252,0.023370342,0.0006739042,0.1270955,0.030374262,-0.020473495,-0.04336826,-0.056834873,-0.05536361,0.051680513,-0.045810673,0.023196617,-0.045871213,-0.101094134,0.008769347,-0.032413125,0.054564636,0.033939045,0.03199421,-0.054884054,-0.040377315,0.031787936,0.008516516,-0.094075166,0.015303342,0.031179301,0.017761203,0.04340629,-0.03146479,0.05943464,0.078627706,0.075354,0.010261166,0.012252954,-0.01795888,0.062093478,0.1353948,0.08773507,-0.08248634,-0.038968008,0.0015384861]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 13, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.64392+00	2025-12-31 13:21:54.64392+00
17ece314-ddaa-4671-ac07-fd1f4d81d646	doc-1767187313610	doc-1767187313610_chunk_14	default	• Secrets: HashiCorp Vault (self-hosted)\n• Execution: Custom Firecracker-based sandbox\n• CDN/WAF: Cloudflare Enterprise or AWS CloudFront + WAF\n• Monitoring: Self-hosted Prometheus/Grafana + PagerDuty\n\nMonthly Cost Breakdown:\n├── Kubernetes Cluster             $1,500-3,000\n├── Aurora Serverless              $500-1,000\n├── Redis Cluster                  $200-400\n├── Vault Cluster                  $100-200\n├── Lambda/Custom Execution        $500-2,000\n├── CloudFront + WAF               $200-500\n├── Monitoring Stack               $200-400\n├── Data Transfer                  $500-1,500\n└── TOTAL                          $3,500-9,000/month\n\n4. Development Roadmap & Timeline\n\n4.1 Phase 1: Foundation (Months 1-3)\n\nMCP Protocol Server (4 weeks): Implement core JSON-RPC 2.0 server with SSE transport, initialize/tools/list/tools-call handlers\n\nOAuth Gateway MVP (3 weeks): Build OAuth 2.0 flow for top 20 apps (Slack, GitHub, Google, etc.)	[0.027531425,-0.036764402,-0.030009873,-0.0008755135,0.0026341474,-0.06173965,-0.07911161,0.002181906,0.01772614,0.084495954,-0.017652772,-0.05395275,0.013427323,-0.04861179,0.024709877,-0.053856835,0.07154703,-0.07105988,-0.0018227781,-0.10453988,-0.09277022,-0.05207326,0.0071601826,-0.036085516,-0.036550455,0.019147241,-0.030040625,0.009559105,-0.014643776,-0.013023646,-0.007454289,-0.011908094,0.0073820436,0.04200699,-0.0014255327,0.063552015,0.04663197,-0.036991358,-0.07873708,-0.0059754923,0.029351281,-0.09072318,-0.12373969,-0.023244647,-0.006335781,-0.060114987,-0.012410785,0.0041146735,0.03501898,0.042863432,0.04674171,-0.09777028,-0.0024859598,0.07908923,-0.08014404,0.031072155,-0.02524493,-0.052753787,0.063282475,-0.03348459,0.009913982,-0.048347123,0.019901833,0.008268037,0.010405375,-0.018144382,0.01585206,0.011661273,0.08163354,-0.08503887,-0.03491439,-0.02326895,-0.04253339,-0.055014666,-0.04109947,0.07895777,0.08889786,0.00859941,0.03121448,0.0043893065,0.04492042,0.041427277,-0.032939285,0.04793507,-0.04768609,-0.0075490475,0.032393128,0.0035895512,0.03376762,-0.044598434,0.07934117,0.042515196,0.01962916,-0.056242958,0.016088564,0.034699064,-0.039840072,-0.017896479,-0.035871174,0.021522818,0.005819061,-0.034821358,0.061749592,-0.050460637,0.00077098125,-0.019568743,-0.0016957809,0.042414404,0.046427052,0.086443886,-0.023372803,-0.024824433,-0.026093246,-0.02322784,0.033948377,0.08396616,-0.0534252,-0.021227976,0.020247733,0.047422573,0.101944484,-0.03102873,0.08737096,-0.039714754,-0.037471727,0.012330937,-0.08881852,7.524248e-33,0.014534867,0.14519091,-0.0021606765,-0.10884862,0.049929164,-0.06949919,0.056072466,-0.014004703,-0.052906215,-0.052499704,-0.05267894,0.1123365,-0.016384518,0.023270503,0.045407172,-0.066145755,-0.0076327226,0.037539843,0.107904,0.018026877,0.03875316,-0.034683805,-0.004323751,0.014691393,0.13209178,-0.040306307,0.032261003,-0.047038976,0.00817332,0.014386844,0.0031159522,-0.014883748,0.021426031,0.0045444444,-0.053479668,-0.03716342,-0.02551914,-0.1157631,-0.01633905,-0.048513774,-0.07717344,0.0500112,-0.0033670345,-0.080490924,-0.012578049,-0.035261907,0.022941874,-0.06599201,0.05751433,0.03710266,-0.070257194,-0.02661673,0.008504009,0.032838874,0.0196861,-0.027857956,0.07204656,-0.068397194,0.04388042,0.08455961,-0.11442381,-0.07210539,-0.015137964,0.01212051,-0.05221618,-0.0007801031,-0.018693326,0.057307642,0.01981302,0.043144606,-0.0074880505,0.015023175,0.08807414,-0.0079798,0.029109146,-0.053593542,0.016284456,0.026242578,-0.039447095,0.027763212,-0.055217598,0.01703372,-0.015220555,0.13204199,0.012245889,0.044169817,0.02889926,0.104363196,-0.07971361,0.026044482,-0.039261412,-0.0067368927,0.0402609,-0.028227141,-0.04923727,-6.2618084e-33,0.004190525,-0.022537837,-0.037314873,0.08700869,0.113395624,-0.032142412,0.03764714,0.0682486,-0.028406614,0.01972808,-0.07017348,-0.0050975303,0.048864473,0.0016624086,-0.03175472,-0.05014415,0.031258225,-0.08942155,0.051102363,-0.0116482265,-0.061104536,0.03538396,-0.02768753,-0.016918728,0.0035502503,0.017619323,-0.0105113415,0.00026962796,-0.026021317,-0.046614055,-0.034907054,0.010526366,-0.022967434,0.021797081,0.015693834,-0.026345724,0.05995434,0.085260436,-0.030451624,-0.05257598,0.05948102,-0.06744955,-0.03494939,-0.061676547,-0.036746603,0.03883737,-0.07102306,0.026596727,-0.017175263,-0.056436636,-0.04314119,0.004432064,-0.041158848,0.06844864,-0.048441015,0.03748768,0.045970555,0.08084423,-0.07757523,0.0341612,0.06866898,-0.018470483,0.039218068,0.07591015,0.038140476,-0.016058002,-0.005477548,0.029829474,-0.14057386,0.021997508,-0.05950399,0.0042872974,0.052898634,-0.0022776313,-0.020043211,0.048171755,-0.0015830585,-0.09634259,0.076496236,0.01728226,-0.043323014,0.07092918,-0.018674634,-0.016360827,0.05371421,0.01174861,0.038360793,0.010059592,-0.0051568733,0.06340735,-0.10726801,-0.034478843,-0.01287077,0.051341355,0.03142048,-5.364592e-08,0.030168435,0.06763527,0.03827159,0.018029165,-0.015221379,0.0069885766,0.065459214,0.0326007,0.05783826,0.035074003,0.01133411,-0.04967836,-0.043210737,0.004390508,-0.038145106,0.057475287,-0.030545779,0.049222056,-0.016593598,-0.10120011,-0.048050024,0.052330572,-0.023326857,-0.06799483,-0.0017392157,0.057940975,0.10359789,0.044344183,-0.05260221,-0.051804207,-0.07358214,-0.06805602,0.03627946,-0.002242376,-0.03807928,-0.03027158,-0.12734774,-0.000342486,0.0027912713,0.08445588,0.020924173,0.041231077,-0.0072045214,-0.049562577,0.03479626,0.0045909695,-0.14579643,0.026614329,0.02356449,0.02295511,0.026983565,-0.028780749,0.023580825,0.048340272,0.13354886,0.02434631,0.010515818,-0.058341064,0.12171374,0.12966883,0.06793084,-0.10489661,-0.014965972,0.008745185]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 14, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.647618+00	2025-12-31 13:21:54.647618+00
ef6da79a-ecf4-4024-ac5a-bb0081ab7fd1	doc-1767187313610	doc-1767187313610_chunk_15	default	eeks): Implement core JSON-RPC 2.0 server with SSE transport, initialize/tools/list/tools-call handlers\n\nOAuth Gateway MVP (3 weeks): Build OAuth 2.0 flow for top 20 apps (Slack, GitHub, Google, etc.)\n\nTool Registry v1 (3 weeks): Create 100 core tools across communication, productivity, and dev tools categories\n\nExecution Engine (2 weeks): Lambda-based tool execution with basic sandboxing\n\nDeliverables: Working MCP server, 20 OAuth integrations, 100 tools, hosted MVP\n\nCost: $15,000-25,000 (2-3 senior developers)\n\n4.2 Phase 2: Scale & Security (Months 4-6)\n\nMulti-Tenant Architecture (3 weeks): B2B user management, per-customer credential isolation\n\nExpand Integrations (4 weeks): Add 500+ tools, 100+ OAuth providers\n\nSecurity Hardening (2 weeks): Vault integration, audit logging, SOC 2 prep\n\nBilling & Metering (2 weeks): Stripe integration, usage tracking, quota enforcement\n\nAdmin Dashboard (3 weeks): Customer portal for managing connections, viewing usage	[-0.049189024,-0.027959239,-0.0016869648,-0.0076156426,-0.017323662,-0.026715992,-0.06193144,0.07175777,-0.032647777,0.021839898,-0.046502855,-0.023272304,0.04212948,0.0044015623,0.10751735,0.027886167,0.08843045,-0.058968585,0.06186792,-0.088217616,-0.027800964,-0.08030172,-0.027560638,-0.03142503,-0.027548209,-0.013189688,0.028748019,-0.006489878,-0.03237357,-0.0047660186,0.0029338147,-0.060475327,-0.0063564465,0.060759727,-0.014397373,0.019314265,0.10810491,-0.020809783,-0.056569558,-0.079998225,-0.016012613,-0.058145624,-0.107500106,-0.00036552805,0.08382211,-0.068531156,-0.010660381,-0.05980918,-0.014342885,0.016933152,0.044838805,-0.117902674,-0.01964043,0.04890578,-0.039310914,0.022017106,-0.0250157,-0.028342528,0.053754423,-0.00016263369,0.0020043557,-0.031069275,-0.014990853,0.06493932,-0.0027594045,-0.026379611,0.04448678,-0.0034755412,0.022837533,-0.05031056,-0.06783728,-0.065821305,-0.09522433,-0.04610631,-0.025276098,-0.003197784,0.04760126,0.024159547,0.057140324,-0.08721291,-0.0022157724,0.085098766,-0.070800476,0.12642582,-0.09170901,0.022421928,0.024300324,0.04326177,-0.014027412,0.034442686,0.11160071,0.07176716,0.013412367,-0.074920826,0.07672557,-0.0045462735,-0.052572876,-0.012510103,-0.056594092,0.027685968,-0.066162,0.027603794,0.03686899,-0.05660698,-0.0041062906,0.006257677,0.032573353,0.0127655715,0.04776478,0.05800171,-0.031877752,-0.0036157977,-0.031301327,-0.029954765,0.049028855,0.06266899,-0.017045438,0.025563201,0.100656524,0.11199118,0.05892996,0.056906197,-0.0032565128,-0.03478118,0.0056132893,0.08941488,-0.030718086,8.3450614e-33,-0.004071254,0.12209296,-0.048466466,0.0071909367,0.05885961,-0.034558967,0.09204089,-0.005909728,-0.053778023,-0.0341814,-0.0011119623,0.06665939,-0.017042425,0.078077994,0.10790057,-0.11526574,-0.012593429,0.050820094,0.11453468,0.021328222,-0.051513642,-0.06581876,0.013490355,0.085408606,0.13754871,-0.019737016,0.04211993,0.0056917276,0.005364866,0.0034306287,0.023986092,-0.013300503,-0.0050802263,0.070476085,-0.023308618,-0.036532536,0.012031472,-0.09327934,0.034250654,-0.01688908,-0.107458346,0.03698342,-0.029731758,-0.059338577,-0.028679825,-0.04147229,-0.006161953,-0.00451281,0.101318546,0.027465817,-0.025861042,0.013068398,0.0011605575,0.085427836,-0.01175369,-0.049564164,0.05199016,-0.041560847,0.036335386,0.036545496,-0.047048453,-0.03640924,-0.029486764,0.005935601,-0.00607109,-0.011364666,-0.04431413,0.02508481,0.030894423,0.015459136,-0.0009779178,2.3723346e-06,0.07627115,-0.07585253,-0.029969227,-0.04677315,-0.018596152,0.038798895,0.011302983,0.02889784,-0.055056717,0.061153233,0.04526957,0.06661208,0.06464924,0.0108935535,0.06002705,0.04808836,-0.063939124,0.009254988,-0.014621992,0.0035711073,0.06702434,0.02646333,-0.03942428,-6.917779e-33,-0.02182446,-0.012120369,-0.010621549,0.079081014,0.033883464,-0.011409143,-0.020616684,0.009611337,0.016041435,0.0038476062,-0.023338355,-0.033735752,0.05636458,-0.015633041,0.017574364,-0.064402975,-0.05743375,-0.034589708,0.056887046,0.007876152,-0.028387604,0.04277474,0.01090958,-0.013855822,0.015137836,0.020707037,-0.05213956,0.0024411478,0.022252886,-0.03942187,-0.020239852,-0.0012958745,-0.008497851,-0.02815555,-0.0063752327,-0.025321126,0.03773881,0.087243214,0.007649968,-0.019144557,0.06375713,-0.10612665,-0.0626477,-0.070114456,0.009300001,0.044904917,-0.03769369,0.024428992,-0.08315592,-0.044199843,-0.080616295,0.011391533,-0.018598964,0.0012148526,-0.057576288,-0.006776278,0.034874152,0.015828548,0.0054736263,-0.031169495,0.0749306,0.0077545745,0.061419312,0.12086611,-0.011442722,0.00049734226,0.038794775,0.070180535,-0.13912156,-0.012674577,-0.08198924,-0.046283968,-0.0082855355,-0.088782646,-0.03807605,-0.018155687,-0.001654226,-0.108265124,0.019876149,0.025257051,-0.09734742,0.10628103,-0.022572959,0.023307083,-0.042509258,-0.06202343,0.013766439,-0.0037068261,0.036387388,0.047403436,-0.138632,-0.0026647176,-0.025026266,0.08342446,0.023106273,-5.5733054e-08,0.053086817,-0.010587908,-0.0018671002,0.03788658,0.044991244,0.0045954096,-0.050732322,0.049610086,0.08281544,0.09689094,0.02815669,-0.062995,-0.08226577,-0.033806242,-0.029751452,0.06448342,-0.0043881102,0.062169448,-0.018120779,-0.10343214,-0.029286003,0.035880174,0.022821836,-0.08022659,-0.05375344,-0.00074183784,0.00034792506,0.04785287,-0.022639906,-0.027809668,-0.03519751,-0.0057892194,0.044535633,-0.05553424,-0.020151924,-0.047145326,-0.05652795,-0.0031612136,0.070007436,0.078243926,-0.022494322,0.031691287,0.066072196,-0.03569023,0.018650463,-0.009340368,-0.15780619,0.03187573,0.011213631,-0.015758615,-0.016083725,0.020645088,-0.0197777,0.07943517,0.05325691,0.022729646,0.028125672,-0.069644235,0.12022455,0.062470894,0.01241275,-0.0656495,-0.0021994363,-0.026393158]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 15, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.651805+00	2025-12-31 13:21:54.651805+00
098a2f56-0d63-4339-84f8-9e9e424086f3	doc-1767187313610	doc-1767187313610_chunk_16	default	tion, audit logging, SOC 2 prep\n\nBilling & Metering (2 weeks): Stripe integration, usage tracking, quota enforcement\n\nAdmin Dashboard (3 weeks): Customer portal for managing connections, viewing usage\n\nDeliverables: Production-ready platform, 500+ tools, billing system, admin UI\n\nCost: $25,000-40,000 (3-4 developers)\n\n4.3 Phase 3: Enterprise Features (Months 7-12)\n\nCustom Tool Builder (4 weeks): No-code interface for customers to create custom integrations\n\nWorkflow Engine (6 weeks): Chain multiple tools together, conditional logic, scheduling\n\nEnterprise SSO (2 weeks): SAML, OIDC support for enterprise customers\n\nCompliance (4 weeks): SOC 2 Type II certification, HIPAA readiness, GDPR compliance\n\nScale to 2,000+ Integrations (ongoing): Systematic expansion of tool library\n\nDeliverables: Enterprise platform, 2,000+ tools, workflow builder, compliance certifications\n\nCost: $50,000-80,000 (4-5 developers + compliance consultant)\n\n5. Comprehensive Cost Analysis	[-0.085709155,-0.02927289,-0.056866158,-0.025283892,-0.027845025,-0.027790438,-0.03256182,0.02900354,0.021466237,0.006456635,-0.06526255,-0.038632873,-0.0045128134,0.009170449,0.030253885,-0.031592295,0.037566237,-0.06554392,0.030896027,-0.06293561,-0.03887079,-0.027693264,-0.032498877,-0.029607331,-0.03975448,-0.012020402,0.038281627,0.005558702,0.0011817631,-0.0021310856,-0.04602527,0.009698069,0.05299035,0.011454501,0.012545911,-0.036767293,0.115345605,-0.006698345,-0.0717818,-0.07190256,-0.013867719,-0.06905735,-0.13099837,-0.04752732,0.05297947,-0.07059709,-0.03413616,-0.057051852,0.013176802,0.061909694,-0.011864337,-0.11111462,0.052429896,0.011242774,-0.026253277,0.0059025683,0.03885082,-0.03877174,-0.00854174,0.019601442,-0.03977325,-0.025047034,-0.072970286,0.049976863,-0.012073684,0.046645217,-0.0060490286,-0.018972527,0.025627827,-0.03728106,-0.11376447,-0.054027617,-0.02607903,0.027354572,-0.014818215,-0.013028105,0.087708056,0.019420246,0.068009496,-0.11943331,-0.039691623,0.029776122,-0.043018863,0.09100883,-0.022469383,0.02691827,-2.0060103e-05,0.032319035,0.03553142,0.009136287,0.12429133,0.028937405,0.03362137,-0.104205534,0.06411654,-0.015911771,-0.04513427,0.0131131,0.019373018,0.015501225,0.030371854,0.09260785,0.040540695,-0.05629005,-0.042711426,0.025917377,0.022960015,0.0017416396,0.00014431769,0.0736941,0.01751493,-0.067291714,0.005706965,-0.06365785,0.036757197,0.040891025,-0.09003324,0.009757462,0.119064204,0.10659041,-0.00017848078,0.09224613,-0.04688404,-0.024197442,0.04346468,0.037568815,-0.056173477,4.3196306e-33,0.0041149845,0.09930589,-0.047190744,-0.011734408,0.007961721,0.02186473,0.051668674,0.041090142,-0.001457327,0.049321488,-0.041198336,0.082713306,-0.049605902,0.054245487,0.08601524,-0.06729618,-0.0004324058,0.0784052,0.02942459,0.07027932,-0.007947461,-0.124559194,0.012977994,0.051583182,0.10046447,0.043723498,0.011646154,0.010289872,0.09555871,0.017933812,-0.020078178,-0.037425477,0.11880962,0.013032163,0.045509625,-0.012538405,0.008101206,-0.052437533,0.027143558,0.008974262,-0.05361884,0.041882336,0.03759607,-0.05400247,-0.020628367,-0.04982614,0.064551294,0.0016198534,0.10203785,0.0041666585,-0.07286956,0.00532585,-0.012896589,0.07963892,-0.029701484,-0.0044348813,0.0680888,-0.06328168,0.05162107,0.07960503,-0.09937616,-0.00051831914,-0.027503787,0.039928656,0.00582287,0.027823837,-0.018193843,0.02140097,-0.009905088,0.010421932,-0.023539128,-0.016706863,0.016638096,-0.009308728,0.01813047,-0.008495682,-0.02136744,-0.0053975624,0.011614628,0.022099854,-0.17272083,0.03812033,0.017248292,0.039600324,0.06443461,0.02062624,0.09288616,0.03782182,-0.14631473,-0.030242534,-0.04148081,0.04351504,-0.01372227,0.051693015,0.02797749,-6.0103765e-33,-0.028160201,0.05475091,0.028855173,0.012373492,0.006399571,-0.0012256716,-0.0025008682,0.04521063,0.09065376,0.026888149,-0.010018722,-0.009120711,0.04646812,0.005209351,-0.011815323,-0.017865935,-0.07658903,-0.022215772,0.02495032,0.01760322,-0.0067338035,0.08945264,0.060207088,0.0034810924,0.0058078235,0.027137483,-0.037875615,-0.047843322,0.051505357,0.012081239,-0.061827935,-0.059583757,-0.047375195,-0.008213028,-0.022628361,-0.07207429,0.038075782,0.019757086,0.031210618,-0.015604713,0.04449575,-0.027550885,-0.014882807,-0.044022337,-0.0069996463,-0.009609188,-0.028033087,-0.015928965,-0.050381366,-0.07915897,-0.08659489,0.0011242813,0.030554736,0.047763724,-0.06937002,-0.035468932,0.05530094,0.035494912,-0.12334254,-0.02522325,0.046069607,0.07412332,0.026614971,0.08142776,0.066082664,0.0015232147,0.081332326,0.035009213,-0.0660287,-0.06594198,-0.033405766,-0.038121786,-0.038023856,-0.074077815,-0.035678733,-0.023281513,-0.027675023,-0.07302583,0.05134568,-0.0073035127,-0.067010246,0.03489427,-0.019900974,-0.0019839106,-0.029385881,-0.06747543,0.0066142273,-0.06314517,0.03323457,0.099157736,-0.1375691,0.008293793,-0.058862623,0.06877356,-0.03176087,-5.0253092e-08,0.027252335,0.009253243,-0.005075559,0.0029995223,0.045886353,-0.08180655,-0.060814608,0.08890232,-0.040253147,0.08597808,0.045877017,-0.051506724,-0.0492481,-0.033925507,-0.030181665,0.006103617,-0.01348892,0.05035917,-0.050260562,-0.13000125,0.0073390855,0.024109561,-0.026249684,-0.06800455,-0.031279802,-0.026193157,-0.056807734,0.031480566,0.008040071,-0.027256122,-0.002212905,-0.023391414,0.10478883,-0.03728723,0.028056353,-0.10486001,-0.043271102,0.011944687,0.062198658,0.069379866,-0.023445336,0.010872185,0.006601874,-0.010380727,0.011669056,-0.028001232,-0.17365234,-0.008074473,0.02655661,-0.01207056,0.0322009,0.055781305,0.033148747,0.050371103,0.02424541,0.008845407,0.009285793,-0.005687,0.04536919,0.11161938,0.04044597,-0.07753911,0.02226044,-0.016652154]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 16, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.655747+00	2025-12-31 13:21:54.655747+00
a7f79b08-168b-4416-866b-a8f670b0d592	doc-1767187313610	doc-1767187313610_chunk_17	default	ool library\n\nDeliverables: Enterprise platform, 2,000+ tools, workflow builder, compliance certifications\n\nCost: $50,000-80,000 (4-5 developers + compliance consultant)\n\n5. Comprehensive Cost Analysis\n\n5.1 Initial Development Costs\n\n5.2 Monthly Operational Costs\n\n5.3 Revenue Model & Projections\n\nPricing Strategy (Competitive with Pipedream)\n\nRevenue Projections\n\n6. Technology Stack Recommendations\n\n6.1 Backend Stack\n\n6.2 Frontend Stack\n\n6.3 DevOps & Infrastructure\n\n7. Security Architecture\n\n7.1 Security Layers	[0.037564278,-0.052857514,-0.021163443,0.017547946,-0.0041424287,-0.099016234,-0.047301013,0.047968943,0.07570073,-0.03560868,-0.07545416,-0.040067557,-0.0030624776,-0.040782772,0.00933984,0.018154496,0.02118264,-0.0072248606,0.02725824,-0.13709071,0.00782347,0.0318509,0.01875353,-0.024370942,-0.041381538,-0.031848922,0.02485529,-0.023180129,0.023497019,-0.08196388,-0.042628057,-0.0044358205,0.051696643,-0.013524013,0.06440118,0.029200826,0.102685384,-0.043072052,-0.06322798,-0.027076038,-0.06777259,-0.040921688,-0.11179608,0.010215565,-0.076265514,-0.09954673,0.0050730715,-0.062064413,-0.0019643728,0.04626069,-0.016953187,-0.116072714,0.0024990216,-0.058952577,-0.040047582,-0.05673114,-0.026754979,-0.018907007,0.01716585,0.010256106,-0.020855622,0.025948288,-0.08689874,0.07064176,0.017784175,0.09055139,0.0118463375,-0.04227748,-0.00075913355,-0.019867849,-0.0836786,-0.062369123,0.046798196,-0.004627011,0.021476524,0.017522378,0.057536606,0.0004730567,0.114045516,-0.0075712916,0.046195574,0.022776294,-0.041217104,0.044071745,-0.062741056,-0.0065883915,0.039794784,0.032997824,0.070765726,0.03465795,0.06553051,-0.08835618,0.045868047,-0.0151014095,0.033287086,-0.008715564,-0.0034016331,0.0007941866,0.005192625,-0.0050792913,-0.01672105,0.05304163,0.052620288,-0.0036291499,-0.09075554,0.032471143,0.016987158,-0.052398067,-0.0069087916,0.030453289,0.018084493,-0.098471135,-0.02319383,-0.07749708,0.0611865,0.0031069443,-0.03722097,-0.010061219,0.065121025,0.027515234,-0.029683722,0.011046586,0.028952751,-0.012145988,-0.019993074,-0.054087177,-0.03985675,4.305008e-33,0.05758382,0.11329783,-0.05246376,-0.054374076,0.029659372,-0.07090194,0.12747897,0.08486371,-0.09170522,0.013023317,0.04845534,0.10274624,-0.061065756,0.031004442,0.11826159,-0.06962123,0.018537922,0.060335424,-0.007044187,0.1106934,-0.047722675,-0.08257011,0.038131062,0.06434083,0.046973005,0.039943278,-0.0128316125,0.031541508,0.09107431,0.0146634,-0.013895503,-0.038853265,0.05868814,0.038945515,0.020755023,0.021862328,-0.065246746,-0.048586972,0.092587024,-0.036199443,-0.08007146,0.038821787,-0.014943621,0.0203132,0.0074567012,-0.034211583,0.019542614,-0.027428744,0.11175123,-0.058899626,-0.0256165,0.0127040725,-0.057670288,0.06572364,-0.0020263311,-0.091218635,-0.00808457,0.04176776,0.03194817,0.10823087,-0.13185588,0.007747744,0.023066925,-0.010983855,0.04595556,0.010410322,-0.055077974,0.0062709185,0.036818784,-0.0071738767,-0.023976404,0.004953961,0.024841001,0.0017847221,-0.014351878,0.059374046,-0.02960624,-0.019980378,0.03376563,0.032195013,-0.08861654,0.06099604,0.05861584,0.022360122,0.02231267,0.03061945,0.039834723,0.09299461,-0.14891271,0.079548724,0.02708173,0.0120562855,0.016903667,0.06642013,0.04098398,-4.9427047e-33,0.013170099,0.011747971,0.0029642065,0.047310695,0.01860533,0.030888895,-0.04767841,0.062128007,0.07612528,0.054675855,-0.115283765,0.014510078,0.074697256,0.044416066,-0.032719873,-0.086642,-0.047761,-0.007424846,0.04147294,0.007706026,-0.07148866,0.067357734,0.047406342,0.0058645983,0.04273159,0.069269195,-0.06578803,-0.12653843,0.022335095,0.03916272,-0.007913319,0.055990398,-0.0011003796,0.01173405,-0.035418518,-0.02407546,0.012664427,0.02452879,0.07599481,-0.02573085,-0.0040361253,-0.0027748132,-0.0011038479,-0.14205389,0.032510657,-0.024159748,-0.030801514,-0.032713555,0.010849327,-0.12576255,-0.002671184,0.075951375,-0.055864923,-0.057935834,-0.034544192,0.043726422,-0.008750063,0.019231884,-0.006688357,-0.029268062,-0.015376055,0.074418925,0.056957334,0.054754663,0.034034383,0.06639838,0.04651683,-0.0040728226,-0.10897692,-0.0660315,-0.02823149,0.013613204,-0.015895901,-0.021397289,0.0128008975,0.009722824,-0.015672341,-0.05724275,0.042938326,0.06481321,-0.065034114,0.04249343,-0.010361826,0.029005112,-0.007967837,-0.07216257,0.073982686,-0.085460424,0.007782484,0.10050391,-0.08265794,-0.0075299614,0.00025358459,-0.0050866283,0.05889681,-4.3153676e-08,0.02341706,0.0055682864,-0.054244027,0.010063502,-0.0046419837,0.0065204175,0.021609923,0.08702373,-0.01004944,0.0530731,0.023247145,-0.07685234,-0.0385882,0.055750664,-0.057116892,0.03663901,-0.035750635,0.043184932,-0.04476103,-0.08905366,0.03504518,0.0018672846,0.027068108,0.0037925062,-0.020253645,-0.012975448,-0.015841244,0.006109229,0.0011804487,-0.0050998647,-0.003801008,-0.035432372,0.048046026,-0.036448807,0.05330878,-0.059341952,-0.03633402,0.024351219,-0.011156569,0.08165306,-0.06625907,-0.002082435,0.02050612,0.012535579,0.013681162,0.010016627,-0.1665336,0.014463869,-0.026561864,-0.011530866,0.042107925,0.02604846,-0.031911712,0.020066196,-0.021738015,-0.04522633,0.0034650052,-0.030110797,0.018613562,0.043580472,-0.022427376,-0.07159229,0.0859979,-0.017241202]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 17, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.660371+00	2025-12-31 13:21:54.660371+00
3a9c2122-0b75-4272-8fb2-8815d69bc53d	doc-1767187313610	doc-1767187313610_chunk_18	default	Competitive with Pipedream)\n\nRevenue Projections\n\n6. Technology Stack Recommendations\n\n6.1 Backend Stack\n\n6.2 Frontend Stack\n\n6.3 DevOps & Infrastructure\n\n7. Security Architecture\n\n7.1 Security Layers\n\n┌─────────────────────────────────────────────────────────────────────────┐\n│                        SECURITY ARCHITECTURE                             │\n├─────────────────────────────────────────────────────────────────────────┤\n│                                                                         │\n│  Layer 1: Edge Security                                                │\n│  ┌─────────────────────────────────────────────────────────────────┐   │\n│  │  Cloudflare WAF + DDoS Protection                               │   │\n│  │  • Rate limiting (10,000 req/min per IP)                        │   │\n│  │  • Bot detection & mitigation                                   │   │\n│  │  • SSL/TLS termination (TLS 1.3)                               │   │\n│  │  • Geo-blocking capabilities                                    │   │\n│  └─────────────────────────────────────────────────────────────────┘   │\n│                                                                         │\n│  Layer 2: API Gateway Security                                         │\n│  ┌─────────────────────────────────────────────────────────────────┐   │\n│  │  Kong / AWS API Gateway                                         │   │\n│  │  • JWT validation                                               │   │\n│  │  • API key authentication                                       │   │\n│  │  • Request/response transformation                              │   │\n│  │  • Per-user rate limiting                                       │   │\n│  └─────────────────────────────────────────────────────────────────┘   │\n│                                                                         │\n│  Layer 3: Application Security                                         │\n│  ┌─────────────────────────────────────────────────────────────────┐   │\n│  │  Application Layer                                              │   │\n│  │  • Input validation (JSON Schema)                               │   │\n│  │  • Output encoding                                              │   │\n│  │  • CORS configuration                                           │   │\n│  │  • CSRF protection                                              │   │\n│  │  • Security headers (HSTS, CSP, X-Frame-Options)               │   │\n│  └─────────────────────────────────────────────────────────────────┘   │\n│                                                                         │\n│  Layer 4: Credential Security                                          │\n│  ┌─────────────────────────────────────────────────────────────────┐   │\n│  │  HashiCorp Vault                                                │   │\n│  │  • AES-256-GCM encryption at rest                              │   │\n│  │  • Per-user encryption keys (key derivation)                   │   │\n│  │  • Automatic key rotation (90 days)                            │   │\n│  │  • Audit logging for all access                                │   │\n│  │  • Short-lived dynamic credentials                             │   │\n│  └─────────────────────────────────────────────────────────────────┘   │\n│                                                                         │\n│  Layer 5: Execution Security                                           │\n│  ┌─────────────────────────────────────────────────────────────────┐   │\n│  │  Sandbox Isolation                                              │   │\n│  │  • VM-level isolation (Firecracker/gVisor)                     │   │\n│  │  • Network egress restricted to API proxy                      │   │\n│  │  • Resource limits (CPU, memory, duration)                     │   │\n│  │  • No persistent storage access                                │   │\n│  │  • Read-only filesystem                                        │   │\n│  └─────────────────────────────────────────────────────────────────┘   │\n│                                                                         │\n│  Layer 6: Data Security                                                │\n│  ┌─────────────────────────────────────────────────────────────────┐   │\n│  │  Database & Storage                                             │   │\n│  │  • Encryption at rest (AES-256)                                │   │\n│  │  • Encryption in transit (TLS 1.3)                             │   │\n│  │  • Row-level security (tenant isolation)                       │   │\n│  │  • Automated backups (encrypted)                               │   │\n│  │  • Point-in-time recovery                                      │   │\n│  └─────────────────────────────────────────────────────────────────┘   │\n│                                                                         │\n└─────────────────────────────────────────────────────────────────────────┘	[-0.04738825,-0.063686386,-0.043123703,-0.08456539,-0.0044435314,-0.0012979854,-0.036935147,0.03530706,-0.021364253,0.022875527,-0.0342254,-0.068324886,0.035657313,-0.020116558,0.009363525,-0.040177546,0.021986907,-0.027656792,-0.007816538,-0.14116813,-0.018826377,-0.011268524,-0.0096660955,-0.03991643,-0.033272553,0.012564498,-0.012567265,0.066790044,-0.054612994,-0.07353476,-0.03484776,0.000562421,-0.00683722,0.06377631,-0.022072474,0.027542455,0.03478838,-0.10398762,0.015672054,0.019577904,0.02089506,-0.09280884,-0.09657035,-0.06326083,0.011579958,-0.057733625,-0.0070933416,-0.065473065,-0.010262742,0.028541785,-0.01882369,-0.041198142,0.017782008,0.0591427,-0.075016364,-0.033240724,-0.03009857,-0.047961865,-0.02556958,-0.0483248,-0.039112773,-0.08052966,-0.010393125,0.06324977,0.0725216,-0.04602291,-0.034743987,0.089552656,-0.012906726,-0.010929292,-0.037180796,0.0011025957,-0.11358543,-0.012082313,-0.010975494,0.049798675,-0.0030220351,-0.012362342,0.0040505338,-0.06805339,0.018318718,0.020128516,-0.058785792,0.047061216,-0.094283596,0.032460757,0.045477744,-0.022659743,0.021114003,-0.03720039,0.018351559,0.027290689,0.11631816,0.0656614,0.04426317,0.079388335,-0.05192727,-0.046813466,0.014525851,0.03628419,0.0038001398,-0.00016975396,-0.0199894,-0.06012783,0.039153438,-0.025286227,0.0037803631,0.11351612,0.034128297,-0.005177053,-0.061991453,0.012998951,-0.028076055,-0.060596034,0.010976911,0.009885361,-0.038563892,-0.04068613,0.013816051,0.06995085,0.0343315,0.02933301,0.018007234,-0.010900161,0.025248954,0.076598,-0.073395014,1.1591326e-33,0.0053297533,-0.018517448,-0.013540787,-0.06374817,0.062264137,0.0014447067,0.06038844,-0.02062147,-0.082141325,-0.026851576,-0.10916487,0.05377133,-0.029655365,0.008357724,0.13193676,-0.09747003,-0.0003363962,0.068672106,0.041142,-0.02191226,0.028920075,-0.026875872,0.028074697,0.024284398,0.0983892,-0.008500025,0.0004345356,0.0077569834,-0.010911477,0.047973324,0.059893496,-0.031233475,-0.0065546506,-0.020557918,-0.0009879316,0.001094967,-0.030375967,-0.037744492,-7.868634e-05,-0.0150954155,-0.097788975,0.016829679,-0.05093284,0.03144801,-0.01014238,-0.07280943,-0.04166632,-0.054019533,-0.02474197,0.0028129963,-0.026911344,0.0020798119,0.090372495,-0.006805224,0.077428,-0.08020526,-0.01564451,-0.009499529,0.009261176,0.12224266,-0.09917128,0.016404405,-0.052937705,-0.032522384,-0.03351605,-0.010361497,0.004922657,0.019908713,0.027763592,0.02236566,0.0066281063,0.033369582,0.03167481,0.03210904,-0.0026211939,-0.037114978,0.026646242,-0.025982937,0.011361748,-0.0563526,-0.058488995,0.019054567,-0.010824611,0.010761412,-0.009025789,-0.009760744,0.07505755,0.011071081,-0.0675943,0.0721547,-0.059224956,-0.022027513,-0.0045271856,0.032634545,-0.020171294,-3.487432e-33,-0.00029415818,0.034949258,-0.042440437,0.052157648,0.013501782,-0.022230288,0.08348966,-0.027899837,0.019217882,0.02193193,-0.06786412,0.08002114,0.092191115,-0.027805815,-0.010454459,-0.064071976,0.0041943383,-0.10913598,0.04894868,-0.027667128,-0.010630344,0.081240244,-0.074106336,0.04660859,-0.07302564,0.058169805,-0.12373002,-0.04595836,-0.039146684,-0.016871922,0.017306956,-0.0043866364,-0.048762407,-0.00041306182,-0.018775724,-0.03771557,0.06138573,0.107074015,0.06719907,0.013922856,0.010060711,-0.07286174,-0.0023229748,-0.05759042,0.0055531263,0.07002867,0.03658756,-0.047123823,-0.033736926,-0.022195656,-0.079772435,0.07034808,-0.03494224,0.049785882,0.01603493,0.029178217,-0.029456994,0.061401952,-0.095283754,0.009020625,0.086104594,0.023986254,0.010969261,0.08169985,0.07119191,-0.0443151,-0.024483796,0.027420815,-0.015276922,-0.028239978,-0.036540516,-0.009889769,-0.065028876,-0.054194715,-0.008567677,-0.0486233,-0.008848152,-0.00048089828,0.019883363,0.103777714,-0.12245393,0.11582016,-0.0405234,0.039790336,0.08337389,0.027215715,0.0839916,-0.030751474,0.042777732,-0.0071568144,-0.081798956,-0.089563414,-0.09588128,-0.0061920863,-0.009952501,-5.876095e-08,-0.008786251,0.034819826,0.06529326,0.08196213,0.06893371,0.024887605,-0.032548178,0.09058916,0.023443982,0.041712835,0.09125335,-0.0074365344,-0.050222322,0.015338359,0.03898124,0.027796712,-0.06092413,0.08094506,-0.07001812,-0.11371398,-0.008572023,0.11683804,-0.038053475,-0.012850205,0.011758929,0.013048483,0.05206373,-0.05346408,-0.015085376,0.067042805,-0.006669917,-0.07835861,-0.034335814,-0.08074422,0.06448026,0.051475324,-0.12242165,0.04618526,-0.03286294,0.055539336,-0.01787434,0.010332388,0.05196063,0.046578873,0.053739984,-0.002637949,-0.09432533,0.03815102,0.016595744,-0.08226939,0.019081255,-0.033670902,-0.016835613,0.099834576,0.12402783,0.00028524944,0.047238864,-0.07700164,0.017308392,0.04529489,0.10175286,-0.012452048,-0.017029619,0.033953946]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 18, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.664653+00	2025-12-31 13:21:54.664653+00
e49a143a-11cd-4915-a6b8-2b5847543c14	doc-1767187313610	doc-1767187313610_chunk_19	default	───────────────────────────────────────────┘   │\n│                                                                         │\n└─────────────────────────────────────────────────────────────────────────┘\n\n7.2 Compliance Roadmap\n\n8. Go-to-Market Strategy\n\n8.1 Target Markets\n\nAI Agent Developers (Primary): Companies building AI agents that need tool access - fastest growing segment\n\nAutomation Platforms: Zapier/Make alternatives looking for developer-friendly options\n\nEnterprise IT Teams: Internal integration platforms with security requirements\n\nSaaS Companies: Product teams needing to offer integrations to their customers\n\n8.2 Differentiation from Pipedream\n\n8.3 Distribution Channels\n\nDeveloper Communities: Discord servers, Reddit, Hacker News, Dev.to, Twitter/X\n\nAI Tool Directories: Product Hunt, There's An AI For That, Futurepedia\n\nContent Marketing: Technical blog posts, YouTube tutorials, documentation\n\nPartnership: AI agent frameworks (LangChain, AutoGen, CrewAI)	[-0.07572116,-0.09916731,0.0016729666,-0.010836728,0.0658409,-0.024525018,0.040849674,0.07796236,-0.04035002,-0.018619517,-0.023446286,-0.053478073,0.03997522,0.035513934,0.072719224,0.016992558,0.023952676,-0.0437174,-0.025187917,-0.11865591,-0.04812992,0.028616136,0.013250469,-0.009416644,-0.016239723,0.03637175,0.030106405,-0.09527295,-0.041304212,-0.042180344,-0.01432583,0.03188035,0.06510733,0.050227035,0.043615825,0.04047475,0.010084636,-0.040287808,0.10079457,0.016220696,-0.032167643,-0.056513738,-0.07403315,-0.08238717,0.05407634,-0.023960829,-0.013590272,-0.03477315,-0.00756118,0.08523207,-0.12294015,-0.09488255,0.0036653045,0.02000123,-0.035459917,0.01203552,-0.036608912,-0.0048628342,0.016253017,-0.02576203,0.040104143,-0.05506336,0.02434851,0.06973929,-0.014245047,-0.03459634,-0.034394562,0.09428135,-0.020335127,-0.03219005,-0.0066575003,-0.0047394074,-0.04606548,0.024568511,0.016802369,-0.0041399514,0.073481396,-0.03527491,0.068757266,-0.093409084,-0.046261422,0.004484342,-0.021799957,0.114516065,-0.11221632,0.03613105,0.0004878254,0.010309952,0.03778147,0.039167516,-0.015321995,-0.027129889,0.077963725,-0.001187629,0.052898116,0.0513049,-0.04461723,-0.11052893,-0.052760065,0.030955097,-0.029906452,-0.01032841,-0.019295534,-0.03626292,-0.08240089,0.027617035,0.051966283,-0.0015511358,0.08763324,0.04324487,-0.042895332,-0.0138640115,-0.008970118,-0.09505275,0.07799885,0.0002737713,-0.07751118,0.09267277,0.06009074,0.06677354,-0.033963915,0.033811715,-0.024771506,0.024586631,0.078428075,0.05856128,-0.07567414,4.9041422e-33,-0.022765027,0.05251899,-0.045038577,0.0010149407,0.053848483,-0.05044247,0.041805536,0.065859064,-0.11166982,-0.00022017966,-0.047009196,0.09530715,-0.08667166,0.059882313,0.057894997,-0.07155224,-0.0009794151,0.028038183,0.013262796,-0.034348045,0.028696943,-0.013695215,0.051900953,0.06295034,0.08833923,-0.028033955,0.042822454,-0.038555723,0.08637831,0.027542526,-0.07363732,0.058690354,-0.0052326676,0.029778577,-0.05203399,0.020433845,-0.07811954,-0.1084539,-0.01868187,0.11178356,-0.050903678,0.044685394,-0.0040181745,-0.06843624,-0.0001573071,-0.03032742,-0.0508725,-0.05697364,0.11329171,-0.03906084,-0.06691531,0.04387209,0.078325815,0.013292018,0.016504047,-0.082396485,-0.020092003,-0.030045813,0.004405695,-0.0051162364,-0.0057513705,0.0136577245,0.030699857,-0.015016003,-0.043664403,0.030360196,0.07072329,0.0012461289,0.06268794,0.025838347,-0.018969877,0.02691916,-0.00354685,0.07043505,-0.0640246,-0.020358544,-0.109508306,-0.036448315,0.05615449,0.0014294841,-0.09722593,0.013293875,-0.016034555,0.019768072,0.07992811,-0.044298045,0.026902266,0.00056313927,-0.028481595,0.013797073,-0.066547595,0.009669807,-0.033922873,0.10523916,-0.024942167,-5.8012946e-33,-0.038267985,-0.0352272,-0.08114449,0.06736894,0.022716973,-0.01713327,-0.0007839023,-0.032665264,0.076079994,0.036559124,-0.06478476,0.029720034,0.06803212,-0.007992156,-0.0101581905,-0.049749073,0.03137373,-0.07429392,0.045182027,-0.029228238,0.059784263,0.010297832,-0.11972024,0.00022732337,0.037780616,-0.020770513,-0.035527095,0.031377252,0.016238332,0.0187829,0.017748099,-0.010713283,-0.035170462,0.0071175974,-0.004251449,0.048099607,-0.013364239,-0.0320361,-0.023044929,-0.021099688,0.104246855,-0.089420944,0.008305142,-0.0060485103,-0.053245384,0.022430891,-0.028767807,0.05534397,-0.022064583,-0.05772276,0.0011130892,0.019752445,-0.019249134,-0.09288288,-0.066214696,0.048951015,0.028709603,0.054779842,-0.07373372,0.04843145,0.017557848,0.045516334,0.06787006,0.02672415,-0.06719521,0.034019575,0.017505936,0.0647325,-0.10992677,-0.12858504,0.08523714,-0.02637834,-0.05095085,0.02898005,-0.068669,0.008703938,-0.048401855,-0.041408297,0.036652956,-0.027676748,-0.02956258,0.035545006,0.011803388,0.08440236,0.00770704,0.06858627,0.027512504,0.019351838,0.028108463,0.0015326635,-0.024995808,-0.027109424,-0.010097133,0.08431783,-0.076991,-5.0295412e-08,-0.046577517,-0.061341792,0.057982817,0.046968788,0.05315324,-0.006015947,-0.021655282,0.037953306,0.013673451,0.01769728,0.01121245,-0.07976003,-0.043963056,0.06562984,0.09403615,0.0029448464,-0.035062302,0.07147481,-0.016026974,-0.092761576,0.047899164,0.016963465,0.016701872,-0.061896298,0.008452422,-0.04290803,-0.061454512,0.0041969027,-0.018764166,0.008157844,-0.025563382,0.003935087,0.039007988,-0.039239492,0.06525448,0.015019667,0.005464703,-0.007832821,-0.033122938,0.008666836,-0.017772414,0.025428573,0.069393635,-0.052707717,-0.031309977,-0.0051339315,-0.067794815,-0.08693179,0.06920767,-0.083186865,-0.032813355,-0.024020048,0.02342992,0.07632151,0.11620657,-0.00022722904,0.008834736,-0.10075372,0.06460546,0.090487644,0.052112088,-0.007820686,0.013741826,0.0034507986]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 19, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.668668+00	2025-12-31 13:21:54.668668+00
0fd8ee1d-70e8-4e6a-84d6-59c126861caf	doc-1767187313610	doc-1767187313610_chunk_20	default	Directories: Product Hunt, There's An AI For That, Futurepedia\n\nContent Marketing: Technical blog posts, YouTube tutorials, documentation\n\nPartnership: AI agent frameworks (LangChain, AutoGen, CrewAI)\n\nDirect Sales: Enterprise outreach for large deals\n\n9. Summary & Recommendations\n\n9.1 Quick Start Recommendation\n\nFor Jai Infoway, I recommend a phased approach:\n\nRECOMMENDED PATH:\n\nPhase 1 (Months 1-3): MVP\n├── Budget: $15,000-20,000\n├── Team: 2 senior developers (can leverage India team)\n├── Infrastructure: DigitalOcean App Platform (~$100/month)\n├── Focus: 20 key integrations, MCP protocol, basic auth\n└── Goal: Working product for internal AI agent projects\n\nPhase 2 (Months 4-6): Commercial Launch\n├── Budget: $20,000-30,000\n├── Infrastructure: Upgrade to AWS/GCP (~$500/month)\n├── Focus: 200+ integrations, billing, admin dashboard\n└── Goal: First paying customers, $5,000 MRR	[-0.0059908303,-0.083639205,-0.03030429,-0.052252002,0.019566618,-0.04648764,-0.004962969,0.060348127,-0.05448769,0.014043982,-0.009241956,-0.05291479,0.04178604,0.012003438,0.1077687,-0.021011682,0.036243454,-0.09205455,0.029190773,-0.16097593,-0.03342669,-0.014948161,0.008820214,-0.08689957,-0.08017527,0.0034071596,0.053891536,-0.02889979,-0.047522567,-0.07049688,-0.014492616,0.057940222,0.012336566,0.006514026,-0.01639733,0.07500881,0.023272008,0.035768114,-0.009238387,-0.044509225,-0.02281016,-0.043976966,-0.021799756,-0.08534817,0.07982568,-0.03584827,-0.030380826,-0.011696575,0.027513154,0.068159156,-0.08639185,-0.05260043,0.018482333,-0.018808754,-0.055405423,0.005695325,-0.013037816,0.0076995986,-0.041120958,-0.043724835,0.012370187,-0.068984196,0.0035628462,-0.0032988633,-0.012923825,-0.028132856,0.011793405,0.014730978,0.019322407,-0.042875584,-0.016746974,-0.034426063,-0.061327502,-0.0477336,-0.03698318,0.03374197,0.07699321,0.010865211,0.11655676,-0.05225937,-0.01873973,0.048969638,-0.06550849,0.11684581,-0.17224729,-0.023645617,0.024578512,0.014203503,0.008569654,0.062201984,0.12944916,-0.025067495,0.0148010515,0.028495984,0.012262935,0.05230973,-0.06254414,-0.020127898,0.0018231823,0.007337424,-0.037253473,-0.040902227,0.03147627,-0.058129366,-0.10284669,0.03237639,0.021981992,0.030493852,0.1186467,0.03150118,-0.08016561,0.0059921006,-0.08815256,-0.03150078,0.0018053382,0.033918217,-0.032084998,0.051121347,0.050382562,0.044067338,0.0034107326,0.06101764,0.021439912,-0.039037243,-0.021021405,0.022847313,-0.09233773,5.4267942e-33,-0.034481473,0.08228273,0.014505795,-0.023269432,0.051357254,-0.056076974,0.023853693,0.030745337,-0.113104105,4.906343e-05,-0.020763168,0.09328304,-0.08642537,-0.002935688,0.052394684,-0.1086125,-0.031044636,0.015526248,0.008793838,-0.027409537,0.063021965,-0.04156084,0.035074256,0.033689443,0.15929435,0.02983668,0.08235011,0.011297428,0.062041324,0.027829593,-0.035619456,-0.04266272,-0.007325473,0.0026369726,-0.038063407,-0.04301058,-0.09909794,-0.05023664,-0.04230513,0.018204184,-0.09171576,0.058832828,-0.019231066,-0.05621474,-0.043552365,0.013785903,0.0094559165,0.028225947,0.099325255,0.069293864,-0.07966429,-0.06996773,0.039317638,0.031607796,0.028485013,-0.0150266485,0.012667596,-0.058681488,-0.008083296,-0.047993544,-0.029668897,-0.05032106,-0.0001558762,0.020066183,-0.058500897,0.07449463,0.059838776,-0.018569374,0.07018692,-0.03362812,-0.0059073414,0.034612298,0.08672555,0.058604673,-0.035521783,0.031906128,-0.0016405099,0.011795629,0.0353011,0.05695315,-0.08549882,0.016663473,0.003448913,0.07158137,0.095988736,0.06256974,0.024736933,0.0767992,-0.028534077,0.037086375,-0.010858355,0.071425594,-0.031448834,0.06710559,-0.017527977,-6.766444e-33,0.05509752,-0.018604955,0.012701754,0.023745285,0.10862389,-0.010458159,-0.024436658,0.038469974,0.093169615,0.03750797,-0.12443132,0.019203,0.06171195,-0.016744085,-0.04761307,-0.055173673,0.022422832,0.0012719943,0.051780943,0.00047893391,0.0001361804,0.049718417,-0.08788698,-0.023385843,0.064606935,-0.007207296,-0.041505348,0.060233656,-0.056773096,0.010228225,0.0042751087,-0.053585023,-0.04949848,0.01759058,0.00045195196,-0.027011594,0.047033034,0.032952685,0.0048972,0.061805785,0.067503326,-0.011150937,-0.015215806,-0.027316155,-0.059650697,-0.037428148,-0.0397017,0.055498373,-0.06345054,-0.09353001,-0.032661658,0.010232608,-0.0071077053,-0.061884984,-0.06738879,0.057884403,0.07159946,0.07088085,-0.051773053,0.029027596,0.0052198237,0.00050285785,0.02352627,0.048127916,-0.044237703,-0.018983286,0.06398242,0.016169084,-0.08296982,-0.079575606,-0.04262344,-0.040612806,-0.056247134,0.016456474,-0.014586499,0.019034037,-0.036834147,-0.047709722,0.10836249,-0.034370087,0.0056887954,0.047206167,0.00074310834,0.011559466,0.05432897,0.06339484,0.0013030319,0.019431056,0.085953765,0.074990444,-0.12017236,-0.020521635,0.011359375,0.07261135,-0.053315915,-5.779618e-08,0.0066996017,-0.0057844645,0.012975867,0.057717808,-0.03126326,-0.021096695,-0.04948074,0.07811704,0.069654,0.008790148,0.028798694,-0.0321569,-0.09382657,0.07451277,-0.05899837,0.005691905,0.002421207,0.10950615,-0.022996336,-0.03496575,0.012622522,-0.0076750596,-0.012691525,-0.03632031,0.02526146,-0.043185983,-0.04634669,0.027946314,-0.03471102,-0.04315445,-0.09009983,-0.008250803,-0.018729687,-0.061510015,-0.019890293,-0.06079605,-0.010695886,-0.015616242,-0.005545803,0.022869013,-0.0059470567,0.015874041,0.016170831,-0.053801984,0.031901266,0.02769745,-0.13907534,-0.080568284,0.011065769,-0.014250143,-0.021987498,0.0010681323,-0.022703787,0.052416496,0.08462515,0.018375842,0.0052609453,0.018462451,0.0687801,0.082950994,0.008755452,-0.040736727,-0.0016947509,-0.00023448902]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 20, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.672764+00	2025-12-31 13:21:54.672764+00
1757c120-a71c-41e8-93da-b45d88a2af94	doc-1767187313610	doc-1767187313610_chunk_21	default	): Commercial Launch\n├── Budget: $20,000-30,000\n├── Infrastructure: Upgrade to AWS/GCP (~$500/month)\n├── Focus: 200+ integrations, billing, admin dashboard\n└── Goal: First paying customers, $5,000 MRR\n\nPhase 3 (Months 7-12): Scale\n├── Budget: $30,000-50,000\n├── Infrastructure: Kubernetes cluster (~$2,000/month)\n├── Focus: 1,000+ integrations, enterprise features\n└── Goal: $50,000 MRR, SOC 2 certification\n\nTOTAL 12-MONTH INVESTMENT: $65,000-100,000\nPROJECTED 12-MONTH REVENUE: $50,000-150,000\n\n9.2 Key Success Factors\n\nStart with your own use case: Build for Jai Infoway's AI agent projects first, then productize\n\nFocus on developer experience: Great docs, easy onboarding, responsive support\n\nLeverage India advantage: Lower development costs, timezone coverage for Asia-Pacific\n\nAI-native positioning: Position as THE MCP platform for AI agents, not another Zapier\n\nSecurity-first architecture: Enterprise customers require SOC 2, HIPAA - build it in from day one\n\n— End of Document —	[0.0020554499,-0.05773592,-0.0027174298,-0.036508247,0.006280956,-0.048815385,-0.012195853,0.037643943,0.017860733,0.06435074,-0.040164277,-0.07790793,0.06661828,-0.009635315,0.041233905,-0.0045341128,0.07146819,-0.12103206,0.023988022,-0.088983595,-0.046477575,-0.0075331596,-0.0075090723,-0.113669634,-0.040980414,0.035995767,0.07229098,-0.001724365,-0.02451736,-0.01237695,0.0061188377,-0.010920138,0.034371562,0.026534814,0.021359814,0.058920138,0.035536908,-0.004242137,-0.023837885,-0.0057599354,0.0127492845,-0.062794924,-0.0906527,-0.07780855,0.06554074,0.0074995747,-0.034688767,-0.002662307,0.060940918,0.04578722,-0.022861281,-0.10354183,0.0022822726,-0.0066312905,-0.062669605,0.052790314,-0.017787797,-0.0186234,-0.011478131,-0.05100663,-0.009728681,-0.062771395,0.01559515,0.013378373,0.029460482,-0.008032595,0.052795466,-0.016137386,0.022976322,-0.048170134,0.010268134,-0.025693992,-0.038536403,-0.035948683,-0.05549326,0.035698988,0.08937942,0.020673608,0.1374899,-0.011869205,0.033030234,0.036675926,-0.07330473,0.08084794,-0.115885645,-0.007978971,0.009391567,0.017854169,0.019761126,-0.001837779,0.12240007,-0.015977254,0.015609166,0.013276926,0.06237684,0.039568704,-0.066960156,-0.034492254,-0.02660923,0.0095954705,0.0033971576,-0.030231908,0.0753375,-0.053720456,-0.08631044,0.009202443,0.004009073,0.046238065,0.05921603,0.044613868,-0.06397254,0.001515481,-0.050461527,-0.016645495,0.03294642,0.055496514,-0.060450472,0.026769176,0.101669244,0.06350526,0.057234347,-0.022426492,-0.018152518,0.007882309,-0.013247411,0.014406253,-0.1060388,5.7547307e-33,-0.0331097,0.12023454,0.0031594888,-0.06885995,0.015950259,-0.030934911,0.03175431,0.025794256,-0.11447776,0.0024190824,-0.060838364,0.064422734,-0.059010014,0.009976642,0.08318199,-0.086494416,-0.040475663,0.027736748,0.031706236,0.023314094,0.06581202,-0.096094966,0.030093212,0.021824382,0.17017712,0.01761967,0.058023058,-0.044885702,0.045123655,0.013629128,-0.05980566,-0.029476557,0.0063615716,-0.024220696,-0.07054073,-0.042778138,-0.10120857,-0.07576055,-0.06385348,0.032548472,-0.088040516,0.08714206,0.0020011936,-0.06393037,0.01339306,-0.008911393,0.03632814,-0.0041641914,0.0689686,0.028394382,-0.06944041,-0.05567984,-0.024283104,0.021733113,0.009198049,-0.015228363,0.07905005,-0.078586675,0.0065867556,0.015982958,-0.07437033,-0.0622553,-0.015070822,0.051826645,-0.0090077175,0.054085467,0.020862194,0.06642721,0.04989799,0.017555423,0.020729536,-0.03273412,0.11465947,0.02798849,0.0018943528,-0.021923741,-0.033509493,-0.01234151,-0.014107044,0.06745201,-0.086036466,0.043174896,-0.044844177,0.09919684,0.07684213,0.057513557,0.03789999,0.071276695,-0.056668036,0.03691506,-0.0121642975,0.015950082,-0.048383687,0.044274777,-0.07625992,-5.832575e-33,0.0049132127,0.018883733,0.0014622365,0.034914218,0.06789422,-0.031811554,0.021243837,0.08974492,0.048743263,0.018780982,-0.09176464,0.018011983,0.08860097,0.002388147,-0.07782559,-0.057512112,-0.0022524027,-0.017451616,0.056982893,-0.01319802,0.025655473,0.054950777,-0.023480864,-0.00627114,0.06243004,0.011195643,-0.040474508,0.054968424,-0.008839379,-0.011920328,-0.029565906,-0.041260865,-0.05098582,-0.008208939,-0.007267899,-0.011562097,0.03561556,0.028032519,0.0035598348,0.0340528,0.07132164,-0.03296767,-0.017205825,-0.022294294,-0.03580371,-0.015437705,0.018664666,0.027683679,-0.011014297,-0.1490928,-0.06701266,0.017486459,-0.036220286,0.008158266,-0.07987626,0.0180086,0.04598986,0.056601923,-0.06439653,-0.007859515,0.014612893,0.022709262,0.03824238,0.06753171,-0.029633194,-0.01296371,0.10315695,0.04983513,-0.048645083,-0.050264355,-0.07772678,-0.05039971,0.0101092495,0.018122783,-0.025763603,0.021412864,-0.018896366,-0.046991426,0.10300724,-0.018760353,-0.01351499,0.009420487,-0.03231928,0.0020150589,0.047476016,0.0184692,0.017434267,-0.03183794,0.058516577,0.081613176,-0.15469065,-0.022812594,0.010757167,0.058422774,-0.049529217,-5.397368e-08,0.0076629473,0.03810619,0.02542039,0.012073066,-0.005948893,-0.059775066,-0.027801028,0.049170353,0.04747225,-0.005791464,0.02686755,-0.047714118,-0.08124686,0.04631873,-0.059010312,0.03732209,-0.009941087,0.0938324,0.0035245912,-0.08379265,-0.00015315754,0.012814471,-0.002734667,-0.06659567,0.016313063,-0.013739899,-0.053398337,0.042762194,-0.047439195,0.0076719667,-0.071719445,-0.02402606,0.009847629,-0.0113981515,-0.0068325438,-0.096934944,-0.08341966,0.029915174,0.034916867,0.024161689,-0.0002709145,0.029167084,-0.0052737044,-0.050038345,0.026247734,0.00591545,-0.16937585,-0.098954886,0.039312713,-0.0020194135,0.043906916,-0.008222012,-0.0016306692,0.098087676,0.099739514,0.028548103,0.011752824,-0.022764375,0.049321156,0.1051005,0.009537775,-0.09111603,-0.04557777,-0.01579359]	{"filename": "mcp-platform-architecture.docx", "file_type": "docx", "chunk_index": 21, "document_id": "doc-1767187313610", "total_chars": 28406}	2025-12-31 13:21:54.677074+00	2025-12-31 13:21:54.677074+00
\.


--
-- Data for Name: documents; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.documents (id, document_id, session_id, filename, file_type, file_extension, file_size_bytes, chunks_count, total_chars, status, error_message, content_hash, extra_metadata, created_at, updated_at, processed_at, user_id, source, source_reference, activity_id, storage_path, content_text, related_to) FROM stdin;
\.


--
-- Data for Name: dynamic_agents; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.dynamic_agents (agent_id, name, description, version, trust_level, system_prompt, llm_provider, llm_model, llm_temperature, llm_max_tokens, capabilities, enable_memory, memory_backend_type, status, created_at, created_by, last_used_at, execution_count, metadata, full_config_json, workflow_id) FROM stdin;
\.


--
-- Data for Name: entities; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.entities (id, entity_id, entity_type, name, display_name, aliases, attributes, stats, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: generated_tools; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.generated_tools (tool_id, tool_name, tool_code, tool_description, dependencies, created_by, is_shared, is_system_tool, parent_tool_id, version, created_at, updated_at, status) FROM stdin;
\.


--
-- Data for Name: insights; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.insights (id, user_id, insight_id, insight_type, category, severity, title, description, recommendation, evidence, status, user_action, generated_at, expires_at, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: integration_connections; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.integration_connections (id, user_id, provider, connection_id, email, metadata, is_active, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: messages; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.messages (id, conversation_id, role, content, metadata, created_at) FROM stdin;
\.


--
-- Data for Name: notifications; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.notifications (id, user_id, type, title, content, link, is_read, created_at) FROM stdin;
2bdd5130-e252-48ed-9328-c3c3fc3d724e	user_37Z0xxfAlICt2QEQ3dWpSLbNmcW	invite	New Chat Invite: Shared Chat	You have been invited to collaborator access this chat.	/studio?conversationId=9a222645-cd34-45c0-be91-c25e4739a2d3	t	2025-12-30 12:06:51.409478
\.


--
-- Data for Name: processing_jobs; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.processing_jobs (id, job_id, user_id, session_id, job_type, status, progress, input_data, result_data, error_message, started_at, completed_at, created_at) FROM stdin;
\.


--
-- Data for Name: relationships; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.relationships (id, source_entity_id, target_entity_id, relationship_type, strength, context, activity_references, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: schema_migrations; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.schema_migrations (migration_name, applied_at, checksum) FROM stdin;
02_daily_briefing_schema.sql	2026-01-05 09:43:33.308893+00	\N
02_add_sharing_to_chat_sessions.sql	2026-01-05 09:43:33.346051+00	\N
agent_factory_schema.sql	2026-01-05 09:43:33.37945+00	\N
\.


--
-- Data for Name: user_agent_mappings; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.user_agent_mappings (user_id, agent_id, is_owner, has_custom_credentials, created_at) FROM stdin;
\.


--
-- Data for Name: user_settings; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.user_settings (id, user_id, settings, api_keys_encrypted, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.users (id, clerk_user_id, email, first_name, last_name, name, image_url, is_active, last_synced_at, created_at, updated_at) FROM stdin;
4a1e06e9-27a3-47d2-8e5d-f486da980f20	user_37Z12SkiqNge0UYXAZhV08oB5FR	raghvendra.pandey@jaiinfoway.com	Raguvendra	Pandey	Raguvendra Pandey	https://img.clerk.com/eyJ0eXBlIjoiZGVmYXVsdCIsImlpZCI6Imluc18zNzNlNVg4c05ySXhKek1ZYmRUa1FHTThyQ0wiLCJyaWQiOiJ1c2VyXzM3WjEyU2tpcU5nZTBVWVhBWmhWMDhvQjVGUiIsImluaXRpYWxzIjoiUlAifQ	t	2025-12-30 11:59:34.909963	2025-12-30 11:59:34.911878	2025-12-30 11:59:34.911885
3c52cf00-b107-4698-8ab2-bfd74203c962	user_37Z0xxfAlICt2QEQ3dWpSLbNmcW	vishal.kumar2@jaiinfoway.com	Vishal	Kumar	Vishal Kumar	https://img.clerk.com/eyJ0eXBlIjoiZGVmYXVsdCIsImlpZCI6Imluc18zNzNlNVg4c05ySXhKek1ZYmRUa1FHTThyQ0wiLCJyaWQiOiJ1c2VyXzM3WjB4eGZBbElDdDJRRVEzZFdwU0xiTm1jVyIsImluaXRpYWxzIjoiVksifQ	t	2025-12-30 11:59:34.924607	2025-12-30 11:59:34.925097	2025-12-30 11:59:34.9251
fec96cdc-2ed6-4168-87bb-cdc6432d448b	user_3746WAdU5Cv28JFRU9jnxYt5Jda	vaibhav.srivastava@jaiinfoway.com	Vaibhav	Srivastava	Vaibhav Srivastava	https://img.clerk.com/eyJ0eXBlIjoiZGVmYXVsdCIsImlpZCI6Imluc18zNzNlNVg4c05ySXhKek1ZYmRUa1FHTThyQ0wiLCJyaWQiOiJ1c2VyXzM3NDZXQWRVNUN2MjhKRlJVOWpueFl0NUpkYSIsImluaXRpYWxzIjoiVlMifQ	t	2025-12-30 11:59:34.931621	2025-12-30 11:59:34.931976	2025-12-30 11:59:34.931979
75e9e706-1fa6-4b62-a49d-27cdf4b9e532	user_373ioqEpsbSUFJqUs3SgabLQqR4	abhishek.kumar@jaiinfoway.com	Abhishek	Kumar	Abhishek Kumar	https://img.clerk.com/eyJ0eXBlIjoiZGVmYXVsdCIsImlpZCI6Imluc18zNzNlNVg4c05ySXhKek1ZYmRUa1FHTThyQ0wiLCJyaWQiOiJ1c2VyXzM3M2lvcUVwc2JTVUZKcVVzM1NnYWJMUXFSNCIsImluaXRpYWxzIjoiQUsifQ	t	2025-12-30 11:59:34.937702	2025-12-30 11:59:34.938031	2025-12-30 11:59:34.938034
\.


--
-- Data for Name: vector_collections; Type: TABLE DATA; Schema: public; Owner: admin
--

COPY public.vector_collections (id, name, description, embedding_dimension, distance_metric, metadata, document_count, created_at, updated_at) FROM stdin;
058916c6-b1e3-432a-b017-881237e1547e	intellibooks_knowledge	Default knowledge base collection	384	cosine	{}	0	2025-12-30 09:41:48.79923+00	2025-12-30 09:41:48.79923+00
\.


--
-- Name: activity_attachments activity_attachments_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.activity_attachments
    ADD CONSTRAINT activity_attachments_pkey PRIMARY KEY (id);


--
-- Name: activity_stream activity_stream_activity_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.activity_stream
    ADD CONSTRAINT activity_stream_activity_id_key UNIQUE (activity_id);


--
-- Name: activity_stream activity_stream_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.activity_stream
    ADD CONSTRAINT activity_stream_pkey PRIMARY KEY (id);


--
-- Name: agent_connections agent_connections_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_connections
    ADD CONSTRAINT agent_connections_pkey PRIMARY KEY (agent_id, user_id, mcp_server_name);


--
-- Name: agent_credential_requirements agent_credential_requirements_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_credential_requirements
    ADD CONSTRAINT agent_credential_requirements_pkey PRIMARY KEY (agent_id, requirement_type, requirement_name);


--
-- Name: agent_credentials agent_credentials_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_credentials
    ADD CONSTRAINT agent_credentials_pkey PRIMARY KEY (agent_id, user_id, credential_type, credential_name);


--
-- Name: agent_skills agent_skills_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_skills
    ADD CONSTRAINT agent_skills_pkey PRIMARY KEY (agent_id, skill_name);


--
-- Name: agent_subagents agent_subagents_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_subagents
    ADD CONSTRAINT agent_subagents_pkey PRIMARY KEY (agent_id, subagent_index);


--
-- Name: agent_tool_usage agent_tool_usage_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_tool_usage
    ADD CONSTRAINT agent_tool_usage_pkey PRIMARY KEY (agent_id, tool_id);


--
-- Name: agent_tools agent_tools_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_tools
    ADD CONSTRAINT agent_tools_pkey PRIMARY KEY (agent_id, tool_name);


--
-- Name: agent_workflows agent_workflows_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_workflows
    ADD CONSTRAINT agent_workflows_pkey PRIMARY KEY (workflow_id);


--
-- Name: chat_messages chat_messages_message_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_message_id_key UNIQUE (message_id);


--
-- Name: chat_messages chat_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_pkey PRIMARY KEY (id);


--
-- Name: chat_session_permissions chat_session_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_session_permissions
    ADD CONSTRAINT chat_session_permissions_pkey PRIMARY KEY (id);


--
-- Name: chat_session_permissions chat_session_permissions_session_id_user_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_session_permissions
    ADD CONSTRAINT chat_session_permissions_session_id_user_id_key UNIQUE (session_id, user_id);


--
-- Name: chat_sessions chat_sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_sessions
    ADD CONSTRAINT chat_sessions_pkey PRIMARY KEY (id);


--
-- Name: chat_sessions chat_sessions_session_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_sessions
    ADD CONSTRAINT chat_sessions_session_id_key UNIQUE (session_id);


--
-- Name: chat_sessions chat_sessions_share_token_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_sessions
    ADD CONSTRAINT chat_sessions_share_token_key UNIQUE (share_token);


--
-- Name: conversation_permissions conversation_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.conversation_permissions
    ADD CONSTRAINT conversation_permissions_pkey PRIMARY KEY (id);


--
-- Name: conversations conversations_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.conversations
    ADD CONSTRAINT conversations_pkey PRIMARY KEY (id);


--
-- Name: daily_briefings daily_briefings_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.daily_briefings
    ADD CONSTRAINT daily_briefings_pkey PRIMARY KEY (id);


--
-- Name: daily_briefings daily_briefings_user_id_briefing_date_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.daily_briefings
    ADD CONSTRAINT daily_briefings_user_id_briefing_date_key UNIQUE (user_id, briefing_date);


--
-- Name: document_embeddings document_embeddings_chunk_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.document_embeddings
    ADD CONSTRAINT document_embeddings_chunk_id_key UNIQUE (chunk_id);


--
-- Name: document_embeddings document_embeddings_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.document_embeddings
    ADD CONSTRAINT document_embeddings_pkey PRIMARY KEY (id);


--
-- Name: documents documents_document_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_document_id_key UNIQUE (document_id);


--
-- Name: documents documents_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_pkey PRIMARY KEY (id);


--
-- Name: dynamic_agents dynamic_agents_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.dynamic_agents
    ADD CONSTRAINT dynamic_agents_pkey PRIMARY KEY (agent_id);


--
-- Name: entities entities_entity_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.entities
    ADD CONSTRAINT entities_entity_id_key UNIQUE (entity_id);


--
-- Name: entities entities_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.entities
    ADD CONSTRAINT entities_pkey PRIMARY KEY (id);


--
-- Name: generated_tools generated_tools_created_by_tool_name_version_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.generated_tools
    ADD CONSTRAINT generated_tools_created_by_tool_name_version_key UNIQUE (created_by, tool_name, version);


--
-- Name: generated_tools generated_tools_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.generated_tools
    ADD CONSTRAINT generated_tools_pkey PRIMARY KEY (tool_id);


--
-- Name: insights insights_insight_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.insights
    ADD CONSTRAINT insights_insight_id_key UNIQUE (insight_id);


--
-- Name: insights insights_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.insights
    ADD CONSTRAINT insights_pkey PRIMARY KEY (id);


--
-- Name: integration_connections integration_connections_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.integration_connections
    ADD CONSTRAINT integration_connections_pkey PRIMARY KEY (id);


--
-- Name: integration_connections integration_connections_user_id_provider_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.integration_connections
    ADD CONSTRAINT integration_connections_user_id_provider_key UNIQUE (user_id, provider);


--
-- Name: messages messages_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);


--
-- Name: notifications notifications_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_pkey PRIMARY KEY (id);


--
-- Name: processing_jobs processing_jobs_job_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.processing_jobs
    ADD CONSTRAINT processing_jobs_job_id_key UNIQUE (job_id);


--
-- Name: processing_jobs processing_jobs_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.processing_jobs
    ADD CONSTRAINT processing_jobs_pkey PRIMARY KEY (id);


--
-- Name: relationships relationships_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.relationships
    ADD CONSTRAINT relationships_pkey PRIMARY KEY (id);


--
-- Name: relationships relationships_source_entity_id_target_entity_id_relationshi_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.relationships
    ADD CONSTRAINT relationships_source_entity_id_target_entity_id_relationshi_key UNIQUE (source_entity_id, target_entity_id, relationship_type);


--
-- Name: schema_migrations schema_migrations_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.schema_migrations
    ADD CONSTRAINT schema_migrations_pkey PRIMARY KEY (migration_name);


--
-- Name: user_agent_mappings user_agent_mappings_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.user_agent_mappings
    ADD CONSTRAINT user_agent_mappings_pkey PRIMARY KEY (user_id, agent_id);


--
-- Name: user_settings user_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.user_settings
    ADD CONSTRAINT user_settings_pkey PRIMARY KEY (id);


--
-- Name: user_settings user_settings_user_id_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.user_settings
    ADD CONSTRAINT user_settings_user_id_key UNIQUE (user_id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: vector_collections vector_collections_name_key; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.vector_collections
    ADD CONSTRAINT vector_collections_name_key UNIQUE (name);


--
-- Name: vector_collections vector_collections_pkey; Type: CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.vector_collections
    ADD CONSTRAINT vector_collections_pkey PRIMARY KEY (id);


--
-- Name: idx_activity_entities; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_entities ON public.activity_stream USING gin (entities);


--
-- Name: idx_activity_search; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_search ON public.activity_stream USING gin (to_tsvector('english'::regconfig, searchable_content));


--
-- Name: idx_activity_stream_category; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_stream_category ON public.activity_stream USING btree (category);


--
-- Name: idx_activity_stream_priority; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_stream_priority ON public.activity_stream USING btree (priority);


--
-- Name: idx_activity_stream_source; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_stream_source ON public.activity_stream USING btree (source);


--
-- Name: idx_activity_stream_timestamp; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_stream_timestamp ON public.activity_stream USING btree (user_id, "timestamp" DESC);


--
-- Name: idx_activity_stream_type; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_stream_type ON public.activity_stream USING btree (activity_type);


--
-- Name: idx_activity_stream_user; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_stream_user ON public.activity_stream USING btree (user_id);


--
-- Name: idx_activity_unread; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_unread ON public.activity_stream USING btree (user_id, is_read, "timestamp" DESC) WHERE (is_read = false);


--
-- Name: idx_activity_user_priority_time; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_user_priority_time ON public.activity_stream USING btree (user_id, priority, "timestamp" DESC) WHERE ((priority)::text = ANY ((ARRAY['urgent'::character varying, 'high'::character varying])::text[]));


--
-- Name: idx_activity_user_source_time; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_user_source_time ON public.activity_stream USING btree (user_id, source, "timestamp" DESC);


--
-- Name: idx_activity_user_time_type; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_activity_user_time_type ON public.activity_stream USING btree (user_id, "timestamp" DESC, activity_type);


--
-- Name: idx_agent_connections_agent_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_connections_agent_id ON public.agent_connections USING btree (agent_id);


--
-- Name: idx_agent_connections_mcp_server; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_connections_mcp_server ON public.agent_connections USING btree (mcp_server_name);


--
-- Name: idx_agent_connections_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_connections_user_id ON public.agent_connections USING btree (user_id);


--
-- Name: idx_agent_credentials_agent_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_credentials_agent_id ON public.agent_credentials USING btree (agent_id);


--
-- Name: idx_agent_credentials_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_credentials_user_id ON public.agent_credentials USING btree (user_id);


--
-- Name: idx_agent_tool_usage_agent; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_tool_usage_agent ON public.agent_tool_usage USING btree (agent_id);


--
-- Name: idx_agent_tool_usage_tool; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_tool_usage_tool ON public.agent_tool_usage USING btree (tool_id);


--
-- Name: idx_agent_tools_agent_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_tools_agent_id ON public.agent_tools USING btree (agent_id);


--
-- Name: idx_agent_workflows_agent_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_workflows_agent_id ON public.agent_workflows USING btree (agent_id);


--
-- Name: idx_agent_workflows_state; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_workflows_state ON public.agent_workflows USING btree (state);


--
-- Name: idx_agent_workflows_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_agent_workflows_user_id ON public.agent_workflows USING btree (user_id);


--
-- Name: idx_attachments_activity; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_attachments_activity ON public.activity_attachments USING btree (activity_id);


--
-- Name: idx_attachments_document; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_attachments_document ON public.activity_attachments USING btree (document_id);


--
-- Name: idx_chat_messages_created_at; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_messages_created_at ON public.chat_messages USING btree (created_at);


--
-- Name: idx_chat_messages_message_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_messages_message_id ON public.chat_messages USING btree (message_id);


--
-- Name: idx_chat_messages_session; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_messages_session ON public.chat_messages USING btree (session_id);


--
-- Name: idx_chat_session_permissions_session_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_session_permissions_session_id ON public.chat_session_permissions USING btree (session_id);


--
-- Name: idx_chat_session_permissions_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_session_permissions_user_id ON public.chat_session_permissions USING btree (user_id);


--
-- Name: idx_chat_sessions_is_active; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_sessions_is_active ON public.chat_sessions USING btree (is_active);


--
-- Name: idx_chat_sessions_is_public; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_sessions_is_public ON public.chat_sessions USING btree (is_public) WHERE (is_public = true);


--
-- Name: idx_chat_sessions_session_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_sessions_session_id ON public.chat_sessions USING btree (session_id);


--
-- Name: idx_chat_sessions_share_token; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_sessions_share_token ON public.chat_sessions USING btree (share_token) WHERE (share_token IS NOT NULL);


--
-- Name: idx_chat_sessions_updated_at; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_sessions_updated_at ON public.chat_sessions USING btree (updated_at DESC);


--
-- Name: idx_chat_sessions_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_chat_sessions_user_id ON public.chat_sessions USING btree (user_id);


--
-- Name: idx_daily_briefings_status; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_daily_briefings_status ON public.daily_briefings USING btree (status);


--
-- Name: idx_daily_briefings_time_range; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_daily_briefings_time_range ON public.daily_briefings USING btree (time_range_start, time_range_end);


--
-- Name: idx_daily_briefings_user_date; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_daily_briefings_user_date ON public.daily_briefings USING btree (user_id, briefing_date DESC);


--
-- Name: idx_document_embeddings_document_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_document_embeddings_document_id ON public.document_embeddings USING btree (document_id);


--
-- Name: idx_document_embeddings_hnsw; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_document_embeddings_hnsw ON public.document_embeddings USING hnsw (embedding public.vector_cosine_ops) WITH (m='16', ef_construction='64');


--
-- Name: idx_document_embeddings_metadata; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_document_embeddings_metadata ON public.document_embeddings USING gin (metadata);


--
-- Name: idx_document_embeddings_session_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_document_embeddings_session_id ON public.document_embeddings USING btree (session_id);


--
-- Name: idx_documents_activity; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_documents_activity ON public.documents USING btree (activity_id);


--
-- Name: idx_documents_created_at; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_documents_created_at ON public.documents USING btree (created_at DESC);


--
-- Name: idx_documents_document_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_documents_document_id ON public.documents USING btree (document_id);


--
-- Name: idx_documents_session_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_documents_session_id ON public.documents USING btree (session_id);


--
-- Name: idx_documents_source; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_documents_source ON public.documents USING btree (source);


--
-- Name: idx_documents_status; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_documents_status ON public.documents USING btree (status);


--
-- Name: idx_documents_user; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_documents_user ON public.documents USING btree (user_id);


--
-- Name: idx_dynamic_agents_created_by; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_dynamic_agents_created_by ON public.dynamic_agents USING btree (created_by);


--
-- Name: idx_dynamic_agents_last_used; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_dynamic_agents_last_used ON public.dynamic_agents USING btree (last_used_at);


--
-- Name: idx_dynamic_agents_status; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_dynamic_agents_status ON public.dynamic_agents USING btree (status);


--
-- Name: idx_entities_name; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_entities_name ON public.entities USING btree (name);


--
-- Name: idx_entities_type; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_entities_type ON public.entities USING btree (entity_type);


--
-- Name: idx_entities_type_name; Type: INDEX; Schema: public; Owner: admin
--

CREATE UNIQUE INDEX idx_entities_type_name ON public.entities USING btree (entity_type, name);


--
-- Name: idx_insights_generated; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_insights_generated ON public.insights USING btree (generated_at DESC);


--
-- Name: idx_insights_status; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_insights_status ON public.insights USING btree (status);


--
-- Name: idx_insights_type; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_insights_type ON public.insights USING btree (insight_type);


--
-- Name: idx_insights_user; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_insights_user ON public.insights USING btree (user_id);


--
-- Name: idx_integration_connections_provider; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_integration_connections_provider ON public.integration_connections USING btree (provider);


--
-- Name: idx_integration_connections_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_integration_connections_user_id ON public.integration_connections USING btree (user_id);


--
-- Name: idx_processing_jobs_job_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_processing_jobs_job_id ON public.processing_jobs USING btree (job_id);


--
-- Name: idx_processing_jobs_status; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_processing_jobs_status ON public.processing_jobs USING btree (status);


--
-- Name: idx_processing_jobs_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_processing_jobs_user_id ON public.processing_jobs USING btree (user_id);


--
-- Name: idx_relationships_source; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_relationships_source ON public.relationships USING btree (source_entity_id);


--
-- Name: idx_relationships_strength; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_relationships_strength ON public.relationships USING btree (strength DESC);


--
-- Name: idx_relationships_target; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_relationships_target ON public.relationships USING btree (target_entity_id);


--
-- Name: idx_relationships_type; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_relationships_type ON public.relationships USING btree (relationship_type);


--
-- Name: idx_schema_migrations_applied_at; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_schema_migrations_applied_at ON public.schema_migrations USING btree (applied_at);


--
-- Name: idx_tools_created_by; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_tools_created_by ON public.generated_tools USING btree (created_by);


--
-- Name: idx_tools_name; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_tools_name ON public.generated_tools USING btree (tool_name);


--
-- Name: idx_tools_parent; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_tools_parent ON public.generated_tools USING btree (parent_tool_id);


--
-- Name: idx_tools_shared; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_tools_shared ON public.generated_tools USING btree (is_shared, status);


--
-- Name: idx_user_agent_mappings_agent_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_user_agent_mappings_agent_id ON public.user_agent_mappings USING btree (agent_id);


--
-- Name: idx_user_agent_mappings_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_user_agent_mappings_user_id ON public.user_agent_mappings USING btree (user_id);


--
-- Name: idx_user_settings_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_user_settings_user_id ON public.user_settings USING btree (user_id);


--
-- Name: idx_vector_collections_name; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX idx_vector_collections_name ON public.vector_collections USING btree (name);


--
-- Name: ix_conversation_permissions_conversation_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX ix_conversation_permissions_conversation_id ON public.conversation_permissions USING btree (conversation_id);


--
-- Name: ix_conversation_permissions_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX ix_conversation_permissions_user_id ON public.conversation_permissions USING btree (user_id);


--
-- Name: ix_conversations_share_token; Type: INDEX; Schema: public; Owner: admin
--

CREATE UNIQUE INDEX ix_conversations_share_token ON public.conversations USING btree (share_token);


--
-- Name: ix_conversations_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX ix_conversations_user_id ON public.conversations USING btree (user_id);


--
-- Name: ix_messages_conversation_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX ix_messages_conversation_id ON public.messages USING btree (conversation_id);


--
-- Name: ix_notifications_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX ix_notifications_user_id ON public.notifications USING btree (user_id);


--
-- Name: ix_users_clerk_user_id; Type: INDEX; Schema: public; Owner: admin
--

CREATE UNIQUE INDEX ix_users_clerk_user_id ON public.users USING btree (clerk_user_id);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_is_active; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX ix_users_is_active ON public.users USING btree (is_active);


--
-- Name: ix_users_name; Type: INDEX; Schema: public; Owner: admin
--

CREATE INDEX ix_users_name ON public.users USING btree (name);


--
-- Name: sessions_with_details _RETURN; Type: RULE; Schema: public; Owner: admin
--

CREATE OR REPLACE VIEW public.sessions_with_details AS
 SELECT cs.id,
    cs.session_id,
    cs.user_id,
    cs.title,
    cs.is_active,
    cs.created_at,
    cs.updated_at,
    cs.last_message_at,
    count(DISTINCT d.id) AS document_count,
    count(DISTINCT cm.id) AS message_count,
    max(cm.created_at) AS computed_last_message_at
   FROM ((public.chat_sessions cs
     LEFT JOIN public.documents d ON ((cs.id = d.session_id)))
     LEFT JOIN public.chat_messages cm ON ((cs.id = cm.session_id)))
  GROUP BY cs.id;


--
-- Name: chat_session_permissions update_chat_session_permissions_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_chat_session_permissions_updated_at BEFORE UPDATE ON public.chat_session_permissions FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: chat_sessions update_chat_sessions_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_chat_sessions_updated_at BEFORE UPDATE ON public.chat_sessions FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: daily_briefings update_daily_briefings_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_daily_briefings_updated_at BEFORE UPDATE ON public.daily_briefings FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: document_embeddings update_document_embeddings_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_document_embeddings_updated_at BEFORE UPDATE ON public.document_embeddings FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: documents update_documents_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_documents_updated_at BEFORE UPDATE ON public.documents FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: entities update_entities_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_entities_updated_at BEFORE UPDATE ON public.entities FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: insights update_insights_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_insights_updated_at BEFORE UPDATE ON public.insights FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: relationships update_relationships_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_relationships_updated_at BEFORE UPDATE ON public.relationships FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: user_settings update_user_settings_updated_at; Type: TRIGGER; Schema: public; Owner: admin
--

CREATE TRIGGER update_user_settings_updated_at BEFORE UPDATE ON public.user_settings FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();


--
-- Name: activity_attachments activity_attachments_activity_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.activity_attachments
    ADD CONSTRAINT activity_attachments_activity_id_fkey FOREIGN KEY (activity_id) REFERENCES public.activity_stream(id) ON DELETE CASCADE;


--
-- Name: activity_attachments activity_attachments_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.activity_attachments
    ADD CONSTRAINT activity_attachments_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE SET NULL;


--
-- Name: agent_connections agent_connections_agent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_connections
    ADD CONSTRAINT agent_connections_agent_id_fkey FOREIGN KEY (agent_id) REFERENCES public.dynamic_agents(agent_id) ON DELETE CASCADE;


--
-- Name: agent_credential_requirements agent_credential_requirements_agent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_credential_requirements
    ADD CONSTRAINT agent_credential_requirements_agent_id_fkey FOREIGN KEY (agent_id) REFERENCES public.dynamic_agents(agent_id) ON DELETE CASCADE;


--
-- Name: agent_credentials agent_credentials_agent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_credentials
    ADD CONSTRAINT agent_credentials_agent_id_fkey FOREIGN KEY (agent_id) REFERENCES public.dynamic_agents(agent_id) ON DELETE CASCADE;


--
-- Name: agent_skills agent_skills_agent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_skills
    ADD CONSTRAINT agent_skills_agent_id_fkey FOREIGN KEY (agent_id) REFERENCES public.dynamic_agents(agent_id) ON DELETE CASCADE;


--
-- Name: agent_subagents agent_subagents_agent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_subagents
    ADD CONSTRAINT agent_subagents_agent_id_fkey FOREIGN KEY (agent_id) REFERENCES public.dynamic_agents(agent_id) ON DELETE CASCADE;


--
-- Name: agent_tool_usage agent_tool_usage_agent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_tool_usage
    ADD CONSTRAINT agent_tool_usage_agent_id_fkey FOREIGN KEY (agent_id) REFERENCES public.dynamic_agents(agent_id) ON DELETE CASCADE;


--
-- Name: agent_tool_usage agent_tool_usage_tool_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_tool_usage
    ADD CONSTRAINT agent_tool_usage_tool_id_fkey FOREIGN KEY (tool_id) REFERENCES public.generated_tools(tool_id) ON DELETE CASCADE;


--
-- Name: agent_tool_usage agent_tool_usage_user_fork_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_tool_usage
    ADD CONSTRAINT agent_tool_usage_user_fork_id_fkey FOREIGN KEY (user_fork_id) REFERENCES public.generated_tools(tool_id);


--
-- Name: agent_tools agent_tools_agent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.agent_tools
    ADD CONSTRAINT agent_tools_agent_id_fkey FOREIGN KEY (agent_id) REFERENCES public.dynamic_agents(agent_id) ON DELETE CASCADE;


--
-- Name: chat_messages chat_messages_session_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_session_id_fkey FOREIGN KEY (session_id) REFERENCES public.chat_sessions(id) ON DELETE CASCADE;


--
-- Name: chat_session_permissions chat_session_permissions_session_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.chat_session_permissions
    ADD CONSTRAINT chat_session_permissions_session_id_fkey FOREIGN KEY (session_id) REFERENCES public.chat_sessions(id) ON DELETE CASCADE;


--
-- Name: conversation_permissions conversation_permissions_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.conversation_permissions
    ADD CONSTRAINT conversation_permissions_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id);


--
-- Name: documents documents_activity_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_activity_id_fkey FOREIGN KEY (activity_id) REFERENCES public.activity_stream(id) ON DELETE SET NULL;


--
-- Name: dynamic_agents dynamic_agents_workflow_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.dynamic_agents
    ADD CONSTRAINT dynamic_agents_workflow_id_fkey FOREIGN KEY (workflow_id) REFERENCES public.agent_workflows(workflow_id);


--
-- Name: generated_tools generated_tools_parent_tool_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.generated_tools
    ADD CONSTRAINT generated_tools_parent_tool_id_fkey FOREIGN KEY (parent_tool_id) REFERENCES public.generated_tools(tool_id);


--
-- Name: messages messages_conversation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_conversation_id_fkey FOREIGN KEY (conversation_id) REFERENCES public.conversations(id);


--
-- Name: processing_jobs processing_jobs_session_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.processing_jobs
    ADD CONSTRAINT processing_jobs_session_id_fkey FOREIGN KEY (session_id) REFERENCES public.chat_sessions(id) ON DELETE SET NULL;


--
-- Name: relationships relationships_source_entity_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.relationships
    ADD CONSTRAINT relationships_source_entity_id_fkey FOREIGN KEY (source_entity_id) REFERENCES public.entities(id) ON DELETE CASCADE;


--
-- Name: relationships relationships_target_entity_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.relationships
    ADD CONSTRAINT relationships_target_entity_id_fkey FOREIGN KEY (target_entity_id) REFERENCES public.entities(id) ON DELETE CASCADE;


--
-- Name: user_agent_mappings user_agent_mappings_agent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: admin
--

ALTER TABLE ONLY public.user_agent_mappings
    ADD CONSTRAINT user_agent_mappings_agent_id_fkey FOREIGN KEY (agent_id) REFERENCES public.dynamic_agents(agent_id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict JqR7iHQyCg4RHCgPQYowxZtuVRnQceeLiZxzMX2tBejRbhxvdceJ3xusICpxOna

