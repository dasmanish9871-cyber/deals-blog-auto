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

BLOG_URL = "https://mkofficiallinks.blogspot.com"
SMART_LINK = "https://asiafilm.org/4/43349fd1330704e95bcc1d9cc955d248"

# --- Adsterra Ad Units ---
TOP_BANNER_728X90 = """
<div style="margin:12px auto;text-align:center;max-width:100%;overflow-x:auto;">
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
<div style="margin:22px 0;text-align:center;">
  <script async fetchpriority="high" data-cfasync="false" src="https://bellnewyork.org/21/42bef45e5ac5aa303dcbb4d31eef86b1"></script>
  <div id="container-42bef45e5ac5aa303dcbb4d31eef86b1"></div>
</div>
"""

MID_BANNER_468X60 = """
<div style="margin:20px auto;text-align:center;max-width:100%;overflow-x:auto;">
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


def create_clean_product_card_image(img_bytes, discount_text="HOT DEAL"):
    base = Image.open(BytesIO(img_bytes)).convert("RGB")
    w, h = 1000, 1000
    canvas = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([15, 15, w - 15, h - 15], outline=(226, 232, 240), width=4)
    base.thumbnail((820, 820), Image.Resampling.LANCZOS)
    x = (w - base.width) // 2
    y = (h - base.height) // 2 + 20
    canvas.paste(base, (x, y))

    draw.rounded_rectangle([40, 40, 310, 110], radius=16, fill=(220, 38, 38))
    try:
        f_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    except Exception:
        f_badge = ImageFont.load_default()
    draw.text((68, 56), discount_text[:12], fill=(255, 255, 255), font=f_badge)

    out = BytesIO()
    canvas.save(out, format="JPEG", quality=93)
    out.seek(0)
    return out


def upload_to_imgbb(image_io):
    resp = requests.post(
        "https://api.imgbb.com/1/upload",
        data={"key": IMGBB_API_KEY},
        files={"image": ("product_showcase.jpg", image_io, "image/jpeg")},
        timeout=30
    )
    resp.raise_for_status()
    return resp.json()["data"]["url"]


def get_already_posted_ids():
    try:
        r = requests.get(f"{BLOG_URL}/feeds/posts/default?max-results=35", timeout=15)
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
    return json.loads(cleaned)


def call_gemini_primary(api_key, prompt):
    base_url = "https://generativelanguage.googleapis.com/v1beta/models/"
    url = base_url + "gemini-3.5-flash-lite:generateContent?key=" + api_key
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "maxOutputTokens": 8192,
            "temperature": 0.7
        }
    }
    resp = requests.post(url, json=payload, timeout=90)
    if not resp.ok:
        raise RuntimeError(f"Gemini HTTP {resp.status_code}: {resp.text[:250]}")
    raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    return extract_json_safely(raw)


def call_openrouter_backup(api_key, prompt):
    clean_key = "sk-" + api_key[3:] if api_key.lower().startswith("sk-") else api_key
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {clean_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": BLOG_URL,
        "X-Title": "MK Official Deals"
    }
    last_err = ""
    for model_name in ["openrouter/free", "meta-llama/llama-3.3-70b-instruct:free", "google/gemma-3-27b-it:free"]:
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 6000,
            "temperature": 0.7
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=90)
        if resp.ok:
            raw = resp.json()["choices"][0]["message"]["content"]
            return extract_json_safely(raw)
        last_err = f"OpenRouter ({model_name}) HTTP {resp.status_code}: {resp.text[:250]}"
    raise RuntimeError(last_err)
def generate_content(deal_text, direct_tg_post_url, main_img_url, discount_pct):
    prompt = f"""
You are a real, experienced Indian e-commerce product specialist writing a detailed product showcase & buyer's guide page (feeling just like an Amazon / Flipkart product detail & review page, NOT a generic blog post).

Read the Telegram deal details carefully:
--- DEAL DETAILS ---
{deal_text}
---

