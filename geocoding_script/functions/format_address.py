import os
import re
import subprocess
import sys

import pandas as pd
import spacy

model_name = "ru_core_news_sm"
try:
    nlp = spacy.load(model_name)
except OSError:
    subprocess.check_call([sys.executable, "-m", "spacy", "download", model_name])
    nlp = spacy.load(model_name)

# Замены статусной части на полные формы
status_part_replacements = [
    ("ул.", "улица"),
    ("мкр.", "микрорайон"),
    ("пер.", "переулок"),
    ("просп.", "проспект"),
    ("пр-кт.", "проспект"),
    ("пр-т", "проспект"),
    # ("Пр.", "проспект"),  # ибо это может быть и проезд
    # ("пр.", "проспект"),  # ибо это может быть и проезд
    ("бульв.", "бульвар"),
    ("туп.", "тупик"),
    ("пр-д", "проезд"),
    ("р.п.", "рабочий посёлок"),
    ("пос.", "посёлок"),
    ("п.", "посёлок"),
    ("наб.", "набережная"),
    ("пл.", "площадь"),
    ("корп.", "к"),
]

# Замены в "домовой" части
house_part_replacements = [
    ("д.", ""),
    ("д. ", "д"),
    ("к. ", "к"),
    ("к.", "к"),
    ("стр.", " с"),
    ("стр. ", " с"),
    ("лит.", ""),
    ("лит. ", ""),
]

# Все возможные варианты статусной части
status_parts = {
    "аллея",
    "аэродром",
    "берег",
    "бульвар",
    "вал",
    "гора",
    "горка",
    "город",
    "городок",
    "двор",
    "деревня",
    "дорога",
    "дорожка",
    "завод",
    "канава",
    "канавка",
    "канал",
    "колония",
    "кольцо",
    "коса",
    "крепость",
    "линия",
    "маяк",
    "мол",
    "мост",
    "набережная",
    "остров",
    "островок",
    "пансионат",
    "парк",
    "переулок",
    "площадка",
    "площадь",
    "пляж",
    "поле",
    "порт",
    "посёлок",
    "поселок",
    "пост",
    "пристань",
    "проезд",
    "пролив",
    "проспект",
    "проток",
    "протока",
    "путепровод",
    "река",
    "речка",
    "ручей",
    "сад",
    "санаторий",
    "слобода",
    "спуск",
    "станция",
    "сторона",
    "совхоз",
    "тоннель",
    "тракт",
    "тупик",
    "улица",
    "участок",
    "ферма",
    "форт",
    "часть",
    "шоссе",
    "микрорайон",
}

# Варианты сокращений в "домовой" части
short_forms_replacements = {
    "Б.": ("больш", ["ой", "ая", "ое", "ие"]),
    "Бол.": ("больш", ["ой", "ая", "ое", "ие"]),
    "бол.": ("больш", ["ой", "ая", "ое", "ие"]),
    "М.": ("мал", ["ый", "ая", "ое", "ые"]),
    "Мал.": ("мал", ["ый", "ая", "ое", "ые"]),
    "мал.": ("мал", ["ый", "ая", "ое", "ые"]),
    "Ср.": ("средн", ["ий", "яя", "ее", "ие"]),
    "ср.": ("средн", ["ий", "яя", "ее", "ие"]),
    "сред.": ("стар", ["ий", "яя", "ее", "ие"]),
    "Нижн.": ("нижн", ["ий", "яя", "ее", "ие"]),
    "нижн.": ("нижн", ["ий", "яя", "ее", "ие"]),
    "Верхн.": ("верхн", ["ий", "яя", "ее", "ие"]),
    "верхн.": ("верхн", ["ий", "яя", "ее", "ие"]),
    "Стар.": ("стар", ["ый", "ая", "ое", "ые"]),
    "стар.": ("стар", ["ый", "ая", "ое", "ые"]),
}


def clean_spaces(address: str) -> str:
    """Очищает лишние пробелы и запятые."""
    address = re.sub(r"\s+", " ", address).strip()
    address = re.sub(r"\s+([.,])", r"\1", address)
    address = re.sub(
        r"\b([ск])\s(\d)", r"\1\2", address
    )  # пробелы между корпусом/строением цифрой
    return address


