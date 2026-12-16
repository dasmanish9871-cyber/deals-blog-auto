import os
import re
import glob
import json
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

BLOG_URL = "https://mkofficiallinks.blogspot.com"
PINTEREST_URL = "https://in.pinterest.com/dasmanish9871/"
SMART_LINK = "https://asiafilm.org/4/43349fd1330704e95bcc1d9cc955d248"

# --- Adsterra Ad Units ---
TOP_BANNER_728X90 = """
<div style="margin:14px auto;text-align:center;max-width:100%;overflow-x:auto;">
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
<div style="margin:20px 0;text-align:center;">
  <script async fetchpriority="high" data-cfasync="false" src="https://bellnewyork.org/21/42bef45e5ac5aa303dcbb4d31eef86b1"></script>
  <div id="container-42bef45e5ac5aa303dcbb4d31eef86b1"></div>
</div>
"""

MID_BANNER_468X60 = """
<div style="margin:18px auto;text-align:center;max-width:100%;overflow-x:auto;">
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
<div style="margin:22px auto;text-align:center;">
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


def create_branded_banner(img_bytes, discount_text="HOT LOOT", short_headline="TODAY'S BEST LOOT DEAL"):
    base = Image.open(BytesIO(img_bytes)).convert("RGB")
    w, h = 1000, 1500
    canvas = Image.new("RGB", (w, h), (254, 252, 232))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, w, 170], fill=(185, 28, 28))
    draw.rectangle([0, h - 180, w, h], fill=(15, 23, 42))

    draw.rounded_rectangle([60, 210, w - 60, h - 220], radius=28, fill=(255, 255, 255), outline=(251, 191, 36), width=6)
    base.thumbnail((780, 820), Image.Resampling.LANCZOS)
    x = (w - base.width) // 2
    y = 330 + (820 - base.height) // 2
    canvas.paste(base, (x, y))

    draw.rounded_rectangle([290, 230, 710, 310], radius=20, fill=(22, 163, 74))

    try:
        f_lg = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
        f_md = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
    except Exception:
        f_lg = ImageFont.load_default()
        f_md = ImageFont.load_default()

    draw.text((220, 45), "MEGA PRICE DROP ALERT", fill=(255, 255, 255), font=f_lg)
    draw.text((250, 105), short_headline[:28].upper(), fill=(254, 240, 138), font=f_md)
    draw.text((370, 253), discount_text[:14], fill=(255, 255, 255), font=f_lg)
    draw.text((195, h - 125), "TAP TO CHECK FULL OFFER DETAILS", fill=(255, 255, 255), font=f_md)
    draw.text((275, h - 70), "mkofficiallinks.blogspot.com", fill=(148, 163, 184), font=f_md)

    out = BytesIO()
    canvas.save(out, format="JPEG", quality=92)
    out.seek(0)
    return out


def upload_to_imgbb(image_io):
    resp = requests.post(
        "https://api.imgbb.com/1/upload",
        data={"key": IMGBB_API_KEY},
        files={"image": ("deal_banner.jpg", image_io, "image/jpeg")},
        timeout=30
    )
    resp.raise_for_status()
    return resp.json()["data"]["url"]


def get_already_posted_ids():
    try:
        r = requests.get(f"{BLOG_URL}/feeds/posts/default?max-results=30", timeout=15)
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


def call_ai_provider(api_key, prompt):
    """Key ke prefix ke hisaab se Groq, Vertex AI (AQ.) ya Gemini AI Studio ko call karta hai"""
    if api_key.lower().startswith("gsk_"):
        clean_key = "gsk_" + api_key[4:]
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {clean_key}",
            "Content-Type": "application/json"
        }
        last_groq_err = ""
        for model_name in ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]:
            payload = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"}
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=45)
            if resp.ok:
                return json.loads(resp.json()["choices"][0]["message"]["content"])
            last_groq_err = f"Groq ({model_name}) HTTP {resp.status_code}: {resp.text[:250]}"
        raise RuntimeError(last_groq_err)

    elif api_key.startswith("AQ."):
        url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash:generateContent?key={api_key}"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }
        resp = requests.post(url, json=payload, timeout=45)
        if not resp.ok:
            raise RuntimeError(f"Vertex HTTP {resp.status_code}: {resp.text[:250]}")
        return json.loads(resp.json()["candidates"][0]["content"]["parts"][0]["text"])

    else:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }
        resp = requests.post(url, json=payload, timeout=45)
        if not resp.ok:
            raise RuntimeError(f"Gemini HTTP {resp.status_code}: {resp.text[:250]}")
        return json.loads(resp.json()["candidates"][0]["content"]["parts"][0]["text"])


def generate_content(deal_text, direct_tg_post_url, banner_image_url):
    prompt = f"""
