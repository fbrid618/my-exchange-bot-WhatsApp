import requests
import json
import os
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
    "AUD": "🇦🇺 澳大利亚元"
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
    """使用 yfinance 获取比特币和黄金数据"""
    data = {"BTC": 0, "GOLD": 0}
    try:
        # BTC-USD: 比特币, GC=F: COMEX 黄金期货
        tickers = yf.Tickers('BTC-USD GC=F')
        data['BTC'] = tickers.tickers['BTC-USD'].fast_info['last_price']
        data['GOLD'] = tickers.tickers['GC=F'].fast_info['last_price']
    except Exception as e:
        print(f"获取雅虎财经数据失败: {e}")
    return data

# --- 3. 发送函数 (修复版) ---

def send_whatsapp(message):
    """使用 GET 请求发送 WhatsApp，确保编码正确"""
    if not API_KEY or not PHONE:
        print("WhatsApp 配置缺失，跳过发送")
        return
    
    # 关键：对长文本和特殊符号进行 URL 编码
    encoded_text = quote(message)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    
    try:
        r = requests.get(url, timeout=20)
        print(f"WhatsApp 发送结果: {r.status_code}")
    except Exception as e:
        print(f"WhatsApp 发送异常: {e}")

def send_pushplus(title, message):
    """发送微信 PushPlus (HTML 格式)"""
    if not PUSH_KEY:
        print("PushPlus Key 缺失，跳过发送")
        return
        
    url = "http://www.pushplus.plus/send"
    # 将换行符转换为 HTML 换行
    html_content = message.replace("\n", "<br>")
    
    payload = {
        "token": PUSH_KEY,
        "title": title,
        "content": html_content,
        "template": "html"
    }
    
    try:
        r = requests.post(url, json=payload, timeout=20)
        print(f"PushPlus 发送结果: {r.text}")
    except Exception as e:
        print(f"PushPlus 发送异常: {e}")

# --- 4. 主程序逻辑 ---

def main():
    print("开始获取数据...")
    rates = get_rates()
    extra = get_extra_data()
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 构造当前数据模型
    current_data = {
        "rates": {k: rates.get(k) for k in currency_info.keys()},
        "BTC": extra['BTC'],
        "GOLD": extra['GOLD'],
        "time": current_time
    }

    # 读取历史数据用于计算涨跌
    last_data = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                last_data = json.load(f)
        except:
            last_data = {}

    # 构建消息行
    msg_lines = [
        "🌍 每日汇率与行情快报",
        f"👤 水无溢",
        f"📅 {current_time}",
        "📊 实时监测报告",
        "----------------------------"
    ]

    # 处理货币
    for code, name in currency_info.items():
        curr_v = current_data["rates"].get(code, 0)
        last_v = last_data.get("rates", {}).get(code, curr_v)
        
        diff = ((curr_v - last_v) / last_v * 100) if last_v else 0
        symbol = "🔺+" if diff > 0 else "🔻"
        msg_lines.append(f"{name}: <b>{curr_v:.4f}</b> ({symbol}{abs(diff):.2f}%)")

    msg_lines.append("----------------------------")

    # 处理比特币
    btc_curr = current_data["BTC"]
    btc_last = last_data.get("BTC", btc_curr)
    btc_diff = ((btc_curr - btc_last) / btc_last * 100) if btc_last else 0
    btc_symbol = "🚀" if btc_diff > 0 else "📉"
    msg_lines.append(f"₿ 比特币: <b>${btc_curr:,.2f}</b> ({btc_symbol}{abs(btc_diff):.2f}%)")

    # 处理黄金
    gold_curr = current_data["GOLD"]
    gold_last = last_data.get("GOLD", gold_curr)
    gold_diff = ((gold_curr - gold_last) / gold_last * 100) if gold_last else 0
    gold_symbol = "✨" if gold_diff > 0 else "👇"
    msg_lines.append(f"🏆 黄金期货: <b>${gold_curr:,.2f}</b> ({gold_symbol}{abs(gold_diff):.2f}%)")

    msg_lines.append("----------------------------")
    msg_lines.append("<i>注: 涨跌参考点为昨日数据</i>")
    
    full_msg = "\n".join(msg_lines)

    # 执行发送
    print("正在推送消息...")
    send_whatsapp(full_msg)
    send_pushplus("🌍 每日行情快报", full_msg)

    # 保存今日数据
    with open(HISTORY_FILE, "w") as f:
        json.dump(current_data, f)
    print("任务执行完毕。")

if __name__ == "__main__":
    main()
