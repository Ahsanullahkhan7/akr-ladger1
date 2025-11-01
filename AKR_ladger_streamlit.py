# AKR_ladger_streamlit.py
# Streamlit single-file app for "AKR Ladger" (Restaurant ledger + Inventory)
# Requirements: streamlit, pandas

import streamlit as st
import pandas as pd
import os
from datetime import datetime

# --- File paths ---
DATA_DIR = "data"
ITEMS_CSV = os.path.join(DATA_DIR, "items.csv")
PURCHASES_CSV = os.path.join(DATA_DIR, "purchases.csv")
SALES_CSV = os.path.join(DATA_DIR, "sales.csv")

# --- Helper utilities ---
def ensure_data_dir():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

def create_if_missing():
    ensure_data_dir()
    if not os.path.exists(ITEMS_CSV):
        df = pd.DataFrame(columns=["item_id","item_name","unit","current_qty","unit_cost"])
        df.to_csv(ITEMS_CSV, index=False)
    if not os.path.exists(PURCHASES_CSV):
        df = pd.DataFrame(columns=["purchase_id","date","item_id","item_name","qty","unit_cost","total_cost","notes"])
        df.to_csv(PURCHASES_CSV, index=False)
    if not os.path.exists(SALES_CSV):
        df = pd.DataFrame(columns=["sale_id","date","item_id","item_name","qty","unit_price","total_amount","notes"])
        df.to_csv(SALES_CSV, index=False)

create_if_missing()

# --- Data load/save ---
@st.cache_data
def load_items():
    return pd.read_csv(ITEMS_CSV)

@st.cache_data
def load_purchases():
    return pd.read_csv(PURCHASES_CSV)

@st.cache_data
def load_sales():
    return pd.read_csv(SALES_CSV)


def save_items(df):
    df.to_csv(ITEMS_CSV, index=False)
    load_items.clear()

def save_purchases(df):
    df.to_csv(PURCHASES_CSV, index=False)
    load_purchases.clear()

def save_sales(df):
    df.to_csv(SALES_CSV, index=False)
    load_sales.clear()

# --- ID helpers ---
def next_id(df, col):
    if df.empty:
        return 1
    else:
        return int(df[col].max()) + 1

# --- Core actions ---

def add_new_item(item_name, unit, qty, unit_cost, date_received=None, notes=""):
    items = load_items()
    # Check if item exists (match by name)
    match = items[items["item_name"].str.lower() == item_name.strip().lower()]
    if not match.empty:
        # update quantity and cost (weighted avg)
        idx = match.index[0]
        existing_qty = float(items.at[idx, "current_qty"])
        existing_cost = float(items.at[idx, "unit_cost"])
        total_cost = existing_qty * existing_cost + qty * unit_cost
        new_qty = existing_qty + qty
        new_unit_cost = total_cost / new_qty if new_qty > 0 else unit_cost
        items.at[idx, "current_qty"] = new_qty
        items.at[idx, "unit_cost"] = round(new_unit_cost, 4)
    else:
        item_id = next_id(items, "item_id")
        new_row = {
            "item_id": item_id,
            "item_name": item_name.strip(),
            "unit": unit,
            "current_qty": qty,
            "unit_cost": unit_cost,
        }
        items = pd.concat([items, pd.DataFrame([new_row])], ignore_index=True)
    save_items(items)

    # Save purchase record
    purchases = load_purchases()
    purchase_id = next_id(purchases, "purchase_id")
    row = {
        "purchase_id": purchase_id,
        "date": date_received if date_received else datetime.now().strftime("%Y-%m-%d"),
        "item_id": items[items["item_name"].str.lower() == item_name.strip().lower()].iloc[0]["item_id"],
        "item_name": item_name.strip(),
        "qty": qty,
        "unit_cost": unit_cost,
        "total_cost": round(qty * unit_cost, 2),
        "notes": notes,
    }
    purchases = pd.concat([purchases, pd.DataFrame([row])], ignore_index=True)
    save_purchases(purchases)


