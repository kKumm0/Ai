import re, json, requests

def build_smart_script(topic_text, prev_scenes=None, is_edit=False):
    t = topic_text.lower()
    if is_edit and prev_scenes:
        if any(w in t for w in ("короче", "сократи")):
            return prev_scenes[:max(4, len(prev_scenes) // 2)]
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra:
            prev_scenes[-1]["text"] = f"{prev_scenes[-1]['text']} Уточнение: {extra}."
        return prev_scenes

    sys_p = (
        "Ты гениальный режиссёр и шеф-повар обучающего 2D-канала (уровень Claude). "
        "Создай ПОДРОБНЫЙ, ПОШАГОВЫЙ сценарий из 8–10 сцен строго по запросу пользователя. "
        "ПРАВИЛА:\n"
        "1. НИКОГДА не подменяй тему (если просят лимон/лимонад/салат/суп — пиши ТОЛЬКО про это, никаких блинов!).\n"
        "2. НИКОГДА не произноси слова 'Сделай анимацию', 'Тема', 'Сюжет' или сам запрос! Начинай сразу по сути.\n"
        "3. Если это еда/напиток — ОБЯЗАТЕЛЬНО назови конкретные продукты, точные граммовки в граммах/миллилитрах, температуру и секреты.\n"
        "4. Используй единый голос 'male'.\n"
        "5. Для каждой сцены выбери самый подходящий 'art_type' из списка: "
        "'citrus_fresh' (лимоны, лаймы, мята, дольки), 'pitcher_drink' (стеклянный кувшин со льдом, пузырьками и трубочкой), "
        "'cutting_board' (деревянная доска, нож, нарезка овощей/фруктов), 'pot_boil' (кастрюля/сотейник на плите с паром), "
        "'ingredients_rich' (богатый стол с продуктами, бутылками, специями), 'bowl_mix' (глубокая миска, венчик, замес), "
        "'frying_sizzle' (сковорода на огне с румяным блюдом), 'oven_bake' (духовка с таймером и подсветкой), "
        "'pancake_stack' (стопка блинов с ягодами), 'school_room' (класс с доской и партами), 'city_skyline' (детальный город), 'cosmos_planet' (планета и спутники).\n"
        "Верни СТРОГО JSON-массив без markdown:\n"
        "[{\"speaker\":\"male\",\"cam\":\"zoom_in\",\"art_type\":\"citrus_fresh\",\"badge\":\"ТЕГ\",\"text\":\"...\"}]"
    )
    user_msg = f"Напиши подробный сценарий на 8–10 сцен строго по теме: {topic_text}"
    try:
        r = requests.post(
            "https://pollinations.ai",
            json={"model": "openai", "temperature": 0.65, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]},
            timeout=22
        )
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
            if isinstance(data, list) and len(data) >= 5:
                return data
    except Exception:
        pass

    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|как\s+готовить|как\s+сделать|рецепт)", " ", topic_text, flags=re.I).strip() or "блюдо"
    is_citrus = any(w in t for w in ("лимон", "лайм", "апельсин", "цитрус", "мохито", "напиток", "сок", "морс", "компот"))
    if is_citrus:
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "citrus_fresh", "badge": clean.upper()[:20], "text": f"Сегодня разберём, как правильно приготовить и подать {clean} с максимальной пользой и ярким вкусом."},
            {"speaker": "male", "cam": "pan_right", "art_type": "ingredients_rich", "badge": "ПРОДУКТЫ", "text": "Нам понадобятся три спелых лимона весом триста граммов, двадцать граммов свежей мяты, сто граммов сахара или мёда и литр чистой воды."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "cutting_board", "badge": "ШАГ 1 · НАРЕЗКА", "text": "Тщательно моем плоды горячей водой, снимаем тонкую ароматную цедру и нарезаем мякоть ровными дольками толщиной пять миллиметров."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "bowl_mix", "badge": "ШАГ 2 · ОТЖИМ СОКА", "text": "Выжимаем сто пятьдесят миллилитров свежего сока в глубокую чашу и убираем все косточки, чтобы не было горечи."},
            {"speaker": "male", "cam": "pan_left", "art_type": "pitcher_drink", "badge": "ШАГ 3 · СБОРКА", "text": "Перекладываем дольки и мяту в стеклянный кувшин, добавляем двести граммов льда, вливаем сок и охлаждённую воду."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "pitcher_drink", "badge": "ПОДАЧА", "text": "Аккуратно перемешиваем и даём настояться пять минут. Освежающий витаминный напиток полностью готов!"}
        ]
    return [
        {"speaker": "male", "cam": "zoom_in", "art_type": "ingredients_rich", "badge": clean.upper()[:20], "text": f"Разберём подробный пошаговый способ приготовить {clean} с точными пропорциями."},
        {"speaker": "male", "cam": "pan_right", "art_type": "cutting_board", "badge": "ШАГ 1 · ПОДГОТОВКА", "text": "Берём триста граммов свежих базовых продуктов, очищаем и нарезаем аккуратными кусочками одинакового размера."},
        {"speaker": "male", "cam": "zoom_in", "art_type": "bowl_mix", "badge": "ШАГ 2 · СОЕДИНЕНИЕ", "text": "Соединяем ингредиенты в глубокой миске, добавляем пять граммов соли, специи и две столовые ложки масла."},
        {"speaker": "male", "cam": "zoom_out", "art_type": "pot_boil", "badge": "ШАГ 3 · ГОТОВКА", "text": "Доводим до готовности на умеренном огне двенадцать минут, контролируя температуру и текстуру."},
        {"speaker": "male", "cam": "zoom_in", "art_type": "frying_sizzle", "badge": "ПОДАЧА", "text": f"Выкладываем готовое блюдо ({clean}) на тарелку, украшаем свежей зеленью и подаём к столу!"}
    ]
