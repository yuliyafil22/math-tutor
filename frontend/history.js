// A child's topic journal. No HTML from storage is trusted.
let journalReady = false;
let journalRestoring = false;
let activeTestEntry = null;
let activeTestScope = null;
let activeTestSaved = false;
let activeDraftSignature = null;

function testBelongsToCurrentTopic() {
    return activeTestScope?.student_id === currentStudent?.id && activeTestScope?.topic_id === currentTopic?.id;
}

function resetActiveTest() {
    activeTestEntry = null; activeTestScope = null; activeTestSaved = false; activeDraftSignature = null;
    currentTests = []; userAnswers = []; testMode = false;
    document.getElementById('test-area').replaceChildren();
    document.getElementById('test-panel').style.display = 'none';
    document.getElementById('start-test-btn').textContent = startTestLabel();
}
let journalPending = 0;
let journalQueue = Promise.resolve();
const journalFailed = new Map();
const journalVersions = new Map();

function journalId() { return crypto.randomUUID(); }

function journalSave(kind, payload, id = journalId()) {
    if (!journalReady || journalRestoring || !currentStudent || !currentTopic) return;
    const body = {student_id: currentStudent.id, topic_id: currentTopic.id, id, kind, payload};
    // Freeze this event before the child switches topics or changes an answer.
    const frozen = JSON.parse(JSON.stringify(body));
    const key = `${frozen.student_id}:${frozen.topic_id}:${frozen.id}`;
    const version = (journalVersions.get(key) || 0) + 1;
    journalVersions.set(key, version);
    const epoch = studentEpoch;
    journalPending++;
    journalQueue = journalQueue.then(async () => {
        try {
            const data = await familyRequest('/lesson-entries', {method:'POST', body:frozen});
            if (!data.success) throw new Error('Не сохранено');
            recordTopicState(frozen.student_id,frozen.topic_id,frozen.kind,frozen.payload);
            journalFailed.delete(`${frozen.student_id}:${frozen.topic_id}:${frozen.id}`);
        } catch (_) {
            journalFailed.set(`${frozen.student_id}:${frozen.topic_id}:${frozen.id}`, frozen);
            if (epoch !== studentEpoch) return;
            const status = addMessage('system', 'Эта запись пока не сохранена. Проверь соединение и нажми «Повторить сохранение».');
            const retry = document.createElement('button');
            retry.className = 'btn btn-secondary'; retry.textContent = 'Повторить сохранение';
            retry.onclick = () => {
                if (epoch !== studentEpoch) return;
                if (journalVersions.get(key) !== version) {
                    status.textContent = 'Эта запись уже обновлена.'; return;
                }
                journalSave(frozen.kind, frozen.payload, frozen.id);
                status.textContent = 'Повторное сохранение отправлено.';
            };
            status.appendChild(retry);
        } finally { journalPending--; }
    });
    return id;
}

function journalMessage(sender, text, result, metadata = null) {
    if (journalRestoring || result || sender === 'system') return;
    const kind = sender === 'user' ? 'question' : metadata?.exercise_number ? 'answer' : text === currentExplanation ? 'explanation' : 'answer';
    if (kind === 'explanation') recordTopicState(currentStudent.id,currentTopic.id,kind,{text});
    journalSave(kind, {...(metadata || {}),text});
}

function journalBlock(content, label, open = true) {
    const row = content.parentElement;
    const details = document.createElement('details');
    details.className = 'lesson-entry'; details.open = open;
    const summary = document.createElement('summary'); summary.textContent = label;
    row.replaceChildren(details); details.appendChild(summary); details.appendChild(content);
}

function readTestAnswers() {
    return currentTests.map((q,i) => q.options
        ? document.querySelector(`input[name="q${i}"]:checked`)?.value ?? ''
        : document.getElementById(`answer-${i}`)?.value ?? '');
}

function testHasAnswers(answers = readTestAnswers()) {
    return answers.some(answer => String(answer ?? '').trim() !== '');
}

function journalDraft() {
    if (!journalReady || !testMode || !activeTestEntry) return;
    if (!testBelongsToCurrentTopic()) return;
    const answers = readTestAnswers();
    const hasAnswers = testHasAnswers(answers);
    const signature = JSON.stringify(answers);
    if (signature === activeDraftSignature) return hasAnswers;
    if (hasAnswers || activeTestSaved) {
        journalSave('test', {state:hasAnswers ? 'draft' : 'cancelled', scope:activeTestScope, questions:currentTests, answers, difficulty:currentDifficulty}, activeTestEntry);
    }
    activeTestSaved = hasAnswers;
    activeDraftSignature = signature;
    return hasAnswers;
}

