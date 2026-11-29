alter table public.institutional_leads
  drop constraint if exists institutional_leads_source_feature_check;
alter table public.institutional_leads
  add constraint institutional_leads_source_feature_check
    check (source_feature in ('welcome', 'profile', 'classroom_manage', 'canvas', 'course_analytics')),
  add column if not exists billing_period text null check (billing_period is null or billing_period in ('monthly', 'education_term')),
  add column if not exists student_tier text null check (student_tier is null or student_tier in ('up_to_15', 'up_to_50', 'up_to_150', 'over_150'));

drop function if exists public.submit_institutional_lead(text, text, text);
create or replace function public.submit_institutional_lead(
  p_org_name text, p_contact text, p_source_feature text default 'profile',
  p_billing_period text default null, p_student_tier text default null
) returns boolean language plpgsql security definer set search_path = public as $$
begin
  if p_source_feature is null or p_source_feature not in ('welcome', 'profile', 'classroom_manage', 'canvas', 'course_analytics') then
    raise exception 'Invalid source feature';
  end if;
  if p_billing_period is not null and p_billing_period not in ('monthly', 'education_term') then
    raise exception 'Invalid billing period';
  end if;
  if p_student_tier is not null and p_student_tier not in ('up_to_15', 'up_to_50', 'up_to_150', 'over_150') then
    raise exception 'Invalid student tier';
  end if;
  insert into public.institutional_leads (user_id, organization_name, contact_phone, source_feature, billing_period, student_tier)
  values (auth.uid(), btrim(p_org_name), btrim(p_contact), p_source_feature, p_billing_period, p_student_tier);
  return true;
end;
$$;
revoke all on function public.submit_institutional_lead(text, text, text, text, text) from public;
grant execute on function public.submit_institutional_lead(text, text, text, text, text) to anon, authenticated;
