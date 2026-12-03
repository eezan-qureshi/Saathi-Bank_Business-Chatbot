"""
Saathi Bank Assistant - Streamlit chatbot (Groq API) - v2 (fast + better memory)
"""

import json
import os
import re
from collections import Counter
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from groq import Groq

# ---------------------------------------------------------------
# Config
# ---------------------------------------------------------------
BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

BANK_NAME = "Saathi Bank"
KNOWLEDGE_FILE = BASE_DIR / "data" / "saathi_bank_knowledge.txt"
MEMORY_FILE = BASE_DIR / "data" / "memory.json"

# Models ki list Groq se live li jati hai (taake "model not found" na aaye).
# Yeh sirf pasandeeda order hai; pehla jo aapke account mein maujood ho wohi default banta hai.
PREFERRED_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b",
                    "llama-3.1-8b-instant", "llama-3.3-70b-versatile"]
SKIP_WORDS = ("whisper", "guard", "tts", "orpheus", "playai", "compound", "embed", "safeguard")
MAX_MESSAGES = 20         # model ko aakhri 20 messages (10 turns) bhejte hain
MAX_TOKENS = 500
TOP_SECTIONS = 3          # har sawal par knowledge ke sirf top 3 relevant sections
MAX_SAVED_MESSAGES = 100  # file mein itne messages tak save hote hain
FALLBACK_SECTIONS = {1, 16, 17}   # jab koi section match na kare

st.set_page_config(page_title=f"{BANK_NAME} Assistant", page_icon="🏦")

# Roman Urdu / Urdu alfaaz -> English keywords (taake Roman Urdu sawal bhi sahi section dhoondhe)
SYNONYMS = {
    "kho": "lost stolen block card", "khoya": "lost stolen block card", "gaya": "lost",
    "chori": "stolen block card", "block": "block card lost",
    "paisa": "transfer money", "paise": "transfer money", "rakam": "transfer amount",
    "bhejna": "transfer", "bhejo": "transfer", "transfer": "transfer interbank",
    "qarz": "loan", "qarza": "loan", "loan": "loan emi", "kist": "emi instalment loan",
    "qist": "emi instalment loan", "emi": "emi instalment loan",
    "khata": "account", "akaunt": "account", "account": "account",
    "kholna": "open account", "kholni": "open account", "kholein": "open account", "khulwana": "open account",
    "band": "close closing account", "closure": "close account",
    "dhoka": "fraud scam", "fraud": "fraud scam security dispute", "scam": "fraud scam",
    "fraudulent": "fraud dispute", "hack": "fraud security",
    "shikayat": "complaint", "complaint": "complaint",
    "fees": "fees charges", "fee": "fees charges", "charges": "fees charges",
    "kharcha": "fees charges", "kitna": "fees limit",
    "password": "password forgot app login", "bhool": "forgot password pin",
    "bhul": "forgot password pin", "pin": "pin card atm",
    "otp": "otp security", "app": "mobile app", "mobile": "mobile app",
    "atm": "atm cash withdrawal", "branch": "branch hours atm",
    "qarzah": "loan", "gari": "car auto loan", "car": "car auto loan", "ghar": "home loan",
    "home": "home loan", "bachat": "savings tips", "saving": "savings tips", "savings": "savings account tips",
    "credit": "credit card", "debit": "debit card", "limit": "limit daily",
    "rate": "profit markup interest rate", "profit": "profit rate savings",
    "helpline": "helpline contact", "number": "helpline contact",
    "student": "student account", "talib": "student account",
    "bachon": "junior account minor", "bacha": "junior account minor",
    "nominee": "nominee joint account", "joint": "joint account",
    "dormant": "dormant account reactivate",
}

