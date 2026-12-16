import os
import re
import json
import asyncio
import requests
from io import BytesIO
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont
from telethon import TelegramClient
from telethon.sessions import StringSession
import google.generativeai as genai
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# --- Secrets / Environment Variables ---
API_ID = int(os.environ["TELEGRAM_API_ID"])
API_HASH = os.environ["TELEGRAM_API_HASH"]
SESSION_STR = os.environ["TELEGRAM_SESSION"]
CHANNEL_USERNAME = os.environ.get("CHANNEL_USERNAME", "publiclinkmk")

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
IMGBB_API_KEY = os.environ["IMGBB_API_KEY"]

SENDER_GMAIL = os.environ["SENDER_GMAIL"]
GMAIL_APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]
BLOGGER_SECRET_EMAIL = os.environ["BLOGGER_SECRET_EMAIL"]

SMART_LINK = os.environ.get("SMART_LINK", "https://mkofficiallinks.blogspot.com")
PINTEREST_URL = os.environ.get("PINTEREST_URL", "https://in.pinterest.com/")
BLOG_URL = "https://mkofficiallinks.blogspot.com"

genai.configure(api_key=GEMINI_API_KEY)


def create_unique_banner(img_bytes, discount_text="HOT LOOT"):
    """प्रोडक्ट की फोटो को एडिट करके एक यूनिक, साफ और आकर्षक बैनर बनाता है"""
    base = Image.open(BytesIO(img_bytes)).convert("RGB")
    canvas_w, canvas_h = 1000, 1200  # Pinterest और Blog दोनों के लिए बेस्ट 5:6 साइज
    canvas = Image.new("RGB", (canvas_w, canvas_h), (248, 250, 252))
    draw = ImageDraw.Draw(canvas)

    # ऊपर और नीचे ब्रांडिंग बार
    draw.rectangle([0, 0, canvas_w, 110], fill=(15, 23, 42))
    draw.rectangle([0, canvas_h - 110, canvas_w, canvas_h], fill=(220, 38, 38))

    # प्रोडक्ट इमेज को बीच में फिट करना
    base.thumbnail((860, 860), Image.Resampling.LANCZOS)
    x_offset = (canvas_w - base.width) // 2
    y_offset = (canvas_h - base.height) // 2
    
    # हल्का बॉर्डर फ्रेम
    draw.rectangle(
        [x_offset - 12, y_offset - 12, x_offset + base.width + 12, y_offset + base.height + 12],
        outline=(203, 213, 225),
        width=4
    )
    canvas.paste(base, (x_offset, y_offset))

    # डिस्काउंट बैज
    draw.rounded_rectangle([650, 135, 960, 215], radius=16, fill=(22, 163, 74))

    try:
        font_lg = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 38)
        font_md = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except Exception:
        font_lg = ImageFont.load_default()
        font_md = ImageFont.load_default()

    draw.text((40, 35), "MK OFFICIAL LOOT DEALS", fill=(255, 255, 255), font=font_lg)
    draw.text((685, 158), discount_text[:14], fill=(255, 255, 255), font=font_md)
    draw.text((190, canvas_h - 75), "CHECK DIRECT DEAL ON TELEGRAM @publiclinkmk", fill=(255, 255, 255), font=font_md)

    out = BytesIO()
    canvas.save(out, format="JPEG", quality=90)
    out.seek(0)
    return out


def upload_to_imgbb(image_io):
    """ImgBB पर यूनिक इमेज अपलोड करके सीधा URL लाता है"""
    resp = requests.post(
        "https://api.imgbb.com/1/upload",
        data={"key": IMGBB_API_KEY},
        files={"image": ("deal_banner.jpg", image_io, "image/jpeg")},
        timeout=30
    )
    resp.raise_for_status()
    return resp.json()["data"]["url"]


