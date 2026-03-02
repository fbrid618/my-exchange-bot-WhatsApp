import requests
import os
import json
from urllib.parse import quote

# --- 配置区 (从 GitHub Secrets 读取) ---
API_KEY = os.getenv("CALLMEBOT_KEY")
PHONE = os.getenv("PHONE_NUMBER")
PUSH_KEY = os.getenv("PUSH_KEY")  # 这里填入你的 pushplus Token: 0a41...
HISTORY_FILE = "rates_db.json"

def get_latest_rates():
    """获取最新汇率数据"""
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        res = requests.get(url, timeout=15).json()
        return res.get('rates') if res.get("result") == "success" else None
    except Exception as e:
        print(f"获取汇率失败: {e}")
        return None

def send_whatsapp(message):
    """发送到 WhatsApp (CallMeBot)"""
    if not API_KEY or not PHONE:
        print("WhatsApp 配置缺失")
        return "No Config"
    
    encoded_text = quote(message)
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE}&apikey={API_KEY}&text={encoded_text}"
    try:
        r = requests.get(url, timeout=10)
        print(f"WhatsApp 发送状态: {r.status_code}")
        return r.status_code
    except:
        return "Error"

def send_to_wechat_pushplus(text):
    """发送到微信 (pushplus 推送加)"""
    if not PUSH_KEY:
        print("微信 PUSH_KEY 未设置")
        return "No Key"
    
    # 按照 pushplus 接口文档构建
    url = "http://www.pushplus.plus/send"
    # 将换行符转为 HTML 的换行标签 <br> 以便在微信中完美显示
    html_content = text.replace("\n", "<br>")
    
    params = {
        "token": PUSH_KEY,
        "title": "🌍 每日汇率快报",
        "content": html_content,
        "template": "html"
    }
    
    try:
        r = requests.get(url, params=params, timeout=10)
        print(f"微信 PushPlus 返回: {r.text}")
        return r.status_code
    except Exception as e:
        print(f"微信发送异常: {e}")
        return "Error"

if __name__ == "__main__":
    current = get_latest_rates()
    
    # 读取历史对比数据
    prev = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r') as f:
                prev = json.load(f)
        except:
            prev = {}

    if current:
        # 定义需要监控的币种及其中文名
        currency_info = {
            "CNY": "🇨🇳 人民币",
            "SGD": "🇸🇬 新加坡元",
            "MYR": "🇲🇾 马来西亚林吉特",
            "AUD": "🇦🇺 澳大利亚元",
            "JPY": "jp 日元"
        }
        
        # --- 准备消息正文 ---
        msg_lines = []
        msg_lines.append("<b>📊 实时汇率监测报告</b>")
        msg_lines.append("----------------------------")

        for code, cn_name in currency_info.items():
            curr_val = current.get(code)
            prev_val = prev.get(code)
            
            line = f"{cn_name}: <b>{curr_val:.4f}</b>"
            
            # 计算涨跌幅
            if prev_val:
                diff = ((curr_val - prev_val) / prev_val) * 100
                symbol = "🔺+" if diff > 0 else "🔻"
                line += f" ({symbol}{diff:.2f}%)"
            
            msg_lines.append(line)
        
        msg_lines.append("----------------------------")
        msg_lines.append("<i>注: 涨跌参考点为昨日 09:50</i>")
        
        full_message = "\n".join(msg_lines)

        # 1. 执行 WhatsApp 推送
        send_whatsapp(full_message)
        
        # 2. 执行 微信 PushPlus 推送
        send_to_wechat_pushplus(full_message)

        # 3. 保存今日数据供明天对比
        with open(HISTORY_FILE, 'w') as f:
            json.dump(current, f)
            
        print("所有任务执行完毕。")
    else:
        print("未能获取汇率，任务终止。")
