import streamlit as st
from modules.database.db_manager import init_db

st.set_page_config(
    page_title="AI Invoice Processing & Exception Review",
    page_icon="🧾",
    layout="wide"
)

# Ensure SQLite database and table exist on startup
init_db()

# Define the 5 required UI pages
dashboard_page = st.Page("pages/dashboard.py", title="Dashboard", icon="📊", default=True)
upload_page = st.Page("pages/upload.py", title="Upload Invoices", icon="📤")
review_page = st.Page("pages/review.py", title="Review Queue", icon="⚠️")
history_page = st.Page("pages/history.py", title="Invoice History", icon="🗂️")
reports_page = st.Page("pages/reports.py", title="Reports & Analytics", icon="📈")

pg = st.navigation([dashboard_page, upload_page, review_page, history_page, reports_page])
pg.run()
