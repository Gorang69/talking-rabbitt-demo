import streamlit as st
import pandas as pd
import plotly.express as px
import time

# --- Page Configuration ---
st.set_page_config(
    page_title="Talking Rabbitt",
    page_icon="🐰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Custom CSS for Premium Look ---
st.markdown("""
<style>
    /* Main background */
    .stApp {
        background-color: #0f1115;
        color: #f8fafc;
        font-family: 'Inter', sans-serif;
    }
    
    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: #15181e;
        border-right: 1px solid #272a30;
    }
    
    /* Headings */
    h1, h2, h3 {
        color: #f8fafc;
    }
    
    /* Gradient Text */
    .gradient-text {
        font-size: 32px;
        font-weight: bold;
        background: linear-gradient(135deg, #8b5cf6, #d946ef);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        display: inline-block;
        margin-bottom: 0px;
    }
    
    /* Chat bubbles */
    .stChatMessage {
        background-color: transparent !important;
    }
    
    /* User Message */
    [data-testid="stChatMessage"]:nth-child(odd) {
        background-color: #8b5cf6 !important;
        border-radius: 12px;
        padding: 10px;
        margin-bottom: 10px;
    }
    
    /* Bot Message */
    [data-testid="stChatMessage"]:nth-child(even) {
        background-color: #1e2128 !important;
        border-radius: 12px;
        padding: 10px;
        margin-bottom: 10px;
        border: 1px solid #272a30;
    }

    /* Input area */
    .stChatInputContainer {
        border-color: #8b5cf6 !important;
    }
</style>
""", unsafe_allow_html=True)

# --- Initialization ---
if "messages" not in st.session_state:
    st.session_state.messages = []
    # Add initial greeting
    st.session_state.messages.append({
        "role": "assistant", 
        "content": "Hi there! I'm **Talking Rabbitt** 🐰. Please upload a structured CSV file containing your business data in the sidebar, and ask me anything about it in natural language."
    })

if "df" not in st.session_state:
    st.session_state.df = None
if "dimensions" not in st.session_state:
    st.session_state.dimensions = []
if "metrics" not in st.session_state:
    st.session_state.metrics = []

# --- Sidebar ---
with st.sidebar:
    st.markdown('<div class="gradient-text">🐰 Talking Rabbitt</div>', unsafe_allow_html=True)
    st.caption("Ask Your Data Anything")
    st.markdown("---")
    
    st.subheader("Dataset")
    uploaded_file = st.file_uploader("Upload CSV File", type=["csv"])
    
    if uploaded_file is not None:
        try:
            df = pd.read_csv(uploaded_file)
            st.session_state.df = df
            
            st.success(f"Loaded {len(df)} rows securely!")
            
            # Simple Schema Detection
            numerics = ['int16', 'int32', 'int64', 'float16', 'float32', 'float64']
            st.session_state.metrics = df.select_dtypes(include=numerics).columns.tolist()
            st.session_state.dimensions = df.select_dtypes(exclude=numerics).columns.tolist()
            
            with st.expander("Detected Schema", expanded=True):
                st.write("**Dimensions:**", ", ".join(st.session_state.dimensions) if st.session_state.dimensions else "None")
                st.write("**Metrics:**", ", ".join(st.session_state.metrics) if st.session_state.metrics else "None")
                
        except Exception as e:
            st.error(f"Error parsing CSV: {e}")
            st.session_state.df = None
            
    st.markdown("---")
    st.subheader("Example Questions")
    st.info("Which region generated the highest revenue?")
    st.info("Show monthly sales trends")
    st.info("What are the top selling products?")
    st.info("Show revenue breakdown by category")

# --- Main App ---
st.title("Talking Rabbitt")

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar="🐰" if msg["role"] == "assistant" else "👤"):
        st.markdown(msg["content"])
        if "chart" in msg:
            st.plotly_chart(msg["chart"], use_container_width=True)

