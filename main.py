import streamlit as st
import pandas as pd
from graph import graph
from utils import get_market_avg_price_by_year

st.set_page_config(page_title="Car Assistant", layout="centered")
st.title("🚗 Car Buy/Sell Assistant")

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "extracted_car_data" not in st.session_state:
    st.session_state.extracted_car_data = {}
if "retrieved_cars" not in st.session_state:
    st.session_state.retrieved_cars = []
if "new_car_variants" not in st.session_state:
    st.session_state.new_car_variants = []
if "awaiting_pdf_confirm" not in st.session_state:
    st.session_state.awaiting_pdf_confirm = False
if "pdf_bytes" not in st.session_state:
    st.session_state.pdf_bytes = None
if "pdf_filename" not in st.session_state:
    st.session_state.pdf_filename = None

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])

# Chat input
user_input = st.chat_input("Describe the car you want to buy/sell...")

if user_input:
    awaiting_before = st.session_state.get("awaiting_pdf_confirm", False)
    # Add user message
    st.session_state.messages.append({"role": "user", "content": user_input})
    
    # Display user message
    with st.chat_message("user"):
        st.write(user_input)
    
    # Get response from chatbot
    with st.spinner("Analyzing..."):
        try:
            invoke_state = {
                "messages": st.session_state.messages,
                "awaiting_pdf_confirm": awaiting_before,
                "pdf_bytes": None,
                "pdf_filename": None,
            }
            if awaiting_before:
                invoke_state["extracted_car_data"] = st.session_state.extracted_car_data
                invoke_state["retrieved_cars"] = st.session_state.retrieved_cars
                invoke_state["new_car_variants"] = st.session_state.new_car_variants
            else:
                invoke_state["extracted_car_data"] = {}
                invoke_state["retrieved_cars"] = []
                invoke_state["new_car_variants"] = []

            result = graph.invoke(invoke_state)
            st.session_state.messages = result["messages"]
            if not awaiting_before:
                st.session_state.extracted_car_data = result.get("extracted_car_data", {})
                st.session_state.retrieved_cars = result.get("retrieved_cars", [])
                st.session_state.new_car_variants = result.get("new_car_variants", [])
            st.session_state.awaiting_pdf_confirm = result.get("awaiting_pdf_confirm", False)
            st.session_state.pdf_bytes = result.get("pdf_bytes")
            st.session_state.pdf_filename = result.get("pdf_filename")
            
            # Display assistant message
            assistant_message = result["messages"][-1]["content"]
            with st.chat_message("assistant"):
                st.write(assistant_message)
            
            # Display extracted car data
            if st.session_state.extracted_car_data:
                st.markdown("### 📋 Extracted Information")
                cols = st.columns(6)
                fields = ["intent", "maker", "model", "year", "km", "country"]
                for idx, field in enumerate(fields):
                    value = st.session_state.extracted_car_data.get(field)
                    with cols[idx]:
                        st.metric(field.title(), value if value else "N/A")

            if st.session_state.retrieved_cars:
                st.markdown("### 🚘 Retrieved Cars (Top 50)")
                cars_df = pd.DataFrame(st.session_state.retrieved_cars)
                st.dataframe(cars_df, use_container_width=True, hide_index=True)

                if "price" in cars_df.columns:
                    prices = pd.to_numeric(cars_df["price"], errors="coerce").dropna()
                    if not prices.empty:
                        st.markdown("### 📊 Price Stats (Top 50)")
                        stats_cols = st.columns(4)
                        stats_cols[0].metric("Min Price", f"{prices.min():,.2f}")
                        stats_cols[1].metric("Max Price", f"{prices.max():,.2f}")
                        stats_cols[2].metric("Average Price", f"{prices.mean():,.2f}")
                        stats_cols[3].metric("Median Price", f"{prices.median():,.2f}")

                if "km" in cars_df.columns and "price" in cars_df.columns:
                    plot_df = pd.DataFrame(
                        {
                            "km": pd.to_numeric(cars_df["km"], errors="coerce"),
                            "price": pd.to_numeric(cars_df["price"], errors="coerce"),
                        }
                    ).dropna()
                    if len(plot_df) >= 1:
                        st.markdown("### 📈 Price vs mileage (Top 50 listings)")
                        st.caption("Each point is one of the retrieved similar cars.")
                        st.scatter_chart(plot_df, x="km", y="price", use_container_width=True)

            if st.session_state.new_car_variants:
                st.markdown("### 🆕 2025 New-Car Variants (Maker/Model)")
                variants_df = pd.DataFrame(st.session_state.new_car_variants)
                st.dataframe(variants_df, use_container_width=True, hide_index=True)

            ext = st.session_state.extracted_car_data or {}
            maker, model = ext.get("maker"), ext.get("model")
            if maker or model:
                market_df = get_market_avg_price_by_year(maker, model)
                if not market_df.empty:
                    st.markdown("### 🏪 Used market: average price by year (full inventory)")
                    st.caption(
                        f"Same maker/model as your query ({maker or '—'} / {model or '—'}). "
                        "Uses all matching listings in the database, not only the top 50."
                    )
                    show_market = market_df.copy()
                    show_market["avg_price"] = show_market["avg_price"].round(2)
                    show_market = show_market.rename(
                        columns={
                            "year": "Year",
                            "avg_price": "Avg price",
                            "listings": "Listings",
                        }
                    )
                    st.dataframe(show_market, use_container_width=True, hide_index=True)
                    st.line_chart(show_market.set_index("Year")["Avg price"])
                elif st.session_state.new_car_variants or st.session_state.retrieved_cars:
                    st.info(
                        "No used-market rows found for this maker/model in the main inventory "
                        "(check spelling or try a shorter model name)."
                    )

            if st.session_state.pdf_bytes:
                st.download_button(
                    label="Download PDF report",
                    data=st.session_state.pdf_bytes,
                    file_name=st.session_state.pdf_filename or "car_assistant_report.pdf",
                    mime="application/pdf",
                )
        except Exception as e:
            st.error(f"❌ Error: {str(e)}")