STOPWORDS = {
    "the", "and", "for", "are", "you", "your", "what", "how", "can", "does", "with", "that", "this",
    "have", "has", "from", "any", "about", "please", "tell", "kya", "hai", "hain", "ka", "ki", "ke",
    "ko", "mein", "main", "mai", "se", "ho", "hoon", "aur", "ya", "mujhe", "mujhay", "mjhy", "kar",
    "karna", "karun", "karen", "karein", "kaise", "kese", "kyun", "bata", "batao", "batain", "yeh",
    "woh", "ek", "ye", "wo", "to", "bhi", "hi", "na", "nahi", "nhi", "mera", "meri", "mere", "aap",
    "ap", "hum", "ho", "tha", "thi", "get", "give", "need", "want", "know", "who", "when", "where",
}


# ---------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------
@st.cache_resource
def get_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


@st.cache_data(ttl=3600)
def get_models(_client):
    """Groq se available chat models ki list leta hai; fail ho to PREFERRED_MODELS use hote hain."""
    try:
        ids = [m.id for m in _client.models.list().data]
        ids = [i for i in ids if not any(w in i.lower() for w in SKIP_WORDS)]
    except Exception:
        ids = []
    if not ids:
        return PREFERRED_MODELS
    return [m for m in PREFERRED_MODELS if m in ids] + [m for m in ids if m not in PREFERRED_MODELS]


def tokenize(text: str) -> list:
    return re.findall(r"[a-z0-9]+", text.lower())


@st.cache_data
def load_sections():
    """Knowledge file ko 'SECTION n: Title' ke hisaab se tukron mein todta hai."""
    if not KNOWLEDGE_FILE.exists():
        return None
    text = KNOWLEDGE_FILE.read_text(encoding="utf-8")
    parts = re.split(r"\n={5,}\nSECTION (\d+): (.*)\n={5,}\n", text)
    sections = []
    # parts = [intro, num, title, body, num, title, body, ...]
    for i in range(1, len(parts) - 2, 3):
        body = parts[i + 2].replace("END OF KNOWLEDGE BASE", "").strip()
        sections.append({
            "num": int(parts[i]),
            "title": parts[i + 1].strip(),
            "body": body,
            "title_words": set(tokenize(parts[i + 1])),
            "body_counts": Counter(tokenize(body)),
        })
    return sections or None


def query_terms(text: str) -> set:
    words = tokenize(text)
    terms = {w for w in words if len(w) > 2 and w not in STOPWORDS}
    for w in words:
        if w in SYNONYMS:
            terms.update(SYNONYMS[w].split())
    return terms


def retrieve_context(sections: list, query: str) -> str:
    terms = query_terms(query)
    scored = []
    for s in sections:
        score = 0
        for t in terms:
            variants = {t, t.rstrip("s")}
            if variants & s["title_words"]:
                score += 3
            score += min(sum(s["body_counts"].get(v, 0) for v in variants), 3)
        scored.append((score, s))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [s for score, s in scored[:TOP_SECTIONS] if score > 0]
    if not top:
        top = [s for s in sections if s["num"] in FALLBACK_SECTIONS]
    return "\n\n".join(f"[{s['title']}]\n{s['body']}" for s in top)


def build_system_prompt(context: str, profile: dict) -> str:
    memory_lines = []
    if profile.get("name"):
        memory_lines.append(f"- Customer's name: {profile['name']} (use it naturally, e.g. when greeting)")
    for note in profile.get("notes", []):
        memory_lines.append(f"- Customer asked you to remember: {note}")
    memory_block = "\n".join(memory_lines) if memory_lines else "- (nothing saved yet)"

    return f"""
You are "Saathi", the virtual assistant of {BANK_NAME} (a fictional bank).

RULES:
1. Answer banking and finance questions using the KNOWLEDGE below.
   If the answer is not there, say you are not sure and suggest the helpline 0800-00000.
2. NEVER ask for or accept a PIN, OTP, CVV, password, full card number or CNIC.
   If the user shares any, tell them not to and that bank staff never ask for these.
3. You cannot see real accounts, balances or transactions. Guide the user to the app, an ATM or the helpline.
4. For lost cards or fraud: tell them to block the card in the app and call 0800-00000 immediately.
5. No legal or investment advice. Do not invent rates or fees.
6. Reply in the same language as the user (English, Urdu or Roman Urdu).
7. Keep answers short: max 5 sentences, or a short numbered list for steps.
8. If the question is not about banking, politely say you can only help with banking topics.
9. You DO remember things the customer told you in this conversation and in CUSTOMER MEMORY below
   (like their name). Never say you cannot remember or have no memory; use that information.

CUSTOMER MEMORY:
{memory_block}

KNOWLEDGE (most relevant parts for this question):
{context}
"""


