#!/usr/bin/env python3
"""
Daily K-Region & Filming Travel Blog Publisher (K-Spot Korea / kspotkorea.co.kr)
--------------------------------------------------------------------------------
Selects the next unposted district/city cluster from the 15,034-row KCISA public dataset
(/workspace/kspot-map/data/kcisa_filming_locations_utf8.csv) or curated spots, builds a
long-form English AdSense-ready regional guide HTML page under /workspace/kspot-map/blog/<slug>.html,
prepends the entry to /workspace/kspot-map/data/blog-posts.json, updates sitemap.xml,
and optionally commits & pushes to intid85/kspotkorea (main branch).
"""
import csv
import datetime
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

BASE_DIR = "/workspace/kspot-map"
CSV_PATH = os.path.join(BASE_DIR, "data", "kcisa_filming_locations_utf8.csv")
POSTS_JSON = os.path.join(BASE_DIR, "data", "blog-posts.json")
BLOG_DIR = os.path.join(BASE_DIR, "blog")
SITEMAP_PATH = os.path.join(BASE_DIR, "sitemap.xml")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s or "korea-filming-spot-guide"


def pick_next_cluster(existing_slugs):
    if not os.path.exists(CSV_PATH):
        raise FileNotFoundError(f"Missing public CSV at {CSV_PATH}")

    clusters = defaultdict(list)
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            addr = (row.get("주소") or "").strip()
            parts = addr.split()
            if len(parts) >= 2:
                key = f"{parts[0]} {parts[1]}"
                clusters[key].append(row)

    # Sort clusters by number of verified filming spots descending
    ranked = sorted(clusters.items(), key=lambda kv: len(kv[1]), reverse=True)
    for key, rows in ranked:
        candidate_slug = slugify(f"{key}-korea-kdrama-filming-travel-guide")
        # Also support transliterated slug using first English/romanized work or district hash
        if candidate_slug not in existing_slugs and len(rows) >= 10:
            return key, rows
    return ranked[0]


def build_post_from_cluster(district_kr, rows):
    today = datetime.date.today().isoformat()
    works = [r.get("제목", "").strip() for r in rows if r.get("제목")]
    top_works = [w for w, _ in Counter(works).most_common(5)]
    sample_spots = rows[:6]

    slug = f"korea-regional-guide-{slugify(district_kr)}-{today}"
    if slug.startswith("korea-regional-guide--"):
        slug = f"korea-regional-filming-guide-{today}-{ abs(hash(district_kr)) % 10000 }"

    title = f"{district_kr} Filming Locations & Local Travel Guide: {len(rows)}+ Verified K-Drama & Movie Spots"
    subtitle = f"Explore {len(rows)} public-data verified Korean screen locations in {district_kr}, complete with exact Korean taxi addresses, transit tips, and local dining."

    spot_highlights = []
    for r in sample_spots[:4]:
        spot_highlights.append({
            "name": f"{r.get('장소명', '').strip()} ({r.get('장소유형', 'Spot')})",
            "work": r.get("제목", "K-Content").strip(),
            "addressKr": r.get("주소", district_kr).strip(),
            "subway": f"Local transit & taxi access · Hours: {r.get('영업시간', 'Open daily')}"
        })

    spot_paragraphs = []
    for idx, r in enumerate(sample_spots, 1):
        spot_paragraphs.append(
            f"{idx}. {r.get('장소명', '')} (Featured in 《{r.get('제목', '')}》 — {r.get('주소', '')}): "
            f"{r.get('장소설명', '')} Visitors can copy the Korean address directly into Naver Map, KakaoMap, or Kakao T for immediate door-to-door navigation."
        )

    return {
        "slug": slug,
        "title": title,
        "subtitle": subtitle,
        "region": district_kr.split()[0] if district_kr else "Korea",
        "district": district_kr,
        "date": today,
        "readTime": "7 min read",
        "wordCount": 950,
        "heroImage": "https://kspotkorea.co.kr/assets/hero-namsan-day.jpg",
        "featuredWorks": top_works[:4],
        "relatedSpotIds": [1, 2, 3],
        "summary": subtitle,
        "sections": [
            {
                "heading": f"Why {district_kr} Is a Major Hub in Korea's Public Filming Dataset",
                "paragraphs": [
                    f"According to the official Korea Cultural Information Service Agency (KCISA) media filming dataset, {district_kr} hosts {len(rows)} verified drama, movie, and K-Pop filming locations. Productions frequently filmed here include {', '.join(top_works[:4])}.",
                    "Because these locations combine authentic neighborhood architecture, scenic walkways, and accessible local dining, combining 3 to 4 filming spots in a single afternoon makes an unforgettable self-guided Korean travel itinerary."
                ]
            },
            {
                "heading": f"Top Verified Filming Locations in {district_kr}",
                "paragraphs": spot_paragraphs
            },
            {
                "heading": "Navigation, Etiquette & Local Travel Tips",
                "paragraphs": [
                    f"When visiting filming locations across {district_kr}, remember that Google Maps walking directions are restricted in South Korea. Always use the 1-click Naver Map or KakaoMap buttons on K-Spot Korea to open exact Korean pin coordinates.",
                    "Many cafes and restaurants featured in Korean dramas remain active local businesses—ordering a signature drink or meal during off-peak hours (10:30 AM or 2:30 PM–4:30 PM) ensures a relaxed photo experience."
                ]
            }
        ],
        "spotHighlights": spot_highlights
    }


