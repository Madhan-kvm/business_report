
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import sqlite3
import os
from dotenv import load_dotenv
from groq import Groq

# -------------------- CONFIG --------------------
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=api_key) if api_key else None

conn = sqlite3.connect("interview.db", check_same_thread=False)

st.set_page_config(page_title="Interview Analytics AI", layout="wide")
st.title("📊 AI-Powered Interview Analytics Dashboard")

# -------------------- FILE UPLOAD --------------------
uploaded_file = st.file_uploader("Upload Excel File", type=["xlsx"])

if uploaded_file:
    try:
        df = pd.read_excel(uploaded_file)
        df.columns = df.columns.str.strip().str.lower()

        status_col = next((c for c in df.columns if 'status' in c or 'result' in c), None)
        interviewer_col = next((c for c in df.columns if 'interviewer' in c), None)
        date_col = next((c for c in df.columns if 'date' in c), None)

        if not status_col or not interviewer_col:
            st.error("❌ Required columns missing (status/interviewer)")
            st.stop()

        # Clean data
        df[status_col] = df[status_col].astype(str).str.lower().str.strip()
        df[interviewer_col] = df[interviewer_col].astype(str).str.strip()

        if date_col:
            df[date_col] = pd.to_datetime(df[date_col], errors='coerce', dayfirst=True)

        df.to_sql("interviews", conn, if_exists="replace", index=False)
        st.success("✅ Data stored successfully!")

    except Exception as e:
        st.error(f"Error: {e}")

# -------------------- LOAD DATA --------------------
try:
    df = pd.read_sql("SELECT * FROM interviews", conn)
except:
    df = pd.DataFrame()

