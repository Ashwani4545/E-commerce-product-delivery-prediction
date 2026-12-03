import os

import requests
import streamlit as st

st.set_page_config(page_title="Dispatch Lead-Time Risk Demo", page_icon="📦", layout="centered")
st.title("📦 E-Commerce Dispatch Lead-Time Risk")
st.caption("Demo interface for a leakage-aware order-to-dispatch lead-time modelling project.")

api_base = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")

st.info(
    "The supplied dataset did not produce a model with useful predictive signal. "
    "The prediction endpoint remains disabled until a model passes the evaluation gate. "
    "This interface is provided to demonstrate the application integration."
)

with st.form("prediction_form"):
    pseudonymous_order_id = st.text_input("Pseudonymous order ID (optional)", max_chars=128, help="Use a non-personal order key only if you need to join a later dispatch outcome for monitoring.")
    col1, col2 = st.columns(2)
    with col1:
        price = st.number_input("Product price", min_value=0.0, value=29.99, step=1.0)
        quantity = st.number_input("Quantity", min_value=1, value=1, step=1)
        category = st.selectbox(
            "Category", ["Books", "Electronics", "Beauty", "Toys", "Clothing", "Home"]
        )
        channel = st.selectbox("Order channel", ["Social", "Paid Search", "Email", "Organic"])
    with col2:
        customer_segment = st.selectbox("Customer segment", ["New", "Returning", "VIP"])
        device_type = st.selectbox("Device", ["Mobile", "Desktop", "Tablet"])
        order_dayofweek = st.selectbox("Order day (0 = Monday)", list(range(7)))
        order_month = st.selectbox("Order month", list(range(1, 13)))
    submitted = st.form_submit_button("Check model availability", type="primary")

if submitted:
    payload = {
        "price": price,
        "quantity": quantity,
        "category": category,
        "customer_segment": customer_segment,
        "channel": channel,
        "device_type": device_type,
        "order_dayofweek": order_dayofweek,
        "order_month": order_month,
    }
    if pseudonymous_order_id.strip():
        payload["order_id"] = pseudonymous_order_id.strip()
    try:
        response = requests.post(f"{api_base}/predict", json=payload, timeout=10)
        if response.status_code == 503:
            st.warning(
                "Prediction is disabled: no validated model artifact is available. "
                "Review reports/model_evaluation.md before considering deployment."
            )
        else:
            response.raise_for_status()
            result = response.json()
            probability = result["dispatch_over_5_days_probability"] * 100
            if result["dispatch_over_5_days"] == 1:
                st.error(f"Model output: Over 5 days to dispatch · Estimated probability: {probability:.1f}%")
            else:
                st.success(f"Model output: Within 5 days to dispatch · Estimated over-5-day probability: {probability:.1f}%")
            st.caption("This estimates order-to-dispatch time only; it does not estimate customer arrival.")
    except requests.Timeout:
        st.error("The prediction API timed out. Please try again.")
    except requests.ConnectionError:
        st.error("The prediction API is not reachable. Check that the API service is running.")
    except requests.RequestException:
        st.error("The API returned an unexpected error. Check the API logs for details.")
