import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

# --- Page Configuration ---
st.set_page_config(
    page_title="TDB Calculator",
    page_icon="📉",
    layout="wide"
)

# --- Header & Intro ---
st.title("Targeted Depletion Benchmark (TDB)")
st.markdown("""
**A Constraint-Optimization Model for Labor Cessation (Deterministic v1 Baseline).**  
Based on the research by *Paul-Henry Paltmann* (Institute of Computer Science, University of Tartu).  
*Note: All monetary inputs and outputs are expressed in today's real purchasing power (inflation-adjusted).*
""")

# --- Disclaimer ---
st.warning("""
**Disclaimer:** This tool is for educational and research purposes only. 
It implements the constant-return deterministic baseline model (v1) and does not constitute financial advice. 
Actual investment returns are volatile; for the stochastic log-normal model ($W_{\\text{TDB}}^*$) and historical backtests, see the companion v2 paper and GitHub repository in the sidebar.
""")

# --- Sidebar: User Inputs ---
with st.sidebar:
    st.markdown(
        "📄 **Research Papers & Code**\n"
        "- [Stochastic TDB Paper (v2, SSRN 6556206)](https://dx.doi.org/10.2139/ssrn.6556206)\n"
        "- [Deterministic Note (v1, SSRN 6260638)](https://dx.doi.org/10.2139/ssrn.6260638)\n"
        "- [Stochastic Simulation Repo (GitHub)](https://github.com/Paul-HenryP/Targeted-Depletion-Benchmark)"
    )
    st.divider()

    st.header("1. Profile Parameters")
    current_age = st.number_input(
        "Current Age", min_value=20, max_value=80, value=25,
        help="Your current age, marking the start of Phase 1 (Accumulation)."
    )
    ret_min = int(current_age) + 1
    ret_default = max(ret_min, 60)
    retirement_age = st.number_input(
        "Target Retirement Age", min_value=ret_min, max_value=99, value=min(ret_default, 99),
        help="The age you plan to stop working and begin drawing down your portfolio (Start of Phase 3)."
    )
    death_min = int(retirement_age) + 1
    death_default = max(death_min, 100)
    death_age = st.number_input(
        "Target Depletion Age", min_value=death_min, max_value=120, value=min(death_default, 120),
        help="The target horizon over which your core retirement annuity depletes, paired with a Deferred Income Annuity (Longevity Insurance) for tail-life risk."
    )

    st.header("2. Financials")
    annual_spend = st.number_input(
        "Annual Retirement Spend (€)", min_value=10000, max_value=1000000, value=40000, step=1000,
        help="Desired yearly spending in retirement, in today's real purchasing power."
    )
    current_portfolio = st.number_input(
        "Current Portfolio Balance (€)", min_value=0, max_value=5000000, value=0, step=1000,
        help="Capital currently invested. The model computes the time required to bridge the gap to your Coast target."
    )
    current_savings_rate = st.number_input(
        "Current Annual Savings (€)", min_value=0, max_value=500000, value=15000, step=500,
        help="Annual real savings contribution used to estimate years of labor remaining until the TDB threshold."
    )

    st.header("3. Market Assumptions (Real)")
    r_coast = st.slider(
        "Coast Growth Rate (%)", min_value=1.0, max_value=12.0, value=7.0,
        help="Expected constant real return during Accumulation & Coasting."
    ) / 100.0
    r_retire = st.slider(
        "Decumulation Growth Rate (%)", min_value=1.0, max_value=10.0, value=4.0,
        help="Expected constant real return during retirement decumulation."
    ) / 100.0

    st.header("4. Risk Controls")
    safety_buffer = st.slider(
        "Safety Buffer (λ)", min_value=1.0, max_value=1.5, value=1.1,
        help="Multiplier (e.g., 1.10 = 10% buffer) added to the retirement annuity against adverse return sequences."
    )
    longevity_insurance = st.number_input(
        "Longevity Insurance (€)", min_value=0, max_value=200000, value=50000, step=1000,
        help="Lump-sum cost of a Deferred Income Annuity purchased at retirement to cover living beyond Target Depletion Age."
    )

