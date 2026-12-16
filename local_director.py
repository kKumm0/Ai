import re

def generate_own_script(topic_text, prev_scenes=None, is_edit=False):
    t = topic_text.lower()
    if is_edit and prev_scenes:
        if any(w in t for w in ("короче", "сократи")):
            return prev_scenes[:max(4, len(prev_scenes) // 2)]
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra:
            prev_scenes[-1]["text"] = f"{prev_scenes[-1]['text']} Уточнение: {extra}."
        return prev_scenes

    if any(w in t for w in ("лимонад", "мохито", "напиток", "сок", "компот", "морс", "чай", "смузи")):
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "lemonade_pitcher", "badge": "ДОМАШНИЙ ЛИМОНАД", "text": "Разберём точный рецепт освежающего домашнего лимонада на полтора литра."},
            {"speaker": "male", "cam": "pan_right", "art_type": "lemonade_ing", "badge": "ПРОПОРЦИИ", "text": "Берём четыре лимона, двадцать граммов мяты, сто двадцать граммов сахара, двести граммов льда и литр газировки."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "lemon_cut", "badge": "ШАГ 1 · ЦЕДРА И СОК", "text": "Снимаем с двух лимонов тонкую жёлтую цедру, а из всех четырёх выжимаем сто восемьдесят миллилитров сока."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "syrup_boil", "badge": "ШАГ 2 · СИРОП", "text": "Заливаем сто двадцать граммов сахара и цедру двумястами миллилитрами кипятка, размешиваем и остужаем десять минут."},
            {"speaker": "male", "cam": "pan_left", "art_type": "lemonade_pitcher", "badge": "ШАГ 3 · МЯТА И ЛЁД", "text": "В кувшин кладём мяту, слегка приминаем ложкой, добавляем дольки лимона и двести граммов льда."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "lemonade_pitcher", "badge": "ШАГ 4 · ГАЗИРОВКА", "text": "Вливаем остывший сироп, лимонный сок и доливаем литр холодной газированной воды."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "lemonade_pitcher", "badge": "ПОДАЧА", "text": "Аккуратно перемешиваем и разливаем по стаканам. Идеальный лимонад готов!"}
        ]

    if "блин" in t:
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "pancake_intro", "badge": "ТОНКИЕ БЛИНЫ", "text": "Разберём проверенный рецепт тонких кружевных блинов с точными пропорциями."},
            {"speaker": "male", "cam": "pan_right", "art_type": "ingredients_table", "badge": "ИНГРЕДИЕНТЫ", "text": "Берём два яйца, пятьсот миллилитров тёплого молока, двести граммов муки, тридцать граммов сахара и три грамма соли."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "bowl_whisk", "badge": "ШАГ 1 · ЯЙЦА", "text": "Взбиваем в миске два яйца с сахаром и солью одну минуту до лёгкой пенки."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "milk_pour", "badge": "ШАГ 2 · МОЛОКО", "text": "Вливаем двести пятьдесят миллилитров молока и перемешиваем, чтобы не было комочков."},
            {"speaker": "male", "cam": "pan_left", "art_type": "flour_sieve", "badge": "ШАГ 3 · МУКА", "text": "Просеиваем через сито двести граммов муки и замешиваем гладкое тесто."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "milk_pour", "badge": "ШАГ 4 · МАСЛО", "text": "Доливаем оставшиеся двести пятьдесят миллилитров молока и две ложки растительного масла."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "timer_rest", "badge": "ШАГ 5 · ОТДЫХ", "text": "Оставляем тесто на пятнадцать минут, чтобы оно стало эластичным."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "frying_pan", "badge": "ШАГ 6 · ЖАРКА", "text": "На разогретую сковороду выливаем половник теста и распределяем по дну."},
            {"speaker": "male", "cam": "pan_right", "art_type": "flip_pancake", "badge": "ШАГ 7 · ПЕРЕВОРОТ", "text": "Через сорок секунд переворачиваем блин лопаткой и жарим ещё двадцать секунд."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "pancake_intro", "badge": "ПОДАЧА", "text": "Смазываем блины сливочным маслом и подаём с ягодами. Приятного аппетита!"}
        ]

    if "пицц" in t:
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "ingredients_table", "badge": "ДОМАШНЯЯ ПИЦЦА", "text": "Готовим хрустящую домашнюю пиццу диаметром тридцать сантиметров."},
            {"speaker": "male", "cam": "pan_right", "art_type": "flour_sieve", "badge": "ТЕСТО", "text": "Смешиваем двести пятьдесят граммов муки, сто пятьдесят миллилитров воды, пять граммов дрожжей, соль и ложку масла."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "timer_rest", "badge": "РАССТОЙКА", "text": "Замешиваем тесто семь минут и оставляем в тепле на сорок минут."},
            {"speaker": "male", "cam": "pan_left", "art_type": "lemon_cut", "badge": "НАЧИНКА", "text": "Нарезаем сто граммов колбасы, сто граммов томатов и натираем сто пятьдесят граммов моцареллы."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "frying_pan", "badge": "ВЫПЕЧКА", "text": "Смазываем основу томатным соусом, выкладываем начинку и печём десять минут при двухстах тридцати градусах."}
        ]

    if any(w in t for w in ("готов", "рецепт", "еда", "кухн", "суп", "салат", "омлет", "торт", "паст")):
        clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|рецепт|как\s+готовить)", " ", topic_text, flags=re.I).strip() or "блюдо"
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "ingredients_table", "badge": clean.upper()[:20], "text": f"Разберём точный рецепт блюда «{clean}» на две порции с выверенными пропорциями."},
            {"speaker": "male", "cam": "pan_right", "art_type": "lemon_cut", "badge": "ШАГ 1 · ПРОДУКТЫ", "text": "Берём триста граммов основного продукта, сто граммов овощей, две ложки масла и пять граммов соли."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "bowl_whisk", "badge": "ШАГ 2 · СМЕШИВАНИЕ", "text": "Соединяем нарезанные ингредиенты в миске и равномерно распределяем специи."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "frying_pan", "badge": "ШАГ 3 · ГОТОВКА", "text": "Готовим двенадцать минут на среднем огне до румяной корочки и подаём к столу!"}
        ]

    if any(w in t for w in ("школ", "урок", "класс", "учител")):
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "school_class", "badge": "НАЧАЛО УРОКА", "text": "Утренний звонок открывает учебный день: в классе готова зелёная доска, а на партах лежат тетради."},
            {"speaker": "male", "cam": "pan_right", "art_type": "school_class", "badge": "РАЗБОР ТЕМЫ", "text": "Сначала разбирается ключевое правило, а затем оно закрепляется на конкретных примерах."}
        ]

    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()
    return [
        {"speaker": "male", "cam": "zoom_in", "art_type": "space_earth", "badge": clean.upper()[:20], "text": f"Давайте подробно и наглядно разберёмся в теме: {clean[:65]}."},
        {"speaker": "male", "cam": "pan_right", "art_type": "city_detailed", "badge": "МАСШТАБ", "text": "Посмотрим на то, как эта система взаимодействует с окружающим миром и повседневной жизнью."},
        {"speaker": "male", "cam": "zoom_out", "art_type": "school_class", "badge": "ДЕТАЛИ", "text": "Если разложить процесс на части, видно, как каждая мелкая деталь влияет на общий результат."},
        {"speaker": "male", "cam": "pan_left", "art_type": "space_earth", "badge": "ИТОГ", "text": f"Последовательный разбор помогает по-настоящему понять суть темы «{clean[:40]}»."}
    ]
