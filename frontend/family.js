/* Family session is tab-scoped. Passwords are never stored. */
let familySession = null;
let familyEpoch = 0;
let familyRefresh = null;
const FAMILY_SESSION_KEY = 'mathTutor.adultSession.v1';
const FAMILY_AVATARS = { panda: '🐼', fox: '🦊', cat: '🐱', rocket: '🚀' };

function familyMessage(text) {
    document.getElementById('family-message').textContent = text;
}

function setFamilySession(session) {
    familySession = session;
    try {
        if (session) sessionStorage.setItem(FAMILY_SESSION_KEY, JSON.stringify(session));
        else sessionStorage.removeItem(FAMILY_SESSION_KEY);
    } catch (_) { /* In-memory login still works with disabled browser storage. */ }
}

async function familyRequest(path, { method = 'GET', body, authenticated = true } = {}) {
    const epoch = familyEpoch;
    const send = async () => {
        const headers = { 'Content-Type': 'application/json' };
        if (authenticated) {
            if (!familySession) throw new Error('Войдите в аккаунт взрослого');
            headers.Authorization = `Bearer ${familySession.access_token}`;
        }
        return fetch(`${API_URL}${path}`, {
            method, headers, body: body === undefined ? undefined : JSON.stringify(body),
            cache: 'no-store',
        });
    };
    let response = await send();
    if (response.status === 401 && authenticated && familySession?.refresh_token) {
        if (!familyRefresh) {
            familyRefresh = (async () => {
                const session = await familyRequest('/auth/refresh', {
                    method: 'POST', authenticated: false,
                    body: { refresh_token: familySession.refresh_token },
                });
                if (epoch !== familyEpoch) throw new Error('Аккаунт изменился');
                setFamilySession(session);
            })().finally(() => { familyRefresh = null; });
        }
        try { await familyRefresh; }
        catch (error) {
            if (epoch === familyEpoch) {
                familyEpoch++;
                resetStudent();
                setFamilySession(null);
                showFamilyScreen(false);
            }
            throw error;
        }
        response = await send();
    }
    if (epoch !== familyEpoch) throw new Error('Аккаунт изменился');
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Не удалось выполнить запрос. Проверьте введённые данные');
    }
    return data;
}

async function aiRequest(path, payload) {
    const child = currentStudent;
    const epoch = studentEpoch;
    if (!child) throw new Error('Выбери профиль ученика');
    const data = await familyRequest(path, {method:'POST',body:{...payload,student_id:child.id}});
    if (epoch !== studentEpoch || currentStudent?.id !== child.id) throw new Error('Занятие изменилось');
    return data;
}

function showFamilyScreen(signedIn) {
    document.getElementById('login-overlay').style.display = 'flex';
    document.getElementById('main-app').style.display = 'none';
    document.getElementById('adult-form').hidden = signedIn;
    document.getElementById('children-screen').hidden = !signedIn;
}

async function adultLogin(register = false) {
    const form = document.getElementById('adult-form');
    if (!form.reportValidity()) return;
    const buttons = form.querySelectorAll('button');
    buttons.forEach(button => { button.disabled = true; });
    familyMessage(register ? 'Создаём аккаунт…' : 'Входим…');
    try {
        const data = await familyRequest(register ? '/auth/register' : '/auth/login', {
            method: 'POST', authenticated: false,
            body: {
                email: document.getElementById('adult-email').value.trim(),
                password: document.getElementById('adult-password').value,
            },
        });
        document.getElementById('adult-password').value = '';
        if (data.confirmation_required) {
            familyMessage(data.message);
            return;
        }
        familyEpoch++;
        setFamilySession(data);
        showFamilyScreen(true);
        await loadChildren();
    } catch (error) { familyMessage(error.message); }
    finally { buttons.forEach(button => { button.disabled = false; }); }
}

