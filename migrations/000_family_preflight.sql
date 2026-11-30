-- READ ONLY. Inspect structure only: no child names, emails or answers are read.
select table_name, column_name, data_type, is_nullable, column_default, is_identity
from information_schema.columns
where table_schema = 'public' and table_name in ('topics', 'student_progress')
order by table_name, ordinal_position;

select c.conname as constraint_name, c.contype as constraint_type,
       pg_get_constraintdef(c.oid) as definition
from pg_constraint c
where c.conrelid = 'public.student_progress'::regclass
order by c.conname;

select indexname, indexdef from pg_indexes
where schemaname = 'public' and tablename = 'student_progress';

select policyname, permissive, roles, cmd, qual, with_check from pg_policies
where schemaname = 'public' and tablename = 'student_progress';

select t.tgname as trigger_name, pg_get_triggerdef(t.oid) as definition
from pg_trigger t
where t.tgrelid = 'public.student_progress'::regclass and not t.tgisinternal;

select relrowsecurity as rls_enabled from pg_class
where oid = 'public.student_progress'::regclass;

select to_regclass('public.tutor_profiles') as profiles_table,
       to_regclass('public.tutor_progress') as earlier_duplicate_progress_table,
       to_regclass('public.tutor_test_history') as new_history_table;
