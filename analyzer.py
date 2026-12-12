"""Collect restaurant reviews with Olostep and turn them into a fix list."""
import csv, io, json, re

FIXES = {
    "food taste": "Taste-test the complained-about dishes each shift and standardise recipes.",
    "hygiene": "Audit kitchen and packaging hygiene today, with a signed daily checklist.",
    "food temperature": "Pack hot items separately and dispatch as soon as they are plated.",
    "service": "Brief staff on greeting and complaint handling; name one owner per shift.",
    "waiting time": "Time orders at peak hours and fix the slowest station.",
    "order accuracy": "Read orders back and check each bag against the slip before handover.",
    "price and portion": "Review portions against price; fix serving sizes or add a value meal.",
    "ambience": "Check seating, cooling, noise, washrooms and parking at peak time.",
}
# Used only for CSV input. Includes common Roman Urdu words.
KEYWORDS = {
    "food taste": "taste tasty bland delicious mazedar bekar spicy",
    "hygiene": "dirty hair hygiene insect stale ganda",
    "food temperature": "cold thanda soggy",
    "service": "service staff waiter rude friendly",
    "waiting time": "late wait slow delay der",
    "order accuracy": "wrong missing incorrect",
    "price and portion": "price expensive portion value mehnga small",
    "ambience": "ambience seating noise washroom parking atmosphere",
}
SCHEMA = {"type": "object", "properties": {"reviews": {"type": "array", "items": {
    "type": "object", "properties": {
        "quote": {"type": "string"},
        "rating": {"type": "number"},
        "sentiment": {"type": "string", "enum": ["positive", "mixed", "negative"]},
        "topics": {"type": "array", "items": {"type": "string", "enum": list(FIXES)}},
    }, "required": ["quote", "sentiment", "topics"]}}}, "required": ["reviews"]}

def norm(text):
    return " ".join(re.findall(r"\w+", (text or "").lower()))

def discover(client, name, area, limit=8):
    queries = [f"{name} {area} reviews", f"{name} {area} Google Maps reviews",
               f"{name} {area} foodpanda reviews", f"{name} {area} reddit OR facebook review"]
    found = []
    for q in queries:
        links = client.searches.create(q).links
        urls = [l["url"] if isinstance(l, dict) else l.url for l in links[:3]]
        found += [u for u in urls if u not in found]
    return found[:limit]

def extract(client, url, name):
    from olostep import LLMExtract
    page = client.scrapes.create(
        url_to_scrape=url, formats=["markdown", "json"], wait_before_scraping=3000,
        llm_extract=LLMExtract(schema=SCHEMA))
    text = norm(page.markdown_content)
    if not all(word in text for word in norm(name).split()):
        return []  # page is about a different business
    data = page.json_content if isinstance(page.json_content, dict) else json.loads(page.json_content or "{}")
    reviews = []
    for r in data.get("reviews", []):
        quote = norm(r.get("quote"))
        if len(quote.split()) >= 3 and quote in text:  # reject invented quotes
            reviews.append({**r, "url": url})
    return reviews

def from_csv(content):
    reviews = []
    for row in csv.DictReader(io.StringIO(content)):
        words = set(norm(row["review"]).split())
        rating = float(row["rating"]) if row.get("rating") else None
        sentiment = ("mixed" if rating is None or rating == 3
                     else "positive" if rating > 3 else "negative")
        topics = [t for t, k in KEYWORDS.items() if words & set(k.split())]
        reviews.append({"quote": row["review"], "rating": rating, "sentiment": sentiment,
                        "topics": topics, "url": row.get("url") or row.get("source", "")})
    return reviews

def dedupe(reviews):
    return list({norm(r["quote"]): r for r in reviews}.values())

def rank(reviews):
    """Return (problems, strengths), most important first."""
    problems, strengths = [], []
    for topic, fix in FIXES.items():
        hits = [r for r in reviews if topic in r["topics"]]
        bad = sorted((r for r in hits if r["sentiment"] != "positive"),
                     key=lambda r: r["sentiment"] != "negative")
        good = [r for r in hits if r["sentiment"] == "positive"]
        if bad:
            score = sum(2 if r["sentiment"] == "negative" else 1 for r in bad)
            problems.append({"topic": topic, "count": len(bad), "score": score,
                             "fix": fix, "evidence": bad[:3]})
        if good:
            strengths.append((topic, len(good)))
    return (sorted(problems, key=lambda p: -p["score"]),
            sorted(strengths, key=lambda s: -s[1]))

def to_markdown(name, reviews, problems):
    out = [f"# {name}: what to fix", f"Based on {len(reviews)} reviews."]
    for i, p in enumerate(problems[:3], 1):
        out += [f"\n## {i}. {p['topic'].title()} ({p['count']} complaints)", p["fix"]]
        out += [f"- \"{r['quote']}\" ([source]({r['url']}))" for r in p["evidence"]]
    return "\n".join(out)
