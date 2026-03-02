import requests
import json
import os
from datetime import datetime
import yfinance as yf

# 配置监控的目标
currency_info = {
    "CNY": "🇨🇳 人民币",
    "SGD": "🇸🇬 新加坡元",
    "MYR": "🇲🇾 马来西亚林吉特",
    "AUD": "🇦🇺 澳大利亚元"
}

def get_extra_data():
    """获取比特币和黄金数据"""
    data = {}
    try:
        # BTC-USD 是比特币，GC=F 是黄金期货（COMEX）
        tickers = yf.Tickers('BTC-USD GC=F')
        data['BTC'] = tickers.tickers['BTC-USD'].fast_info['last_price']
        data['GOLD'] = tickers.tickers['GC=F'].fast_info['last_price']
    except Exception as e:
        print(f"获取额外数据失败: {e}")
        data['BTC'] = 0
        data['GOLD'] = 0
    return data

def get_rates():
    url = "https://open.er-api.com/v6/latest/USD"
    res = requests.get(url).json()
    return res.get("rates", {})

def main():
    # 获取数据
    rates = get_rates()
    extra = get_extra_data()
    
    current_data = {
        "rates": {k: rates.get(k) for k in currency_info.keys()},
        "BTC": extra['BTC'],
        "GOLD": extra['GOLD'],
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    # 读取历史数据计算涨跌
    history_file = "rates_db.json"
    last_data = {}
    if os.path.exists(history_file):
        with open(history_file, "r") as f:
            last_data = json.load(f)

    # 保存今日数据
    with open(history_file, "w") as f:
        json.dump(current_data, f)

    # 构建消息内容
    msg_lines = [
        "🌍 每日汇率与行情快报",
        f"👤 水无溢",
        f"📅 {current_data['time']}",
        "📊 实时监测报告",
        "-" * 25
    ]

    # 1. 处理法定货币
    for code, name in currency_info.items():
        curr_val = current_data["rates"][code]
        last_val = last_data.get("rates", {}).get(code, curr_val)
        diff = ((curr_val - last_val) / last_val) * 100
        symbol = "🔺" if diff > 0 else "🔻"
        msg_lines.append(f"{name}: {curr_val:.4f} ({symbol}{abs(diff):.2f}%)")

    msg_lines.append("-" * 25)

    # 2. 处理比特币
    btc_curr = current_data["BTC"]
    btc_last = last_data.get("BTC", btc_curr)
    btc_diff = ((btc_curr - btc_last) / btc_last) * 100 if btc_last else 0
    btc_symbol = "🚀" if btc_diff > 0 else "📉"
    msg_lines.append(f"₿ 比特币: ${btc_curr:,.2f} ({btc_symbol}{abs(btc_diff):.2f}%)")

    # 3. 处理黄金
    gold_curr = current_data["GOLD"]
    gold_last = last_data.get("GOLD", gold_curr)
    gold_diff = ((gold_curr - gold_last) / gold_last) * 100 if gold_last else 0
    gold_symbol = "✨" if gold_diff > 0 else "👇"
    msg_lines.append(f"🏆 黄金期货: ${gold_curr:,.2f} ({gold_symbol}{abs(gold_diff):.2f}%)")

    msg_lines.append("-" * 25)
    msg_lines.append("注: 涨跌参考点为昨日数据")
    
    full_msg = "\n".join(msg_lines)
    print(full_msg)

    # 推送逻辑 (WhatsApp & PushPlus)
    # WhatsApp
    requests.post("https://api.callmebot.com/whatsapp.php", data={
        "phone": os.getenv("PHONE_NUMBER"),
        "text": full_msg,
        "apikey": os.getenv("CALLMEBOT_KEY")
    })

    # PushPlus (微信)
    requests.post("http://www.pushplus.plus/send", json={
        "token": os.getenv("PUSH_KEY"),
        "title": "🌍 每日行情快报",
        "content": full_msg.replace("\n", "<br>"),
        "template": "html"
    })

if __name__ == "__main__":
    main()