def generate_human_seo_post(deal_text, direct_tg_post_url, unique_image_url):
    """Gemini AI से 100% ह्यूमन-टोन, सटीक, बिना झूठे वादों वाला SEO आर्टिकल + HTML टेबल बनाता है"""
    model = genai.GenerativeModel("gemini-2.5-flash")

    prompt = f"""
तुम एक अनुभवी भारतीय ऑनलाइन शॉपिंग और टेक/लाइफस्टाइल रिव्यू राइटर हो। नीचे दी गई Telegram डील की जानकारी को ध्यान से पढ़ो:

--- डील की जानकारी ---
{deal_text}
---

कड़े नियम (इनका पालन करना अनिवार्य है):
1. **सच्चाई और ईमानदारी:** प्रोडक्ट के बारे में केवल वही बातें लिखो जो दी गई जानकारी या उस प्रोडक्ट की वास्तविक श्रेणी से मेल खाती हैं। कोई भी झूठा वादा (जैसे "गारंटीड लाइफटाइम चलेगा" या मनगढ़ंत फीचर्स) बिल्कुल मत लिखना। कीमतें समय के साथ बदल सकती हैं, यह स्पष्ट लिखना।
2. **100% ह्यूमन टोन:** भाषा एकदम सरल, प्राकृतिक और इंसानों जैसी होनी चाहिए—जैसे कोई समझदार दोस्त सलाह दे रहा हो। भारी-भरकम किताबी या AI जैसे शब्दों से बचो। भाषा: सरल Hinglish या साफ हिंदी (SEO कीवर्ड्स के साथ)।
3. **HTML आउटपुट फॉर्मेट:** केवल वैध JSON वापस करो जिसमें दो चाबियाँ हों: `"title"` (आकर्षक SEO टाइटल, 60-70 अक्षरों में) और `"html_body"` (पूरा HTML कोड)।
4. **`html_body` में ये सभी सेक्शन इसी क्रम में होने चाहिए:**
   - सबसे ऊपर यह यूनिक इमेज: `<div style="text-align:center;margin:15px 0;"><img src="{unique_image_url}" alt="Deal Offer" style="max-width:100%;border-radius:12px;box-shadow:0 4px 12px rgba(0,0,0,0.12);"/></div>`
   - एक छोटा परिचय पैराग्राफ (क्यों यह डील अभी वैल्यू-फॉर-मनी है)।
   - **एक साफ-सुथरा HTML Comparison / Spec Table** (`<table style="width:100%;border-collapse:collapse;margin:18px 0;font-size:15px;">`) जिसमें Product Name, Offer Price, Regular MRP, Discount, और Best For जैसे कॉलम हों (बॉर्डर और हल्के हेडर रंग के साथ)।
   - `<h2>इस डील की मुख्य बातें (Key Highlights)</h2>` के नीचे 3-4 व्यावहारिक बुलेट पॉइंट्स।
   - **मुख्य प्रोडक्ट बटन (सीधा Telegram प्रोडक्ट पोस्ट लिंक):**
     `<div style="text-align:center;margin:25px 0;"><a href="{direct_tg_post_url}" target="_blank" rel="nofollow noopener" style="background:#16a34a;color:#ffffff;padding:14px 28px;text-decoration:none;font-weight:bold;border-radius:8px;display:inline-block;font-size:17px;">👉 इस प्रोडक्ट की डायरेक्ट डील देखें (Telegram)</a></div>`
   - **सही जगह पर सेकेंडरी स्मार्ट लिंक बॉक्स (Ad/More Offers):**
     `<div style="background:#f8fafc;border:1px dashed #94a3b8;padding:14px;border-radius:8px;text-align:center;margin:20px 0;"><p style="margin:0 0 8px 0;font-size:14px;color:#475569;">आज के अन्य चुनिंदा बंपर ऑफर्स और कूपन कोड देखें:</p><a href="{SMART_LINK}" target="_blank" rel="nofollow sponsored noopener" style="background:#2563eb;color:#ffffff;padding:10px 20px;text-decoration:none;border-radius:6px;font-weight:600;display:inline-block;">🔥 Explore Today's Extra Deals</a></div>`
   - **यूनिक सोशल मीडिया कनेक्ट कार्ड:**
     `<div style="background:linear-gradient(135deg,#0f172a,#1e293b);color:#fff;padding:18px;border-radius:12px;margin:24px 0;text-align:center;"><h3 style="margin:0 0 8px 0;color:#facc15;">हमारे ऑफिशियल चैनल्स से जुड़ें</h3><p style="margin:0 0 12px 0;font-size:14px;color:#cbd5e1;">रोज़ाना सबसे तेज़ प्राइस ड्रॉप और लूट अलर्ट पाने के लिए फॉलो करें:</p><a href="https://t.me/publiclinkmk" target="_blank" style="background:#0088cc;color:#fff;padding:8px 16px;border-radius:6px;text-decoration:none;margin:4px;display:inline-block;font-weight:bold;">Telegram Channel</a> <a href="{PINTEREST_URL}" target="_blank" style="background:#e60023;color:#fff;padding:8px 16px;border-radius:6px;text-decoration:none;margin:4px;display:inline-block;font-weight:bold;">Pinterest Deals</a> <a href="{BLOG_URL}" target="_blank" style="background:#f97316;color:#fff;padding:8px 16px;border-radius:6px;text-decoration:none;margin:4px;display:inline-block;font-weight:bold;">Official Blog</a></div>`
   - **Terms & Conditions और Affiliate Disclaimer:**
     `<div style="font-size:12px;color:#64748b;border-top:1px solid #e2e8f0;padding-top:12px;margin-top:20px;"><strong>Terms & Affiliate Disclaimer:</strong> यह पोस्ट केवल जानकारी के उद्देश्य से है। ऑनलाइन शॉपिंग साइट्स पर कीमतें और स्टॉक कभी भी बदल सकते हैं। कुछ लिंक्स एफिलिएट लिंक्स हो सकते हैं, जिनसे खरीदारी करने पर आपको कोई अतिरिक्त शुल्क नहीं लगता।</div>`
"""

    response = model.generate_content(
        prompt,
        generation_config={"response_mime_type": "application/json"}
    )
    return json.loads(response.text)


