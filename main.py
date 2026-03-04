import requests
import json
import os
import re
from datetime import datetime
from urllib.parse import quote
import yfinance as yf

# --- 1. 配置区 ---
# 对应 GitHub Secrets 中的名称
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
    """获取法定货币汇率"""
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        res = requests.get(url, timeout=15).json()
        return res.get("rates", {})
    except Exception as e:
        print(f"获取汇率失败: {e}")
        return {}

def get_extra_data():
    """使用 yfinance 获取行情数据"""
    data = {"BTC": 0, "GOLD": 0, "SP500": 0, "OIL": 0}
    try:
        # ^GSPC: 标普500, CL=F: WTI原油, BTC-USD: 比特币, GC=F: 黄金期货
        tickers = yf.Tickers('^GSPC CL=F BTC-USD GC=F')
        data['SP500'] = tickers.tickers['^GSPC'].fast_info['last_price']
        data['OIL']   = tickers.tickers['CL=F'].fast_info['last_price']
        data['BTC']   = tickers.tickers['BTC-USD'].fast_info['last_price']
        data['GOLD']  = tickers.tickers['GC=F'].fast_info['last_price']
    except Exception as e:
        print(f"获取雅虎财经数据失败: {e}")
    return data

# --- 3. 发送函数 ---

def send_whatsapp(message):
    """WhatsApp 专用发送：转换 HTML 标签并进行 URL 编码"""
    if not API_KEY or not PHONE:
        print("WhatsApp 配置缺失")
        return
    
    # 转换 HTML 标签为 WhatsApp 符号
    wa_text = message.replace("<b>", "*").replace("</b>", "*")
    wa_text = wa_text.replace("<i>", "_").replace("</i>", "_")
    wa_text = re.sub('<[^<]+?>', '', wa_text)
    
    encoded_text = quote(wa_text)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        r = requests.get(url, headers=headers, timeout=25)
        print(f"WhatsApp 发送状态: {r.status_code}")
    except Exception as e:
        print(f"WhatsApp 发送异常: {e}")

def send_pushplus(title, message):
    """微信 PushPlus 发送"""
    if not PUSH_KEY:
        print("PushPlus Key 缺失")
        return
        
    url = "http://www.pushplus.plus/send"
    html_content = message.replace("\n", "<br>")
    
    payload = {
        "token": PUSH_KEY,
        "title": title,
        "content": html_content,
        "template": "html"
    }
    
    try:
        r = requests.post(url, json=payload, timeout=25)
        print(f"PushPlus 返回结果: {r.text}")
    except Exception as e:
        print(f"PushPlus 发送异常: {e}")

# --- 4. 主程序逻辑 ---

def main():
    print("开始执行自动化任务...")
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
        except:
            last_data = {}

    # 构建消息正文
    msg_lines = [
        "🌐 <b>水无溢 · 全球金融周报</b>",
        f"📅 {current_time}",
        "----------------------------",
        "<b>💱 汇率行情</b>"
    ]

    # 1. 货币汇率逻辑
    for code, name in currency_info.items():
        curr_v = current_data["rates"].get(code, 0)
        last_v = last_data.get("rates", {}).get(code, curr_v)
        diff = ((curr_v - last_v) / last_v * 100) if (last_v and last_v != 0) else 0
        symbol = "🔺+" if diff > 0 else "🔻"
        msg_lines.append(f"{name}: <b>{curr_v:.4f}</b> ({symbol}{abs(diff):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<b>📈 股市 & 指数</b>")
    
    # 2. 标普500逻辑
    sp_curr = current_data["SP500"]
    sp_last = last_data.get("SP500", sp_curr)
    sp_diff = ((sp_curr - sp_last) / sp_last * 100) if (sp_last and sp_last != 0) else 0
    msg_lines.append(f"🇺🇸 标普500: <b>{sp_curr:,.2f}</b> ({'🟢+' if sp_diff > 0 else '🔴'}{abs(sp_diff):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<b>🔥 大宗商品 & 加密币</b>")

    # 3. 黄金、原油、比特币逻辑 (修复后的稳定版)
    items = [
        ("🏆 黄金", current_data["GOLD"], last_data.get("GOLD", 0), "✨+", "👇"),
        ("🛢️ 原油", current_data["OIL"], last_data.get("OIL", 0), "⛽+", "📉"),
        ("₿ 比特币", current_data["BTC"], last_data.get("BTC", 0), "🚀+", "📉")
    ]
    
    for label, curr, last, up, down in items:
        if not last or last == 0: last = curr
        d = ((curr - last) / last * 100)
        s = up if d > 0 else down
        
        # 针对不同币种格式化
        if "比特币" in label:
            val_str = f"{curr:,.0f}"
        else:
            val_str = f"{curr:,.2f}"
            
        msg_lines.append(f"{label}: <b>${val_str}</b> ({s}{abs(d):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<i>数据来源: Yahoo & ER-API</i>")
    
    full_msg = "\n".join(msg_lines)

    # 5. 执行推送
    print("正在推送至 WhatsApp 和 微信...")
    send_whatsapp(full_msg)
    send_pushplus("🌐 全球金融行情简报", full_msg)

    # 6. 保存数据
    with open(HISTORY_FILE, "w") as f:
        json.dump(current_data, f)
    print("任务全部完成！")

if __name__ == "__main__":
    main()
