// Fixed local artwork; no model/user content is interpolated into the markup.
function createTutorAvatar(state = 'idle') {
    const avatar = document.createElement('span');
    avatar.className = 'pixel-tutor';
    avatar.dataset.state = state;
    avatar.setAttribute('aria-hidden', 'true');
    avatar.innerHTML = '<span class="pt-art"><span class="pt-antenna"></span><span class="pt-face"><span class="pt-eyes"><i></i><i></i></span><span class="pt-mouth"></span></span><span class="pt-waves pt-left"><i></i><i></i><i></i></span><span class="pt-waves pt-right"><i></i><i></i><i></i></span><span class="pt-dots"><i></i><i></i><i></i></span></span>';
    return avatar;
}

function decorateTutorMessage(content, state = 'idle', label = 'AI-тьютор', topicSpeech = false) {
    const header = document.createElement('span');
    header.className = 'tutor-message-header';
    const avatar = createTutorAvatar(state);
    if (topicSpeech) avatar.classList.add('tutor-topic-avatar');
    header.appendChild(avatar);
    const name = document.createElement('span'); name.textContent = label;
    header.appendChild(name);
    content.prepend(header);
}

function syncTutorAvatar() {
    const header = document.getElementById('tutor-avatar-host');
    let state = 'idle';
    if (isListening) state = 'listen';
    else if (speechState === 'playing') state = 'explain';
    else if (isOpeningTopic || isReexplaining || isGeneratingTest || document.querySelector('.tutor-thinking')) state = 'think';
    if (header) {
        header.dataset.state = state;
        header.setAttribute('aria-label', {idle:'AI-тьютор',listen:'Тьютор слушает',explain:'Тьютор озвучивает тему',think:'Тьютор думает'}[state]);
        const avatar = header.querySelector('.pixel-tutor');
        if (avatar) avatar.dataset.state = state;
    }
    document.querySelectorAll('.tutor-topic-avatar').forEach(avatar => {
        avatar.dataset.state = speechState === 'playing' ? 'explain' : 'idle';
    });
}

function initTutorAvatar() {
    const host = document.getElementById('tutor-avatar-host');
    if (host) host.appendChild(createTutorAvatar());
    const brand = document.getElementById('tutor-brand-avatar');
    if (brand) brand.appendChild(createTutorAvatar());
    syncTutorAvatar();
}
