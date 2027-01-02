import logging, httpx
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type
from app.config import DATA_GOV_API_KEY
from app.data.maharashtra_locations import MAHARASHTRA_DISTRICTS, DISTRICT_ENGLISH

log = logging.getLogger(__name__)
TO = httpx.Timeout(12.0, connect=5.0)
IST = ZoneInfo("Asia/Kolkata")

def _today_ist():
    """Render server UTC वर चालतो — भावाची तारीख भारतीय (IST) वेळेनुसार घे"""
    return datetime.now(IST).date()

def english_district(name: str) -> str:
    """DB मध्ये district मराठी नावाने असतो (उदा. \"पुणे\") — data.gov/Agmarknet ला इंग्रजी नाव लागतं.
    मराठी नाव, district key किंवा आधीच इंग्रजी नाव — तिन्ही स्वीकारतो."""
    if not name:
        return "Pune"
    name = name.strip()
    for key, (mr, _t, _la, _lo) in MAHARASHTRA_DISTRICTS.items():
        if name == mr:
            return DISTRICT_ENGLISH.get(key, key.replace("_", " ").title())
    k = name.lower().replace(" ", "_")
    if k in DISTRICT_ENGLISH:
        return DISTRICT_ENGLISH[k]
    return name.title()

DATA_GOV_URL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
AGMARKNET_URL = "https://agmarknet.gov.in/SearchCmmMkt.aspx"

DISTRICT_MARKETS = {
    "pune":       ["Pune", "Pimpri"],
    "nashik":     ["Lasalgaon", "Pimpalgaon", "Ozar", "Rahuri"],
    "solapur":    ["Solapur", "Pandharpur"],
    "ahmednagar": ["Rahuri", "Shrirampur", "Ahmednagar"],
    "mumbai":     ["Vashi"],
    "sangli":     ["Sangli", "Miraj"],
    "satara":     ["Satara", "Karad"],
    "kolhapur":   ["Kolhapur"],
    "jalgaon":    ["Jalgaon", "Bhusawal"],
    "aurangabad": ["Aurangabad", "Lasur"],
    "latur":      ["Latur", "Udgir"],
    "nanded":     ["Nanded", "Mudkhed"],
}

