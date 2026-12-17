import asyncio
import base64
import json
import os
import re
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from io import BytesIO

import requests
from PIL import Image, ImageDraw, ImageFont
from telethon import TelegramClient
from telethon.sessions import StringSession

# ================= CONFIG (GitHub Secrets) =================
TELEGRAM_API_ID = int(os.environ["TELEGRAM_API_ID"])
TELEGRAM_API_HASH = os.environ["TELEGRAM_API_HASH"]
TELEGRAM_SESSION = os.environ["TELEGRAM_SESSION"]

PRIMARY_AI_KEY = os.environ.get("PRIMARY_AI_KEY", "").strip()
BACKUP_AI_KEY = os.environ.get("BACKUP_AI_KEY", "").strip()

BLOGGER_SECRET_EMAIL = os.environ["BLOGGER_SECRET_EMAIL"].strip()
GMAIL_APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"].strip()

# Apna Telegram channel username aur Blogger URL yahan check kar lein
SOURCE_CHANNEL = "publiclinkmk"
BLOG_URL = os.environ.get("BLOG_URL", "").strip()


# ================= IMAGE HELPERS =================
def create_clean_product_card_image(img_bytes, discount_text=""):
    """Telegram ki asli product photo ko clean white card mein lagata hai (NO AI image)."""
    base = Image.open(BytesIO(img_bytes)).convert("RGB")
    w, h = 1000, 1080
    canvas = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, w, 92], fill=(185, 28, 28))
    draw.rounded_rectangle([24, 114, w - 24, h - 110], radius=24, outline=(234, 179, 8), width=5)

    try:
        f_top = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f_pill = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        f_bot = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
    except Exception:
        f_top = f_pill = f_bot = ImageFont.load_default()

    draw.text((255, 28), "MEGA PRICE DROP ALERT", fill=(255, 255, 255), font=f_top)

    if discount_text:
        draw.rounded_rectangle([320, 145, 680, 210], radius=30, fill=(22, 163, 74))
        draw.text((415, 160), discount_text[:12], fill=(255, 255, 255), font=f_pill)

    base.thumbnail((760, 640), Image.Resampling.LANCZOS)
    x = (w - base.width) // 2
    y = 240 + (660 - base.height) // 2
    canvas.paste(base, (x, y))

    draw.rectangle([0, h - 92, w, h], fill=(15, 23, 42))
    draw.text((250, h - 62), "TAP TO CHECK FULL OFFER DETAILS", fill=(255, 255, 255), font=f_bot)

    out = BytesIO()
    canvas.save(out, format="JPEG", quality=88)
    out.seek(0)
    return out


def image_to_base64_url(image_io):
    """Third-party host (ImgBB/Catbox) ke bina seedha Base64 data URI banata hai."""
    image_io.seek(0)
    b64 = base64.b64encode(image_io.read()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"


# ================= DUPLICATE & PRICE HELPERS =================
async def get_already_posted_ids(client):
    posted = set()
    if BLOG_URL:
        try:
            r = requests.get(f"{BLOG_URL.rstrip('/')}/feeds/posts/default?max-results=150", timeout=15)
            posted.update(re.findall(rf"t\.me/{SOURCE_CHANNEL}/(\d+)", r.text))
        except Exception:
            pass

    try:
        async for msg in client.iter_messages("me", limit=200):
            if msg.text and f"t.me/{SOURCE_CHANNEL}/" in msg.text:
                posted.update(re.findall(rf"t\.me/{SOURCE_CHANNEL}/(\d+)", msg.text))
    except Exception:
        pass

    return posted


def clean_price(value):
    """String ya number se saaf integer price nikalta hai."""
    if value is None:
        return None
    digits = re.sub(r"[^\d]", "", str(value))
    return int(digits) if digits else None


def calculate_real_discount(price, mrp):
    """AI ke bajaye Python se 100% sahi discount % nikalta hai."""
    if price and mrp and mrp > price and mrp > 0:
        return round(((mrp - price) / mrp) * 100)
    return None


def extract_json_safely(raw_text):
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned, strict=False)


# ================= AI TEXT EXTRACTION =================
def ask_gemini_for_deal(post_text):
    prompt = f"""
Extract deal details from this Telegram post and write a short, honest Hindi/Hinglish-friendly English blog review.
Return ONLY valid JSON with these exact keys:
{{
  "is_valid_product": true,
  "title": "Short clean product title for blog",
  "product_name": "Exact product name",
  "price": 0,
  "mrp": 0,
  "deal_link": "URL from post",
  "summary": "2-3 sentences explaining the deal value",
  "pros": ["point 1", "point 2", "point 3"],
  "cons": ["point 1", "point 2"]
}}
Rules:
- If the post is just a banner, logo, greeting, or has NO specific product, set "is_valid_product": false.
- Do NOT guess or invent prices. Copy exact numbers from the post.
- If MRP is not mentioned, set "mrp": 0.

Telegram Post:
\"\"\"{post_text}\"\"\"
"""
    keys = [k for k in [PRIMARY_AI_KEY, BACKUP_AI_KEY] if k]
    models = ["gemini-2.5-flash-lite", "gemini-2.0-flash"]

    for api_key in keys:
        for model in models:
            try:
                url = f"[https://generativelanguage.googleapis.com/v1beta/models/](https://generativelanguage.googleapis.com/v1beta/models/){model}:generateContent?key={api_key}"
                payload = {"contents": [{"parts": [{"text": prompt}]}]}
                resp = requests.post(url, json=payload, timeout=30)
                if resp.ok:
                    data = resp.json()
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    return extract_json_safely(text)
            except Exception as e:
                print(f"AI try ({model}) error:", e)
    return None


