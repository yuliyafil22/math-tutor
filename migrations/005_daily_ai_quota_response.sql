-- Preserve the applied migration 004 and every existing counter.
begin;
create function public.tutor_check_daily_ai_quota(p_owner_id uuid)
returns table (allowed boolean)
language sql
volatile
security invoker
set search_path = ''
as $$
    select public.tutor_consume_daily_ai_quota(p_owner_id) as allowed;
$$;
revoke all on function public.tutor_check_daily_ai_quota(uuid) from public, anon, authenticated;
grant execute on function public.tutor_check_daily_ai_quota(uuid) to service_role;
commit;
