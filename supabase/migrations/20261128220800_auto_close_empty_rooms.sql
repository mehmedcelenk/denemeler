-- Auto-close abandoned empty rooms and count only live members in open room listings.
BEGIN;

CREATE FUNCTION classroom_private.close_abandoned_rooms()
RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$
  UPDATE public.classroom_rooms r
  SET closed_at = clock_timestamp()
  WHERE r.closed_at IS NULL
    AND r.created_at < clock_timestamp() - interval '60 seconds'
    AND NOT EXISTS (
      SELECT 1 FROM public.classroom_members m
      WHERE m.room_id = r.id
        AND m.left_at IS NULL
        AND m.last_seen_at >= clock_timestamp() - interval '60 seconds'
    );
$$;

CREATE OR REPLACE FUNCTION public.create_room(p_name text, p_connection_id uuid, p_visible boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_name text;
  v_key text;
  v_room public.classroom_rooms;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;
  IF p_connection_id IS NULL OR p_visible IS NULL THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;
  v_name := regexp_replace(btrim(coalesce(p_name, '')), '\s+', ' ', 'g');
  IF char_length(v_name) NOT BETWEEN 1 AND 24 THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;
  v_key := lower(translate(v_name, 'Iİ', 'ıi'));
  PERFORM classroom_private.assert_connection_slot(v_uid, p_connection_id);
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_key, 2));
  PERFORM classroom_private.close_abandoned_rooms();
  IF EXISTS (SELECT 1 FROM public.classroom_rooms WHERE name_key = v_key AND closed_at IS NULL) THEN
    RAISE EXCEPTION 'ROOM_EXISTS';
  END IF;
  INSERT INTO public.classroom_rooms(name, name_key, host_id) VALUES(v_name, v_key, v_uid) RETURNING * INTO v_room;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_room.id::text, 1));
  RETURN classroom_private.upsert_member(v_room, v_uid, p_connection_id, p_visible);
END;
$$;

CREATE OR REPLACE FUNCTION public.join_room(
  p_room_id uuid DEFAULT NULL,
  p_name text DEFAULT NULL,
  p_connection_id uuid DEFAULT NULL,
  p_visible boolean DEFAULT true
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_name text;
  v_key text;
  v_room public.classroom_rooms;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;
  IF p_connection_id IS NULL OR p_visible IS NULL THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;
  IF p_room_id IS NULL AND btrim(coalesce(p_name, '')) = '' THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;
  PERFORM classroom_private.assert_connection_slot(v_uid, p_connection_id);
  PERFORM classroom_private.close_abandoned_rooms();
  IF p_room_id IS NOT NULL THEN
    SELECT * INTO v_room FROM public.classroom_rooms WHERE id = p_room_id;
    IF NOT FOUND THEN RAISE EXCEPTION 'ROOM_NOT_FOUND'; END IF;
    IF v_room.closed_at IS NOT NULL THEN RAISE EXCEPTION 'ROOM_CLOSED'; END IF;
  ELSE
    v_name := regexp_replace(btrim(coalesce(p_name, '')), '\s+', ' ', 'g');
    IF char_length(v_name) NOT BETWEEN 1 AND 24 THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;
    v_key := lower(translate(v_name, 'Iİ', 'ıi'));
    PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_key, 2));
    SELECT * INTO v_room FROM public.classroom_rooms WHERE name_key = v_key AND closed_at IS NULL;
    IF NOT FOUND THEN RAISE EXCEPTION 'ROOM_NOT_FOUND'; END IF;
  END IF;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_room.id::text, 1));
  RETURN classroom_private.upsert_member(v_room, v_uid, p_connection_id, p_visible);
END;
$$;

CREATE OR REPLACE FUNCTION public.list_open_rooms()
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_rooms jsonb;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;
  PERFORM classroom_private.close_abandoned_rooms();
  SELECT coalesce(jsonb_agg(jsonb_build_object(
    'roomId', r.id,
    'roomName', r.name,
    'participantCount', (
      SELECT count(*) FROM public.classroom_members m
      WHERE m.room_id = r.id
        AND m.left_at IS NULL
        AND m.last_seen_at >= clock_timestamp() - interval '20 seconds'
    ),
    'createdAt', extract(epoch FROM r.created_at) * 1000
  ) ORDER BY r.created_at DESC, r.id), '[]'::jsonb)
  INTO v_rooms
  FROM public.classroom_rooms r
  WHERE r.closed_at IS NULL;
  RETURN v_rooms;
END;
$$;

REVOKE ALL ON FUNCTION classroom_private.close_abandoned_rooms() FROM PUBLIC, anon, authenticated;

-- Clean up existing abandoned ghost rooms immediately.
SELECT classroom_private.close_abandoned_rooms();

COMMIT;
