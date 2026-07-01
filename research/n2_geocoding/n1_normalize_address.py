import re

import pandas as pd
import spacy

nlp = spacy.load("ru_core_news_sm")

# Укажите имя входной таблицы и поле содержащее адреса
input_table_path = "../../table_for_geocoding.xlsx"
address_field = "address"


# При необоходимости укажите текст, который следует удалить из адреса
def format_address_localy(address):
    # Необходимо убрать все слова не относящиеся к адресу
    for garbage in [
        "Дворовая территория по адресу: ",
        "Дворовая территория по адресу:: ",
        "Каток по адресу: ",
        "(спорт)",
        "ДТ\\",
        "(исключить )",
        "(спортивная площадка)",
        "(сквер у м. Спортивная)",
        "(Сквер)",
    ]:
        address = address.replace(garbage, "")
    # Менее важные замены
    address = re.sub(r"\b0*(\d+)-я\b", r"\1-я", address)  # "09-я улица" --> "9-я улица"

    return address


# ------------------------------------------------------------------------


# Замены статусной части на полные формы
status_part_replacements = [
    ("ул.", "улица"),
    ("мкр.", "микрорайон"),
    ("пер.", "переулок"),
    ("просп.", "проспект"),
    ("пр-кт.", "проспект"),
    ("пр-т", "проспект"),
    ("Пр.", "проспект"),  # !но это может быть и проезд!
    ("пр.", "проспект"),  # !но это может быть и проезд!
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


def normalize_address(address_string: str) -> str:
    """
    https://wiki.openstreetmap.org/wiki/RU:Россия/Соглашение_об_именовании_дорог
    """
    if not isinstance(address_string, str):
        return None

    # Разобьём строку на слова по пробелам
    try:
        words = address_string.split()
        status_part = None
        sequence_part = ""
        explanatory_part = ""
        main_part = ""

        # Отделим статусную часть
        # если во входной строке всё было записано заглавными буквами, то,
        # к сожалению, не получится определить, например, слово "ДЕРЕВНЯ"
        # является статусной частью или входит в основную часть
        for word in words:
            if word.lower() in status_parts:
                if word.lower().capitalize() in words:
                    continue
                status_part = word
                words.remove(word)
                break
        address_string_no_status = " ".join(words)

        # Отделим порядковый номер (например, "2-я улица")
        if re.search(r"\d", address_string_no_status):
            sequence_part_match = re.search(
                r"\d{1,2}-(?:я|й|е|ое|ый|ая|ий)", address_string_no_status
            )
            if sequence_part_match:
                sequence_part = sequence_part_match.group()
                address_string_no_status = address_string_no_status.replace(
                    sequence_part, ""
                ).strip()

        # Отделим поясняющее слово (например, "Нижний" в "Нижний Новгород")
        explanatory_word_roots = {
            "больш": ["ой", "ая", "ое", "ие"],
            "верхн": ["ий", "яя", "ее", "ие"],
            "восточн": ["ый", "ая", "ое", "ые"],
            "западн": ["ый", "ая", "ое", "ые"],
            "лев": ["ый", "ая", "ое", "ые"],
            "мал": ["ый", "ая", "ое", "ые"],
            "нижн": ["ий", "яя", "ее", "ие"],
            "нов": ["ый", "ая", "ое", "ые"],
            "прав": ["ый", "ая", "ое", "ые"],
            "северн": ["ый", "ая", "ое", "ые"],
            "средн": ["ий", "яя", "ее", "ие"],
            "стар": ["ый", "ая", "ое", "ые"],
            "южн": ["ый", "ая", "ое", "ые"],
        }
        explanatory_words = {
            root + ending
            for root, ends in explanatory_word_roots.items()
            for ending in ends
        }

        main_and_explanatory_words = address_string_no_status.split()
        if len(main_and_explanatory_words) > 1:
            for part in list(main_and_explanatory_words):
                if part.lower() in explanatory_words:
                    explanatory_part = part.capitalize()
                    main_and_explanatory_words.remove(part)
                    break

        # Основная часть адреса
        main_part = " ".join(main_and_explanatory_words)

        # Формируем нормализованный адрес
        normalized_address = ""

        # Порядковый номер пишется в начале топонима («2-й проезд Конной Лахты»), за исключением топонима,
        # в котором порядковый номер пишется после статусной части (например, «улица 2-й Луч»).
        address_no_sequence_first = False
        if sequence_part:
            if status_part:
                status_doc = nlp(status_part)
                status_token = status_doc[0]
                if sequence_part.endswith("й") and status_token.morph.get(
                    "Gender", []
                ) == ["Masc"]:
                    normalized_address += f"{sequence_part} "
                elif sequence_part.endswith("я") and status_token.morph.get(
                    "Gender", []
                ) == ["Fem"]:
                    normalized_address += f"{sequence_part} "
                else:
                    # за исключением топонима, в котором порядковый номер пишется после статусной части
                    address_no_sequence_first = True
            else:
                normalized_address += f"{sequence_part} "

        # !!! Нужно ещё добавить проверку на улицы вида "Бабушкина Летчика", "Пилюгина Академика", "Антонова Генерала" и т.д.
        # и т.д.

        # Определяем последнее слово в основной части адреса
        main_part_only_words_list = re.findall(
            r"\b(?:\d+-)?[a-zA-Zа-яА-ЯёЁ]{3,}(?:-[a-zA-Zа-яА-ЯёЁ]{3,})*\b", main_part
        )
        main_part_only_words = " ".join(main_part_only_words_list)
        main_part_no_words = re.sub(
            r"\b(?:\d+-)?[a-zA-Zа-яА-ЯёЁ]{3,}(?:-[a-zA-Zа-яА-ЯёЁ]{3,})*\b",
            "",
            main_part,
        ).strip()
        last_word_in_main_part = (
            main_part_only_words.split()[-1] if main_part_only_words else ""
        )  # Примем, что последнее слово в оставшеяйся main_part является "главным" словом
        doc = nlp(
            (status_part or "") + " " + main_part_only_words
        )  # Передаём весь адрес (словесную часть), для понимания spaCy контекста
        target_token = next(
            (token for token in doc if token.text == last_word_in_main_part), None
        )

        # Поясняющее слово пишется в начале топонима (основной части) после порядкового номера.
        if explanatory_part:
            main_part_only_words = explanatory_part + " " + main_part_only_words

        if address_no_sequence_first is False:
            # Если статусная часть представляет собой слова «город», «деревня», «отделение совхоза», «посёлок», «совхоз» или «станция»,
            # то она пишется перед основной частью.
            # Исключения из этого правила составляют топонимы «Дёминский посёлок», «Станционный посёлок», «Фабричный посёлок».
            if status_part in ("посёлок", "поселок") and main_part_only_words in (
                "Дёминский",
                "Деминский",
                "Станционный",
                "Фабричный",
            ):
                normalized_address += (
                    main_part_only_words + " " + status_part + " " + main_part_no_words
                )
            elif status_part in (
                "город",
                "деревня",
                "посёлок",
                "поселок",
                "совхоз",
                "станция",
            ):
                normalized_address += (
                    status_part + " " + main_part_only_words + " " + main_part_no_words
                )
            # Далее согласно падежам и части речи
            elif status_part and target_token:
                # Слово или группа слов в именительном падеже, если это существительное или имя собственное
                if target_token.morph.get("Case", []) == [
                    "Nom"
                ] and target_token.pos_ in ("NOUN", "PROPN"):
                    normalized_address += (
                        status_part
                        + " "
                        + main_part_only_words
                        + " "
                        + main_part_no_words
                    )
                # Слово или группа слов в родительном падеже
                # также добавим винительный, так как с ним можно спутать
                elif target_token.morph.get("Case", []) == [
                    "Gen"
                ] or target_token.morph.get("Case", []) == ["Acc"]:
                    normalized_address += (
                        status_part
                        + " "
                        + main_part_only_words
                        + " "
                        + main_part_no_words
                    )
                # Полное прилагательное или группа прилагательных в именительном падеже
                elif (
                    target_token.morph.get("Case", []) == ["Nom"]
                    and target_token.pos_ == "ADJ"
                ):
                    normalized_address += (
                        main_part_only_words
                        + " "
                        + status_part
                        + " "
                        + main_part_no_words
                    )
            else:
                normalized_address += main_part_only_words + " " + main_part_no_words
        else:
            normalized_address += f"{status_part} {sequence_part} {main_part_only_words} {main_part_no_words}"

        return normalized_address.strip()

    except Exception as e:
        print(f"Для адреса '{address_string}' возникла ошибка: {e}")
        return address_string


def set_status_part_first(address):
    match = re.search(
        r"\b(" + "|".join(re.escape(p) for p in status_parts) + r")\b", address
    )
    if match:
        return f"{match.group(1)} {address.replace(match.group(1), '')}"
    else:
        return address


def get_first_house(address):
    match = re.search(r"^(.+?\d+\s*[А-Яа-яA-Za-z]*)\s*,", address)
    return match.group(1) if match else address


df = pd.read_excel(input_table_path)
df["source_address"] = df[address_field]
df = df.drop(columns=[address_field])
df["first_address"] = df["source_address"].apply(lambda row: row.split(";")[0])
df["formatted_address"] = (
    df["first_address"]
    .apply(format_address_localy)
    .apply(format_status_and_house_parts)
    .apply(replace_short_forms)
)
df["speech_address"] = df["formatted_address"].apply(normalize_address)
df["speech_address"] = df["speech_address"].apply(clean_spaces)
df["fias_address"] = df["speech_address"].apply(set_status_part_first)
df["fias_address"] = df["fias_address"].apply(clean_spaces)
df["first_house_address"] = df["speech_address"].apply(get_first_house)
df = df[
    [
        "№ п/п",
        "source_address",
        "first_address",
        "formatted_address",
        "fias_address",
        "speech_address",
        "first_house_address",
    ]
]
df.to_excel("table_for_geocoding_normalized_variants.xlsx", index=False)

print("Результаты сохранены в table_for_geocoding_normalized_variants.xlsx")