# --- NLP Heuristic Engine ---
def process_query(query, df, dimensions, metrics):
    query = query.lower()
    matched_dim = None
    matched_metric = None

    # Detect exact column names
    for d in dimensions:
        if d.lower() in query:
            matched_dim = d
    for m in metrics:
        if m.lower() in query:
            matched_metric = m

    # Semantic Fallbacks
    if not matched_dim:
        if any(word in query for word in ["month", "monthly", "date", "trend", "year", "time"]):
            matched_dim = next((d for d in dimensions if any(w in d.lower() for w in ['month', 'date', 'year'])), None)
        elif any(word in query for word in ["region", "area", "state", "country", "city"]):
            matched_dim = next((d for d in dimensions if any(w in d.lower() for w in ['region', 'area', 'state', 'country', 'city'])), None)
        elif any(word in query for word in ["product", "item", "category"]):
            matched_dim = next((d for d in dimensions if any(w in d.lower() for w in ['product', 'item', 'category'])), None)

    if not matched_metric:
        if any(word in query for word in ["revenue", "sales", "income", "sold", "amount"]):
            matched_metric = next((m for m in metrics if any(w in m.lower() for w in ['revenue', 'sales', 'amount'])), None)
        elif any(word in query for word in ["profit", "margin"]):
            matched_metric = next((m for m in metrics if any(w in m.lower() for w in ['profit', 'margin'])), None)

    # Assign defaults if still null
    if not matched_dim and dimensions: matched_dim = dimensions[0]
    if not matched_metric and metrics: matched_metric = metrics[0]

    if not matched_dim and not matched_metric:
        cols = dimensions + metrics
        col_hint = cols[0] if cols else "Data"
        return f"I couldn't identify specific data columns in your question. Could you mention column names directly? Like **{col_hint}**.", None

    # Determine Intent
    intent = "dist" # distribution
    if any(word in query for word in ["highest", "top", "best", "most", "leading"]):
        intent = "top"
    elif any(word in query for word in ["lowest", "bottom", "worst", "least"]):
        intent = "bottom"
    elif any(word in query for word in ["trend", "monthly", "over time", "history", "timeline", "line"]):
        intent = "trend"
    elif "bar" in query:
        intent = "top"

    return execute_aggregation(df, matched_dim, matched_metric, intent)

def execute_aggregation(df, dim, metric, intent):
    # Group By
    grouped = df.groupby(dim)[metric].sum().reset_index()
    
    chart = None
    summary_text = ""
    
    if intent == "top":
        grouped = grouped.sort_values(by=metric, ascending=False).head(10)
        top_val = grouped.iloc[0]
        summary_text = f"Based on the data, the leading {dim} for {metric} is **{top_val[dim]}** with {top_val[metric]:,.2f}. Here are the top performers overall."
        chart = px.bar(grouped, x=dim, y=metric, title=f"Top {dim}s by {metric}", color=dim, 
                      color_discrete_sequence=px.colors.qualitative.Purp)
    
    elif intent == "bottom":
        grouped = grouped.sort_values(by=metric, ascending=True).head(10)
        bot_val = grouped.iloc[0]
        summary_text = f"The lowest {dim} for {metric} is **{bot_val[dim]}** with {bot_val[metric]:,.2f}. Here are the bottom records."
        chart = px.bar(grouped, x=dim, y=metric, title=f"Bottom {dim}s by {metric}", color=dim,
                      color_discrete_sequence=px.colors.qualitative.Sunset)
        
    elif intent == "trend":
        # Sort by dimension assuming it's time-based
        grouped = grouped.sort_values(by=dim)
        summary_text = f"Here's a look at the historical timeline of {metric} across different {dim}s."
        chart = px.line(grouped, x=dim, y=metric, title=f"{metric} Trend over {dim}", markers=True,
                       line_shape="spline")
        chart.update_traces(line_color='#8b5cf6', line_width=3)
        
    else: # dist
        grouped = grouped.sort_values(by=metric, ascending=False).head(7)
        summary_text = f"Here is the comprehensive breakdown of {metric} distributed by {dim}."
        chart = px.pie(grouped, values=metric, names=dim, title=f"{metric} Breakdown by {dim}", hole=0.4,
                      color_discrete_sequence=px.colors.qualitative.Pastel)

    # Style the plotly chart for dark mode
    if chart:
        chart.update_layout(
            plot_bgcolor='rgba(0,0,0,0)',
            paper_bgcolor='rgba(0,0,0,0)',
            font_color='#f8fafc',
            title_font_color='#f8fafc',
            legend_title_font_color='#f8fafc',
            margin=dict(l=20, r=20, t=40, b=20)
        )
        if intent in ["top", "bottom", "trend"]:
            chart.update_xaxes(showgrid=False, color='#94a3b8')
            chart.update_yaxes(showgrid=True, gridcolor='rgba(255,255,255,0.05)', color='#94a3b8')

    return summary_text, chart

# --- Chat Input ---
if prompt := st.chat_input("Ask a question about your data..." if st.session_state.df is not None else "Please upload a dataset first...", disabled=(st.session_state.df is None)):
    
    # Store user msg
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    # Display user msg immediate
    with st.chat_message("user", avatar="👤"):
        st.markdown(prompt)

    # Generate bot response
    with st.chat_message("assistant", avatar="🐰"):
        with st.spinner("Analyzing data..."):
            time.sleep(0.8) # Magic moment delay
            
            response_text, chart = process_query(
                prompt, 
                st.session_state.df, 
                st.session_state.dimensions, 
                st.session_state.metrics
            )
            
            st.markdown(response_text)
            if chart:
                st.plotly_chart(chart, use_container_width=True)
            
            # Store bot msg
            msg_data = {"role": "assistant", "content": response_text}
            if chart:
                msg_data["chart"] = chart
            st.session_state.messages.append(msg_data)
