import os
import json
import urllib.request
from datetime import datetime, timezone, timedelta

STOCKS_CONFIG = [
    {"code": "TMGH", "name": "مجموعة طلعت مصطفى القابضة", "shariah": True, "default_price": 79.24},
    {"code": "LUTS", "name": "لوتس للتنمية الزراعية", "shariah": True, "default_price": 0.667},
    {"code": "COMI", "name": "البنك التجاري الدولي", "shariah": False, "default_price": 82.40},
    {"code": "PHDC", "name": "بالم هيلز للتعمير", "shariah": True, "default_price": 6.45},
    {"code": "FWRY", "name": "فوري لتكنولوجيا البنوك", "shariah": True, "default_price": 8.25},
    {"code": "ABUK", "name": "أبوقير للأسمدة", "shariah": True, "default_price": 59.20},
]

def fetch_yahoo_egx(symbol):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}.CA?interval=1d&range=5d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            res = data["chart"]["result"][0]
            meta = res["meta"]
            quotes = res["indicators"]["quote"][0]
            highs = [h for h in quotes.get("high", []) if h is not None]
            lows = [l for l in quotes.get("low", []) if l is not None]
            price = meta.get("regularMarketPrice")
            prev = meta.get("chartPreviousClose") or meta.get("previousClose") or price
            day_low = meta.get("regularMarketDayLow") or (min(lows[-2:]) if lows else price * 0.98)
            day_high = meta.get("regularMarketDayHigh") or (max(highs[-2:]) if highs else price * 1.02)
            vol_raw = meta.get("regularMarketVolume") or 0
            vol_str = f"{vol_raw / 1e6:.2f}M" if vol_raw else "—"

            # Dynamic Support, Resistance & Stop Loss calculation
            dec = 3 if price < 2 else 2
            support = round(min(lows[-3:]) if len(lows) >= 3 else price * 0.975, dec)
            res1 = round(max(highs[-3:]) * 1.015 if len(highs) >= 3 else price * 1.025, dec)
            res2 = round(res1 * 1.03, dec)
            stop = round(support * 0.975, dec)

            return {
                "price": round(price, dec),
                "prev": round(prev, dec),
                "low": round(day_low, dec),
                "high": round(day_high, dec),
                "vol": vol_str,
                "support": support,
                "res1": res1,
                "res2": res2,
                "stop": stop,
            }
    except Exception as e:
        print(f"Warning fetching {symbol}: {e}")
        return None

def generate_gemini_report(stocks_list, cairo_time_str):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "⚠️ لم يتم إضافة GEMINI_API_KEY في إعدادات GitHub Secrets بعد. الأسعار محدثة تلقائياً."

    summary_lines = "\n".join(
        [f"- {s['name']} ({s['code']}): السعر {s['price']} ج.م | الدعم {s['support']} | المقاومة {s['res1']} | الوقف {s['stop']}" for s in stocks_list]
    )
    prompt = f"""أنت محلل مالي ومضارب محترف في البورصة المصرية (EGX). التوقيت الآن: {cairo_time_str}.
إليك أحدث بيانات الأسعار والدعوم والمقاومات المسحوبة آلياً:
{summary_lines}

اكتب تقريراً يومياً مختصراً وقوياً للمضارب اليومي في البورصة المصرية يشمل:
1. ملخص حركة طلعت مصطفى (TMGH) ولوتس الزراعية (LUTS) وأهم الفرص الحالية.
2. قرار المضاربة الواضح (شراء عند الدعم / جني ربح عند المقاومة) مع الالتزام بوقف الخسارة.
اجعل الأسلوب مباشراً وواضحاً باللغة العربية."""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print(f"Gemini API error: {e}")
        return "تم تحديث الأسعار ومستويات الدعم والمقاومة سحابياً بنجاح."

def main():
    cairo_tz = timezone(timedelta(hours=2))
    now_cairo = datetime.now(cairo_tz)
    time_str = now_cairo.strftime("%Y-%m-%d %I:%M %p")

    existing_data = {}
    if os.path.exists("data.json"):
        try:
            with open("data.json", "r", encoding="utf-8") as f:
                existing_data = json.load(f)
        except Exception:
            pass

    old_stocks_map = {s["code"]: s for s in existing_data.get("stocks", [])}
    updated_stocks = []

    for cfg in STOCKS_CONFIG:
        code = cfg["code"]
        live = fetch_yahoo_egx(code)
        old = old_stocks_map.get(code, {})
        if live:
            updated_stocks.append({
                "code": code,
                "name": cfg["name"],
                "shariah": cfg["shariah"],
                "accum": old.get("accum", 86),
                "news": old.get("news", f"تحديث سحابي تلقائي بتاريخ {time_str}"),
                **live
            })
        elif old:
            updated_stocks.append(old)
        else:
            p = cfg["default_price"]
            updated_stocks.append({
                "code": code, "name": cfg["name"], "price": p, "prev": p,
                "low": p, "high": p, "vol": "—",
                "support": round(p * 0.97, 3), "res1": round(p * 1.03, 3),
                "res2": round(p * 1.06, 3), "stop": round(p * 0.94, 3),
                "accum": 85, "shariah": cfg["shariah"], "news": "بيانات افتراضية"
            })

    ai_report = generate_gemini_report(updated_stocks, time_str)

    output = {
        "updatedAt": time_str,
        "stocks": updated_stocks,
        "reportMeta": {
            "dateTitle": f"تحديث السحابة AI • {time_str}",
            "egx30Val": existing_data.get("reportMeta", {}).get("egx30Val", "50,311.78"),
            "egx30Chg": existing_data.get("reportMeta", {}).get("egx30Chg", -0.45),
            "egx33Val": existing_data.get("reportMeta", {}).get("egx33Val", "6,088.89"),
            "egx33Chg": existing_data.get("reportMeta", {}).get("egx33Chg", -0.10),
            "aiSummary": ai_report
        }
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Cloud update completed at {time_str}")

if __name__ == "__main__":
    main()
