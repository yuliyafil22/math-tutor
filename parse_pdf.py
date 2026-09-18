import pypdf
import re


def parse_pdf_to_sql():
    print("⏳ Открываем и читаем PDF-файл...")
    reader = pypdf.PdfReader("математика5класс_часть1.pdf")

    # Собираем все строки из всех страниц в один список
    all_lines = []
    for page in reader.pages:
        txt = page.extract_text()
        if txt:
            for line in txt.split('\n'):
                line_str = line.strip()
                if line_str:
                    all_lines.append(line_str)

    print(f"📖 Прочитано строк из PDF: {len(all_lines)}")
    print("🔍 Собираем упражнения...")

    exercises = {}
    current_num = None
    current_text = []

    # Шаблон для поиска начала упражнения: строка начинается с числа и точки (например "14.", "15.")
    num_pattern = re.compile(r'^(\d{1,3})\.\s*(.*)')

    for line in all_lines:
        match = num_pattern.match(line)
        if match:
            # Если нашли новый номер, сохраняем предыдущий
            if current_num is not None and current_text:
                full_task = " ".join(current_text)
                if len(full_task) > 10:
                    exercises[current_num] = full_task

            current_num = int(match.group(1))
            rest_of_line = match.group(2)
            current_text = [rest_of_line] if rest_of_line else []
        else:
            # Если мы внутри текста задачи — дописываем строки
            if current_num is not None:
                # Остановка при встрече заголовков разделов
                if "Подготовьте сообщение" in line or "Подготовьтесь к овладению" in line or "Глава" in line:
                    full_task = " ".join(current_text)
                    if len(full_task) > 10:
                        exercises[current_num] = full_task
                    current_num = None
                    current_text = []
                else:
                    current_text.append(line)

    # Сохраняем последнее упражнение
    if current_num is not None and current_text:
        exercises[current_num] = " ".join(current_text)

    # Формируем SQL-запросы
    sql_statements = []
    for ex_num, task_text in exercises.items():
        clean_text = " ".join(task_text.split()).replace("'", "''")

        # Определяем topic_id по номерам упражнений Гл. 1
        topic_id = 102  # §1 Запись натуральных чисел
        if 14 <= ex_num <= 26:
            topic_id = 103  # §2 Координатный луч
        elif 27 <= ex_num <= 40:
            topic_id = 104  # §3 Сравнение натуральных чисел
        elif 41 <= ex_num <= 60:
            topic_id = 105  # §4 Арифметические действия
        elif 61 <= ex_num <= 79:
            topic_id = 106  # §5 Выражения и упрощение
        elif 80 <= ex_num <= 88:
            topic_id = 107  # §6 Уравнения
        elif 89 <= ex_num <= 102:
            topic_id = 108  # §7 Формулы
        elif 103 <= ex_num <= 122:
            topic_id = 109  # §8 Решение текстовых задач
        elif 123 <= ex_num <= 132:
            topic_id = 110  # §9 Последовательности

        sql = f"INSERT INTO exercises (topic_id, exercise_number, task_text) VALUES ({topic_id}, '{ex_num}', '{clean_text[:600]}');"
        sql_statements.append(sql)

    with open("import_exercises.sql", "w", encoding="utf-8") as f:
        f.write("\n".join(sql_statements))

    print(f"🎉 Успешно собрано и записано {len(sql_statements)} упражнений!")


if __name__ == "__main__":
    parse_pdf_to_sql()