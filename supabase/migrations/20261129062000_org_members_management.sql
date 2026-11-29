-- Disallow self-serve free organization creation and add owner member role management RPCs.
BEGIN;

REVOKE ALL ON FUNCTION public.create_organization(text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.create_organization(text) TO service_role;

CREATE OR REPLACE FUNCTION public.list_organization_members()
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_org_id uuid;
  v_members jsonb;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;

  SELECT organization_id
  INTO v_org_id
  FROM public.organization_members
  WHERE user_id = v_uid AND role = 'owner'
  LIMIT 1;

  IF v_org_id IS NULL THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;

  SELECT coalesce(
    jsonb_agg(
      jsonb_build_object(
        'user_id', m.user_id,
        'name', left(coalesce(nullif(p.display_name, ''), nullif(p.username, ''), 'Üye'), 80),
        'role', m.role,
        'joined_at', m.joined_at
      )
      ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'teacher' THEN 1 ELSE 2 END, m.joined_at ASC
    ),
    '[]'::jsonb
  )
  INTO v_members
  FROM public.organization_members m
  LEFT JOIN public.user_profiles p ON p.id = m.user_id
  WHERE m.organization_id = v_org_id;

  RETURN v_members;
END;
$$;

CREATE OR REPLACE FUNCTION public.set_organization_member_role(p_user_id uuid, p_role text)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_org_id uuid;
  v_target_role text;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;
  IF p_user_id IS NULL OR p_role NOT IN ('teacher', 'student') THEN
    RAISE EXCEPTION 'INVALID_INPUT';
  END IF;

  SELECT organization_id
  INTO v_org_id
  FROM public.organization_members
  WHERE user_id = v_uid AND role = 'owner'
  LIMIT 1;

  IF v_org_id IS NULL THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;

  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_org_id::text, 32));
  SELECT role INTO v_target_role
  FROM public.organization_members
  WHERE organization_id = v_org_id AND user_id = p_user_id;

  IF NOT FOUND THEN RAISE EXCEPTION 'MEMBER_NOT_FOUND'; END IF;
  IF v_target_role = 'owner' THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;

  UPDATE public.organization_members
  SET role = p_role
  WHERE organization_id = v_org_id AND user_id = p_user_id;

  RETURN true;
END;
$$;

REVOKE ALL ON FUNCTION public.list_organization_members(),
  public.set_organization_member_role(uuid, text)
  FROM PUBLIC, anon;

GRANT EXECUTE ON FUNCTION public.list_organization_members(),
  public.set_organization_member_role(uuid, text)
  TO authenticated;

COMMIT;