def record_sale(item_id, qty, unit_price, date_of_sale=None, notes=""):
    items = load_items()
    if item_id not in list(items["item_id"]):
        raise ValueError("Item id not found")
    idx = items.index[items["item_id"] == item_id][0]
    cur_qty = float(items.at[idx, "current_qty"])
    if qty > cur_qty:
        raise ValueError(f"Not enough stock. Current: {cur_qty}")
    items.at[idx, "current_qty"] = cur_qty - qty
    save_items(items)

    sales = load_sales()
    sale_id = next_id(sales, "sale_id")
    row = {
        "sale_id": sale_id,
        "date": date_of_sale if date_of_sale else datetime.now().strftime("%Y-%m-%d"),
        "item_id": item_id,
        "item_name": items.at[idx, "item_name"],
        "qty": qty,
        "unit_price": unit_price,
        "total_amount": round(qty * unit_price, 2),
        "notes": notes,
    }
    sales = pd.concat([sales, pd.DataFrame([row])], ignore_index=True)
    save_sales(sales)

# --- Reports ---

def daily_summary(date_str):
    sales = load_sales()
    purchases = load_purchases()
    s = sales[sales["date"] == date_str]
    p = purchases[purchases["date"] == date_str]
    total_sales = s["total_amount"].sum() if not s.empty else 0
    total_purchases = p["total_cost"].sum() if not p.empty else 0
    return {"date": date_str, "total_sales": round(total_sales,2), "total_purchases": round(total_purchases,2), "sales_rows": s, "purchase_rows": p}


def monthly_report(year, month):
    sales = load_sales()
    purchases = load_purchases()
    sales["date_dt"] = pd.to_datetime(sales["date"])
    purchases["date_dt"] = pd.to_datetime(purchases["date"])
    s = sales[(sales["date_dt"].dt.year == year) & (sales["date_dt"].dt.month == month)]
    p = purchases[(purchases["date_dt"].dt.year == year) & (purchases["date_dt"].dt.month == month)]
    total_sales = s["total_amount"].sum() if not s.empty else 0
    total_purchases = p["total_cost"].sum() if not p.empty else 0
    # Estimate COGS using purchase unit_cost * qty sold (approx)
    # For simplicity, compute gross profit = total_sales - total_purchases
    profit = round(total_sales - total_purchases, 2)
    return {"year": year, "month": month, "total_sales": round(total_sales,2), "total_purchases": round(total_purchases,2), "profit": profit, "sales_df": s, "purchases_df": p}

# --- Streamlit UI ---

st.set_page_config(page_title="AKR Ladger", layout="centered")
st.title("AKR Ladger — Restaurant Ledger & Inventory")
st.write("Mobile-friendly ledger for small restaurants: track stock, purchases, sales, and monthly reports.")

menu = st.sidebar.selectbox("Menu", ["Dashboard","Add Stock / Purchase","Record Sale","Inventory","Reports","Export CSVs"])

if menu == "Dashboard":
    st.header("Dashboard")
    items = load_items()
    sales = load_sales()
    purchases = load_purchases()

    today = datetime.now().strftime("%Y-%m-%d")
    ds = daily_summary(today)
    st.subheader(f"Today — {today}")
    st.metric("Total Sales", ds["total_sales"]) 
    st.metric("Total Purchases", ds["total_purchases"]) 

    st.subheader("Low stock items")
    if not items.empty:
        low = items[items["current_qty"] <= 5]  # threshold
        if low.empty:
            st.write("No low-stock items (<=5)")
        else:
            st.dataframe(low)
    else:
        st.write("No items yet. Add stock from 'Add Stock / Purchase'.")

elif menu == "Add Stock / Purchase":
    st.header("Add New Stock / Record Purchase")
    with st.form("purchase_form"):
        item_name = st.text_input("Item name (e.g. Rice, Chicken, Coke)")
        unit = st.text_input("Unit (e.g., kg, pcs, liter)")
        qty = st.number_input("Quantity", min_value=0.0, format="%f")
        unit_cost = st.number_input("Unit cost (purchase price)", min_value=0.0, format="%f")
        date_received = st.date_input("Date received", value=datetime.now().date())
        notes = st.text_area("Notes (optional)")
        submitted = st.form_submit_button("Add Stock")
    if submitted:
        if not item_name or qty <= 0:
            st.error("Please enter item name and quantity > 0")
        else:
            add_new_item(item_name, unit, float(qty), float(unit_cost), date_received.strftime("%Y-%m-%d"), notes)
            st.success(f"Added {qty} {unit} of {item_name} to inventory")

