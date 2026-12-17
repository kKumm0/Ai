import os, re, json, requests

KB_FILE = "knowledge_base.json"

def _load_kb():
    if os.path.exists(KB_FILE):
        try: return json.load(open(KB_FILE, encoding="utf-8"))
        except Exception: pass
    return {}

def _save_kb(key, data):
    try:
        db = _load_kb()
        db[key] = data
        json.dump(db, open(KB_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception: pass

def build_universal_scenario(topic_text, prev_data=None, is_edit=False, status_cb=None):
    t = topic_text.lower()
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip() or "Разбор темы"
    key = clean.lower()[:55]

    if is_edit and prev_data:
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra: prev_data["scenes"][-1]["text"] += f" Важно: {extra}."
        _save_kb(key, prev_data)
        return prev_data

    db = _load_kb()
    if key in db and len(db[key].get("scenes", [])) >= 4:
        return db[key]

    if status_cb:
        status_cb("🧠 Рассуждаю над темой: определяю объекты, среду, запреты и действия...")

    has_person_word = any(w in t for w in ("человек", "повар", "герой", "парень", "девушка", "мужчина", "женщина", "мальчик", "девочка", "персонаж"))
    is_recipe_q = any(w in t for w in ("рецепт", "готовить", "приготовить", "сварить", "пожарить", "испечь", "нарезать", "блендер", "кухн", "еда", "напиток", "сок", "суп", "салат"))

    sys_prompt = (
        "Ты главный режиссёр и аналитик обучающих 2D-анимаций. Твоя задача — сначала глубоко продумать суть запроса пользователя, "
        "как это выглядит в реальности, какие там есть объекты и как нужно действовать.\n"
        "ЖЕЛЕЗНЫЕ ПРАВИЛА:\n"
        "1. ПОКАЗЫВАТЬ, А НЕ ПРОСТО РАССКАЗЫВАТЬ: в каждой сцене должно происходить конкретное физическое действие (перебежка из комнаты в безопасную зону, нарезка ножом на доске, закладка продуктов в блендер, укрытие за стеной).\n"
        "2. ЧЕЛОВЕК В КАДРЕ ('show_hero'): если тема про готовку/рецепт и пользователь НЕ просил человека — ставь 'show_hero': false (показываем крупным планом продукты, доску, нож, блендер, плиту). Если тема про выживание/действия людей или упомянут человек — ставь 'show_hero': true.\n"
        "3. РЕАЛЬНЫЕ ПРАВИЛА И ЗАПРЕТЫ: если тема про опасность/ЧС — обязательно укажи, чего ДЕЛАТЬ НЕЛЬЗЯ (нельзя бежать в панике, нельзя сбиваться в толпу/группу, нельзя подниматься на верхние этажи или заходить в лифт) и что делать нужно (правило двух стен, укрытие, 112).\n"
        "4. Для каждой сцены строго выбери параметры анимации:\n"
        "   - 'place': 'city' | 'room_to_corridor' | 'kitchen' | 'forest' | 'shelter'\n"
        "   - 'cam': 'zoom_in' | 'zoom_out' | 'pan_right'\n"
        "   - 'show_hero': true | false\n"
        "   - 'pose': 'stand' | 'run' | 'duck'\n"
        "   - 'action': 'threat_sky' | 'wall_cover' | 'phone_112' | 'take_products' | 'chop_board' | 'blender_mix' | 'pan_cook' | ''\n"
        "   - 'mood': 'scared' | 'calm' | 'happy'\n"
        "Верни СТРОГО JSON без markdown:\n"
        "{\"title\":\"ДО 3 СЛОВ\",\"scenes\":[{\"label\":\"ШАГ 1\",\"place\":\"room_to_corridor\",\"cam\":\"zoom_in\",\"show_hero\":true,\"pose\":\"run\",\"action\":\"wall_cover\",\"mood\":\"scared\",\"text\":\"...\"}]}"
    )

    try:
        r = requests.post(
            "https://pollinations.ai",
            json={"model": "openai", "temperature": 0.55, "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": f"Проанализируй тему и создай пошаговую анимацию (6–8 сцен): {topic_text}"}]},
            timeout=30
        )
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            data = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
            if isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 4:
                if is_recipe_q and not has_person_word:
                    for sc in data["scenes"]:
                        sc["show_hero"] = False
                _save_kb(key, data)
                return data
    except Exception:
        pass

    # Умный автономный синтезатор (если внешний шлюз недоступен) — без зашитых примеров
    is_danger = any(w in t for w in ("выжить", "спастись", "опасн", "атак", "тревог", "пожар", "ток", "лёд", "лед", "укус", "гроз", "землетряс", "авар", "дтп", "чс", "бпла", "взрыв"))
    show_h = has_person_word or (not is_recipe_q)

    if is_danger:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "ОБНАРУЖЕНИЕ УГРОЗЫ", "place": "city", "cam": "zoom_in", "show_hero": True, "pose": "stand", "action": "threat_sky", "mood": "scared",
             "text": f"Возникла критическая ситуация: {clean}. В первые секунды главное — не впадать в ступор и оценить направление угрозы."},
            {"label": "ЗАПРЕТЫ · ЧЕГО НЕ ДЕЛАТЬ", "place": "city", "cam": "pan_right", "show_hero": True, "pose": "duck", "action": "wall_cover", "mood": "scared",
             "text": "Категорически нельзя бежать в панике по открытому месту, собираться в большую группу людей или подниматься на верхние этажи зданий!"},
            {"label": "ПЕРЕХОД В УКРЫТИЕ", "place": "room_to_corridor", "cam": "zoom_in", "show_hero": True, "pose": "run", "action": "wall_cover", "mood": "calm",
             "text": "Быстро перебегаем из комнаты с окнами во внутренний коридор или ванную, используя правило двух капитальных стен, и пригибаемся."},
            {"label": "ВЫЗОВ ПОМОЩИ 112", "place": "shelter", "cam": "zoom_out", "show_hero": True, "pose": "stand", "action": "phone_112", "mood": "happy",
             "text": "Не пользуемся лифтом и не трогаем подозрительные предметы. Набираем сто двенадцать и сообщаем точные координаты спасателям!"}
        ]}
    elif is_recipe_q:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "ПОДГОТОВКА ПРОДУКТОВ", "place": "kitchen", "cam": "zoom_in", "show_hero": show_h, "pose": "stand", "action": "take_products", "mood": "happy",
             "text": f"Достаём свежие продукты в точных пропорциях, чтобы приготовить {clean} с идеальным балансом вкуса."},
            {"label": "НАРЕЗКА НА ДОСКЕ", "place": "kitchen", "cam": "zoom_in", "show_hero": show_h, "pose": "stand", "action": "chop_board", "mood": "calm",
             "text": "Выкладываем ингредиенты на разделочную доску и аккуратно нарезаем ровными кусочками одинакового размера."},
            {"label": "СМЕШИВАНИЕ В БЛЕНДЕРЕ", "place": "kitchen", "cam": "pan_right", "show_hero": show_h, "pose": "stand", "action": "blender_mix", "mood": "calm",
             "text": "Загружаем подготовленные части в чашу блендера, добавляем жидкость и специи, затем измельчаем до однородной текстуры."},
            {"label": "ГОТОВКА И ПОДАЧА", "place": "kitchen", "cam": "zoom_out", "show_hero": show_h, "pose": "stand", "action": "pan_cook", "mood": "happy",
             "text": f"Доводим блюдо ({clean}) до готовности при нужной температуре и сразу подаём к столу!"}
        ]}
    else:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "СУТЬ ПРОЦЕССА", "place": "city", "cam": "zoom_in", "show_hero": show_h, "pose": "stand", "action": "", "mood": "happy",
             "text": f"Разбираем на наглядном действии, как устроено и работает то, о чём вы спросили: {clean[:55]}."},
            {"label": "ПОШАГОВОЕ ДЕЙСТВИЕ", "place": "room_to_corridor", "cam": "pan_right", "show_hero": show_h, "pose": "run", "action": "", "mood": "calm",
             "text": "Каждый этап запускает следующий в чёткой последовательности, где любая мелкая деталь влияет на общий результат."},
            {"label": "ИТОГОВЫЙ РЕЗУЛЬТАТ", "place": "city", "cam": "zoom_out", "show_hero": show_h, "pose": "stand", "action": "", "mood": "happy",
             "text": f"Именно такое последовательное действие приносит точный результат в теме «{clean[:40]}»!"}
        ]}
    _save_kb(key, res)
    return res