CROP_MAP = {
    # कांदा
    "kandya":"Onion","kanda":"Onion","कांदा":"Onion","onion":"Onion","pyaj":"Onion","pyaaj":"Onion",
    # टोमॅटो
    "tomato":"Tomato","tamatar":"Tomato","टोमॅटो":"Tomato","tomatoe":"Tomato",
    # बटाटा
    "batata":"Potato","potato":"Potato","बटाटा":"Potato","aloo":"Potato","alu":"Potato",
    # लसूण
    "lasun":"Garlic","garlic":"Garlic","लसूण":"Garlic","lahsun":"Garlic",
    # आले
    "aale":"Ginger","ginger":"Ginger","आले":"Ginger","adrak":"Ginger",
    # मिरची
    "mirchi":"Chilli","chilli":"Chilli","मिरची":"Chilli","chili":"Chilli",
    # कोबी
    "kobi":"Cabbage","cabbage":"Cabbage","कोबी":"Cabbage",
    # फ्लॉवर
    "flower":"Cauliflower","cauliflower":"Cauliflower","फ्लॉवर":"Cauliflower","phulkobi":"Cauliflower",
    # वांगे
    "vange":"Brinjal","brinjal":"Brinjal","वांगे":"Brinjal","baingan":"Brinjal",
    # भेंडी
    "bhendi":"Lady Finger","ladyfinger":"Lady Finger","भेंडी":"Lady Finger","okra":"Lady Finger","bhindi":"Lady Finger",
    # गाजर
    "gajar":"Carrot","carrot":"Carrot","गाजर":"Carrot",
    # मुळा
    "mula":"Radish","radish":"Radish","मुळा":"Radish","mooli":"Radish",
    # पालक
    "palak":"Spinach","spinach":"Spinach","पालक":"Spinach",
    # मेथी
    "methi":"Fenugreek","fenugreek":"Fenugreek","मेथी":"Fenugreek",
    # दुधी
    "dudhi":"Bottle Gourd","lauki":"Bottle Gourd","दुधी":"Bottle Gourd",
    # दोडका
    "dodka":"Ridge Gourd","ridge gourd":"Ridge Gourd","दोडका":"Ridge Gourd",
    # कारले
    "karle":"Bitter Gourd","bitter gourd":"Bitter Gourd","कारले":"Bitter Gourd","karela":"Bitter Gourd",
    # घेवडा
    "ghevda":"Beans","beans":"Beans","घेवडा":"Beans",
    # वाटाणा
    "vatana":"Peas","peas":"Peas","वाटाणा":"Peas","matar":"Peas",
    # काकडी
    "kakdi":"Cucumber","cucumber":"Cucumber","काकडी":"Cucumber",
    # कोथिंबीर
    "kothimbir":"Coriander","coriander":"Coriander","कोथिंबीर":"Coriander","dhania":"Coriander",
    # गहू
    "gavhu":"Wheat","wheat":"Wheat","गहू":"Wheat",
    # मका
    "makka":"Maize","maize":"Maize","मका":"Maize","corn":"Maize",
    # सोयाबीन
    "soybean":"Soyabean","soya":"Soyabean","सोयाबीन":"Soyabean",
    # कापूस
    "kapus":"Cotton","cotton":"Cotton","कापूस":"Cotton",
    # ऊस
    "us":"Sugarcane","sugarcane":"Sugarcane","ऊस":"Sugarcane",
    # द्राक्षे
    "draksha":"Grapes","grapes":"Grapes","द्राक्षे":"Grapes","angur":"Grapes",
    # डाळिंब
    "dalimb":"Pomegranate","pomegranate":"Pomegranate","डाळिंब":"Pomegranate","anar":"Pomegranate",
    # आंबा
    "amba":"Mango","mango":"Mango","आंबा":"Mango","hapus":"Alphonso Mango",
    # केळी
    "keli":"Banana","banana":"Banana","केळी":"Banana",
    # पपई
    "papai":"Papaya","papaya":"Papaya","पपई":"Papaya",
    # चिकू
    "chiku":"Sapota","sapota":"Sapota","चिकू":"Sapota",
    # लिंबू
    "limbu":"Lemon","lemon":"Lemon","लिंबू":"Lemon",
    # संत्री
    "santri":"Orange","orange":"Orange","संत्री":"Orange",
    # स्ट्रॉबेरी
    "strawberry":"Strawberry","स्ट्रॉबेरी":"Strawberry",
    # तूर
    "tur":"Tur Dal","toor":"Tur Dal","तूर":"Tur Dal","arhar":"Tur Dal",
    # हरभरा
    "harbhara":"Gram","chana":"Gram","हरभरा":"Gram",
    # मूग
    "mug":"Green Gram","moong":"Green Gram","मूग":"Green Gram",
    # उडीद
    "udid":"Black Gram","urad":"Black Gram","उडीद":"Black Gram",
}

# Emoji map for display
CROP_EMOJI = {
    "Onion":"🧅","Tomato":"🍅","Potato":"🥔","Garlic":"🧄","Ginger":"🫚",
    "Chilli":"🌶️","Cabbage":"🥬","Cauliflower":"🥦","Brinjal":"🍆",
    "Lady Finger":"🌿","Carrot":"🥕","Radish":"🌿","Spinach":"🥬",
    "Grapes":"🍇","Pomegranate":"🍎","Mango":"🥭","Alphonso Mango":"🥭",
    "Banana":"🍌","Papaya":"🍈","Lemon":"🍋","Orange":"🍊",
    "Strawberry":"🍓","Wheat":"🌾","Maize":"🌽","Soyabean":"🌿",
    "Cotton":"🌿","Sugarcane":"🎋","Tur Dal":"🌿","Gram":"🌿",
    "Green Gram":"🌿","Black Gram":"🌿","Beans":"🫘","Peas":"🫛",
    "Cucumber":"🥒","Coriander":"🌿","Fenugreek":"🌿",
    "Bottle Gourd":"🌿","Ridge Gourd":"🌿","Bitter Gourd":"🌿",
}

