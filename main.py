import os
import re
import json
import math
import time
import wave
import struct
import random
import asyncio
import subprocess
import urllib.parse
import requests
import edge_tts
from PIL import Image, ImageEnhance

# =====================================================================
# ENVIRONMENT SECRETS & CONFIGURATION (GOKU PREACHER)
# =====================================================================
CHANNEL_NAME = "Goku Preacher"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
FB_ACCESS_TOKEN = os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN", "").strip()
FB_PAGE_ID = os.environ.get("FACEBOOK_PAGE_ID", "").strip()

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/html, application/xhtml+xml, image/webp, */*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# Kept as used_topics.json for 100% compatibility with existing GitHub Actions workflows
USED_TOPICS_FILE = "used_topics.json"
VOICE_NAME = "ur-PK-UzmaNeural"  # Warm Female Pakistani Urdu Voice
TARGET_WIDTH = 1080
TARGET_HEIGHT = 1920
FPS = 30
USED_MEDIA_URLS = set()
TEMP_FILES = []

# =====================================================================
# INFINITE NON-REPEATING MORAL STORY MATRIX (2,700+ COMBINATIONS)
# =====================================================================
SETTINGS = [
    "a quiet rain-soaked bus stop at dusk",
    "a small roadside chai dhaba late at night",
    "a crowded hospital waiting room",
    "an old neighborhood tailor shop",
    "a quiet evening train compartment",
    "a busy city street corner near a bakery",
    "a peaceful park bench during sunset",
    "a corporate office right after closing hours",
    "a humble fruit cart in a narrow bazaar",
    "a university canteen on a rainy afternoon",
    "the back seat of a rickshaw stuck in traffic",
    "a small watch repair shop in an old market",
    "a railway platform before dawn",
    "a family dining table during a quiet dinner",
    "a local grocery store at the end of the month",
]

CHARACTER_PAIRS = [
    "an elderly father and his busy adult son",
    "a wealthy young businessman and an old security guard",
    "a tired mother and her teenage daughter",
    "a stressed office worker and a cheerful chai wala",
    "a proud manager and a quiet junior employee",
    "a young doctor and a wise elderly patient",
    "two childhood friends meeting after ten years",
    "a strict shopkeeper and a polite young boy",
    "a college student and an old rickshaw driver",
    "a retired school teacher and a successful former student",
    "a frustrated newlywed husband and his calm grandfather",
    "a hurried traveler and a humble roadside vendor",
]

MORAL_THEMES = [
    "true wealth is peace of heart, not what we show off",
    "never judge someone's worth by their clothes or status",
    "respecting parents while they are still with us",
    "honesty when nobody is watching brings lasting barakah",
    "a few gentle words can save someone's broken heart",
    "patience during hardship silently builds your strength",
    "anger destroys in one minute what took years to build",
    "quiet kindness always finds its way back to you",
    "gratitude turns what we already have into enough",
    "real success is humility after reaching the top",
    "listening with empathy heals more than giving advice",
    "keeping small promises defines a person's real character",
    "forgiving others frees your own heart from heavy weight",
    "time spent with loved ones can never be bought back",
    "helping someone without expecting credit is the purest victory",
]


def register_temp(path):
    if path and path not in TEMP_FILES:
        TEMP_FILES.append(path)
    return path


def load_story_history():
    default_data = {"used_seeds": [], "used_titles": [], "used_fallbacks": []}
    if os.path.exists(USED_TOPICS_FILE):
        try:
            with open(USED_TOPICS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k, v in default_data.items():
                    data.setdefault(k, list(v))
                return data
            if isinstance(data, list):
                default_data["used_seeds"] = data
                return default_data
        except Exception:
            pass
    return default_data


def save_story_history(history, seed_id=None, title=None, fallback_id=None):
    if seed_id and seed_id not in history["used_seeds"]:
        history["used_seeds"].append(seed_id)
    if title and title not in history["used_titles"]:
        history["used_titles"].append(title)
    if fallback_id is not None and fallback_id not in history["used_fallbacks"]:
        history["used_fallbacks"].append(fallback_id)

    history["used_seeds"] = history["used_seeds"][-1000:]
    history["used_titles"] = history["used_titles"][-500:]
    history["used_fallbacks"] = history["used_fallbacks"][-100:]

    with open(USED_TOPICS_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def pick_unique_seed(history):
    used_set = set(history.get("used_seeds", []))
    for _ in range(250):
        setting = random.choice(SETTINGS)
        chars = random.choice(CHARACTER_PAIRS)
        moral = random.choice(MORAL_THEMES)
        seed_id = f"{chars} | {setting} | {moral}"
        if seed_id not in used_set:
            return seed_id, setting, chars, moral

    setting = random.choice(SETTINGS)
    chars = random.choice(CHARACTER_PAIRS)
    moral = random.choice(MORAL_THEMES)
    seed_id = f"{chars} | {setting} | {moral} | Ep-{len(used_set) + 1}"
    return seed_id, setting, chars, moral


# =====================================================================
# 1-MINUTE DIALOGUE-BASED NATURAL URDU STORY GENERATOR
# =====================================================================
def generate_moral_story():
    history = load_story_history()
    seed_id, setting, chars, moral = pick_unique_seed(history)
    print(f"📖 Selected Fresh Story Seed:\n   {seed_id}")

    if GEMINI_API_KEY:
        try:
            story = fetch_gemini_moral_story(
                setting=setting,
                chars=chars,
                moral=moral,
                recent_titles=history.get("used_titles", [])[-25:],
            )
            if story and validate_story_structure(story):
                save_story_history(history, seed_id=seed_id, title=story.get("title"))
                print(f"✨ Gemini created fresh 1-minute moral story: {story.get('title')}")
                return story
        except Exception as e:
            print(f"⚠️ Gemini generation fallback triggered: {e}")

    print("🎭 Using handcrafted non-repeating fallback moral story library...")
    story, fb_id = pick_fallback_moral_story(history)
    save_story_history(history, seed_id=seed_id, title=story.get("title"), fallback_id=fb_id)
    return story


def fetch_gemini_moral_story(setting, chars, moral, recent_titles):
    prompt = f"""
You are the lead Urdu storyteller for "{CHANNEL_NAME}", a deeply emotional 1-minute vertical Reels/Shorts channel famous for realistic, dialogue-based life moral stories.

Create ONE completely original, heart-touching, NON-REPEATING 1-MINUTE (55 to 62 seconds) moral story in natural Pakistani Urdu.

STORY SEED:
- Characters: {chars}
- Setting: {setting}
- Core Life Moral: {moral}
- Previously told titles (DO NOT repeat plots, names, or dialogues): {json.dumps(recent_titles, ensure_ascii=False)}

STRICT LANGUAGE & ANTI-ROBOTIC RULES:
1. Write pure, natural, everyday spoken Pakistani Urdu (اردو رسم الخط).
2. NEVER sound robotic, preachy, translated, or like a news bulletin. Write the way a warm, expressive Pakistani female storyteller narrates a heartfelt real-life incident to a friend.
3. Make it DIALOGUE-BASED: characters MUST speak directly to each other in natural, realistic Urdu dialogues (with real feelings, pauses, rhetorical questions, and gentle emotion).
4. Use natural Urdu punctuation (، ۔ ؟ !) and ellipses (...) for natural breathing pauses so the voiceover sounds 100% human.
5. Total story MUST have EXACTLY 6 scenes (~9-10 seconds per scene = ~60 seconds total):
   - Scene 1: Emotional hook & setting the scene (20-24 Urdu words)
   - Scene 2: First natural dialogue / conflict starts (22-26 Urdu words)
   - Scene 3: Tension or misunderstanding deepens via dialogue (22-26 Urdu words)
   - Scene 4: Quiet turning point / emotional realization (22-26 Urdu words)
   - Scene 5: Heart-touching final dialogue that hits deep (22-26 Urdu words)
   - Scene 6: Soft, memorable 1-line life moral + warm closing (18-22 Urdu words, NO loud shouting or cheesy subscribe begging — just a subtle warm sign-off mentioning Goku Preacher).
6. For EACH scene, break the Urdu speech into 2 or 3 short `segments`. Each segment has:
   - "role": either "narrator" (storytelling line) or "dialogue" (spoken by a character)
   - "text": natural Urdu text (no emojis, no markdown, no asterisks, no quotation marks).
7. VISUAL MATCHING (CRITICAL — CAPTIONS ARE OFF, SO VISUALS MUST TELL THE STORY):
   For each scene provide TWO tightly matched, realistic, cinematic English stock-media search queries so the visuals change smoothly mid-scene to match what is being said:
   - "video_query_1": 2-4 concrete visual English words for shot 1 (e.g., "rainy bus stop night", "old man pouring tea", "sad young man window")
   - "photo_query_2": 2-4 concrete visual English words for shot 2 (e.g., "father son hands", "warm coffee cup rain", "elderly man smiling sunset")
   - "fallback_query": 2 simple broad visual English words guaranteed to exist in stock libraries (e.g., "rain night", "old man", "city street")
   - "mood": one of ["warm", "melancholy", "tense", "hopeful"]

Return ONLY valid JSON matching this exact schema:
{{
  "title": "Short gripping Roman Urdu or English title (max 70 chars)",
  "tagline": "One heartfelt emotional hook line in Roman Urdu",
  "description": "2-3 warm lines summarizing the life lesson in Roman Urdu",
  "moral_urdu": "1-sentence moral in Urdu",
  "hashtags": "#GokuPreacher #UrduMoralStories #LifeLessons #EmotionalStory #UrduShorts #Reels",
  "scenes": [
    {{
      "scene_number": 1,
      "mood": "melancholy",
      "video_query_1": "rainy street night",
      "photo_query_2": "old man waiting bench",
      "fallback_query": "rain night",
      "segments": [
        {{"role": "narrator", "text": "..."}},
        {{"role": "dialogue", "text": "..."}}
      ]
    }}
  ]
}}
"""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.92,
            "responseMimeType": "application/json",
        },
    }

    models = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"]
    last_error = "No Gemini model responded"

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        try:
            resp = requests.post(
                url,
                headers={"Content-Type": "application/json"},
                json=payload,
                timeout=75,
            )
            if resp.status_code == 200:
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text.strip())
                return json.loads(raw_text)
            last_error = f"{model} HTTP {resp.status_code}: {resp.text[:160]}"
        except Exception as e:
            last_error = f"{model} exception: {e}"

    raise RuntimeError(last_error)


def validate_story_structure(story):
    if not isinstance(story, dict):
        return False
    scenes = story.get("scenes")
    if not isinstance(scenes, list) or len(scenes) < 5:
        return False
    for sc in scenes:
        segs = sc.get("segments")
        if not isinstance(segs, list) or not segs:
            if sc.get("tts_urdu"):
                sc["segments"] = [{"role": "narrator", "text": sc["tts_urdu"]}]
            else:
                return False
        cleaned_segs = []
        for seg in sc["segments"]:
            txt = clean_urdu_for_tts(seg.get("text", ""))
            if txt:
                role = seg.get("role", "narrator")
                if role not in ("narrator", "dialogue"):
                    role = "narrator"
                cleaned_segs.append({"role": role, "text": txt})
        if not cleaned_segs:
            return False
        sc["segments"] = cleaned_segs
        sc.setdefault("video_query_1", "emotional portrait sunset")
        sc.setdefault("photo_query_2", "peaceful evening street")
        sc.setdefault("fallback_query", "city evening")
        sc.setdefault("mood", "warm")
    return True


def clean_urdu_for_tts(text):
    if not text:
        return ""
    text = str(text)
    text = re.sub(r'[*_`#"\'«»“”()\[\]{}]', " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def get_fallback_story_library():
    """Handcrafted, natural, dialogue-based 1-minute Urdu moral stories."""
    return [
        {
            "id": "fb_chai_bill",
            "title": "Toota Hua Cup Aur Asli Izzat | Heart-Touching Moral Story",
            "tagline": "Insan ki qadar uske kapron se nahi, uske dil ki wusat se hoti hai.",
            "description": "Ek barish bhari shaam mein ek chhotay se dhabe par kahi gayi do baatein jo ek ameer naujawan ki soch hamesha ke liye badal deti hain.",
            "moral_urdu": "اصل عزت دولت میں نہیں، دوسروں کا احساس رکھنے میں ہوتی ہے۔",
            "hashtags": "#GokuPreacher #UrduMoralStories #LifeLessons #EmotionalStory #UrduShorts #Reels",
            "scenes": [
                {
                    "scene_number": 1,
                    "mood": "melancholy",
                    "video_query_1": "rainy city street night",
                    "photo_query_2": "hot tea cup rain window",
                    "fallback_query": "rain night",
                    "segments": [
                        {"role": "narrator", "text": "بارش کی ایک ٹھنڈی شام، ایک نوجوان مہنگے سوٹ میں چائے کے ڈھابے پر رکا۔"},
                        {"role": "narrator", "text": "اس کے ساتھ ہی ایک بزرگ پھٹے پرانے کپڑوں میں چائے پی رہے تھے۔"},
                    ],
                },
                {
                    "scene_number": 2,
                    "mood": "tense",
                    "video_query_1": "young businessman looking annoyed",
                    "photo_query_2": "old man drinking tea",
                    "fallback_query": "tea shop",
                    "segments": [
                        {"role": "narrator", "text": "نوجوان نے ناگواری سے مالک کو آواز دی،"},
                        {"role": "dialogue", "text": "بھائی، میری چائے الگ میز پر رکھو، یہاں تو سارے غریب لوگ بیٹھے ہیں۔"},
                    ],
                },
                {
                    "scene_number": 3,
                    "mood": "melancholy",
                    "video_query_1": "elderly man calm face",
                    "photo_query_2": "pouring hot tea steam",
                    "fallback_query": "elderly man",
                    "segments": [
                        {"role": "narrator", "text": "بزرگ نے یہ سن کر بس ہلکی سی مسکراہٹ دی، کچھ نہیں کہا۔"},
                        {"role": "narrator", "text": "چند منٹ بعد نوجوان بل دینے لگا تو جیب میں بٹوہ ہی نہیں تھا۔"},
                    ],
                },
                {
                    "scene_number": 4,
                    "mood": "tense",
                    "video_query_1": "man checking pockets worried",
                    "photo_query_2": "hand giving money cash",
                    "fallback_query": "worried man",
                    "segments": [
                        {"role": "narrator", "text": "اس کا چہرہ شرمندگی سے لال ہو گیا۔ تبھی وہی بزرگ آگے بڑھے اور بولے،"},
                        {"role": "dialogue", "text": "بیٹا، پریشان نہ ہو، تمہاری چائے کے پیسے میں نے دے دیے ہیں۔"},
                    ],
                },
                {
                    "scene_number": 5,
                    "mood": "warm",
                    "video_query_1": "old man gentle smile",
                    "photo_query_2": "man looking down regret",
                    "fallback_query": "human kindness",
                    "segments": [
                        {"role": "narrator", "text": "نوجوان کی آنکھیں جھک گئیں، اس نے دھیرے سے پوچھا، آپ نے ایسا کیوں کیا؟"},
                        {"role": "dialogue", "text": "بزرگ بولے، کپڑے پرانے ہو سکتے ہیں بیٹا، مگر ظرف کبھی غریب نہیں ہونا چاہیے۔"},
                    ],
                },
                {
                    "scene_number": 6,
                    "mood": "hopeful",
                    "video_query_1": "warm sunset golden light",
                    "photo_query_2": "peaceful sunrise sky",
                    "fallback_query": "golden sunset",
                    "segments": [
                        {"role": "narrator", "text": "یاد رکھیں، انسان کا قد اس کی دولت سے نہیں، اس کے اخلاق سے ناپا جاتا ہے۔"},
                        {"role": "narrator", "text": "مزید سچی کہانیوں کے لیے گوکو پریچر کے ساتھ جڑے رہیں۔"},
                    ],
                },
            ],
        },
        {
            "id": "fb_father_phone",
            "title": "Walid Ki Aakhri Call | Ek Minute Ki Dil Choo Lene Wali Kahani",
            "tagline": "Waqt nikal jaye toh sirf pachtawa aur khamoshi reh jati hai.",
            "description": "Ek masroof beta jo har roz walid ki call baad mein karne ka kehta raha, aakhir ek jumlay ne uski aankhein khol dein.",
            "moral_urdu": "والدین کو آپ کے پیسوں سے زیادہ آپ کے تھوڑے سے وقت کی ضرورت ہوتی ہے۔",
            "hashtags": "#GokuPreacher #UrduMoralStories #ParentsLove #LifeLessons #UrduShorts #Reels",
            "scenes": [
                {
                    "scene_number": 1,
                    "mood": "tense",
                    "video_query_1": "man working laptop office night",
                    "photo_query_2": "smartphone ringing desk",
                    "fallback_query": "office laptop",
                    "segments": [
                        {"role": "narrator", "text": "رات کے دس بجے تھے، بلال اپنے آفس میں لیپ ٹاپ پر مصروف تھا۔"},
                        {"role": "narrator", "text": "تبھی اس کے فون پر ابو کی کال آئی، مگر اس نے جھنجھلا کر فون اٹھایا۔"},
                    ],
                },
                {
                    "scene_number": 2,
                    "mood": "tense",
                    "video_query_1": "stressed man talking phone",
                    "photo_query_2": "elderly father sitting alone",
                    "fallback_query": "man phone",
                    "segments": [
                        {"role": "dialogue", "text": "جی ابو، ابھی بہت کام ہے، میں کل خود فون کروں گا۔"},
                        {"role": "narrator", "text": "دوسری طرف سے چند لمحے خاموشی رہی، پھر ابو کی دھیمی آواز آئی،"},
                    ],
                },
                {
                    "scene_number": 3,
                    "mood": "melancholy",
                    "video_query_1": "old man looking window",
                    "photo_query_2": "hands holding old phone",
                    "fallback_query": "lonely old man",
                    "segments": [
                        {"role": "dialogue", "text": "بیٹا، بس یہ پوچھنا تھا کہ تم نے کھانا کھا لیا یا نہیں؟"},
                        {"role": "dialogue", "text": "بلال بولا، ابو، میں اب بچہ نہیں رہا، روز روز یہ نہ پوچھا کریں۔"},
                    ],
                },
                {
                    "scene_number": 4,
                    "mood": "melancholy",
                    "video_query_1": "man sitting quiet room night",
                    "photo_query_2": "father and child walking shadow",
                    "fallback_query": "quiet room",
                    "segments": [
                        {"role": "narrator", "text": "ابو نے ہلکی سی سانس لی اور بس اتنا کہا،"},
                        {"role": "dialogue", "text": "ٹھیک ہے بیٹا، معاف کرنا، بس آج تمہاری آواز سننے کو بہت دل کر رہا تھا۔"},
                    ],
                },
                {
                    "scene_number": 5,
                    "mood": "warm",
                    "video_query_1": "emotional man eyes tearing",
                    "photo_query_2": "son hugging old father",
                    "fallback_query": "family hug",
                    "segments": [
                        {"role": "narrator", "text": "فون بند ہوتے ہی بلال کو یاد آیا، جب وہ چھوٹا تھا تو ابو ساری رات جاگ کر اس کی باتیں سنتے تھے۔"},
                        {"role": "narrator", "text": "اس نے لیپ ٹاپ بند کیا اور سیدھا ابو کے پاس گھر چلا گیا۔"},
                    ],
                },
                {
                    "scene_number": 6,
                    "mood": "hopeful",
                    "video_query_1": "warm family dinner home",
                    "photo_query_2": "sunset warm light window",
                    "fallback_query": "warm sunset",
                    "segments": [
                        {"role": "narrator", "text": "والدین کو آپ کی دولت نہیں، بس آپ کے دو میٹھے بول اور تھوڑا سا وقت چاہیے ہوتا ہے۔"},
                        {"role": "narrator", "text": "ایسی ہی دل کو چھو لینے والی کہانیوں کے لیے گوکو پریچر کو فالو کریں۔"},
                    ],
                },
            ],
        },
        {
            "id": "fb_watchman_respect",
            "title": "Watchman Ki Ek Baat | Asli Kamyabi Kya Hai?",
            "tagline": "Upar pahunchna asaan hai, magar insaniyat zinda rakhna asli imtehan hai.",
            "description": "Ek naye manager ne gate ke watchman ko nazrandaz kiya, phir ek shaam aisi baat hui jisne usay zindagi ka sab se bada sabaq sikhaya.",
            "moral_urdu": "عہدہ جتنا بڑا ہو، لہجہ اتنا ہی نرم ہونا چاہیے۔",
            "hashtags": "#GokuPreacher #UrduMoralStories #Humility #LifeLessons #UrduShorts #Reels",
            "scenes": [
                {
                    "scene_number": 1,
                    "mood": "warm",
                    "video_query_1": "modern glass office building",
                    "photo_query_2": "security guard smiling gate",
                    "fallback_query": "office building",
                    "segments": [
                        {"role": "narrator", "text": "کاشف کو نئی کمپنی میں بڑا عہدہ ملا تو اس کا انداز ہی بدل گیا۔"},
                        {"role": "narrator", "text": "گیٹ پر کھڑا بوڑھا چوکیدار روز مسکرا کر سلام کرتا، مگر کاشف کبھی جواب نہ دیتا۔"},
                    ],
                },
                {
                    "scene_number": 2,
                    "mood": "tense",
                    "video_query_1": "man walking cold office corridor",
                    "photo_query_2": "rain evening parking lot",
                    "fallback_query": "dark hallway",
                    "segments": [
                        {"role": "narrator", "text": "ایک رات دیر سے نکلتے وقت کاشف کی گاڑی خراب ہو گئی اور بارش شروع ہو گئی۔"},
                        {"role": "narrator", "text": "تبھی وہی چوکیدار چھتری لے کر بھاگتا ہوا آیا۔"},
                    ],
                },
                {
                    "scene_number": 3,
                    "mood": "warm",
                    "video_query_1": "person holding umbrella rain",
                    "photo_query_2": "car headlights night rain",
                    "fallback_query": "rain umbrella",
                    "segments": [
                        {"role": "dialogue", "text": "صاحب، آپ گیٹ کے اندر آ جائیں، میں مکینک کو بلا لاتا ہوں۔"},
                        {"role": "narrator", "text": "کاشف حیران رہ گیا اور شرمندگی سے پوچھا،"},
                    ],
                },
                {
                    "scene_number": 4,
                    "mood": "melancholy",
                    "video_query_1": "two men talking evening rain",
                    "photo_query_2": "elderly man gentle eyes",
                    "fallback_query": "man talking",
                    "segments": [
                        {"role": "dialogue", "text": "بابا جی، میں نے تو کبھی آپ کے سلام کا جواب تک نہیں دیا، پھر آپ میری مدد کیوں کر رہے ہیں؟"},
                        {"role": "narrator", "text": "چوکیدار نے نرمی سے کہا،"},
                    ],
                },
                {
                    "scene_number": 5,
                    "mood": "warm",
                    "video_query_1": "warm lamp light night",
                    "photo_query_2": "handshake respect warm light",
                    "fallback_query": "handshake",
                    "segments": [
                        {"role": "dialogue", "text": "بیٹا، سلام میں آپ کے عہدے کو نہیں، آپ کے اندر کے انسان کو کرتا ہوں۔"},
                        {"role": "dialogue", "text": "آپ جواب نہ بھی دیں، تو میں اپنا اخلاق کیوں خراب کروں؟"},
                    ],
                },
                {
                    "scene_number": 6,
                    "mood": "hopeful",
                    "video_query_1": "morning sunlight city street",
                    "photo_query_2": "sunrise golden clouds",
                    "fallback_query": "morning sunrise",
                    "segments": [
                        {"role": "narrator", "text": "اگلی صبح کاشف نے خود رک کر پہلے چوکیدار کو سلام کیا۔ یاد رکھیں، عہدہ عارضی ہے، اخلاق ہمیشہ رہتا ہے۔"},
                        {"role": "narrator", "text": "مزید سبق آموز کہانیوں کے لیے گوکو پریچر سے جڑے رہیں۔"},
                    ],
                },
            ],
        },
        {
            "id": "fb_honest_fruit_seller",
            "title": "Kharab Aam Aur Imandari Ki Barkat | Moral Story",
            "tagline": "Jab koi nahi dekh raha hota, tab aapka zameer aapko dekh raha hota hai.",
            "description": "Ek chhotay phal farosh aur uske bete ke darmiyan ki baat jo batati hai ke imandari ka nafa hamesha sab se bada hota hai.",
            "moral_urdu": "ایمانداری وقتی نقصان لگتی ہے، مگر آخر میں وہی سب سے بڑی کامیابی بنتی ہے۔",
            "hashtags": "#GokuPreacher #UrduMoralStories #Honesty #LifeLessons #UrduShorts #Reels",
            "scenes": [
                {
                    "scene_number": 1,
                    "mood": "warm",
                    "video_query_1": "fresh fruit market stall",
                    "photo_query_2": "local bazaar colorful fruits",
                    "fallback_query": "fruit market",
                    "segments": [
                        {"role": "narrator", "text": "بازار کے کونے پر رحیم چچا پھل بیچتے تھے، اور آج ان کا نوجوان بیٹا پہلی بار ساتھ بیٹھا تھا۔"},
                        {"role": "narrator", "text": "ایک گاہک آیا اور دو کلو آم تولنے کو کہا۔"},
                    ],
                },
                {
                    "scene_number": 2,
                    "mood": "tense",
                    "video_query_1": "hands selecting fruits basket",
                    "photo_query_2": "weighing scale market",
                    "fallback_query": "fruit basket",
                    "segments": [
                        {"role": "narrator", "text": "بیٹے نے چپکے سے دو نرم اور خراب آم تھیلی کے نیچے رکھ دیے۔"},
                        {"role": "narrator", "text": "چچا نے دیکھ لیا، فورا ہاتھ روکا اور اچھے آم ڈال کر گاہک کو رخصت کیا۔"},
                    ],
                },
                {
                    "scene_number": 3,
                    "mood": "tense",
                    "video_query_1": "father talking young son",
                    "photo_query_2": "young man confused street",
                    "fallback_query": "father son",
                    "segments": [
                        {"role": "dialogue", "text": "بیٹا بولا، ابو، اگر خراب پھل ایسے نہ بیچیں تو ہمارا نقصان ہو جائے گا۔"},
                        {"role": "narrator", "text": "رحیم چچا نے بیٹے کے کندھے پر ہاتھ رکھا اور بولے،"},
                    ],
                },
                {
                    "scene_number": 4,
                    "mood": "warm",
                    "video_query_1": "wise old man speaking warmly",
                    "photo_query_2": "hands holding fresh fruit",
                    "fallback_query": "old man smiling",
                    "segments": [
                        {"role": "dialogue", "text": "بیٹا، آج سو روپے بچا کر اگر تم نے کسی کا اعتماد توڑ دیا، تو کل وہ واپس نہیں آئے گا۔"},
                        {"role": "dialogue", "text": "اور سب سے بڑی بات، اوپر والا تو سب دیکھ رہا ہے نا۔"},
                    ],
                },
                {
                    "scene_number": 5,
                    "mood": "hopeful",
                    "video_query_1": "happy customers local shop",
                    "photo_query_2": "warm evening bazaar lights",
                    "fallback_query": "evening market",
                    "segments": [
                        {"role": "narrator", "text": "اس شام وہی گاہک اپنے دو دوستوں کو ساتھ لے کر آیا اور ہفتے بھر کا پھل وہیں سے خریدا۔"},
                        {"role": "narrator", "text": "بیٹا مسکرا کر ابو کو دیکھنے لگا، اسے اصل منافع سمجھ آ چکا تھا۔"},
                    ],
                },
                {
                    "scene_number": 6,
                    "mood": "hopeful",
                    "video_query_1": "golden hour street light",
                    "photo_query_2": "sunrise peaceful sky",
                    "fallback_query": "sunrise light",
                    "segments": [
                        {"role": "narrator", "text": "دھوکے سے پیسہ تو آ سکتا ہے، مگر سکون اور برکت صرف ایمانداری میں ہے۔"},
                        {"role": "narrator", "text": "ایسی سچی کہانیوں کے لیے گوکو پریچر کے ساتھ رہیں۔"},
                    ],
                },
            ],
        },
        {
            "id": "fb_tailor_anger",
            "title": "Gusse Ke Do Lafz | Dil Torne Se Pehle Soch Lein",
            "tagline": "Gusse mein bola gaya ek lafz saalon ke rishton mein darar daal deta hai.",
            "description": "Ek dost ki khamoshi aur doosre ke gusse ki kahani jo sikhata hai ke sabar aur narmi sab se badi taaqat hai.",
            "moral_urdu": "غصے کے ایک لمحے پر قابو پا لینا، زندگی بھر کے پچھتاوے سے بچا لیتا ہے۔",
            "hashtags": "#GokuPreacher #UrduMoralStories #Patience #Friendship #UrduShorts #Reels",
            "scenes": [
                {
                    "scene_number": 1,
                    "mood": "warm",
                    "video_query_1": "two friends sitting park bench",
                    "photo_query_2": "two cups coffee table",
                    "fallback_query": "park bench",
                    "segments": [
                        {"role": "narrator", "text": "سعد اور حارث بچپن کے دوست تھے، مگر کاروبار میں ایک چھوٹے سے نقصان پر سعد آپے سے باہر ہو گیا۔"},
                        {"role": "narrator", "text": "اس نے سب کے سامنے حارث کو خوب برا بھلا کہہ دیا۔"},
                    ],
                },
                {
                    "scene_number": 2,
                    "mood": "tense",
                    "video_query_1": "angry man arguing gesture",
                    "photo_query_2": "sad man listening quietly",
                    "fallback_query": "man stressed",
                    "segments": [
                        {"role": "dialogue", "text": "سعد چلایا، تمہارے ساتھ کام کرنا میری سب سے بڑی غلطی تھی!"},
                        {"role": "narrator", "text": "حارث نے کوئی جواب نہ دیا، بس خاموشی سے اٹھ کر چلا گیا۔"},
                    ],
                },
                {
                    "scene_number": 3,
                    "mood": "melancholy",
                    "video_query_1": "man sitting alone window rain",
                    "photo_query_2": "broken glass table closeup",
                    "fallback_query": "man alone",
                    "segments": [
                        {"role": "narrator", "text": "اگلے دن جب سعد کا غصہ ٹھنڈا ہوا تو اسے اپنی غلطی کا احساس ہوا۔"},
                        {"role": "narrator", "text": "وہ حارث کے گھر گیا اور معافی مانگتے ہوئے بولا،"},
                    ],
                },
                {
                    "scene_number": 4,
                    "mood": "melancholy",
                    "video_query_1": "two men talking serious sunset",
                    "photo_query_2": "paper crumpled hand",
                    "fallback_query": "sunset walk",
                    "segments": [
                        {"role": "dialogue", "text": "یار، کل غصے میں بہت کچھ کہہ گیا، مجھے معاف کر دو۔"},
                        {"role": "narrator", "text": "حارث نے ایک سادہ کاغذ مٹھی میں مروڑا، پھر سیدھا کر کے سعد کے ہاتھ میں دیا۔"},
                    ],
                },
                {
                    "scene_number": 5,
                    "mood": "warm",
                    "video_query_1": "hands holding paper closeup",
                    "photo_query_2": "friends hugging emotional",
                    "fallback_query": "friends together",
                    "segments": [
                        {"role": "dialogue", "text": "حارث بولا، دیکھو، میں نے تمہیں معاف تو کر دیا، مگر کاغذ کی سلوٹیں پھر بھی رہ جاتی ہیں۔"},
                        {"role": "dialogue", "text": "اس لیے غصے میں کبھی وہ بات نہ کہو جو بعد میں واپس نہ لی جا سکے۔"},
                    ],
                },
                {
                    "scene_number": 6,
                    "mood": "hopeful",
                    "video_query_1": "calm lake sunset reflection",
                    "photo_query_2": "golden sky peaceful evening",
                    "fallback_query": "calm sunset",
                    "segments": [
                        {"role": "narrator", "text": "رشتے شیشے کی طرح ہوتے ہیں، انہیں غصے کی آگ سے نہیں، صبر کی نرمی سے سنبھالا جاتا ہے۔"},
                        {"role": "narrator", "text": "مزید بامعنی کہانیوں کے لیے گوکو پریچر کے ساتھ جڑے رہیں۔"},
                    ],
                },
            ],
        },
    ]


def pick_fallback_moral_story(history):
    library = get_fallback_story_library()
    used_fb = set(history.get("used_fallbacks", []))
    fresh = [s for s in library if s["id"] not in used_fb]
    if not fresh:
        history["used_fallbacks"] = []
        fresh = library
    chosen = random.choice(fresh)
    return chosen, chosen["id"]


# =====================================================================
# MEDIA FETCHING ENGINE (SCRIPT-MATCHED VIDEOS & PHOTOS - 9:16 READY)
# =====================================================================
def is_valid_video_file(filepath):
    if not filepath or not os.path.exists(filepath) or os.path.getsize(filepath) < 35000:
        return False
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height,duration",
                "-of", "json",
                filepath,
            ],
            stderr=subprocess.DEVNULL,
            timeout=15,
        ).decode()
        info = json.loads(out)
        streams = info.get("streams", [])
        if not streams:
            return False
        w = int(streams[0].get("width", 0) or 0)
        h = int(streams[0].get("height", 0) or 0)
        return w >= 320 and h >= 320
    except Exception:
        return False


def verify_and_prepare_photo(filepath):
    try:
        with Image.open(filepath) as im:
            im = im.convert("RGB")
            w, h = im.size
            if w < 400 or h < 400:
                return False
            im = ImageEnhance.Contrast(im).enhance(1.07)
            im = ImageEnhance.Color(im).enhance(1.06)
            im = ImageEnhance.Brightness(im).enhance(0.97)
            im.save(filepath, "JPEG", quality=93)
        return True
    except Exception:
        return False


def fetch_pexels_video(query, filename):
    if not PEXELS_API_KEY or not query:
        return None
    try:
        encoded = urllib.parse.quote(query.strip())
        url = f"https://api.pexels.com/videos/search?query={encoded}&orientation=portrait&per_page=10"
        r = requests.get(
            url,
            headers={"Authorization": PEXELS_API_KEY, "User-Agent": HEADERS["User-Agent"]},
            timeout=18,
        )
        if r.status_code == 200:
            videos = r.json().get("videos", [])
            random.shuffle(videos)
            for v in videos:
                files = v.get("video_files", [])
                mp4s = [f for f in files if f.get("file_type") == "video/mp4" and f.get("link")]
                mp4s.sort(key=lambda x: abs((x.get("width") or 720) - 1080))
                for fobj in mp4s:
                    link = fobj["link"]
                    if link in USED_MEDIA_URLS:
                        continue
                    USED_MEDIA_URLS.add(link)
                    vr = requests.get(link, headers=HEADERS, timeout=30)
                    if vr.status_code == 200 and len(vr.content) > 50000:
                        with open(filename, "wb") as out:
                            out.write(vr.content)
                        if is_valid_video_file(filename):
                            register_temp(filename)
                            print(f"  [🎬 PEXELS VIDEO] '{query}'")
                            return filename
    except Exception as e:
        print(f"  [!] Pexels video skip ({query}): {e}")
    return None


def fetch_pixabay_video(query, filename):
    if not PIXABAY_API_KEY or not query:
        return None
    try:
        encoded = urllib.parse.quote(query.strip())
        url = (
            f"https://pixabay.com/api/videos/?key={PIXABAY_API_KEY}"
            f"&q={encoded}&safesearch=true&per_page=15"
        )
        r = requests.get(url, headers=HEADERS, timeout=20)
        if r.status_code == 200:
            hits = r.json().get("hits", [])
            vertical_hits = []
            other_hits = []
            for h in hits:
                vids = h.get("videos", {})
                med = vids.get("medium") or vids.get("large") or vids.get("small") or {}
                w = med.get("width", 0)
                ht = med.get("height", 0)
                if ht >= w and ht > 0:
                    vertical_hits.append(h)
                else:
                    other_hits.append(h)
            random.shuffle(vertical_hits)
            random.shuffle(other_hits)

            for hit in vertical_hits + other_hits:
                videos = hit.get("videos", {})
                vid_url = (
                    videos.get("medium", {}).get("url")
                    or videos.get("large", {}).get("url")
                    or videos.get("small", {}).get("url")
                )
                if vid_url and vid_url not in USED_MEDIA_URLS:
                    USED_MEDIA_URLS.add(vid_url)
                    vr = requests.get(vid_url, headers=HEADERS, timeout=30)
                    if vr.status_code == 200 and len(vr.content) > 50000:
                        with open(filename, "wb") as f:
                            f.write(vr.content)
                        if is_valid_video_file(filename):
                            register_temp(filename)
                            print(f"  [🎬 PIXABAY VIDEO] '{query}'")
                            return filename
    except Exception as e:
        print(f"  [!] Pixabay video skip ({query}): {e}")
    return None


def fetch_mixkit_video(query, filename):
    if not query:
        return None
    try:
        slug = urllib.parse.quote(query.lower().strip().replace(" ", "-"))
        search_url = f"https://mixkit.co/free-stock-video/{slug}/"
        resp = requests.get(search_url, headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            mp4_urls = re.findall(r'https://assets\.mixkit\.co/videos/[^\s"\'<>]+\.mp4', resp.text)
            fresh = [u for u in mp4_urls if u not in USED_MEDIA_URLS]
            random.shuffle(fresh)
            for chosen_url in fresh[:4]:
                USED_MEDIA_URLS.add(chosen_url)
                vr = requests.get(chosen_url, headers=HEADERS, timeout=25)
                if vr.status_code == 200 and len(vr.content) > 50000:
                    with open(filename, "wb") as f:
                        f.write(vr.content)
                    if is_valid_video_file(filename):
                        register_temp(filename)
                        print(f"  [🎥 MIXKIT VIDEO] '{query}'")
                        return filename
    except Exception:
        pass
    return None


def fetch_scene_video(primary_query, fallback_query, filename):
    queries = [q for q in [primary_query, fallback_query] if q]
    words = primary_query.split()
    if len(words) > 2:
        queries.insert(1, " ".join(words[:2]))

    for q in queries:
        for fetcher in (fetch_pexels_video, fetch_pixabay_video, fetch_mixkit_video):
            res = fetcher(q, filename)
            if res:
                return res
    return None


def fetch_pexels_photo(query, filename):
    if not PEXELS_API_KEY or not query:
        return None
    try:
        encoded = urllib.parse.quote(query.strip())
        url = f"https://api.pexels.com/v1/search?query={encoded}&orientation=portrait&per_page=12"
        r = requests.get(
            url,
            headers={"Authorization": PEXELS_API_KEY, "User-Agent": HEADERS["User-Agent"]},
            timeout=18,
        )
        if r.status_code == 200:
            photos = r.json().get("photos", [])
            random.shuffle(photos)
            for p in photos:
                src = p.get("src", {})
                img_url = src.get("large2x") or src.get("portrait") or src.get("large")
                if img_url and img_url not in USED_MEDIA_URLS:
                    USED_MEDIA_URLS.add(img_url)
                    ir = requests.get(img_url, headers=HEADERS, timeout=18)
                    if ir.status_code == 200 and len(ir.content) > 20000:
                        with open(filename, "wb") as f:
                            f.write(ir.content)
                        if verify_and_prepare_photo(filename):
                            register_temp(filename)
                            print(f"  [📸 PEXELS PHOTO] '{query}'")
                            return filename
    except Exception as e:
        print(f"  [!] Pexels photo skip ({query}): {e}")
    return None


def fetch_pixabay_photo(query, filename):
    if not PIXABAY_API_KEY or not query:
        return None
    for orient in ("vertical", "all"):
        try:
            encoded = urllib.parse.quote(query.strip())
            url = (
                f"https://pixabay.com/api/?key={PIXABAY_API_KEY}"
                f"&q={encoded}&image_type=photo&orientation={orient}&safesearch=true&per_page=15"
            )
            r = requests.get(url, headers=HEADERS, timeout=18)
            if r.status_code == 200:
                hits = r.json().get("hits", [])
                random.shuffle(hits)
                for hit in hits:
                    img_url = hit.get("largeImageURL") or hit.get("webformatURL")
                    if img_url and img_url not in USED_MEDIA_URLS:
                        USED_MEDIA_URLS.add(img_url)
                        ir = requests.get(img_url, headers=HEADERS, timeout=18)
                        if ir.status_code == 200 and len(ir.content) > 20000:
                            with open(filename, "wb") as f:
                                f.write(ir.content)
                            if verify_and_prepare_photo(filename):
                                register_temp(filename)
                                print(f"  [📸 PIXABAY PHOTO] '{query}' ({orient})")
                                return filename
        except Exception as e:
            print(f"  [!] Pixabay photo skip ({query}): {e}")
    return None


def fetch_bing_hd_photo(query, filename):
    if not query:
        return None
    try:
        encoded = urllib.parse.quote(f"{query} cinematic realistic photography portrait")
        b_url = (
            f"https://www.bing.com/images/async?q={encoded}"
            f"&first=1&count=18&adlt=moderate&qft=+filterui:imagesize-large"
        )
        r = requests.get(b_url, headers=HEADERS, timeout=18)
        if r.status_code == 200:
            urls = re.findall(r'murl&quot;:&quot;(https?://[^&]+?\.(?:jpg|jpeg|png))&quot;', r.text)
            fresh = [
                u for u in urls
                if u not in USED_MEDIA_URLS
                and not any(
                    bad in u.lower()
                    for bad in ["shutterstock", "istock", "alamy", "getty", "123rf", "dreamstime", "watermark"]
                )
            ]
            random.shuffle(fresh)
            for img_url in fresh[:6]:
                try:
                    USED_MEDIA_URLS.add(img_url)
                    ir = requests.get(img_url, headers=HEADERS, timeout=12)
                    if ir.status_code == 200 and len(ir.content) > 25000:
                        with open(filename, "wb") as f:
                            f.write(ir.content)
                        if verify_and_prepare_photo(filename):
                            register_temp(filename)
                            print(f"  [🌐 HD PHOTO] '{query}'")
                            return filename
                except Exception:
                    continue
    except Exception:
        pass
    return None


def fetch_scene_photo(primary_query, fallback_query, filename):
    queries = [q for q in [primary_query, fallback_query] if q]
    words = primary_query.split()
    if len(words) > 2:
        queries.insert(1, " ".join(words[:2]))

    for q in queries:
        for fetcher in (fetch_pexels_photo, fetch_pixabay_photo, fetch_bing_hd_photo):
            res = fetcher(q, filename)
            if res:
                return res

    img = Image.new("RGB", (TARGET_WIDTH, TARGET_HEIGHT), (22, 18, 28))
    img.save(filename, "JPEG", quality=92)
    register_temp(filename)
    return filename


# =====================================================================
# NATURAL HUMAN-LIKE FEMALE URDU STORYTELLING VOICEOVER (EDGE-TTS)
# =====================================================================
async def synthesize_segment_tts(text, out_mp3, role="narrator"):
    """
    Synthesizes a single Urdu beat with subtle natural prosody shifts
    between warm narration and expressive character dialogue.
    """
    if role == "dialogue":
        rate = "-2%"
        pitch = "+2Hz"
    else:
        rate = "-6%"
        pitch = "-1Hz"

    last_err = None
    for attempt in range(3):
        try:
            comm = edge_tts.Communicate(text, voice=VOICE_NAME, rate=rate, pitch=pitch)
            await comm.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
                register_temp(out_mp3)
                return out_mp3
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"Edge-TTS failed after 3 retries: {last_err}")


def generate_silence_wav(filename, duration_sec=0.26, sample_rate=44100):
    num_samples = int(duration_sec * sample_rate)
    with wave.open(filename, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * num_samples)
    register_temp(filename)
    return filename


async def synthesize_scene_voiceover(segments, scene_idx):
    """
    Builds a warm, expressive, non-robotic scene audio track by synthesizing
    each narration/dialogue beat with natural breathing pauses between beats.
    """
    part_wavs = []
    breath_pause = generate_silence_wav(f"pause_{scene_idx}.wav", duration_sec=0.26)

    for seg_idx, seg in enumerate(segments):
        txt = clean_urdu_for_tts(seg.get("text", ""))
        if not txt:
            continue
        role = seg.get("role", "narrator")
        raw_mp3 = f"raw_s{scene_idx}_seg{seg_idx}.mp3"
        clean_wav = register_temp(f"clean_s{scene_idx}_seg{seg_idx}.wav")

        await synthesize_segment_tts(txt, raw_mp3, role=role)

        subprocess.run(
            [
                "ffmpeg", "-y", "-i", raw_mp3,
                "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB",
                "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le",
                clean_wav,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        part_wavs.append(clean_wav)
        if seg_idx < len(segments) - 1:
            part_wavs.append(breath_pause)

    concat_list = register_temp(f"voice_concat_{scene_idx}.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for pw in part_wavs:
            f.write(f"file '{pw}'\n")

    mastered = register_temp(f"voice_scene_{scene_idx}.m4a")
    af_chain = (
        "highpass=f=85,"
        "equalizer=f=210:t=q:w=1.2:g=2.5,"
        "equalizer=f=3000:t=q:w=1.4:g=1.6,"
        "equalizer=f=6800:t=q:w=1.8:g=-1.5,"
        "acompressor=threshold=-18dB:ratio=2.6:attack=8:release=90:makeup=3.0dB,"
        "apad=pad_dur=0.32"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", concat_list,
            "-af", af_chain,
            "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
            mastered,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return mastered


# =====================================================================
# SOULFUL EMOTIONAL PIANO & AMBIENT PAD BGM (PURE PYTHON, CRASH-PROOF)
# =====================================================================
def synthesize_emotional_piano_bgm(filename="emotional_bgm.wav", duration_sec=16.0, sample_rate=44100):
    """
    Synthesizes a soft, warm, loopable emotional piano & string-pad progression
    (Am7 -> Fmaj7 -> Cmaj7 -> G) ideal for heartfelt Urdu moral stories.
    """
    chords = [
        (110.00, [220.00, 261.63, 329.63, 392.00, 329.63, 261.63]),
        (87.31,  [174.61, 220.00, 261.63, 329.63, 261.63, 220.00]),
        (130.81, [261.63, 329.63, 392.00, 493.88, 392.00, 329.63]),
        (98.00,  [196.00, 246.94, 293.66, 392.00, 293.66, 246.94]),
    ]

    num_samples = int(duration_sec * sample_rate)
    two_pi = 2.0 * math.pi
    frames = bytearray()

    for i in range(num_samples):
        t = i / float(sample_rate)
        chord_idx = int(t // 4.0) % len(chords)
        ct = t % 4.0
        bass_f, notes = chords[chord_idx]

        pad_env = math.sin(math.pi * (ct / 4.0)) ** 0.6
        pad = (
            0.22 * math.sin(two_pi * bass_f * t)
            + 0.14 * math.sin(two_pi * (bass_f * 2.0) * t)
            + 0.10 * math.sin(two_pi * notes[1] * t)
        ) * pad_env

        step_dur = 4.0 / len(notes)
        step_idx = min(int(ct / step_dur), len(notes) - 1)
        nt = ct - (step_idx * step_dur)
        nf = notes[step_idx]

        attack = min(1.0, nt / 0.025)
        decay = math.exp(-3.1 * nt)
        piano = (
            0.26 * math.sin(two_pi * nf * t)
            + 0.08 * math.sin(two_pi * (nf * 2.0) * t) * math.exp(-5.0 * nt)
            + 0.03 * math.sin(two_pi * (nf * 3.0) * t) * math.exp(-7.0 * nt)
        ) * attack * decay

        loop_env = 1.0
        if t < 0.15:
            loop_env = t / 0.15
        elif t > duration_sec - 0.15:
            loop_env = (duration_sec - t) / 0.15

        val = max(-0.95, min(0.95, (pad + piano) * 0.65 * loop_env))
        frames.extend(struct.pack("<h", int(val * 32767.0)))

    with wave.open(filename, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(frames)

    register_temp(filename)
    return filename


def get_media_duration(path):
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        stderr=subprocess.DEVNULL,
    ).decode().strip()
    return max(float(out), 2.5)


def get_video_stream_duration(path):
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                path,
            ],
            stderr=subprocess.DEVNULL,
        ).decode().strip()
        if out and out != "N/A":
            return max(float(out), 2.0)
    except Exception:
        pass
    return get_media_duration(path)


# =====================================================================
# CINEMATIC 9:16 VIDEOGRAPHY ENGINE (NO CAPTIONS, SMOOTH MOTION & XFADE)
# =====================================================================
def get_mood_color_filter(mood):
    """Consistent filmic color grading tailored to the emotional mood of each scene."""
    mood_grades = {
        "warm": "eq=contrast=1.06:saturation=1.10:brightness=-0.01,colorbalance=rs=0.05:gs=0.02:bs=-0.04:rm=0.03:bm=-0.03",
        "melancholy": "eq=contrast=1.08:saturation=0.88:brightness=-0.03,colorbalance=rs=-0.03:gs=0.00:bs=0.05:rm=-0.02:bm=0.03",
        "tense": "eq=contrast=1.12:saturation=0.92:brightness=-0.04,colorbalance=rs=-0.02:gs=0.01:bs=0.04:rm=0.01:bm=0.02",
        "hopeful": "eq=contrast=1.05:saturation=1.14:brightness=0.01,colorbalance=rs=0.06:gs=0.03:bs=-0.03:rm=0.04:bm=-0.02",
    }
    return mood_grades.get(mood, mood_grades["warm"])


def render_cinematic_shot(media_path, is_video, duration, mood, shot_index, out_clip):
    """
    Renders a single full-frame 9:16 (1080x1920) cinematic visual shot with:
    - ZERO captions / ZERO text clutter
    - Mood-matched film color grading & soft lens vignette
    - Smooth 30fps Ken Burns camera motion on photos (push-in / pull-out / gentle pan)
    - Unified 15360 timebase so xfade transitions never hit timebase mismatch errors
    """
    color_grade = get_mood_color_filter(mood)
    vignette = "vignette=PI/5"
    total_frames = max(int(math.ceil(duration * FPS)), FPS)
    denom = total_frames + 2  # Guarantees 0 <= on/denom < 1 with no comma-escaping risks

    if is_video:
        vf = (
            f"scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={TARGET_WIDTH}:{TARGET_HEIGHT},setsar=1,"
            f"fps={FPS},{color_grade},{vignette},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-t", f"{duration:.3f}", "-i", media_path,
            "-vf", vf,
            "-t", f"{duration:.3f}",
            "-an", "-r", str(FPS),
            "-video_track_timescale", "15360",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            out_clip,
        ]
    else:
        move_type = shot_index % 4
        if move_type == 0:
            # Smooth slow push-in (1.00 -> 1.14)
            z_expr = f"1.0+0.14*(on/{denom})"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"
        elif move_type == 1:
            # Smooth slow pull-out (1.14 -> 1.00)
            z_expr = f"1.14-0.14*(on/{denom})"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"
        elif move_type == 2:
            # Gentle horizontal drift left-to-right at 1.12x
            z_expr = "1.12"
            x_expr = f"(iw-iw/zoom)*(on/{denom})"
            y_expr = "ih/2-(ih/zoom/2)"
        else:
            # Gentle horizontal drift right-to-left at 1.12x
            z_expr = "1.12"
            x_expr = f"(iw-iw/zoom)*(1-(on/{denom}))"
            y_expr = "ih/2-(ih/zoom/2)"

        # Single-frame input (no -loop 1) so zoompan emits exact total_frames smoothly
        vf = (
            f"scale=1620:2880:force_original_aspect_ratio=increase,"
            f"crop=1620:2880,setsar=1,"
            f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={total_frames}:s={TARGET_WIDTH}x{TARGET_HEIGHT}:fps={FPS},"
            f"{color_grade},{vignette},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-i", media_path,
            "-vf", vf,
            "-t", f"{duration:.3f}",
            "-an", "-r", str(FPS),
            "-video_track_timescale", "15360",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            out_clip,
        ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        safe_vf = (
            f"scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={TARGET_WIDTH}:{TARGET_HEIGHT},setsar=1,fps={FPS},{color_grade},{vignette},format=yuv420p"
        )
        safe_cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{duration:.3f}", "-i", media_path,
            "-vf", safe_vf,
            "-t", f"{duration:.3f}",
            "-an", "-r", str(FPS),
            "-video_track_timescale", "15360",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            out_clip,
        ]
        subprocess.run(safe_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    register_temp(out_clip)
    return out_clip


def render_story_scene(scene, idx, total_scenes):
    """
    Renders one story scene (~9-10s) with 2 script-matched cinematic visual cuts
    joined by a smooth 0.45s crossfade, perfectly synced to the female Urdu voiceover.
    """
    segments = scene["segments"]
    mood = scene.get("mood", "warm")
    q1 = scene.get("video_query_1", "emotional portrait sunset")
    q2 = scene.get("photo_query_2", "peaceful street evening")
    fb_q = scene.get("fallback_query", "city evening")

    audio_path = asyncio.run(synthesize_scene_voiceover(segments, idx))
    total_dur = get_media_duration(audio_path)

    xfade_dur = 0.45
    shot1_dur = round((total_dur / 2.0) + (xfade_dur / 2.0), 3)
    shot2_dur = round((total_dur - (total_dur / 2.0)) + (xfade_dur / 2.0), 3)

    # Alternate visual rhythm across scenes for rich video + photo storytelling flow
    if idx % 2 == 0:
        vid1 = fetch_scene_video(q1, fb_q, f"vid_s{idx}_1.mp4")
        if vid1:
            media1, is_vid1 = vid1, True
        else:
            media1, is_vid1 = fetch_scene_photo(q1, fb_q, f"img_s{idx}_1.jpg"), False

        media2, is_vid2 = fetch_scene_photo(q2, fb_q, f"img_s{idx}_2.jpg"), False
    else:
        media1, is_vid1 = fetch_scene_photo(q1, fb_q, f"img_s{idx}_1.jpg"), False
        vid2 = fetch_scene_video(q2, fb_q, f"vid_s{idx}_2.mp4")
        if vid2:
            media2, is_vid2 = vid2, True
        else:
            media2, is_vid2 = fetch_scene_photo(q2, fb_q, f"img_s{idx}_2.jpg"), False

    sub1 = render_cinematic_shot(media1, is_vid1, shot1_dur, mood, idx * 2, f"sub_{idx}_1.mp4")
    sub2 = render_cinematic_shot(media2, is_vid2, shot2_dur, mood, idx * 2 + 1, f"sub_{idx}_2.mp4")

    scene_out = register_temp(f"scene_final_{idx}.mp4")
    actual_sub1_dur = get_video_stream_duration(sub1)
    offset = max(0.5, round(actual_sub1_dur - xfade_dur, 3))

    extra_fade = ""
    if idx == 0:
        extra_fade += ",fade=t=in:st=0:d=0.55"
    if idx == total_scenes - 1:
        fade_out_start = max(0.5, round(total_dur - 1.1, 3))
        extra_fade += f",fade=t=out:st={fade_out_start}:d=1.0"

    try:
        filter_complex = (
            f"[0:v]settb=AVTB,fps={FPS},format=yuv420p[v0];"
            f"[1:v]settb=AVTB,fps={FPS},format=yuv420p[v1];"
            f"[v0][v1]xfade=transition=fade:duration={xfade_dur}:offset={offset}"
            f"{extra_fade},format=yuv420p[v]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", sub1,
                "-i", sub2,
                "-i", audio_path,
                "-filter_complex", filter_complex,
                "-map", "[v]", "-map", "2:a",
                "-r", str(FPS),
                "-video_track_timescale", "15360",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest",
                scene_out,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        lst = register_temp(f"scene_list_{idx}.txt")
        with open(lst, "w", encoding="utf-8") as f:
            f.write(f"file '{sub1}'\nfile '{sub2}'\n")
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-f", "concat", "-safe", "0", "-i", lst,
                "-i", audio_path,
                "-map", "0:v", "-map", "1:a",
                "-video_track_timescale", "15360",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest",
                scene_out,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    return scene_out


def combine_scenes_with_smooth_xfade(scene_files, out_path):
    """Joins all rendered scenes with smooth 0.35s video dissolves & subtle audio crossfades."""
    if len(scene_files) == 1:
        subprocess.run(["cp", scene_files[0], out_path], check=True)
        return out_path

    xfade_d = 0.35
    durations = [get_video_stream_duration(sf) for sf in scene_files]

    cmd = ["ffmpeg", "-y"]
    for sf in scene_files:
        cmd.extend(["-i", sf])

    prep_filters = [
        f"[{i}:v]settb=AVTB,fps={FPS},format=yuv420p[sv{i}]"
        for i in range(len(scene_files))
    ]
    v_filters = []
    a_filters = []
    cur_v = "[sv0]"
    cur_a = "[0:a]"
    cumulative = durations[0]

    for i in range(1, len(scene_files)):
        offset = max(0.5, round(cumulative - xfade_d, 3))
        next_v = f"[v{i}]"
        next_a = f"[a{i}]"
        v_filters.append(f"{cur_v}[sv{i}]xfade=transition=dissolve:duration={xfade_d}:offset={offset}{next_v}")
        a_filters.append(f"{cur_a}[{i}:a]acrossfade=d={xfade_d}:c1=tri:c2=tri{next_a}")
        cur_v = next_v
        cur_a = next_a
        cumulative = offset + durations[i]

    filter_complex = ";".join(prep_filters + v_filters + a_filters)
    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", cur_v, "-map", cur_a,
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "192k",
        out_path,
    ])

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out_path
    except subprocess.CalledProcessError:
        print("  [!] Smooth scene xfade fallback -> clean concat")
        concat_file = register_temp("master_concat.txt")
        with open(concat_file, "w", encoding="utf-8") as f:
            for sf in scene_files:
                f.write(f"file '{sf}'\n")
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_file,
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                out_path,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return out_path


def build_full_video(story_data):
    scenes = story_data["scenes"]
    scene_files = []

    for idx, scene in enumerate(scenes):
        print(
            f"🎬 Scene {idx + 1}/{len(scenes)} "
            f"[{scene.get('mood', 'warm')}] -> "
            f"Shot 1: '{scene.get('video_query_1')}' | Shot 2: '{scene.get('photo_query_2')}'"
        )
        s_file = render_story_scene(scene, idx, len(scenes))
        scene_files.append(s_file)

    raw_output = register_temp("raw_story.mp4")
    combine_scenes_with_smooth_xfade(scene_files, raw_output)

    total_dur = get_media_duration(raw_output)
    print(f"⏱️ Final Story Runtime: {round(total_dur, 1)} seconds")

    print("🎹 Mixing Warm Emotional Piano Score...")
    final_output = "final_reel.mp4"
    try:
        bgm_path = synthesize_emotional_piano_bgm("emotional_bgm.wav", duration_sec=16.0)
        fade_out_start = max(1.0, round(total_dur - 2.2, 2))
        filter_complex = (
            f"[1:a]volume=0.14,afade=t=in:st=0:d=1.5,afade=t=out:st={fade_out_start}:d=2.2[bgm];"
            f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[a]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", raw_output,
                "-stream_loop", "-1", "-i", bgm_path,
                "-filter_complex", filter_complex,
                "-map", "0:v", "-map", "[a]",
                "-c:v", "libx264", "-preset", "fast", "-crf", "22",
                "-maxrate", "3500k", "-bufsize", "7000k",
                "-movflags", "+faststart",
                "-c:a", "aac", "-b:a", "192k",
                final_output,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return final_output
    except Exception as e:
        print(f"⚠️ BGM mix fallback note: {e}")
        subprocess.run(["cp", raw_output, final_output], check=True)
        return final_output


def cleanup_temp_files():
    for path in TEMP_FILES:
        if path and os.path.exists(path) and path not in ("final_reel.mp4", USED_TOPICS_FILE):
            try:
                os.remove(path)
            except Exception:
                pass


# =====================================================================
# FACEBOOK & TELEGRAM AUTO-PUBLISHING (GOKU PREACHER)
# =====================================================================
def resolve_fb_page_credentials():
    page_id = FB_PAGE_ID
    token = FB_ACCESS_TOKEN

    m = re.search(r"(\d{8,})", page_id)
    if m:
        page_id = m.group(1)

    try:
        r = requests.get(
            "https://graph.facebook.com/v20.0/me/accounts",
            params={"access_token": token},
            timeout=15,
        )
        if r.status_code == 200:
            pages = r.json().get("data", [])
            if pages:
                for p in pages:
                    if p.get("id") == page_id or p.get("name", "").lower() in page_id.lower():
                        print(f"  [✓] Matched Facebook Page: {p.get('name')} ({p.get('id')})")
                        return p.get("id"), p.get("access_token", token)
                first_page = pages[0]
                print(f"  [✓] Using Default Facebook Page: {first_page.get('name')} ({first_page.get('id')})")
                return first_page.get("id"), first_page.get("access_token", token)
    except Exception as e:
        print(f"  [!] FB account check note: {e}")

    return page_id, token


def upload_to_facebook(video_path, story_data):
    if not FB_ACCESS_TOKEN or not FB_PAGE_ID:
        print("⚠️ Facebook credentials missing in environment variables.")
        return False, "FB Secrets missing"

    page_id, page_token = resolve_fb_page_credentials()
    print(f"🚀 Uploading 1-Minute Moral Story to Facebook Page ID: {page_id}...")
    url = f"https://graph-video.facebook.com/v20.0/{page_id}/videos"

    title = story_data.get("title", f"{CHANNEL_NAME} - 1 Minute Moral Story")
    tagline = story_data.get("tagline", "Ek chhoti si kahani, zindagi ka bada sabaq.")
    description = story_data.get(
        "description",
        "Rozana dil ko choo lene wali Urdu moral stories ke liye Goku Preacher ko follow karein.",
    )
    hashtags = story_data.get(
        "hashtags",
        "#GokuPreacher #UrduMoralStories #LifeLessons #EmotionalStory #Reels",
    )

    full_post_description = (
        f"{title}\n\n"
        f"✨ {tagline}\n\n"
        f"📖 {description}\n\n"
        f"👉 Follow {CHANNEL_NAME} for daily 1-minute Urdu moral stories!\n\n"
        f"{hashtags}"
    )

    try:
        with open(video_path, "rb") as vf:
            payload = {
                "access_token": page_token,
                "title": title,
                "description": full_post_description,
            }
            files = {"source": vf}
            resp = requests.post(url, data=payload, files=files, timeout=360)
            print("Facebook API Status:", resp.status_code, resp.text)
            if resp.status_code == 200 and "id" in resp.json():
                vid_id = resp.json()["id"]
                return True, f"Published on FB! (Video ID: {vid_id})"
            err_msg = resp.json().get("error", {}).get("message", resp.text[:140])
            return False, f"FB Error: {err_msg}"
    except Exception as e:
        print(f"Facebook Upload Exception: {e}")
        return False, str(e)[:120]


def send_to_telegram(video_path, story_data, fb_ok, fb_msg):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("⚠️ Telegram credentials missing.")
        return

    print("📲 Uploading 1-Minute Moral Story & Report to Telegram...")
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendVideo"
    fb_status_line = f"✅ Facebook Auto-Post: {fb_msg}" if fb_ok else f"⚠️ Facebook Auto-Post: {fb_msg}"

    caption = (
        f"✨ {CHANNEL_NAME} | {story_data.get('title')}\n\n"
        f"💭 {story_data.get('tagline')}\n\n"
        f"📖 Moral:\n{story_data.get('moral_urdu', '')}\n\n"
        f"📝 {story_data.get('description')}\n\n"
        f"🏷️ {story_data.get('hashtags')}\n\n"
        f"{fb_status_line}"
    )[:1000]

    with open(video_path, "rb") as vf:
        resp = requests.post(
            url,
            data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption, "supports_streaming": True},
            files={"video": vf},
            timeout=240,
        )
        print("Telegram Upload Status:", resp.status_code, resp.text[:200])

    if resp.status_code != 200:
        print("Retrying Telegram upload without caption...")
        with open(video_path, "rb") as vf:
            requests.post(
                url,
                data={"chat_id": TELEGRAM_CHAT_ID},
                files={"video": vf},
                timeout=240,
            )


if __name__ == "__main__":
    story = generate_moral_story()
    print(f"✨ {CHANNEL_NAME} Story Title:", story.get("title"))
    try:
        final_vid = build_full_video(story)
        fb_success, fb_info = upload_to_facebook(final_vid, story)
        send_to_telegram(final_vid, story, fb_success, fb_info)
    finally:
        cleanup_temp_files()
