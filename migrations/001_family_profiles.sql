-- REVISED, NOT APPLIED: reuse student_progress and preserve every old row.
-- Review 000_family_preflight.sql results first. Apply to a test project first.
begin;

do $$
begin
    if to_regclass('public.student_progress') is null then
        raise exception 'Existing student_progress is required';
    end if;
    if to_regclass('public.tutor_progress') is not null then
        raise exception 'Earlier migration may be applied. Review schema first';
    end if;
    if not exists (
        select 1 from information_schema.columns
        where table_schema = 'public' and table_name = 'student_progress'
          and column_name = 'id' and (column_default is not null or is_identity = 'YES')
    ) then
        raise exception 'student_progress.id requires a verified generated default';
    end if;
end;
$$;

create table public.tutor_profiles (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references auth.users(id) on delete cascade,
    display_name text not null check (length(btrim(display_name)) between 1 and 40),
    avatar text not null default 'panda' check (avatar in ('panda','fox','cat','rocket')),
    grade integer not null default 5 check (grade = 5),
    created_at timestamptz not null default now()
);
create index tutor_profiles_owner_idx on public.tutor_profiles(owner_id);

-- NULL intentionally: historical records stay intact and unassigned.
-- Never auto-match children by display name. No existing rows are updated/deleted.
alter table public.student_progress
    add column student_id uuid references public.tutor_profiles(id) on delete restrict;
create unique index student_progress_profile_topic_uidx
    on public.student_progress(student_id, topic_id) where student_id is not null;

create table public.tutor_test_history (
    id uuid primary key default gen_random_uuid(),
    student_id uuid not null references public.tutor_profiles(id) on delete cascade,
    topic_id integer not null references public.topics(id),
    test_hash text not null check (length(test_hash) between 1 and 500),
    score integer not null check (score between 0 and 100),
    total_questions integer not null check (total_questions between 1 and 20),
    answers jsonb not null check (jsonb_typeof(answers) = 'array'),
    created_at timestamptz not null default now()
);
create index tutor_history_student_idx on public.tutor_test_history(student_id, created_at);

alter table public.tutor_profiles enable row level security;
alter table public.student_progress enable row level security;
alter table public.tutor_test_history enable row level security;

-- Browser clients may read their family's data. All writes go through checked API routes.
revoke all on public.tutor_profiles, public.student_progress, public.tutor_test_history from anon, authenticated;
grant select on public.tutor_profiles, public.student_progress, public.tutor_test_history to authenticated;
grant all on public.tutor_profiles, public.student_progress, public.tutor_test_history to service_role;
do $$
declare progress_sequence text;
begin
    progress_sequence := pg_get_serial_sequence('public.student_progress', 'id');
    if progress_sequence is not null then
        execute format('grant usage, select on sequence %s to service_role', progress_sequence::regclass);
    end if;
end;
$$;
create policy tutor_own_profiles on public.tutor_profiles for select to authenticated
    using (owner_id = (select auth.uid()));
create policy tutor_own_progress on public.student_progress for select to authenticated
    using (exists (select 1 from public.tutor_profiles p
                   where p.id = student_id and p.owner_id = (select auth.uid())));
-- AND-gate prevents any old permissive policies from exposing unrelated families
-- or historical rows with student_id=NULL. Existing policies are not dropped.
create policy tutor_progress_family_gate on public.student_progress
    as restrictive for all to anon, authenticated
    using (exists (select 1 from public.tutor_profiles p
                   where p.id = student_id and p.owner_id = (select auth.uid())))
    with check (exists (select 1 from public.tutor_profiles p
                        where p.id = student_id and p.owner_id = (select auth.uid())));
create policy tutor_own_history on public.tutor_test_history for select to authenticated
    using (exists (select 1 from public.tutor_profiles p
                   where p.id = student_id and p.owner_id = (select auth.uid())));

create function public.tutor_save_progress(
    p_owner_id uuid, p_student_id uuid, p_topic_id integer, p_score integer
) returns setof public.student_progress language plpgsql security invoker
set search_path = public as $$
begin
    if p_score is null or p_score < 80 or p_score > 100 then
        raise exception 'Invalid passing score';
    end if;
    if not exists (select 1 from public.tutor_profiles
                   where id = p_student_id and owner_id = p_owner_id) then
        raise exception 'Profile not found';
    end if;
    -- Opaque marker keeps legacy NOT NULL / UNIQUE(student_name, topic_id)
    -- compatible without identifying new children by their display names.
    -- Other legacy CHECKs and triggers must be reviewed in the preflight.
    return query insert into public.student_progress as progress
        (student_id, student_name, topic_id, score, completed, completed_at)
        values (p_student_id, 'profile:' || p_student_id::text,
                p_topic_id, p_score, true, now())
        on conflict (student_id, topic_id) where student_id is not null do update
        set score = greatest(progress.score, excluded.score), completed = true,
            completed_at = coalesce(progress.completed_at, excluded.completed_at)
        returning *;
end;
$$;
revoke all on function public.tutor_save_progress(uuid, uuid, integer, integer) from public, anon, authenticated;
grant execute on function public.tutor_save_progress(uuid, uuid, integer, integer) to service_role;
commit;
