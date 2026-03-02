import requests
import os
import json
from urllib.parse import quote

# 环境变量配置
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")
PUSH_KEY = os.getenv("PUSH_KEY")  # 请确保在 GitHub Secrets 中添加了 PUSHDEER_KEY
HISTORY_FILE = "rates_db.json"

def get_latest_rates():
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        res = requests.get(url, timeout=10).json()
        return res.get('rates') if res.get("result") == "success" else None
    except:
        return None

def send_whatsapp(message):
    """发送到 WhatsApp (编码版)"""
    encoded_text = quote(message)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    try:
        r = requests.get(url, timeout=10)
        return r.status_code
    except:
        return "Error"

def send_to_wechat(text):
    """发送到微信 (PushDeer)"""
    if not PUSH_KEY: return "No Key"
    url = "https://api2.pushdeer.com/message/push"
    params = {
        "pushkey": PUSH_KEY,
        "text": "🌍 每日汇率快报",
        "desp": text,
        "type": "markdown"
    }
    try:
        r = requests.get(url, params=params, timeout=10)
        return r.status_code
    except:
        return "Error"

if __name__ == "__main__":
    current = get_latest_rates()
    
    # 读取历史数据
    prev = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r') as f:
                prev = json.load(f)
        except:
            prev = {}

    if current:
        # 定义货币对应关系
        currency_info = {
            "CNY": "🇨🇳 人民币",
            "SGD": "🇸🇬 新加坡元",
            "MYR": "🇲🇾 马来西亚林吉特",
            "AUD": "🇦🇺 澳大利亚元"
        }
        
        # --- 构建微信内容 (Markdown) ---
        wechat_lines = ["### 🌍 全球汇率快报", "---"]
        # --- 构建 WhatsApp 内容 (简洁 Emoji 版) ---
        wa_lines = ["*💰 Global Rates*", "----------------"]

        for code, cn_name in currency_info.items():
            curr_val = current.get(code)
            prev_val = prev.get(code)
            
            # 计算波动
            change_str = ""
            if prev_val:
                diff = ((curr_val - prev_val) / prev_val) * 100
                symbol = "🔺+" if diff > 0 else "🔻"
                change_str = f" ({symbol}{diff:.2f}%)"

            # 填充微信
            wechat_lines.append(f"**{cn_name}**: `{curr_val:.4f}` {change_str}")
            # 填充 WhatsApp (只用国旗和代码)
            wa_lines.append(f"{cn_name[:2]} {code}: {curr_val:.4f}{change_str}")

        wechat_lines.append("---")
        wechat_lines.append(f"> 昨天数据参考点: {prev.get('CNY', 'N/A')}")
        
        wa_msg = "\n".join(wa_lines)
        wechat_msg = "\n\n".join(wechat_lines)

        # 执行双重发送
        print("正在发送 WhatsApp...")
        wa_status = send_whatsapp(wa_msg)
        
        print(f"正在发送微信 (Key: {PUSH_KEY[:5]}...)...")
        we_status = send_to_wechat(wechat_msg)
        
        print(f"结果: WA:{wa_status}, WeChat:{we_status}")

        # 保存今日数据
        with open(HISTORY_FILE, 'w') as f:
            json.dump(current, f)
    else:
        print("获取汇率失败。")
