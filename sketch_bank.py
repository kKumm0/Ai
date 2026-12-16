import os, math, random
from PIL import Image, ImageDraw

SKETCH_DIR = "sketches"

def get_or_create_sketch(name, w, h, draw_fn):
    os.makedirs(SKETCH_DIR, exist_ok=True)
    path = os.path.join(SKETCH_DIR, f"{name}.png")
    if os.path.exists(path):
        try: return Image.open(path).convert("RGBA")
        except Exception: pass
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    draw_fn(d, w, h)
    im.save(path)
    return im

def sketch_kitchen_bg(d, w, h):
    # Стена с кафельной плиткой и мягкой тенью
    d.rectangle([0, 0, w, 880], fill=(247, 241, 226, 255))
    for wy in range(64, 880, 64):
        d.line([0, wy, w, wy], fill=(232, 224, 206, 255), width=2)
    for wx in range(64, w, 128):
        d.line([wx, 440, wx, 880], fill=(232, 224, 206, 255), width=2)
    # Детальное окно с рамой, облаками, подоконником и горшком базилика
    d.rounded_rectangle([65, 165, 305, 425], radius=20, fill=(132, 198, 246, 255), outline=(255, 255, 255, 255), width=12)
    d.ellipse([95, 210, 175, 250], fill=(255, 255, 255, 240))
    d.ellipse([145, 225, 215, 260], fill=(255, 255, 255, 240))
    d.line([185, 165, 185, 425], fill=(255, 255, 255, 255), width=8)
    d.line([65, 295, 305, 295], fill=(255, 255, 255, 255), width=8)
    d.rounded_rectangle([55, 420, 315, 442], radius=8, fill=(235, 230, 220, 255))
    d.polygon([(215, 380), (265, 380), (256, 420), (224, 420)], fill=(205, 102, 62, 255))
    for lx, ly in [(225, 360), (245, 350), (255, 365)]:
        d.ellipse([lx - 14, ly - 10, lx + 14, ly + 10], fill=(58, 175, 78, 255))
    # Полка с банками специй, маслом и рейлингом с приборами
    d.rectangle([420, 245, 805, 268], fill=(188, 128, 65, 255))
    d.rectangle([420, 268, 805, 276], fill=(150, 98, 46, 255))
    jars = [(232, 78, 72), (246, 192, 52), (72, 162, 236), (82, 192, 102)]
    for i, col in enumerate(jars):
        jx = 440 + i * 88
        d.rounded_rectangle([jx, 165, jx + 62, 245], radius=14, fill=col + (255,), outline=(50, 50, 58, 255), width=3)
        d.rectangle([jx + 8, 155, jx + 54, 167], fill=(220, 225, 232, 255))
        d.rectangle([jx + 12, 192, jx + 50, 218], fill=(255, 252, 245, 255))
    d.line([435, 335, 795, 335], fill=(105, 115, 128, 255), width=6)
    for ux in (485, 585, 685, 755):
        d.line([ux, 335, ux, 410], fill=(130, 140, 155, 255), width=5)
        d.ellipse([ux - 14, 405, ux + 14, 432], fill=(175, 185, 200, 255), outline=(60, 65, 75, 255), width=2)
    # Деревянный стол с текстурой, полотенцем и солонкой
    d.rectangle([0, 880, w, h], fill=(206, 136, 66, 255))
    d.rectangle([0, 880, w, 900], fill=(235, 168, 95, 255))
    for ty in range(945, h, 68):
        d.line([0, ty, w, ty], fill=(174, 108, 46, 255), width=4)
    d.polygon([(w - 210, 888), (w, 888), (w, 1060), (w - 175, 1060)], fill=(235, 85, 95, 255))
    for gx in range(w - 190, w, 24):
        d.line([gx, 888, gx + 18, 1060], fill=(255, 225, 230, 255), width=4)
    d.rounded_rectangle([55, 835, 88, 895], radius=10, fill=(245, 248, 255, 255), outline=(60, 65, 75, 255), width=3)
    d.rounded_rectangle([98, 842, 128, 895], radius=10, fill=(52, 58, 70, 255))

