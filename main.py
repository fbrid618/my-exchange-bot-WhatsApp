import requests
import json
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
import yfinance as yf

# --- 1. 配置区 ---
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")
PUSH_KEY = os.getenv("PUSH_KEY") 
HISTORY_FILE = "rates_db.json"

# 监控的货币列表
currency_info = {"CNY":"CNY", "SGD":"SGD", "MYR":"MYR", "AUD":"AUD", "JPY":"JPY"}

# --- 2. 数据获取函数 ---

def get_financial_data():
    """获取标的当前价及昨日收盘价计算涨跌幅"""
    targets = {
        'SP500': '^GSPC', 'BRENT': 'BZ=F', 
        'BTC': 'BTC-USD', 'GOLD': 'GC=F', 
        'TNX': '^TNX', 'DXY': 'DX-Y.NYB'
    }
    results = {}
    try:
        tickers = yf.Tickers(' '.join(targets.values()))
        for key, symbol in targets.items():
            t = tickers.tickers[symbol]
            current = t.fast_info['last_price']
            prev_close = t.fast_info['previous_close']
            # 计算涨跌幅
            change_pct = ((current - prev_close) / prev_close * 100) if prev_close else 0
            results[key] = {"val": current, "pct": change_pct}
    except: pass
    return results

def get_rates():
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        return requests.get(url, timeout=15).json().get("rates", {})
    except: return {}

# --- 3. 推送函数 ---

def send_whatsapp(message):
    if not API_KEY or not PHONE:
        print("WhatsApp Error: 环境变量未读取到")
        return
    wa_text = message.replace("<b>", "*").replace("</b>", "*")
    wa_text = re.sub('<[^<]+?>', '', wa_text)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={quote(wa_text)}"
    try:
        r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=25)
        # 打印状态码和服务器返回的前 150 个字符
        print(f"WhatsApp Status: {r.status_code}")
        print(f"WhatsApp Response: {r.text[:150]}")
    except Exception as e:
        print(f"WhatsApp Exception: {e}")

def send_pushplus(title, message):
    if not PUSH_KEY: return
    payload = {"token": PUSH_KEY, "title": title, "content": message.replace("\n", "<br>"), "template": "html"}
    try: requests.post("http://www.pushplus.plus/send", json=payload, timeout=25)
    except: pass

