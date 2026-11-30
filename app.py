import streamlit as st

st.set_page_config(
    page_title="验诈局",
    layout="wide"
)

st.sidebar.title("验诈局")

pages = [
    "训练大厅",
    "情景对话",
    "复盘报告",
    "知识库",
    "排行榜"
]

page = st.sidebar.radio("功能导航", pages)

if page == "训练大厅":
    st.title("训练大厅")
    st.write("选择一个诈骗场景，开始训练。")
elif page == "情景对话":
    st.title("情景对话")
elif page == "复盘报告":
    st.title("复盘报告")
elif page == "知识库":
    st.title("反诈知识库")
elif page == "排行榜":
    st.title("训练排行榜")
