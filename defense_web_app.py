import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, timedelta

# === 页面配置 ===
st.set_page_config(
    page_title="2026 防御型投资仪表盘",
    page_icon="🛡️",
    layout="wide"
)

# === 核心类 (逻辑复用) ===
class DefenseDashboard:
    def __init__(self):
        self.tickers = {
            'TECH_ETF': 'QQQ', 'MARKET_ETF': 'SPY', 'VALUE_ETF': 'SCHD',
            'GOLD_ETF': 'GLDM', 'STOCK_PICK': 'GOOGL', 'AI_LEADER': 'NVDA',
            'TREASURY': '^TNX'
        }
        self.cn_names = {
            'QQQ': '纳指100', 'SPY': '标普500', 'SCHD': '红利价值',
            'GLDM': '黄金', 'GOOGL': '谷歌', 'NVDA': '英伟达',
            '^TNX': '10年美债'
        }

    @st.cache_data(ttl=3600) # 缓存数据1小时，防止频繁请求被封，也能加速手机加载
    def fetch_data(_self): # Streamlit缓存函数参数前通常加下划线
        end_date = datetime.now()
        start_date = end_date - timedelta(days=730*2) # 取足够长的数据算均线
        
        data = yf.download(
            list(_self.tickers.values()), 
            start=start_date, 
            end=end_date, 
            progress=False
        )['Close']
        
        # 获取个股基本面 (PE)
        fundamentals = {}
        for t in ['GOOGL', 'NVDA']:
            try:
                info = yf.Ticker(t).info
                fundamentals[t] = info.get('forwardPE', 0)
            except:
                fundamentals[t] = 0
                
        return data, fundamentals

# === 界面逻辑 ===
def main():
    st.title("🛡️ 2026 防御型投资仪表盘")
    st.caption(f"最后更新: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    # 初始化逻辑类
    app = DefenseDashboard()
    
    # --- 侧边栏：控制面板 ---
    with st.sidebar:
        st.header("⚙️ 参数设置")
        if st.button("🔄 刷新数据", type="primary"):
            st.cache_data.clear() # 清除缓存强制刷新
            
        st.subheader("手动估值输入 (Forward PE)")
        qqq_pe = st.number_input("纳指 QQQ PE", value=25.06, step=0.1)
        spy_pe = st.number_input("标普 SPY PE", value=22.77, step=0.1)
        schd_pe = st.number_input("红利 SCHD PE", value=16.68, step=0.1)

    # --- 数据加载 ---
    with st.spinner('正在连接华尔街数据中心...'):
        try:
            df, fundamentals = app.fetch_data()
            
            # 获取最新国债利率
            tnx_price = df['^TNX'].iloc[-1]
            us10y = tnx_price / 10.0 if tnx_price > 10 else tnx_price
            
        except Exception as e:
            st.error(f"数据获取失败: {e}")
            return

    # === 模块 1: 估值温度计 (ERP) ===
    st.header("1. 估值温度计 (ERP Monitor)")
    
    # 准备数据
    metrics = []
    
    # 定义计算函数
    def calc_erp(pe):
        if pe == 0: return 0
        return (1/pe)*100 - us10y

    # 构建展示列表
    items = [
        ("纳指 QQQ", qqq_pe, "泡沫核心"),
        ("标普 SPY", spy_pe, "大盘基准"),
        ("红利 SCHD", schd_pe, "避风港"),
        ("谷歌 GOOGL", fundamentals.get('GOOGL', 0), "价值科技"),
        ("英伟达 NVDA", fundamentals.get('NVDA', 0), "AI龙头")
    ]

    # 使用列布局展示卡片
    cols = st.columns(len(items))
    for i, (name, pe, tag) in enumerate(items):
        erp = calc_erp(pe)
        with cols[i]:
            # 颜色逻辑
            color = "normal"
            if erp < 0: color = "inverse" # 红色/反色警示
            elif erp > 2: color = "off"   # 绿色/正常
            
            st.metric(
                label=f"{name}",
                value=f"{erp:.2f}%",
                delta=f"PE: {pe:.1f}",
                delta_color=color
            )
    
    st.info(f"ℹ️ 当前无风险利率 (10Y Treasury): **{us10y:.2f}%** | 若 ERP < 0% (红字) 表示不如存国债。")

    # === 模块 2: 趋势狙击镜 (Interactive Chart) ===
    st.header("2. 趋势狙击镜 (Trend Sniper)")
    
    tab1, tab2 = st.tabs(["QQQ 趋势", "GLDM 相关性"])
    
    with tab1:
        # 计算月线和均线
        qqq_series = df['QQQ'].dropna()
        qqq_monthly = qqq_series.resample('ME').last()
        sma_20 = qqq_monthly.rolling(window=20).mean()
        
        # 使用 Plotly 画交互图
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=qqq_monthly.index, y=qqq_monthly, name="QQQ 月线", line=dict(color='#4285F4', width=2)))
        fig.add_trace(go.Scatter(x=sma_20.index, y=sma_20, name="20月牛熊线", line=dict(color='#FF9900', width=2, dash='dash')))
        
        curr_price = qqq_monthly.iloc[-1]
        curr_sma = sma_20.iloc[-1]
        status = "🟢 进攻 (牛市)" if curr_price > curr_sma else "🔴 防御 (熊市)"
        
        fig.update_layout(title=f"当前状态: {status}", xaxis_title="日期", yaxis_title="价格", height=400)
        st.plotly_chart(fig, use_container_width=True)

    # === 模块 3: 黑天鹅雷达 ===
    with tab2:
        # 计算相关性
        rets = df.pct_change().dropna()
        corr = rets['QQQ'].rolling(30).corr(rets['GLDM'])
        
        fig_corr = go.Figure()
        fig_corr.add_trace(go.Scatter(x=corr.index, y=corr, name="30天滚动相关性", fill='tozeroy'))
        fig_corr.add_hline(y=0.8, line_dash="dot", line_color="red", annotation_text="流动性危机阈值 (0.8)")
        fig_corr.add_hline(y=0, line_color="green", annotation_text="0轴")
        
        latest_corr = corr.iloc[-1]
        msg = "正常"
        if latest_corr > 0.8: msg = "🔥 极度危险"
        elif latest_corr < 0: msg = "✅ 有效对冲"
        
        fig_corr.update_layout(title=f"QQQ vs 黄金 相关性: {latest_corr:.2f} ({msg})", height=400)
        st.plotly_chart(fig_corr, use_container_width=True)

if __name__ == "__main__":
    main()
    