# ================= BLOG HTML & EMAIL POSTING =================
def build_blog_html(deal, img_data_url, real_discount, post_url):
    price = deal.get("price_clean")
    mrp = deal.get("mrp_clean")
    deal_link = deal.get("deal_link") or post_url

    price_html = f"<strong>₹{price:,}</strong>" if price else "Check Deal Page"
    mrp_html = f" <del style='color:#64748b;'>₹{mrp:,}</del>" if (mrp and price and mrp > price) else ""
    disc_html = (
        f" <span style='background:#16a34a;color:#fff;padding:3px 8px;border-radius:6px;font-weight:bold;'>{real_discount}% OFF</span>"
        if real_discount
        else ""
    )

    pros_li = "".join(f"<li>{p}</li>" for p in deal.get("pros", [])[:4])
    cons_li = "".join(f"<li>{c}</li>" for c in deal.get("cons", [])[:3])

    return f"""
<div style="font-family:Arial,sans-serif;line-height:1.6;color:#1e293b;max-width:760px;margin:auto;">
  <div style="text-align:center;margin-bottom:20px;">
    <img src="{img_data_url}" alt="{deal.get('product_name', 'Product')}" style="max-width:100%;height:auto;border-radius:12px;border:1px solid #e2e8f0;" />
  </div>

  <div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:16px;margin-bottom:20px;text-align:center;">
    <p style="font-size:20px;margin:0 0 8px 0;">{price_html}{mrp_html}{disc_html}</p>
    <a href="{deal_link}" target="_blank" rel="nofollow sponsored" style="display:inline-block;background:#dc2626;color:#ffffff;padding:12px 24px;text-decoration:none;border-radius:8px;font-weight:bold;font-size:16px;">
      Check Offer Details
    </a>
  </div>

  <h2>Deal Overview</h2>
  <p>{deal.get('summary', '')}</p>

  <h3>Pros</h3>
  <ul>{pros_li}</ul>

  <h3>Cons</h3>
  <ul>{cons_li}</ul>

  <p style="font-size:12px;color:#64748b;margin-top:24px;">
    Source: <a href="{post_url}" target="_blank">{post_url}</a> | Prices can change anytime.
  </p>
</div>
"""


def send_to_blogger_email(subject, html_body):
    msg = MIMEMultipart("alternative")
    msg["From"] = BLOGGER_SECRET_EMAIL
    msg["To"] = BLOGGER_SECRET_EMAIL
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    # Blogger secret email Gmail SMTP se jaata hai
    sender_email = os.environ.get("GMAIL_USER", BLOGGER_SECRET_EMAIL).strip()
    msg.replace_header("From", sender_email)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender_email, GMAIL_APP_PASSWORD)
        server.sendmail(sender_email, [BLOGGER_SECRET_EMAIL], msg.as_string())


# ================= MAIN =================
async def main():
    async with TelegramClient(StringSession(TELEGRAM_SESSION), TELEGRAM_API_ID, TELEGRAM_API_HASH) as client:
        posted_ids = await get_already_posted_ids(client)
        print("Already posted IDs mile:", len(posted_ids))

        async for msg in client.iter_messages(SOURCE_CHANNEL, limit=15):
            msg_id = str(msg.id)
            if msg_id in posted_ids:
                continue
            if not msg.text or not msg.photo:
                continue

            post_url = f"[https://t.me/](https://t.me/){SOURCE_CHANNEL}/{msg_id}"
            deal = ask_gemini_for_deal(msg.text)
            if not deal or not deal.get("is_valid_product"):
                print(f"Post {msg_id} skip kiya gaya (non-product / AI fail).")
                continue

            price = clean_price(deal.get("price"))
            mrp = clean_price(deal.get("mrp"))
            real_discount = calculate_real_discount(price, mrp)

            deal["price_clean"] = price
            deal["mrp_clean"] = mrp

            discount_label = f"{real_discount}% OFF" if real_discount else ""
            raw_img_bytes = await msg.download_media(file=bytes)
            card_io = create_clean_product_card_image(raw_img_bytes, discount_text=discount_label)
            img_data_url = image_to_base64_url(card_io)

            title = deal.get("title") or deal.get("product_name") or "New Deal Alert"
            if real_discount and "%" not in title:
                title = f"{title} ({real_discount}% OFF)"

            html_body = build_blog_html(deal, img_data_url, real_discount, post_url)
            send_to_blogger_email(title, html_body)

            await client.send_message(
                "me",
                f"नया ब्लॉग पोस्ट पब्लिश हुआ:\n{title}\nस्रोत: {post_url}",
            )
            print("सफलतापूर्वक पब्लिश हुआ:", title)
            break  # Ek run mein 1 fresh deal post karega


if __name__ == "__main__":
    asyncio.run(main())
