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
    "CNY": "🇨🇳 人民币",
    "SGD": "🇸🇬 新加坡元",
    "MYR": "🇲🇾 马来西亚林吉特",
    "AUD": "🇦🇺 澳大利亚元",
    "JPY": "🇯🇵 日元"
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
    except Exception as e:
        print(f"获取行情失败: {e}")
    return data

# --- 3. 推送函数 ---

def send_whatsapp(message):
    """WhatsApp 专用：只发送精简版，确保穿透率"""
    if not API_KEY or not PHONE: return
    
    # 转换标签并清理
    wa_text = message.replace("<b>", "*").replace("</b>", "*")
    wa_text = wa_text.replace("<i>", "_").replace("</i>", "_")
    wa_text = re.sub('<[^<]+?>', '', wa_text)
    
    encoded_text = quote(wa_text)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        r = requests.get(url, headers=headers, timeout=25)
        print(f"WhatsApp 发送尝试，状态码: {r.status_code}")
    except Exception as e:
        print(f"WhatsApp 发送异常: {e}")

def send_pushplus(title, message):
    if not PUSH_KEY: return
    url = "http://www.pushplus.plus/send"
    payload = {
        "token": PUSH_KEY,
        "title": title,
        "content": message.replace("\n", "<br>"),
        "template": "html"
    }
    try:
        r = requests.post(url, json=payload, timeout=25)
        print(f"PushPlus 返回结果: {r.text}")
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

    # 构建全量版 (用于微信)
    msg_lines = [
        "🌐 <b>水无溢 · 全球金融周报</b>",
        f"📅 {current_time}",
        "----------------------------",
        "<b>💱 汇率行情</b>"
    ]

    for code, name in currency_info.items():
        curr_v = current_data["rates"].get(code, 0)
        last_v = last_data.get("rates", {}).get(code, curr_v)
        diff = ((curr_v - last_v) / last_v * 100) if (last_v and last_v != 0) else 0
        symbol = "🔺+" if diff > 0 else "🔻"
        msg_lines.append(f"{name}: <b>{curr_v:.4f}</b> ({symbol}{abs(diff):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<b>📈 股市 & 指数</b>")
    
    sp_curr = current_data["SP500"]
    sp_last = last_data.get("SP500", sp_curr)
    sp_diff = ((sp_curr - sp_last) / sp_last * 100) if (sp_last and sp_last != 0) else 0
    msg_lines.append(f"🇺🇸 标普500: <b>{sp_curr:,.2f}</b> ({'🟢+' if sp_diff > 0 else '🔴'}{abs(sp_diff):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<b>🔥 大宗商品 & 加密币</b>")

    items = [
        ("🏆 黄金", current_data["GOLD"], last_data.get("GOLD", 0), "✨+", "👇"),
        ("🛢️ 原油", current_data["OIL"], last_data.get("OIL", 0), "⛽+", "📉"),
        ("₿ 比特币", current_data["BTC"], last_data.get("BTC", 0), "🚀+", "📉")
    ]
    
    for label, curr, last, up, down in items:
        if not last or last == 0: last = curr
        d = ((curr - last) / last * 100)
        s = up if d > 0 else down
        val_str = f"{curr:,.0f}" if "比特币" in label else f"{curr:,.2f}"
        msg_lines.append(f"{label}: <b>${val_str}</b> ({s}{abs(d):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<i>数据来源: Yahoo & ER-API</i>")
    
    full_msg = "\n".join(msg_lines)

    # --- 5. 智能分流发送 ---
    
    # 构建精简版 (只发汇率和比特币，确保长度不超标)
    wa_summary = "\n".join(msg_lines[:10]) # 标题 + 时间 + 5种汇率
    wa_summary += f"\n₿ 比特币: ${current_data['BTC']:,.0f}\n\n(详细行情请查看微信)"

    print("正在推送至双端...")
    send_whatsapp(wa_summary) # WhatsApp 发简版
    send_pushplus("🌐 全球金融行情简报", full_msg) # 微信发全版

    # 6. 保存数据
    with open(HISTORY_FILE, "w") as f:
        json.dump(current_data, f)
    print("全部执行完毕。")

if __name__ == "__main__":
    main()
