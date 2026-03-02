import requests
import json
import os
from datetime import datetime
from urllib.parse import quote
import yfinance as yf

# --- 1. 配置区 ---
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")
PUSH_KEY = os.getenv("PUSH_KEY") 
HISTORY_FILE = "rates_db.json"

# 监控的货币列表 (增加了日元)
currency_info = {
    "CNY": "🇨🇳 人民币",
    "SGD": "🇸🇬 新加坡元",
    "MYR": "🇲🇾 马来西亚林吉特",
    "AUD": "🇦🇺 澳大利亚元",
    "JPY": "🇯🇵 日元"
}

# --- 2. 数据获取函数 ---

def get_rates():
    """获取法定货币汇率"""
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        res = requests.get(url, timeout=15).json()
        return res.get("rates", {})
    except Exception as e:
        print(f"获取汇率失败: {e}")
        return {}

def get_extra_data():
    """获取金融行情数据"""
    data = {"BTC": 0, "GOLD": 0, "SP500": 0, "OIL": 0}
    try:
        # ^GSPC: 标普500, CL=F: 原油, BTC-USD: 比特币, GC=F: 黄金
        tickers = yf.Tickers('^GSPC CL=F BTC-USD GC=F')
        data['SP500'] = tickers.tickers['^GSPC'].fast_info['last_price']
        data['OIL']   = tickers.tickers['CL=F'].fast_info['last_price']
        data['BTC']   = tickers.tickers['BTC-USD'].fast_info['last_price']
        data['GOLD']  = tickers.tickers['GC=F'].fast_info['last_price']
    except Exception as e:
        print(f"获取行情数据失败: {e}")
    return data

# --- 3. 发送函数 ---

def send_whatsapp(message):
    if not API_KEY or not PHONE: return
    encoded_text = quote(message)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    try:
        requests.get(url, timeout=20)
    except: pass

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
        requests.post(url, json=payload, timeout=20)
    except: pass

# --- 4. 主程序逻辑 ---

def main():
    print("正在更新全球金融数据...")
    rates = get_rates()
    extra = get_extra_data()
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 构造当前数据模型
    current_data = {
        "rates": {k: rates.get(k) for k in currency_info.keys()},
        "BTC": extra['BTC'],
        "GOLD": extra['GOLD'],
        "SP500": extra['SP500'],
        "OIL": extra['OIL'],
        "time": current_time
    }

    # 读取历史对比数据
    last_data = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                last_data = json.load(f)
        except: last_data = {}

    # 构建消息
    msg_lines = [
        "🌐 <b>水无溢 · 全球金融周报</b>",
        f"📅 {current_time}",
        "----------------------------",
        "<b>💱 汇率行情</b>"
    ]

    # 处理货币
    for code, name in currency_info.items():
        curr_v = current_data["rates"].get(code, 0)
        last_v = last_data.get("rates", {}).get(code, curr_v)
        diff = ((curr_v - last_v) / last_v * 100) if (last_v and last_v != 0) else 0
        symbol = "🔺+" if diff > 0 else "🔻"
        msg_lines.append(f"{name}: <b>{curr_v:.4f}</b> ({symbol}{abs(diff):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<b>📈 股市 & 指数</b>")

    # 标普500
    sp_curr = current_data["SP500"]
    sp_last = last_data.get("SP500", sp_curr)
    sp_diff = ((sp_curr - sp_last) / sp_last * 100) if (sp_last and sp_last != 0) else 0
    sp_symbol = "🟢+" if sp_diff > 0 else "🔴"
    msg_lines.append(f"🇺🇸 标普500: <b>{sp_curr:,.2f}</b> ({sp_symbol}{abs(sp_diff):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<b>🔥 大宗商品 & 加密币</b>")

    # 黄金 & 原油
    gold_curr = current_data["GOLD"]
    gold_last = last_data.get("GOLD", gold_curr)
    gold_diff = ((gold_curr - gold_last) / gold_last * 100) if (gold_last and gold_last != 0) else 0
    msg_lines.append(f"🏆 黄金期货: <b>${gold_curr:,.2f}</b> ({'✨+' if gold_diff > 0 else '👇'}{abs(gold_diff):.2f}%)")

    oil_curr = current_data["OIL"]
    oil_last = last_data.get("OIL", oil_curr)
    oil_diff = ((oil_curr - oil_last) / oil_last * 100) if (oil_last and oil_last != 0) else 0
    msg_lines.append(f"🛢️ 原油期货: <b>${oil_curr:,.2f}</b> ({'⛽+' if oil_diff > 0 else '📉'}{abs(oil_diff):.2f}%)")

    # 比特币
    btc_curr = current_data["BTC"]
    btc_last = last_data.get("BTC", btc_curr)
    btc_diff = ((btc_curr - btc_last) / btc_last * 100) if (btc_last and btc_last != 0) else 0
    msg_lines.append(f"₿ 比特币: <b>${btc_curr:,.0f}</b> ({'🚀+' if btc_diff > 0 else '📉'}{abs(btc_diff):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<i>数据来源: 雅虎财经 & ER-API</i>")
    
    full_msg = "\n".join(msg_lines)

    # 发送
    send_whatsapp(full_msg)
    send_pushplus("🌐 全球金融行情简报", full_msg)

    # 保存今日数据
    with open(HISTORY_FILE, "w") as f:
        json.dump(current_data, f)
    print("数据推送已完成。")

if __name__ == "__main__":
    main()