def send_telegram(message):
    tg_token = os.getenv("TG_TOKEN")
    tg_chat_id = os.getenv("TG_CHAT_ID")
    if not tg_token or not tg_chat_id:
        print("Telegram Error: 环境变量 TG_TOKEN 或 TG_CHAT_ID 未配置")
        return

    # 如果传入的是列表，自动用换行符拼接为字符串，防止出现 ["\uXXXX"] 格式
    if isinstance(message, list):
        message = "\n".join(str(line) for line in message)

    url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
    payload = {
        "chat_id": tg_chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    try:
        r = requests.post(url, json=payload, timeout=20)
        print(f"Telegram Status: {r.status_code}")
        if r.status_code != 200:
            print(f"Telegram Response: {r.text}")
    except Exception as e:
        print(f"Telegram Exception: {e}")

# --- 4. 主程序 ---

def main():
    beijing_tz = timezone(timedelta(hours=8))
    current_time = datetime.now(beijing_tz).strftime("%Y-%m-%d %H:%M:%S")

    rates = get_rates()
    fin = get_financial_data()

    last_rates = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f: last_rates = json.load(f).get("rates", {})
        except: pass

    # --- A. 构造 WhatsApp 升级版 (带英文前缀防火墙) ---
    wa_lines = [
        "Daily Finance Report",
        f"Time: {current_time}",
        "----------------------------"
    ]
    # 汇率部分
    for code in currency_info.keys():
        cv = rates.get(code, 0)
        lv = last_rates.get(code, cv)
        df = ((cv - lv) / lv * 100) if lv else 0
        wa_lines.append(f"{code}: {cv:.4f} ({'+' if df >= 0 else ''}{df:.2f}%)")
    
    wa_lines.append("----------------------------")
    
    # 市场行情部分 (使用单词前缀保护数字)
    # BTC
    wa_lines.append(f"Crypto BTC: {fin['BTC']['val']:.0f} ({'+' if fin['BTC']['pct'] >= 0 else ''}{fin['BTC']['pct']:.2f}%)")
    # 黄金
    wa_lines.append(f"Gold Spot: {fin['GOLD']['val']:.2f} ({'+' if fin['GOLD']['pct'] >= 0 else ''}{fin['GOLD']['pct']:.2f}%)")
    # 原油
    wa_lines.append(f"Oil Brent: {fin['BRENT']['val']:.2f} ({'+' if fin['BRENT']['pct'] >= 0 else ''}{fin['BRENT']['pct']:.2f}%)")
    # 美元指数
    wa_lines.append(f"Index DXY: {fin['DXY']['val']:.2f} ({'+' if fin['DXY']['pct'] >= 0 else ''}{fin['DXY']['pct']:.2f}%)")
    # 标普500
    wa_lines.append(f"Stock SP500: {fin['SP500']['val']:.0f} ({'+' if fin['SP500']['pct'] >= 0 else ''}{fin['SP500']['pct']:.2f}%)")

    wa_lines.append("----------------------------")
    wa_lines.append("Details in WeChat.")
    
    # --- B. 构造 微信 全量版 (保持不变) ---
    full_lines = ["🌐 <b>水无溢 · 全球金融快报</b>", f"📅 {current_time}", "----------------------------", "<b>💱 汇率 & 指数</b>"]
    full_lines.append(f"💵 美元指数: <b>{fin['DXY']['val']:.2f}</b> ({'🔺' if fin['DXY']['pct'] >= 0 else '🔻'}{abs(fin['DXY']['pct']):.2f}%)")
    
    # 10年美债 (计算绝对基点变动)
    tickers = yf.Tickers('^TNX')
    tnx_curr = tickers.tickers['^TNX'].fast_info['last_price']
    tnx_prev = tickers.tickers['^TNX'].fast_info['previous_close']
    tnx_diff = tnx_curr - tnx_prev
    full_lines.append(f"🇺🇸 10Y美债: <b>{tnx_curr:.3f}%</b> ({'📈' if tnx_diff >= 0 else '📉'}{abs(tnx_diff):.3f})")

    full_lines.append("----------------------------")
    cn_names = {"CNY":"人民币", "SGD":"新加坡元", "MYR":"马来西亚林吉特", "AUD":"澳大利亚元", "JPY":"日元"}
    for code in currency_info.keys():
        cv, pv = rates.get(code, 0), last_rates.get(code, rates.get(code, 0))
        df = ((cv - pv) / pv * 100) if pv else 0
        full_lines.append(f"{cn_names[code]}: <b>{cv:.4f}</b> ({'🔺' if df >= 0 else '🔻'}{abs(df):.2f}%)")

    full_lines.append("----------------------------\n<b>📈 股市/大宗/加密币</b>")
    items = [
        ("🇺🇸 标普500", fin['SP500'], "🟢", "🔴"),
        ("🏆 黄金期货", fin['GOLD'], "✨", "👇"),
        ("🛢️ 布伦特原油", fin['BRENT'], "⛽", "📉"),
        ("₿ 比特币", fin['BTC'], "🚀", "📉")
    ]
    for label, d, up, down in items:
        v_str = f"{d['val']:,.0f}" if "比特币" in label else f"{d['val']:,.2f}"
        full_lines.append(f"{label}: <b>${v_str}</b> ({up if d['pct'] >= 0 else down}{abs(d['pct']):.2f}%)")

    full_lines.append("----------------------------\n<i>Source: Yahoo (Daily Chg)</i>")

    # 推送
    send_whatsapp("\n".join(wa_lines))
    send_pushplus(f"🌐 金融简报 ({current_time})", "\n".join(full_lines))
    send_telegram(full_lines)

    # 存档
    with open(HISTORY_FILE, "w") as f: json.dump({"rates": rates}, f)

if __name__ == "__main__":
    main()
