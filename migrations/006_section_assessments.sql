-- Section checkpoints for the currently loaded 28 grade-5 topics.
-- Existing topic IDs, order_num, content and progress are preserved.
begin;
do $$
begin
    if (select count(*) from public.topics where class=5 and id between 102 and 129) <> 28
       or not exists(select 1 from public.topics where id=110 and class=5 and title='Последовательность натуральных чисел')
       or not exists(select 1 from public.topics where id=116 and class=5 and title='НОД и НОК')
       or not exists(select 1 from public.topics where id=121 and class=5 and title='Обыкновенные дроби на координатном луче')
       or not exists(select 1 from public.topics where id=129 and class=5 and title='Действия с дробями, нулем и натуральными числами') then
        raise exception 'Grade-5 topic list differs from reviewed snapshot; review mapping first';
    end if;
    if exists(select 1 from public.topics where id between 900001 and 900004) then
        raise exception 'Checkpoint IDs already exist; do not rerun migration';
    end if;
end;
$$;
alter table public.topics add column assessment_section text,
    add column prerequisite_topic_ids integer[];

insert into public.topics (id,class,title,description,order_num,assessment_section,prerequisite_topic_ids) values
(900001,5,'Контрольная №1: Натуральные числа и нуль','Обязательный срез по разделу: 10 заданий, прохождение от 80%.',9,'natural',array[102,103,104,105,106,107,108,109,110]),
(900002,5,'Контрольная №2: Делимость натуральных чисел','Обязательный срез по разделу: 10 заданий, прохождение от 80%.',15,'divisibility',array[111,112,113,114,115,116]),
(900003,5,'Контрольная №3: Обыкновенные дроби','Обязательный срез по разделу: 10 заданий, прохождение от 80%.',20,'fractions',array[117,118,119,120,121]),
(900004,5,'Контрольная №4: Действия над обыкновенными дробями','Обязательный срез по разделу: 10 заданий, прохождение от 80%.',28,'fraction_operations',array[122,123,124,125,126,127,128,129]);
commit;
