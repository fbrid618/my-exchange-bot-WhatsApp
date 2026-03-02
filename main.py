import requests
import os
import json
from urllib.parse import quote

# 配置
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")
HISTORY_FILE = "rates_db.json"

def get_latest_rates():
    url = "https://open.er-api.com/v6/latest/USD"
    res = requests.get(url).json()
    return res.get('rates') if res.get("result") == "success" else None

def send_whatsapp(message):
    # 使用 quote 编码，并手动替换特定的字符确保 WhatsApp 兼容
    encoded_text = quote(message)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    r = requests.get(url)
    return r.status_code

if __name__ == "__main__":
    current = get_latest_rates()
    
    # 读取历史
    prev = {}
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r') as f:
            prev = json.load(f)

    if current:
        targets = {"CNY": "RMB", "SGD": "SGD", "MYR": "MYR", "AUD": "AUD"}
        # 这里我先用英文标签测试，如果英文能出，我们再试中文，确保路径通畅
        names = {"CNY": "人民币", "SGD": "新币", "MYR": "马币", "AUD": "澳币"}
        
        msg_lines = ["*Global Rates Report*", "----------------------------"]
        
        for code, cn_name in names.items():
            curr_val = current.get(code)
            prev_val = prev.get(code)
            
            line = f"{cn_name}({code}): {curr_val:.4f}"
            if prev_val:
                diff = ((curr_val - prev_val) / prev_val) * 100
                icon = "UP" if diff > 0 else "DOWN"
                line += f" [{icon} {diff:.2f}%]"
            
            msg_lines.append(line)
        
        msg_lines.append("----------------------------")
        
        final_msg = "\n".join(msg_lines)
        print(f"Sending:\n{final_msg}")
        
        status = send_whatsapp(final_msg)
        print(f"Status Code: {status}")

        # 保存数据供明天使用
        with open(HISTORY_FILE, 'w') as f:
            json.dump(current, f)
    else:
        print("Failed to fetch rates.")
