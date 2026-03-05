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

# --- 2. 数据获取函数 (包含昨日收盘价计算) ---

def get_financial_data():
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
            change_pct = ((current - prev_close) / prev_close * 100) if prev_close else 0
            abs_change = (current - prev_close)
            results[key] = {"val": current, "pct": change_pct, "abs": abs_change}
    except: pass
    return results

def get_rates():
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        return requests.get(url, timeout=15).json().get("rates", {})
    except: return {}

# --- 3. 推送函数 ---

def send_whatsapp(message):
    if not API_KEY or not PHONE: return
    # 转换为 WhatsApp 粗体格式并清理 HTML
    wa_text = message.replace("<b>", "*").replace("</b>", "*")
    wa_text = re.sub('<[^<]+?>', '', wa_text)
    
    # 使用 quote 对全文本进行安全编码
    encoded_text = quote(wa_text)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    
    try:
        requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=25)
    except: pass

def send_pushplus(title, message):
    if not PUSH_KEY: return
    payload = {"token": PUSH_KEY, "title": title, "content": message.replace("\n", "<br>"), "template": "html"}
    try: requests.post("http://www.pushplus.plus/send", json=payload, timeout=25)
    except: pass

# --- 4. 主程序 ---

def main():
    beijing_tz = timezone(timedelta(hours=8))
    current_time = datetime.now(beijing_tz).strftime("%Y-%m-%d %H:%M:%S")

    rates = get_rates()
    fin_data = get_financial_data()

    # 读取历史汇率计算涨跌
    last_rates = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f: last_rates = json.load(f).get("rates", {})
        except: pass

    # --- A. 构造 WhatsApp 简版 (BTC 彻底隔离优化) ---
    wa_lines = [
        "Daily Finance Brief",
        f"Date: {current_time}",
        "----------------------------"
    ]
    for code in currency_info.keys():
        cv = rates.get(code, 0)
        lv = last_rates.get(code, cv)
        df = ((cv - lv) / lv * 100) if lv else 0
        wa_lines.append(f"{code}: {cv:.4f} ({'+' if df >= 0 else ''}{df:.2f}%)")
    
    wa_lines.append("----------------------------")
    
    # 【核心修复点】：
    # 1. 使用英文单词 Crypto 开头，彻底隔断上一行的特殊字符干扰
    # 2. 价格前不放 $ 符号，减少非必要字符
    # 3. 确保数字 72xxx 前面有足够稳健的文本支撑
    btc = fin_data.get('BTC', {'val': 0, 'pct': 0})
    wa_lines.append(f"Crypto BTC: {btc['val']:.0f} ({'+' if btc['pct'] >= 0 else ''}{btc['pct']:.2f}%)")
    
    wa_lines.append("----------------------------")
    wa_lines.append("Details in WeChat.")
    
    # --- B. 构造 微信 全量版 ---
    full_lines = ["🌐 <b>水无溢 · 全球金融快报</b>", f"📅 {current_time}", "----------------------------", "<b>💱 汇率 & 指数</b>"]
    
    dxy = fin_data.get('DXY', {'val':0, 'pct':0})
    full_lines.append(f"💵 美元指数: <b>{dxy['val']:.2f}</b> ({'🔺' if dxy['pct'] >= 0 else '🔻'}{abs(dxy['pct']):.2f}%)")

    tnx = fin_data.get('TNX', {'val':0, 'abs':0})
    full_lines.append(f"🇺🇸 10Y美债: <b>{tnx['val']:.3f}%</b> ({'📈' if tnx['abs'] >= 0 else '📉'}{abs(tnx['abs']):.3f})")

    full_lines.append("----------------------------")
    cn_names = {"CNY":"人民币", "SGD":"新加坡元", "MYR":"马来西亚林吉特", "AUD":"澳大利亚元", "JPY":"日元"}
    for code in currency_info.keys():
        cv = rates.get(code, 0)
        pv = last_rates.get(code, cv)
        df = ((cv - pv) / pv * 100) if pv else 0
        full_lines.append(f"{cn_names[code]}: <b>{cv:.4f}</b> ({'🔺' if df >= 0 else '🔻'}{abs(df):.2f}%)")

    full_lines.append("----------------------------\n<b>📈 股市/大宗/加密币</b>")
    items = [
        ("🇺🇸 标普500", fin_data.get('SP500', {'val':0,'pct':0}), "🟢", "🔴"),
        ("🏆 黄金期货", fin_data.get('GOLD', {'val':0,'pct':0}), "✨", "👇"),
        ("🛢️ 布伦特原油", fin_data.get('BRENT', {'val':0,'pct':0}), "⛽", "📉"),
        ("₿ 比特币", fin_data.get('BTC', {'val':0,'pct':0}), "🚀", "📉")
    ]
    for label, d, up, down in items:
        v_str = f"{d['val']:,.0f}" if "比特币" in label else f"{d['val']:,.2f}"
        full_lines.append(f"{label}: <b>${v_str}</b> ({up if d['pct'] >= 0 else down}{abs(d['pct']):.2f}%)")

    full_lines.append("----------------------------\n<i>Source: Yahoo (Daily Chg)</i>")

    # 执行分流推送
    send_whatsapp("\n".join(wa_lines))
    send_pushplus(f"🌐 金融简报 ({current_time})", "\n".join(full_lines))

    # 存档汇率
    with open(HISTORY_FILE, "w") as f: json.dump({"rates": rates}, f)

if __name__ == "__main__":
    main()