def draw_rich_scene(art_type, t=0.0, dur=5.0, BW=864, BH=1536):
    img = Image.new("RGBA", (BW, BH), (246, 240, 226, 255))
    d = ImageDraw.Draw(img)
    prog = min(1.0, t / max(0.1, dur))

    if art_type not in ("school_room", "cosmos_planet", "city_skyline"):
        bg = get_or_create_sketch("kitchen_bg_v2", BW, BH, sketch_kitchen_bg)
        img.alpha_composite(bg, (0, 0))
        # Живая гирлянда сверху
        d.arc([20, 8, BW - 20, 115], start=0, end=180, fill=(45, 50, 60, 255), width=4)
        b_cols = [(245, 75, 75, 255), (250, 200, 50, 255), (75, 195, 105, 255), (75, 155, 245, 255)]
        for bi, bx in enumerate(range(75, BW - 65, 78)):
            by = int(60 + math.sin((bx / BW) * math.pi) * 50)
            d.ellipse([bx - 10, by - 6, bx + 10, by + 16], fill=b_cols[(bi + int(t * 2)) % 4])

        if art_type == "citrus_fresh":
            # Крупные сочные лимоны с бликами, дольки в разрезе с секторами и листья мяты
            d.ellipse([190, 855, 670, 965], fill=(155, 95, 38, 190))
            for lx, ly in [(280, 845), (430, 825), (575, 850)]:
                d.ellipse([lx - 68, ly - 52, lx + 68, ly + 52], fill=(254, 218, 38, 255), outline=(218, 175, 22, 255), width=5)
                d.ellipse([lx - 78, ly - 14, lx - 62, ly + 14], fill=(254, 218, 38, 255))
                d.ellipse([lx + 62, ly - 14, lx + 78, ly + 14], fill=(254, 218, 38, 255))
                d.ellipse([lx - 35, ly - 32, lx - 10, ly - 18], fill=(255, 248, 185, 220))
            # Разрезанный кружок лимона на переднем плане с дольками
            cx, cy = 432, 915
            d.ellipse([cx - 64, cy - 46, cx + 64, cy + 46], fill=(255, 248, 215, 255), outline=(245, 202, 28, 255), width=8)
            for ang in range(0, 360, 45):
                d.pieslice([cx - 50, cy - 34, cx + 50, cy + 34], start=ang + 5, end=ang + 38, fill=(255, 224, 58, 255))
            for mx, my in [(220, 795), (620, 800), (350, 775)]:
                d.ellipse([mx - 28, my - 15, mx + 28, my + 15], fill=(52, 178, 74, 255), outline=(32, 130, 50, 255), width=3)

        elif art_type == "pitcher_drink":
            # Стеклянный кувшин с лимонадом, льдом, мятой, трубочкой и анимированными пузырьками
            d.ellipse([265, 925, 605, 975], fill=(155, 95, 38, 200))
            d.rounded_rectangle([545, 625, 635, 815], radius=36, outline=(185, 220, 245, 255), width=20)
            d.rounded_rectangle([285, 555, 565, 950], radius=40, fill=(220, 244, 255, 195), outline=(160, 205, 235, 255), width=7)
            d.rounded_rectangle([298, 635, 552, 938], radius=30, fill=(254, 232, 88, 235))
            for lx, ly in [(365, 765), (465, 825), (390, 880)]:
                d.ellipse([lx - 38, ly - 26, lx + 38, ly + 26], fill=(255, 212, 32, 255), outline=(252, 250, 220, 255), width=5)
            for ix, iy in [(355, 685), (455, 705), (415, 785)]:
                d.rounded_rectangle([ix - 24, iy - 24, ix + 24, iy + 24], radius=9, fill=(245, 252, 255, 225))
            for mx, my in [(375, 655), (475, 745)]:
                d.ellipse([mx - 24, my - 13, mx + 24, my + 13], fill=(54, 180, 76, 255))
            d.line([455, 710, 555, 505], fill=(238, 68, 78, 255), width=14)
            for bi in range(10):
                by_b = 925 - int((t * 105 + bi * 35) % 280)
                bx_b = 330 + (bi * 31) % 195
                d.ellipse([bx_b - 6, by_b - 6, bx_b + 6, by_b + 6], fill=(255, 255, 255, 225))

        elif art_type == "cutting_board":
            # Деревянная разделочная доска с тенью, шеф-нож и нарезанные дольки
            d.rounded_rectangle([165, 795, 699, 965], radius=26, fill=(155, 95, 38, 210))
            d.rounded_rectangle([170, 780, 694, 950], radius=26, fill=(232, 182, 120, 255), outline=(175, 125, 72, 255), width=5)
            for idx_s, sx in enumerate([255, 345, 435, 525]):
                d.ellipse([sx - 36, 835, sx + 36, 905], fill=(255, 222, 48, 255), outline=(252, 248, 220, 255), width=6)
            kx = int(340 + math.sin(t * 6.0) * 90)
            ky = int(735 + abs(math.cos(t * 6.0)) * 55)
            d.polygon([(kx, ky), (kx + 145, ky), (kx + 145, ky + 48), (kx + 22, ky + 48)], fill=(215, 225, 238, 255), outline=(55, 62, 75, 255), width=4)
            d.rounded_rectangle([kx + 145, ky + 6, kx + 235, ky + 34], radius=10, fill=(48, 54, 66, 255))

        elif art_type in ("pot_boil", "frying_sizzle"):
            # Кастрюля/сковорода на плите с румяным блюдом и густым паром
            d.rounded_rectangle([195, 865, 645, 955], radius=16, fill=(58, 65, 78, 255))
            d.rounded_rectangle([215, 745, 625, 875], radius=24, fill=(165, 175, 192, 255), outline=(85, 95, 110, 255), width=5)
            d.rounded_rectangle([625, 775, 795, 808], radius=14, fill=(45, 50, 62, 255))
            d.ellipse([235, 730, 605, 775], fill=(242, 178, 62, 255))
            for si in range(7):
                sy = 710 - int((t * 75 + si * 28) % 185)
                sx = 285 + si * 48 + int(math.sin(t * 4.5 + si) * 16)
                d.ellipse([sx - 12, sy - 12, sx + 12, sy + 12], fill=(255, 255, 255, 185))

        elif art_type == "bowl_mix":
            d.pieslice([230, 685, 634, 965], start=0, end=180, fill=(75, 150, 225, 255), outline=(48, 108, 175, 255), width=6)
            d.ellipse([235, 805, 629, 855], fill=(254, 232, 155, 255))
            wx = int(432 + math.sin(t * 9.0) * 65)
            d.line([wx, 825, wx + 105, 585], fill=(165, 175, 192, 255), width=13)

        else:
            # Богатый стол с ингредиентами (бутылка, банка, овощи/фрукты, специи)
            d.rounded_rectangle([165, 605, 285, 920], radius=26, fill=(225, 245, 255, 255), outline=(145, 195, 235, 255), width=5)
            d.rectangle([195, 555, 255, 605], fill=(68, 152, 235, 255))
            d.rounded_rectangle([565, 640, 725, 920], radius=20, fill=(242, 226, 192, 255), outline=(190, 168, 130, 255), width=5)
            for vx, vy, vcol in [(355, 865, (238, 68, 62, 255)), (435, 855, (254, 215, 42, 255)), (505, 875, (65, 182, 78, 255))]:
                d.ellipse([vx - 38, vy - 34, vx + 38, vy + 34], fill=vcol)

    elif art_type == "school_room":
        d.rectangle([0, 0, BW, 980], fill=(236, 242, 232, 255))
        d.rectangle([0, 980, BW, BH], fill=(188, 148, 95, 255))
        d.rounded_rectangle([125, 195, 739, 555], radius=18, fill=(36, 92, 62, 255), outline=(145, 95, 50, 255), width=14)
        d.line([185, 280, 465, 280], fill=(240, 248, 240, 255), width=5)
        d.line([185, 340, 575, 340], fill=(240, 248, 240, 255), width=5)
        d.ellipse([545, 255, 675, 385], outline=(250, 215, 95, 255), width=5)
        d.rectangle([185, 815, 679, 855], fill=(215, 155, 85, 255))
        d.polygon([(265, 780), (385, 780), (400, 815), (250, 815)], fill=(85, 158, 235, 255))
        d.line([430, 805, 505, 795], fill=(235, 75, 75, 255), width=6)

    elif art_type == "city_skyline":
        d.rectangle([0, 0, BW, 980], fill=(20, 26, 54, 255))
        d.rectangle([0, 980, BW, BH], fill=(52, 58, 75, 255))
        d.ellipse([610, 130, 730, 250], fill=(250, 240, 185, 255))
        for bx, bh, bcol in [(60, 540, (42, 52, 85, 255)), (260, 660, (35, 45, 75, 255)), (480, 500, (48, 58, 92, 255)), (675, 600, (38, 48, 80, 255))]:
            d.rectangle([bx, 980 - bh, bx + 170, 980], fill=bcol)
            for wy in range(980 - bh + 35, 940, 55):
                for wx in range(bx + 25, bx + 145, 45):
                    d.rectangle([wx, wy, wx + 22, wy + 28], fill=(255, 215, 95, 255) if (wx + wy) % 3 == 0 else (28, 35, 58, 255))

    else:
        d.rectangle([0, 0, BW, BH], fill=(16, 22, 46, 255))
        rng = random.Random(42)
        for _ in range(110):
            sx, sy, sr = rng.randint(20, 840), rng.randint(40, 1100), rng.randint(2, 5)
            d.ellipse([sx, sy, sx + sr, sy + sr], fill=(225, 238, 255, 255))
        d.ellipse([212, 390, 652, 830], fill=(35, 115, 215, 255), outline=(75, 165, 250, 255), width=14)
        d.ellipse([290, 470, 440, 600], fill=(75, 185, 95, 255))
        d.ellipse([460, 580, 590, 720], fill=(75, 185, 95, 255))

    return img.convert("RGB")