async def get_mandi_prices(district: str = "Pune", crop: str = None, crops: list = None) -> str:
    display_district = district          # farmer ला दाखवायचं नाव (मराठी)
    district = english_district(district)  # API/DB साठी इंग्रजी नाव
    today = _today_ist().strftime("%d-%b-%Y")
    if crops:
        crop_names = list(dict.fromkeys([CROP_MAP.get(c.lower(), c.capitalize()) for c in crops]))
    elif crop:
        crop_names = [CROP_MAP.get(crop.lower(), crop.capitalize())]
    else:
        # टीप: farmer ने कुठलंच पीक सांगितलेलं नाही (ना संदेशात, ना नोंदणीत) — पूर्वी इथे
        # Onion/Tomato/Wheat दाखवलं जायचं (assumed default), जे शेतकऱ्याने विचारलंच नव्हतं.
        # आता कधीच स्वतःहून अंदाज न घेता, थेट विचारतो — "जे विचारलं तेच उत्तर" हे तत्त्व.
        return ("🌾 कोणत्या पिकाचा भाव हवाय? पिकाचं नाव पाठवा (उदा. \"[तुमचं पीक] भाव\")\n\n"
                "_(तुमचं पीक एकदा सांगितलं की पुढच्या वेळी लगेच तेच दाखवीन)_")
    used_default = False
    district_lower = district.lower()
    markets = DISTRICT_MARKETS.get(district_lower, [district])
    all_prices = []

    for market in markets:
        for c in crop_names:
            if DATA_GOV_API_KEY and DATA_GOV_API_KEY != "PASTE_HERE":
                try:
                    prices = await _fetch_data_gov(c, district, market)
                    all_prices.extend(prices)
                except Exception as e:
                    log.warning(f"Data.gov {market} {c}: {e}")
            if not any(p.get("market") == market for p in all_prices):
                try:
                    prices = await _fetch_agmarknet(c, district, today, market)
                    all_prices.extend(prices)
                except Exception as e:
                    log.warning(f"Agmarknet {market}: {e}")

    if not all_prices:
        yday = (_today_ist() - timedelta(days=1)).strftime("%d-%b-%Y")
        for c in crop_names:
            try:
                prices = await _fetch_agmarknet(c, district, yday)
                all_prices.extend(prices)
            except: pass

    if not all_prices:
        from app.services.database import get_mandi_history
        for c in crop_names:
            hist = await get_mandi_history(c, district, 7)
            if hist:
                hist = sorted(hist, key=lambda h: str(h.get("price_date", "")), reverse=True)
                all_prices.extend([{
                    "commodity": h["commodity"], "market": h["market"],
                    "min_price": h["min_price"], "max_price": h["max_price"],
                    "modal_price": h["modal_price"], "source": "saved",
                    "date": _parse_date(h.get("price_date"))
                } for h in hist[:3]])

    if all_prices:
        await _store([p for p in all_prices if p.get("source") == "live"], district)
        return _fmt(all_prices, today, display_district, used_default)

    return _fallback(today, display_district, district)

# data.gov.in चे field names आवृत्तीनुसार बदलतात (min_price / Min_x0020_Price / Min Price) — सगळे चालतात.
_DG_KEYS = {
    "min":    ("min_price", "Min_Price", "Min_x0020_Price", "Min Price"),
    "max":    ("max_price", "Max_Price", "Max_x0020_Price", "Max Price"),
    "modal":  ("modal_price", "Modal_Price", "Modal_x0020_Price", "Modal Price"),
    "market": ("market", "Market"),
    "date":   ("arrival_date", "Arrival_Date", "Arrival Date"),
}
_DG_LOWER = True   # filter names lowercase (state) की Capital (State) — जे चाललं ते लक्षात ठेवतो

def _g(rec: dict, key: str, default=None):
    for k in _DG_KEYS[key]:
        v = rec.get(k)
        if v not in (None, ""):
            return v
    return default

def _parse_date(s):
    if not s:
        return None
    if hasattr(s, "year"):
        return s
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(str(s).strip()[:11], fmt).date()
        except ValueError:
            continue
    return None

@retry(stop=stop_after_attempt(2), wait=wait_fixed(1), retry=retry_if_exception_type(httpx.TimeoutException))
async def _dg_call(commodity: str, district: str, market, lower: bool) -> list:
    f = (lambda n: f"filters[{n}]") if not lower else (lambda n: f"filters[{n.lower()}]")
    params = {"api-key": DATA_GOV_API_KEY, "format": "json", "limit": "30",
              f("State"): "Maharashtra", f("District"): district, f("Commodity"): commodity}
    if market: params[f("Market")] = market
    async with httpx.AsyncClient(timeout=TO) as c:
        r = await c.get(DATA_GOV_URL, params=params)
        if r.status_code == 200:
            return r.json().get("records", []) or []
    return []

