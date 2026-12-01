#!/usr/bin/env python3
"""App Store screenshots, Canva/SaaS style: white canvas, brand shape, a real iPhone/iPad
frame around the actual screen, floating pill chips and a cursor.
usage: compose2.py <brand> <raw_dir> <out_dir>"""
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageStat

F = "/home/claude/fonts2/plex_{}.ttf"
BR = {
    "fanoosi": dict(ink=(12, 60, 45), acc=(15, 107, 79), tint=(225, 243, 234), tint2=(255, 236, 179), gold=(247, 181, 0)),
    "ayattla": dict(ink=(16, 45, 39), acc=(66, 126, 69), tint=(232, 241, 230), tint2=(246, 242, 233), gold=(196, 160, 82)),
    "muyassir": dict(ink=(20, 26, 46), acc=(51, 70, 211), tint=(232, 235, 252), tint2=(255, 241, 214), gold=(245, 166, 35)),
}
CAPS = {
    "fanoosi": [
        ("home", "عالم فانوسي الملون", "تعلم والعب كل يوم", ["بدون إعلانات", "مجانا"]),
        ("quiz", "مسابقات وتحديات يومية", "مئات الأسئلة لكل عمر", ["تحدي اليوم"]),
        ("planets", "كواكب المعرفة", "علوم وتاريخ ولغة ومغامرات", ["اكتشف"]),
        ("stories", "قصص من القرآن والسيرة", "قصص صحيحة ومشوقة", ["قصة جديدة"]),
        ("games", "ألعاب تعلمك وأنت تلعب", "حروف وذاكرة وترتيب", ["ممتعة"]),
        ("journeys", "رحلات تعلم بشهادة", "القرآن والصلاة والسيرة والآداب", ["شهادة إتمام"]),
        ("garden", "حديقتي تكبر معي", "نجوم وأوسمة وعادات خير", ["إنجازات"]),
        ("learn", "حروفي وأرقامي", "للصغار خطوة بخطوة", ["للصغار"]),
        ("islamic", "ركن المسلم", "الأذكار والسيرة والأسماء الحسنى", ["يومي"]),
        ("ramadan", "فوانيس رمضان", "عمل خير لكل يوم", ["30 فانوس"]),
    ],
    "ayattla": [
        ("status", "صمم حالة واتساب بثواني", "آية أو ذكر بخلفية جاهزة", ["جاهزة لواتساب", "مجانا"]),
        ("clip", "مقطع تلاوة لحالتك", "تظليل الكلمات مع صوت القارئ", ["ستوري", "واتساب"]),
        ("card", "بطاقة آية بتصميمك", "خطوط عربية وخلفيات أنيقة", ["شاركها مباشرة"]),
        ("status-card", "حالات لكل مناسبة", "رمضان والعيد والجمعة وأكثر", ["جديد كل يوم"]),
        ("text-card", "اكتب ذكرك وحوله بطاقة", "تصميم جاهز بلمسة وحدة", ["بدون برامج"]),
        ("studio", "استوديو التصميم الإسلامي", "كل أدوات صناعة المحتوى", ["احترافي"]),
        ("tools", "أدوات إسلامية مجانية", "أذكار وقبلة وزكاة وختمة", ["بدون تسجيل", "بدون إعلانات"]),
        ("azkar-session", "أذكارك اليومية", "الصباح والمساء مع العداد", ["تذكير يومي"]),
        ("qibla", "اتجاه القبلة", "ومواقيت الصلاة حسب موقعك", ["دقيق"]),
        ("tasbih", "سبحة إلكترونية", "عد تسبيحك بسهولة", ["تحفظ عدك"]),
        ("home", "يومك الإيماني في شاشة", "كل شي تحتاجه في مكان واحد", ["آيات تتلى"]),
    ],
    "muyassir": [
        ("study", "كل أدوات الطالب بمكان واحد", "جدول وواجبات ومعدل ومراجعة", ["للطالب", "مجانا"]),
        ("pdf_merge", "ادمج وحول ملفات PDF", "على جوالك بدون رفع لأي موقع", ["بدون رفع", "مجاني"]),
        ("img_convert", "حول صورك لأي صيغة", "وغير المقاس واضغط الحجم", ["JPG", "PNG", "PDF"]),
        ("ocr", "صور الورقة وخذ النص", "انسخه وعدله على طول", ["عربي وإنجليزي"]),
        ("quiz_maker", "سو اختبار لطلابك", "وشاركه برابط أو رمز QR", ["للمعلم"]),
        ("grades", "احسب معدلك بثواني", "ودرجاتك كلها قدامك", ["دقيق"]),
        ("files", "PDF وWord والصور", "أكثر من 90 أداة في تطبيق واحد", ["مجاني"]),
        ("attendance", "كشف الحضور للمعلم", "سجل الحضور والغياب بلمسة", ["سريع"]),
        ("home", "ميسر", "أدواتك اليومية في شاشة وحدة", ["للطالب والمعلم"]),
    ],
}


