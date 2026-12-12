"""Scrape upcoming shows from nlyellowdoor.com/sandiego into events.json."""
import json, re, sys, hashlib
from datetime import datetime
from bs4 import BeautifulSoup

URL = "https://nlyellowdoor.com/sandiego/"
DATE_RE = re.compile(r"[A-Za-z]{3}, (\w+ \d{1,2}, \d{4}) at (\d{1,2}:\d{2} [ap]m)")

def text(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)) if el else ""

def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for card in soup.select(".see-card"):
        raw_date = text(card.select_one(".see-card-date"))
        m = DATE_RE.search(raw_date)
        if not m:
            continue
        start = datetime.strptime(f"{m.group(1)} {m.group(2)}", "%B %d, %Y %I:%M %p")
        link_el = card.select_one("a.see-card-readmore")
        link = link_el["href"] if link_el and link_el.has_attr("href") else ""
        img = card.select_one(".see-card-image img")
        eid = re.search(r"(\d{8,})$", link.split("?")[0])
        eid = eid.group(1) if eid else hashlib.md5((raw_date + text(card.select_one('.see-card-title'))).encode()).hexdigest()[:12]
        price = text(card.select_one(".see-card-price"))
        events.append({
            "id": eid,
            "title": text(card.select_one(".see-card-title")),
            "start": start.isoformat(),
            "date_label": start.strftime("%a, %b %-d"),
            "time_label": start.strftime("%-I:%M %p").lower().replace(":00", ""),
            "venue": text(card.select_one(".see-card-venue")),
            "blurb": text(card.select_one(".see-card-excerpt")),
            "link": link,
            "flyer_url": img["src"] if img and img.has_attr("src") else "",
            "price": "Free" if price.startswith("0.00") else price.replace(" USD", "").replace("USD", "").strip(),
        })
    events.sort(key=lambda e: e["start"])
    return events

if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else URL
    out = sys.argv[2] if len(sys.argv) > 2 else "events.json"
    if src.startswith("http"):
        import requests
        html = requests.get(src, timeout=30, headers={"User-Agent": "Mozilla/5.0 (show-feed bot)"}).text
    else:
        html = open(src, encoding="utf-8").read()
    ev = parse(html)
    if not ev:
        sys.exit("No events parsed - site markup may have changed")
    json.dump(ev, open(out, "w"), indent=2)
    print(f"Wrote {len(ev)} events to {out}")
