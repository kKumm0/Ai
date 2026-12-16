import re, random

def generate_own_script(topic_text, prev_scenes=None, is_edit=False):
    t = topic_text.lower()
    if is_edit and prev_scenes:
        if any(w in t for w in ("короче", "сократи", "убери лишнее")):
            return prev_scenes[:max(4, len(prev_scenes) // 2)]
        if any(w in t for w in ("медлен", "плавн")):
            for sc in prev_scenes: sc["cam"] = "zoom_in"
            return prev_scenes
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra:
            prev_scenes[-1]["text"] = f"{prev_scenes[-1]['text']} Важное уточнение: {extra}."
        return prev_scenes

    if "блин" in t:
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "pancake_intro", "badge": "ТОНКИЕ БЛИНЫ", "text": "Хочешь приготовить тонкие, кружевные блины, которые не рвутся и не прилипают? Разберём проверенный рецепт по шагам."},
            {"speaker": "male", "cam": "pan_right", "art_type": "ingredients_table", "badge": "ИНГРЕДИЕНТЫ", "text": "Нам понадобятся два куриных яйца, пол-литра тёплого молока, двести граммов пшеничной муки, две ложки сахара и щепотка соли."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "bowl_whisk", "badge": "ШАГ 1 · ЯЙЦА", "text": "Разбиваем в глубокую миску два яйца, добавляем сахар и соль, тщательно взбиваем венчиком до лёгкой пенки."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "milk_pour", "badge": "ШАГ 2 · МОЛОКО", "text": "Вливаем ровно половину тёплого молока и перемешиваем. Благодаря этому в тесте никогда не будет комочков."},
            {"speaker": "male", "cam": "pan_left", "art_type": "flour_sieve", "badge": "ШАГ 3 · МУКА", "text": "Просеиваем через сито двести граммов муки и аккуратно замешиваем густое, однородное тесто."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "milk_pour", "badge": "ШАГ 4 · МАСЛО", "text": "Постепенно доливаем оставшееся молоко до консистенции жидких сливок и добавляем две ложки растительного масла."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "timer_rest", "badge": "ШАГ 5 · ОТДЫХ", "text": "Оставляем тесто постоять пятнадцать минут, чтобы клейковина разошлась и блины стали эластичными."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "frying_pan", "badge": "ШАГ 6 · ЖАРКА", "text": "Разогреваем сковороду на среднем огне, выливаем половник теста и распределяем круговым движением по дну."},
            {"speaker": "male", "cam": "pan_right", "art_type": "flip_pancake", "badge": "ШАГ 7 · ПЕРЕВОРОТ", "text": "Как только края подрумянились, поддеваем блин лопаткой и переворачиваем ещё на тридцать секунд."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "pancake_intro", "badge": "ПОДАЧА", "text": "Складываем блины стопкой, смазываем сливочным маслом и подаём с ягодами или сметаной. Приятного аппетита!"}
        ]

    if any(w in t for w in ("пицц", "тест", "духовк", "готов", "рецепт", "еда", "кухн")):
        clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|рецепт|как\s+готовить)", " ", topic_text, flags=re.I).strip() or "домашнее блюдо"
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "ingredients_table", "badge": "ПОДГОТОВКА", "text": f"Сегодня разберём, как приготовить {clean} так, чтобы получилось вкусно с первого раза."},
            {"speaker": "male", "cam": "pan_right", "art_type": "bowl_whisk", "badge": "ШАГ 1 · ОСНОВА", "text": "Подготавливаем свежие продукты на столе и соединяем базовые ингредиенты в глубокой миске."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "flour_sieve", "badge": "ШАГ 2 · ТЕКСТУРА", "text": "Аккуратно доводим смесь до нужной консистенции, соблюдая точные пропорции без спешки."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "timer_rest", "badge": "ШАГ 3 · ВЫДЕРЖКА", "text": "Даём ингредиентам настояться пятнадцать минут, чтобы вкусы полностью раскрылись и соединились."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "frying_pan", "badge": "ШАГ 4 · ТЕРМООБРАБОТКА", "text": "Доводим блюдо до готовности на умеренном огне, следя за появлением золотистой корочки."},
            {"speaker": "male", "cam": "pan_left", "art_type": "pancake_intro", "badge": "ПОДАЧА К СТОЛУ", "text": "Выкладываем готовое горячее блюдо на тарелку, добавляем финальные штрихи и подаём к столу. Приятного аппетита!"}
        ]

    if any(w in t for w in ("школ", "урок", "класс", "учител", "экзамен", "учеб")):
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "school_class", "badge": "НАЧАЛО УРОКА", "text": "Утренний звонок открывает учебный день: в классе готова зелёная доска, а на партах разложены тетради."},
            {"speaker": "male", "cam": "pan_right", "art_type": "school_class", "badge": "РАЗБОР ТЕОРИИ", "text": "Каждый урок строится от простого к сложному: сначала разбирается ключевая формула и её смысл."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "school_class", "badge": "ПРАКТИКА", "text": "Затем теория закрепляется на реальных примерах, чтобы сложная тема стала понятной каждому ученику."},
            {"speaker": "male", "cam": "pan_left", "art_type": "school_class", "badge": "ИТОГ ЗАНЯТИЯ", "text": "Последовательная работа шаг за шагом позволяет уверенно освоить любой предмет без зубрёжки."}
        ]

    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()
    cams = ["zoom_in", "pan_right", "zoom_out", "pan_left"]
    arts = ["space_earth", "city_night", "school_class", "space_earth"]
    return [
        {"speaker": "male", "cam": cams[0], "art_type": arts[0], "badge": "ВВЕДЕНИЕ", "text": f"Давайте подробно разберёмся, как устроено и работает то, о чём вы спросили: {clean[:65]}."},
        {"speaker": "male", "cam": cams[1], "art_type": arts[1], "badge": "ОСНОВА СИСТЕМЫ", "text": "Любой сложный процесс начинается с фундаментальных элементов, которые определяют весь дальнейший ход событий."},
        {"speaker": "male", "cam": cams[2], "art_type": arts[2], "badge": "КАК ЭТО РАБОТАЕТ", "text": "На следующем этапе все части соединяются в единый механизм, где каждое действие влияет на общий результат."},
        {"speaker": "male", "cam": cams[3], "art_type": arts[3], "badge": "ГЛАВНЫЙ ВЫВОД", "text": "Именно системный подход позволяет превратить сложную задачу в понятный и предсказуемый результат."}
    ]
