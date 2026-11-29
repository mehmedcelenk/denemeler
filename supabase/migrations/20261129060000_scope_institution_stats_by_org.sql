-- Scope institutional question stats strictly to active institutional owner/teacher and their own organization members.
BEGIN;

CREATE OR REPLACE FUNCTION public.get_institution_question_stats()
RETURNS TABLE (
    question_id INTEGER,
    total_count INTEGER,
    choice_counts JSONB
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_uid uuid := auth.uid();
    v_org_id uuid;
BEGIN
    IF v_uid IS NULL THEN
        RETURN;
    END IF;

    SELECT m.organization_id
    INTO v_org_id
    FROM public.organization_members m
    JOIN public.organizations o ON o.id = m.organization_id
    WHERE m.user_id = v_uid
      AND m.role IN ('owner', 'teacher')
      AND o.plan = 'institutional'
      AND (o.plan_expires_at IS NULL OR o.plan_expires_at > now())
    LIMIT 1;

    IF v_org_id IS NULL THEN
        RETURN;
    END IF;

    RETURN QUERY
    WITH raw_answers AS (
        SELECT
            (kv.key)::INTEGER AS qid,
            kv.value AS choice
        FROM public.user_progress up
        JOIN public.organization_members om ON om.user_id = up.user_id,
        LATERAL jsonb_each_text(up.choices) AS kv(key, value)
        WHERE om.organization_id = v_org_id
          AND jsonb_typeof(up.choices) = 'object'
          AND kv.key ~ '^[0-9]+$'
          AND kv.value IN ('A', 'B', 'C', 'D', 'E')
    ),
    per_choice AS (
        SELECT
            ra.qid,
            ra.choice,
            COUNT(*)::INTEGER AS cnt
        FROM raw_answers ra
        GROUP BY ra.qid, ra.choice
    )
    SELECT
        pc.qid AS question_id,
        SUM(pc.cnt)::INTEGER AS total_count,
        jsonb_object_agg(pc.choice, pc.cnt) AS choice_counts
    FROM per_choice pc
    GROUP BY pc.qid;
END;
$$;

REVOKE ALL ON FUNCTION public.get_institution_question_stats() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_institution_question_stats() TO authenticated, service_role;

COMMIT;
