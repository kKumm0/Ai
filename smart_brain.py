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
        status_cb("🧠 Анализирую объект: определяю еду/вещь/среду, локации и ракурс сверху...")

    has_person_word = any(w in t for w in ("человек", "повар", "герой", "парень", "девушка", "мужчина", "женщина", "мальчик", "девочка", "персонаж", "люди"))
    food_words = ("рецепт", "готовить", "приготовить", "сварить", "пожарить", "испечь", "нарезать", "блендер", "кухн", "еда", "бургер", "гамбургер", "чизбургер", "пицц", "суши", "ролл", "шаурм", "хотдог", "торт", "пирог", "паст", "макарон", "борщ", "суп", "салат", "омлет", "яичниц", "блин", "оладь", "котлет", "стейк", "мяс", "рыб", "куриц", "картоф", "плов", "каш", "сэндвич", "бутерброд", "лимонад", "коктейль", "смузи", "кофе", "чай", "десерт", "морожен")
    thing_words = ("как устроен", "как работает", "вещь", "предмет", "устройств", "механизм", "двигатель", "телефон", "компьютер", "часы", "машин", "самолёт", "самолет", "ракет", "велосипед", "инструмент", "лампа", "батарейк")
    is_food = any(w in t for w in food_words)
    is_thing = any(w in t for w in thing_words)

    sys_prompt = (
        "Ты главный режиссёр и визуальный аналитик 2D-анимаций. Сначала определи, что такое объект пользователя: ЕДА, ВЕЩЬ/МЕХАНИЗМ или СИТУАЦИЯ С ЛЮДЬМИ.\n"
        "ЖЕЛЕЗНЫЕ ПРАВИЛА:\n"
        "1. ЛОКАЦИИ ДОЛЖНЫ МЕНЯТЬСЯ по ходу сюжета ('kitchen', 'table_top', 'city', 'room_to_corridor', 'shelter', 'forest', 'workshop').\n"
        "2. РАКУРС ('view'): используй 'top_down' (вид строго сверху на стол, доску, сборку или схему), когда нужно показать, как вещь/блюдо выглядит сверху или как уложены слои! В остальных сценах ставь 'side' или 'closeup'.\n"
        "3. ЧЕЛОВЕК ('hero_type'): для ЕДЫ и ВЕЩЕЙ ставь 'none' (без человека, если пользователь сам не написал про человека!). Для ситуаций с людьми чередуй 'guy', 'girl', 'rescuer' — не ставь одного и того же везде.\n"
        "4. КОНКРЕТИКА: в еде называй реальные граммовки, ингредиенты и сборку слоёв (например для бургера: булочка бриошь, котлета из говядины 180г, чеддер, томаты, салат, соус). В опасных ситуациях — реальные запреты и действия.\n"
        "5. 'action' выбирай строго под сцену: 'burger_build' | 'chop_board' | 'blender_mix' | 'pan_cook' | 'take_products' | 'device_blueprint' | 'threat_sky' | 'wall_cover' | 'phone_112' | ''.\n"
        "Верни СТРОГО JSON без markdown:\n"
        "{\"title\":\"ДО 3 СЛОВ\",\"scenes\":[{\"label\":\"ШАГ 1\",\"place\":\"table_top\",\"view\":\"top_down\",\"cam\":\"zoom_in\",\"hero_type\":\"none\",\"pose\":\"stand\",\"action\":\"chop_board\",\"mood\":\"calm\",\"text\":\"...\"}]}"
    )

    try:
        r = requests.post(
            "https://pollinations.ai",
            json={"model": "openai", "temperature": 0.55, "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": f"Проанализируй и сделай 6-8 сцен со сменой локаций и видом сверху где нужно: {topic_text}"}]},
            timeout=35
        )
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            data = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
            if isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 4:
                if (is_food or is_thing) and not has_person_word:
                    for sc in data["scenes"]: sc["hero_type"] = "none"
                _save_kb(key, data)
                return data
    except Exception:
        pass

    # Умный автономный синтезатор со сменой локаций, видом сверху и разными персонажами
    if "бургер" in t or "гамбургер" in t or "чизбургер" in t:
        res = {"title": "СОЧНЫЙ БУРГЕР", "scenes": [
            {"label": "ИНГРЕДИЕНТЫ · ВИД СВЕРХУ", "place": "table_top", "view": "top_down", "cam": "zoom_in", "hero_type": "none", "pose": "stand", "action": "take_products", "mood": "happy",
             "text": "Смотрим сверху на стол: берём булочку бриошь, сто восемьдесят граммов говяжьего фарша, ломтик сыра чеддер, томат, лист салата и соус."},
            {"label": "НАРЕЗКА ОВОЩЕЙ", "place": "table_top", "view": "top_down", "cam": "zoom_in", "hero_type": "none", "pose": "stand", "action": "chop_board", "mood": "calm",
             "text": "На разделочной доске нарезаем спелый томат кружочками по пять миллиметров и свежий красный лук тонкими кольцами."},
            {"label": "ЖАРКА КОТЛЕТЫ", "place": "kitchen", "view": "side", "cam": "pan_right", "hero_type": "none", "pose": "stand", "action": "pan_cook", "mood": "calm",
             "text": "Обжариваем говяжью котлету на раскалённой сковороде по три минуты с каждой стороны, а в конце кладём сверху сыр, чтобы он расплавился."},
            {"label": "СБОРКА БУРГЕРА", "place": "kitchen", "view": "closeup", "cam": "zoom_in", "hero_type": "none", "pose": "stand", "action": "burger_build", "mood": "happy",
             "text": "Собираем слои: поджаренная нижняя булочка, фирменный соус, хрустящий салат, сочная котлета с расплавленным сыром, томат и верхняя булочка с кунжутом!"}
        ]}
    elif is_food:
        h_t = "guy" if has_person_word else "none"
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "ПРОДУКТЫ · ВИД СВЕРХУ", "place": "table_top", "view": "top_down", "cam": "zoom_in", "hero_type": h_t, "pose": "stand", "action": "take_products", "mood": "happy",
             "text": f"Смотрим сверху на рабочую поверхность: подготавливаем свежие ингредиенты с точными пропорциями для блюда «{clean}»."},
            {"label": "НАРЕЗКА НА ДОСКЕ", "place": "table_top", "view": "top_down", "cam": "zoom_in", "hero_type": h_t, "pose": "stand", "action": "chop_board", "mood": "calm",
             "text": "На разделочной доске нарезаем компоненты аккуратными равными кусочками, чтобы вкус раскрылся равномерно."},
            {"label": "СМЕШИВАНИЕ", "place": "kitchen", "view": "side", "cam": "pan_right", "hero_type": h_t, "pose": "stand", "action": "blender_mix", "mood": "calm",
             "text": "Переносим подготовленные части в кухонную чашу и соединяем со специями до нужной консистенции."},
            {"label": "ГОТОВКА И ПОДАЧА", "place": "kitchen", "view": "closeup", "cam": "zoom_out", "hero_type": h_t, "pose": "stand", "action": "pan_cook", "mood": "happy",
             "text": f"Доводим «{clean}» до готовности при нужной температуре и сразу подаём к столу!"}
        ]}
    elif is_thing:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "ОБЩИЙ ВИД УСТРОЙСТВА", "place": "workshop", "view": "side", "cam": "zoom_in", "hero_type": "none", "pose": "stand", "action": "device_blueprint", "mood": "calm",
             "text": f"Разбираем, как устроен и работает предмет «{clean}»: начнём с его внешнего корпуса и главных узлов."},
            {"label": "СХЕМА · ВИД СВЕРХУ", "place": "table_top", "view": "top_down", "cam": "zoom_in", "hero_type": "none", "pose": "stand", "action": "device_blueprint", "mood": "calm",
             "text": "Посмотрим сверху на внутреннюю компоновку: здесь видно, как детали соединяются и передают энергию друг другу."},
            {"label": "ПРИНЦИП РАБОТЫ", "place": "workshop", "view": "closeup", "cam": "pan_right", "hero_type": "none", "pose": "stand", "action": "device_blueprint", "mood": "happy",
             "text": f"Именно слаженное взаимодействие этих элементов заставляет «{clean}» работать точно и надёжно!"}
        ]}
    else:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "ОЦЕНКА ОБСТАНОВКИ", "place": "city", "view": "side", "cam": "zoom_in", "hero_type": "guy", "pose": "stand", "action": "threat_sky", "mood": "scared",
             "text": f"Разбираем реальную ситуацию «{clean}»: в первые секунды важно оценить обстановку и не поддаваться панике."},
            {"label": "ЗАПРЕТЫ · ЧЕГО НЕ ДЕЛАТЬ", "place": "city", "view": "top_down", "cam": "pan_right", "hero_type": "girl", "pose": "duck", "action": "wall_cover", "mood": "scared",
             "text": "Нельзя бежать в толпе по открытому пространству или подниматься на верхние этажи — это главная ошибка!"},
            {"label": "ПЕРЕХОД В БЕЗОПАСНУЮ ЗОНУ", "place": "room_to_corridor", "view": "side", "cam": "zoom_in", "hero_type": "guy", "pose": "run", "action": "wall_cover", "mood": "calm",
             "text": "Перебегаем из комнаты с окнами во внутренний коридор за две капитальные стены и пригибаемся."},
            {"label": "ПОМОЩЬ СПАСАТЕЛЕЙ 112", "place": "shelter", "view": "closeup", "cam": "zoom_out", "hero_type": "rescuer", "pose": "stand", "action": "phone_112", "mood": "happy",
             "text": "Набираем номер сто двенадцать, сообщаем точные ориентиры и ждём прибытия специалистов!"}
        ]}
    _save_kb(key, res)
    return res
