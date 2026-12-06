import requests
import json
import os
from datetime import datetime, timedelta, timezone
import yfinance as yf

# --- 1. 配置区 ---
PUSH_KEY = os.getenv("PUSH_KEY")
TG_TOKEN = os.getenv("TG_TOKEN")
TG_CHAT_ID = os.getenv("TG_CHAT_ID")
GSHEET_WEBHOOK_URL = os.getenv("GSHEET_WEBHOOK_URL")
GSHEET_WEBHOOK_SECRET = os.getenv("GSHEET_WEBHOOK_SECRET")
GITHUB_REPO = os.getenv("GITHUB_REPOSITORY", "")
HISTORY_FILE = "rates_db.json"

# 监控资产清单：(显示名称, 数据库分类, Yahoo代码, 报价货币)
MARKET_ASSETS = [
    ("DXY", "Index", "DX-Y.NYB", "USD"),
    ("TNX", "Index", "^TNX", "%"),
    ("S&P 500", "Index", "^GSPC", "USD"),
    ("NASDAQ", "Index", "^IXIC", "USD"),
    ("Gold", "Commodity", "GC=F", "USD"),
    ("Silver", "Commodity", "SI=F", "USD"),
    ("Platinum", "Commodity", "PL=F", "USD"),
    ("Copper", "Commodity", "HG=F", "USD"),
    ("Aluminum", "Commodity", "ALI=F", "USD"),
    ("Brent", "Commodity", "BZ=F", "USD"),
    ("Bitcoin", "Crypto", "BTC-USD", "USD"),
    ("Ethereum", "Crypto", "ETH-USD", "USD"),
]

# 监控货币列表
currency_info = {"CNY": "CNY", "SGD": "SGD", "MYR": "MYR", "AUD": "AUD", "JPY": "JPY"}

# 统一涨跌图标：上涨红色向上箭头，下跌绿色向下箭头
UP_ICON = "🔴▲"
DOWN_ICON = "🟢▼"

def get_trend_icon(val):
    return UP_ICON if val >= 0 else DOWN_ICON

# --- 2. 数据获取函数 ---

def get_financial_data():
    """批量获取标的原始全精度价格、昨日收盘价、小数涨跌幅及实际市场交易日"""
    symbols = [item[2] for item in MARKET_ASSETS]
    results = {}
    try:
        tickers = yf.Tickers(" ".join(symbols))
        for name, category, symbol, currency in MARKET_ASSETS:
            try:
                t = tickers.tickers[symbol]
                current = float(t.fast_info["last_price"])
                prev_close = float(t.fast_info["previous_close"])
                change_ratio = ((current - prev_close) / prev_close) if prev_close else 0.0

                hist = t.history(period="2d")
                mkt_date = hist.index[-1].strftime("%Y-%m-%d") if not hist.empty else ""

                results[name] = {
                    "val": current,
                    "prev": prev_close,
                    "ratio": change_ratio,
                    "pct_display": change_ratio * 100,
                    "category": category,
                    "currency": currency,
                    "market_date": mkt_date,
                    "status": "VALID"
                }
            except Exception:
                results[name] = {
                    "val": 0.0, "prev": 0.0, "ratio": 0.0, "pct_display": 0.0,
                    "category": category, "currency": currency,
                    "market_date": "", "status": "ERROR"
                }
    except Exception as e:
        print(f"Yahoo Finance Fetch Error: {e}")
    return results

def get_rates():
    """获取最新美元基准汇率（保留原始完整浮点精度）"""
    url = "https://open.er-api.com/v6/latest/USD"
    try:
        data = requests.get(url, timeout=15).json()
        rates = data.get("rates", {})
        unix_ts = data.get("time_last_update_unix")
        mkt_date = datetime.fromtimestamp(unix_ts, tz=timezone.utc).strftime("%Y-%m-%d") if unix_ts else ""
        return rates, mkt_date, "VALID"
    except Exception as e:
        print(f"ER-API Fetch Error: {e}")
        return {}, "", "ERROR"

def get_fred_latest(series_id):
    """从美联储 FRED 官方公开 CSV 接口获取最新有效利率数值及前一日数值"""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        r = requests.get(url, timeout=20)
        lines = [line.strip() for line in r.text.strip().splitlines() if line.strip()]
        valid_points = []
        for line in reversed(lines[1:]):
            parts = line.split(",")
            if len(parts) == 2 and parts[1] != ".":
                valid_points.append((float(parts[1]), parts[0]))
                if len(valid_points) == 2:
                    break
        if valid_points:
            curr_val, obs_date = valid_points[0]
            prev_val = valid_points[1][0] if len(valid_points) > 1 else curr_val
            return curr_val, prev_val, obs_date, "VALID"
    except Exception as e:
        print(f"FRED Fetch Error ({series_id}): {e}")
    return 0.0, 0.0, "", "ERROR"