def publish_to_blogger(title, html_body):
    """Blogger Email-to-Post पर ईमेल भेजकर तुरंत पोस्ट पब्लिश करता है"""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = title
    msg["From"] = SENDER_GMAIL
    msg["To"] = BLOGGER_SECRET_EMAIL

    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(SENDER_GMAIL, GMAIL_APP_PASSWORD.replace(" ", ""))
        server.sendmail(SENDER_GMAIL, BLOGGER_SECRET_EMAIL, msg.as_string())


async def main():
    client = TelegramClient(StringSession(SESSION_STR), API_ID, API_HASH)
    await client.start()

    best_msg = None
    best_discount = 0

    # चैनल की आखिरी 12 पोस्ट में से सबसे ज्यादा डिस्काउंट और फोटो वाली पोस्ट चुनना
    async for msg in client.iter_messages(CHANNEL_USERNAME, limit=12):
        if msg.photo and msg.text and "t.me" not in msg.text.lower()[:30]:
            match = re.search(r"(\d{2})\s*%", msg.text)
            disc = int(match.group(1)) if match else 50
            if disc >= best_discount:
                best_discount = disc
                best_msg = msg

    if not best_msg:
        print("कोई उपयुक्त फोटो वाली डील नहीं मिली।")
        await client.disconnect()
        return

    # सीधे उस प्रोडक्ट की Telegram पोस्ट का लिंक
    direct_post_link = f"https://t.me/{CHANNEL_USERNAME}/{best_msg.id}"
    photo_bytes = await best_msg.download_media(bytes)
    await client.disconnect()

    # 1. यूनिक इमेज बनाना और ImgBB पर अपलोड करना
    banner_io = create_unique_banner(photo_bytes, f"{best_discount}% OFF")
    unique_img_url = upload_to_imgbb(banner_io)

    # 2. Gemini AI से ह्यूमन SEO आर्टिकल + HTML टेबल बनवाना
    article = generate_human_seo_post(best_msg.text, direct_post_link, unique_img_url)

    # 3. Blogger पर लाइव पब्लिश करना
    publish_to_blogger(article["title"], article["html_body"])
    print(f"सफलतापूर्वक पब्लिश हुआ: {article['title']}")


if __name__ == "__main__":
    asyncio.run(main())
  