# --- Core Logic ---
n_years_retirement = death_age - retirement_age
annuity_factor = (1.0 - (1.0 + r_retire) ** (-n_years_retirement)) / r_retire
w_ret_needed = (annual_spend * annuity_factor * safety_buffer) + longevity_insurance

years_to_coast = retirement_age - current_age
w_tdb_today = w_ret_needed / ((1.0 + r_coast) ** years_to_coast)

w_trad_ret = annual_spend / 0.04
w_trad_today = w_trad_ret / ((1.0 + r_coast) ** years_to_coast)


def calc_years_to_target(target_today: float, current_bal: float, savings_rate: float, r: float) -> float:
    """Exact years needed to intercept a target compounding at rate r."""
    gap = target_today - current_bal
    if gap <= 0:
        return 0.0
    if savings_rate <= 0 or (gap * r / savings_rate) >= 1.0:
        return np.inf
    return float(-np.log(1.0 - (gap * r / savings_rate)) / np.log(1.0 + r))


years_to_tdb = calc_years_to_target(w_tdb_today, current_portfolio, current_savings_rate, r_coast)
years_to_trad = calc_years_to_target(w_trad_today, current_portfolio, current_savings_rate, r_coast)

tdb_reachable = years_to_tdb <= years_to_coast
trad_reachable = years_to_trad <= years_to_coast

life_energy_value = "0.0 Years"
time_context_msg = ""

if current_savings_rate == 0:
    if current_portfolio >= w_tdb_today:
        time_context_msg = "You have already reached the TDB Coast threshold today."
    else:
        time_context_msg = "Input an annual savings rate > €0 to calculate time to target."
elif not tdb_reachable:
    time_context_msg = "Your current savings rate cannot reach the TDB Coast target before retirement age."
elif w_tdb_today >= w_trad_today:
    time_context_msg = "Your TDB parameters are so conservative that they exceed the traditional 4% rule target."
elif not trad_reachable:
    saved_min = max(0.0, years_to_coast - years_to_tdb)
    life_energy_value = f"{saved_min:.1f}+ Years"
    time_context_msg = (
        f"You reach TDB in {years_to_tdb:.1f} yrs, whereas the 4% rule target is unreachable before age {retirement_age} at this savings rate."
    )
else:
    saved_yrs = max(0.0, years_to_trad - years_to_tdb)
    life_energy_value = f"{saved_yrs:.1f} Years"
    if 0 < saved_yrs < 3.0:
        time_context_msg = "A long retirement horizon plus safety buffers causes TDB to converge closely with the 4% rule."
    else:
        time_context_msg = "Years of mandatory savings labor avoided compared to the 4% rule."

age_tdb_hit = min(retirement_age, current_age + int(np.ceil(years_to_tdb))) if tdb_reachable else retirement_age
age_trad_hit = min(retirement_age, current_age + int(np.ceil(years_to_trad))) if trad_reachable else retirement_age

# --- Metrics Display ---
st.divider()
col1, col2, col3 = st.columns(3)

with col1:
    tdb_delta = (
        f"{years_to_tdb:.1f} Yrs to Goal" if tdb_reachable
        else f"Unreachable before age {retirement_age}"
    )
    st.metric(
        label="Your TDB Baseline (Today)",
        value=f"€{w_tdb_today:,.0f}",
        delta=tdb_delta,
        delta_color="off"
    )
    st.caption("Capital needed **today** to Coast + fund finite retirement & DIA.")

with col2:
    diff_today = w_trad_today - w_tdb_today
    if diff_today >= 0:
        trad_delta = f"+€{diff_today:,.0f} (Extra Cost)"
        trad_delta_color = "inverse"
    else:
        trad_delta = f"-€{abs(diff_today):,.0f} (Lower than TDB)"
        trad_delta_color = "normal"

    st.metric(
        label="Traditional Baseline (Today)",
        value=f"€{w_trad_today:,.0f}",
        delta=trad_delta,
        delta_color=trad_delta_color
    )
    st.caption("Capital needed today for 4% Rule (25x spending).")