async function loadChildren() {
    const data = await familyRequest('/profiles');
    const list = document.getElementById('children-list');
    list.replaceChildren();
    data.profiles.forEach(child => {
        const button = document.createElement('button');
        button.type = 'button';
        // Text only: identical names are allowed; ID is the actual identity.
        button.textContent = `${FAMILY_AVATARS[child.avatar] || '🐼'} ${child.display_name} · ${child.grade} класс · ${child.id.slice(0, 8)}`;
        button.onclick = () => selectChild(child);
        list.appendChild(button);
    });
    familyMessage(data.profiles.length ? 'Выберите, кто будет заниматься' : 'Добавьте первого ученика');
}

async function createChild(event) {
    event.preventDefault();
    const form = document.getElementById('child-form');
    if (!form.reportValidity()) return;
    const button = form.querySelector('button');
    button.disabled = true;
    try {
        await familyRequest('/profiles', { method: 'POST', body: {
            display_name: document.getElementById('child-name').value.trim(),
            avatar: document.getElementById('child-avatar').value,
            grade: Number(document.getElementById('child-grade').value),
        }});
        form.reset();
        await loadChildren();
    } catch (error) { familyMessage(error.message); }
    finally { button.disabled = false; }
}

function confirmLeaveStudent() {
    return !(testMode || isGeneratingTest || isSavingResult) ||
        window.confirm('Тест или сохранение ещё не завершены. Сменить профиль и закрыть текущее занятие?');
}

function resetStudent() {
    studentEpoch++;
    currentStudent = null;
    currentTopic = null;
    if (typeof clearExerciseHistory === 'function') clearExerciseHistory();
    currentExplanation = '';
    isOpeningTopic = false;
    lessonReady = false;
    isReexplaining = false;
    document.getElementById('reexplain-btn').disabled = true;
    document.getElementById('reexplain-btn').textContent = '🔄 Объяснить иначе';
    currentTests = [];
    userAnswers = [];
    studentProgress = {};
    topicStates = {};
    topics = [];
    availableTopics = [];
    testMode = false;
    isGeneratingTest = false;
    isSavingResult = false;
    currentDifficulty = 'medium';
    syncDifficultyButtons();
    if (typeof cancelVoiceInput === 'function') cancelVoiceInput();
    else if (recognition) { try { recognition.abort(); } catch (_) {} }
    stopSpeech();
    topicSpeechControls.clear();
    isListening = false;
    document.getElementById('sticky-panel').style.display = 'none';
    document.getElementById('test-panel').style.display = 'none';
    document.getElementById('exercises-bar').style.display = 'none';
    document.getElementById('exercises-bar').replaceChildren();
    document.getElementById('test-area').replaceChildren();
    document.getElementById('topics-list').replaceChildren();
    document.getElementById('chat-messages').replaceChildren(document.getElementById('test-panel'));
    if (typeof journalReady !== 'undefined') {journalReady = false; activeTestEntry = null; activeTestScope = null; activeTestSaved = false; activeDraftSignature = null;}
    document.getElementById('question-input').value = '';
    document.getElementById('current-topic-title').textContent = 'Выберите тему';
    const start = document.getElementById('start-test-btn');
    start.disabled = false;
    start.textContent = '📝 Пройти тест';
    document.getElementById('voice-input-btn').classList.remove('voice-active');
    document.getElementById('voice-input-btn').textContent = '🎤 Спросить голосом';
    updateSpeechButton(false);
    if (typeof syncTutorAvatar === 'function') syncTutorAvatar();
    syncLessonControls();
    document.querySelector('.progress-stats')?.remove();
}

