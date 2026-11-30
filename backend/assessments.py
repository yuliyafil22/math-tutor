"""Section checks use ordinary topic IDs for isolated progress and history."""
from fastapi import HTTPException


def assessment_members(db, execute, topic, student_id):
    ids = topic.get('prerequisite_topic_ids')
    if not isinstance(ids,list) or not ids or len(ids)>20:
        raise HTTPException(503,'Не настроен состав контрольной работы')
    members=execute(db.table('topics').select('id,title,class').in_('id',ids))
    by_id={row['id']:row for row in members}
    if set(by_id)!=set(ids) or any(by_id[i].get('class')!=5 for i in ids):
        raise HTTPException(503,'Не удалось проверить состав контрольной работы')
    progress=execute(db.table('student_progress').select('topic_id,score,completed').eq('student_id',str(student_id)).in_('topic_id',ids))
    passed={p['topic_id'] for p in progress if p.get('completed') is True and (p.get('score') or 0)>=80}
    if set(ids)-passed:
        raise HTTPException(403,'Сначала освой все темы этого раздела: результат каждой должен быть не ниже 80%')
    return [{'id':i,'title':by_id[i]['title']} for i in ids]