elif menu == "Record Sale":
    st.header("Record a Sale")
    items = load_items()
    if items.empty:
        st.info("No items found. Add stock first.")
    else:
        with st.form("sale_form"):
            item_choice = st.selectbox("Item", items.apply(lambda r: f'{int(r.item_id)} - {r.item_name} (Available: {r.current_qty})', axis=1))
            item_id = int(item_choice.split(" - ")[0])
            qty = st.number_input("Quantity sold", min_value=0.0, format="%f")
            unit_price = st.number_input("Unit selling price", min_value=0.0, format="%f")
            date_of_sale = st.date_input("Date of sale", value=datetime.now().date())
            notes = st.text_area("Notes (optional)")
            submitted = st.form_submit_button("Record Sale")
        if submitted:
            try:
                record_sale(item_id, float(qty), float(unit_price), date_of_sale.strftime("%Y-%m-%d"), notes)
                st.success("Sale recorded")
            except Exception as e:
                st.error(str(e))

elif menu == "Inventory":
    st.header("Inventory")
    items = load_items()
    if items.empty:
        st.write("No items yet.")
    else:
        st.dataframe(items)
        st.write("\n")
        st.subheader("Adjust item manually")
        with st.form("adjust_form"):
            sel = st.selectbox("Select item to adjust", items.apply(lambda r: f'{int(r.item_id)} - {r.item_name} (Qty: {r.current_qty})', axis=1))
            sel_id = int(sel.split(" - ")[0])
            new_qty = st.number_input("New quantity", min_value=0.0, format="%f")
            new_unit_cost = st.number_input("New unit cost", min_value=0.0, format="%f")
            submitted = st.form_submit_button("Update Item")
        if submitted:
            idx = items.index[items["item_id"] == sel_id][0]
            items.at[idx, "current_qty"] = new_qty
            items.at[idx, "unit_cost"] = new_unit_cost
            save_items(items)
            st.success("Item updated")

elif menu == "Reports":
    st.header("Reports")
    choice = st.selectbox("Report type", ["Daily Summary","Monthly Report","Inventory Value"])
    if choice == "Daily Summary":
        date = st.date_input("Select date", value=datetime.now().date())
        ds = daily_summary(date.strftime("%Y-%m-%d"))
        st.write(f"Total sales: {ds['total_sales']}")
        st.write(f"Total purchases: {ds['total_purchases']}")
        st.subheader("Sales rows")
        st.dataframe(ds["sales_rows"])
        st.subheader("Purchase rows")
        st.dataframe(ds["purchase_rows"])

    elif choice == "Monthly Report":
        col1, col2 = st.columns(2)
        with col1:
            year = st.number_input("Year", min_value=2000, max_value=2100, value=datetime.now().year, step=1)
        with col2:
            month = st.number_input("Month", min_value=1, max_value=12, value=datetime.now().month, step=1)
        rep = monthly_report(year, month)
        st.write(f"Total sales: {rep['total_sales']}")
        st.write(f"Total purchases/expenses: {rep['total_purchases']}")
        st.write(f"Estimated profit: {rep['profit']}")
        st.subheader("Sales details")
        st.dataframe(rep['sales_df'])
        st.subheader("Purchases details")
        st.dataframe(rep['purchases_df'])

    else: # Inventory Value
        items = load_items()
        if items.empty:
            st.write("No items yet.")
        else:
            items['value'] = items['current_qty'].astype(float) * items['unit_cost'].astype(float)
            total_value = items['value'].sum()
            st.write(f"Total inventory value: {round(total_value,2)}")
            st.dataframe(items[["item_id","item_name","unit","current_qty","unit_cost","value"]])

elif menu == "Export CSVs":
    st.header("Export CSVs")
    st.write("Download the CSV files if you want to keep a backup or open them in Excel.")
    st.download_button("Download items.csv", data=open(ITEMS_CSV, "rb"), file_name="items.csv")
    st.download_button("Download purchases.csv", data=open(PURCHASES_CSV, "rb"), file_name="purchases.csv")
    st.download_button("Download sales.csv", data=open(SALES_CSV, "rb"), file_name="sales.csv")

# Footer
st.markdown("---")
st.write("AKR Ladger — built for small restaurants. Backups are stored as CSV files in the `data/` folder.")