STRICT INSTRUCTIONS:
1. Length & Depth: Write a comprehensive, rich, human-sounding article of 1,500 to 2,000 words. Do not summarize or cut short. Explain every practical aspect in depth so a buyer gets complete clarity before clicking Buy Now.
2. Natural Human Tone: Write like a genuine Indian buyer/reviewer talking naturally in clear English mixed with easy, conversational Hindi (Hinglish) where helpful. Avoid robotic AI phrases.
3. Factual Honesty: Use ONLY the price, discount, and product facts present in the deal text or standard category utility. Never invent fake warranty periods, fake model numbers, or false claims.
4. Return ONLY valid JSON (no extra text outside JSON) with these exact 7 keys:
   - "blog_title": Clean e-commerce style SEO product title (58-70 chars)
   - "product_short_name": Clean 3-6 word product name for 3D render generation (in English only)
   - "offer_price": Extracted deal price (e.g., "₹499" or "Check Deal Price")
   - "mrp_price": Extracted regular MRP (e.g., "₹1,999" or "Limited Offer")
   - "highlights_list": HTML string of 4-5 <li> bullet points summarizing key product highlights.
   - "article_sections_html": Detailed 1,500-2,000 word HTML body using clean <h2>, <h3>, <p>, <ul><li>, and one HTML comparison table (<table style="width:100%;border-collapse:collapse;margin:20px 0;font-size:15px;border:1px solid #e2e8f0;">). Cover Product Overview, Design & Everyday Usability, Key Specifications & Deal Breakdown Table, Value-for-Money Analysis, Honest Pros & Cons, and Step-by-Step Guide to Claim This Offer via Telegram ({direct_tg_post_url}).
   - "faqs": A JSON array of 5 realistic buyer questions and detailed answers: [{{"q": "...", "a": "..."}}]
