import requests
import os

# 配置信息（从 GitHub Secrets 读取）
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")

def get_exchange_rates():
    # 获取以美元 (USD) 为基准的所有汇率
    url = "https://open.er-api.com/v6/latest/USD"
    response = requests.get(url).json()
    
    if response.get("result") == "success":
        rates = response['rates']
        # 挑选你需要的货币
        data = {
            "CNY": rates.get("CNY"),
            "SGD": rates.get("SGD"),
            "MYR": rates.get("MYR"),
            "AUD": rates.get("AUD")
        }
        return data
    else:
        return None

def send_whatsapp(message):
    # 注意：CallMeBot 消息里的空格建议换成 + 号，或者让 requests 自动编码
    url = "https://api.callmebot.com/whatsapp.php"
    params = {
        "phone": PHONE,
        "apikey": API_KEY,
        "text": message
    }
    res = requests.get(url, params=params)
    if res.status_code == 200:
        print("消息发送成功！")
    else:
        print(f"发送失败，状态码：{res.status_code}")

if __name__ == "__main__":
    rates = get_exchange_rates()
    
    if rates:
        # 构建更精美的消息格式
        msg = (
            "🌍 *每日全球汇率快报*\n"
            "----------------------------\n"
            f"💵 1 USD = {rates['CNY']:.4f} CNY (人民币)\n"
            f"🇸🇬 1 USD = {rates['SGD']:.4f} SGD (新币)\n"
            f"🇲🇾 1 USD = {rates['MYR']:.4f} MYR (马币)\n"
            f"🇦🇺 1 USD = {rates['AUD']:.4f} AUD (澳币)\n"
            "----------------------------\n"
            "💡 数据更新于: 刚刚"
        )
        send_whatsapp(msg)
    else:
        send_whatsapp("❌ 汇率获取失败，请检查 API 状态。")