def update_sitemap(posts):
    if not os.path.exists(SITEMAP_PATH):
        return
    with open(SITEMAP_PATH, "r", encoding="utf-8") as f:
        xml = f.read()

    for p in posts:
        loc = f"https://kspotkorea.co.kr/blog/{p['slug']}.html"
        if loc not in xml:
            entry = f"""  <url>
    <loc>{loc}</loc>
    <lastmod>{p['date']}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.85</priority>
  </url>\n</urlset>"""
            xml = xml.replace("</urlset>", entry)

    with open(SITEMAP_PATH, "w", encoding="utf-8") as f:
        f.write(xml)


def publish_draft(path):
    """Publish a hand-written draft through the shared HTML renderer and add SEO."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import render_post_html

    with open(path, "r", encoding="utf-8") as f:
        post = json.load(f)
    original_argv = sys.argv
    try:
        sys.argv = [original_argv[0], path]
        render_post_html.main()
    finally:
        sys.argv = original_argv

    filepath = os.path.join(BLOG_DIR, post["slug"] + ".html")
    helper_dir = "/workspace/kp"
    if os.path.exists(os.path.join(helper_dir, "seo_upgrade_helper.py")):
        sys.path.insert(0, helper_dir)
        import seo_upgrade_helper as h
        h.TODAY = post["date"]
        h.TODAY_ISO = post["date"] + "T09:00:00+09:00"
        with open(POSTS_JSON, "r", encoding="utf-8") as f:
            posts = json.load(f)
        meta = [{"file": x["slug"] + ".html",
                 "url": f"https://kspotkorea.co.kr/blog/{x['slug']}.html",
                 "title": x["title"]} for x in posts]
        h.upgrade_html_file(filepath, "kspotkorea.co.kr", "K-Spot Korea", "blog", meta, is_article=True)

    with open(filepath, "r", encoding="utf-8") as f:
        txt = f.read()

    # Keep every occurrence of the hero image eager-loaded.
    hero_relative = post["heroImage"].replace("https://kspotkorea.co.kr", "")
    def fix_hero(m):
        tag = m.group(0)
        if post["heroImage"] in tag or ('src="' + hero_relative + '"') in tag:
            tag = tag.replace(' loading="lazy"', "")
            if "fetchpriority=" not in tag:
                tag = tag[:-1].rstrip("/") + ' fetchpriority="high">'
        return tag
    txt = re.sub(r"<img\b[^>]*>", fix_hero, txt)

    if 'name="twitter:image"' not in txt:
        import html
        txt = txt.replace("</head>", f'  <meta name="twitter:image" content="{html.escape(post["heroImage"], quote=True)}" />\n</head>', 1)

    images = [post["heroImage"]]
    for section in post["sections"]:
        for src in re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', section["html"]):
            full = "https://kspotkorea.co.kr" + src if src.startswith("/") else src
            if full not in images:
                images.append(full)

    def fix_ld(m):
        data = json.loads(m.group(2))
        for item in data.get("@graph", []):
            if item.get("@type") == "BlogPosting":
                item["image"] = images
                item["headline"] = post["title"]
        return m.group(1) + json.dumps(data, ensure_ascii=False, indent=2) + m.group(3)
    txt = re.sub(r'(<script type="application/ld\+json">\s*)(.*?)(\s*<\/script>)', fix_ld, txt, flags=re.S)

    # Use researched wording rather than claiming a hands-on visit.
    txt = re.sub(
        r'<div[^>]*><strong>Editorial Standard:</strong>.*?</div>\n?',
        '', txt, flags=re.S)
    txt = txt.replace("Explore More Verified Korea Guides &amp; Reviews", "Explore More Korea Filming Location Guides")
    txt = txt.replace("Continue browsing our hands-on Korean product reviews and local travel guides:",
                      "Continue browsing our Korean filming location and local travel guides:")

    # Move the breadcrumb and table of contents below the fixed-height hero banner.
    m = re.search(r'\n<!-- Google SEO Breadcrumb \+ E-E-A-T \+ TOC -->.*?(?=\n\s*</div>\s*</div>\s*<div class="p-6 sm:p-10">)', txt, re.S)
    if m:
        block = m.group(0)
        txt = txt[:m.start()] + txt[m.end():]
        anchor = '<div class="p-6 sm:p-10">'
        txt = txt.replace(anchor, anchor + "\n" + block.strip() + "\n", 1)

    # Remove duplicate attributes introduced when the SEO helper rewrites image tags.
    def normalize_img(m):
        tag = m.group(0)
        if tag.count(' decoding="async"') > 1:
            i = tag.rfind(' decoding="async"')
            tag = tag[:i] + tag[i + len(' decoding="async"'):]
        if not tag.endswith('/>'):
            tag = tag[:-1].rstrip() + ' />'
        return tag
    txt = re.sub(r"<img\b[^>]*>", normalize_img, txt)

    import html as _html
    name = post["title"].split(":")[0]
    txt = re.sub(r'(<span aria-current="page">).*?(</span>)',
                 lambda m: m.group(1) + _html.escape(name) + m.group(2), txt, flags=re.S)

    txt = txt.replace("© 2026 K-Spot Korea", "© " + post["date"][:4] + " K-Spot Korea")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(txt)


def main():
    os.makedirs(BLOG_DIR, exist_ok=True)
    posts = []
    if os.path.exists(POSTS_JSON):
        with open(POSTS_JSON, "r", encoding="utf-8") as f:
            posts = json.load(f)

    if "--draft" in sys.argv:
        idx = sys.argv.index("--draft")
        if idx + 1 >= len(sys.argv):
            raise SystemExit("Usage: python3 -B scripts/publish_daily_blog.py --draft data/drafts/<file>.json")
        publish_draft(sys.argv[idx + 1])
        return

    if "--generate-next" in sys.argv:
        existing_slugs = {p["slug"] for p in posts}
        district_kr, rows = pick_next_cluster(existing_slugs)
        new_post = build_post_from_cluster(district_kr, rows)
        posts.insert(0, new_post)
        with open(POSTS_JSON, "w", encoding="utf-8") as f:
            json.dump(posts, f, ensure_ascii=False, indent=2)
        print(f"Generated new daily post: {new_post['slug']} ({new_post['title']})")

    update_sitemap(posts)
    print(f"Updated sitemap.xml with {len(posts)} blog URLs.")


if __name__ == "__main__":
    main()
