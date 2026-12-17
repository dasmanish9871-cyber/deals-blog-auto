import os
import re
import glob
import json
import time
import random
import urllib.parse
import asyncio
import requests
from datetime import datetime, timezone, timedelta
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from telethon import TelegramClient
from telethon.sessions import StringSession
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# --- Environment Secrets ---
API_ID = int(os.environ["TELEGRAM_API_ID"].strip())
API_HASH = os.environ["TELEGRAM_API_HASH"].strip()
SESSION_STR = os.environ["TELEGRAM_SESSION"].strip().replace(" ", "").replace("\n", "")
CHANNEL_USERNAME = "publiclinkmk"

PRIMARY_AI_KEY = os.environ.get("PRIMARY_AI_KEY", "").strip()
BACKUP_AI_KEY = os.environ.get("BACKUP_AI_KEY", "").strip()
IMGBB_API_KEY = os.environ["IMGBB_API_KEY"].strip()

SENDER_GMAIL = "manishkraja865@gmail.com"
GMAIL_APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"].strip().replace(" ", "")
BLOGGER_SECRET_EMAIL = os.environ["BLOGGER_SECRET_EMAIL"].strip()

PROTO = "https:" + "//"
BLOG_URL = PROTO + "mkofficiallinks." + "blogspot.com"
SMART_LINK = PROTO + "asiafilm." + "org/4/43349fd1330704e95bcc1d9cc955d248"

# --- Adsterra Ad Units ---
TOP_BANNER_728X90 = """
<div style="margin:16px auto;text-align:center;max-width:100%;overflow-x:auto;">
  <script>
    atOptions = {
      'key' : '93ab57165ce3755c3bbcffe3628b24c6',
      'format' : 'iframe',
      'height' : 90,
      'width' : 728,
      'params' : {}
    };
  </script>
  <script data-cfasync="false" src="https://bellnewyork.org/22/93ab57165ce3755c3bbcffe3628b24c6"></script>
</div>
"""

NATIVE_BANNER_HTML = """
<div style="margin:24px 0;text-align:center;">
  <script async fetchpriority="high" data-cfasync="false" src="https://bellnewyork.org/21/42bef45e5ac5aa303dcbb4d31eef86b1"></script>
  <div id="container-42bef45e5ac5aa303dcbb4d31eef86b1"></div>
</div>
"""

MID_BANNER_468X60 = """
<div style="margin:22px auto;text-align:center;max-width:100%;overflow-x:auto;">
  <script>
    atOptions = {
      'key' : '2051201732c8f6148c48ecf66ad880ea',
      'format' : 'iframe',
      'height' : 60,
      'width' : 468,
      'params' : {}
    };
  </script>
  <script data-cfasync="false" src="https://bellnewyork.org/22/2051201732c8f6148c48ecf66ad880ea"></script>
</div>
"""

BOTTOM_BANNER_300X250 = """
<div style="margin:24px auto;text-align:center;">
  <script>
    atOptions = {
      'key' : '919605ce774f5fa1accefa32517af066',
      'format' : 'iframe',
      'height' : 250,
      'width' : 300,
      'params' : {}
    };
  </script>
  <script data-cfasync="false" src="https://bellnewyork.org/22/919605ce774f5fa1accefa32517af066"></script>
</div>
"""

SOCIAL_AND_POPUNDER_SCRIPTS = """
<script data-cfasync="false" src="https://bellnewyork.org/14/053aa8edcf9fbb291117dabb7f31d4a2"></script>
<script data-cfasync="false" src="https://accountut.com/1/d72c256f8c25c82749785fd27f3da2cb"></script>
"""


