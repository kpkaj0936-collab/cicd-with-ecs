
import streamlit as st
from datetime import datetime

st.set_page_config(
    page_title="Python ECS Deployment",
    page_icon="🚀",
    layout="wide"
)

st.title("🚀 Python Application on AWS ECS")
st.subheader("Jenkins CI/CD Deployment Demo")

st.success("Application deployed successfully!")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Platform", "AWS ECS")

with col2:
    st.metric("Container", "Docker")

with col3:
    st.metric("Pipeline", "Jenkins")

st.write("Welcome to the Python UI deployment project.")

name = st.text_input("Enter your name")

if st.button("Submit"):
    st.success(f"Welcome {name}!")

st.write("Deployment time:", datetime.now())
