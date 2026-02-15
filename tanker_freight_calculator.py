"""
VLCC Freight Economics Calculator
Production-ready Streamlit app for crude oil tanker freight analysis
Supports VLCC, Suezmax, and Aframax vessel classes
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from typing import Dict, Tuple
import numpy as np

# ============================================================================
# CALCULATION FUNCTIONS
# ============================================================================

def calculate_freight(ws: float, flat_rate: float, cargo_qty: float) -> float:
    """
    Calculate total freight revenue
    
    Args:
        ws: Worldscale rate
        flat_rate: WS flat rate in USD/MT
        cargo_qty: Cargo quantity in MT
    
    Returns:
        Freight in USD
    """
    return ws * flat_rate * cargo_qty / 100


def calculate_voyage_days(
    laden_distance: float,
    ballast_distance: float,
    laden_speed: float,
    ballast_speed: float,
    load_days: float,
    discharge_days: float
) -> Dict[str, float]:
    """
    Calculate voyage time breakdown
    
    Returns:
        Dictionary with laden_days, ballast_days, port_days, total_days
    """
    laden_days = laden_distance / laden_speed / 24
    ballast_days = ballast_distance / ballast_speed / 24
    port_days = load_days + discharge_days
    total_days = laden_days + ballast_days + port_days
    
    return {
        'laden_days': laden_days,
        'ballast_days': ballast_days,
        'port_days': port_days,
        'total_days': total_days
    }


def calculate_bunker_cost(
    laden_days: float,
    ballast_days: float,
    port_days: float,
    laden_consumption: float,
    ballast_consumption: float,
    port_consumption: float,
    vlsfo_price: float,
    mgo_price: float,
    mgo_days: float = 0.5  # Default MGO usage for port ops
) -> Dict[str, float]:
    """
    Calculate total bunker costs
    
    Returns:
        Dictionary with consumption breakdown and total cost
    """
    # VLSFO consumption
    laden_vlsfo = laden_days * laden_consumption
    ballast_vlsfo = ballast_days * ballast_consumption
    port_vlsfo = (port_days - mgo_days) * port_consumption
    
    # MGO consumption (assume partial port usage)
    port_mgo = mgo_days * port_consumption
    
    total_vlsfo = laden_vlsfo + ballast_vlsfo + port_vlsfo
    total_mgo = port_mgo
    
    vlsfo_cost = total_vlsfo * vlsfo_price
    mgo_cost = total_mgo * mgo_price
    total_cost = vlsfo_cost + mgo_cost
    
    return {
        'laden_vlsfo_mt': laden_vlsfo,
        'ballast_vlsfo_mt': ballast_vlsfo,
        'port_vlsfo_mt': port_vlsfo,
        'port_mgo_mt': port_mgo,
        'total_vlsfo_mt': total_vlsfo,
        'total_mgo_mt': total_mgo,
        'vlsfo_cost': vlsfo_cost,
        'mgo_cost': mgo_cost,
        'total_bunker_cost': total_cost
    }


def calculate_commissions(freight: float, broker_comm: float, address_comm: float) -> float:
    """Calculate total commission costs"""
    return freight * (broker_comm + address_comm) / 100


def calculate_voyage_result(
    freight: float,
    bunker_cost: float,
    port_costs: float,
    canal_costs: float,
    war_risk: float,
    commissions: float,
    other_costs: float = 0
) -> Dict[str, float]:
    """
    Calculate net voyage result
    
    Returns:
        Dictionary with cost breakdown and net result
    """
    total_costs = bunker_cost + port_costs + canal_costs + war_risk + commissions + other_costs
    net_result = freight - total_costs
    
    return {
        'freight': freight,
        'bunker_cost': bunker_cost,
        'port_costs': port_costs,
        'canal_costs': canal_costs,
        'war_risk': war_risk,
        'commissions': commissions,
        'other_costs': other_costs,
        'total_costs': total_costs,
        'net_result': net_result
    }


def calculate_tce(net_result: float, total_days: float, daily_opex: float = 0) -> float:
    """
    Calculate Time Charter Equivalent (TCE)
    
    Args:
        net_result: Net voyage result in USD
        total_days: Total voyage days
        daily_opex: Daily OPEX (deducted for owner mode)
    
    Returns:
        TCE in USD per day
    """
    return (net_result - (daily_opex * total_days)) / total_days


def calculate_breakeven_ws(
    flat_rate: float,
    cargo_qty: float,
    total_costs: float,
    target_tce: float,
    total_days: float,
    commissions_pct: float
) -> float:
    """
    Solve for breakeven WS rate
    
    Target: (Freight - Costs) / Days = Target TCE
    Freight = WS × Flat Rate × Cargo / 100
    Commission = Freight × comm_pct / 100
    
    Solving: WS × Flat × Cargo / 100 × (1 - comm_pct/100) - Other Costs = Target TCE × Days
    """
    target_net = target_tce * total_days
    commission_factor = 1 - (commissions_pct / 100)
    
    # Other costs exclude commissions (since they depend on WS)
    # We need to back out commissions from total_costs
    # This is approximate; for exact solution we'd need to iterate
    
    breakeven_ws = ((target_net + total_costs) / (flat_rate * cargo_qty / 100)) / commission_factor * 100
    
    return breakeven_ws


def generate_ws_sensitivity(
    base_ws: float,
    flat_rate: float,
    cargo_qty: float,
    total_days: float,
    base_costs: float,  # Costs excluding commissions
    broker_comm: float,
    address_comm: float,
    daily_opex: float = 0,
    ws_range: int = 20,
    step: int = 5
) -> pd.DataFrame:
    """
    Generate WS sensitivity analysis
    
    Returns:
        DataFrame with WS, Freight, Net Result, TCE columns
    """
    ws_values = np.arange(base_ws - ws_range, base_ws + ws_range + step, step)
    
    results = []
    for ws in ws_values:
        freight = calculate_freight(ws, flat_rate, cargo_qty)
        commissions = calculate_commissions(freight, broker_comm, address_comm)
        total_costs = base_costs + commissions
        net_result = freight - total_costs
        tce = calculate_tce(net_result, total_days, daily_opex)
        
        results.append({
            'WS': ws,
            'Freight_USD': freight,
            'Total_Cost': total_costs,
            'Net_Result': net_result,
            'TCE_per_day': tce
        })
    
    return pd.DataFrame(results)


# ============================================================================
# STREAMLIT APP
# ============================================================================

def main():
    st.set_page_config(
        page_title="VLCC Freight Calculator",
        page_icon="🚢",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    # Title and description
    st.title("🚢 Crude Oil Tanker Freight Calculator")
    st.markdown("**Professional voyage economics tool for VLCC / Suezmax / Aframax**")
    st.markdown("---")
    
    # ========================================================================
    # SIDEBAR INPUTS
    # ========================================================================
    
    with st.sidebar:
        st.header("⚙️ Voyage Inputs")
        
        # Vessel mode toggle
        st.subheader("Operating Mode")
        vessel_mode = st.radio(
            "Select Mode:",
            ["Owner (Spot)", "TC-In Vessel"],
            help="Owner mode: Calculate TCE against OPEX. TC-In: Calculate TCE against daily hire."
        )
        
        st.markdown("---")
        
        # Quick presets
        st.subheader("Quick Presets")
        preset = st.selectbox(
            "Load preset route:",
            ["Custom", "AG-China (VLCC)", "WAF-China (VLCC)", "USG-China (VLCC)", 
             "MEG-Japan (VLCC)", "BSea-Med (Aframax)"]
        )
        
        # Preset configurations
        presets = {
            "AG-China (VLCC)": {
                'load_port': 'Ras Tanura',
                'discharge_port': 'Ningbo',
                'laden_distance': 6200,
                'ballast_distance': 6200,
                'cargo_qty': 270000,
                'flat_rate': 3.75
            },
            "WAF-China (VLCC)": {
                'load_port': 'Forcados',
                'discharge_port': 'Ningbo',
                'laden_distance': 11500,
                'ballast_distance': 11500,
                'cargo_qty': 270000,
                'flat_rate': 3.75
            },
            "USG-China (VLCC)": {
                'load_port': 'Houston',
                'discharge_port': 'Ningbo',
                'laden_distance': 13500,
                'ballast_distance': 13500,
                'cargo_qty': 270000,
                'flat_rate': 3.75
            },
            "MEG-Japan (VLCC)": {
                'load_port': 'Ras Tanura',
                'discharge_port': 'Yokohama',
                'laden_distance': 6800,
                'ballast_distance': 6800,
                'cargo_qty': 270000,
                'flat_rate': 3.75
            },
            "BSea-Med (Aframax)": {
                'load_port': 'Novorossiysk',
                'discharge_port': 'Augusta',
                'laden_distance': 950,
                'ballast_distance': 950,
                'cargo_qty': 80000,
                'flat_rate': 11.25
            }
        }
        
        if preset != "Custom":
            preset_data = presets[preset]
        else:
            preset_data = None
        
        st.markdown("---")
        
        # Voyage Details
        st.subheader("📍 Voyage Details")
        
        load_port = st.text_input(
            "Load Port",
            value=preset_data['load_port'] if preset_data else "Ras Tanura"
        )
        discharge_port = st.text_input(
            "Discharge Port",
            value=preset_data['discharge_port'] if preset_data else "Ningbo"
        )
        
        col1, col2 = st.columns(2)
        with col1:
            laden_distance = st.number_input(
                "Laden Distance (nm)",
                value=preset_data['laden_distance'] if preset_data else 6200,
                step=100
            )
        with col2:
            ballast_distance = st.number_input(
                "Ballast Distance (nm)",
                value=preset_data['ballast_distance'] if preset_data else 6200,
                step=100
            )
        
        cargo_qty = st.number_input(
            "Cargo Quantity (MT)",
            value=preset_data['cargo_qty'] if preset_data else 270000,
            step=10000
        )
        
        col1, col2 = st.columns(2)
        with col1:
            ws_rate = st.number_input(
                "WS Rate",
                value=50.0,
                step=5.0,
                format="%.2f"
            )
        with col2:
            flat_rate = st.number_input(
                "WS Flat Rate (USD/MT)",
                value=preset_data['flat_rate'] if preset_data else 3.75,
                step=0.25,
                format="%.2f"
            )
        
        st.markdown("---")
        
        # Vessel Performance
        st.subheader("⚡ Vessel Performance")
        
        col1, col2 = st.columns(2)
        with col1:
            laden_speed = st.number_input("Laden Speed (kts)", value=13.5, step=0.5)
            laden_consumption = st.number_input("Laden Cons. (MT/day)", value=65.0, step=5.0)
        with col2:
            ballast_speed = st.number_input("Ballast Speed (kts)", value=14.5, step=0.5)
            ballast_consumption = st.number_input("Ballast Cons. (MT/day)", value=55.0, step=5.0)
        
        port_consumption = st.number_input("Port Consumption (MT/day)", value=5.0, step=1.0)
        
        st.markdown("---")
        
        # Time Assumptions
        st.subheader("⏱️ Time Assumptions")
        
        col1, col2 = st.columns(2)
        with col1:
            load_days = st.number_input("Load Port Days", value=2.0, step=0.5)
        with col2:
            discharge_days = st.number_input("Discharge Port Days", value=2.0, step=0.5)
        
        st.markdown("---")
        
        # Bunker Prices
        st.subheader("⛽ Bunker Prices")
        
        col1, col2 = st.columns(2)
        with col1:
            vlsfo_price = st.number_input("VLSFO (USD/MT)", value=550.0, step=10.0)
        with col2:
            mgo_price = st.number_input("MGO (USD/MT)", value=700.0, step=10.0)
        
        st.markdown("---")
        
        # Costs
        st.subheader("💰 Voyage Costs")
        
        port_costs = st.number_input("Port Costs (USD)", value=250000, step=10000)
        canal_costs = st.number_input("Canal Costs (USD)", value=0, step=10000)
        war_risk = st.number_input("War Risk (USD)", value=0, step=5000)
        other_costs = st.number_input("Other Costs (USD)", value=0, step=5000)
        
        col1, col2 = st.columns(2)
        with col1:
            broker_comm = st.number_input("Broker Comm. (%)", value=1.25, step=0.25)
        with col2:
            address_comm = st.number_input("Address Comm. (%)", value=1.25, step=0.25)
        
        st.markdown("---")
        
        # Operating Costs
        st.subheader("🏢 Operating Costs")
        
        daily_opex = st.number_input(
            "Daily OPEX (USD/day)",
            value=12000 if vessel_mode == "Owner (Spot)" else 0,
            step=1000,
            help="Owner mode: OPEX deducted from TCE. TC-In mode: Set to 0."
        )
        
        if vessel_mode == "TC-In Vessel":
            daily_hire = st.number_input(
                "Daily TC Hire (USD/day)",
                value=40000,
                step=1000,
                help="Target hire for breakeven calculation"
            )
        else:
            daily_hire = st.number_input(
                "Target TCE (USD/day)",
                value=40000,
                step=1000,
                help="Target TCE for breakeven WS calculation"
            )
    
    # ========================================================================
    # MAIN PAGE CALCULATIONS
    # ========================================================================
    
    # Calculate voyage economics
    freight = calculate_freight(ws_rate, flat_rate, cargo_qty)
    
    voyage_days = calculate_voyage_days(
        laden_distance, ballast_distance,
        laden_speed, ballast_speed,
        load_days, discharge_days
    )
    
    bunker_breakdown = calculate_bunker_cost(
        voyage_days['laden_days'],
        voyage_days['ballast_days'],
        voyage_days['port_days'],
        laden_consumption,
        ballast_consumption,
        port_consumption,
        vlsfo_price,
        mgo_price
    )
    
    commissions = calculate_commissions(freight, broker_comm, address_comm)
    
    voyage_result = calculate_voyage_result(
        freight,
        bunker_breakdown['total_bunker_cost'],
        port_costs,
        canal_costs,
        war_risk,
        commissions,
        other_costs
    )
    
    tce = calculate_tce(
        voyage_result['net_result'],
        voyage_days['total_days'],
        daily_opex
    )
    
    # Base costs for breakeven (excluding commissions which depend on WS)
    base_costs = (bunker_breakdown['total_bunker_cost'] + port_costs + 
                  canal_costs + war_risk + other_costs + 
                  (daily_opex * voyage_days['total_days']))
    
    breakeven_ws = calculate_breakeven_ws(
        flat_rate,
        cargo_qty,
        base_costs,
        daily_hire,
        voyage_days['total_days'],
        broker_comm + address_comm
    )
    
    # ========================================================================
    # DISPLAY RESULTS
    # ========================================================================
    
    # Summary metrics
    st.header("📊 Voyage Summary")
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            label="💵 Freight",
            value=f"${freight:,.0f}",
            delta=None
        )
    
    with col2:
        st.metric(
            label="💸 Total Cost",
            value=f"${voyage_result['total_costs']:,.0f}",
            delta=None
        )
    
    with col3:
        st.metric(
            label="💰 Net Result",
            value=f"${voyage_result['net_result']:,.0f}",
            delta=f"{voyage_result['net_result']/freight*100:.1f}% margin"
        )
    
    with col4:
        tce_color = "normal" if tce >= daily_hire else "inverse"
        st.metric(
            label="⚡ TCE (USD/day)",
            value=f"${tce:,.0f}",
            delta=f"${tce - daily_hire:+,.0f} vs target"
        )
    
    with col5:
        st.metric(
            label="🎯 Breakeven WS",
            value=f"{breakeven_ws:.2f}",
            delta=f"{ws_rate - breakeven_ws:+.2f} vs agreed"
        )
    
    st.markdown("---")
    
    # Detailed breakdown
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("⏱️ Time Breakdown")
        time_df = pd.DataFrame({
            'Component': ['Laden Sea Days', 'Ballast Sea Days', 'Port Days', 'Total Voyage Days'],
            'Days': [
                voyage_days['laden_days'],
                voyage_days['ballast_days'],
                voyage_days['port_days'],
                voyage_days['total_days']
            ]
        })
        st.dataframe(time_df.style.format({'Days': '{:.2f}'}), use_container_width=True, hide_index=True)
        
        # Time breakdown chart
        fig_time = go.Figure(data=[go.Pie(
            labels=['Laden Sea Days', 'Ballast Sea Days', 'Port Days'],
            values=[
                voyage_days['laden_days'],
                voyage_days['ballast_days'],
                voyage_days['port_days']
            ],
            hole=0.4,
            marker_colors=['#FF6B6B', '#4ECDC4', '#45B7D1']
        )])
        fig_time.update_layout(
            title="Voyage Time Distribution",
            height=300,
            showlegend=True
        )
        st.plotly_chart(fig_time, use_container_width=True)
    
    with col2:
        st.subheader("⛽ Bunker Breakdown")
        bunker_df = pd.DataFrame({
            'Component': [
                'Laden VLSFO',
                'Ballast VLSFO',
                'Port VLSFO',
                'Port MGO',
                'Total Consumption'
            ],
            'MT': [
                bunker_breakdown['laden_vlsfo_mt'],
                bunker_breakdown['ballast_vlsfo_mt'],
                bunker_breakdown['port_vlsfo_mt'],
                bunker_breakdown['port_mgo_mt'],
                bunker_breakdown['total_vlsfo_mt'] + bunker_breakdown['total_mgo_mt']
            ],
            'Cost (USD)': [
                bunker_breakdown['laden_vlsfo_mt'] * vlsfo_price,
                bunker_breakdown['ballast_vlsfo_mt'] * vlsfo_price,
                bunker_breakdown['port_vlsfo_mt'] * vlsfo_price,
                bunker_breakdown['port_mgo_mt'] * mgo_price,
                bunker_breakdown['total_bunker_cost']
            ]
        })
        st.dataframe(
            bunker_df.style.format({'MT': '{:.2f}', 'Cost (USD)': '${:,.0f}'}),
            use_container_width=True,
            hide_index=True
        )
        
        # Bunker cost chart
        fig_bunker = go.Figure(data=[go.Bar(
            x=['Laden', 'Ballast', 'Port VLSFO', 'Port MGO'],
            y=[
                bunker_breakdown['laden_vlsfo_mt'] * vlsfo_price,
                bunker_breakdown['ballast_vlsfo_mt'] * vlsfo_price,
                bunker_breakdown['port_vlsfo_mt'] * vlsfo_price,
                bunker_breakdown['port_mgo_mt'] * mgo_price
            ],
            marker_color=['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4']
        )])
        fig_bunker.update_layout(
            title="Bunker Cost Distribution",
            yaxis_title="Cost (USD)",
            height=300,
            showlegend=False
        )
        st.plotly_chart(fig_bunker, use_container_width=True)
    
    st.markdown("---")
    
    # Cost waterfall
    st.subheader("💸 Cost Breakdown")
    
    cost_items = pd.DataFrame({
        'Item': [
            'Freight Revenue',
            'Bunker Cost',
            'Port Costs',
            'Canal Costs',
            'War Risk',
            'Commissions',
            'Other Costs',
            'Daily OPEX',
            'Net Result'
        ],
        'Amount (USD)': [
            freight,
            -bunker_breakdown['total_bunker_cost'],
            -port_costs,
            -canal_costs,
            -war_risk,
            -commissions,
            -other_costs,
            -(daily_opex * voyage_days['total_days']),
            voyage_result['net_result'] - (daily_opex * voyage_days['total_days'])
        ]
    })
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Waterfall chart
        fig_waterfall = go.Figure(go.Waterfall(
            orientation="v",
            measure=["relative", "relative", "relative", "relative", "relative", 
                    "relative", "relative", "relative", "total"],
            x=cost_items['Item'],
            y=cost_items['Amount (USD)'],
            connector={"line": {"color": "rgb(63, 63, 63)"}},
            increasing={"marker": {"color": "#2ECC71"}},
            decreasing={"marker": {"color": "#E74C3C"}},
            totals={"marker": {"color": "#3498DB"}}
        ))
        fig_waterfall.update_layout(
            title="Voyage P&L Waterfall",
            yaxis_title="USD",
            height=400,
            showlegend=False
        )
        st.plotly_chart(fig_waterfall, use_container_width=True)
    
    with col2:
        st.dataframe(
            cost_items.style.format({'Amount (USD)': '${:,.0f}'}),
            use_container_width=True,
            hide_index=True,
            height=400
        )
    
    st.markdown("---")
    
    # WS Sensitivity Analysis
    st.subheader("📈 WS Sensitivity Analysis")
    
    sensitivity_df = generate_ws_sensitivity(
        ws_rate,
        flat_rate,
        cargo_qty,
        voyage_days['total_days'],
        base_costs,
        broker_comm,
        address_comm,
        daily_opex,
        ws_range=20,
        step=5
    )
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Sensitivity chart
        fig_sensitivity = go.Figure()
        
        # TCE line
        fig_sensitivity.add_trace(go.Scatter(
            x=sensitivity_df['WS'],
            y=sensitivity_df['TCE_per_day'],
            mode='lines+markers',
            name='TCE',
            line=dict(color='#3498DB', width=3),
            marker=dict(size=8)
        ))
        
        # Target hire line
        fig_sensitivity.add_trace(go.Scatter(
            x=[sensitivity_df['WS'].min(), sensitivity_df['WS'].max()],
            y=[daily_hire, daily_hire],
            mode='lines',
            name=f'Target ({daily_hire:,.0f})',
            line=dict(color='#E74C3C', width=2, dash='dash')
        ))
        
        # Current WS marker
        current_tce = sensitivity_df[sensitivity_df['WS'] == ws_rate]['TCE_per_day'].values[0]
        fig_sensitivity.add_trace(go.Scatter(
            x=[ws_rate],
            y=[current_tce],
            mode='markers',
            name=f'Agreed WS {ws_rate}',
            marker=dict(size=15, color='#2ECC71', symbol='star')
        ))
        
        fig_sensitivity.update_layout(
            title=f"TCE vs Worldscale Rate ({load_port} - {discharge_port})",
            xaxis_title="Worldscale Rate",
            yaxis_title="TCE (USD/day)",
            height=450,
            hovermode='x unified',
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        
        st.plotly_chart(fig_sensitivity, use_container_width=True)
    
    with col2:
        # Format and display sensitivity table
        st.markdown("**Sensitivity Table**")
        display_df = sensitivity_df.copy()
        display_df['Freight_USD'] = display_df['Freight_USD'].apply(lambda x: f"${x:,.0f}")
        display_df['Net_Result'] = display_df['Net_Result'].apply(lambda x: f"${x:,.0f}")
        display_df['TCE_per_day'] = display_df['TCE_per_day'].apply(lambda x: f"${x:,.0f}")
        
        # Highlight current WS
        def highlight_current_ws(row):
            if row['WS'] == ws_rate:
                return ['background-color: #d4edda'] * len(row)
            elif row['WS'] == breakeven_ws or abs(row['WS'] - breakeven_ws) < 2.5:
                return ['background-color: #fff3cd'] * len(row)
            return [''] * len(row)
        
        st.dataframe(
            display_df.style.apply(highlight_current_ws, axis=1),
            use_container_width=True,
            hide_index=True,
            height=450
        )
    
    st.markdown("---")
    
    # Export section
    st.subheader("📤 Export Results")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Summary export
        summary_export = pd.DataFrame({
            'Metric': [
                'Route',
                'Cargo (MT)',
                'WS Rate',
                'Freight (USD)',
                'Total Cost (USD)',
                'Net Result (USD)',
                'Voyage Days',
                'TCE (USD/day)',
                'Breakeven WS'
            ],
            'Value': [
                f"{load_port} - {discharge_port}",
                f"{cargo_qty:,.0f}",
                f"{ws_rate:.2f}",
                f"${freight:,.0f}",
                f"${voyage_result['total_costs']:,.0f}",
                f"${voyage_result['net_result']:,.0f}",
                f"{voyage_days['total_days']:.2f}",
                f"${tce:,.0f}",
                f"{breakeven_ws:.2f}"
            ]
        })
        
        csv_summary = summary_export.to_csv(index=False)
        st.download_button(
            label="📄 Download Summary",
            data=csv_summary,
            file_name=f"voyage_summary_{load_port}_{discharge_port}.csv",
            mime="text/csv"
        )
    
    with col2:
        # Sensitivity export
        csv_sensitivity = sensitivity_df.to_csv(index=False)
        st.download_button(
            label="📊 Download Sensitivity",
            data=csv_sensitivity,
            file_name=f"ws_sensitivity_{load_port}_{discharge_port}.csv",
            mime="text/csv"
        )
    
    with col3:
        # Full breakdown export
        full_breakdown = pd.DataFrame({
            'Category': ['Voyage', '', '', '', 'Time', '', '', '', 'Bunkers', '', '', '', 
                        'Costs', '', '', '', '', ''],
            'Item': [
                'Load Port', 'Discharge Port', 'Cargo (MT)', 'WS Rate',
                'Laden Days', 'Ballast Days', 'Port Days', 'Total Days',
                'VLSFO (MT)', 'MGO (MT)', 'VLSFO Cost', 'MGO Cost',
                'Port Costs', 'Canal Costs', 'War Risk', 'Commissions', 'OPEX', 'Total'
            ],
            'Value': [
                load_port, discharge_port, cargo_qty, ws_rate,
                f"{voyage_days['laden_days']:.2f}",
                f"{voyage_days['ballast_days']:.2f}",
                f"{voyage_days['port_days']:.2f}",
                f"{voyage_days['total_days']:.2f}",
                f"{bunker_breakdown['total_vlsfo_mt']:.2f}",
                f"{bunker_breakdown['total_mgo_mt']:.2f}",
                f"${bunker_breakdown['vlsfo_cost']:,.0f}",
                f"${bunker_breakdown['mgo_cost']:,.0f}",
                f"${port_costs:,.0f}",
                f"${canal_costs:,.0f}",
                f"${war_risk:,.0f}",
                f"${commissions:,.0f}",
                f"${daily_opex * voyage_days['total_days']:,.0f}",
                f"${voyage_result['total_costs']:,.0f}"
            ]
        })
        
        csv_full = full_breakdown.to_csv(index=False)
        st.download_button(
            label="📋 Download Full Breakdown",
            data=csv_full,
            file_name=f"full_breakdown_{load_port}_{discharge_port}.csv",
            mime="text/csv"
        )
    
    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: #7f8c8d; padding: 20px;'>
            <p><strong>VLCC Freight Calculator v1.0</strong></p>
            <p>Professional tanker freight economics analysis tool</p>
            <p style='font-size: 0.9em;'>⚠️ For commercial analysis only. Results are estimates based on input assumptions.</p>
        </div>
        """,
        unsafe_allow_html=True
    )


if __name__ == "__main__":
    main()