async function loadJournal(topic, epoch) {
    if (epoch !== studentEpoch || currentTopic?.id !== topic.id) return true;
    resetActiveTest();
    journalReady = false;
    await journalQueue;
    if (epoch !== studentEpoch) return true;
    for (const [key, body] of journalFailed) {
        if (body.student_id !== currentStudent.id || body.topic_id !== topic.id) continue;
        const data = await familyRequest('/lesson-entries', {method:'POST', body});
        if (!data.success) throw new Error('Не сохранено');
        journalFailed.delete(key);
    }
    let entries = [], offset = 0;
    for (;;) {
        const data = await familyRequest(`/lesson-entries?student_id=${encodeURIComponent(currentStudent.id)}&topic_id=${topic.id}&offset=${offset}`);
        if (epoch !== studentEpoch) return true;
        if (!Array.isArray(data.entries)) throw new Error('История недоступна');
        entries.push(...data.entries);
        if (data.entries.length < 100) break;
        offset += 100;
    }
    // Older attempts already exist in tutor_test_history. Their explanations cannot be reconstructed.
    offset = 0;
    const recordedIds = new Set(entries.map(e => e.id));
    for (;;) {
        const data = await familyRequest(`/test-history?student_id=${encodeURIComponent(currentStudent.id)}&topic_id=${topic.id}&offset=${offset}`);
        if (epoch !== studentEpoch) return true;
        if (!Array.isArray(data.entries)) throw new Error('История тестов недоступна');
        for (const row of data.entries) {
            if (!Array.isArray(row.answers) || !row.answers.length) continue;
            if (recordedIds.has(row.answers[0].lesson_entry_id)) continue;
            entries.push({id:row.id,kind:'test',created_at:row.created_at,payload:{state:'completed',score:row.score,
                answers:row.answers,questions:row.answers.map(a => ({number_line:a.number_line,task_kind:a.task_kind,text:a.question,correct:a.correctAnswer,correct_format:a.correct_format,options:a.options || null}))}});
        }
        if (data.entries.length < 100) break;
        offset += 100;
    }
    entries.sort((a,b) => String(a.created_at).localeCompare(String(b.created_at)) || String(a.id).localeCompare(String(b.id)));
    journalRestoring = true;
    try {
        const explanations = entries.filter(e => e.kind === 'explanation' && typeof e.payload?.text === 'string');
        currentExplanation = explanations.at(-1)?.payload.text || '';
        let legacyExercise = null;
        for (const entry of entries) {
            const p = entry.payload;
            if (!p || typeof p !== 'object') continue;
            // Older entries rely on the server's child/topic filter. New entries also carry an explicit scope.
            if (entry.kind === 'test' && p.scope && (p.scope.student_id !== currentStudent.id || p.scope.topic_id !== topic.id)) continue;
            if (entry.kind === 'test' && Array.isArray(p.questions)) rememberTestQuestions(topic.id, p.questions);
            recordTopicState(currentStudent.id,topic.id,entry.kind,p,false);
            const date = new Date(entry.created_at).toLocaleString('ru-RU');
            if (entry.kind === 'test' && Array.isArray(p.questions) && p.questions.length > 0 && p.questions.length <= 20) {
                if (p.state === 'completed' && Array.isArray(p.answers) && p.answers.length === p.questions.length) {
                    const content = addMessage('bot', renderTestResults(p.questions, p.answers), false, true);
                    journalBlock(content, `${topic.assessment_section ? 'Контрольная работа' : 'Тест'} · ${p.score}% · ${date}`, false);
                } else if (p.state === 'draft' && Array.isArray(p.answers) && testHasAnswers(p.answers)) {
                    currentTests = p.questions; currentDifficulty = p.difficulty === 'hard' ? 'hard' : 'medium';
                    testMode = true; activeTestEntry = entry.id;
                    activeTestScope = {student_id:currentStudent.id, topic_id:topic.id};
                    activeTestSaved = true; activeDraftSignature = JSON.stringify(p.answers);
                    displayTest();
                    (p.answers || []).forEach((answer,i) => {
                        if (currentTests[i]?.options) {
                            document.querySelectorAll(`input[name="q${i}"]`).forEach(input => {input.checked = input.value === answer;});
                        } else { const input = document.getElementById(`answer-${i}`); if (input) input.value = answer; }
                    });
                }
            } else if (typeof p.text === 'string') {
                let exercise = p.exercise_number ? p : null;
                if (typeof exactExerciseQuestion === 'function') {
                    if (entry.kind === 'question') {
                        const number = p.exercise_number || exactExerciseQuestion(p.text);
                        legacyExercise = number ? {exercise_number:number,ambiguous:Boolean(legacyExercise)} : null;
                        if (number) exercise = {exercise_number:number};
                    } else if (entry.kind === 'answer') {
                        if (p.exercise_solution !== false && !exercise && legacyExercise && !legacyExercise.ambiguous) exercise = legacyExercise;
                        legacyExercise = null;
                    } else legacyExercise = null;
                }
                if (exercise && typeof exerciseSolutions !== 'undefined' && exerciseSolutions.has(exerciseKey(exercise.exercise_number))) continue;
                const content = addMessage(entry.kind === 'question' ? 'user' : 'bot', p.text);
                if (exercise && entry.kind === 'answer') registerExerciseSolution(exercise,content,p.text);
                journalBlock(content, `${entry.kind === 'explanation' ? (topic.assessment_section ? 'Как пройти контрольную' : 'Объяснение') : entry.kind === 'question' ? 'Твой вопрос' : 'Ответ тьютора'} · ${date}`, entry.id === explanations.at(-1)?.id);
                if (exercise) {
                    const summary = content.closest?.('details')?.querySelector('summary');
                    if (summary) summary.textContent = `Задача №${exercise.exercise_number} · ${entry.kind === 'answer' ? 'Разбор решения' : 'Твой вопрос'} · ${date}`;
                }
            }
        }
        document.getElementById('reexplain-btn').disabled = !currentExplanation;
    } finally {
        journalRestoring = false; journalReady = true;
        lessonReady = Boolean(currentExplanation || testMode);
        renderTopics();
        syncLessonControls();
    }
    return Boolean(currentExplanation);
}

document.getElementById('test-area').addEventListener('change', journalDraft);
document.getElementById('test-area').addEventListener('input', journalDraft);
window.addEventListener('beforeunload', event => {
    if (!journalPending && !journalFailed.size) return;
    event.preventDefault(); event.returnValue = '';
});
