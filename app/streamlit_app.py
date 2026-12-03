import os
import requests
import streamlit as st

st.set_page_config(page_title="Delivery Delay Predictor", page_icon="📦", layout="centered")
st.title("📦 E-Commerce Delivery Delay Predictor")
st.caption("Estimate delivery-delay risk using information available when an order is placed.")

api_base = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
with st.form("prediction_form"):
    col1, col2 = st.columns(2)
    with col1:
        price = st.number_input("Product price", min_value=0.0, value=29.99, step=1.0)
        quantity = st.number_input("Quantity", min_value=1, value=1, step=1)
        category = st.selectbox("Category", ["Books", "Electronics", "Beauty", "Toys", "Clothing", "Home"])
        channel = st.selectbox("Order channel", ["Social", "Paid Search", "Email", "Organic"])
    with col2:
        customer_segment = st.selectbox("Customer segment", ["New", "Returning", "VIP"])
        device_type = st.selectbox("Device", ["Mobile", "Desktop", "Tablet"])
        order_dayofweek = st.selectbox("Order day (0 = Monday)", list(range(7)))
        order_month = st.selectbox("Order month", list(range(1, 13)))
    submitted = st.form_submit_button("Predict delivery risk", type="primary")

if submitted:
    payload = {
        "price": price, "quantity": quantity, "category": category,
        "customer_segment": customer_segment, "channel": channel,
        "device_type": device_type, "order_dayofweek": order_dayofweek,
        "order_month": order_month,
    }
    try:
        response = requests.post(f"{api_base}/predict", json=payload, timeout=15)
        if response.status_code == 503:
            st.warning("No validated prediction model is available yet. Review reports/model_evaluation.md and add stronger pre-dispatch data before deploying.")
        else:
            response.raise_for_status()
            result = response.json()
            probability = result["delay_probability"] * 100
            if result["delivery_delayed"] == 1:
                st.error(f"Likely delayed · Estimated model probability: {probability:.1f}%")
            else:
                st.success(f"Likely on time · Estimated delay probability: {probability:.1f}%")
            st.caption("This is a model estimate, not a guaranteed delivery date.")
    except requests.RequestException as exc:
        st.error(f"Could not reach the prediction API: {exc}")