# --- 3. 浅色科技风宏观对冲大屏生成 ---

def generate_hedge_html(ts_str, irx_spread_bp, ted_bp, fin):
    """当 FRA-OIS 双指标突破 50 BP 时生成现代浅色科技风 hedge_logic.html"""
    gold_val = fin.get("Gold", {}).get("val", 0)
    brent_val = fin.get("Brent", {}).get("val", 0)
    tnx_val = fin.get("TNX", {}).get("val", 0)
    dxy_val = fin.get("DXY", {}).get("val", 0)
    gold_oil_ratio = (gold_val / brent_val) if brent_val else 0

    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>水无溢 · 宏观流动性危机与能源黄金对冲大屏</title>
<style>
  :root {{
    --bg-page: #f3f6fb; --bg-card: #ffffff; --text-main: #0f172a;
    --text-sub: #475569; --text-muted: #64748b; --border-light: #e2e8f0;
    --accent-red: #dc2626; --accent-red-bg: #fef2f2; --accent-blue: #2563eb;
  }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg-page); color: var(--text-main); margin: 0; padding: 24px 16px; line-height: 1.6; }}
  .container {{ max-width: 1000px; margin: 0 auto; }}
  .banner {{ background: var(--bg-card); border: 1px solid var(--border-light); border-left: 6px solid var(--accent-red); border-radius: 14px; padding: 24px 28px; box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04); margin-bottom: 24px; }}
  .status-pill {{ display: inline-flex; align-items: center; background: var(--accent-red-bg); color: var(--accent-red); border: 1px solid #fecaca; font-weight: 700; font-size: 13px; padding: 4px 14px; border-radius: 999px; }}
  h1 {{ margin: 12px 0 6px; font-size: 24px; font-weight: 800; }}
  .timestamp {{ color: var(--text-muted); font-size: 13px; }}
  .metrics-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin-bottom: 24px; }}
  .metric-card {{ background: var(--bg-card); border: 1px solid var(--border-light); border-radius: 14px; padding: 20px; box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03); }}
  .metric-label {{ font-size: 13px; font-weight: 600; color: var(--text-muted); }}
  .metric-value {{ font-size: 30px; font-weight: 800; margin: 8px 0 6px; color: var(--accent-red); }}
  .metric-value.blue {{ color: var(--accent-blue); }}
  .metric-value.dark {{ color: var(--text-main); }}
  .metric-note {{ font-size: 12.5px; color: var(--text-sub); }}
  .panel {{ background: var(--bg-card); border: 1px solid var(--border-light); border-radius: 14px; padding: 24px 28px; box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03); margin-bottom: 20px; }}
  .panel h2 {{ margin: 0 0 16px; font-size: 18px; font-weight: 700; padding-bottom: 12px; border-bottom: 1px solid var(--border-light); }}
  .step-list {{ list-style: none; padding: 0; margin: 0; }}
  .step-list li {{ padding: 12px 16px; background: #f8fafc; border-radius: 10px; border: 1px solid var(--border-light); margin-bottom: 12px; font-size: 14.5px; color: var(--text-sub); }}
  .step-list li strong {{ color: var(--text-main); }}
</style>
</head>
<body>
<div class="container">
  <div class="banner">
    <div class="status-pill">🚨 HIGH RISK ALERT · 离岸美元流动性双指标突破 50 BP</div>
    <h1>FRA-OIS 信用压力与跨资产对冲决策看板</h1>
    <div class="timestamp">警报生成时间：{ts_str} (Asia/Kuala_Lumpur) ｜ 数据源：FRED 美联储官方数据库 &amp; Yahoo Finance</div>
  </div>
  <div class="metrics-grid">
    <div class="metric-card">
      <div class="metric-label">3M 美债-联邦基金利差 (DTB3 - DFF)</div>
      <div class="metric-value">{irx_spread_bp:.2f} BP</div>
      <div class="metric-note">警戒阈值：50.0 BP（已突破）<br>短端国债流动性溢价与避险抢筹信号</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">SOFR-3M 美债利差 (SOFR - DTB3)</div>
      <div class="metric-value">{ted_bp:.2f} BP</div>
      <div class="metric-note">警戒阈值：50.0 BP（已突破）<br>回购市场融资紧缩与信用压力替代指标</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">金油比 (Gold / Brent)</div>
      <div class="metric-value blue">{gold_oil_ratio:.2f}</div>
      <div class="metric-note">黄金：${gold_val:,.2f}/oz<br>布伦特原油：${brent_val:,.2f}/bbl</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">美元指数 &amp; 10Y美债</div>
      <div class="metric-value dark">{dxy_val:.2f}</div>
      <div class="metric-note">10Y 美债收益率：{tnx_val:.3f}%<br>监控离岸美元回流强度</div>
    </div>
  </div>
  <div class="panel">
    <h2>🛡️ 极端流动性冲击下的“能源 vs 黄金”对冲执行纪律</h2>
    <ul class="step-list">
      <li><strong>1. 流动性挤兑初期（Cash is King）：</strong>双指标同步站上 50 BP 意味着离岸美元出现阶段性“钱荒”，机构往往无差别抛售高流动性资产（包括黄金与美股）换取美元现金。此时应削减高贝塔权益仓位，保留充足美元短债或现金头寸。</li>
      <li><strong>2. 滞胀与供给冲击情景（多原油 / 观望黄金）：</strong>若利差飙升由地缘冲突推升油价、迫使美联储维持高利率引发，原油在供给缺口下表现强于黄金；需密切关注原油突破关键阻力后的通胀传导。</li>
      <li><strong>3. 信用危机与央行救市拐点（做多金油比：多黄金 / 空原油）：</strong>一旦央行启动常备回购便利（SRF）或紧急降息注入流动性，工业需求预期走弱将压制原油，而黄金将率先摆脱抛压并开启主升浪。</li>
    </ul>
  </div>
</div>
</body>
</html>"""
    with open("hedge_logic.html", "w", encoding="utf-8") as f:
        f.write(html_content)

# --- 4. 推送与 Google Sheets 同步函数 ---

def send_pushplus(title, message):
    if not PUSH_KEY:
        return "SKIPPED"
    payload = {"token": PUSH_KEY, "title": title, "content": message.replace("\n", "<br>"), "template": "html"}
    try:
        r = requests.post("http://www.pushplus.plus/send", json=payload, timeout=25)
        return "SUCCESS" if r.status_code == 200 else f"HTTP_{r.status_code}"
    except Exception as e:
        return f"FAILED: {str(e)[:40]}"

def send_telegram(message):
    if not TG_TOKEN or not TG_CHAT_ID:
        return "SKIPPED"
    if isinstance(message, list):
        message = "\n".join(str(line) for line in message)
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
    payload = {"chat_id": TG_CHAT_ID, "text": message, "parse_mode": "HTML", "disable_web_page_preview": True}
    try:
        r = requests.post(url, json=payload, timeout=20)
        return "SUCCESS" if r.status_code == 200 else f"HTTP_{r.status_code}"
    except Exception as e:
        return f"FAILED: {str(e)[:40]}"

def sync_to_google_sheets(raw_rows, sys_logs):
    if not GSHEET_WEBHOOK_URL or not GSHEET_WEBHOOK_SECRET:
        return "SKIPPED"
    payload = {"secret": GSHEET_WEBHOOK_SECRET, "raw_rows": raw_rows, "sys_logs": sys_logs}
    try:
        r = requests.post(GSHEET_WEBHOOK_URL, json=payload, timeout=30)
        print(f"GAS Webhook Status: {r.status_code} | Response: {r.text[:150]}")
        return r.json().get("status", "UNKNOWN")
    except Exception as e:
        print(f"GAS Webhook Exception: {e}")
        return f"FAILED: {str(e)[:40]}"

# --- 5. 主程序 ---

def main():
    myt_tz = timezone(timedelta(hours=8))
    now_dt = datetime.now(myt_tz)
    date_str = now_dt.strftime("%Y-%m-%d")
    time_str = now_dt.strftime("%H:%M")
    current_time = now_dt.strftime("%Y-%m-%d %H:%M:%S")

    # 计划采集时间桶
    event_name = os.getenv("GITHUB_EVENT_NAME", "")
    if event_name == "schedule":
        sched_bucket = f"{now_dt.strftime('%Y%m%d')}_0930"
    else:
        sched_bucket = now_dt.strftime("%Y%m%d_%H%M")

    # 规范 Run_ID: GITHUB_RUN_ID + GITHUB_RUN_ATTEMPT
    gh_run_id = os.getenv("GITHUB_RUN_ID")
    gh_attempt = os.getenv("GITHUB_RUN_ATTEMPT", "1")
    run_id = f"{gh_run_id}_{gh_attempt}" if gh_run_id else now_dt.strftime("LOCAL_%Y%m%d%H%M_1")

    rates, fx_mkt_date, rate_status = get_rates()
    fin = get_financial_data()

    last_rates = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                last_rates = json.load(f).get("rates", {})
        except Exception:
            pass

    # --- A. 从美联储 FRED 官方接口直抓真实利率计算双指标 (BP) ---
    dtb3_curr, dtb3_prev, dtb3_date, dtb3_st = get_fred_latest("DTB3")
    dff_curr, dff_prev, dff_date, dff_st = get_fred_latest("DFF")
    sofr_curr, sofr_prev, sofr_date, sofr_st = get_fred_latest("SOFR")

    irx_spread_bp = abs(dtb3_curr - dff_curr) * 100 if (dtb3_curr and dff_curr) else 0.0
    irx_prev_bp = abs(dtb3_prev