def font(w, s):
    return ImageFont.truetype(F.format(w), s)


def splash(src):
    im = Image.open(src).convert("L").resize((200, 400))
    st = ImageStat.Stat(im)
    if st.mean[0] < 90 and st.stddev[0] < 45:
        return True
    ink = sum(1 for p in im.getdata() if p < 235) / 80000
    return ink < (0.03 if im.size and Image.open(src).width / Image.open(src).height > 0.6 else 0.04)


def tw(d, t, f):
    return d.textlength(t, font=f, direction="rtl")


def fit(d, t, w, size, maxw):
    while size > 24 and tw(d, t, font(w, size)) > maxw:
        size -= 4
    return font(w, size)


def shadow(canvas, box, r, blur, off, alpha):
    sh = Image.new("L", canvas.size, 0)
    x0, y0, x1, y1 = box
    ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + off, x1, y1 + off], r, fill=alpha)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    canvas.paste((0, 0, 0), (0, 0), sh)


def device(canvas, shot, x, y, w, ipad, island=False):
    """Draw a phone or tablet body with the real screen inside. Returns the body box."""
    sw, sh = shot.size
    rim = int(w * (0.022 if ipad else 0.035))       # black glass border
    edge = int(w * 0.009)                            # metal band
    scr_w = w - 2 * (rim + edge)
    scr_h = int(sh * scr_w / sw)
    body_h = scr_h + 2 * (rim + edge)
    rs = int(scr_w * (0.045 if ipad else 0.135))     # screen corner radius
    rb = rs + rim + edge
    box = (x, y, x + w, y + body_h)
    shadow(canvas, box, rb, int(w * 0.05), int(w * 0.04), 70)
    d = ImageDraw.Draw(canvas)
    # side buttons (phone only): action + volume on the left, power on the right
    if not ipad:
        bw = int(w * 0.012)
        col = (120, 124, 130)
        for top, ln in ((0.17, 0.05), (0.25, 0.085), (0.355, 0.085)):
            d.rounded_rectangle([x - bw, y + int(body_h * top), x + 2, y + int(body_h * (top + ln * 0.5))], bw, fill=col)
        d.rounded_rectangle([x + w - 2, y + int(body_h * 0.27), x + w + bw, y + int(body_h * 0.37)], bw, fill=col)
    # metal band with a light top edge, then black glass
    d.rounded_rectangle(box, rb, fill=(152, 156, 162))
    d.rounded_rectangle([x + 2, y + 3, x + w - 2, y + body_h - 1], rb, fill=(92, 96, 102))
    d.rounded_rectangle([x + edge, y + edge, x + w - edge, y + body_h - edge], rb - edge, fill=(12, 12, 14))
    scr = shot.convert("RGB").resize((scr_w, scr_h), Image.LANCZOS)
    m = Image.new("L", (scr_w, scr_h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, scr_w - 1, scr_h - 1], rs, fill=255)
    canvas.paste(scr, (x + edge + rim, y + edge + rim), m)
    if island and not ipad:
        iw, ih = int(scr_w * 0.30), int(scr_w * 0.085)
        cx, top = x + w // 2, y + edge + rim + int(scr_w * 0.035)
        ImageDraw.Draw(canvas).rounded_rectangle([cx - iw // 2, top, cx + iw // 2, top + ih], ih // 2, fill=(0, 0, 0))
    return box


def chip(canvas, right, y, text, b, size, filled):
    d = ImageDraw.Draw(canvas)
    f = font("semibold", size)
    t = tw(d, text, f)
    padx, h = int(size * 0.9), int(size * 2.1)
    dot = int(size * 0.55)
    w = int(t + padx * 2 + dot + size * 0.5)
    box = (right - w, y, right, y + h)
    shadow(canvas, box, h // 2, int(size * 0.6), int(size * 0.35), 45)
    d = ImageDraw.Draw(canvas)
    bg, fg = ((b["acc"], (255, 255, 255)) if filled else ((255, 255, 255), b["ink"]))
    d.rounded_rectangle(box, h // 2, fill=bg)
    cx = right - padx - dot // 2
    d.ellipse([cx - dot // 2, y + h // 2 - dot // 2, cx + dot // 2, y + h // 2 + dot // 2],
              fill=(b["gold"] if filled else b["acc"]))
    d.text((cx - dot // 2 - int(size * 0.5) - t, y + (h - size * 1.45) / 2), text, font=f, fill=fg, direction="rtl")
    return box


def cursor(canvas, x, y, s, color):
    d = ImageDraw.Draw(canvas)
    pts = [(0, 0), (0, 16), (4.5, 12.2), (7.6, 19), (10.2, 17.8), (7.2, 11.2), (12.6, 11)]
    P = [(x + px * s, y + py * s) for px, py in pts]
    d.line(P + [P[0]], fill=(255, 255, 255), width=max(3, int(s * 2.2)), joint="curve")
    d.polygon(P, fill=color)


def compose(brand, src, title, sub, chips, out, idx):
    b = BR[brand]
    shot = Image.open(src)
    W, H = shot.size
    if brand == "fanoosi":
        W, H = 1320, 2868
        shot = shot.convert("RGB")
        top = int(shot.height * 0.062)
        bar_col = shot.getpixel((shot.width // 2, 2))
        ns = Image.new("RGB", (shot.width, shot.height + top), bar_col)
        ns.paste(shot, (0, top))
        dd = ImageDraw.Draw(ns)
        lum = sum(bar_col) / 3
        fg = (255, 255, 255) if lum < 140 else (0, 0, 0)
        fs_ = font("semibold", int(top * 0.27))
        dd.text((int(shot.width * 0.12), int(top * 0.30)), "9:41", font=fs_, fill=fg)
        bx = int(shot.width * 0.82)
        by, bh = int(top * 0.42), int(top * 0.18)
        dd.rounded_rectangle([bx, by, bx + int(bh * 2.1), by + bh], bh // 3, outline=fg, width=2)
        dd.rounded_rectangle([bx + 3, by + 3, bx + int(bh * 2.1) - 3, by + bh - 3], bh // 4, fill=fg)
        shot = ns
    ipad = W / H > 0.6
    c = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(c)
    # brand shape: one big soft-cornered block behind the device, plus a small warm disc
    left = idx % 2 == 0
    d.rounded_rectangle([int(W * 0.06), int(H * 0.30), int(W * 0.94), int(H * 1.05)], int(W * 0.09), fill=b["tint"])
    dx = int(W * (0.12 if left else 0.80))
    rr = int(W * 0.09)
    d.ellipse([dx - rr, int(H * 0.27) - rr, dx + rr, int(H * 0.27) + rr], fill=b["tint2"])
    # caption, right aligned
    m = int(W * 0.08)
    top = int(H * (0.055 if ipad else 0.062))
    ft = fit(d, title, "bold", int(W * (0.068 if ipad else 0.086)), W - 2 * m)
    d.text((W - m - tw(d, title, ft), top), title, font=ft, fill=b["ink"], direction="rtl")
    ty = top + int(ft.size * 1.42)
    fs = fit(d, sub, "medium", int(W * (0.036 if ipad else 0.044)), W - 2 * m)
    d.text((W - m - tw(d, sub, fs), ty), sub, font=fs, fill=b["acc"], direction="rtl")
    # device
    dw = int(W * (0.80 if ipad else 0.74))
    dy = ty + int(fs.size * 2.6)
    device(c, shot, (W - dw) // 2, dy, dw, ipad, island=brand == "fanoosi")
    # chips floating over the device edges
    cs = int(W * (0.022 if ipad else 0.036))
    y = dy + int(H * 0.10)
    for i, t in enumerate(chips[:3]):
        if (i + idx) % 2 == 0:
            chip(c, W - int(W * 0.05), y, t, b, cs, filled=(i == 0))
        else:
            ImageDraw.Draw(c)
            f = font("semibold", cs)
            wchip = int(tw(d, t, f) + cs * 2.9)
            chip(c, int(W * 0.05) + wchip, y, t, b, cs, filled=(i == 0))
        y += int(H * 0.16)
    bx = chip  # keep linters quiet
    if chips:
        cursor(c, int(W * (0.80 if idx % 2 else 0.20)), dy + int(H * 0.10) + int(cs * 1.6), W / (700 if ipad else 380), b["ink"])
    c.save(out, optimize=True)


if __name__ == "__main__":
    brand, raw, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    n = 0
    for dev in ("iphone", "ipad"):
        i = 0
        for key, t, s, ch in CAPS[brand]:
            src = os.path.join(raw, f"{dev}-{key}.png")
            if os.path.exists(src) and not splash(src) and i < 10:
                i += 1
                compose(brand, src, t, s, ch, os.path.join(out, f"{dev}-{i:02d}-{key}.png"), i)
                n += 1
    print("made", n)