# -------------------- MAIN --------------------
if not df.empty:

    status_col = next((c for c in df.columns if 'status' in c), None)
    interviewer_col = next((c for c in df.columns if 'interviewer' in c), None)
    tech_col = next((c for c in df.columns if 'tech' in c or 'role' in c), None)
    scheduled_col = next((c for c in df.columns if 'scheduled' in c), None)
    date_col = next((c for c in df.columns if 'date' in c), None)

    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce', dayfirst=True)

    if "filtered_df" not in st.session_state:
        st.session_state.filtered_df = df.copy()

    # -------------------- FILTERS --------------------
    st.sidebar.header("🔎 Filters")

    with st.sidebar.form("filter_form"):

        selected_interviewers = st.multiselect(
            "Interviewer", sorted(df[interviewer_col].dropna().unique())
        )

        selected_tech = st.multiselect(
            "Technology / Role",
            sorted(df[tech_col].dropna().unique()) if tech_col else []
        ) if tech_col else []

        selected_scheduled = st.multiselect(
            "Scheduled By",
            sorted(df[scheduled_col].dropna().unique()) if scheduled_col else []
        ) if scheduled_col else []

        selected_status = st.multiselect(
            "Status",
            sorted(df[status_col].dropna().unique())
        )

        # Date range
        if date_col:
            valid_dates = df[date_col].dropna()
            if not valid_dates.empty:
                date_range = st.date_input(
                    "Date Range",
                    [valid_dates.min(), valid_dates.max()]
                )
            else:
                date_range = None
        else:
            date_range = None

        go_button = st.form_submit_button("🚀 GO")
        reset_button = st.form_submit_button("🔄 Reset")

    # -------------------- APPLY FILTERS --------------------
    if go_button:
        filtered_df = df.copy()

        if selected_interviewers:
            filtered_df = filtered_df[
                filtered_df[interviewer_col].isin(selected_interviewers)
            ]

        if tech_col and selected_tech:
            filtered_df = filtered_df[
                filtered_df[tech_col].isin(selected_tech)
            ]

        if scheduled_col and selected_scheduled:
            filtered_df = filtered_df[
                filtered_df[scheduled_col].isin(selected_scheduled)
            ]

        if selected_status:
            filtered_df = filtered_df[
                filtered_df[status_col].isin(selected_status)
            ]

        if date_col and date_range and len(date_range) == 2:
            start = pd.to_datetime(date_range[0])
            end = pd.to_datetime(date_range[1])

            filtered_df = filtered_df.dropna(subset=[date_col])
            filtered_df = filtered_df[
                (filtered_df[date_col] >= start) &
                (filtered_df[date_col] <= end)
            ]

        st.session_state.filtered_df = filtered_df

    if reset_button:
        st.session_state.filtered_df = df.copy()

    filtered_df = st.session_state.filtered_df

    # -------------------- DATA DISPLAY --------------------
    st.subheader("📄 Filtered Data")
    st.dataframe(filtered_df)

    # -------------------- METRICS --------------------
    total = len(filtered_df)
    selected = (filtered_df[status_col] == 'selected').sum()
    rejected = (filtered_df[status_col] == 'rejected').sum()

    st.subheader("📊 Metrics")
    c1, c2, c3 = st.columns(3)
    c1.metric("Total", total)
    c2.metric("Selected", selected)
    c3.metric("Rejected", rejected)

    # -------------------- 📅 CALENDAR VIEW --------------------
    st.subheader("📅 Calendar View (Interviews per Day)")

    if date_col and not filtered_df.empty:

        calendar_df = filtered_df.dropna(subset=[date_col]).copy()

        if not calendar_df.empty:

            calendar_df['date_only'] = calendar_df[date_col].dt.date

            daily_counts = (
                calendar_df.groupby('date_only')
                .size()
                .reset_index(name='interviews')
            )

            if not daily_counts.empty:

                start_date = daily_counts['date_only'].min()
                end_date = daily_counts['date_only'].max()

                if pd.notna(start_date) and pd.notna(end_date):

                    full_range = pd.date_range(start=start_date, end=end_date)

                    full_df = pd.DataFrame({'date_only': full_range})
                    full_df['date_only'] = full_df['date_only'].dt.date

                    calendar_df = full_df.merge(
                        daily_counts,
                        on='date_only',
                        how='left'
                    ).fillna(0)

                    calendar_df['week'] = pd.to_datetime(calendar_df['date_only']).dt.isocalendar().week
                    calendar_df['day'] = pd.to_datetime(calendar_df['date_only']).dt.strftime('%A')

                    pivot = calendar_df.pivot(
                        index='week',
                        columns='day',
                        values='interviews'
                    ).fillna(0)

                    st.dataframe(pivot)

                else:
                    st.warning("⚠️ Invalid date values")

            else:
                st.warning("⚠️ No interview data available")

        else:
            st.warning("⚠️ No valid dates in filtered data")

    else:
        st.info("ℹ️ No date column available")

    # -------------------- PERFORMANCE --------------------
    st.subheader("👨‍💼 Interviewer Performance")

    if not filtered_df.empty:
        perf = filtered_df.groupby(interviewer_col)[status_col].value_counts().unstack().fillna(0)
        st.dataframe(perf)

    # -------------------- CHART --------------------
    st.subheader("📊 Selections per Interviewer")

    if not filtered_df.empty:
        perf_chart = filtered_df.groupby(interviewer_col)[status_col].value_counts().unstack().fillna(0)

        if 'selected' in perf_chart.columns:
            fig, ax = plt.subplots()
            perf_chart['selected'].plot(kind='bar', ax=ax)
            ax.set_title("Selected Candidates per Interviewer")
            st.pyplot(fig)

    # -------------------- AI --------------------
    st.subheader("🤖 AI Insights")

    user_query = st.text_input("Ask a question")

    if st.button("Get AI Insight"):

        if not client:
            st.error("❌ Add GROQ_API_KEY in .env")
        elif not user_query.strip():
            st.warning("⚠️ Enter a question")
        else:
            data_text = filtered_df.to_string(index=False)

            prompt = f"""You are an HR Analyst.

Analyze the dataset:
{data_text}

Question:
{user_query}

Provide:
- Summary
- Key Insights
- Suggestions
"""

            try:
                response = client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[{"role": "user", "content": prompt}]
                )

                st.write(response.choices[0].message.content)

            except Exception as e:
                st.error(f"AI Error: {e}")

else:
    st.info("📂 Upload Excel file to begin")