def get_gender(token_text):
    """Определение рода слова для последующей замены сокращений на полную форму."""
    doc = nlp(token_text)
    if not doc:
        return None
    gender = doc[0].morph.get("Gender")
    return gender[0] if gender else None


def replace_short_forms(text: str) -> str:
    """Замена сокращений в "домовой" части на полную форму."""
    gender_to_ending_index = {"Masc": 0, "Fem": 1, "Neut": 2, "Plur": 3}
    tokens = text.split()
    new_tokens = tokens.copy()

    for i, token in enumerate(tokens):
        if token in short_forms_replacements:
            base, endings = short_forms_replacements[token]
            gender = None

            # Определяем, на основе какого слова взять род
            # Если есть слудующее слово, то попробуем взять его
            if i + 1 < len(tokens):
                next_token = tokens[i + 1]
                # Если следующее слово содержит что-либо кроме букв (не является названием улицы)
                # или это слово входит в status_parts, то берём предыдущее слово
                if not next_token.isalpha() or next_token.lower() in status_parts:
                    if i > 0:  # Проверка, что предыдущее слово есть
                        gender = get_gender(tokens[i - 1])
                    else:  # если нет, то таки берём следующее
                        gender = get_gender(next_token)
                else:
                    gender = get_gender(next_token)
            elif i > 0:
                gender = get_gender(tokens[i - 1])

            # Выбираем окончание по роду
            if gender in gender_to_ending_index:
                ending = endings[gender_to_ending_index[gender]]
                new_word = base + ending
                new_tokens[i] = new_word
            else:
                # Если род не определён — оставляем как есть
                new_tokens[i] = token

    return " ".join(new_tokens)


def format_status_and_house_parts(address: str) -> str:
    """
    Замена сокращений статусной части на полную форму
    Cтандартизация корпусов и литер в "домовой" части
    """
    for replacements in (status_part_replacements, house_part_replacements):
        for old, new in replacements:
            address = address.replace(old, new)
    return clean_spaces(address)


def format_addresses(
    INPUT_TABLE_PATH: str,
    FIELD_FOR_FORMATTING: str,
    output_table_path: str,
    GARBAGE_LIST: list[str] = [],
    MULTIPLE_ADDRESSES: bool = False,
    multiple_addresses_separator: str = ";",
    multiple_houses: bool = False,
    start_of_address: str = "",
):
    if os.path.exists(f"{output_table_path}"):
        print(f"Файл {output_table_path} уже существует, пропускаем форматирование")
        return
    df = pd.read_excel(INPUT_TABLE_PATH)
    formatted_col = f"{FIELD_FOR_FORMATTING}_formatted"
    df[formatted_col] = df[FIELD_FOR_FORMATTING].astype(str)

    # 1. Добавление города в начало адреса, если он был указан start_of_address
    if start_of_address:
        df[formatted_col] = start_of_address + ", " + df[formatted_col]

    # 2. Выделение первого адреса из строки, если был указан multiple_addresses=True
    if MULTIPLE_ADDRESSES:
        df[formatted_col] = (
            df[formatted_col].str.split(multiple_addresses_separator).str[0]
        )

    # 3. Выделение первого строения из адреса, если был указан multiple_houses=True
    if multiple_houses:
        extracted = df[formatted_col].str.extract(r"^(.+?\d+\s*[А-Яа-яA-Za-z]*)\s*,")[0]
        df[formatted_col] = extracted.fillna(df[formatted_col])

    # 4. Локальные правки (удаление мусора + "09-я улица" → "9-я улица")
    if GARBAGE_LIST:
        for garbage in GARBAGE_LIST:
            df[formatted_col] = df[formatted_col].str.replace(garbage, "", regex=False)
    df[formatted_col] = df[formatted_col].apply(
        lambda x: re.sub(r"\b0*(\d+)-я\b", r"\1-я", x)
    )

    # 5. Основное форматирование по спискам замен
    df[formatted_col] = (
        df[formatted_col]
        .apply(format_status_and_house_parts)
        .apply(replace_short_forms)
        .apply(clean_spaces)
    )

    df.to_excel(f"{output_table_path}", index=False)
