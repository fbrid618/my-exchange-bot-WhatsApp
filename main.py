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

def get_rates():
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        res = requests.get(url, timeout=15).json()
        return res.get("rates", {})
    except: return {}

def get_extra_data():
    """获取金融行情数据"""
    data = {"BTC": 0, "GOLD": 0, "SP500": 0, "BRENT": 0, "TNX": 0, "DXY": 0}
    try:
        # ^GSPC:标普500, BZ=F:布伦特原油, BTC-USD:比特币, GC=F:黄金, ^TNX:10年美债, DX-Y.NYB:美元指数
        tickers = yf.Tickers('^GSPC BZ=F BTC-USD GC=F ^TNX DX-Y.NYB')
        data['SP500'] = tickers.tickers['^GSPC'].fast_info['last_price']
        data['BRENT'] = tickers.tickers['BZ=F'].fast_info['last_price']
        data['BTC']   = tickers.tickers['BTC-USD'].fast_info['last_price']
        data['GOLD']  = tickers.tickers['GC=F'].fast_info['last_price']
        data['TNX']   = tickers.tickers['^TNX'].fast_info['last_price']
        data['DXY']   = tickers.tickers['DX-Y.NYB'].fast_info['last_price']
    except Exception as e:
        print(f"Yahoo Finance Error: {e}")
    return data

# --- 3. 推送函数 ---

def send_whatsapp(message):
    if not API_KEY or not PHONE: return
    # 将 HTML 加粗转为 WhatsApp 加粗
    wa_text = message.replace("<b>", "*").replace("</b>", "*")
    wa_text = re.sub('<[^<]+?>', '', wa_text)
    
    # 彻底进行 URL 编码转换
    encoded_text = quote(wa_text)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        r = requests.get(url, headers=headers, timeout=25)
        print(f"WhatsApp Status: {r.status_code}")
    except: pass

def send_pushplus(title, message):
    if not PUSH_KEY: return
    url = "http://www.pushplus.plus/send"
    payload = {
        "token": PUSH_KEY, "title": title,
        "content": message.replace("\n", "<br>"), "template": "html"
    }
    try:
        requests.post(url, json=payload, timeout=25)
    except: pass

# --- 4. 主程序逻辑 ---

def main():
    # --- 锁定北京时间 UTC+8 ---
    beijing_tz = timezone(timedelta(hours=8))
    now_bj = datetime.now(beijing_tz)
    current_time = now_bj.strftime("%Y-%m-%d %H:%M:%S")

    rates = get_rates()
    extra = get_extra_data()

    current_data = {
        "rates": {k: rates.get(k) for k in currency_info.keys()},
        "BTC": extra['BTC'], "GOLD": extra['GOLD'],
        "SP500": extra['SP500'], "BRENT": extra['BRENT'],
        "TNX": extra['TNX'], "DXY": extra['DXY'],
        "time": current_time
    }

    last_data = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                last_data = json.load(f)
        except: last_data = {}

    # --- A. 构造 WhatsApp 专用精简英文版 (防吞首位数字优化版) ---
    wa_lines = [
        "Daily Finance Brief",
        f"Date: {current_time}",
        "----------------------------"
    ]
    for code in currency_info.keys():
        curr_v = current_data["rates"].get(code, 0)
        last_v = last_data.get("rates", {}).get(code, curr_v)
        diff = ((curr_v - last_v) / last_v * 100) if (last_v and last_v != 0) else 0
        # 在 %) 后面显式加空格，切断与下一行的编码关联
        wa_lines.append(f"{code}: {curr_v:.4f} ({'+' if diff > 0 else '-'}{abs(diff):.2f}%) ")
    
    # 特别保护 BTC：去掉逗号，并在前面加符号打破 URL 编码误判
    btc_val_plain = f"{current_data['BTC']:.0f}"
    wa_lines.append(f" > BTC: ${btc_val_plain}") 
    
    wa_lines.append("----------------------------")
    wa_lines.append("Details in WeChat.")
    wa_msg = "\n".join(wa_lines)

    # --- B. 构造 微信 专用全量版 ---
    full_lines = [
        "🌐 <b>水无溢 · 全球金融快报</b>",
        f"📅 {current_time}",
        "----------------------------",
        "<b>💱 汇率 & 指数</b>"
    ]
    
    # 美元指数和美债
    dxy_curr = current_data["DXY"]
    dxy_last = last_data.get("DXY", dxy_curr)
    dxy_diff = ((dxy_curr - dxy_last) / dxy_last * 100) if dxy_last else 0
    full_lines.append(f"💵 美元指数: <b>{dxy_curr:.2f}</b> ({'🔺' if dxy_diff > 0 else '🔻'}{abs(dxy_diff):.2f}%)")

    tnx_curr = current_data["TNX"]
    tnx_last = last_data.get("TNX", tnx_curr)
    tnx_diff = (tnx_curr - tnx_last)
    full_lines.append(f"🇺🇸 10Y美债: <b>{tnx_curr:.3f}%</b> ({'📈' if tnx_diff > 0 else '📉'}{tnx_diff:.3f})")

    full_lines.append("----------------------------")
    
    # 核心汇率 (中文)
    cn_names = {"CNY":"人民币", "SGD":"新加坡元", "MYR":"马来西亚林吉特", "AUD":"澳大利亚元", "JPY":"日元"}
    for code in currency_info.keys():
        curr_v = current_data["rates"].get(code, 0)
        last_v = last_data.get("rates", {}).get(code, curr_v)
        diff = ((curr_v - last_v) / last_v * 100) if (last_v and last_v != 0) else 0
        full_lines.append(f"{cn_names[code]}: <b>{curr_v:.4f}</b> ({'🔺' if diff > 0 else '🔻'}{abs(diff):.2f}%)")

    full_lines.append("----------------------------")
    full_lines.append("<b>📈 股市/大宗/加密币</b>")
    
    others = [
        ("🇺🇸 标普500", current_data["SP500"], last_data.get("SP500", 0), "🟢", "🔴"),
        ("🏆 黄金期货", current_data["GOLD"], last_data.get("GOLD", 0), "✨", "👇"),
        ("🛢️ 布伦特原油", current_data["BRENT"], last_data.get("BRENT", 0), "⛽", "📉"),
        ("₿ 比特币", current_data["BTC"], last_data.get("BTC", 0), "🚀", "📉")
    ]
    for label, curr, last, up, down in others:
        if not last or last == 0: last = curr
        d = ((curr - last) / last * 100)
        s = up if d > 0 else down
        # 微信端保留千分位逗号
        v_str = f"{curr:,.0f}" if "比特币" in label else f"{curr:,.2f}"
        full_lines.append(f"{label}: <b>${v_str}</b> ({s}{abs(d):.2f}%)")

    full_lines.append("----------------------------")
    full_lines.append("<i>Source: Yahoo & ER-API</i>")
    full_msg = "\n".join(full_lines)

    # 执行分流推送
    send_whatsapp(wa_msg)
    send_pushplus(f"🌐 金融简报 ({current_time})", full_msg)

    # 存档
    with open(HISTORY_FILE, "w") as f:
        json.dump(current_data, f)

if __name__ == "__main__":
    main()