def create_clean_product_card_image(img_bytes, discount_text="89% OFF"):
    base = Image.open(BytesIO(img_bytes)).convert("RGB")
    w, h = 1000, 1080
    canvas = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, w, 92], fill=(185, 28, 28))
    draw.rounded_rectangle([24, 114, w - 24, h - 110], radius=24, outline=(234, 179, 8), width=5)
    draw.rounded_rectangle([320, 145, 680, 210], radius=30, fill=(22, 163, 74))

    try:
        f_top = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f_pill = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        f_bot = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
    except Exception:
        f_top = f_pill = f_bot = ImageFont.load_default()

    draw.text((255, 28), "MEGA PRICE DROP ALERT", fill=(255, 255, 255), font=f_top)
    draw.text((415, 160), discount_text[:12], fill=(255, 255, 255), font=f_pill)

    base.thumbnail((760, 640), Image.Resampling.LANCZOS)
    x = (w - base.width) // 2
    y = 240 + (660 - base.height) // 2
    canvas.paste(base, (x, y))

    draw.rectangle([0, h - 92, w, h], fill=(15, 23, 42))
    draw.text((250, h - 62), "TAP TO CHECK FULL OFFER DETAILS", fill=(255, 255, 255), font=f_bot)

    out = BytesIO()
    canvas.save(out, format="JPEG", quality=93)
    out.seek(0)
    return out


def upload_to_imgbb(image_io):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    # 1. ImgBB
    if IMGBB_API_KEY:
        try:
            image_io.seek(0)
            resp = requests.post(
                PROTO + "api.imgbb." + "com/1/upload",
                data={"key": IMGBB_API_KEY},
                files={"image": ("product_showcase.jpg", image_io, "image/jpeg")},
                headers=headers,
                timeout=30
            )
            if resp.ok:
                return resp.json()["data"]["url"]
            print("ImgBB Error Response:", resp.status_code, resp.text)
        except Exception as e:
            print("ImgBB exception:", e)

    # 2. Catbox.moe
    try:
        image_io.seek(0)
        cb_resp = requests.post(
            "https://catbox.moe/user/api.php",
            data={"reqtype": "fileupload"},
            files={"fileToUpload": ("product_showcase.jpg", image_io, "image/jpeg")},
            headers=headers,
            timeout=30
        )
        if cb_resp.ok and cb_resp.text.strip().startswith("http"):
            return cb_resp.text.strip()
        print("Catbox fail:", cb_resp.status_code, cb_resp.text[:100])
    except Exception as e:
        print("Catbox error:", e)

    # 3. Litterbox (72h emergency backup)
    try:
        image_io.seek(0)
        lb_resp = requests.post(
            "https://litterbox.catbox.moe/resources/internals/api.php",
            data={"reqtype": "fileupload", "time": "72h"},
            files={"fileToUpload": ("product_showcase.jpg", image_io, "image/jpeg")},
            headers=headers,
            timeout=30
        )
        if lb_resp.ok and lb_resp.text.strip().startswith("http"):
            return lb_resp.text.strip()
        print("Litterbox fail:", lb_resp.status_code, lb_resp.text[:100])
    except Exception as e:
        print("Litterbox error:", e)

    raise RuntimeError("Sabhi image hosts upload fail hue!")
  
async def get_already_posted_ids(client):
    posted = set()
    # 1. Blogger feed se check karein (max-results 150)
    try:
        r = requests.get(f"{BLOG_URL}/feeds/posts/default?max-results=150", timeout=15)
        posted.update(re.findall(r"t\.me/publiclinkmk/(\d+)", r.text))
    except Exception:
        pass

    # 2. Telegram Saved Messages ("me") se check karein (pakka record)
    try:
        async for msg in client.iter_messages("me", limit=200):
            if msg.text and "t.me/publiclinkmk/" in msg.text:
                posted.update(re.findall(r"t\.me/publiclinkmk/(\d+)", msg.text))
    except Exception:
        pass

    return posted


def get_latest_published_post_url():
    try:
        r = requests.get(f"{BLOG_URL}/feeds/posts/default?alt=json&max-results=1", timeout=15)
        data = r.json()
        entries = data.get("feed", {}).get("entry", [])
        if entries:
            for link in entries[0].get("link", []):
                if link.get("rel") == "alternate":
                    return link.get("href", BLOG_URL)
    except Exception:
        pass
    return BLOG_URL


def extract_json_safely(raw_text):
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start:end + 1]
    return json.loads(cleaned, strict=False)
  
HF_API_KEY = os.environ.get("HF_API_KEY", "").strip()

