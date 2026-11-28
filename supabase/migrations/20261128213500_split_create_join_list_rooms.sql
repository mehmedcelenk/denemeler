-- Split classroom entry into explicit create_room, join_room, resume_room, and list_open_rooms RPCs.
BEGIN;

CREATE FUNCTION classroom_private.upsert_member(
  p_room public.classroom_rooms,
  p_uid uuid,
  p_connection_id uuid,
  p_visible boolean
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  v_member public.classroom_members;
  v_old public.classroom_members;
  v_display text;
BEGIN
  IF EXISTS (SELECT 1 FROM public.classroom_rooms WHERE id = p_room.id AND closed_at IS NOT NULL) THEN
    RAISE EXCEPTION 'ROOM_CLOSED';
  END IF;
  FOR v_old IN UPDATE public.classroom_members SET left_at = clock_timestamp(), online = false
      WHERE user_id = p_uid AND room_id <> p_room.id AND left_at IS NULL RETURNING * LOOP
    INSERT INTO public.classroom_events(room_id, user_id, name, kind) VALUES(v_old.room_id, p_uid, v_old.name, 'LEAVE');
  END LOOP;
  PERFORM classroom_private.expire_members(p_room.id);
  SELECT * INTO v_member FROM public.classroom_members WHERE room_id = p_room.id AND user_id = p_uid;
  SELECT left(coalesce(nullif(p.username, ''), nullif(p.display_name, ''), 'Katılımcı'), 80)
    INTO v_display FROM public.user_profiles p WHERE p.id = p_uid;
  v_display := coalesce(v_display, 'Katılımcı');
  IF v_member.user_id IS NULL THEN
    INSERT INTO public.classroom_members(room_id, user_id, connection_id, name, visible)
      VALUES(p_room.id, p_uid, p_connection_id, v_display, p_visible);
    INSERT INTO public.classroom_events(room_id, user_id, name, kind) VALUES(p_room.id, p_uid, v_display, 'JOIN');
  ELSE
    IF v_member.left_at IS NOT NULL OR NOT v_member.online THEN
      INSERT INTO public.classroom_events(room_id, user_id, name, kind)
        VALUES(p_room.id, p_uid, v_display, CASE WHEN v_member.left_at IS NOT NULL THEN 'JOIN' ELSE 'ONLINE' END);
    END IF;
    IF v_member.visible <> p_visible AND p_room.host_id <> p_uid THEN
      INSERT INTO public.classroom_events(room_id, user_id, name, kind)
        VALUES(p_room.id, p_uid, v_display, CASE WHEN p_visible THEN 'RETURN' ELSE 'AWAY' END);
    END IF;
    UPDATE public.classroom_members SET connection_id = p_connection_id, name = v_display, visible = p_visible,
      online = true, left_at = NULL, last_seen_at = clock_timestamp(),
      last_sequence = CASE WHEN connection_id = p_connection_id THEN last_sequence ELSE 0 END
      WHERE room_id = p_room.id AND user_id = p_uid;
  END IF;
  RETURN classroom_private.snapshot(p_room.id, p_uid);
END;
$$;

CREATE FUNCTION classroom_private.assert_connection_slot(p_uid uuid, p_connection_id uuid)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_uid::text, 0));
  IF EXISTS (SELECT 1 FROM public.classroom_members m JOIN public.classroom_rooms r ON r.id = m.room_id
    WHERE m.user_id = p_uid AND m.left_at IS NULL AND r.closed_at IS NULL
      AND m.last_seen_at >= clock_timestamp() - interval '15 seconds' AND m.connection_id <> p_connection_id) THEN
    RAISE EXCEPTION 'CONNECTION_ACTIVE';
  END IF;
END;
$$;

CREATE FUNCTION public.create_room(p_name text, p_connection_id uuid, p_visible boolean)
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
  IF EXISTS (SELECT 1 FROM public.classroom_rooms WHERE name_key = v_key AND closed_at IS NULL) THEN
    RAISE EXCEPTION 'ROOM_EXISTS';
  END IF;
  INSERT INTO public.classroom_rooms(name, name_key, host_id) VALUES(v_name, v_key, v_uid) RETURNING * INTO v_room;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_room.id::text, 1));
  RETURN classroom_private.upsert_member(v_room, v_uid, p_connection_id, p_visible);
END;
$$;

CREATE FUNCTION public.join_room(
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

CREATE FUNCTION public.resume_room(p_room_id uuid, p_connection_id uuid, p_visible boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_room public.classroom_rooms;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;
  IF p_room_id IS NULL OR p_connection_id IS NULL OR p_visible IS NULL THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;
  PERFORM classroom_private.assert_connection_slot(v_uid, p_connection_id);
  SELECT * INTO v_room FROM public.classroom_rooms WHERE id = p_room_id;
  IF NOT FOUND THEN RAISE EXCEPTION 'ROOM_NOT_FOUND'; END IF;
  IF v_room.closed_at IS NOT NULL THEN RAISE EXCEPTION 'ROOM_CLOSED'; END IF;
  IF NOT EXISTS (SELECT 1 FROM public.classroom_members WHERE room_id = p_room_id AND user_id = v_uid) THEN
    RAISE EXCEPTION 'FORBIDDEN';
  END IF;
  PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(v_room.id::text, 1));
  RETURN classroom_private.upsert_member(v_room, v_uid, p_connection_id, p_visible);
END;
$$;

CREATE FUNCTION public.list_open_rooms()
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  v_uid uuid := auth.uid();
  v_rooms jsonb;
BEGIN
  IF v_uid IS NULL THEN RAISE EXCEPTION 'AUTH_REQUIRED'; END IF;
  SELECT coalesce(jsonb_agg(jsonb_build_object(
    'roomId', r.id,
    'roomName', r.name,
    'participantCount', (SELECT count(*) FROM public.classroom_members m WHERE m.room_id = r.id AND m.left_at IS NULL),
    'createdAt', extract(epoch FROM r.created_at) * 1000
  ) ORDER BY r.created_at DESC, r.id), '[]'::jsonb)
  INTO v_rooms
  FROM public.classroom_rooms r
  WHERE r.closed_at IS NULL;
  RETURN v_rooms;
END;
$$;

REVOKE ALL ON FUNCTION public.join_or_create_room(text, uuid, boolean, uuid) FROM PUBLIC, anon, authenticated;
DROP FUNCTION IF EXISTS public.join_or_create_room(text, uuid, boolean, uuid);

REVOKE ALL ON FUNCTION classroom_private.upsert_member(public.classroom_rooms, uuid, uuid, boolean),
  classroom_private.assert_connection_slot(uuid, uuid) FROM PUBLIC, anon, authenticated;

REVOKE ALL ON FUNCTION public.create_room(text, uuid, boolean),
  public.join_room(uuid, text, uuid, boolean),
  public.resume_room(uuid, uuid, boolean),
  public.list_open_rooms() FROM PUBLIC, anon;

GRANT EXECUTE ON FUNCTION public.create_room(text, uuid, boolean),
  public.join_room(uuid, text, uuid, boolean),
  public.resume_room(uuid, uuid, boolean),
  public.list_open_rooms() TO authenticated;

COMMIT;
