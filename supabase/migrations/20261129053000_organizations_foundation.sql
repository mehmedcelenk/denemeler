-- Phase 1: Institutional organization & membership foundation.
BEGIN;

CREATE TABLE IF NOT EXISTS public.organizations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL CHECK (char_length(btrim(name)) BETWEEN 2 AND 80),
  invite_code text NOT NULL UNIQUE,
  plan text NOT NULL DEFAULT 'free' CHECK (plan IN ('free', 'institutional')),
  plan_expires_at timestamptz,
  created_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.organization_members (
  organization_id uuid NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  role text NOT NULL DEFAULT 'student' CHECK (role IN ('owner', 'teacher', 'student')),
  joined_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (organization_id, user_id),
  CONSTRAINT uq_organization_members_user UNIQUE (user_id)
);

CREATE INDEX IF NOT EXISTS idx_organization_members_org ON public.organization_members (organization_id);

ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organization_members ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.organizations, public.organization_members FROM PUBLIC, anon, authenticated;
GRANT SELECT ON public.organizations, public.organization_members TO authenticated;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'organizations' AND policyname = 'Members read own organization'
  ) THEN
    CREATE POLICY "Members read own organization"
      ON public.organizations FOR SELECT TO authenticated
      USING (
        EXISTS (
          SELECT 1 FROM public.organization_members m
          WHERE m.organization_id = organizations.id AND m.user_id = auth.uid()
        )
      );
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE schemaname = 'public' AND tablename = 'organization_members' AND policyname = 'Users read own organization membership'
  ) THEN
    CREATE POLICY "Users read own organization membership"
      ON public.organization_members FOR SELECT TO authenticated
      USING (user_id = auth.uid());
  END IF;
END $$;

CREATE OR REPLACE FUNCTION public.create_organization(p_name text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_name text;
  v_code text;
  v_org public.organizations;
  v_member public.organization_members;
  v_attempt int := 0;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;
  v_name := regexp_replace(btrim(coalesce(p_name, '')), '\s+', ' ', 'g');
  IF char_length(v_name) NOT BETWEEN 2 AND 80 THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;

  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_uid::text, 31));
  IF EXISTS (SELECT 1 FROM public.organization_members WHERE user_id = v_uid) THEN
    RAISE EXCEPTION 'ALREADY_IN_ORGANIZATION';
  END IF;

  LOOP
    v_attempt := v_attempt + 1;
    v_code := upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 8));
    BEGIN
      INSERT INTO public.organizations (name, invite_code, plan, created_by)
      VALUES (v_name, v_code, 'free', v_uid)
      RETURNING * INTO v_org;
      EXIT;
    EXCEPTION WHEN unique_violation THEN
      IF v_attempt >= 5 THEN RAISE; END IF;
    END;
  END LOOP;

  INSERT INTO public.organization_members (organization_id, user_id, role)
  VALUES (v_org.id, v_uid, 'owner')
  RETURNING * INTO v_member;

  RETURN jsonb_build_object(
    'id', v_org.id,
    'name', v_org.name,
    'invite_code', v_org.invite_code,
    'plan', v_org.plan,
    'plan_expires_at', v_org.plan_expires_at,
    'role', v_member.role,
    'joined_at', v_member.joined_at
  );
END;
$$;

CREATE OR REPLACE FUNCTION public.join_organization_by_code(p_invite_code text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_code text;
  v_org public.organizations;
  v_member public.organization_members;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;
  v_code := upper(regexp_replace(btrim(coalesce(p_invite_code, '')), '\s+', '', 'g'));
  IF char_length(v_code) NOT BETWEEN 4 AND 32 THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;

  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_uid::text, 31));
  IF EXISTS (SELECT 1 FROM public.organization_members WHERE user_id = v_uid) THEN
    RAISE EXCEPTION 'ALREADY_IN_ORGANIZATION';
  END IF;

  SELECT * INTO v_org FROM public.organizations WHERE invite_code = v_code;
  IF NOT FOUND THEN RAISE EXCEPTION 'INVITE_NOT_FOUND'; END IF;

  INSERT INTO public.organization_members (organization_id, user_id, role)
  VALUES (v_org.id, v_uid, 'student')
  RETURNING * INTO v_member;

  RETURN jsonb_build_object(
    'id', v_org.id,
    'name', v_org.name,
    'invite_code', '',
    'plan', v_org.plan,
    'plan_expires_at', v_org.plan_expires_at,
    'role', v_member.role,
    'joined_at', v_member.joined_at
  );
END;
$$;

CREATE OR REPLACE FUNCTION public.get_my_organization()
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_result jsonb;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;

  SELECT jsonb_build_object(
    'id', o.id,
    'name', o.name,
    'invite_code', CASE WHEN m.role = 'owner' THEN o.invite_code ELSE '' END,
    'plan', o.plan,
    'plan_expires_at', o.plan_expires_at,
    'role', m.role,
    'joined_at', m.joined_at
  )
  INTO v_result
  FROM public.organization_members m
  JOIN public.organizations o ON o.id = m.organization_id
  WHERE m.user_id = v_uid
  LIMIT 1;

  RETURN v_result;
END;
$$;

CREATE OR REPLACE FUNCTION public.leave_organization()
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_member public.organization_members;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;

  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_uid::text, 31));
  SELECT * INTO v_member FROM public.organization_members WHERE user_id = v_uid;
  IF NOT FOUND THEN RAISE EXCEPTION 'NOT_IN_ORGANIZATION'; END IF;
  IF v_member.role = 'owner' THEN RAISE EXCEPTION 'OWNER_CANNOT_LEAVE'; END IF;

  DELETE FROM public.organization_members
  WHERE organization_id = v_member.organization_id AND user_id = v_uid;

  RETURN true;
END;
$$;

REVOKE ALL ON FUNCTION public.create_organization(text),
  public.join_organization_by_code(text),
  public.get_my_organization(),
  public.leave_organization()
  FROM PUBLIC, anon;

GRANT EXECUTE ON FUNCTION public.create_organization(text),
  public.join_organization_by_code(text),
  public.get_my_organization(),
  public.leave_organization()
  TO authenticated;

COMMIT;