def generate_and_upload_image(prompt_text, width=860, height=520):
    # 1. Primary: Pollinations.ai
    try:
        seed = random.randint(1000, 999999)
        q = urllib.parse.quote(prompt_text)
        p_url = PROTO + "image.pollinations." + f"ai/prompt/{q}?width={width}&height={height}&nologo=true&seed={seed}"
        resp = requests.get(p_url, timeout=40)
        if resp.ok and len(resp.content) > 15000:
            return upload_to_imgbb(BytesIO(resp.content))
    except Exception as e:
        print(f"Pollinations fail: {e}")

    # 2. Backup: Hugging Face (FLUX.1-schnell)
    if HF_API_KEY:
        try:
            print("Backup Image AI (Hugging Face) par switch kar rahe hain...")
            hf_url = PROTO + "router.huggingface." + "co/hf-inference/models/black-forest-labs/FLUX.1-schnell"
            headers = {"Authorization": f"Bearer {HF_API_KEY}"}
            r = requests.post(hf_url, headers=headers, json={"inputs": prompt_text}, timeout=60)
            if r.ok and len(r.content) > 15000:
                return upload_to_imgbb(BytesIO(r.content))
            else:
                print(f"HF fail HTTP {r.status_code}: {r.text[:100]}")
        except Exception as e:
            print(f"HF error: {e}")

    return ""

def ask_ai_with_fallback(prompt, expect_json=True):
    errors = []
    if PRIMARY_AI_KEY:
        base_url = PROTO + "generativelanguage." + "googleapis" + ".com/v1beta/models/"
        for g_model in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.0-flash"]:
            for attempt in range(2):
                try:
                    print(f"Primary AI ({g_model}) try {attempt+1}...")
                    url = base_url + f"{g_model}:generateContent?key=" + PRIMARY_AI_KEY
                    gen_cfg = {"maxOutputTokens": 8192, "temperature": 0.75}
                    if expect_json:
                        gen_cfg["responseMimeType"] = "application/json"
                    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg}
                    resp = requests.post(url, json=payload, timeout=90)
                    if resp.ok:
                        raw = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text")
                        if raw and isinstance(raw, str):
                            return extract_json_safely(raw) if expect_json else raw
                    errors.append(f"{g_model} HTTP {resp.status_code}")
                    if resp.status_code in (429, 503):
                        time.sleep(8)
                        continue
                    break
                except Exception as e:
                    errors.append(f"{g_model}: {e}")
                    break

    print(f"Primary AI busy/fail ({' | '.join(errors)}). Backup AI (OpenRouter) par switch kar rahe hain...")
    if not BACKUP_AI_KEY:
        raise RuntimeError(f"Primary fail aur BACKUP_AI_KEY missing: {' | '.join(errors)}")

    clean_key = "sk-" + BACKUP_AI_KEY[3:] if BACKUP_AI_KEY.lower().startswith("sk-") else BACKUP_AI_KEY
    or_url = PROTO + "openrouter." + "ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {clean_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": BLOG_URL,
        "X-Title": "MK Official Deals"
    }
    or_models = [
        "openrouter/free",
        "qwen/qwen3-coder:free",
        "deepseek/deepseek-r1-0528:free"
    ]
    for model_name in or_models:
        try:
            print(f"OpenRouter model try kar rahe hain: {model_name}")
            payload = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 5000,
                "temperature": 0.75
            }
            resp = requests.post(or_url, headers=headers, json=payload, timeout=90)
            if not resp.ok:
                errors.append(f"{model_name} HTTP {resp.status_code}: {resp.text[:120]}")
                continue
            msg_obj = resp.json().get("choices", [{}])[0].get("message", {})
            raw = msg_obj.get("content")
            if not raw or not isinstance(raw, str):
                errors.append(f"{model_name}: empty content")
                continue
            return extract_json_safely(raw) if expect_json else raw
        except Exception as e:
            errors.append(f"{model_name} err: {e}")

    raise RuntimeError("Sabhi AI models fail hue -> " + " | ".join(errors))
