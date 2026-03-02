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
        # ^GSPC: 标普500, CL=F: 原油, BTC-USD: 比特币, GC=F: 黄金
        tickers = yf.Tickers('^GSPC CL=F BTC-USD GC=F')
        data['SP500'] = tickers.tickers['^GSPC'].fast_info['last_price']
        data['OIL']   = tickers.tickers['CL=F'].fast_info['last_price']
        data['BTC']   = tickers.tickers['BTC-USD'].fast_info['last_price']
        data['GOLD']  = tickers.tickers['GC=F'].fast_info['last_price']
    except Exception as e:
        print(f"获取行情失败: {e}")
    return data

# --- 3. 发送函数 (修复版) ---

def send_whatsapp(message):
    """针对 WhatsApp 的特殊处理：转换标签，模拟浏览器"""
    if not API_KEY or not PHONE: return
    
    # 1. 转换标签：将微信的 <b> 换成 WhatsApp 的 *，将 <i> 换成 _
    wa_text = message.replace("<b>", "*").replace("</b>", "*")
    wa_text = wa_text.replace("<i>", "_").replace("</i>", "_")
    # 2. 移除其他 HTML 残留
    wa_text = re.sub('<[^<]+?>', '', wa_text)
    
    encoded_text = quote(wa_text)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    
    try:
        # 增加 Headers 伪装成浏览器，降低被 CallMeBot 拦截的概率
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        r = requests.get(url, headers=headers, timeout=25)
        print(f"WhatsApp 尝试发送，状态码: {r.status_code}")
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
        print(f"PushPlus 发送结果: {r.text}")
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

    # 构建基础消息内容 (带 HTML 标签)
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

    # 黄金、原油、比特币
    items = [
        ("🏆 黄金", current_data["GOLD"], last_data.get("GOLD", 0), "✨+", "👇"),
        ("🛢️ 原油", current_data["OIL"], last_data.get("OIL", 0), "⛽+", "📉"),
        ("₿ 比特币", current_data["BTC"], last_data.get("BTC", 0), "🚀+", "📉")
    ]
    
    for label, curr, last, up, down in items:
        if last == 0: last = curr
        d = ((curr - last) / last * 100) if last != 0 else 0
        s = up if d > 0 else down
        # 比特币不带小数，其他带两位
        fmt = ":,.0f" if "比特币" in label else ":,.2f"
        msg_lines.append(f"{label}: <b>${curr:{fmt}}</b> ({s}{abs(d):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<i>数据源: Yahoo & ER-API</i>")
    
    full_msg = "\n".join(msg_lines)

    # 5. 执行推送
    send_whatsapp(full_msg)
    send_pushplus("🌐 全球金融行情简报", full_msg)

    # 6. 存档
    with open(HISTORY_FILE, "w") as f:
        json.dump(current_data, f)

if __name__ == "__main__":
    main()
