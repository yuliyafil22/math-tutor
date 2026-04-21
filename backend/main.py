<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🐼 Math Tutor — AI-репетитор по математике</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
            display: flex;
            gap: 20px;
            height: calc(100vh - 40px);
        }
        .sidebar {
            width: 320px;
            background: rgba(255,255,255,0.08);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 20px;
            overflow-y: auto;
            border: 1px solid rgba(255,255,255,0.1);
        }
        .sidebar h2 {
            color: white;
            font-size: 1.2rem;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 1px solid rgba(255,255,255,0.2);
        }
        .topic-item {
            padding: 12px 15px;
            margin-bottom: 8px;
            border-radius: 12px;
            cursor: pointer;
            transition: all 0.3s ease;
            background: rgba(255,255,255,0.05);
        }
        .topic-item.completed {
            background: rgba(0,255,157,0.15);
            border-left: 3px solid #00ff9d;
        }
        .topic-item.completed .topic-title { color: #00ff9d; font-weight: bold; }
        .topic-item.locked { opacity: 0.5; cursor: not-allowed; }
        .topic-item.locked .topic-title { color: #888; }
        .topic-item.unlocked { background: rgba(102,126,234,0.2); }
        .topic-item.unlocked .topic-title { color: white; }
        .topic-item:hover:not(.locked) {
            background: rgba(102,126,234,0.4);
            transform: translateX(5px);
        }
        .topic-class { font-size: 0.7rem; color: #888; margin-bottom: 5px; }
        .topic-title { font-size: 0.9rem; }
        .main-area { flex: 1; display: flex; flex-direction: column; gap: 20px; }
        .explanation-area {
            background: rgba(255,255,255,0.08);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 20px;
            border: 1px solid rgba(255,255,255,0.1);
        }
        .explanation-text {
            color: #ddd;
            line-height: 1.6;
            margin-bottom: 20px;
            max-height: 200px;
            overflow-y: auto;
        }
        .explanation-buttons { display: flex; gap: 15px; flex-wrap: wrap; }
        .btn {
            padding: 10px 20px;
            border: none;
            border-radius: 25px;
            cursor: pointer;
            font-size: 0.9rem;
            transition: all 0.3s ease;
        }
        .btn-primary { background: #667eea; color: white; }
        .btn-primary:hover { background: #5a67d8; transform: translateY(-2px); }
        .btn-secondary { background: rgba(255,255,255,0.2); color: white; }
        .btn-secondary:hover { background: rgba(255,255,255,0.3); }
        .chat-area {
            background: rgba(255,255,255,0.08);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 20px;
            border: 1px solid rgba(255,255,255,0.1);
            display: flex;
            flex-direction: column;
            flex: 1;
        }
        .chat-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 1px solid rgba(255,255,255,0.2);
        }
        .chat-header h3 { color: white; }
        .voice-btn, .stop-speech-btn {
            background: rgba(255,255,255,0.2);
            border: none;
            color: white;
            padding: 8px 15px;
            border-radius: 20px;
            cursor: pointer;
            font-size: 0.8rem;
        }
        .voice-btn:hover, .stop-speech-btn:hover { background: #667eea; }
        .voice-btn.listening {
            background: #e74c3c;
            animation: pulse 1s infinite;
        }
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.7; }
        }
        .chat-messages {
            flex: 1;
            overflow-y: auto;
            margin-bottom: 15px;
            padding: 10px;
        }
        .message { margin-bottom: 15px; display: flex; }
        .message.user { justify-content: flex-end; }
        .message-content {
            max-width: 80%;
            padding: 10px 15px;
            border-radius: 18px;
            font-size: 0.9rem;
            line-height: 1.5;
        }
        .message.user .message-content {
            background: #667eea;
            color: white;
            border-bottom-right-radius: 4px;
        }
        .message.bot .message-content {
            background: rgba(255,255,255,0.1);
            color: #ddd;
            border-bottom-left-radius: 4px;
        }
        .speak-btn {
            background: rgba(102,126,234,0.5);
            border: none;
            color: white;
            padding: 5px 12px;
            border-radius: 15px;
            margin-top: 8px;
            cursor: pointer;
            font-size: 0.7rem;
        }
        .speak-btn:hover { background: #667eea; }
        .chat-input { display: flex; gap: 10px; }
        .chat-input input {
            flex: 1;
            padding: 12px;
            border: 1px solid rgba(255,255,255,0.2);
            border-radius: 25px;
            background: rgba(255,255,255,0.1);
            color: white;
            font-size: 1rem;
            outline: none;
        }
        .chat-input input::placeholder { color: #888; }
        .chat-input button {
            padding: 12px 24px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 25px;
            cursor: pointer;
        }
        .chat-input button:hover { background: #5a67d8; }
        .progress-stats {
            margin-bottom: 15px;
            padding: 10px;
            background: rgba(0,0,0,0.3);
            border-radius: 12px;
        }
        .progress-stats span { color: #00ff9d; font-weight: bold; }
        ::-webkit-scrollbar { width: 8px; }
        ::-webkit-scrollbar-track { background: rgba(255,255,255,0.1); border-radius: 4px; }
        ::-webkit-scrollbar-thumb { background: #667eea; border-radius: 4px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="sidebar">
            <h2>📚 Темы для изучения</h2>
            <div id="topics-list"></div>
        </div>
        <div class="main-area">
            <div class="explanation-area" id="explanation-area" style="display: none;">
                <div class="explanation-text" id="explanation-text"></div>
                <div class="explanation-buttons">
                    <button class="btn btn-secondary" onclick="repeatExplanation()">🔄 Повторить объяснение</button>
                    <button class="btn btn-primary" onclick="startTest()">✅ Перейти к тестам</button>
                </div>
            </div>
            <div class="chat-area">
                <div class="chat-header">
                    <h3>💬 Чат с AI-репетитором</h3>
                    <div>
                        <button class="stop-speech-btn" onclick="stopSpeaking()">⏹️ Остановить</button>
                        <button class="voice-btn" id="voice-btn" onclick="toggleVoiceInput()">🎤 Голосовой ввод</button>
                    </div>
                </div>
                <div class="chat-messages" id="chat-messages">
                    <div class="message bot">
                        <div class="message-content">
                            Привет! Я твой AI-репетитор по математике. Выбери тему слева, и я помогу тебе её освоить! 😊
                        </div>
                    </div>
                </div>
                <div class="chat-input">
                    <input type="text" id="question-input" placeholder="Задай вопрос по математике..." onkeypress="if(event.key==='Enter') askQuestion()">
                    <button onclick="askQuestion()">Отправить</button>
                </div>
            </div>
        </div>
    </div>

    <script>
        const API_URL = 'https://math-tutor-nqy3.onrender.com';
        let topics = [];
        let currentTopic = null;
        let currentExplanation = '';
        let currentTests = [];
        let testMode = false;
        let userAnswers = [];
        let currentQuestionIndex = 0;
        let isListening = false;
        let recognition = null;
        let speechSynthesis = window.speechSynthesis;
        let currentUtterance = null;

        function speakText(text) {
            if (currentUtterance) speechSynthesis.cancel();
            let cleanText = text.replace(/[*_#]/g, '').replace(/[0-9]+[.)]/g, '');
            currentUtterance = new SpeechSynthesisUtterance(cleanText);
            currentUtterance.lang = 'ru-RU';
            currentUtterance.rate = 0.9;
            currentUtterance.pitch = 1.0;
            speechSynthesis.speak(currentUtterance);
        }

        function stopSpeaking() {
            if (currentUtterance) {
                speechSynthesis.cancel();
                currentUtterance = null;
            }
        }

        function addMessage(sender, text, autoSpeak = false) {
            const messagesDiv = document.getElementById('chat-messages');
            const messageDiv = document.createElement('div');
            messageDiv.className = `message ${sender}`;
            const cleanText = text.replace(/<br>/g, '\n').replace(/<[^>]*>/g, '');
            messageDiv.innerHTML = `
                <div class="message-content">
                    ${text.replace(/\n/g, '<br>')}
                    ${sender === 'bot' ? `<button class="speak-btn" onclick="speakText('${cleanText.replace(/'/g, "\\'")}')">🔊 Озвучить</button>` : ''}
                </div>
            `;
            messagesDiv.appendChild(messageDiv);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
            if (sender === 'bot' && autoSpeak) speakText(cleanText);
        }

        function initSpeechRecognition() {
            if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
                const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                recognition = new SpeechRecognition();
                recognition.lang = 'ru-RU';
                recognition.continuous = false;
                recognition.interimResults = false;
                recognition.onresult = function(event) {
                    document.getElementById('question-input').value = event.results[0][0].transcript;
                    askQuestion();
                    stopVoiceInput();
                };
                recognition.onerror = function() { stopVoiceInput(); addMessage('bot', '❌ Не удалось распознать голос.'); };
                recognition.onend = function() { stopVoiceInput(); };
                return true;
            }
            return false;
        }

        function toggleVoiceInput() {
            if (!recognition && !initSpeechRecognition()) {
                addMessage('bot', '❌ Голосовой ввод не поддерживается.');
                return;
            }
            if (isListening) stopVoiceInput();
            else startVoiceInput();
        }

        function startVoiceInput() {
            recognition.start();
            isListening = true;
            const btn = document.getElementById('voice-btn');
            btn.classList.add('listening');
            btn.innerHTML = '🔴 Слушаю...';
        }

        function stopVoiceInput() {
            if (recognition) try { recognition.stop(); } catch(e) {}
            isListening = false;
            const btn = document.getElementById('voice-btn');
            btn.classList.remove('listening');
            btn.innerHTML = '🎤 Голосовой ввод';
        }

        async function loadTopics() {
            try {
                const response = await fetch(`${API_URL}/topics?user_id=test`);
                topics = await response.json();
                renderTopics();
                updateStats();
            } catch (error) {
                document.getElementById('topics-list').innerHTML = '<p style="color:white;">❌ Ошибка загрузки тем</p>';
            }
        }

        function renderTopics() {
            const container = document.getElementById('topics-list');
            container.innerHTML = '';
            const completedTopics = JSON.parse(localStorage.getItem('completedTopics') || '[]');
            const topicsByClass = {};
            topics.forEach(topic => {
                const classNum = topic.class_num;
                if (!topicsByClass[classNum]) topicsByClass[classNum] = [];
                topicsByClass[classNum].push(topic);
            });
            for (let classNum of Object.keys(topicsByClass).sort((a,b) => a-b)) {
                const classDiv = document.createElement('div');
                classDiv.innerHTML = `<div style="color:#00ff9d; margin:15px 0 10px 0; font-weight:bold;">${classNum} КЛАСС</div>`;
                container.appendChild(classDiv);
                topicsByClass[classNum].sort((a,b) => a.order_num - b.order_num).forEach(topic => {
                    const isCompleted = completedTopics.includes(topic.id);
                    let isUnlocked = (classNum == 1 && topic.order_num == 1) || 
                        (topicsByClass[classNum].find(t => t.order_num === topic.order_num - 1)?.id && 
                         completedTopics.includes(topicsByClass[classNum].find(t => t.order_num === topic.order_num - 1).id));
                    let statusClass = isCompleted ? 'completed' : (isUnlocked ? 'unlocked' : 'locked');
                    const div = document.createElement('div');
                    div.className = `topic-item ${statusClass}`;
                    if (!isCompleted && isUnlocked) div.onclick = () => selectTopic(topic);
                    div.innerHTML = `<div class="topic-class">${statusClass === 'completed' ? '✅' : statusClass === 'unlocked' ? '📖' : '🔒'}</div>
                                    <div class="topic-title">${topic.title}</div>`;
                    container.appendChild(div);
                });
            }
        }

        async function selectTopic(topic) {
            currentTopic = topic;
            testMode = false;
            currentTests = [];
            document.getElementById('explanation-area').style.display = 'block';
            addMessage('bot', `🤔 Давай разберём тему: "${topic.title}"...`, true);
            try {
                const response = await fetch(`${API_URL}/explain`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ topic_id: topic.id, topic_title: topic.title })
                });
                const data = await response.json();
                currentExplanation = data.explanation || data;
                document.getElementById('explanation-text').innerHTML = currentExplanation.replace(/\n/g, '<br>');
                addMessage('bot', `📖 ${currentExplanation.substring(0, 300)}...`, true);
            } catch (error) {
                addMessage('bot', '❌ Не удалось загрузить объяснение темы.');
            }
        }

        function repeatExplanation() {
            if (currentExplanation) {
                document.getElementById('explanation-text').innerHTML = currentExplanation.replace(/\n/g, '<br>');
                addMessage('bot', `📖 Повторяю: ${currentExplanation.substring(0, 300)}...`, true);
            }
        }

        async function startTest() {
            addMessage('bot', '📝 Генерирую тест: 4 примера и 1 задача...', true);
            try {
                const response = await fetch(`${API_URL}/generate-tests`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ topic_id: currentTopic.id, topic_title: currentTopic.title, num_questions: 5 })
                });
                const data = await response.json();
                currentTests = data.questions || [];
                testMode = true;
                userAnswers = [];
                currentQuestionIndex = 0;
                let testHtml = '📝 ТЕСТ ПО ТЕМЕ\n\n';
                currentTests.forEach((q, idx) => {
                    testHtml += `${idx + 1}. ${q.text}\n`;
                    if (q.options) q.options.forEach(opt => testHtml += `   ○ ${opt}\n`);
                    testHtml += '\n';
                });
                testHtml += '✏️ Отвечай по очереди, я проверю!';
                addMessage('bot', testHtml, true);
                addMessage('bot', '💡 Напиши ответ на первый вопрос в чат!', true);
            } catch (error) {
                addMessage('bot', '❌ Не удалось сгенерировать тест');
            }
        }

        function checkAnswer(question, userAnswer) {
            if (question.type === 'number') return parseInt(userAnswer) === question.correct;
            if (question.type === 'choice') return userAnswer.trim().toUpperCase() === question.correct.toUpperCase();
            return false;
        }

        async function submitTestResults() {
            const correctCount = userAnswers.filter(a => a.is_correct).length;
            const score = Math.round(correctCount / currentTests.length * 100);
            addMessage('bot', `📊 Результат теста: ${correctCount}/${currentTests.length} (${score}%)`, true);
            if (score >= 80) {
                addMessage('bot', '🎉 Поздравляю! Ты отлично справился! Тема пройдена!', true);
                const completed = JSON.parse(localStorage.getItem('completedTopics') || '[]');
                if (!completed.includes(currentTopic.id)) {
                    completed.push(currentTopic.id);
                    localStorage.setItem('completedTopics', JSON.stringify(completed));
                    renderTopics();
                    updateStats();
                }
            } else {
                addMessage('bot', '📚 Хорошая попытка! Давай попробуем ещё раз.', true);
                await startTest();
            }
            testMode = false;
            currentTests = [];
        }

        async function askQuestion() {
            const input = document.getElementById('question-input');
            const question = input.value.trim();
            if (!question) return;
            addMessage('user', question);
            input.value = '';
            if (testMode && currentQuestionIndex < currentTests.length) {
                const isCorrect = checkAnswer(currentTests[currentQuestionIndex], question);
                userAnswers.push({ question: currentTests[currentQuestionIndex].text, answer: question, is_correct: isCorrect });
                if (isCorrect) addMessage('bot', '✅ Правильно! Молодец!', true);
                else addMessage('bot', `❌ Неправильно. Правильный ответ: ${currentTests[currentQuestionIndex].correct}.`, true);
                currentQuestionIndex++;
                if (currentQuestionIndex >= currentTests.length) await submitTestResults();
                else addMessage('bot', `📝 Теперь вопрос ${currentQuestionIndex + 1}: ${currentTests[currentQuestionIndex].text}`, true);
                return;
            }
            addMessage('bot', '🤔 Думаю...');
            try {
                const response = await fetch(`${API_URL}/chat`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        topic_id: currentTopic?.id || 1,
                        topic_title: currentTopic?.title || 'Математика',
                        question: question,
                        explanation: currentExplanation
                    })
                });
                const data = await response.json();
                const messagesDiv = document.getElementById('chat-messages');
                messagesDiv.removeChild(messagesDiv.lastChild);
                let answer = data.answer;
                answer = answer.replace(/\*\*/g, '').replace(/сложите?/gi, '').replace(/умножьте?/gi, '×').replace(/разделите?/gi, '÷').replace(/вычтите?/gi, '−');
                addMessage('bot', answer, true);
            } catch (error) {
                const messagesDiv = document.getElementById('chat-messages');
                if (messagesDiv.lastChild?.textContent?.includes('Думаю')) messagesDiv.removeChild(messagesDiv.lastChild);
                addMessage('bot', '❌ Ошибка соединения. Попробуй позже.');
            }
        }

        function updateStats() {
            const completed = JSON.parse(localStorage.getItem('completedTopics') || '[]');
            const total = topics.length;
            const progress = total > 0 ? Math.round(completed.length / total * 100) : 0;
            const existingStats = document.querySelector('.progress-stats');
            if (existingStats) existingStats.remove();
            const statsDiv = document.createElement('div');
            statsDiv.className = 'progress-stats';
            statsDiv.innerHTML = `<span>📊 Прогресс: ${progress}% (${completed.length}/${total} тем)</span>`;
            const sidebar = document.querySelector('.sidebar');
            if (sidebar.firstChild) sidebar.insertBefore(statsDiv, sidebar.firstChild);
            else sidebar.appendChild(statsDiv);
        }

        loadTopics();
    </script>
</body>
</html>