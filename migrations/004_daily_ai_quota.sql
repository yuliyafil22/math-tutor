-- Additive migration: no changes to lessons, profiles or progress.
-- Apply before deploying the backend that calls this RPC.
begin;

create table public.tutor_ai_daily_usage (
    owner_id uuid not null references auth.users(id) on delete cascade,
    usage_day date not null,
    request_count integer not null check (request_count between 1 and 100),
    primary key (owner_id, usage_day)
);
alter table public.tutor_ai_daily_usage enable row level security;
revoke all on public.tutor_ai_daily_usage from public, anon, authenticated;
grant select, insert, update on public.tutor_ai_daily_usage to service_role;

-- The server has already verified the adult and child ownership.
-- Caller cannot select the date or limit; only service_role can execute.
create function public.tutor_consume_daily_ai_quota(p_owner_id uuid)
returns boolean
language plpgsql
security invoker
set search_path = ''
as $$
begin
    insert into public.tutor_ai_daily_usage as usage
        (owner_id, usage_day, request_count)
    values (p_owner_id, (current_timestamp at time zone 'Asia/Qyzylorda')::date, 1)
    on conflict (owner_id, usage_day) do update
        set request_count = usage.request_count + 1
        where usage.request_count < 100;
    -- PostgreSQL locks the conflicting row: concurrent requests share one counter.
    return found;
end;
$$;
revoke all on function public.tutor_consume_daily_ai_quota(uuid) from public, anon, authenticated;
grant execute on function public.tutor_consume_daily_ai_quota(uuid) to service_role;

commit;
