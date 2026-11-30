// Scoped DOM index; persisted answer text stays in the existing lesson journal.
const exerciseSolutions = new Map();
const topicExercises = new Map();

function exerciseNumber(value) { return String(value ?? '').trim().toLowerCase(); }
function exerciseKey(number) { return `${currentStudent?.id}:${currentTopic?.id}:${exerciseNumber(number)}`; }
function exactExerciseQuestion(text) {
    return String(text).trim().match(/^помоги\s+решить\s*№\s*(\d+[а-яa-z]?)\s*[.!?]?$/i)?.[1] || null;
}

function revealExercise(content) {
    if (!content) return;
    const details = content.closest?.('details');
    if (details) details.open = true;
    document.querySelectorAll('.exercise-target').forEach(node => node.classList.remove('exercise-target'));
    const target = details || content;
    target.classList.add('exercise-target');
    target.scrollIntoView?.({block:'start', behavior:'smooth'});
}

function validExerciseAnswer(text) {
    return typeof text === 'string' && Boolean(text.trim()) && text.trim() !== 'Извини, произошла ошибка при обработке ответа.';
}

function registerExerciseSolution(metadata, content, text = metadata?.text) {
    if (!metadata?.exercise_number) return;
    if (text !== undefined && !validExerciseAnswer(text)) return;
    const key = exerciseKey(metadata.exercise_number);
    if (!exerciseSolutions.has(key) || exerciseSolutions.get(key).pending) exerciseSolutions.set(key,{content,pending:false});
}

function exerciseMetadata(question, exercise) {
    const number = exerciseNumber(exercise?.exercise_number || exactExerciseQuestion(question));
    if (!number) return null;
    const known = exercise || topicExercises.get(number);
    return {exercise_number:number, exercise_id:known?.id ?? null};
}

async function openExercise(exercise) {
    if (!canUseLesson() || testMode || isListening || isSavingResult || isGeneratingTest) return;
    const saved = exerciseSolutions.get(exerciseKey(exercise.exercise_number));
    if (saved) { revealExercise(saved.content); return; }
    document.getElementById('question-input').value = `Помоги решить №${exercise.exercise_number}`;
    return askQuestion(exercise);
}

function clearExerciseHistory() { exerciseSolutions.clear(); topicExercises.clear(); }
