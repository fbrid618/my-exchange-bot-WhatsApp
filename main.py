import requests
import os
import datetime
from urllib.parse import quote

# 配置信息
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")

def get_rates(date_str="latest"):
    # 免费版 API 访问历史数据有时会有延迟或限制
    if date_str == "latest":
        url = "https://open.er-api.com/v6/latest/USD"
    else:
        # 注意：部分免费 Key 可能不支持 /history 路径，如果报错请查看 Action 日志
        url = f"https://open.er-api.com/v6/history/USD/{date_str}"
        
    try:
        print(f"正在请求: {url}")
        res = requests.get(url, timeout=10).json()
        if res.get("result") == "success":
            return res.get("rates")
        else:
            print(f"API 返回错误 ({date_str}): {res.get('error-type')}")
    except Exception as e:
        print(f"网络请求失败 ({date_str}): {e}")
    return None

def send_whatsapp(message):
    # 确保所有特殊字符（换行、空格、汉字）都被正确编码
    encoded_msg = quote(message)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_msg}"
    try:
        res = requests.get(url, timeout=10)
        print(f"CallMeBot 响应状态码: {res.status_code}")
        return res.status_code == 200
    except Exception as e:
        print(f"发送消息异常: {e}")
        return False

if __name__ == "__main__":
    # 1. 获取最新汇率
    current_rates = get_rates("latest")
    
    # 2. 获取昨天的汇率（为了保险，取 24 小时前）
    # 使用 UTC 时间避免时区干扰
    yesterday_date = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).strftime("%Y/%m/%d")
    prev_rates = get_rates(yesterday_date)
    
    if current_rates:
        targets = {
            "CNY": "人民币",
            "SGD": "新币",
            "MYR": "马币",
            "AUD": "澳币"
        }
        
        msg_lines = ["🌍 *每日全球汇率快报*", "----------------------------"]
        
        for code, name in targets.items():
            curr = current_rates.get(code)
            prev = prev_rates.get(code) if prev_rates else None
            
            line = f"{name}({code}): {curr:.4f}"
            
            # 只有当成功拿到昨天的数据时才计算涨跌
            if prev:
                change = ((curr - prev) / prev) * 100
                symbol = "📈+" if change > 0 else "📉"
                line += f"\n比昨日: {symbol}{change:.2f}%"
            
            msg_lines.append(line)
            msg_lines.append("") # 间隔空行
            
        msg_lines.append("----------------------------")
        if not prev_rates:
            msg_lines.append("⚠️ 提示: 历史数据获取失败，仅显示今日")
        
        full_msg = "\n".join(msg_lines)
        send_whatsapp(full_msg)
    else:
        print("致命错误：无法获取当前汇率，请检查网络或 API Key。")
