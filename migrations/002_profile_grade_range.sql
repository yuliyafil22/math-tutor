-- Apply once, after 001_family_profiles.sql. Does not change any existing profile.
begin;
alter table public.tutor_profiles
    drop constraint tutor_profiles_grade_check;
alter table public.tutor_profiles
    add constraint tutor_profiles_grade_check check (grade between 1 and 5);
-- Keep grade 5 as the default for old clients that do not send a grade.
alter table public.tutor_profiles alter column grade set default 5;
commit;
