import requests
import os
import datetime
from urllib.parse import quote

# 配置信息
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")

def get_rates(date_str="latest"):
    """
    获取指定日期的汇率。
    date_str 可以是 "latest" 或者 "YYYY/MM/DD"
    """
    if date_str == "latest":
        url = "https://open.er-api.com/v6/latest/USD"
    else:
        url = f"https://open.er-api.com/v6/history/USD/{date_str}"
        
    try:
        res = requests.get(url).json()
        if res.get("result") == "success":
            return res.get("rates")
    except Exception as e:
        print(f"请求失败 ({date_str}): {e}")
    return None

def send_whatsapp(message):
    # 彻底解决汉字显示问题：使用 quote 进行 URL 编码
    encoded_msg = quote(message)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_msg}"
    res = requests.get(url)
    return res.status_code == 200

if __name__ == "__main__":
    # 1. 获取今天的最新汇率
    current_rates = get_rates("latest")
    
    # 2. 获取昨天的汇率 (UTC 时间)
    yesterday = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).strftime("%Y/%m/%d")
    prev_rates = get_rates(yesterday)
    
    if current_rates and prev_rates:
        targets = {
            "CNY": "人民币",
            "SGD": "新币",
            "MYR": "马币",
            "AUD": "澳币"
        }
        
        msg_lines = ["🌍 *每日全球汇率快报*", "----------------------------"]
        
        for code, name in targets.items():
            curr = current_rates.get(code)
            prev = prev_rates.get(code)
            
            # 计算涨跌幅
            change = ((curr - prev) / prev) * 100
            symbol = "📈+" if change > 0 else "📉"
            
            msg_lines.append(f"{name}({code}): {curr:.4f}")
            msg_lines.append(f"比昨日: {symbol}{change:.2f}%")
            msg_lines.append("") # 加个空行更好看
            
        msg_lines.append("----------------------------")
        msg_lines.append("💡 数据实时对比历史接口")
        
        full_msg = "\n".join(msg_lines)
        if send_whatsapp(full_msg):
            print("WhatsApp 发送成功！")
        else:
            print("发送失败，请检查 CallMeBot 设置。")