async def _fetch_data_gov(commodity: str, district: str, market: str = None) -> list:
    """फक्त सर्वात ताज्या तारखेचे भाव देतो, आणि प्रत्येक भावासोबत त्याची खरी तारीख."""
    global _DG_LOWER
    recs = []
    for lower in (_DG_LOWER, not _DG_LOWER):
        recs = await _dg_call(commodity, district, market, lower)
        if recs:
            _DG_LOWER = lower
            break
    rows = []
    for rec in recs:
        try:
            d = _parse_date(_g(rec, "date"))
            modal = float(_g(rec, "modal", 0) or 0)
            if not d or modal <= 0:
                continue
            rows.append({
                "commodity": rec.get("commodity") or rec.get("Commodity") or commodity,
                "market": _g(rec, "market", market or district),
                "min_price": float(_g(rec, "min", 0) or 0),
                "max_price": float(_g(rec, "max", 0) or 0),
                "modal_price": modal, "date": d, "source": "live",
            })
        except (ValueError, TypeError):
            continue
    if not rows:
        return []
    latest = max(r["date"] for r in rows)
    return [r for r in rows if r["date"] == latest][:3]

@retry(stop=stop_after_attempt(2), wait=wait_fixed(1), retry=retry_if_exception_type(httpx.TimeoutException))
async def _fetch_agmarknet(commodity: str, district: str, date_str: str, market: str = "All") -> list:
    params = {
        "Tx_Commodity": commodity, "Tx_State": "Maharashtra",
        "Tx_District": district, "Tx_Market": market,
        "DateFrom": date_str, "DateTo": date_str,
        "Fr_Date": date_str, "To_Date": date_str, "Tx_Trend": "0",
        "Tx_CommodityHead": commodity, "Tx_StateHead": "Maharashtra",
        "Tx_DistrictHead": district, "Tx_MarketHead": market
    }
    async with httpx.AsyncClient(timeout=TO) as c:
        r = await c.get(AGMARKNET_URL, params=params)
        if r.status_code == 200:
            rows = _parse(r.text, commodity)
            d = _parse_date(date_str)
            for x in rows:
                x["date"] = d
            return rows
    return []

def _parse(html: str, commodity: str) -> list:
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "lxml")
        table = soup.find("table", {"id": "cphBody_GridPriceData"})
        if not table: return []
        results = []
        for row in table.find_all("tr")[1:5]:
            cols = [td.text.strip() for td in row.find_all("td")]
            if len(cols) >= 7:
                try:
                    results.append({
                        "commodity": commodity, "market": cols[2],
                        "min_price": float(cols[4].replace(",","") or 0),
                        "max_price": float(cols[5].replace(",","") or 0),
                        "modal_price": float(cols[6].replace(",","") or 0),
                        "source": "live"
                    })
                except: continue
        return results
    except Exception as e:
        log.error(f"Parse: {e}")
        return []

async def _store(prices: list, district: str):
    try:
        from app.services.database import store_mandi
        records = [{
            "commodity": p["commodity"], "district": district,
            "market": p.get("market", district),
            "min_price": p.get("min_price", 0),
            "max_price": p.get("max_price", 0),
            "modal_price": p.get("modal_price", 0),
            "price_date": (p.get("date") or _today_ist()).isoformat()
        } for p in prices]
        await store_mandi(records)
    except Exception as e:
        log.warning(f"Store: {e}")