You are an honest Indian shopping deal writer. Read the Telegram deal below:

--- DEAL DETAILS ---
{deal_text}
---

STRICT RULES:
1. Write in natural English + Hindi (Hinglish) mix—clear English headings & SEO keywords, easy-to-read Hinglish explanations.
2. Only state factual details present in the deal text or basic product category utility. Never invent fake guarantees or false specs.
3. Return ONLY valid JSON with these 3 keys:
   - "blog_title": Catchy English SEO title (55-68 chars)
   - "short_banner_text": 2-3 words for image header (e.g. "BUDGET GADGET DEAL")
   - "html_body": Complete HTML blog article with this exact structure:
     * Top Banner Ad: {TOP_BANNER_728X90}
     * Product Banner Image: <div style="text-align:center;margin:15px 0;"><img src="{banner_image_url}" alt="Loot Deal" style="max-width:100%;max-height:560px;border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.12);"/></div>
     * Short intro paragraph (2-3 sentences explaining the price drop).
     * Clean HTML Comparison Table (<table style="width:100%;border-collapse:collapse;margin:18px 0;font-size:15px;border:1px solid #cbd5e1;">) with styled header (background:#0f172a;color:#fff;) and bordered cells (padding:10px;border:1px solid #cbd5e1;): Product Name, Offer Price, Regular MRP, Total Discount, Best For.
     * Native Ad right after table: {NATIVE_BANNER_HTML}
     * <h2>Why This Deal Is Worth Checking (मुख्य बातें)</h2> with 3-4 practical bullet points.
     * Mid Banner Ad: {MID_BANNER_468X60}
     * Primary Buy Now Button (Direct Telegram Product Link):
       <div style="text-align:center;margin:25px 0;"><a href="{direct_tg_post_url}" target="_blank" rel="nofollow noopener" style="background:#16a34a;color:#ffffff;padding:15px 30px;text-decoration:none;font-weight:bold;border-radius:8px;display:inline-block;font-size:18px;">🛒 Buy Now / View Deal on Telegram</a></div>
     * Secondary Smartlink Offer Box:
       <div style="background:#f8fafc;border:1px dashed #94a3b8;padding:15px;border-radius:8px;text-align:center;margin:20px 0;"><p style="margin:0 0 8px 0;font-size:14px;color:#334155;">Want to explore more flash deals & hidden discounts today?</p><a href="{SMART_LINK}" target="_blank" rel="nofollow sponsored noopener" style="background:#2563eb;color:#ffffff;padding:11px 22px;text-decoration:none;border-radius:6px;font-weight:600;display:inline-block;">🔥 Check More Today's Deals</a></div>
     * Social Media Connect Card:
       <div style="background:linear-gradient(135deg,#0f172a,#1e293b);color:#fff;padding:18px;border-radius:12px;margin:24px 0;text-align:center;"><h3 style="margin:0 0 8px 0;color:#facc15;">Join Our Official Deal Channels</h3><p style="margin:0 0 12px 0;font-size:14px;color:#cbd5e1;">Get instant 50%–80% OFF price drop alerts daily:</p><a href="https://t.me/publiclinkmk" target="_blank" style="background:#0088cc;color:#fff;padding:9px 16px;border-radius:6px;text-decoration:none;margin:4px;display:inline-block;font-weight:bold;">Telegram (@publiclinkmk)</a> <a href="{PINTEREST_URL}" target="_blank" style="background:#e60023;color:#fff;padding:9px 16px;border-radius:6px;text-decoration:none;margin:4px;display:inline-block;font-weight:bold;">Pinterest Deals</a> <a href="{BLOG_URL}" target="_blank" style="background:#f97316;color:#fff;padding:9px 16px;border-radius:6px;text-decoration:none;margin:4px;display:inline-block;font-weight:bold;">Official Blog</a></div>
     * Bottom 300x250 Ad: {BOTTOM_BANNER_300X250}
     * Terms & Affiliate Disclaimer:
       <div style="font-size:12px;color:#64748b;border-top:1px solid #e2e8f0;padding-top:12px;margin-top:18px;"><strong>Terms & Affiliate Disclaimer:</strong> Prices, discounts, and stock availability on e-commerce platforms are subject to change without notice. Some links on this page may be affiliate links, meaning we may earn a small commission at zero extra cost to you.</div>
"""

    keys = [k for k in [PRIMARY_AI_KEY, BACKUP_AI_KEY] if k]
    if not keys:
        raise ValueError("Koi bhi AI API Key (PRIMARY_AI_KEY ya BACKUP_AI_KEY) set nahi hai!")

    data = None
    last_error = None
    for idx, key in enumerate(keys, start=1):
        try:
            print(f"AI Key #{idx} se content generate kiya ja raha hai...")
            data = call_ai_provider(key, prompt)
            print(f"AI Key #{idx} safal rahi!")
            break
        except Exception as e:
            print(f"AI Key #{idx} fail hui ya limit khatam hui ({e}). Backup API Key par switch kar rahe hain...")
            last_error = e

    if not data:
        raise RuntimeError(f"Sabhi AI keys fail ho gayin. Aakhiri error: {last_error}")

    body = data["html_body"]

    if "93ab57165ce3755c3bbcffe3628b24c6" not in body:
        body = TOP_BANNER_728X90 + body
    if "container-42bef45e5ac5aa303dcbb4d31eef86b1" not in body:
        body = body.replace("</table>", f"</table>{NATIVE_BANNER_HTML}", 1)
    if "2051201732c8f6148c48ecf66ad880ea" not in body:
        body += MID_BANNER_468X60
    if "919605ce774f5fa1accefa32517af066" not in body:
        body += BOTTOM_BANNER_300X250

    body += SOCIAL_AND_POPUNDER_SCRIPTS
    data["html_body"] = body
    return data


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
    """30 din se purane Telegram Saved Messages ('Blog Post' alerts) aur temporary kachra files ko delete karta hai"""
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
    deleted_msgs = 0

    try:
        async for msg in client.iter_messages("me", limit=150):
            if msg.date and msg.date < cutoff_date:
                if msg.text and "Blog Post" in msg.text:
                    await msg.delete()
                    deleted_msgs += 1
        if deleted_msgs > 0:
            print(f"Auto-Cleanup: 30 din se purane {deleted_msgs} Saved Messages alerts delete kar diye gaye.")
    except Exception as e:
        print(f"Auto-Cleanup warning: {e}")

    # Local temporary images/cache files saaf karein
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

    # Har run par 30 din se purana kachra auto-delete karein
    await cleanup_old_trash(client, days=30)

    best_msg = None
    best_discount = 0

    async for msg in client.iter_messages(CHANNEL_USERNAME, limit=15):
        if str(msg.id) in posted_ids:
            continue
        if msg.photo and msg.text and "t.me" not in msg.text.lower()[:30]:
            match = re.search(r"(\d{2})\s*%", msg.text)
            disc = int(match.group(1)) if match else 50
            if disc >= best_discount:
                best_discount = disc
                best_msg = msg

    if not best_msg:
        print("कोई नई उपयुक्त फोटो वाली डील नहीं मिली।")
        await client.disconnect()
        return

    direct_post_link = f"https://t.me/{CHANNEL_USERNAME}/{best_msg.id}"
    photo_bytes = await best_msg.download_media(bytes)

    placeholder_url = "https://i.ibb.co/placeholder.jpg"
    content = generate_content(best_msg.text, direct_post_link, placeholder_url)

    banner_io = create_branded_banner(
        photo_bytes,
        f"{best_discount}% OFF",
        content.get("short_banner_text", "BEST LOOT DEAL")
    )
    final_img_url = upload_to_imgbb(banner_io)
    final_html = content["html_body"].replace(placeholder_url, final_img_url)

    publish_to_blogger(content["blog_title"], final_html)
    print(f"सफलतापूर्वक पब्लिश हुआ: {content['blog_title']}")

    await asyncio.sleep(6)
    published_blog_link = get_latest_published_post_url()

    hindi_notification = (
        f"📝 **Blog Post**\n\n"
        f"✅ आपकी वेबसाइट पर एक नई डील पोस्ट सफलतापूर्वक पब्लिश हो गई है!\n\n"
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