"""

    data = None
    primary_err = None

    if PRIMARY_AI_KEY:
        try:
            print("Primary AI (Gemini) se article generate kiya ja raha hai...")
            data = call_gemini_primary(PRIMARY_AI_KEY, prompt)
            print("Primary AI (Gemini) safal raha!")
        except Exception as e:
            primary_err = e
            print(f"Primary AI busy/fail ({e}). Backup AI (OpenRouter) par switch kar rahe hain...")

    if data is None:
        if not BACKUP_AI_KEY:
            raise RuntimeError(f"Primary AI fail hua aur BACKUP_AI_KEY set nahi hai: {primary_err}")
        data = call_openrouter_backup(BACKUP_AI_KEY, prompt)
        print("Backup AI (OpenRouter) safal raha!")

    clean_prod_query = urllib.parse.quote(
        f"3D studio product render of {data.get('product_short_name', 'modern gadget product')}, clean minimal e-commerce lighting, white and soft grey studio background, ultra sharp 3D product photography"
    )
    img_base = "https://image.pollinations.ai/prompt/"
    extra_3d_img_url = img_base + clean_prod_query + "?width=900&height=650&nologo=true&seed=42"

    faq_items_html = ""
    for item in data.get("faqs", []):
        q_text = item.get("q", "")
        a_text = item.get("a", "")
        faq_items_html += f"""
        <details style="border:1px solid #cbd5e1;border-radius:8px;margin-bottom:10px;background:#ffffff;overflow:hidden;">
          <summary style="padding:14px 16px;font-weight:700;font-size:15px;color:#0f172a;cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;background:#f8fafc;">
            <span>{q_text}</span>
            <span style="font-size:20px;font-weight:bold;color:#2563eb;margin-left:12px;">+</span>
          </summary>
          <div style="padding:14px 16px;font-size:14.5px;line-height:1.65;color:#334155;border-top:1px solid #e2e8f0;background:#ffffff;">
            {a_text}
          </div>
        </details>
        """

    full_html = f"""
    <div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#1e293b;line-height:1.7;max-width:860px;margin:0 auto;">

      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;padding-bottom:8px;border-bottom:1px solid #e2e8f0;">
        <a href="{BLOG_URL}" target="_blank" style="background:#0f172a;color:#ffffff;font-size:12px;font-weight:600;padding:5px 12px;border-radius:20px;text-decoration:none;display:inline-block;">
          🌐 Official Website
        </a>
        <span style="font-size:12px;color:#16a34a;font-weight:700;">✔ Verified Price Drop Alert</span>
      </div>

      {TOP_BANNER_728X90}

      <div style="border:1px solid #e2e8f0;border-radius:14px;padding:18px;background:#ffffff;box-shadow:0 4px 16px rgba(15,23,42,0.06);margin:16px 0;">
        <div style="text-align:center;background:#ffffff;padding:8px;border-radius:10px;">
          <img src="{main_img_url}" alt="{data['blog_title']}" style="max-width:100%;max-height:460px;border-radius:10px;object-fit:contain;" />
        </div>

        <div style="margin-top:16px;padding-top:14px;border-top:1px solid #f1f5f9;">
          <span style="background:#fef2f2;color:#dc2626;border:1px solid #fecaca;font-size:12px;font-weight:700;padding:3px 10px;border-radius:6px;display:inline-block;margin-bottom:8px;">
            🔥 LIMITED TIME DEAL • {discount_pct}% OFF
          </span>

          <div style="margin:8px 0;">
            <span style="font-size:28px;font-weight:800;color:#0f172a;">{data.get('offer_price', 'Special Offer')}</span>
            <span style="font-size:15px;color:#64748b;text-decoration:line-through;margin-left:8px;">M.R.P.: {data.get('mrp_price', '')}</span>
            <span style="font-size:14px;font-weight:700;color:#16a34a;margin-left:8px;">({discount_pct}% Savings)</span>
          </div>

          <div style="font-size:13px;color:#475569;margin-bottom:14px;">
            ⭐⭐⭐⭐☆ <span style="color:#0284c7;font-weight:600;">Top Rated Deal</span> | <span style="color:#16a34a;font-weight:600;">In Stock (Fast Moving)</span>
          </div>

          <div style="margin:16px 0 8px 0;">
            <a href="{direct_tg_post_url}" target="_blank" rel="nofollow noopener" style="display:block;text-align:center;background:linear-gradient(180deg,#ffd814,#f7ca00);color:#0f1111;border:1px solid #fcd200;padding:15px 20px;font-size:17px;font-weight:800;border-radius:28px;text-decoration:none;box-shadow:0 2px 6px rgba(0,0,0,0.12);">
              🛒 Buy Now on Telegram Store
            </a>
            <div style="text-align:center;font-size:12px;color:#64748b;margin-top:6px;">
              Clicking Buy Now opens this exact deal on our Telegram channel with the direct Flipkart / Amazon / Myntra store link.
            </div>
          </div>

          <div style="background:#f8fafc;border-radius:10px;padding:14px 16px;margin-top:16px;border:1px solid #e2e8f0;">
            <h3 style="margin:0 0 8px 0;font-size:16px;color:#0f172a;">About This Item (मुख्य विशेषताएं)</h3>
            <ul style="margin:0;padding-left:20px;font-size:14.5px;color:#334155;">
              {data.get('highlights_list', '')}
            </ul>
          </div>
        </div>
      </div>

      {NATIVE_BANNER_HTML}

      <div style="margin:24px 0;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;background:#f8fafc;text-align:center;">
        <img src="{extra_3d_img_url}" alt="3D Product View - {data.get('product_short_name', 'Product')}" style="width:100%;max-height:440px;object-fit:cover;display:block;" />
        <div style="padding:10px;font-size:12.5px;color:#475569;background:#f1f5f9;">
          3D Product Visual Concept: <strong>{data.get('product_short_name', 'Featured Product')}</strong>
        </div>
      </div>

      <div style="font-size:16px;color:#1e293b;line-height:1.8;">
        {data['article_sections_html']}
      </div>

      {MID_BANNER_468X60}

      <div style="background:#fffbeb;border:1px solid #fde68a;border-radius:12px;padding:20px;text-align:center;margin:26px 0;">
        <h3 style="margin:0 0 8px 0;color:#92400e;font-size:19px;">Ready to Grab This Offer Before Price Increases?</h3>
        <p style="margin:0 0 14px 0;font-size:14.5px;color:#78350f;">
          Tap below to jump straight to this product post on our official Telegram channel and open the direct shopping link:
        </p>
        <a href="{direct_tg_post_url}" target="_blank" rel="nofollow noopener" style="display:inline-block;background:#fb641b;color:#ffffff;padding:14px 32px;font-size:17px;font-weight:800;border-radius:8px;text-decoration:none;box-shadow:0 4px 10px rgba(251,100,27,0.3);">
          ⚡ Grab Deal Now ({discount_pct}% OFF)
        </a>
      </div>

      <div style="margin:28px 0;">
        <h2 style="font-size:21px;color:#0f172a;margin-bottom:14px;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">
          Frequently Asked Questions (अक्सर पूछे जाने वाले सवाल)
        </h2>
        {faq_items_html}
      </div>

      <div style="background:#f8fafc;border:1px dashed #94a3b8;padding:14px;border-radius:8px;text-align:center;margin:20px 0;">
        <span style="font-size:14px;color:#334155;display:block;margin-bottom:8px;">Looking for more live lightning deals & hidden price drops?</span>
        <a href="{SMART_LINK}" target="_blank" rel="nofollow sponsored noopener" style="background:#2563eb;color:#ffffff;padding:10px 22px;text-decoration:none;border-radius:6px;font-weight:600;display:inline-block;font-size:14px;">
          🔥 Explore More Today's Deals
        </a>
      </div>

      {BOTTOM_BANNER_300X250}

      <div style="font-size:12px;color:#64748b;border-top:1px solid #e2e8f0;padding-top:12px;margin-top:20px;">
        <strong>Disclaimer:</strong> Product prices, discount percentages, and stock availability on e-commerce platforms change frequently without prior notice. Some links on our Telegram channel may be affiliate links, through which we may earn a small commission at zero extra cost to you.
      </div>

    </div>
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
  
