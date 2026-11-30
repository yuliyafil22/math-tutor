// One recognition session belongs to one child/topic. Nothing is sent automatically.
let voiceSession = null;

function voiceStatus(text = '') {
    const status = document.getElementById('voice-input-status');
    status.textContent = text; status.hidden = !text;
}

function updateVoiceInputUI() {
    const button = document.getElementById('voice-input-btn');
    button.textContent = voiceSession?.stopping ? '⏳ Завершаем запись…' : isListening ? '⏹ Закончить запись' : '🎤 Спросить голосом';
    button.disabled = Boolean(voiceSession?.stopping);
    button.classList.toggle('voice-active', isListening);
    button.setAttribute('aria-pressed', String(isListening));
    document.getElementById('question-input').readOnly = isListening;
    document.getElementById('send-question-btn').disabled = isListening;
    if (typeof syncTutorAvatar === 'function') syncTutorAvatar();
}

function clearVoiceTimers(session) {
    for (const timer of session.timers) clearTimeout(timer);
}

function finishVoiceSession(session) {
    if (voiceSession !== session) return;
    clearVoiceTimers(session);
    voiceSession = null; recognition = null; isListening = false;
    updateVoiceInputUI();
    voiceStatus(session.error || (session.heard.trim()
        ? 'Запись завершена. Проверь вопрос и нажми «Отправить».'
        : 'Не удалось услышать вопрос. Попробуй ещё раз.'));
}

function cancelVoiceInput() {
    const session = voiceSession;
    voiceSession = null;
    const previous = recognition; recognition = null; isListening = false;
    if (session) clearVoiceTimers(session);
    // Invalidated first: late abort/result events cannot edit the next topic.
    if (previous) try { previous.abort(); } catch (_) {}
    voiceStatus(); updateVoiceInputUI();
}

function initSpeechRecognition() {
    return Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

function toggleVoiceInput() {
    if (voiceSession) { stopVoiceInput(); return; }
    if (!currentStudent || !currentTopic || isOpeningTopic) return;
    if (testMode || isGeneratingTest) {
        voiceStatus('Закончи тест, чтобы задать вопрос тьютору.'); return;
    }
    startVoiceInput();
}

function startVoiceInput() {
    if (voiceSession) return;
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
        voiceStatus('Голосовой ввод не поддерживается в этом браузере. Можно напечатать вопрос.'); return;
    }
    stopSpeech();
    const input = document.getElementById('question-input');
    const session = {epoch:studentEpoch, child:currentStudent?.id, topic:currentTopic?.id,
        base:input.value.trim(), heard:'', stopping:false, error:'', timers:[]};
    const valid = () => voiceSession === session && studentEpoch === session.epoch &&
        currentStudent?.id === session.child && currentTopic?.id === session.topic;
    try {
        const engine = new Recognition();
        recognition = engine; voiceSession = session; isListening = true;
        engine.lang = 'ru-RU'; engine.continuous = true; engine.interimResults = true;
        engine.onstart = () => {
            if (valid() && !session.stopping) voiceStatus('Слушаю тебя. Говори спокойно, можно делать паузы.');
        };
        engine.onresult = event => {
            if (!valid()) return;
            // Results are cumulative; rebuild, rather than appending repeated interim words.
            session.heard = Array.from(event.results).map(result => result[0]?.transcript || '').join(' ').trim();
            input.value = [session.base, session.heard].filter(Boolean).join(' ');
        };
        engine.onerror = event => {
            if (!valid()) return;
            session.error = ['not-allowed','service-not-allowed'].includes(event.error)
                ? 'Нет доступа к микрофону. Разреши его в настройках браузера или напечатай вопрос.'
                : event.error === 'no-speech' ? 'Не удалось услышать вопрос. Попробуй ещё раз.'
                : 'Запись прервалась. Распознанный текст остался в поле — проверь его.';
            finishVoiceSession(session);
            try { engine.abort(); } catch (_) {}
        };
        engine.onend = () => { if (valid()) finishVoiceSession(session); };
        voiceStatus('Подключаем микрофон…'); updateVoiceInputUI();
        engine.start();
        // Avoid an indefinitely red button if a browser never reports no-speech/end.
        session.timers.push(setTimeout(() => { if (valid() && !session.heard.trim()) stopVoiceInput(); }, 20000));
        session.timers.push(setTimeout(() => { if (valid()) stopVoiceInput(); }, 120000));
    } catch (_) {
        if (voiceSession === session) {
            session.error = 'Не удалось включить микрофон. Попробуй ещё раз или напечатай вопрос.';
            const engine = recognition;
            finishVoiceSession(session);
            if (engine) try { engine.abort(); } catch (_) {}
        } else voiceStatus('Не удалось включить микрофон. Можно напечатать вопрос.');
    }
}

function stopVoiceInput() {
    const session = voiceSession;
    if (!session || session.stopping) return;
    session.stopping = true;
    clearVoiceTimers(session);
    updateVoiceInputUI();
    voiceStatus('Завершаем запись…');
    const engine = recognition;
    // stop() may deliver a final transcript before end; keep its callbacks valid.
    session.timers.push(setTimeout(() => {
        if (voiceSession !== session) return;
        finishVoiceSession(session);
        try { engine.abort(); } catch (_) {}
    }, 4000));
    try { engine.stop(); } catch (_) {
        finishVoiceSession(session);
        try { engine.abort(); } catch (_) {}
    }
}
