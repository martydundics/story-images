"""Render 9:16 Instagram Story images for every upcoming show.

For each show it makes four versions, named by how far away the show is on the day
the Story posts:  d0 (same day), d1 (day before), d2_6 (2-6 days), d7p (a week or more).
Output: <out>/images/<eventId>-<bucket>.jpg   (1080x1920, flyer never cropped)
"""
import hashlib, io, json, os, sys
from datetime import datetime
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1920
GOLD, DARK = (255, 200, 40), (14, 14, 18)
FONTS = [
    "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
]
BUCKETS = ["d0", "d1", "d2_6", "d7p"]
LOGO_HEIGHT = 140   # px on the 1920-tall Story

def font(size):
    for p in FONTS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def hour_label(dt):
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}".replace(":00", "")

def copy_for(ev, bucket):
    dt = datetime.fromisoformat(ev["start"])
    evening = dt.hour >= 17
    if bucket == "d0":
        head = "TONIGHT" if evening else "TODAY"
    elif bucket == "d1":
        head = "TOMORROW NIGHT" if evening else "TOMORROW"
    elif bucket == "d2_6":
        head = "THIS " + dt.strftime("%A").upper()
    else:
        head = dt.strftime("%a, %b ").upper() + str(dt.day)
    sub = hour_label(dt) + "  ·  SAN DIEGO" if bucket != "d7p" else hour_label(dt) + "  ·  SAN DIEGO"
    price = ev.get("price", "")
    if price == "Free":
        price_line = "FREE"
    elif price:
        low = price.replace("USD", "").split("-")[0].strip()
        price_line = f"TICKETS FROM ${low}"
    else:
        price_line = ""
    return head, sub, price_line

def get_flyer(url, cache):
    path = os.path.join(cache, hashlib.md5(url.encode()).hexdigest())
    try:
        if os.path.exists(path):
            return Image.open(path).convert("RGB")
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"}); r.raise_for_status()
        open(path, "wb").write(r.content)
        return Image.open(io.BytesIO(r.content)).convert("RGB")
    except Exception as ex:
        print("flyer unavailable, using placeholder:", ex)
        return Image.new("RGB", (800, 800), (40, 40, 60))

def get_logo(cache):
    """Uses logo.png from the repo (next to this script). No logo.png means no logo is drawn."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
    if not os.path.exists(here):
        print("No logo.png in the repo, so no logo will be drawn")
        return None
    try:
        img = Image.open(here).convert("RGBA")
        w = round(img.width * LOGO_HEIGHT / img.height)
        return img.resize((w, LOGO_HEIGHT), Image.LANCZOS)
    except Exception as ex:
        print("logo.png could not be read, continuing without it:", ex)
        return None

def centered(d, y, s, f, fill):
    box = d.textbbox((0, 0), s, font=f)
    d.text(((W - (box[2] - box[0])) / 2 - box[0], y), s, font=f, fill=fill)

def fit_font(d, s, start, maxw):
    size = start
    while size > 30:
        f = font(size)
        b = d.textbbox((0, 0), s, font=f)
        if b[2] - b[0] <= maxw:
            return f
        size -= 4
    return font(30)

def make(flyer, ev, bucket, logo=None):
    bg = ImageOps.fit(flyer, (W, H)).filter(ImageFilter.GaussianBlur(45))
    bg = Image.blend(bg, Image.new("RGB", (W, H), DARK), 0.7)
    d = ImageDraw.Draw(bg)
    head, sub, price = copy_for(ev, bucket)
    # Instagram covers roughly the top 250px and bottom 340px of a Story, so text stays inside that.
    centered(d, 270, head, fit_font(d, head, 120, W - 120), GOLD)
    centered(d, 420, sub, font(54), "white")
    f = ImageOps.contain(flyer, (960, 730), Image.LANCZOS)   # contain = never cropped
    bg.paste(f, ((W - f.width) // 2, 520 + (730 - f.height) // 2))
    if price:
        centered(d, 1290, price, font(52), GOLD)
    centered(d, 1370, "LINK IN BIO FOR TICKETS", font(40), "white")
    if logo is not None:   # bottom centre, above the strip Instagram covers
        bg.paste(logo, ((W - logo.width) // 2, 1450), logo)
    return bg

def run(events_path, out_dir):
    events = json.load(open(events_path))
    img_dir = os.path.join(out_dir, "images"); os.makedirs(img_dir, exist_ok=True)
    cache = os.path.join(out_dir, ".cache"); os.makedirs(cache, exist_ok=True)
    logo = get_logo(cache)
    now = datetime.now(); n = 0
    for ev in events:
        if datetime.fromisoformat(ev["start"]) < now:
            continue
        flyer = get_flyer(ev["flyer_url"], cache)
        for b in BUCKETS:
            make(flyer, ev, b, logo).save(os.path.join(img_dir, f"{ev['id']}-{b}.jpg"), quality=88)
            n += 1
    print(f"Rendered {n} story images")

if __name__ == "__main__":
    run(*(sys.argv[1:3] if len(sys.argv) > 2 else ["events.json", "site"]))
