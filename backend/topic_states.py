"""Read-only aggregation of existing child-scoped records."""
def summarize_topic_states(entries, attempts):
    states = {}
    for row in entries:
        topic_id = row['topic_id']
        payload = row.get('payload') or row
        scope = payload.get('scope')
        if row.get('kind') == 'test' and scope and (scope.get('topic_id') != topic_id or scope.get('student_id') != row.get('student_id')):
            continue
        state = states.setdefault(topic_id, {'started':False, 'best_score':None, 'draft':False})
        if row.get('kind') == 'explanation':
            state['started'] = True
        if row.get('kind') == 'test':
            status = payload.get('state')
            if status == 'draft' and any(a is not None and str(a).strip() for a in payload.get('answers') or []):
                state['draft'] = True
                state['started'] = True
            if status == 'completed':
                score = payload.get('score')
                if isinstance(score,int) and not isinstance(score,bool) and 0 <= score <= 100:
                    state['best_score'] = max(state['best_score'] or 0,score)
                    state['started'] = True
    for row in attempts:
        state = states.setdefault(row['topic_id'], {'started':False, 'best_score':None, 'draft':False})
        score = row.get('score')
        if isinstance(score,int) and not isinstance(score,bool) and 0 <= score <= 100:
            state['best_score'] = max(state['best_score'] or 0,score)
            state['started'] = True
    return states
