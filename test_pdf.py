import fitz  # Библиотека PyMuPDF

doc = fitz.open("математика5класс_часть1.pdf")
print(f"Всего страниц: {len(doc)}")

# Берем текст с 10-й и 15-й страниц
for page_num in [10, 15]:
    page = doc[page_num]
    text = page.get_text()
    print(f"\n--- ТЕКСТ СО СТРАНИЦЫ {page_num} ---")
    print(text[:400])