with col3:
    st.metric(label="Life Energy Saved", value=life_energy_value)
    st.caption(time_context_msg)

st.divider()

colA, colB = st.columns(2)
with colA:
    with st.expander("⏱️ What are the 3 Lifecycle Phases?"):
        st.write("""
1. **Phase 1: Accumulation.** You actively save until your portfolio intercepts the compounding Coast target curve.
2. **Phase 2: Coasting.** You stop adding new retirement savings and let existing capital compound until retirement.
3. **Phase 3: Decumulation.** At retirement, the Longevity Insurance premium (DIA) is paid upfront, and the remaining capital funds consumption until Target Depletion Age (any residual at the end reflects the unused safety buffer $\\lambda$ under constant returns).
        """)
with colB:
    with st.expander("ℹ️ What is the traditional 4% Rule?"):
        st.write("""
The **4% Rule** (Bengen, 1994) targets **25x annual expenses** to sustain withdrawals across severe historical sequences. When evaluated deterministically at a 4% real return, this behaves like a perpetuity that preserves principal indefinitely rather than depleting capital over a finite horizon.
        """)

# --- Simulation for Charting ---
ages = list(range(current_age, death_age + 1))
tdb_path, trad_path, oversaver_path = [], [], []
bal_tdb = bal_trad = bal_oversaver = float(current_portfolio)

for age in ages:
    # Deduct DIA purchase upfront upon entering retirement for TDB strategy
    if age == retirement_age and longevity_insurance > 0:
        bal_tdb = max(0.0, bal_tdb - longevity_insurance)

    tdb_path.append(bal_tdb)
    trad_path.append(bal_trad)
    oversaver_path.append(bal_oversaver)

    years_left = max(0, retirement_age - age)
    target_tdb_now = w_ret_needed / ((1.0 + r_coast) ** years_left)
    target_trad_now = w_trad_ret / ((1.0 + r_coast) ** years_left)

    if age < retirement_age:
        bal_tdb = bal_tdb * (1.0 + r_coast) if bal_tdb >= target_tdb_now else (bal_tdb * (1.0 + r_coast)) + current_savings_rate
        bal_trad = bal_trad * (1.0 + r_coast) if bal_trad >= target_trad_now else (bal_trad * (1.0 + r_coast)) + current_savings_rate
        bal_oversaver = (bal_oversaver * (1.0 + r_coast)) + current_savings_rate
    else:
        bal_tdb = (bal_tdb * (1.0 + r_retire)) - annual_spend
        bal_trad = (bal_trad * (1.0 + r_retire)) - annual_spend
        bal_oversaver = (bal_oversaver * (1.0 + r_retire)) - annual_spend

chart_df = pd.DataFrame({
    "Age": ages,
    "TDB Strategy (Optimal)": tdb_path,
    "Traditional Strategy (4% Rule)": trad_path,
    "Continued Saving (Overshoot)": oversaver_path
})

# --- Plotly Visualization ---
st.subheader("Simulated Lifecycle Trajectory from Today")

fig = go.Figure()

fig.add_trace(go.Scatter(
    x=chart_df["Age"], y=chart_df["TDB Strategy (Optimal)"],
    mode="lines", name="TDB Strategy (Optimal)", line=dict(color="#1f77b4", width=3)
))
fig.add_trace(go.Scatter(
    x=chart_df["Age"], y=chart_df["Continued Saving (Overshoot)"],
    mode="lines", name="Continued Saving (Overshoot)", line=dict(color="#2ca02c", width=3, dash="dot")
))
fig.add_trace(go.Scatter(
    x=chart_df["Age"], y=chart_df["Traditional Strategy (4% Rule)"],
    mode="lines", name="Traditional Strategy (4% Rule)", line=dict(color="#d62728", width=3)
))

if tdb_reachable and age_tdb_hit < retirement_age:
    fig.add_trace(go.Scatter(
        x=[None], y=[None], mode="lines", name="TDB Goal Reached (Stop Saving)",
        line=dict(color="#1f77b4", width=2, dash="dash")
    ))
    fig.add_vline(x=age_tdb_hit, line_width=2, line_dash="dash", line_color="#1f77b4")