async def get_trend(commodity: str, district: str = "Pune") -> str:
    try:
        from app.services.database import get_mandi_history
        display = district
        district = english_district(district)
        data = await get_mandi_history(commodity, district, 7)
        if len(data) < 2:
            return f"📊 *{commodity}* साठी पुरेसा डेटा नाही.\n७ दिवसांनंतर trend दिसेल!"
        prices = [d["modal_price"] for d in data]
        first, last = prices[0], prices[-1]
        change = last - first
        pct = (change / first * 100) if first > 0 else 0
        arrow = "📈" if change > 0 else "📉" if change < 0 else "➡️"
        word = "वाढला" if change > 0 else "घटला" if change < 0 else "स्थिर"
        return (f"📊 *{commodity} ७-दिवस कल — {display}*\n\n"
                f"{arrow} भाव *{word}*: ₹{abs(change):.0f}/क्विंटल ({pct:.1f}%)\n"
                f"• ७ दिवसांपूर्वी: ₹{first:.0f}\n• आज: ₹{last:.0f}\n\n"
                f"_स्रोत: KrishiMitra DB_")
    except Exception as e:
        log.error(f"Trend: {e}")
        return "📊 भावाचा कल काढता आला नाही."

async def get_trend_line(commodity: str, district: str = "Pune") -> str:
    """daily broadcast sathi — ek chhoti, ek-oli trend (7-din tulnet)"""
    try:
        from app.services.database import get_mandi_history
        data = await get_mandi_history(commodity, english_district(district), 7)
        if len(data) < 2:
            return ""
        prices = [d["modal_price"] for d in data]
        first, last = prices[0], prices[-1]
        change = last - first
        pct = (change / first * 100) if first > 0 else 0
        if abs(pct) < 1:
            return f"➡️ {commodity}: भाव स्थिर आहे (गेल्या ७ दिवसांत)"
        arrow = "📈" if change > 0 else "📉"
        word = "वाढला" if change > 0 else "घटला"
        return f"{arrow} {commodity}: ₹{abs(change):.0f} ने {word} (गेल्या ७ दिवसांत, {abs(pct):.0f}%)"
    except Exception as e:
        log.warning(f"Trend line: {e}")
        return ""

def _age_label(p: dict, today_d) -> str:
    d = p.get("date")
    if not d:
        return "❓ तारीख माहीत नाही"
    diff = (today_d - d).days
    if diff <= 0:
        return "✅ आजचे"
    if diff == 1:
        return "🕐 कालचे"
    return f"⚠️ {d.strftime('%d-%m-%Y')} चे (जुने)"

def _fmt(prices: list, date_str: str, district: str, used_default: bool = False) -> str:
    today_d = _today_ist()
    lines = [f"📊 *{district} मंडई भाव*\n"]
    seen = set()
    stale = False
    for p in prices:
        key = f"{p['commodity']}_{p.get('market','')}"
        if key in seen: continue
        seen.add(key)
        emoji = CROP_EMOJI.get(p["commodity"], "🌾")
        d = p.get("date")
        if not d or (today_d - d).days > 1:
            stale = True
        lines.append(
            f"{emoji} *{p['commodity']}* — {p.get('market', district)}\n"
            f"   किमान: ₹{p.get('min_price',0):.0f} | कमाल: ₹{p.get('max_price',0):.0f} | "
            f"*मोडल भाव: ₹{p.get('modal_price',0):.0f}*/क्विंटल {_age_label(p, today_d)}\n"
        )
    lines.append("━━━━━━━━━━━━")
    if stale:
        lines.append("⚠️ काही भाव जुन्या तारखेचे आहेत. विकण्यापूर्वी मंडईत किंवा आडत्याकडे खात्री करा.")
    if used_default:
        lines.append("_(तुम्ही पीक सांगितलं नाही म्हणून काही सामान्य पिकांचे भाव दाखवले — तुमच्या पिकाचं नाव पाठवा, नेमका भाव सांगतो)_")
    lines.append("_स्रोत: data.gov.in / Agmarknet (मंडईचा दैनिक अहवाल, दिवसातून एकदा अपडेट होतो)_")
    return "\n".join(lines)

def _fallback(date_str: str, display: str, district: str) -> str:
    markets = DISTRICT_MARKETS.get(district.lower(), [district])
    return (f"📊 *{display} मंडई भाव — {date_str}*\n\n"
            f"⚠️ ताजी माहिती सध्या उपलब्ध नाही.\n\n"
            f"*{display} जवळच्या मंडया:* {', '.join(markets)}\n\n"
            f"*इथे तपासा:*\n"
            f"🌐 agmarknet.gov.in\n"
            f"🌐 data.gov.in\n\n"
            f"📞 किसान हेल्पलाइन: 1800-180-1551\n"
            f"_KrishiMitra_ 🌾")
