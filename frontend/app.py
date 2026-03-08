import streamlit as st
import pandas as pd
import json
import time
import os

st.set_page_config(page_title="AI Traffic Management Dashboard", layout="wide", page_icon="🚦")

st.title("🚦 AI Traffic Management Dashboard")
st.markdown("Real-time monitoring of vehicle densities and dynamic traffic light phases using YOLOv8 & SUMO.")

metrics_file = os.path.join(os.path.dirname(__file__), "..", "metrics.json")

# Initialize session state for charts
if "history" not in st.session_state:
    st.session_state.history = pd.DataFrame(columns=["step", "North", "South", "East", "West", "NS_Total", "EW_Total"])

# Sidebar for Camera Feed
st.sidebar.title("📷 Live Camera Feed")
camera_placeholder = st.sidebar.empty()

# Placeholder for real-time updates
placeholder = st.empty()

# Function to read metrics safely
def load_metrics():
    try:
        with open(metrics_file, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

# Loop to update UI continuously
while True:
    data = load_metrics()
    
    if data:
        step = data.get("step", 0)
        densities = data.get("densities", {})
        ns_total = data.get("ns_traffic", 0)
        ew_total = data.get("ew_traffic", 0)
        phase = data.get("current_phase", "Unknown")
        
        # Append to history
        new_row = {
            "step": step,
            "North": densities.get("North", 0),
            "South": densities.get("South", 0),
            "East": densities.get("East", 0),
            "West": densities.get("West", 0),
            "NS_Total": ns_total,
            "EW_Total": ew_total
        }
        
        df = st.session_state.history
        # Update only if it's a new step
        if len(df) == 0 or df.iloc[-1]["step"] != step:
            df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
            # Keep the last 100 steps
            if len(df) > 100:
                df = df.iloc[-100:]
            st.session_state.history = df
            
        with placeholder.container():
            # Make UI larger via CSS injection
            st.markdown("""
                <style>
                div[data-testid="metric-container"] {
                    background-color: #2e303d;
                    border-radius: 10px;
                    padding: 15px;
                    box-shadow: 2px 2px 10px rgba(0,0,0,0.5);
                }
                div[data-testid="metric-container"] > div {
                    font-size: 1.5rem !important;
                }
                div[data-testid="metric-container"] label {
                    font-size: 1.2rem !important;
                }
                .traffic-light-box {
                    background-color: #1e1e1e;
                    padding: 20px;
                    border-radius: 15px;
                    text-align: center;
                    border: 2px solid #555;
                    font-size: 1.5rem;
                }
                .timer-text {
                    font-family: monospace;
                    color: #00ffff;
                    font-size: 1.8rem;
                    font-weight: bold;
                }
                </style>
            """, unsafe_allow_html=True)
            
            siren_active = data.get("siren_active", False)
            visual_spotted = data.get("visual_emergency_spotted", False)
            
            # --- Status Header & Overrides ---
            st.markdown("### 🎙️ Sensor Status")
            colA, colB = st.columns(2)
            with colA:
                if visual_spotted:
                    st.success("📷 Emergency Vehicle Detected (Visual)", icon="✅")
                else:
                    st.info("📷 No Emergency Vehicle Detected (Visual)")
            with colB:
                if siren_active:
                    st.success("🔊 Siren Active (Audio FFT)", icon="✅")
                else:
                    st.info("🔇 No Siren Detected (Audio)")
                    
            emergency_override = data.get("emergency_override")
            if emergency_override:
                st.error(f"🚨 **DUAL VERIFICATION CONFIRMED: EMERGENCY VEHICLE IN {emergency_override.upper()} LANE!** FORCING SIGNALS TO GREEN.", icon="🚨")
            
            # --- Visual Traffic Lights & Timers ---
            st.markdown("### 🚥 Traffic Signals & Timers")
            tl_cols = st.columns(4)
            
            p_idx = data.get("current_phase_index", 0)
            time_sec = int(data.get("time_remaining_sec", 0))
            
            # Formatted timer string
            timer_str = f"⏳ <span class='timer-text'>{time_sec}s</span>" 
            
            # Default state (Red with no active timer shown for red lights simplifies the UI, but we'll show it for all)
            ns_color, ew_color = "🔴", "🔴"
            ns_timer, ew_timer = "", ""
            
            if p_idx == 0:
                ns_color = "🟢"
                ns_timer = timer_str
            elif p_idx == 1:
                ns_color = "🟡"
                ns_timer = timer_str
            elif p_idx == 2:
                ew_color = "🟢"
                ew_timer = timer_str
            elif p_idx == 3:
                ew_color = "🟡"
                ew_timer = timer_str
                
            # If emergency override is active, override the timer display
            if emergency_override:
                 ns_timer = "🚨" if p_idx in [0, 1] else ""
                 ew_timer = "🚨" if p_idx in [2, 3] else ""
                
            # Render visually with HTML boxes for larger UI
            tl_cols[0].markdown(f"<div class='traffic-light-box'><b>North</b><br/>{ns_color} {ns_timer}</div>", unsafe_allow_html=True)
            tl_cols[1].markdown(f"<div class='traffic-light-box'><b>South</b><br/>{ns_color} {ns_timer}</div>", unsafe_allow_html=True)
            tl_cols[2].markdown(f"<div class='traffic-light-box'><b>East</b><br/>{ew_color} {ew_timer}</div>", unsafe_allow_html=True)
            tl_cols[3].markdown(f"<div class='traffic-light-box'><b>West</b><br/>{ew_color} {ew_timer}</div>", unsafe_allow_html=True)
            
            st.markdown("<br/>", unsafe_allow_html=True)
            # -----------------------------
                
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric(label="Simulation Step", value=step)
            with col2:
                st.metric(label="Current Status / Phase", value=phase)
            with col3:
                # Status based on traffic
                status = "Prioritizing N/S Axis" if ns_total > ew_total else "Prioritizing E/W Axis"
                if ns_total == ew_total:
                    status = "Balanced Traffic Flow"
                st.metric(label="AI Dynamic Decision", value=status)
                
            st.markdown("### 📊 Real-Time Lane Densities")
            col_n, col_s, col_e, col_w = st.columns(4)
            col_n.metric("North Lane (Vehicles)", new_row["North"])
            col_s.metric("South Lane (Vehicles)", new_row["South"])
            col_e.metric("East Lane (Vehicles)", new_row["East"])
            col_w.metric("West Lane (Vehicles)", new_row["West"])
            
            col_chart1, col_chart2 = st.columns(2)
            
            with col_chart1:
                st.markdown("#### 📈 Individual Lane Traffic Trend")
                st.line_chart(st.session_state.history.set_index("step")[["North", "South", "East", "West"]], height=300)
                
            with col_chart2:
                st.markdown("#### 🔄 Axis Comparison (N/S vs E/W)")
                st.bar_chart(st.session_state.history.set_index("step")[["NS_Total", "EW_Total"]], height=300)
    else:
        with placeholder.container():
            st.warning("Awaiting simulation data... Please ensure the TraCI backend controller is running.")
            
    # Update camera feed in sidebar
    img_path = os.path.join(os.path.dirname(__file__), "latest_frame.jpg")
    if os.path.exists(img_path):
        try:
            camera_placeholder.image(img_path, caption="YOLOv8 Detection", width="stretch")
        except Exception:
            pass # Ignore read errors if the file is currently being written to
    else:
        camera_placeholder.info("Waiting for camera feed...")
            
    time.sleep(1) # Dashboard Refresh rate