if trad_reachable and age_trad_hit < retirement_age and age_trad_hit != age_tdb_hit:
    fig.add_trace(go.Scatter(
        x=[None], y=[None], mode="lines", name="4% Rule Goal Reached",
        line=dict(color="#d62728", width=2, dash="dash")
    ))
    fig.add_vline(x=age_trad_hit, line_width=2, line_dash="dash", line_color="#d62728")

fig.add_vrect(
    x0=current_age, x1=age_tdb_hit,
    fillcolor="lightgreen", opacity=0.15, layer="below", line_width=0,
    annotation_text="Phase 1: Accumulation", annotation_position="top left",
    annotation_font_size=12, annotation_font_color="green"
)

if age_tdb_hit < retirement_age:
    fig.add_vrect(
        x0=age_tdb_hit, x1=retirement_age,
        fillcolor="lightblue", opacity=0.15, layer="below", line_width=0,
        annotation_text="Phase 2: Coasting", annotation_position="top left",
        annotation_font_size=12, annotation_font_color="blue"
    )

fig.add_vrect(
    x0=retirement_age, x1=death_age,
    fillcolor="lightcoral", opacity=0.15, layer="below", line_width=0,
    annotation_text="Phase 3: Decumulation", annotation_position="top right",
    annotation_font_size=12, annotation_font_color="red"
)

fig.update_layout(
    xaxis_title="Age",
    yaxis_title="Portfolio Value (€)",
    hovermode="x unified",
    legend=dict(
        orientation="h",
        yanchor="bottom", y=1.06,
        xanchor="center", x=0.5
    ),
    margin=dict(l=0, r=0, t=70, b=0)
)

st.plotly_chart(fig, use_container_width=True)

with st.expander("📝 How to interpret this chart"):
    st.write("""
1. **Blue Line (TDB Strategy):** You save in the green zone until hitting the dashed blue line, coast to retirement, purchase the Longevity Insurance annuity upfront at retirement (visible as the small step down), and draw down over retirement. Any leftover balance at depletion age represents the unused safety buffer ($\\lambda > 1$) under constant returns.
2. **Red Line (Traditional 4% Rule):** Requires saving longer (dashed red line) to preserve principal indefinitely at a 4% return.
3. **Green Dotted Line (Continued Saving):** Shows the capital overshoot from continuing to save all the way to retirement instead of entering Phase 2.
    """)

st.divider()

with st.expander("💡 Why does TDB only save me 1-2 years? (The TDB 'Sweet Spot')"):
    st.markdown("""
If you are in your 20s and planning an early retirement, you might notice "Life Energy Saved" is only 1–2 years. The math did not fail—two compounding mechanics drive this result:

### 1. The Annuity Trap (Very Long Retirement)
If you retire at 40 and plan to live to 100, your portfolio must fund **60 years** of withdrawals. At a 4% real return, a 60-year annuity factor (22.62x) is close to a perpetuity (25.00x). Once you add a safety buffer ($\\lambda = 1.10$) and longevity insurance, TDB converges toward the 4% rule.

### 2. The Discount Trap (Long Coasting Horizon)
Even a €190,000 gap at age 65 shrinks dramatically when discounted back 35–40 years at 7% real growth, requiring only about one extra year of saving to bridge today.

### The TDB Sweet Spot: Mid-Career Professionals
TDB has its largest practical impact for mid-career savers (ages 40–55) with a shorter Coasting window and standard 25–30 year retirement horizon.

**Verifiable Example (Try These Exact Inputs in the Sidebar):**
- **Profile:** Age 45, Retire at 65, Deplete at 95 | Spend: €40,000/yr | Current Portfolio: €150,000 | Annual Savings: €10,000/yr (default 7% / 4%, $\\lambda = 1.10$, Insurance €50,000).
- **TDB Baseline Today:** €209,539 (reached in **8.0 years**, at age 53).
- **Traditional 4% Baseline Today:** €258,419 (**unreachable before age 65** at €10,000/yr—would require 21.0 years).
- **Life Energy Saved:** **12.0+ Years** of mandatory retirement saving avoided.
    """)
