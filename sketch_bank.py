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

def sketch_wood_table(d, w, h):
    d.rectangle([0, 0, w, h], fill=(208, 138, 68, 255))
    d.rectangle([0, 0, w, 18], fill=(235, 168, 95, 255))
    for ty in range(55, h, 72): d.line([0, ty, w, ty], fill=(176, 110, 48, 255), width=4)
    d.polygon([(w - 195, 8), (w, 8), (w, 165), (w - 165, 165)], fill=(235, 85, 95, 255))
    for gx in range(w - 175, w, 24): d.line([gx, 8, gx + 16, 165], fill=(255, 225, 230, 255), width=4)

def sketch_pancake_stack(d, w, h):
    d.ellipse([25, h - 125, w - 25, h - 10], fill=(145, 85, 35, 220))
    d.ellipse([35, h - 145, w - 35, h - 25], fill=(252, 252, 255, 255), outline=(205, 212, 225, 255), width=5)
    for layer in range(9):
        ly = h - 85 - layer * 16
        d.ellipse([85, ly - 24, w - 85, ly + 24], fill=(236, 168, 58, 255), outline=(188, 118, 32, 255), width=3)
    d.rounded_rectangle([w//2 - 42, h - 245, w//2 + 42, h - 215], radius=7, fill=(255, 238, 110, 255))
    for bx, by in [(w//2 - 85, h - 220), (w//2 + 80, h - 215), (w//2, h - 195)]:
        d.ellipse([bx - 20, by - 16, bx + 20, by + 16], fill=(225, 45, 62, 255))
        d.ellipse([bx - 10, by - 21, bx + 10, by - 11], fill=(60, 175, 72, 255))

def sketch_lemonade_pitcher(d, w, h):
    d.ellipse([50, h - 55, w - 70, h - 5], fill=(145, 85, 35, 210))
    d.rounded_rectangle([w - 115, 110, w - 35, 290], radius=34, outline=(195, 225, 245, 255), width=18)
    d.rounded_rectangle([70, 50, w - 95, h - 25], radius=36, fill=(225, 245, 255, 200), outline=(170, 210, 235, 255), width=6)
    d.rounded_rectangle([80, 125, w - 105, h - 35], radius=28, fill=(254, 232, 95, 235))
    for lx, ly in [(145, 240), (235, 295), (170, 345)]:
        d.ellipse([lx - 34, ly - 24, lx + 34, ly + 24], fill=(255, 215, 40, 255), outline=(245, 250, 220, 255), width=4)
    for ix, iy in [(135, 170), (225, 185), (190, 255)]:
        d.rounded_rectangle([ix - 22, iy - 22, ix + 22, iy + 22], radius=8, fill=(245, 252, 255, 220))
    for mx, my in [(155, 145), (245, 225)]:
        d.ellipse([mx - 20, my - 11, mx + 20, my + 11], fill=(58, 182, 78, 255))
    d.line([230, 10, 165, 310], fill=(238, 72, 82, 255), width=12)

def draw_rich_scene(art_type, t=0.0, dur=5.0, BW=864, BH=1536):
    img = Image.new("RGBA", (BW, BH), (246, 240, 226, 255))
    d = ImageDraw.Draw(img)
    prog = min(1.0, t / max(0.1, dur))

    if art_type not in ("school_class", "space_earth", "city_detailed"):
        d.rectangle([0, 0, BW, 880], fill=(248, 242, 228, 255))
        for wy in range(70, 880, 70): d.line([0, wy, BW, wy], fill=(235, 228, 212, 255), width=2)
        d.arc([20, 8, BW - 20, 115], start=0, end=180, fill=(45, 50, 60, 255), width=4)
        b_cols = [(245, 75, 75, 255), (250, 200, 50, 255), (75, 195, 105, 255), (75, 155, 245, 255)]
        for bi, bx in enumerate(range(75, BW - 65, 78)):
            by = int(60 + math.sin((bx / BW) * math.pi) * 50)
            d.ellipse([bx - 10, by - 6, bx + 10, by + 16], fill=b_cols[(bi + int(t * 2)) % 4])
        d.rounded_rectangle([75, 175, 295, 415], radius=18, fill=(142, 205, 248, 255), outline=(255, 255, 255, 255), width=10)
        d.ellipse([105, 220, 175, 255], fill=(255, 255, 255, 255))
        d.line([185, 175, 185, 415], fill=(255, 255, 255, 255), width=7)
        d.line([75, 295, 295, 295], fill=(255, 255, 255, 255), width=7)
        d.polygon([(215, 375), (255, 375), (248, 412), (222, 412)], fill=(210, 105, 65, 255))
        d.ellipse([218, 342, 248, 378], fill=(65, 175, 85, 255))
        d.rectangle([440, 245, 795, 265], fill=(195, 135, 72, 255))
        for j_i, j_col in enumerate([(235, 82, 75, 255), (248, 195, 55, 255), (75, 165, 238, 255), (85, 195, 105, 255)]):
            jx = 460 + j_i * 80
            d.rounded_rectangle([jx, 170, jx + 56, 245], radius=12, fill=j_col)
            d.rectangle([jx + 10, 194, jx + 46, 218], fill=(255, 252, 245, 255))
        d.line([455, 325, 780, 325], fill=(115, 125, 138, 255), width=5)
        for ux in (505, 615, 725):
            d.line([ux, 325, ux, 395], fill=(135, 145, 158, 255), width=4)
            d.ellipse([ux - 13, 390, ux + 13, 415], fill=(180, 190, 205, 255))

        tbl = get_or_create_sketch("wood_table", BW, BH - 880, sketch_wood_table)
        img.alpha_composite(tbl, (0, 880))

        if art_type == "lemonade_pitcher":
            pit = get_or_create_sketch("lemonade_pitcher", 420, 440, sketch_lemonade_pitcher)
            img.alpha_composite(pit, (235, 535))
            for bi in range(8):
                by_b = 880 - int((t * 95 + bi * 40) % 250)
                bx_b = 335 + (bi * 29) % 175
                d.ellipse([bx_b - 6, by_b - 6, bx_b + 6, by_b + 6], fill=(255, 255, 255, 220))
        elif art_type == "lemonade_ing":
            for lx in (230, 325, 420):
                d.ellipse([lx - 42, 835, lx + 42, 910], fill=(252, 218, 45, 255), outline=(215, 175, 25, 255), width=4)
            d.ellipse([480, 845, 550, 905], fill=(58, 182, 78, 255))
            d.rounded_rectangle([590, 620, 700, 910], radius=24, fill=(225, 245, 255, 255), outline=(145, 195, 235, 255), width=5)
        elif art_type == "lemon_cut":
            d.rounded_rectangle([200, 795, 664, 945], radius=22, fill=(228, 178, 118, 255))
            for sx in (280, 385, 490, 585):
                d.ellipse([sx - 40, 835, sx + 40, 910], fill=(255, 222, 55, 255), outline=(252, 248, 220, 255), width=6)
        elif art_type == "syrup_boil":
            d.rounded_rectangle([260, 740, 604, 920], radius=20, fill=(165, 175, 190, 255))
            d.rectangle([595, 775, 760, 805], fill=(55, 60, 72, 255))
            d.ellipse([275, 725, 589, 765], fill=(252, 215, 85, 255))
        elif art_type == "pancake_intro":
            stack = get_or_create_sketch("pancake_stack", 560, 320, sketch_pancake_stack)
            img.alpha_composite(stack, (152, 665))
            for si in range(5):
                sy = 640 - int((t * 55 + si * 30) % 130)
                sx = 325 + si * 55 + int(math.sin(t * 4 + si) * 14)
                d.ellipse([sx - 8, sy - 8, sx + 8, sy + 8], fill=(255, 255, 255, 190))
        elif art_type == "ingredients_table":
            d.rounded_rectangle([175, 610, 295, 915], radius=24, fill=(245, 250, 255, 255), outline=(180, 200, 220, 255), width=5)
            d.rounded_rectangle([555, 645, 715, 915], radius=18, fill=(242, 228, 198, 255))
            d.ellipse([360, 845, 425, 915], fill=(245, 215, 175, 255))
            d.ellipse([435, 845, 500, 915], fill=(245, 215, 175, 255))
        elif art_type in ("bowl_whisk", "milk_pour", "flour_sieve"):
            d.pieslice([250, 695, 614, 965], start=0, end=180, fill=(85, 155, 225, 255))
            d.ellipse([255, 810, 609, 855], fill=(252, 232, 165, 255))
            if art_type == "milk_pour": d.line([432, 510, 432, 830], fill=(255, 255, 255, 255), width=24)
            elif art_type == "flour_sieve": d.rounded_rectangle([315, 635, 549, 675], radius=12, fill=(185, 195, 210, 255))
            else: d.line([432, 830, 530, 610], fill=(165, 175, 190, 255), width=12)
        elif art_type == "timer_rest":
            d.pieslice([175, 715, 475, 945], start=0, end=180, fill=(85, 155, 225, 255))
            d.ellipse([505, 685, 715, 895], fill=(255, 255, 255, 255), outline=(55, 65, 80, 255), width=8)
            d.pieslice([522, 702, 698, 878], start=270, end=int(270 + prog * 90), fill=(245, 115, 65, 255))
        else:
            d.rectangle([215, 860, 615, 945], fill=(65, 72, 85, 255))
            d.rectangle([225, 800, 605, 845], fill=(45, 50, 60, 255))
            by_off = -int(abs(math.sin(t * 3.5)) * 125) if art_type == "flip_pancake" else 0
            d.ellipse([250, 792 + by_off, 580, 830 + by_off], fill=(238, 172, 65, 255))

    elif art_type == "school_class":
        d.rectangle([0, 0, BW, 980], fill=(236, 242, 232, 255))
        d.rectangle([0, 980, BW, BH], fill=(188, 148, 95, 255))
        d.rounded_rectangle([135, 200, 729, 545], radius=16, fill=(36, 92, 62, 255), outline=(145, 95, 50, 255), width=12)
        d.line([195, 285, 455, 285], fill=(240, 248, 240, 255), width=5)
        d.line([195, 345, 565, 345], fill=(240, 248, 240, 255), width=5)
        d.ellipse([545, 260, 665, 380], outline=(250, 215, 95, 255), width=4)
        d.rectangle([195, 815, 669, 850], fill=(215, 155, 85, 255))
        d.polygon([(270, 785), (380, 785), (395, 815), (255, 815)], fill=(95, 165, 235, 255))
        d.line([425, 805, 495, 795], fill=(235, 75, 75, 255), width=6)

    elif art_type == "city_detailed":
        d.rectangle([0, 0, BW, 980], fill=(22, 28, 56, 255))
        d.rectangle([0, 980, BW, BH], fill=(55, 62, 78, 255))
        d.ellipse([620, 140, 730, 250], fill=(250, 240, 185, 255))
        for bx, bh, bcol in [(70, 520, (42, 52, 85, 255)), (270, 640, (35, 45, 75, 255)), (490, 480, (48, 58, 92, 255)), (680, 580, (38, 48, 80, 255))]:
            d.rectangle([bx, 980 - bh, bx + 165, 980], fill=bcol)
            for wy in range(980 - bh + 35, 940, 55):
                for wx in range(bx + 25, bx + 140, 45):
                    d.rectangle([wx, wy, wx + 22, wy + 28], fill=(255, 215, 95, 255) if (wx + wy) % 3 == 0 else (28, 35, 58, 255))

    else:
        d.rectangle([0, 0, BW, BH], fill=(16, 22, 46, 255))
        rng = random.Random(42)
        for _ in range(95):
            sx, sy, sr = rng.randint(20, 840), rng.randint(40, 1100), rng.randint(2, 5)
            d.ellipse([sx, sy, sx + sr, sy + sr], fill=(225, 238, 255, 255))
        d.ellipse([232, 420, 632, 820], fill=(35, 115, 215, 255), outline=(75, 165, 250, 255), width=12)
        d.ellipse([310, 490, 440, 610], fill=(75, 185, 95, 255))
        d.ellipse([450, 580, 570, 710], fill=(75, 185, 95, 255))

    return img.convert("RGB")
