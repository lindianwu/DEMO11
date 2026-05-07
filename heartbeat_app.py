import time
import random
import threading
from datetime import datetime
from collections import deque
import streamlit as st
import pandas as pd

# -------------------- 页面设置 --------------------
st.set_page_config(page_title="无人机心跳监控", layout="wide")
st.title("🚁 无人机心跳自发自收模拟")
st.markdown("模拟无人机每秒发送心跳包，超3秒未收到则报警")

# -------------------- 初始化 session_state --------------------
if 'records' not in st.session_state:
    st.session_state.records = deque(maxlen=200)      # 心跳记录（最多200条）
    st.session_state.status = "未开始"                  # 当前状态：未开始/正常/连接超时
    st.session_state.last_success_time = None          # 最后一次成功接收时间
    st.session_state.running = False                   # 模拟是否正在运行
    st.session_state.seq = 0                           # 心跳序号
    st.session_state.thread = None                     # 后台线程

lock = threading.Lock()

# -------------------- 后台线程函数 --------------------
def heartbeat_sender():
    """每秒发送一条心跳，90%成功，10%丢包"""
    while st.session_state.running:
        st.session_state.seq += 1
        send_time = datetime.now()
        time_str = send_time.strftime("%H:%M:%S")

        # 随机模拟：90%成功率
        if random.random() < 0.9:
            recv_time = send_time
            status = "成功"
        else:
            recv_time = None
            status = "丢包"

        record = {
            "序号": st.session_state.seq,
            "发送时间": time_str,
            "完整时间": send_time,
            "接收状态": status,
            "接收时间": recv_time.strftime("%H:%M:%S") if recv_time else "-"
        }

        with lock:
            st.session_state.records.append(record)
            if recv_time is not None:
                st.session_state.last_success_time = recv_time

            # 判断连接状态
            if st.session_state.last_success_time is None:
                st.session_state.status = "连接超时"
            else:
                elapsed = (datetime.now() - st.session_state.last_success_time).total_seconds()
                st.session_state.status = "连接超时" if elapsed > 3 else "正常"

        time.sleep(1)

# -------------------- 控制按钮区域 --------------------
col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 4])

with col_btn1:
    if st.button("▶️ 开始模拟", use_container_width=True, 
                 disabled=st.session_state.running):
        st.session_state.running = True
        st.session_state.seq = 0
        st.session_state.records.clear()
        st.session_state.last_success_time = None
        st.session_state.status = "正常"
        # 启动后台线程
        t = threading.Thread(target=heartbeat_sender, daemon=True)
        t.start()
        st.session_state.thread = t
        st.rerun()

with col_btn2:
    if st.button("⏹️ 停止模拟", use_container_width=True,
                 disabled=not st.session_state.running):
        st.session_state.running = False
        st.session_state.status = "已停止"
        st.rerun()

with col_btn3:
    if st.session_state.running:
        st.info("🟢 模拟运行中...")
    else:
        if st.session_state.status == "已停止":
            st.warning("⚪ 模拟已停止")
        else:
            st.info("⚪ 点击开始按钮启动模拟")

# -------------------- 状态显示卡片 --------------------
st.markdown("---")
col1, col2, col3, col4 = st.columns(4)

with lock:
    records_list = list(st.session_state.records)
    current_status = st.session_state.status

with col1:
    # 连接状态
    if current_status == "正常":
        st.success("🔵 连接状态：正常")
    elif current_status == "连接超时":
        st.error("🔴 连接状态：连接超时")
    elif current_status == "已停止":
        st.warning("⚪ 连接状态：已停止")
    else:
        st.info("⚪ 连接状态：未开始")

with col2:
    st.metric("📊 总记录数", len(records_list))

with col3:
    # 成功次数
    success_count = sum(1 for r in records_list if r["接收状态"] == "成功")
    st.metric("✅ 成功接收", success_count)

with col4:
    # 丢包次数
    fail_count = sum(1 for r in records_list if r["接收状态"] == "丢包")
    st.metric("❌ 丢包次数", fail_count)

# -------------------- 心跳数据表格 --------------------
st.markdown("---")
st.subheader("📋 心跳数据列表")

if records_list:
    df = pd.DataFrame(records_list)
    # 只显示需要的列，最新记录放前面
    df_display = df[["序号", "发送时间", "接收状态", "接收时间"]].iloc[::-1]
    st.dataframe(df_display, use_container_width=True, height=300)
else:
    st.info("💡 暂无心跳记录，请点击「开始模拟」按钮")

# -------------------- 折线图：心跳状态趋势 --------------------
st.markdown("---")
st.subheader("📈 心跳状态趋势（最近100条）")

if records_list:
    # 取最近100条数据做图表
    recent = records_list[-100:]
    
    # 准备图表数据
    chart_data = pd.DataFrame({
        "序号": [r["序号"] for r in recent],
        "状态值": [1 if r["接收状态"] == "成功" else 0 for r in recent],
        "发送时间": [r["发送时间"] for r in recent]
    })
    
    # 绘制折线图
    st.line_chart(
        chart_data,
        x="序号",
        y="状态值",
        use_container_width=True
    )
    
    # 图例说明
    col_legend1, col_legend2 = st.columns([1, 8])
    with col_legend1:
        st.markdown("🟢 **1** = 成功接收")
    with col_legend2:
        st.markdown("🔴 **0** = 丢包")
    
    # 统计信息
    total = len(recent)
    success = sum(1 for r in recent if r["接收状态"] == "成功")
    fail = total - success
    success_rate = (success / total * 100) if total > 0 else 0
    
    st.progress(success_rate / 100, text=f"最近 {total} 条心跳成功率：{success_rate:.1f}%")
    
    st.caption(f"✅ 成功 {success} 条  |  ❌ 丢包 {fail} 条  |  成功率 {success_rate:.1f}%")

else:
    st.info("💡 暂无数据，请开始模拟后再查看图表")

# -------------------- 页脚 --------------------
st.markdown("---")
st.caption("💡 提示：点击「开始模拟」启动心跳发送，点击「停止模拟」暂停。超3秒未收到心跳会报警。")

# -------------------- 自动刷新（仅运行中刷新） --------------------
if st.session_state.running:
    time.sleep(1)
    st.rerun()