def generate_content(deal_text, direct_tg_post_url, main_img_url, discount_pct):
    meta_prompt = f"""
Analyze this Telegram product deal and extract structured details. Return ONLY valid JSON with these 8 keys (no raw newlines inside strings):
- "is_single_specific_product": true ONLY if this is a specific physical product (like glasses, watch, earbuds, shoes, shirt, mixer, trimmer, bag, mobile accessory), OR false if it is just a generic storewide sale banner ("Myntra Loot", "Amazon Sale", "Flat 90% off on Store", coupon code, or non-product post)
- "blog_title": Natural, specific product title (50-68 chars, naming the actual product and deal, e.g., "Lenskart Blu Anti-Glare Computer Glasses at 89% Off Review")
- "product_short_name": Exact 3-5 word English name of the physical product (e.g., "transparent frame anti glare glasses")
- "visual_prompt_1": Detailed English image prompt for a realistic lifestyle photo of this exact product being used in daily life
- "visual_prompt_2": Detailed English image prompt for a clean close-up studio detail shot highlighting the build quality and features of this exact product
- "offer_price": Deal price (e.g., "₹499" or "Special Offer Price")
- "mrp_price": Original MRP (e.g., "₹3,500" or "Regular Price")
- "faqs": Array of 4 realistic Indian buyer Q&A objects: [{{"q": "Question?", "a": "Short 2-3 sentence honest answer."}}]

DEAL TEXT:
{deal_text}
"""
    data = ask_ai_with_fallback(meta_prompt, expect_json=True)

    if not data.get("is_single_specific_product", True):
        raise ValueError("Generic store/logo banner skipped (not a single specific product).")

    p1 = f"{data.get('visual_prompt_1', data.get('product_short_name', 'modern product'))}, realistic photography, natural lighting"
    p2 = f"{data.get('visual_prompt_2', data.get('product_short_name', 'modern product'))}, macro studio detail shot"
    mid_img_1 = generate_and_upload_image(p1, 860, 520)
    mid_img_2 = generate_and_upload_image(p2, 860, 520)

    themes = [
        {"accent": "#16a34a", "bg_soft": "#f0fdf4", "angle": "Practical Daily-Use & Comfort Review"},
        {"accent": "#2563eb", "bg_soft": "#eff6ff", "angle": "Smart Buyer's Value-for-Money Breakdown"},
        {"accent": "#0d9488", "bg_soft": "#f0fdfa", "angle": "Hands-On Quality & Durability Deep-Dive"},
        {"accent": "#d97706", "bg_soft": "#fffbeb", "angle": "Honest Price-Drop Reality Check"}
    ]
    chosen_theme = random.choice(themes)
    accent = chosen_theme["accent"]
    bg_soft = chosen_theme["bg_soft"]

    article_prompt = f"""
You are a trusted Indian consumer product reviewer writing in the style of "{chosen_theme['angle']}".
Write a natural, mobile-friendly, human-sounding review about this specific product:

DEAL DETAILS:
{deal_text}

STRICT RULES:
1. Length: Write naturally between **750 and 1,050 words** (minimum 700 words, NEVER stretch or repeat fluff just to make it longer).
2. Conversational Hinglish + Clear English: Start with a relatable Indian hook (like explaining who actually needs this product in daily life), mixing natural English with easy Hindi/Hinglish words just like a real Indian buyer talking to a friend.
3. Short Mobile-Friendly Paragraphs: Keep every `<p>` tag strictly **2 to 4 lines (35-55 words)** so mobile readers read smoothly without fatigue.
4. Clean HTML ONLY: Return ONLY valid HTML tags (`<h2>`, `<h3>`, `<p>`, `<ul><li>`, `<blockquote>`, `<table>`, and the two exact `[[IMAGE_1]]` and `[[IMAGE_2]]` placeholders). Do NOT include `<html>`, `<body>`, or markdown fences.
5. Place `[[IMAGE_1]]` naturally after the 2nd section (where you discuss real-life usage), and place `[[IMAGE_2]]` after the 4th section (where you discuss build quality/features).
6. Inline Styling for Clean Look:
   - Headings: `<h2 style="font-size:21px;line-height:1.35;color:#0f172a;font-weight:800;margin:26px 0 10px 0;">...</h2>`
   - Paragraphs: `<p style="font-size:16px;line-height:1.75;color:#334155;margin:0 0 14px 0;">...</p>`
   - Buyer Note Quote: `<blockquote style="border-left:4px solid {accent};background:{bg_soft};padding:12px 16px;margin:18px 0;font-style:italic;color:#1e293b;font-size:15.5px;border-radius:0 8px 8px 0;">...</blockquote>`
   - Comparison Table: `<table style="width:100%;border-collapse:collapse;margin:20px 0;font-size:14.5px;border:1px solid #cbd5e1;">...</table>`
7. Do NOT put any URLs or buy buttons inside the article text.
"""
    article_html = ask_ai_with_fallback(article_prompt, expect_json=False).strip()
    article_html = re.sub(r"^```(?:html)?\s*", "", article_html)
    article_html = re.sub(r"\s*```$", "", article_html)

    img_block_1 = ""
    if mid_img_1:
        img_block_1 = f"""
    <figure style="margin:22px 0;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;background:#f8fafc;text-align:center;">
      <img src="{mid_img_1}" alt="{data.get('product_short_name', 'Product')} in daily use" style="width:100%;max-height:400px;object-fit:cover;display:block;" />
      <figcaption style="padding:8px 12px;font-size:12.5px;color:#475569;background:#f1f5f9;">
        Everyday Look & Usage: {data.get('product_short_name', 'Product')}
      </figcaption>
    </figure>
    """

    img_block_2 = ""
    if mid_img_2:
        img_block_2 = f"""
    <figure style="margin:22px 0;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;background:#f8fafc;text-align:center;">
      <img src="{mid_img_2}" alt="{data.get('product_short_name', 'Product')} close-up details" style="width:100%;max-height:400px;object-fit:cover;display:block;" />
      <figcaption style="padding:8px 12px;font-size:12.5px;color:#475569;background:#f1f5f9;">
        Build Quality & Design Close-Up
      </figcaption>
    </figure>
    """

    if "[[IMAGE_1]]" in article_html:
        article_html = article_html.replace("[[IMAGE_1]]", img_block_1)
    else:
        article_html = img_block_1 + article_html

    if "[[IMAGE_2]]" in article_html:
        article_html = article_html.replace("[[IMAGE_2]]", img_block_2)
    else:
        article_html = article_html + img_block_2

    faq_items_html = ""
    for item in data.get("faqs", []):
        q_text = item.get("q", "")
        a_text = item.get("a", "")
        faq_items_html += f"""
        <details style="border:1px solid #e2e8f0;border-radius:8px;margin-bottom:10px;background:#ffffff;overflow:hidden;">
          <summary style="padding:12px 15px;font-weight:700;font-size:15px;color:#0f172a;cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;background:#f8fafc;">
            <span>{q_text}</span>
            <span style="font-size:18px;font-weight:bold;color:{accent};margin-left:10px;">+</span>
          </summary>
          <div style="padding:12px 15px;font-size:14.5px;line-height:1.65;color:#334155;border-top:1px solid #e2e8f0;background:#ffffff;">
            {a_text}
          </div>
        </details>
        """

    full_html = f"""
    <article style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1e293b;max-width:760px;margin:0 auto;padding:2px;">

      <figure style="margin:0 0 18px 0;border:1px solid #e2e8f0;border-radius:14px;overflow:hidden;background:#ffffff;box-shadow:0 4px 12px rgba(15,23,42,0.05);">
        <div style="text-align:center;background:#ffffff;">
          <img src="{main_img_url}" alt="{data['blog_title']}" style="width:100%;max-height:520px;object-fit:contain;display:block;margin:0 auto;" />
        </div>
        <figcaption style="padding:10px 14px;background:#f8fafc;border-top:1px solid #e2e8f0;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
          <div>
            <strong style="font-size:18px;color:#0f172a;">{data.get('offer_price', 'Special Deal')}</strong>
            <span style="font-size:13px;color:#64748b;text-decoration:line-through;margin-left:6px;">{data.get('mrp_price', '')}</span>
          </div>
          <span style="background:{bg_soft};color:{accent};border:1px solid {accent};font-size:12px;font-weight:700;padding:3px 10px;border-radius:20px;">
            {discount_pct}% OFF • Verified Drop
          </span>
        </figcaption>
      </figure>

      {TOP_BANNER_728X90}

      <div style="margin-top:8px;">
        {article_html}
      </div>

      {NATIVE_BANNER_HTML}

      <section style="margin:26px 0;">
        <h2 style="font-size:20px;color:#0f172a;margin:0 0 12px 0;border-bottom:2px solid #e2e8f0;padding-bottom:6px;">
          Common Buyer Questions
        </h2>
        {faq_items_html}
      </section>

      {MID_BANNER_468X60}

      <div style="background:{bg_soft};border:1px solid #cbd5e1;border-radius:12px;padding:18px 16px;text-align:center;margin:24px 0;">
        <p style="margin:0 0 12px 0;font-size:14.5px;color:#334155;font-weight:600;">
          Want to check current stock, sizes, or grab more similar deals?
        </p>
        <div style="display:flex;justify-content:center;gap:10px;flex-wrap:wrap;">
          <a href="{direct_tg_post_url}" target="_blank" rel="nofollow noopener" style="display:inline-block;background:{accent};color:#ffffff;padding:10px 20px;font-size:14px;font-weight:700;border-radius:8px;text-decoration:none;">
            🛒 Check This Deal →
          </a>
          <a href="{SMART_LINK}" target="_blank" rel="nofollow sponsored noopener" style="display:inline-block;background:#0f172a;color:#ffffff;padding:10px 20px;font-size:14px;font-weight:700;border-radius:8px;text-decoration:none;">
            🔥 Buy More Deals
          </a>
        </div>
      </div>

      {BOTTOM_BANNER_300X250}

      <footer style="font-size:12px;color:#64748b;border-top:1px solid #e2e8f0;padding-top:12px;margin-top:20px;line-height:1.6;">
        <strong>Note:</strong> Prices and discounts change rapidly based on seller stock. Some links may earn a small commission at no extra cost to you.
      </footer>

    </article>
    {SOCIAL_AND_POPUNDER_SCRIPTS}
    """

    return {
        "blog_title": data["blog_title"],
        "html_body": full_html
    }


