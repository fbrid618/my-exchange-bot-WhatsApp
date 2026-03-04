import requests
import json
import os
import re
from datetime import datetime
from urllib.parse import quote
import yfinance as yf

# --- 1. 配置区 ---
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")
PUSH_KEY = os.getenv("PUSH_KEY") 
HISTORY_FILE = "rates_db.json"

# 监控的货币列表
currency_info = {
    "CNY": "CNY",
    "SGD": "SGD",
    "MYR": "MYR",
    "AUD": "AUD",
    "JPY": "JPY"
}

# --- 2. 数据获取函数 ---

def get_rates():
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        res = requests.get(url, timeout=15).json()
        return res.get("rates", {})
    except: return {}

def get_extra_data():
    data = {"BTC": 0, "GOLD": 0, "SP500": 0, "OIL": 0}
    try:
        tickers = yf.Tickers('^GSPC CL=F BTC-USD GC=F')
        data['SP500'] = tickers.tickers['^GSPC'].fast_info['last_price']
        data['OIL']   = tickers.tickers['CL=F'].fast_info['last_price']
        data['BTC']   = tickers.tickers['BTC-USD'].fast_info['last_price']
        data['GOLD']  = tickers.tickers['GC=F'].fast_info['last_price']
    except: pass
    return data

# --- 3. 推送函数 ---

def send_whatsapp(message):
    """WhatsApp 极简版专用推送"""
    if not API_KEY or not PHONE: return
    
    # 清理所有可能残留的标签，确保 WhatsApp 只收到纯文本
    wa_text = message.replace("<b>", "*").replace("</b>", "*")
    wa_text = re.sub('<[^<]+?>', '', wa_text)
    
    encoded_text = quote(wa_text)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        r = requests.get(url, headers=headers, timeout=20)
        print(f"WhatsApp Status: {r.status_code}")
    except Exception as e:
        print(f"WhatsApp Error: {e}")

def send_pushplus(title, message):
    if not PUSH_KEY: return
    url = "http://www.pushplus.plus/send"
    payload = {
        "token": PUSH_KEY, "title": title,
        "content": message.replace("\n", "<br>"), "template": "html"
    }
    try:
        requests.post(url, json=payload, timeout=20)
    except: pass

# --- 4. 主程序逻辑 ---

def main():
    rates = get_rates()
    extra = get_extra_data()
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    current_data = {
        "rates": {k: rates.get(k) for k in currency_info.keys()},
        "BTC": extra['BTC'], "GOLD": extra['GOLD'],
        "SP500": extra['SP500'], "OIL": extra['OIL'],
        "time": current_time
    }

    last_data = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                last_data = json.load(f)
        except: last_data = {}

    # --- 构造微信全量版 (保留中文和图标，展示效果好) ---
    full_lines = [
        "🌐 <b>水无溢 · 全球金融周报</b>",
        f"📅 {current_time}",
        "----------------------------",
        "<b>💱 汇率行情</b>"
    ]
    
    # 构造核心汇率数据
    core_wa_lines = []
    # 映射中文名称用于微信
    cn_names = {"CNY":"人民币", "SGD":"新加坡元", "MYR":"马来西亚林吉特", "AUD":"澳大利亚元", "JPY":"日元"}

    for code in currency_info.keys():
        curr_v = current_data["rates"].get(code, 0)
        last_v = last_data.get("rates", {}).get(code, curr_v)
        diff = ((curr_v - last_v) / last_v * 100) if (last_v and last_v != 0) else 0
        symbol = "🔺+" if diff > 0 else "🔻"
        
        # 微信行
        full_lines.append(f"{cn_names[code]}: <b>{curr_v:.4f}</b> ({symbol}{abs(diff):.2f}%)")
        # WhatsApp 行 (纯英文)
        wa_sym = "+" if diff > 0 else "-"
        core_wa_lines.append(f"{code}: {curr_v:.4f} ({wa_sym}{abs(diff):.2f}%)")

    # 微信专有内容
    full_lines.append("----------------------------")
    full_lines.append("<b>📈 股市/大宗/加密币</b>")
    others = [
        ("🇺🇸 标普500", current_data["SP500"], last_data.get("SP500", 0), "🟢+", "🔴"),
        ("🏆 黄金期货", current_data["GOLD"], last_data.get("GOLD", 0), "✨+", "👇"),
        ("🛢️ 原油期货", current_data["OIL"], last_data.get("OIL", 0), "⛽+", "📉"),
        ("₿ 比特币", current_data["BTC"], last_data.get("BTC", 0), "🚀+", "📉")
    ]
    for label, curr, last, up, down in others:
        if not last or last == 0: last = curr
        d = ((curr - last) / last * 100)
        s = up if d > 0 else down
        v_str = f"{curr:,.0f}" if "比特币" in label else f"{curr:,.2f}"
        full_lines.append(f"{label}: <b>${v_str}</b> ({s}{abs(d):.2f}%)")
    full_lines.append("----------------------------")
    full_lines.append("<i>Source: Yahoo & ER-API</i>")
    full_msg = "\n".join(full_lines)

    # --- 5. 构造 WhatsApp 英文极简版 ---
    wa_lines = [
        "*Daily Finance Brief*",
        f"Date: {current_time}",
        "----------------------------"
    ]
    wa_lines.extend(core_wa_lines)
    wa_lines.append(f"BTC: ${current_data['BTC']:,.0f}")
    wa_lines.append("----------------------------")
    wa_lines.append("Check WeChat for more details.")
    
    wa_msg = "\n".join(wa_lines)

    # 执行分流推送
    print("Pushing to WhatsApp (Simple English)...")
    send_whatsapp(wa_msg)
    print("Pushing to WeChat (Full Content)...")
    send_pushplus("🌐 全球金融行情简报", full_msg)

    # 保存数据
    with open(HISTORY_FILE, "w") as f:
        json.dump(current_data, f)

if __name__ == "__main__":
    main()
