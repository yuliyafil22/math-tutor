-- New storage only. Does not alter or backfill existing results.
begin;
create table public.tutor_lesson_entries (
    student_id uuid not null references public.tutor_profiles(id) on delete cascade,
    topic_id integer not null references public.topics(id),
    id uuid not null,
    kind text not null check (kind in ('explanation','question','answer','test')),
    payload jsonb not null check (jsonb_typeof(payload) = 'object' and octet_length(payload::text) <= 200000),
    created_at timestamptz not null default now(),
    primary key (student_id, topic_id, id)
);
create index tutor_lesson_order on public.tutor_lesson_entries(student_id,topic_id,created_at,id);
alter table public.tutor_lesson_entries enable row level security;
revoke all on public.tutor_lesson_entries from anon, authenticated;
grant select on public.tutor_lesson_entries to authenticated;
grant all on public.tutor_lesson_entries to service_role;
create policy tutor_own_lesson on public.tutor_lesson_entries for select to authenticated
using (exists (select 1 from public.tutor_profiles p where p.id=student_id and p.owner_id=(select auth.uid())));
commit;
