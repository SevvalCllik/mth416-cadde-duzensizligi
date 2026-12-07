"""MTH 416 dönem projesi web sitesi.

    streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="Cadde Yapı Dokusu Düzensizliği", layout="centered")

proje = st.Page("views/three_streets.py", title="Proje: üç cadde", default=True)
analiz = st.Page("views/new_street.py", title="Yeni cadde analizi")
st.navigation([proje, analiz], position="top").run()