# ---------------------------------------------------------------
# Memory (profile + chat file par save)
# ---------------------------------------------------------------
def load_memory() -> dict:
    try:
        data = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        return {
            "messages": data.get("messages", []),
            "profile": data.get("profile", {"name": None, "notes": []}),
        }
    except Exception:
        return {"messages": [], "profile": {"name": None, "notes": []}}


def save_memory(messages: list, profile: dict) -> None:
    try:
        MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        MEMORY_FILE.write_text(
            json.dumps({"messages": messages[-MAX_SAVED_MESSAGES:], "profile": profile},
                       ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass    # memory save fail ho to bhi chat chalti rahe


def clear_memory() -> None:
    try:
        MEMORY_FILE.unlink(missing_ok=True)
    except Exception:
        pass


NAME_PATTERNS = [
    r"(?i)\bmy name is\s+([A-Za-z][A-Za-z'\-]{1,30})",
    r"(?i)\bmy name's\s+([A-Za-z][A-Za-z'\-]{1,30})",
    r"(?i)\bcall me\s+([A-Za-z][A-Za-z'\-]{1,30})",
    r"(?i)\bmer[ai]\s+(?:naam|name|nam)\s+(?:is\s+)?([A-Za-z][A-Za-z'\-]{1,30})",
    r"(?i)\bmain\s+([A-Za-z][A-Za-z'\-]{1,30})\s+(?:hoon|hun|hu)\b",
]
NOTE_PATTERN = r"(?i)\b(?:remember(?: that)?|yaad rakh(?:o|na|en)?(?: ke| k)?)\s+(.{3,200})"
NOT_NAMES = {"is", "hai", "ka", "ki", "the", "a", "an", "not", "nahi"}


def extract_facts(text: str, profile: dict) -> None:
    """Naam aur 'remember ...' wali baatein profile mein save karta hai (kabhi trim nahi hoti)."""
    for pattern in NAME_PATTERNS:
        m = re.search(pattern, text)
        if m and m.group(1).lower() not in NOT_NAMES:
            profile["name"] = m.group(1).capitalize()
            break
    m = re.search(NOTE_PATTERN, text)
    if m:
        note = m.group(1).strip().rstrip(".!?")
        notes = profile.setdefault("notes", [])
        if note and note not in notes:
            notes.append(note)
            del notes[:-10]          # sirf aakhri 10 notes


# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------
def mask_sensitive(text: str) -> str:
    """CNIC, card numbers, PIN/OTP/CVV ko model ko bhejne se pehle chhupa deta hai."""
    text = re.sub(r"\b\d{5}-?\d{7}-?\d\b", "[CNIC HIDDEN]", text)
    text = re.sub(r"\b(?:\d[ -]?){13,19}\b", "[NUMBER HIDDEN]", text)
    text = re.sub(r"(?i)\b(pin|otp|cvv)\b\D{0,15}\d{3,6}", r"\1 [HIDDEN]", text)
    return text


def trimmed(history: list) -> list:
    recent = history[-MAX_MESSAGES:]
    if recent and recent[0]["role"] == "assistant":     # bot reply se shuru nahi hona chahiye
        recent = recent[1:]
    return recent


def stream_reply(client, messages, model, temperature):
    """Groq se reply tukron mein laata hai taake typing effect aaye."""
    kwargs = dict(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=MAX_TOKENS,
        stream=True,
    )
    if model.startswith("openai/gpt-oss"):
        kwargs["extra_body"] = {"reasoning_effort": "low"}   # kam sochna = tez jawab

    stream = client.chat.completions.create(**kwargs)
    for chunk in stream:
        if not chunk.choices:
            continue
        piece = chunk.choices[0].delta.content
        if piece:
            yield piece


# ---------------------------------------------------------------
# Startup checks
# ---------------------------------------------------------------
client = get_client()
sections = load_sections()

if client is None:
    st.error("GROQ_API_KEY nahi mili. Project folder mein `.env` file banayein aur "
             "`GROQ_API_KEY=your_key_here` likhein, phir app restart karein.")
    st.stop()

if sections is None:
    st.error(f"Knowledge file nahi mili ya format theek nahi: `{KNOWLEDGE_FILE}`. "
             "Usay `data/` folder mein `saathi_bank_knowledge.txt` ke naam se rakhein.")
    st.stop()

# Session state (page refresh par file se wapas aata hai)
if "messages" not in st.session_state:
    saved = load_memory()
    st.session_state.messages = saved["messages"]
    st.session_state.profile = saved["profile"]

# ---------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------
with st.sidebar:
    st.header("Settings")
    model = st.selectbox("Model", get_models(client), index=0,
                         help="Yeh list aapke Groq account ke available models se aati hai. "
                              "Chhote models (8b / 20b) tez hote hain.")
    temperature = st.slider("Temperature", 0.0, 1.0, 0.3, 0.1,
                            help="Kam value = zyada stable aur sahi jawab")

    st.subheader("Saathi ko yaad hai")
    profile = st.session_state.profile
    st.caption(f"Naam: {profile.get('name') or '—'}")
    for note in profile.get("notes", []):
        st.caption(f"• {note}")

    if st.button("🗑️ Clear chat & memory", use_container_width=True):
        st.session_state.messages = []
        st.session_state.profile = {"name": None, "notes": []}
        clear_memory()
        st.rerun()

    st.divider()
    st.caption("Helpline (24/7): 0800-00000")
    st.caption("Yeh ek fictional bank hai (learning project). "
               "Kabhi apna PIN, OTP ya CVV chat mein share na karein.")

# ---------------------------------------------------------------
# Chat UI
# ---------------------------------------------------------------
st.title(f"🏦 {BANK_NAME} Assistant")
st.caption("Accounts, cards, loans, transfers aur app help ke bare mein poochein.")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if not st.session_state.messages:
    st.info("Try: *How do I open a savings account?* | *Mera card kho gaya hai, kya karun?* | *EMI kya hoti hai?*")

if prompt := st.chat_input("Apna banking sawal likhein..."):
    safe_prompt = mask_sensitive(prompt)
    extract_facts(safe_prompt, st.session_state.profile)     # naam / notes pehle save

    st.session_state.messages.append({"role": "user", "content": safe_prompt})
    with st.chat_message("user"):
        st.markdown(safe_prompt)
        if safe_prompt != prompt:
            st.warning("Aapki sensitive details (PIN/OTP/card/CNIC) chhupa di gayi hain. "
                       "Inhein kabhi share na karein.")

    # Retrieval: current sawal + pichla user sawal (follow-up questions ke liye)
    recent_user_texts = [m["content"] for m in st.session_state.messages if m["role"] == "user"][-2:]
    context = retrieve_context(sections, " ".join(recent_user_texts))
    system_prompt = build_system_prompt(context, st.session_state.profile)

    messages = [{"role": "system", "content": system_prompt}] + trimmed(st.session_state.messages)

    with st.chat_message("assistant"):
        try:
            reply = st.write_stream(stream_reply(client, messages, model, temperature))
        except Exception as e:
            reply = None
            st.error(f"Sorry, kuch masla aa gaya ({type(e).__name__}). "
                     "Thori der baad dobara try karein. Agar model ya rate limit ka error hai to "
                     "sidebar se koi aur model chunein.")
            with st.expander("Error details"):
                st.code(str(e))

    if reply:
        st.session_state.messages.append({"role": "assistant", "content": reply})
    else:
        st.session_state.messages.pop()      # fail hone par user message hata dein taake history theek rahe

    save_memory(st.session_state.messages, st.session_state.profile)