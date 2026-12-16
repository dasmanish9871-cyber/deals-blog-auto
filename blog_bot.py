import os
import re
import glob
import json
import time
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

BLOG_URL = "https://" + "mkofficiallinks.blogspot.com"
SMART_LINK = "https://" + "asiafilm.org/4/43349fd1330704e95bcc1d9cc955d248"

# --- Adsterra Ad Units ---
TOP_BANNER_728X90 = """
<div style="margin:12px auto 18px auto;text-align:center;max-width:100%;overflow-x:auto;">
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
<div style="margin:26px 0;text-align:center;">
  <script async fetchpriority="high" data-cfasync="false" src="https://bellnewyork.org/21/42bef45e5ac5aa303dcbb4d31eef86b1"></script>
  <div id="container-42bef45e5ac5aa303dcbb4d31eef86b1"></div>
</div>
"""

MID_BANNER_468X60 = """
<div style="margin:24px auto;text-align:center;max-width:100%;overflow-x:auto;">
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
<div style="margin:26px auto;text-align:center;">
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


def create_clean_product_card_image(img_bytes, discount_text="PRICE DROP"):
    base = Image.open(BytesIO(img_bytes)).convert("RGB")
    w, h = 1000, 1000
    canvas = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([14, 14, w - 14, h - 14], outline=(226, 232, 240), width=4)
    base.thumbnail((830, 830), Image.Resampling.LANCZOS)
    x = (w - base.width) // 2
    y = (h - base.height) // 2 + 20
    canvas.paste(base, (x, y))

    draw.rounded_rectangle([38, 38, 300, 106], radius=14, fill=(15, 23, 42))
    try:
        f_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except Exception:
        f_badge = ImageFont.load_default()
    draw.text((64, 54), discount_text[:12], fill=(255, 255, 255), font=f_badge)

    out = BytesIO()
    canvas.save(out, format="JPEG", quality=93)
    out.seek(0)
    return out


def upload_to_imgbb(image_io):
    imgbb_endpoint = "https://" + "api.imgbb.com/1/upload"
    resp = requests.post(
        imgbb_endpoint,
        data={"key": IMGBB_API_KEY},
        files={"image": ("product_showcase.jpg", image_io, "image/jpeg")},
        timeout=30
    )
    resp.raise_for_status()
    return resp.json()["data"]["url"]


def get_already_posted_ids():
    try:
        r = requests.get(f"{BLOG_URL}/feeds/posts/default?max-results=40", timeout=15)
        return set(re.findall(r"t\.me/publiclinkmk/(\d+)", r.text))
    except Exception:
        return set()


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


def ask_ai_with_fallback(prompt, expect_json=True):
    errors = []
    if PRIMARY_AI_KEY:
        base_url = "https://" + "[generativelanguage.googleapis.com/v1beta/models/](https://generativelanguage.googleapis.com/v1beta/models/)"
        for g_model in ["gemini-3.5-flash-lite", "gemini-2.5-flash"]:
            try:
                print(f"Primary AI ({g_model}) se request bhej rahe hain...")
                url = base_url + f"{g_model}:generateContent?key=" + PRIMARY_AI_KEY
                gen_cfg = {"maxOutputTokens": 8192, "temperature": 0.7}
                if expect_json:
                    gen_cfg["responseMimeType"] = "application/json"
                payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg}
                resp = requests.post(url, json=payload, timeout=90)
                if resp.ok:
                    raw = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text")
                    if raw and isinstance(raw, str):
                        return extract_json_safely(raw) if expect_json else raw
                errors.append(f"{g_model} HTTP {resp.status_code}")
            except Exception as e:
                errors.append(f"{g_model}: {e}")

    print(f"Primary AI busy/fail ({' | '.join(errors)}). Backup AI (OpenRouter) par switch kar rahe hain...")
    if not BACKUP_AI_KEY:
        raise RuntimeError(f"Primary fail aur BACKUP_AI_KEY missing: {' | '.join(errors)}")

    clean_key = "sk-" + BACKUP_AI_KEY[3:] if BACKUP_AI_KEY.lower().startswith("sk-") else BACKUP_AI_KEY
    or_url = "https://" + "openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {clean_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": BLOG_URL,
        "X-Title": "MK Official Deals"
    }
    or_models = [
        "google/gemma-3-27b-it:free",
        "meta-llama/llama-3.3-70b-instruct:free",
        "mistralai/mistral-small-3.1-24b-instruct:free"
    ]
    for model_name in or_models:
        try:
            print(f"OpenRouter model try kar rahe hain: {model_name}")
            payload = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 6000,
                "temperature": 0.7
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
Extract clean e-commerce product information from this Telegram deal. Return ONLY valid JSON with these 6 keys (no raw newlines inside strings):
- "blog_title": Engaging, curiosity-driven product review & deal headline (55-70 chars, e.g., "Why This [Product] at [Discount]% Off Is Catching Everyone's Eye")
- "lead_hook": One crisp, natural 1-line subtitle (12-18 words) summarizing why this price drop matters right now
- "product_short_name": Clean 3-5 word English product name for studio 3D product render
- "offer_price": Extracted deal price (e.g., "₹499" or "Limited Deal Price")
- "mrp_price": Extracted regular MRP (e.g., "₹1,999" or "Regular Retail Price")
- "faqs": Array of 5 realistic Indian buyer Q&A objects: [{{"q": "Question?", "a": "Clear, honest, short 2-3 sentence answer."}}]

DEAL TEXT:
{deal_text}
"""
    data = ask_ai_with_fallback(meta_prompt, expect_json=True)

    article_prompt = f"""
You are a senior consumer tech & lifestyle editor writing a crisp, magazine-quality product deep-dive & buyer's verdict (inspired by clean editorial storytelling—easy to read on mobile, zero fluff, genuinely helpful so the reader stays till the end).

DEAL DETAILS:
{deal_text}

STRICT WRITING & FORMATTING RULES:
1. Length: Write **1,300 to 1,700 words** of high-retention, human-sounding editorial review in clear English mixed naturally with simple conversational Hinglish phrases where relatable.
2. Short, Scannable Paragraphs: Every `<p>` paragraph MUST be **3 to 4 lines maximum (45-65 words)** with generous breathing room. Never write giant walls of text.
3. Clean Editorial HTML ONLY: Output ONLY valid HTML tags (`<h2>`, `<h3>`, `<p>`, `<ul><li>`, `<blockquote>`, and one clean comparison `<table>`). Do NOT include `<html>`, `<body>`, markdown code fences, or any commentary outside the article.
4. Use these exact inline styles so it looks ultra-clean on both mobile and desktop:
   - For main section headings: `<h2 style="font-size:23px;line-height:1.35;color:#0f172a;font-weight:800;margin:30px 0 12px 0;">...</h2>`
   - For subheadings: `<h3 style="font-size:18px;line-height:1.4;color:#1e293b;font-weight:700;margin:22px 0 8px 0;">...</h3>`
   - For paragraphs: `<p style="font-size:16.5px;line-height:1.78;color:#334155;margin:0 0 16px 0;">...</p>`
   - For a realistic buyer insight pull-quote (include 1 or 2): `<blockquote style="border-left:4px solid #16a34a;background:#f8fafc;padding:14px 18px;margin:22px 0;font-style:italic;color:#1e293b;font-size:16px;border-radius:0 8px 8px 0;">...</blockquote>`
   - For the comparison table: `<table style="width:100%;border-collapse:collapse;margin:24px 0;font-size:15px;border:1px solid #cbd5e1;">...</table>`
5. Structure the article in this engaging flow (do NOT put any external links inside the body):
   - **Introduction: What Makes This Deal Worth Looking At?** (Hook the reader with the real problem this product solves and why the current price drop stands out)
   - **Real-World Design & Everyday Usability** (How it actually feels and performs in daily Indian conditions)
   - **Key Features & Price-to-Value Breakdown** (Include a clean HTML table comparing Regular Market Price vs Current Deal Offer, Key Highlights, and Best Use Case)
   - **3 Common Myths vs. Reality Before You Buy** (Honest, practical clarity so the buyer knows exact expectations)
   - **Who Should Buy It — And Who Should Skip It?** (Balanced Pros & Cons)
   - **Final Verdict: Is This Deal Actually Worth Grabbing Today?** (Wrap up clearly so the reader is ready to click the deal button right below)
"""
    article_html = ask_ai_with_fallback(article_prompt, expect_json=False).strip()
    article_html = re.sub(r"^```(?:html)?\s*", "", article_html)
    article_html = re.sub(r"\s*```$", "", article_html)

    clean_prod_query = urllib.parse.quote(
        f"3D studio product photography of {data.get('product_short_name', 'modern consumer product')}, clean editorial lighting, soft neutral studio background, ultra sharp commercial render"
    )
    img_base = "https://" + "image.pollinations.ai/prompt/"
    extra_3d_img_url = img_base + clean_prod_query + "?width=900&height=600&nologo=true&seed=42"

    faq_items_html = ""
    for item in data.get("faqs", []):
        q_text = item.get("q", "")
        a_text = item.get("a", "")
        faq_items_html += f"""
        <details style="border:1px solid #e2e8f0;border-radius:10px;margin-bottom:10px;background:#ffffff;overflow:hidden;">
          <summary style="padding:14px 16px;font-weight:700;font-size:15.5px;color:#0f172a;cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;background:#f8fafc;">
            <span>{q_text}</span>
            <span style="font-size:20px;font-weight:bold;color:#16a34a;margin-left:12px;">+</span>
          </summary>
          <div style="padding:14px 16px;font-size:15px;line-height:1.7;color:#334155;border-top:1px solid #e2e8f0;background:#ffffff;">
            {a_text}
          </div>
        </details>
        """

    full_html = f"""
    <article style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1e293b;max-width:780px;margin:0 auto;padding:4px 2px;">

      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid #e2e8f0;">
        <a href="{BLOG_URL}" target="_blank" style="background:#0f172a;color:#ffffff;font-size:12px;font-weight:600;padding:5px 12px;border-radius:20px;text-decoration:none;">
          🌐 MK Official Deals
        </a>
        <span style="font-size:12px;color:#16a34a;font-weight:700;">✔ Verified Price Drop • {discount_pct}% OFF</span>
      </div>

      <p style="font-size:18px;line-height:1.5;color:#16a34a;font-weight:700;margin:0 0 16px 0;">
        {data.get('lead_hook', 'A closer, honest look at whether this sudden price drop is genuinely worth your money.')}
      </p>

      {TOP_BANNER_728X90}

      <figure style="margin:18px 0 24px 0;border:1px solid #e2e8f0;border-radius:14px;overflow:hidden;background:#ffffff;box-shadow:0 4px 14px rgba(15,23,42,0.05);">
        <div style="text-align:center;background:#ffffff;padding:10px;">
          <img src="{main_img_url}" alt="{data['blog_title']}" style="max-width:100%;max-height:460px;border-radius:10px;object-fit:contain;" />
        </div>
        <figcaption style="padding:12px 16px;background:#f8fafc;border-top:1px solid #e2e8f0;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <span style="font-size:12px;color:#64748b;display:block;">Current Deal Snapshot</span>
            <strong style="font-size:20px;color:#0f172a;">{data.get('offer_price', 'Special Deal')}</strong>
            <span style="font-size:13.5px;color:#64748b;text-decoration:line-through;margin-left:6px;">{data.get('mrp_price', '')}</span>
          </div>
          <span style="background:#dcfce7;color:#15803d;font-size:12.5px;font-weight:700;padding:5px 12px;border-radius:20px;">
            Save ~{discount_pct}% Today
          </span>
        </figcaption>
      </figure>

      {NATIVE_BANNER_HTML}

      <div style="margin-top:10px;">
        {article_html}
      </div>

      <figure style="margin:28px 0;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;background:#f8fafc;text-align:center;">
        <img src="{extra_3d_img_url}" alt="Studio View - {data.get('product_short_name', 'Product')}" style="width:100%;max-height:420px;object-fit:cover;display:block;" />
        <figcaption style="padding:10px 14px;font-size:12.5px;color:#475569;background:#f1f5f9;">
          Editorial Product Visual: <strong>{data.get('product_short_name', 'Featured Product')}</strong>
        </figcaption>
      </figure>

      {MID_BANNER_468X60}

      <div style="background:linear-gradient(135deg,#0f172a,#1e293b);color:#ffffff;border-radius:14px;padding:24px 20px;text-align:center;margin:30px 0;box-shadow:0 8px 20px rgba(15,23,42,0.15);">
        <span style="background:#16a34a;color:#ffffff;font-size:11.5px;font-weight:700;padding:4px 12px;border-radius:20px;text-transform:uppercase;letter-spacing:0.5px;">
          Direct Store Link Ready
        </span>
        <h3 style="margin:12px 0 8px 0;color:#ffffff;font-size:21px;line-height:1.35;">
          Want to Check Live Stock & Claim This {discount_pct}% Discount?
        </h3>
        <p style="margin:0 0 18px 0;font-size:15px;color:#cbd5e1;line-height:1.6;">
          We have pinned this exact deal post on our official Telegram channel with the direct Flipkart / Amazon store link so you don't have to search manually.
        </p>
        <a href="{direct_tg_post_url}" target="_blank" rel="nofollow noopener" style="display:inline-block;background:#ffd814;color:#0f172a;padding:15px 30px;font-size:16.5px;font-weight:800;border-radius:30px;text-decoration:none;box-shadow:0 4px 12px rgba(255,216,20,0.35);">
          🛒 View Deal & Direct Link on Telegram →
        </a>
      </div>

      <section style="margin:32px 0;">
        <h2 style="font-size:22px;color:#0f172a;margin:0 0 14px 0;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">
          Frequently Asked Questions
        </h2>
        {faq_items_html}
      </section>

      <div style="background:#f8fafc;border:1px solid #e2e8f0;padding:16px;border-radius:10px;text-align:center;margin:22px 0;">
        <span style="font-size:14.5px;color:#334155;display:block;margin-bottom:10px;font-weight:600;">
          Looking for more verified price drops & daily loot deals?
        </span>
        <a href="{SMART_LINK}" target="_blank" rel="nofollow sponsored noopener" style="background:#16a34a;color:#ffffff;padding:11px 24px;text-decoration:none;border-radius:8px;font-weight:700;display:inline-block;font-size:14.5px;">
          🔥 Explore Today's Top Deals
        </a>
      </div>

      {BOTTOM_BANNER_300X250}

      <footer style="font-size:12.5px;color:#64748b;border-top:1px solid #e2e8f0;padding-top:14px;margin-top:24px;line-height:1.6;">
        <strong>Editorial Disclosure:</strong> E-commerce prices and discount percentages change rapidly based on seller stock. Clicking the Telegram button takes you directly to our verified channel post containing the official store link. Some links may earn us a small affiliate commission at zero extra cost to you.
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
    posted_ids = get_already_posted_ids()
    client = TelegramClient(StringSession(SESSION_STR), API_ID, API_HASH)
    await client.start()

    await cleanup_old_trash(client, days=30)

    BLOCKED_WORDS = (
        "credit card", "debit card", "indusind", "hdfc", "icici", "sbi card",
        "axis bank", "kotak", "lifetime free", "cibil", "loan", "demat",
        "kyc", "account", "recharge", "cashback app", "refer and earn", "upi",
        "bookmyshow", "flight", "air india", "indigo"
    )

    best_msg = None
    best_discount = 0

    async for msg in client.iter_messages(CHANNEL_USERNAME, limit=25):
        if str(msg.id) in posted_ids:
            continue
        if msg.photo and msg.text and "t.me" not in msg.text.lower()[:30]:
            low_text = msg.text.lower()
            if any(bad in low_text for bad in BLOCKED_WORDS):
                continue
            match = re.search(r"(\d{2})\s*%", msg.text)
            disc = int(match.group(1)) if match else 50
            if disc >= best_discount:
                best_discount = disc
                best_msg = msg

    if not best_msg:
        print("कोई नई उपयुक्त प्रोडक्ट डील नहीं मिली।")
        await client.disconnect()
        return

    direct_post_link = "https://" + f"t.me/{CHANNEL_USERNAME}/{best_msg.id}"
    photo_bytes = await best_msg.download_media(bytes)

    clean_img_io = create_clean_product_card_image(photo_bytes, f"{best_discount}% OFF")
    final_img_url = upload_to_imgbb(clean_img_io)

    content = generate_content(best_msg.text, direct_post_link, final_img_url, best_discount)

    publish_to_blogger(content["blog_title"], content["html_body"])
    print(f"सफलतापूर्वक पब्लिश हुआ: {content['blog_title']}")

    await asyncio.sleep(6)
    published_blog_link = get_latest_published_post_url()

    hindi_notification = (
        f"📝 **Blog Post**\n\n"
        f"✅ आपकी वेबसाइट पर एक नई प्रोडक्ट डील पब्लिश हो गई है!\n\n"
        f"📌 **पोस्ट का शीर्षक:** {content['blog_title']}\n"
        f"🔥 **डिस्काउंट:** {best_discount}% तक की छूट\n\n"
        f"🌐 **ब्लॉग पोस्ट का लिंक:**\n{published_blog_link}\n\n"
        f"🛒 **प्रोडक्ट लिंक (Telegram पोस्ट):**\n{direct_post_link}"
    )

    await client.send_message("me", hindi_notification, link_preview=False)
    print("Telegram Saved Messages में हिंदी नोटिफिकेशन भेज दिया गया है।")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
  