async function selectChild(child) {
    resetStudent();
    const epoch = studentEpoch;
    currentStudent = child;
    materialGrade = [1, 2, 3, 4, 5].includes(child.grade) ? child.grade : 5;
    document.getElementById('material-grade').value = String(materialGrade);
    document.getElementById('user-name-display').textContent =
        `Сейчас занимается: ${FAMILY_AVATARS[child.avatar] || '🐼'} ${child.display_name}`;
    familyMessage('Загружаем прогресс…');
    try {
        await loadStudentProgress();
        if (epoch !== studentEpoch) return;
        await loadTopics();
        if (epoch !== studentEpoch) return;
        document.getElementById('login-overlay').style.display = 'none';
        document.getElementById('main-app').style.display = 'flex';
        addMessage('system', 'Выбери тему слева, чтобы продолжить занятия.');
    } catch (error) {
        if (epoch === studentEpoch) familyMessage(error.message);
    }
}

async function switchChild() {
    if (!confirmLeaveStudent()) return;
    resetStudent();
    showFamilyScreen(true);
    try { await loadChildren(); }
    catch (error) { familyMessage(error.message); }
}

function selectMaterialGrade(value) {
    const grade = Number(value);
    const selector = document.getElementById('material-grade');
    if (!currentStudent || ![1, 2, 3, 4, 5].includes(grade) || grade === materialGrade) {
        selector.value = String(materialGrade);
        return;
    }
    if ((testMode || isGeneratingTest || isSavingResult) &&
        !window.confirm('Тест или сохранение не завершены. Переключить материалы и закрыть текущее занятие?')) {
        selector.value = String(materialGrade);
        return;
    }
    // Invalidate old lesson responses while keeping this child's full progress.
    const child = currentStudent;
    const progress = studentProgress;
    const states = topicStates;
    const loaded = availableTopics;
    resetStudent();
    currentStudent = child;
    studentProgress = progress;
    topicStates = states;
    availableTopics = loaded;
    materialGrade = grade;
    selector.value = String(grade);
    topics = availableTopics.filter(topic => topic.class_num === grade);
    renderTopics();
    updateStats();
    addMessage('system', `Открыты материалы ${grade} класса. Выбери тему слева.`);
}

async function logout() {
    if (!confirmLeaveStudent()) return;
    let message = 'Вы вышли из аккаунта';
    try { if (familySession) await familyRequest('/auth/logout', {method: 'POST'}); }
    catch (_) { message = 'Сессия на этом устройстве очищена. Сервер не подтвердил выход'; }
    familyEpoch++;
    resetStudent();
    setFamilySession(null);
    document.getElementById('adult-password').value = '';
    showFamilyScreen(false);
    familyMessage(message);
}

async function loadStudentProgress() {
    const child = currentStudent;
    const epoch = studentEpoch;
    const data = await familyRequest(`/get-progress?student_id=${encodeURIComponent(child.id)}`);
    if (epoch !== studentEpoch) return;
    studentProgress = data.progress;
    topicStates = data.topic_states || {};
}

async function saveProgressToDB(topicId, score, child, epoch) {
    const data = await familyRequest('/save-progress', {method: 'POST', body: {
        student_id: child.id, topic_id: topicId, score,
    }});
    if (!data.success) throw new Error('Прогресс не сохранён');
    if (epoch === studentEpoch) {
        studentProgress[topicId] = {completed: true, score: data.score};
        renderTopics();
        updateStats();
    }
}

async function saveTestHistory(topicId, testHash, score, totalQuestions, answers, child) {
    const data = await familyRequest('/save-test-history', {method: 'POST', body: {
        student_id: child.id, topic_id: topicId, test_hash: testHash,
        score, total_questions: totalQuestions, answers,
    }});
    if (!data.success) throw new Error('История не сохранена');
    recordTopicState(child.id,topicId,'test',{state:'completed',score});
}

async function initFamily() {
    try {
        const stored = JSON.parse(sessionStorage.getItem(FAMILY_SESSION_KEY) || 'null');
        if (stored?.access_token && stored?.refresh_token) familySession = stored;
        showFamilyScreen(Boolean(familySession));
        if (familySession) await loadChildren();
    } catch (error) { familyMessage(error.message || 'Войдите в аккаунт взрослого'); }
}
initFamily();

