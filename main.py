import requests
import os

# 配置信息（从环境变量读取，更安全）
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")
CURRENCY_PAIR = "USD/CNY"

def get_exchange_rate():
    # 使用免费 API，这里以 ExchangeRate-API 为例
    url = "https://open.er-api.com/v6/latest/USD"
    response = requests.get(url).json()
    rate = response['rates']['CNY']
    return rate

def send_whatsapp(message):
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&text={message}&apikey={API_KEY}"
    res = requests.get(url)
    if res.status_code == 200:
        print("消息发送成功！")

if __name__ == "__main__":
    rate = get_exchange_rate()
    msg = f"📢 每日汇率提醒\n当前 {CURRENCY_PAIR} 汇率为: {rate}"
    send_whatsapp(msg)
