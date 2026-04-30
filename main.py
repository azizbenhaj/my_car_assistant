import streamlit as st
from graph import graph

st.set_page_config(page_title="Car Assistant", layout="centered")
st.title("🚗 Car Buy/Sell Assistant")

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "extracted_car_data" not in st.session_state:
    st.session_state.extracted_car_data = {}

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])

# Chat input
user_input = st.chat_input("Describe the car you want to buy/sell...")

if user_input:
    # Add user message
    st.session_state.messages.append({"role": "user", "content": user_input})
    
    # Display user message
    with st.chat_message("user"):
        st.write(user_input)
    
    # Get response from chatbot
    with st.spinner("Analyzing..."):
        try:
            result = graph.invoke({
                "messages": st.session_state.messages,
                "extracted_car_data": {}
            })
            st.session_state.messages = result["messages"]
            st.session_state.extracted_car_data = result.get("extracted_car_data", {})
            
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
        except Exception as e:
            st.error(f"❌ Error: {str(e)}")