def publish_to_blogger(title, html_body):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = title
    msg["From"] = SENDER_GMAIL
    msg["To"] = BLOGGER_SECRET_EMAIL
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(SENDER_GMAIL, GMAIL_APP_PASSWORD)
        server.sendmail(SENDER_GMAIL, BLOGGER_SECRET_EMAIL, msg.as_string())


async def cleanup_old_trash(client, days=30):
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
    try:
        async for msg in client.iter_messages("me", limit=150):
            if msg.date and msg.date < cutoff_date:
                if msg.text and "Blog Post" in msg.text:
                    await msg.delete()
    except Exception:
        pass

    for ext in ("*.jpg", "*.jpeg", "*.png", "*.tmp"):
        for f in glob.glob(ext):
            try:
                os.remove(f)
            except Exception:
                pass


async def main():
    client = TelegramClient(StringSession(SESSION_STR), API_ID, API_HASH)
    await client.start()

    posted_ids = await get_already_posted_ids(client)
    print(f"Already posted IDs mile: {len(posted_ids)}")

    await cleanup_old_trash(client, days=30)

    BLOCKED_WORDS = (
        "credit card", "debit card", "indusind", "hdfc", "icici", "sbi card",
        "axis bank", "kotak", "lifetime free", "cibil", "loan", "demat",
        "kyc", "account", "recharge", "cashback app", "refer and earn", "upi",
        "bookmyshow", "flight", "air india", "indigo", "loot over", "sale live",
        "mega sale", "storewide", "coupon code"
    )

    candidates = []
    async for msg in client.iter_messages(CHANNEL_USERNAME, limit=30):
        if str(msg.id) in posted_ids:
            continue
        if msg.photo and msg.text and "t.me" not in msg.text.lower()[:30]:
            low_text = msg.text.lower()
            if any(bad in low_text for bad in BLOCKED_WORDS):
                continue
            match = re.search(r"(\d{2})\s*%", msg.text)
            disc = int(match.group(1)) if match else 50
            candidates.append((disc, msg))

    candidates.sort(key=lambda x: x[0], reverse=True)

    published_done = False
    for best_discount, best_msg in candidates:
        try:
            direct_post_link = PROTO + f"t.me/{CHANNEL_USERNAME}/{best_msg.id}"
            photo_bytes = await best_msg.download_media(bytes)

                        # Check: kya photo sirf plain logo banner hai (zyada white pixels)?
            im_check = Image.open(BytesIO(photo_bytes)).convert("RGB").resize((120, 120))
            px = list(im_check.getdata())
            white_ratio = sum(1 for r, g, b in px if r > 235 and g > 235 and b > 235) / len(px)

            if white_ratio > 0.72:
                print(f"Post {best_msg.id}: Plain logo/white banner mila ({white_ratio:.0%}), AI product photo use kar rahe hain...")
                prod_hint = re.sub(r"[^a-zA-Z0-9\s]", " ", best_msg.text.splitlines()[0])[:60]
                ai_main_q = urllib.parse.quote(f"{prod_hint}, realistic commercial product photography, clean studio lighting, no text, no logo")
                ai_main_url = PROTO + "image.pollinations." + f"ai/prompt/{ai_main_q}?width=1000&height=1000&nologo=true&seed={random.randint(1000,999999)}"
                try:
                    ai_bytes = requests.get(ai_main_url, timeout=45).content
                    clean_img_io = create_clean_product_card_image(ai_bytes, f"{best_discount}% OFF")
                    final_img_url = upload_to_imgbb(clean_img_io)
                except Exception:
                    final_img_url = ai_main_url
            else:
                clean_img_io = create_clean_product_card_image(photo_bytes, f"{best_discount}% OFF")
                final_img_url = upload_to_imgbb(clean_img_io)

            content = generate_content(best_msg.text, direct_post_link, final_img_url, best_discount)

            publish_to_blogger(content["blog_title"], content["html_body"])
            print(f"सफलतापूर्वक पब्लिश हुआ: {content['blog_title']}")

            await asyncio.sleep(6)
            published_blog_link = get_latest_published_post_url()

            ist_tz = timezone(timedelta(hours=5, minutes=30))
            now_ist = datetime.now(ist_tz)
            days_hi = {
                "Monday": "सोमवार", "Tuesday": "मंगलवार", "Wednesday": "बुधवार",
                "Thursday": "गुरुवार", "Friday": "शुक्रवार", "Saturday": "शनिवार", "Sunday": "रविवार"
            }
            day_name_hi = days_hi.get(now_ist.strftime("%A"), now_ist.strftime("%A"))
            publish_time_str = now_ist.strftime(f"%d/%m/%Y ({day_name_hi}) - %I:%M %p IST")

            hindi_notification = (
                f"📝 **Blog Post**\n\n"
                f"✅ आपकी वेबसाइट पर एक नई प्रोडक्ट डील पब्लिश हो गई है!\n\n"
                f"📌 **पोस्ट का शीर्षक:** {content['blog_title']}\n"
                f"🔥 **डिस्काउंट:** {best_discount}% तक की छूट\n"
                f"📅 **पब्लिश समय:** {publish_time_str}\n\n"
                f"🌐 **ब्लॉग पोस्ट का लिंक:**\n{published_blog_link}\n\n"
                f"🛒 **प्रोडक्ट लिंक (Telegram पोस्ट):**\n{direct_post_link}"
            )

            await client.send_message("me", hindi_notification, link_preview=False)
            print("Telegram Saved Messages में हिंदी नोटिफिकेशन भेज दिया गया है।")
            published_done = True
            break
        except ValueError as skip_err:
            print(f"Post {best_msg.id} skip kiya gaya: {skip_err}")
            continue

    if not published_done:
        print("कोई नई उपयुक्त सिंगल-प्रोडक्ट डील नहीं मिली।")

    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
