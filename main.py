from flask import Flask, request, jsonify
import requests, os, re
from datetime import datetime, timezone, timedelta

app = Flask(__name__)

# ---------- CLEAN USERNAME ----------
def clean_username(username):
    username = username.replace("@", "").strip()
    match = re.search(r"t\.me/(?:s/)?([A-Za-z0-9_]+)", username)
    if match:
        return match.group(1)
    return re.sub(r"[^A-Za-z0-9_]", "", username)

# ---------- FETCH HTML ----------
def get_html(url):
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
        return r.text
    except:
        return None

def extract_text(pattern, html):
    match = re.search(pattern, html)
    return match.group(1) if match else "Unknown"

def extract_all(pattern, html):
    return re.findall(pattern, html)

# ---------- SAVE PROFILE ----------
def download_profile(url, username):
    folder = "tg-photo"
    if not os.path.exists(folder):
        os.mkdir(folder)

    path = f"{folder}/{username}.jpg"
    try:
        img = requests.get(url)
        with open(path, "wb") as f:
            f.write(img.content)
        return path
    except:
        return "default.jpg"

# ---------- CALCULATE AGE ----------
def calculate_age(date_str):
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", ""))
        dt = dt.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        diff = now - dt
        days = diff.days
        years = days // 365
        months = (days % 365) // 30
        day = (days % 365) % 30
        return f"{years} years, {months} months, {day} days"
    except:
        return "Unknown"

# ---------- BEST POST TIME ----------
def best_post_time(dates, views):
    if not dates or not views:
        return "Unknown"

    slots = {}
    for i, dt in enumerate(dates):
        try:
            hour = datetime.fromisoformat(dt.replace("Z", "")).hour
        except:
            continue
        slots.setdefault(hour, 0)
        slots[hour] += int(views[i])
    best = max(slots, key=slots.get)
    return f"{best}:00 - {best+1}:00 (Bangladesh Time)"

# ---------- MAIN SCRAPER ----------
def get_channel_info(username, host_url):
    username = clean_username(username)
    url = f"https://t.me/s/{username}"
    html = get_html(url)

    if not html or "tgme_page" not in html:
        return {"error": "Failed to fetch data from Telegram"}

    title = extract_text(r'og:title" content="([^"]+)"', html)
    picture = extract_text(r'og:image" content="([^"]+)"', html)
    bio = extract_text(r'og:description" content="([^"]+)"', html)
    category = extract_text(r'<div class="tgme_page_extra">([^<]+)', html)

    pfp_path = download_profile(picture, username)
    pfp_url = f"{host_url}/{pfp_path}"

    members = extract_text(r'(\d+)\s+subscribers', html)
    members = int(members) if members.isdigit() else "Unknown"

    post_dates = extract_all(r'datetime="([^"]+)"', html)
    post_views = extract_all(r'tgme_widget_message_views">(\d+)', html)
    post_links = extract_all(r'class="tgme_widget_message_date" href="([^"]+)"', html)

    if not post_dates:
        return {"error": "No posts found"}

    created = min(post_dates)
    age = calculate_age(created)

    last_post = post_dates[-1]
    last_dt = datetime.fromisoformat(last_post.replace("Z", "")) + timedelta(hours=6)
    last_post_date = last_dt.strftime("%Y-%m-%d %H:%M:%S")

    total_views = sum([int(v) for v in post_views])
    total_posts = len(post_dates)
    average_views = round(total_views / total_posts, 2)
    most_viewed = max([int(v) for v in post_views])
    mv_index = post_views.index(str(most_viewed))
    mv_link = post_links[mv_index] if mv_index < len(post_links) else "Unknown"

    best_time = best_post_time(post_dates[-10:], post_views[-10:])

    if members != "Unknown" and members > 0:
        active_percent = f"{round((average_views / members) * 100, 2)}%"
    else:
        active_percent = "Unknown"

    last5 = []
    for i in range(max(0, len(post_dates)-5), len(post_dates)):
        dt = datetime.fromisoformat(post_dates[i].replace("Z", "")) + timedelta(hours=6)
        last5.append({
            "date": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "views": int(post_views[i]),
            "link": post_links[i]
        })

    return {
        "username": username,
        "title": title,
        "pfp": pfp_url,
        "bio": bio,
        "category": category,
        "age": age,
        "members": members,
        "average_views": average_views,
        "active_percent": active_percent,
        "most_viewed": {"views": most_viewed, "link": mv_link},
        "best_time": best_time,
        "total_posts": total_posts,
        "last_post_date": last_post_date,
        "last5": last5
    }

@app.get("/")
def api():
    username = request.args.get("username")
    if not username:
        return jsonify({"error": "username missing!"})

    data = get_channel_info(username, request.host_url.strip("/"))
    return jsonify(data)

if __name__ == "__main__":
    app.run()