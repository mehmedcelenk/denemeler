create table public.institutional_leads (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete set null,
  organization_name text not null check (char_length(btrim(organization_name)) between 2 and 100),
  contact_phone text not null check (char_length(btrim(contact_phone)) between 7 and 40),
  source_feature text not null default 'profile' check (source_feature in ('profile', 'classroom_manage', 'canvas', 'course_analytics')),
  created_at timestamptz not null default now()
);
alter table public.institutional_leads enable row level security;
revoke all on public.institutional_leads from public, anon, authenticated;

create function public.submit_institutional_lead(p_org_name text, p_contact text, p_source_feature text default 'profile')
returns boolean language plpgsql security definer set search_path = public as $$
begin
  if p_source_feature is null or p_source_feature not in ('profile', 'classroom_manage', 'canvas', 'course_analytics') then
    raise exception 'Invalid source feature';
  end if;
  insert into public.institutional_leads (user_id, organization_name, contact_phone, source_feature)
  values (auth.uid(), btrim(p_org_name), btrim(p_contact), p_source_feature);
  return true;
end;
$$;
revoke all on function public.submit_institutional_lead(text, text, text) from public;
grant execute on function public.submit_institutional_lead(text, text, text) to anon, authenticated;
