"""
UT Austin CAEE Hackathon
Complete-Mix Activated Sludge (CSTR) Aeration Tank Design Dashboard
BOD Removal Only — No Nitrification
Based on Metcalf & Eddy (5th ed.) Tables 8-10, 8-14, 7-8, and Table E-1 logic
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import io
import base64
from copy import deepcopy

# ─────────────────────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Activated Sludge Design — UT Austin CAEE",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# GLOSSARY / TOOLTIP DICTIONARY
# ─────────────────────────────────────────────────────────────────────────────
GLOSSARY = {
    "Q":         "Influent flow rate (m³/d or MGD) — volumetric flow of raw wastewater entering the system.",
    "BOD":       "Biochemical Oxygen Demand (mg/L) — oxygen required to biologically oxidize organic matter over 5 days (BOD₅).",
    "COD":       "Chemical Oxygen Demand (mg/L) — total oxygen equivalent of all oxidizable matter; includes both biodegradable and inert fractions.",
    "VSS":       "Volatile Suspended Solids (mg/L) — organic fraction of suspended solids in the influent; proxy for influent biomass.",
    "TSS":       "Total Suspended Solids (mg/L) — all suspended solids (organic + inorganic) in the influent.",
    "sBOD":      "Soluble BOD (mg/L) — BOD in the filtered (soluble) fraction of the influent.",
    "sCOD":      "Soluble COD (mg/L) — COD in the filtered fraction; includes soluble biodegradable and non-biodegradable organics.",
    "T":         "Wastewater temperature (°C) — used to adjust kinetic rate constants and oxygen saturation values.",
    "SRT":       "Solids Retention Time (d) — average time biosolids remain in the reactor; a key design parameter controlling treatment efficiency.",
    "MLSS":      "Mixed Liquor Suspended Solids (mg/L) — total suspended solids concentration maintained in the aeration basin.",
    "MLVSS":     "Mixed Liquor Volatile Suspended Solids (mg/L) — volatile (organic) fraction of MLSS; represents active biomass.",
    "DO":        "Dissolved Oxygen (mg/L) — oxygen concentration maintained in the aeration basin; typically 2–4 mg/L for aerobic treatment.",
    "Basin Depth":"Water depth in the aeration basin (m); affects tank volume calculation and diffuser submergence.",
    "P_b":       "Barometric pressure at the plant site (atm); used for oxygen saturation correction and SOTR/AOTR calculations.",
    "bCOD":      "Biodegradable COD (mg/L) — fraction of COD that can be biologically oxidized; includes soluble and particulate biodegradable fractions.",
    "nbCOD":     "Non-biodegradable COD (mg/L) — COD fraction that is not biologically oxidized; passes through the system unchanged.",
    "nbsCOD_e":  "Non-biodegradable soluble COD in the effluent (mg/L) — soluble inert COD that exits with the effluent.",
    "nbpCOD":    "Non-biodegradable particulate COD (mg/L) — inert particulate COD; contributes to effluent TSS.",
    "nbVSS":     "Non-biodegradable VSS (mg/L) — inert volatile suspended solids from the influent that accumulate in the system.",
    "iTSS":      "Inorganic TSS (mg/L) — inorganic suspended solids in the influent (iTSS = TSS − VSS); accumulates in sludge.",
    "bCOD/BOD":  "Ratio of biodegradable COD to BOD₅; typically ~1.6 for domestic wastewater (from COD test and BOD test relationship).",
    "sCOD/TCOD": "Ratio of soluble COD to total COD; used to split influent COD into soluble and particulate fractions.",
    "sBOD/TBOD": "Ratio of soluble BOD to total BOD; used to determine soluble fraction of influent BOD.",
    "VSS/COD":   "Ratio of VSS to biodegradable COD for converting VSS to COD units (g COD/g VSS); typically ~1.42.",
    "μmax":      "Maximum specific growth rate (d⁻¹) of heterotrophic bacteria at the design temperature; from Metcalf & Eddy Table 8-14.",
    "bH":        "Endogenous decay coefficient (d⁻¹) for heterotrophic biomass; temperature-dependent; from Table 8-14.",
    "YH":        "Heterotrophic yield coefficient (g VSS/g bCOD) — biomass produced per unit of bCOD consumed.",
    "fd":        "Fraction of biodegradable cell mass remaining after endogenous decay; typically 0.15 (dimensionless).",
    "Ks":        "Half-saturation constant for substrate (mg/L bCOD); concentration at which µ = µmax/2.",
    "S":         "Effluent soluble substrate (mg/L bCOD) — residual biodegradable COD leaving the reactor; computed from SRT and kinetics.",
    "P_x,Bio":   "Net daily biological sludge production (kg VSS/d) — new active biomass plus cell debris generated per day.",
    "P_x,VSS":   "Total daily VSS production (kg/d) — includes biological VSS plus influent non-biodegradable VSS.",
    "P_x,TSS":   "Total daily TSS production (kg/d) — includes VSS plus inorganic solids; used to size sludge handling.",
    "MLVSS mass":"Total mass of volatile suspended solids in the aeration basin (kg); used to compute basin volume.",
    "MLSS mass": "Total mass of suspended solids in the aeration basin (kg); used to compute basin volume.",
    "VSS/TSS":   "Ratio of volatile to total suspended solids in the sludge; used to convert between VSS and TSS inventories.",
    "V":         "Aeration basin volume (m³); computed from MLSS mass and target MLSS concentration.",
    "t":         "Hydraulic detention time (HRT) (h); V / Q — average time water resides in the reactor.",
    "F/M":       "Food-to-Microorganism ratio (g bCOD/g MLVSS·d); organic loading per unit biomass; key performance metric.",
    "BOD loading":"Volumetric BOD loading rate (kg BOD/m³·d); BOD mass applied per unit basin volume.",
    "Ro":        "Actual oxygen uptake rate (kg O₂/d); accounting for oxygen demand for both carbonaceous removal and endogenous decay.",
    "SOTR":      "Standard Oxygen Transfer Rate (kg O₂/d or kg/h); oxygen transfer capacity of the aeration system under standard conditions (20°C, clean water, zero DO, 1 atm).",
    "α":         "Alpha factor (dimensionless) — ratio of oxygen transfer in process water to clean water; accounts for surfactants and contaminants (typical 0.4–0.8).",
    "β":         "Beta factor (dimensionless) — ratio of oxygen saturation in process water to clean water; typically ~0.95–0.99.",
    "F":         "Fouling/diffuser factor (dimensionless) — accounts for reduction in O₂ transfer due to diffuser aging/fouling; typically 0.65–0.9.",
    "E":         "Oxygen transfer efficiency of diffusers (fraction, e.g. 0.25–0.35 for fine-bubble); fraction of O₂ in air actually transferred to water.",
    "Df":        "Diffuser depth submergence (m) — depth from water surface to diffuser; affects pressure and transfer efficiency.",
    "de":        "Effective saturation depth (m) — fraction of diffuser depth contributing to oxygen saturation; often ≈ Df × 0.4.",
    "L:W":       "Length-to-Width ratio of the aeration basin; default 2:1 for rectangular tanks.",
    "SOTR/AOTR": "Standard vs Actual Oxygen Transfer Rate; SOTR is under standard conditions; AOTR is field conditions.",
    "C*":        "Oxygen saturation concentration (mg/L) at process temperature and elevation; from Table E-1 or empirical formula.",
    "C_s,T":     "Oxygen saturation at process temperature T (mg/L) at standard pressure.",
    "Pw":        "Partial pressure of oxygen in air at diffuser depth (atm); accounts for submergence and elevation.",
    "θ":         "Arrhenius temperature correction coefficient (dimensionless) — adjusts kinetic rate constants for temperature; typically 1.04–1.08.",
    "Air flowrate":"Volumetric airflow required to deliver the needed SOTR (m³/min or cfm).",
    "nbsCOD":    "Non-biodegradable soluble COD in the influent; passes through as effluent soluble inert COD.",
}

def tip(label: str) -> str:
    """Return a label with tooltip if available in GLOSSARY."""
    desc = GLOSSARY.get(label, "")
    if desc:
        return f"{label} ℹ️"
    return label

def help_text(key: str) -> str:
    return GLOSSARY.get(key, "")

# ─────────────────────────────────────────────────────────────────────────────
# UNIT CONVERSION HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def m3_to_mgl(v):   return v * 264.172e-6        # m³/d → MGD
def m3_to_ft3(v):   return v * 35.3147
def m_to_ft(v):     return v * 3.28084
def kg_to_lb(v):    return v * 2.20462
def m3min_to_cfm(v):return v * 35.3147
def kgd_to_lbhr(v): return v / 24 * 2.20462
def mgd_to_m3d(v):  return v / 264.172e-6

def fmt_dual(primary_val, primary_unit, secondary_val, secondary_unit, decimals=2):
    """Return HTML string with primary and secondary unit display."""
    p = f"{primary_val:,.{decimals}f} {primary_unit}"
    s = f"({secondary_val:,.{decimals}f} {secondary_unit})"
    return p, s

# ─────────────────────────────────────────────────────────────────────────────
# OXYGEN SATURATION — TABLE E-1 / EMPIRICAL
# ─────────────────────────────────────────────────────────────────────────────
# Cs at standard pressure (DO_sat_table, mg/L) vs temperature (°C)
# Source: Metcalf & Eddy Table E-1 and APHA Standard Methods
_T_SAT = [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,
          21,22,23,24,25,26,27,28,29,30,31,32,33,34,35]
_C_SAT = [14.62,14.22,13.83,13.46,13.11,12.77,12.45,12.14,11.84,11.56,
          11.29,11.03,10.78,10.54,10.31,10.08,9.87,9.66,9.47,9.28,9.09,
          8.91,8.74,8.58,8.40,8.26,8.11,7.99,7.83,7.69,7.56,7.42,7.30,
          7.18,7.07,6.95]

def c_sat_standard(T_C: float) -> float:
    """Oxygen saturation (mg/L) at temperature T_C (°C) at 1 atm, clean water."""
    T_C = max(0.0, min(35.0, T_C))
    return float(np.interp(T_C, _T_SAT, _C_SAT))

def c_sat_field(T_C: float, P_b: float, de: float, beta: float = 1.0) -> float:
    """
    Field oxygen saturation (mg/L) corrected for temperature, pressure, and diffuser depth.
    Uses the 'mid-depth pressure' correction per Metcalf & Eddy.
    C_inf = beta * C_s,T * (P_b + de/10.33) / 1.0
    where P_b in atm, de in m, 10.33 m H2O per atm.
    """
    C_sT = c_sat_standard(T_C)
    # Partial pressure correction: P_mid = P_b + de/(10.33 m/atm)
    P_mid = P_b + de / 10.33
    return beta * C_sT * P_mid  # relative to 1 atm

# ─────────────────────────────────────────────────────────────────────────────
# TEMPERATURE-CORRECTION HELPERS (Arrhenius)
# ─────────────────────────────────────────────────────────────────────────────
def theta_correct(value_20: float, T: float, theta: float) -> float:
    """Arrhenius correction: k_T = k_20 * theta^(T-20)"""
    return value_20 * (theta ** (T - 20.0))

# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 CALCULATIONS — Wastewater Characteristics
# ─────────────────────────────────────────────────────────────────────────────
def calc_step1(inp: dict, s1: dict) -> dict:
    """
    inp: sidebar influent values
    s1: step 1 assumed parameters
    Returns dict of process and output values
    """
    Q     = inp["Q"]        # m³/d
    BOD   = inp["BOD"]      # mg/L
    COD   = inp["COD"]      # mg/L
    VSS_i = inp["VSS"]      # mg/L
    TSS_i = inp["TSS"]      # mg/L

    # ── Assumed fractions (from s1) ──
    bCOD_BOD_ratio   = s1["bCOD_BOD_ratio"]    # g bCOD / g BOD₅
    VSS_COD_ratio    = s1["VSS_COD_ratio"]      # g COD / g VSS  (≈1.42)
    nbsCOD_fraction  = s1["nbsCOD_fraction"]    # nbsCOD / sCOD
    fd_step1         = s1["fd_step1"]           # inert fraction of influent VSS that is non-biodegradable
    sCOD_COD_ratio   = s1.get("sCOD_COD_ratio", 0.38)  # sCOD / COD ratio
    sBOD_BOD_ratio   = s1.get("sBOD_BOD_ratio", 0.50)  # sBOD / BOD ratio

    # ── Process Parameters ──
    bCOD   = bCOD_BOD_ratio * BOD              # mg/L  biodegradable COD
    nbCOD  = COD - bCOD                         # mg/L  non-biodegradable COD
    # Use sCOD/COD ratio to determine soluble COD portion
    sCOD_calc = sCOD_COD_ratio * COD           # mg/L calculated soluble COD
    nbsCOD = nbsCOD_fraction * sCOD_calc       # mg/L non-biodegradable soluble COD
    nbsCOD_e = nbsCOD                           # effluent non-biodeg soluble COD ≈ influent (passes through)
    nbpCOD = nbCOD - nbsCOD                     # mg/L non-biodegradable particulate COD

    # ── Output Parameters ──
    iTSS  = TSS_i - VSS_i                       # mg/L  inorganic TSS
    nbVSS = fd_step1 * VSS_i                    # mg/L  non-biodegradable VSS

    return {
        # process
        "bCOD":      bCOD,
        "nbCOD":     nbCOD,
        "nbsCOD":    nbsCOD,
        "nbsCOD_e":  nbsCOD_e,
        "nbpCOD":    nbpCOD,
        "VSS_COD_eq": VSS_COD_ratio * VSS_i,   # COD-equivalent of influent VSS
        # output
        "iTSS":      iTSS,
        "nbVSS":     nbVSS,
        "bCOD_out":  bCOD,
    }

# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 CALCULATIONS — Biomass Production
# ─────────────────────────────────────────────────────────────────────────────
def calc_step2(inp: dict, s1_out: dict, s2: dict) -> dict:
    """
    inp: sidebar influent values
    s1_out: outputs from step 1
    s2: step 2 assumed parameters
    """
    Q    = inp["Q"]
    SRT  = inp["SRT"]
    T    = inp["T"]

    bCOD = s1_out["bCOD"]

    # ── Assumed kinetic parameters (at 20°C; corrected to T) ──
    mu_max_20 = s2["mu_max_20"]   # d⁻¹
    bH_20     = s2["bH_20"]       # d⁻¹
    YH        = s2["YH"]          # g VSS/g bCOD
    fd        = s2["fd"]          # dimensionless cell debris fraction
    Ks        = s2["Ks"]          # mg/L bCOD
    theta_mu  = s2["theta_mu"]    # Arrhenius for μmax
    theta_b   = s2["theta_b"]     # Arrhenius for bH

    # ── Temperature-corrected kinetics ──
    mu_max_T = theta_correct(mu_max_20, T, theta_mu)
    bH_T     = theta_correct(bH_20,     T, theta_b)

    # ── Net specific growth rate (μ_net) and effluent substrate S ──
    # From steady-state CSTR mass balance:
    # 1/SRT = (μmax * S)/(Ks + S) − bH
    # Solving for S:
    # S = Ks * (1 + bH*SRT) / (SRT*(μmax − bH) − 1)
    denom = SRT * (mu_max_T - bH_T) - 1.0
    if denom <= 0:
        S = bCOD  # degenerate; SRT too short
    else:
        S = Ks * (1 + bH_T * SRT) / denom
    S = max(0.0, min(S, bCOD))

    bCOD_removed = bCOD - S   # mg/L

    # ── Net biomass production (P_x,Bio) ──
    # P_x,Bio [kg VSS/d] = Q[m³/d] * {YH*(bCOD_removed)/1000 / (1 + bH_T*SRT)
    #                                  + fd*bH_T*YH*(bCOD_removed)*SRT/1000 / (1+bH_T*SRT)}
    # Combined Metcalf & Eddy form (Eq. 8-20):
    # P_x,Bio = Q * YH*(S0-S) / [(1+bH*SRT)*1000]  +  Q * fd*bH*YH*(S0-S)*SRT / [(1+bH*SRT)*1000]
    term1 = Q * YH * bCOD_removed / ((1 + bH_T * SRT) * 1000.0)
    term2 = Q * fd * bH_T * YH * bCOD_removed * SRT / ((1 + bH_T * SRT) * 1000.0)
    P_x_Bio = term1 + term2   # kg VSS/d  (active + debris)

    # Active heterotroph production only (for O2 demand in step 5)
    P_x_active = term1        # kg VSS/d active heterotrophs

    return {
        # process
        "mu_max_T":     mu_max_T,
        "bH_T":         bH_T,
        "bCOD_removed": bCOD_removed,
        "S":            S,
        "term1":        term1,
        "term2":        term2,
        # output
        "P_x_Bio":      P_x_Bio,
        "P_x_active":   P_x_active,
        "S_out":        S,
    }

# ─────────────────────────────────────────────────────────────────────────────
# STEP 3 CALCULATIONS — Determine Mass of Sludge
# ─────────────────────────────────────────────────────────────────────────────
def calc_step3(inp: dict, s1_out: dict, s2_out: dict, s3: dict) -> dict:
    Q    = inp["Q"]
    SRT  = inp["SRT"]
    VSS_i = inp["VSS"]
    TSS_i = inp["TSS"]

    P_x_Bio = s2_out["P_x_Bio"]
    nbVSS   = s1_out["nbVSS"]
    iTSS    = s1_out["iTSS"]

    VSS_TSS_ratio = s3["VSS_TSS_ratio"]  # assumed ratio in sludge

    # ── Total VSS production ──
    # nbVSS from influent that accumulates (per day SRT is mass balance):
    # P_x,nbVSS = Q * nbVSS / 1000  (kg/d)
    P_x_nbVSS = Q * nbVSS / 1000.0   # kg/d

    # iTSS from influent
    P_x_iTSS  = Q * iTSS / 1000.0    # kg/d

    P_x_VSS = P_x_Bio + P_x_nbVSS   # kg VSS/d  total VSS wasting

    # TSS production using VSS/TSS ratio from assumed
    P_x_TSS = P_x_VSS / VSS_TSS_ratio  # kg TSS/d

    # ── Mass of sludge in basin (from SRT definition) ──
    # Mass_MLVSS = P_x_VSS * SRT
    # Mass_MLSS  = P_x_TSS * SRT
    mass_MLVSS = P_x_VSS * SRT   # kg VSS in basin
    mass_MLSS  = P_x_TSS * SRT   # kg TSS in basin

    return {
        # process
        "P_x_nbVSS":  P_x_nbVSS,
        "P_x_iTSS":   P_x_iTSS,
        "P_x_VSS":    P_x_VSS,
        # output
        "P_x_TSS":    P_x_TSS,
        "mass_MLVSS": mass_MLVSS,
        "mass_MLSS":  mass_MLSS,
    }

# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 CALCULATIONS — Volume and Key Design Parameters
# ─────────────────────────────────────────────────────────────────────────────
def calc_step4(inp: dict, s1_out: dict, s2_out: dict, s3_out: dict, s4: dict) -> dict:
    Q     = inp["Q"]
    BOD   = inp["BOD"]
    MLSS  = inp["MLSS"]

    mass_MLSS  = s3_out["mass_MLSS"]
    mass_MLVSS = s3_out["mass_MLVSS"]
    bCOD       = s1_out["bCOD"]
    S          = s2_out["S"]

    # ── Volume ──
    # V = mass_MLSS / (MLSS_conc / 1000)   [m³]
    V = mass_MLSS / (MLSS / 1000.0)   # m³

    # ── HRT ──
    t_d = V / Q          # days
    t_h = t_d * 24.0     # hours

    # ── MLVSS concentration ──
    MLVSS_conc = mass_MLVSS * 1000.0 / V   # mg/L

    # ── VSS/TSS fraction ──
    fVSS = MLVSS_conc / MLSS

    # ── F/M ratio ──
    # F/M = Q * bCOD / (V * MLVSS_conc)   [g bCOD / g MLVSS·d]
    FM = Q * bCOD / (V * MLVSS_conc) if MLVSS_conc > 0 else 0

    # ── BOD volumetric loading ──
    BOD_load = Q * BOD / (V * 1000.0)   # kg BOD/m³·d

    return {
        # process
        "MLVSS_conc": MLVSS_conc,
        "t_d":        t_d,
        # output
        "V":          V,
        "t_h":        t_h,
        "fVSS":       fVSS,
        "FM":         FM,
        "BOD_load":   BOD_load,
    }

# ─────────────────────────────────────────────────────────────────────────────
# STEP 5 CALCULATIONS — Diffuser / Aeration Sizing
# ─────────────────────────────────────────────────────────────────────────────
def calc_step5(inp: dict, s1_out: dict, s2_out: dict, s4_out: dict, s5: dict) -> dict:
    Q     = inp["Q"]
    T     = inp["T"]
    DO    = inp["DO"]
    P_b   = inp["P_b"]
    depth = inp["depth"]

    bCOD_removed = s2_out["bCOD_removed"]
    P_x_active   = s2_out["P_x_active"]
    bH_T         = s2_out["bH_T"]
    P_x_Bio      = s2_out["P_x_Bio"]
    SRT          = inp["SRT"]

    V    = s4_out["V"]

    # ── Assumed diffuser params ──
    alpha = s5["alpha"]
    beta  = s5["beta"]
    F     = s5["F"]
    E     = s5["E"]
    Df    = s5["Df"]
    de    = s5["de"]
    LW    = s5["LW"]
    YH    = inp.get("YH_ref", 0.45)  # fallback; pulled from s2 via caller

    # ── Oxygen Demand (Ro) ──
    # Ro = Q*(bCOD_removed)/1000 - 1.42*P_x_Bio
    # (1.42 g O2/g VSS for cell oxidation; Metcalf & Eddy Eq. 8-28)
    Ro = (Q * bCOD_removed / 1000.0) - (1.42 * P_x_Bio)   # kg O2/d
    Ro = max(0.0, Ro)

    # ── Oxygen saturation corrections ──
    C_sT  = c_sat_standard(T)           # mg/L at T, 1 atm
    C_s20 = c_sat_standard(20.0)        # mg/L at 20°C, 1 atm

    # Field saturation at diffuser mid-depth
    C_inf = c_sat_field(T, P_b, de, beta)  # mg/L corrected

    # ── SOTR (Standard Oxygen Transfer Rate) ──
    # SOTR = Ro / [ alpha*F*(beta*C_s20 - DO)/C_s20 * 1.024^(T-20) ]
    # Using the standard correction formula (Metcalf & Eddy Eq. 10-17 form):
    # SOTR = Ro * C_s20 / [ alpha*F*(C_inf - DO) * 1.024^(T-20) ]
    temp_corr = 1.024 ** (T - 20.0)
    DO_deficit = C_inf - DO
    if DO_deficit <= 0:
        DO_deficit = 0.01  # avoid divide-by-zero; flag elsewhere
    SOTR = Ro * C_s20 / (alpha * F * DO_deficit * temp_corr)  # kg O2/d

    # ── Air flowrate ──
    # Density of O2 in air: air is 23.2% O2 by mass
    # ρ_air ≈ 1.204 kg/m³ at 20°C
    # Q_air = SOTR / (E * ρ_air * 0.232)  [m³/d]
    rho_air = 1.204   # kg/m³
    f_O2    = 0.232   # mass fraction O2 in air
    Q_air_d = SOTR / (E * rho_air * f_O2)   # m³/d
    Q_air_min = Q_air_d / (24.0 * 60.0)      # m³/min

    # ── Tank Dimensions ──
    # V = L * W * depth_water  where L = LW * W
    # W = sqrt(V / (LW * depth))
    W = np.sqrt(V / (LW * depth))
    L = LW * W
    # Round to 2 decimal places for engineering output
    L = round(L, 2)
    W = round(W, 2)

    return {
        # process
        "C_sT":       C_sT,
        "C_s20":      C_s20,
        "C_inf":      C_inf,
        "temp_corr":  temp_corr,
        "DO_deficit": DO_deficit,
        "Ro":         Ro,
        # output
        "SOTR":       SOTR,
        "Q_air_min":  Q_air_min,
        "Q_air_d":    Q_air_d,
        "L":          L,
        "W":          W,
        "depth":      depth,
        "LW":         LW,
    }

# ─────────────────────────────────────────────────────────────────────────────
# 3D TANK VISUALIZER
# ─────────────────────────────────────────────────────────────────────────────
def build_tank_figure(L: float, W: float, H: float, n_bubbles: int = 40) -> go.Figure:
    """
    Build a 3D Plotly figure of a rectangular aeration basin.
    L = length (m), W = width (m), H = water depth (m)
    """
    fig = go.Figure()

    wall_color   = "rgba(40,40,40,0.8)"
    floor_color  = "rgba(60,60,60,0.9)"
    water_color  = "rgba(255,255,255,0.02)"
    bubble_color = "rgba(100,100,100,0.9)"
    diff_color   = "rgba(255,100,50,0.85)"

    # ── Water volume (filled box) ──
    # 8 vertices of the water block
    xw = [0,L,L,0,0,L,L,0]
    yw = [0,0,W,W,0,0,W,W]
    zw = [0,0,0,0,H,H,H,H]
    # 6 faces: each face = 2 triangles
    i_ = [0,0,1,1,2,2,3,3,4,4,5,5]
    j_ = [1,3,2,5,3,6,0,7,5,7,6,4]
    k_ = [2,2,5,6,6,7,7,4,6,4,7,0]  # rough cube triangulation

    # Use a simpler mesh for water
    fig.add_trace(go.Mesh3d(
        x=[0,L,L,0,0,L,L,0],
        y=[0,0,W,W,0,0,W,W],
        z=[0,0,0,0,H,H,H,H],
        i=[0,0,4,4,1,5,2,6,3,7,0,4],
        j=[1,3,5,7,2,6,3,7,0,4,4,0],
        k=[2,2,6,6,5,5,6,6,7,7,1,5],
        color="rgba(255,255,255,0.01)",
        name="Water Volume",
        showscale=False,
        hoverinfo="skip",
        flatshading=True,
        lighting=dict(ambient=0.8),
    ))

    # ── Tank floor ──
    fig.add_trace(go.Mesh3d(
        x=[0,L,L,0],
        y=[0,0,W,W],
        z=[0,0,0,0],
        i=[0],j=[1],k=[2],
        delaunayaxis='z',
        color=floor_color,
        name="Tank Floor",
        showscale=False,
        hoverinfo="skip",
    ))

    # ── Tank walls (4 sides, wireframe lines) ──
    wall_edges = [
        # bottom rectangle
        ([0,L],[0,0],[0,0]),([L,L],[0,W],[0,0]),([L,0],[W,W],[0,0]),([0,0],[W,0],[0,0]),
        # top rectangle
        ([0,L],[0,0],[H,H]),([L,L],[0,W],[H,H]),([L,0],[W,W],[H,H]),([0,0],[W,0],[H,H]),
        # vertical edges
        ([0,0],[0,0],[0,H]),([L,L],[0,0],[0,H]),([L,L],[W,W],[0,H]),([0,0],[W,W],[0,H]),
    ]
    for xe,ye,ze in wall_edges:
        fig.add_trace(go.Scatter3d(
            x=xe, y=ye, z=ze,
            mode='lines',
            line=dict(color='rgba(40,40,40,0.9)', width=5),
            showlegend=False,
            hoverinfo='skip',
        ))

    # ── Diffuser zone on floor (yellow strip) ──
    diff_margin_x = L * 0.1
    diff_margin_y = W * 0.1
    dx = [diff_margin_x, L-diff_margin_x, L-diff_margin_x, diff_margin_x]
    dy = [diff_margin_y, diff_margin_y,    W-diff_margin_y, W-diff_margin_y]
    dz = [0.02,          0.02,             0.02,            0.02]
    fig.add_trace(go.Mesh3d(
        x=dx, y=dy, z=dz,
        i=[0], j=[1], k=[2],
        delaunayaxis='z',
        color=diff_color,
        name="Diffuser Zone",
        showscale=False,
        hoverinfo="name",
    ))

    # ── Bubbles (random scatter rising from diffuser area) ──
    rng = np.random.default_rng(42)
    bx = rng.uniform(diff_margin_x, L-diff_margin_x, n_bubbles)
    by = rng.uniform(diff_margin_y, W-diff_margin_y, n_bubbles)
    bz = rng.uniform(0.05, H * 0.92, n_bubbles)
    bsize = rng.uniform(3, 7, n_bubbles)
    fig.add_trace(go.Scatter3d(
        x=bx, y=by, z=bz,
        mode='markers',
        marker=dict(
            size=bsize,
            color=bubble_color,
            symbol='circle',
            line=dict(color='rgba(80,80,80,0.8)', width=1),
        ),
        name="Air Bubbles",
        hoverinfo="skip",
    ))

    # ── Dimension annotations ──
    # Length arrow label
    fig.add_trace(go.Scatter3d(
        x=[L/2], y=[-W*0.18], z=[0],
        mode='text',
        text=[f"L = {L:.1f} m"],
        textfont=dict(size=11, color='#333'),
        showlegend=False, hoverinfo='skip',
    ))
    fig.add_trace(go.Scatter3d(
        x=[-L*0.18], y=[W/2], z=[0],
        mode='text',
        text=[f"W = {W:.1f} m"],
        textfont=dict(size=11, color='#333'),
        showlegend=False, hoverinfo='skip',
    ))
    fig.add_trace(go.Scatter3d(
        x=[-L*0.18], y=[-W*0.18], z=[H/2],
        mode='text',
        text=[f"H = {H:.1f} m"],
        textfont=dict(size=11, color='#333'),
        showlegend=False, hoverinfo='skip',
    ))

    # ── Layout ──
    fig.update_layout(
        scene=dict(
            xaxis=dict(title="Length (m)", showgrid=True, gridcolor='rgba(200,200,200,0.4)',
                       backgroundcolor='rgba(245,248,252,0.0)'),
            yaxis=dict(title="Width (m)", showgrid=True, gridcolor='rgba(200,200,200,0.4)',
                       backgroundcolor='rgba(245,248,252,0.0)'),
            zaxis=dict(title="Depth (m)", showgrid=True, gridcolor='rgba(200,200,200,0.4)',
                       backgroundcolor='rgba(245,248,252,0.0)'),
            aspectmode='data',
            bgcolor='rgba(245,248,252,0)',
            camera=dict(eye=dict(x=1.6, y=-1.6, z=1.0)),
        ),
        margin=dict(l=0, r=0, t=30, b=0),
        paper_bgcolor='rgba(245,248,252,0)',
        plot_bgcolor='rgba(245,248,252,0)',
        legend=dict(
            x=0.01, y=0.99,
            bgcolor='rgba(255,255,255,0.7)',
            bordercolor='rgba(180,180,180,0.5)',
            borderwidth=1,
            font=dict(size=10),
        ),
        title=dict(
            text="Aeration Basin — 3D View",
            font=dict(size=13, color="#333"),
            x=0.5,
        ),
    )
    return fig

# ─────────────────────────────────────────────────────────────────────────────
# EXCEL EXPORT
# ─────────────────────────────────────────────────────────────────────────────
def build_excel(inp, s1_a, s1_o, s2_a, s2_o, s3_a, s3_o, s4_a, s4_o, s5_a, s5_o) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine='openpyxl') as writer:

        def write_df(df, sheet, startrow=0):
            df.to_excel(writer, sheet_name=sheet, startrow=startrow, index=False)

        # Summary sheet
        summary_data = {
            "Parameter": ["Reactor Type","Volume V (m³)","Volume V (ft³)",
                          "HRT t (h)","MLSS (mg/L)","MLVSS (mg/L)",
                          "F/M (g bCOD/g MLVSS·d)","BOD Loading (kg/m³·d)",
                          "O₂ Demand Ro (kg/d)","SOTR (kg O₂/d)",
                          "Air Flowrate (m³/min)","Air Flowrate (cfm)",
                          "Tank L (m)","Tank W (m)","Tank Depth (m)",
                          "L:W Ratio","Basin DO (mg/L)","Note"],
            "Value":     ["CSTR",
                          f"{s4_o['V']:.2f}", f"{m3_to_ft3(s4_o['V']):.1f}",
                          f"{s4_o['t_h']:.2f}", f"{inp['MLSS']:.0f}", f"{s4_o['MLVSS_conc']:.0f}",
                          f"{s4_o['FM']:.3f}", f"{s4_o['BOD_load']:.4f}",
                          f"{s5_o['Ro']:.1f}", f"{s5_o['SOTR']:.1f}",
                          f"{s5_o['Q_air_min']:.2f}", f"{m3min_to_cfm(s5_o['Q_air_min']):.1f}",
                          f"{s5_o['L']:.2f}", f"{s5_o['W']:.2f}", f"{inp['depth']:.1f}",
                          f"{s5_o['LW']:.1f}", f"{inp['DO']:.1f}",
                          "BOD removal only — no nitrification"]
        }
        write_df(pd.DataFrame(summary_data), "Summary")

        # Influent sheet
        inf_data = {
            "Parameter": ["Q (m³/d)","BOD (mg/L)","COD (mg/L)","VSS (mg/L)",
                          "TSS (mg/L)","T (°C)","SRT (d)","MLSS (mg/L)","Basin DO (mg/L)","Depth (m)","P_b (atm)"],
            "Value":     [inp["Q"],inp["BOD"],inp["COD"],inp["VSS"],inp["TSS"],
                          inp["T"],inp["SRT"],inp["MLSS"],inp["DO"],inp["depth"],inp["P_b"]]
        }
        write_df(pd.DataFrame(inf_data), "Influent & Design Inputs")

        # Step sheets
        steps = [
            ("Step 1 - WW Characteristics",  s1_a, s1_o),
            ("Step 2 - Biomass Production",   s2_a, s2_o),
            ("Step 3 - Mass of Sludge",       s3_a, s3_o),
            ("Step 4 - Volume & Design",      s4_a, s4_o),
            ("Step 5 - Diffuser",             s5_a, s5_o),
        ]
        for sname, assumed, outputs in steps:
            rows = []
            rows.append({"Section":"Assumed Parameters","Parameter":"","Value":""})
            for k,v in assumed.items():
                rows.append({"Section":"","Parameter":k,"Value":f"{v:.4g}" if isinstance(v,(int,float)) else str(v)})
            rows.append({"Section":"Outputs","Parameter":"","Value":""})
            for k,v in outputs.items():
                rows.append({"Section":"","Parameter":k,"Value":f"{v:.4g}" if isinstance(v,(int,float)) else str(v)})
            write_df(pd.DataFrame(rows), sname[:31])

    buf.seek(0)
    return buf.read()

# ─────────────────────────────────────────────────────────────────────────────
# CHANGED-VALUE DETECTION (amber highlight logic)
# ─────────────────────────────────────────────────────────────────────────────
def init_prev_vals():
    if "prev_computed" not in st.session_state:
        st.session_state.prev_computed = {}

def is_changed(key: str, new_val) -> bool:
    prev = st.session_state.prev_computed.get(key)
    if prev is None:
        return False
    if isinstance(new_val, float):
        return abs(new_val - prev) > 1e-9
    return new_val != prev

def update_prev_vals(vals: dict):
    st.session_state.prev_computed.update(vals)

def amber_metric(label: str, val_str: str, sec_str: str = "", changed: bool = False, help: str = ""):
    """Render a metric row with optional amber highlight and tooltip."""
    bg = "#fff8e1" if changed else "transparent"
    border = "2px solid #FFA500" if changed else "1px solid #e0e0e0"
    st.markdown(
        f"""<div style="background:{bg};border:{border};border-radius:6px;
            padding:6px 10px;margin-bottom:4px;">
            <span style="font-size:0.78rem;color:#555;" title="{help}">{label}</span><br>
            <span style="font-size:1.05rem;color:#111;font-weight:600;">{val_str}</span>
            {"<span style='font-size:0.78rem;color:#888;margin-left:8px;'>"+sec_str+"</span>" if sec_str else ""}
        </div>""",
        unsafe_allow_html=True,
    )

# ─────────────────────────────────────────────────────────────────────────────
# GLOBAL CSS
# ─────────────────────────────────────────────────────────────────────────────
GLOBAL_CSS = """
<style>
    /* Sidebar */
    [data-testid="stSidebar"] { background: #f4f6f9; }
    [data-testid="stSidebar"] .stMarkdown h3 { color: #1a3c5e; font-size: 0.95rem; margin-bottom: 2px; }

    /* Main area */
    .main-title { font-size: 1.6rem; font-weight: 700; color: #1a3c5e; margin-bottom: 0; }
    .main-subtitle { font-size: 0.85rem; color: #666; margin-top: 2px; margin-bottom: 14px; }

    /* KPI card */
    .kpi-card { background: #f9fafb; border: 1px solid #dde3eb; border-radius: 8px;
                padding: 10px 14px; margin-bottom: 6px; }
    .kpi-label { font-size: 0.73rem; color: #666; text-transform: uppercase;
                 letter-spacing: 0.04em; margin-bottom: 1px; }
    .kpi-value { font-size: 1.1rem; font-weight: 700; color: #1a3c5e; }
    .kpi-secondary { font-size: 0.78rem; color: #999; }

    /* Step panel header */
    .step-label { font-size: 0.7rem; font-weight: 700; color: #888;
                  text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 2px; }
    .section-title { font-size: 0.82rem; font-weight: 700; color: #1a3c5e;
                     border-bottom: 2px solid #1a3c5e; padding-bottom: 3px;
                     margin-bottom: 8px; margin-top: 4px; }

    /* Readonly field */
    .ro-field { background: #f4f6f9; border: 1px solid #dde3eb; border-radius: 5px;
                padding: 5px 9px; margin-bottom: 4px; font-size: 0.85rem; }
    .ro-label { color: #555; font-size: 0.75rem; }
    .ro-val   { color: #111; font-weight: 600; }
    .ro-sec   { color: #999; font-size: 0.75rem; margin-left: 6px; }

    /* Disabled overlay */
    .coming-soon-box { background: #f0f0f0; border: 2px dashed #bbb;
                       border-radius: 10px; padding: 40px;
                       text-align: center; color: #888; font-size: 1.1rem; }

    /* Divider */
    hr.section-divider { border: none; border-top: 1px solid #dde3eb; margin: 8px 0; }
</style>
"""

# ─────────────────────────────────────────────────────────────────────────────
# HELPER: read-only display row
# ─────────────────────────────────────────────────────────────────────────────
def ro_row(label: str, val, unit: str = "", sec_val=None, sec_unit: str = "",
           changed: bool = False, help_key: str = ""):
    """Display a read-only computed parameter row."""
    bg = "#fff8e1" if changed else "#f4f6f9"
    border = "2px solid #FFA500" if changed else "1px solid #dde3eb"
    tip_txt = GLOSSARY.get(help_key or label, "")
    if isinstance(val, float):
        val_str = f"{val:,.4g}"
    else:
        val_str = str(val)
    sec_html = f"<span class='ro-sec'>{sec_val:,.4g} {sec_unit}</span>" if sec_val is not None else ""
    st.markdown(
        f"""<div style="background:{bg};border:{border};border-radius:5px;
                padding:5px 9px;margin-bottom:4px;">
            <span class="ro-label" title="{tip_txt}">{label}</span><br>
            <span class="ro-val">{val_str} {unit}</span>{sec_html}
        </div>""",
        unsafe_allow_html=True,
    )

# ─────────────────────────────────────────────────────────────────────────────
# MAIN APP
# ─────────────────────────────────────────────────────────────────────────────
def main():
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)
    init_prev_vals()

    # ─────────────────────────────────────────────────────
    # SIDEBAR
    # ─────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("## 🏗️ Design Dashboard")
        st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

        # ── System Configuration ──
        st.markdown("### System Configuration")
        reactor_type = st.selectbox(
            "Reactor Type", ["CSTR", "Other"],
            help="Select reactor type. Only CSTR is fully supported in this version.")
        n_inf = st.selectbox("# Influents", [1, 2, 3], index=0,
                             help="Number of influent streams. Only 1 supported currently.")
        n_eff = st.selectbox("# Effluents", [1, 2], index=0,
                             help="Number of effluent streams. Only 1 supported currently.")
        state = st.selectbox("State", ["Steady-State", "Transient"], index=0,
                             help="Operational state. Only Steady-State is supported.")

        supported = (reactor_type == "CSTR" and n_inf == 1 and n_eff == 1 and state == "Steady-State")

        st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

        # ── Measured Influent Values ──
        st.markdown("### Measured Influent Values")
        Q    = st.number_input("Q — Flow Rate (m³/d)",    min_value=1.0,   value=15000.0, step=100.0, help=help_text("Q"))
        BOD  = st.number_input("BOD₅ (mg/L)",             min_value=1.0,   value=250.0,   step=1.0,   help=help_text("BOD"))
        COD  = st.number_input("COD (mg/L)",               min_value=1.0,   value=430.0,   step=1.0,   help=help_text("COD"))
        VSS  = st.number_input("VSS — Influent (mg/L)",    min_value=0.0,   value=100.0,   step=1.0,   help=help_text("VSS"))
        TSS  = st.number_input("TSS — Influent (mg/L)",    min_value=0.0,   value=120.0,   step=1.0,   help=help_text("TSS"))
        T    = st.number_input("T — Temperature (°C)",     min_value=5.0,   value=20.0,    step=0.5,   help=help_text("T"))

        st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)

        # ── Design Choices ──
        st.markdown("### Design Choices")
        SRT   = st.number_input("SRT — Solids Retention Time (d)", min_value=1.0, value=10.0, step=0.5,  help=help_text("SRT"))
        MLSS  = st.number_input("Target MLSS (mg/L)",              min_value=500.0, value=3000.0, step=100.0, help=help_text("MLSS"))
        DO    = st.number_input("Basin DO (mg/L)",                  min_value=0.5,  value=2.0,   step=0.1,  help=help_text("DO"))
        depth = st.number_input("Basin Depth (m)",                  min_value=1.0,  value=5.0,   step=0.1,  help=help_text("Basin Depth"))
        P_b   = st.number_input("P_b — Site Barometric Pressure (atm)", min_value=0.5, value=1.0, step=0.01, help=help_text("P_b"))

        st.markdown("<hr class='section-divider'>", unsafe_allow_html=True)
        st.caption("⚠️ Safety Factor: excluded from active logic per design spec.")

    inp = dict(Q=Q, BOD=BOD, COD=COD, VSS=VSS, TSS=TSS,
               T=T, SRT=SRT, MLSS=MLSS, DO=DO, depth=depth, P_b=P_b)

    # ─────────────────────────────────────────────────────
    # PAGE TITLE
    # ─────────────────────────────────────────────────────
    st.markdown('<p class="main-title">Complete-Mix Activated Sludge — Aeration Basin Design</p>', unsafe_allow_html=True)
    st.markdown('<p class="main-subtitle">BOD Removal Only &nbsp;|&nbsp; Steady-State CSTR &nbsp;|&nbsp; No Nitrification &nbsp;|&nbsp; UT Austin CAEE Hackathon</p>', unsafe_allow_html=True)

    # ─────────────────────────────────────────────────────
    # UNSUPPORTED MODE
    # ─────────────────────────────────────────────────────
    if not supported:
        st.markdown(
            """<div class="coming-soon-box">
            <h2 style="color:#aaa;">🚧 Coming Soon</h2>
            <p>This configuration is not yet supported.<br>
            Please select: <b>CSTR</b> reactor, <b>1 Influent</b>, <b>1 Effluent</b>, <b>Steady-State</b>.</p>
            </div>""",
            unsafe_allow_html=True,
        )
        return

    # ─────────────────────────────────────────────────────
    # STEP ASSUMED PARAMETER SESSION STATE DEFAULTS
    # ─────────────────────────────────────────────────────
    if "s1_bCOD_BOD"  not in st.session_state: st.session_state.s1_bCOD_BOD  = 1.6
    if "s1_VSS_COD"   not in st.session_state: st.session_state.s1_VSS_COD   = 1.42
    if "s1_nbsCOD_fr" not in st.session_state: st.session_state.s1_nbsCOD_fr = 0.10
    if "s1_fd_step1"  not in st.session_state: st.session_state.s1_fd_step1  = 0.20
    if "s1_sCOD_COD"  not in st.session_state: st.session_state.s1_sCOD_COD  = 0.38
    if "s1_sBOD_BOD"  not in st.session_state: st.session_state.s1_sBOD_BOD  = 0.50

    if "s2_mu_max_20" not in st.session_state: st.session_state.s2_mu_max_20 = 6.0
    if "s2_bH_20"     not in st.session_state: st.session_state.s2_bH_20     = 0.12
    if "s2_YH"        not in st.session_state: st.session_state.s2_YH        = 0.45
    if "s2_fd"        not in st.session_state: st.session_state.s2_fd        = 0.15
    if "s2_Ks"        not in st.session_state: st.session_state.s2_Ks        = 8.0
    if "s2_theta_mu"  not in st.session_state: st.session_state.s2_theta_mu  = 1.07
    if "s2_theta_b"   not in st.session_state: st.session_state.s2_theta_b   = 1.04

    if "s3_VSS_TSS"   not in st.session_state: st.session_state.s3_VSS_TSS   = 0.80

    if "s5_alpha"     not in st.session_state: st.session_state.s5_alpha     = 0.65
    if "s5_beta"      not in st.session_state: st.session_state.s5_beta      = 0.97
    if "s5_F"         not in st.session_state: st.session_state.s5_F         = 0.90
    if "s5_E"         not in st.session_state: st.session_state.s5_E         = 0.30
    if "s5_Df"        not in st.session_state: st.session_state.s5_Df        = depth * 0.9
    if "s5_de"        not in st.session_state: st.session_state.s5_de        = depth * 0.40
    if "s5_LW"        not in st.session_state: st.session_state.s5_LW        = 2.0

    # Build assumed dicts
    s1_assumed = dict(bCOD_BOD_ratio=st.session_state.s1_bCOD_BOD,
                      VSS_COD_ratio=st.session_state.s1_VSS_COD,
                      nbsCOD_fraction=st.session_state.s1_nbsCOD_fr,
                      fd_step1=st.session_state.s1_fd_step1,
                      sCOD_COD_ratio=st.session_state.s1_sCOD_COD,
                      sBOD_BOD_ratio=st.session_state.s1_sBOD_BOD)
    s2_assumed = dict(mu_max_20=st.session_state.s2_mu_max_20,
                      bH_20=st.session_state.s2_bH_20,
                      YH=st.session_state.s2_YH,
                      fd=st.session_state.s2_fd,
                      Ks=st.session_state.s2_Ks,
                      theta_mu=st.session_state.s2_theta_mu,
                      theta_b=st.session_state.s2_theta_b)
    s3_assumed = dict(VSS_TSS_ratio=st.session_state.s3_VSS_TSS)
    s4_assumed = {}
    s5_assumed = dict(alpha=st.session_state.s5_alpha,
                      beta=st.session_state.s5_beta,
                      F=st.session_state.s5_F,
                      E=st.session_state.s5_E,
                      Df=st.session_state.s5_Df,
                      de=st.session_state.s5_de,
                      LW=st.session_state.s5_LW)

    # ── Run calculations ──
    inp["YH_ref"] = st.session_state.s2_YH
    s1_out = calc_step1(inp, s1_assumed)
    s2_out = calc_step2(inp, s1_out, s2_assumed)
    s3_out = calc_step3(inp, s1_out, s2_out, s3_assumed)
    s4_out = calc_step4(inp, s1_out, s2_out, s3_out, s4_assumed)
    s5_out = calc_step5(inp, s1_out, s2_out, s4_out, s5_assumed)

    # Detect changed computed values
    all_computed = {**s1_out, **s2_out, **s3_out, **s4_out, **s5_out}
    changed_keys = {k for k in all_computed if is_changed(k, all_computed[k])}
    update_prev_vals(all_computed)

    # ─────────────────────────────────────────────────────
    # TOP SECTION: Final Specs + 3D Visualization
    # ─────────────────────────────────────────────────────
    col_specs, col_viz = st.columns([1, 1.2], gap="large")

    with col_specs:
        st.markdown("#### Final Design Specifications")
        st.markdown("<p style='font-size:0.73rem;color:#888;'>BOD removal only — no nitrification | CSTR | Steady-State</p>", unsafe_allow_html=True)

        def kpi(label, val, unit, sec_val=None, sec_unit="", key=None):
            changed = key in changed_keys if key else False
            bg = "#fff8e1" if changed else "#f9fafb"
            border = "2px solid #FFA500" if changed else "1px solid #dde3eb"
            sec_html = f"<div class='kpi-secondary'>{sec_val:,.3g} {sec_unit}</div>" if sec_val is not None else ""
            tip_txt = GLOSSARY.get(key or label, "")
            st.markdown(
                f"""<div class="kpi-card" style="background:{bg};border:{border};" title="{tip_txt}">
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value">{val} {unit}</div>{sec_html}
                </div>""",
                unsafe_allow_html=True,
            )

        k1, k2 = st.columns(2)
        with k1:
            kpi("Reactor Type", "CSTR", "", key=None)
            kpi("Volume V", f"{s4_out['V']:,.1f}", "m³",
                m3_to_ft3(s4_out['V']), "ft³", key="V")
            kpi("MLVSS", f"{s4_out['MLVSS_conc']:,.0f}", "mg/L", key="MLVSS_conc")
            kpi("L × W × D", f"{s5_out['L']:.1f} × {s5_out['W']:.1f} × {inp['depth']:.1f}", "m", key="L")
            kpi("BOD Loading", f"{s4_out['BOD_load']:.4f}", "kg BOD/m³·d", key="BOD_load")
        with k2:
            kpi("F/M", f"{s4_out['FM']:.3f}", "g bCOD/g MLVSS·d", key="FM")
            kpi("O₂ Demand Rₒ", f"{s5_out['Ro']:.1f}", "kg O₂/d",
                kg_to_lb(s5_out['Ro']), "lb/d", key="Ro")
            kpi("Air Flowrate", f"{s5_out['Q_air_min']:.2f}", "m³/min",
                m3min_to_cfm(s5_out['Q_air_min']), "cfm", key="Q_air_min")

        # Export buttons
        st.markdown("---")
        excel_bytes = build_excel(
            inp, s1_assumed, s1_out, s2_assumed, s2_out,
            s3_assumed, s3_out, s4_assumed, s4_out, s5_assumed, s5_out)
        st.download_button(
            "📥 Download Excel Report",
            data=excel_bytes,
            file_name="activated_sludge_design.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    with col_viz:
        st.markdown("#### Final Design Visualization")
        st.markdown(
            f"<p style='font-size:0.73rem;color:#888;'>L = {s5_out['L']:.1f} m &nbsp;|&nbsp; "
            f"W = {s5_out['W']:.1f} m &nbsp;|&nbsp; "
            f"H = {inp['depth']:.1f} m &nbsp;|&nbsp; "
            f"L:W = {s5_out['LW']:.1f}:1</p>",
            unsafe_allow_html=True,
        )
        fig3d = build_tank_figure(s5_out['L'], s5_out['W'], inp['depth'])
        st.plotly_chart(fig3d, use_container_width=True, key="tank3d")

        # Visualization PNG export via Plotly
        try:
            img_bytes = fig3d.to_image(format="png", width=900, height=550, scale=2)
            st.download_button(
                "🖼️ Download 3D Visualization (PNG)",
                data=img_bytes,
                file_name="aeration_tank_3d.png",
                mime="image/png",
                use_container_width=True,
            )
        except Exception:
            st.info("Install kaleido (`pip install kaleido`) to enable PNG export of the 3D visualization.")

    st.markdown("---")

    # ─────────────────────────────────────────────────────
    # 5 STEP PANELS
    # ─────────────────────────────────────────────────────

    # ══════════════════════════════════════════════════════
    # STEP 1 — Wastewater Characteristics
    # ══════════════════════════════════════════════════════
    with st.expander("**Step 1 — Wastewater Characteristics**", expanded=False):
        st.markdown(
            "<p style='font-size:0.82rem;color:#555;'>Define wastewater characteristics and derive biodegradable/non-biodegradable fractions used in downstream design.</p>",
            unsafe_allow_html=True)
        c_a, c_p, c_o = st.columns(3, gap="small")

        with c_a:
            st.markdown('<div class="section-title">Assumed Parameters</div>', unsafe_allow_html=True)
            st.session_state.s1_bCOD_BOD = st.number_input(
                "bCOD/BOD ratio", value=st.session_state.s1_bCOD_BOD,
                min_value=1.0, max_value=3.0, step=0.05, key="inp_s1_bCOD_BOD",
                help=help_text("bCOD/BOD"))
            st.session_state.s1_VSS_COD = st.number_input(
                "VSS/COD (g COD/g VSS)", value=st.session_state.s1_VSS_COD,
                min_value=0.5, max_value=2.5, step=0.01, key="inp_s1_VSS_COD",
                help=help_text("VSS/COD"))
            st.session_state.s1_nbsCOD_fr = st.number_input(
                "nbsCOD/sCOD fraction", value=st.session_state.s1_nbsCOD_fr,
                min_value=0.0, max_value=0.5, step=0.01, key="inp_s1_nbsCOD_fr",
                help=help_text("nbsCOD"))
            st.session_state.s1_fd_step1 = st.number_input(
                "Non-biodeg VSS fraction (fd₁)", value=st.session_state.s1_fd_step1,
                min_value=0.0, max_value=0.5, step=0.01, key="inp_s1_fd_step1",
                help="Fraction of influent VSS that is non-biodegradable (fd_step1).")
            st.session_state.s1_sCOD_COD = st.number_input(
                "sCOD/COD ratio", value=st.session_state.s1_sCOD_COD,
                min_value=0.0, max_value=1.0, step=0.01, key="inp_s1_sCOD_COD",
                help="Ratio of soluble COD to total COD")
            st.session_state.s1_sBOD_BOD = st.number_input(
                "sBOD/BOD ratio", value=st.session_state.s1_sBOD_BOD,
                min_value=0.0, max_value=1.0, step=0.01, key="inp_s1_sBOD_BOD",
                help="Ratio of soluble BOD to total BOD")

        with c_p:
            st.markdown('<div class="section-title">Process Parameters</div>', unsafe_allow_html=True)
            ro_row("bCOD",       s1_out["bCOD"],      "mg/L", help_key="bCOD",
                   changed="bCOD" in changed_keys)
            ro_row("nbCOD",      s1_out["nbCOD"],     "mg/L", help_key="nbCOD",
                   changed="nbCOD" in changed_keys)
            ro_row("nbsCOD",     s1_out["nbsCOD"],    "mg/L", help_key="nbsCOD",
                   changed="nbsCOD" in changed_keys)
            ro_row("nbsCOD_e",   s1_out["nbsCOD_e"],  "mg/L", help_key="nbsCOD_e",
                   changed="nbsCOD_e" in changed_keys)
            ro_row("nbpCOD",     s1_out["nbpCOD"],    "mg/L", help_key="nbpCOD",
                   changed="nbpCOD" in changed_keys)
            ro_row("VSS–COD eq", s1_out["VSS_COD_eq"],"mg/L as COD",
                   changed="VSS_COD_eq" in changed_keys)

        with c_o:
            st.markdown('<div class="section-title">Output Parameters</div>', unsafe_allow_html=True)
            ro_row("bCOD",  s1_out["bCOD_out"], "mg/L", help_key="bCOD",
                   changed="bCOD_out" in changed_keys)
            ro_row("nbVSS", s1_out["nbVSS"],    "mg/L", help_key="nbVSS",
                   changed="nbVSS" in changed_keys)
            ro_row("iTSS",  s1_out["iTSS"],     "mg/L", help_key="iTSS",
                   changed="iTSS" in changed_keys)

    # Re-run calcs after step 1 edits
    s1_assumed = dict(bCOD_BOD_ratio=st.session_state.s1_bCOD_BOD,
                      VSS_COD_ratio=st.session_state.s1_VSS_COD,
                      nbsCOD_fraction=st.session_state.s1_nbsCOD_fr,
                      fd_step1=st.session_state.s1_fd_step1,
                      sCOD_COD_ratio=st.session_state.s1_sCOD_COD,
                      sBOD_BOD_ratio=st.session_state.s1_sBOD_BOD)
    s1_out = calc_step1(inp, s1_assumed)

    # Check for negative values in Step 1 outputs and show warning
    step1_negative_keys = [k for k, v in s1_out.items() if isinstance(v, (int, float)) and v < 0]
    if step1_negative_keys:
        st.warning("⚠️ Negative values detected in Step 1 outputs: " + ", ".join(step1_negative_keys) + ". Please adjust your Assumed Parameters in Step 1.")

    # ══════════════════════════════════════════════════════
    # STEP 2 — Biomass Production
    # ══════════════════════════════════════════════════════
    with st.expander("**Step 2 — Biomass Production**", expanded=False):
        st.markdown(
            "<p style='font-size:0.82rem;color:#555;'>Use kinetic assumptions to compute effluent substrate and biological biomass production. Kinetic parameters from M&E Table 8-14; temperature correction per Arrhenius.</p>",
            unsafe_allow_html=True)
        c_a, c_p, c_o = st.columns(3, gap="small")

        with c_a:
            st.markdown('<div class="section-title">Assumed Parameters</div>', unsafe_allow_html=True)
            st.session_state.s2_mu_max_20 = st.number_input(
                "μmax,20 (d⁻¹)", value=st.session_state.s2_mu_max_20,
                min_value=0.1, max_value=20.0, step=0.1, key="inp_s2_mu_max",
                help=help_text("μmax"))
            st.session_state.s2_bH_20 = st.number_input(
                "bH,20 (d⁻¹)", value=st.session_state.s2_bH_20,
                min_value=0.01, max_value=1.0, step=0.01, key="inp_s2_bH",
                help=help_text("bH"))
            st.session_state.s2_YH = st.number_input(
                "YH (g VSS/g bCOD)", value=st.session_state.s2_YH,
                min_value=0.1, max_value=1.0, step=0.01, key="inp_s2_YH",
                help=help_text("YH"))
            st.session_state.s2_fd = st.number_input(
                "fd — Cell debris fraction", value=st.session_state.s2_fd,
                min_value=0.0, max_value=0.5, step=0.01, key="inp_s2_fd",
                help=help_text("fd"))
            st.session_state.s2_Ks = st.number_input(
                "Ks (mg/L bCOD)", value=st.session_state.s2_Ks,
                min_value=0.1, max_value=100.0, step=0.5, key="inp_s2_Ks",
                help=help_text("Ks"))
            st.session_state.s2_theta_mu = st.number_input(
                "θ for μmax", value=st.session_state.s2_theta_mu,
                min_value=1.0, max_value=1.2, step=0.005, key="inp_s2_tmu",
                help=help_text("θ"))
            st.session_state.s2_theta_b = st.number_input(
                "θ for bH", value=st.session_state.s2_theta_b,
                min_value=1.0, max_value=1.2, step=0.005, key="inp_s2_tb",
                help=help_text("θ"))

        s2_assumed = dict(mu_max_20=st.session_state.s2_mu_max_20,
                          bH_20=st.session_state.s2_bH_20,
                          YH=st.session_state.s2_YH,
                          fd=st.session_state.s2_fd,
                          Ks=st.session_state.s2_Ks,
                          theta_mu=st.session_state.s2_theta_mu,
                          theta_b=st.session_state.s2_theta_b)
        s2_out = calc_step2(inp, s1_out, s2_assumed)

        with c_p:
            st.markdown('<div class="section-title">Process Parameters</div>', unsafe_allow_html=True)
            ro_row("μmax,T", s2_out["mu_max_T"], "d⁻¹", help_key="μmax",
                   changed="mu_max_T" in changed_keys)
            ro_row("bH,T",   s2_out["bH_T"],     "d⁻¹", help_key="bH",
                   changed="bH_T" in changed_keys)
            ro_row("bCOD removed", s2_out["bCOD_removed"], "mg/L",
                   changed="bCOD_removed" in changed_keys)
            ro_row("Active biomass prod (term1)", s2_out["term1"], "kg VSS/d",
                   changed="term1" in changed_keys)
            ro_row("Debris biomass prod (term2)", s2_out["term2"], "kg VSS/d",
                   changed="term2" in changed_keys)

        with c_o:
            st.markdown('<div class="section-title">Output Parameters</div>', unsafe_allow_html=True)
            ro_row("S — Effluent substrate", s2_out["S_out"], "mg/L bCOD", help_key="S",
                   changed="S_out" in changed_keys)
            ro_row("P_x,Bio", s2_out["P_x_Bio"], "kg VSS/d", help_key="P_x,Bio",
                   sec_val=kg_to_lb(s2_out["P_x_Bio"]), sec_unit="lb/d",
                   changed="P_x_Bio" in changed_keys)

    # Update calcs with step-2 assumptions
    inp["YH_ref"] = st.session_state.s2_YH
    s2_out = calc_step2(inp, s1_out, s2_assumed)

    # ══════════════════════════════════════════════════════
    # STEP 3 — Determine Mass of Sludge
    # ══════════════════════════════════════════════════════
    with st.expander("**Step 3 — Determine Mass of Sludge**", expanded=False):
        st.markdown(
            "<p style='font-size:0.82rem;color:#555;'>Convert biomass production and solids assumptions into MLVSS and MLSS mass in the aeration basin.</p>",
            unsafe_allow_html=True)
        c_a, c_p, c_o = st.columns(3, gap="small")

        with c_a:
            st.markdown('<div class="section-title">Assumed Parameters</div>', unsafe_allow_html=True)
            st.session_state.s3_VSS_TSS = st.number_input(
                "VSS/TSS ratio in sludge", value=st.session_state.s3_VSS_TSS,
                min_value=0.3, max_value=1.0, step=0.01, key="inp_s3_VSS_TSS",
                help=help_text("VSS/TSS"))

        s3_assumed = dict(VSS_TSS_ratio=st.session_state.s3_VSS_TSS)
        s3_out = calc_step3(inp, s1_out, s2_out, s3_assumed)

        with c_p:
            st.markdown('<div class="section-title">Process Parameters</div>', unsafe_allow_html=True)
            ro_row("P_x,nbVSS", s3_out["P_x_nbVSS"], "kg/d",
                   changed="P_x_nbVSS" in changed_keys)
            ro_row("P_x,iTSS",  s3_out["P_x_iTSS"],  "kg/d",
                   changed="P_x_iTSS" in changed_keys)
            ro_row("P_x,VSS",   s3_out["P_x_VSS"],   "kg VSS/d", help_key="P_x,VSS",
                   sec_val=kg_to_lb(s3_out["P_x_VSS"]), sec_unit="lb/d",
                   changed="P_x_VSS" in changed_keys)

        with c_o:
            st.markdown('<div class="section-title">Output Parameters</div>', unsafe_allow_html=True)
            ro_row("P_x,TSS",   s3_out["P_x_TSS"],   "kg TSS/d", help_key="P_x,TSS",
                   sec_val=kg_to_lb(s3_out["P_x_TSS"]), sec_unit="lb/d",
                   changed="P_x_TSS" in changed_keys)
            ro_row("MLVSS mass", s3_out["mass_MLVSS"], "kg", help_key="MLVSS",
                   sec_val=kg_to_lb(s3_out["mass_MLVSS"]), sec_unit="lb",
                   changed="mass_MLVSS" in changed_keys)
            ro_row("MLSS mass",  s3_out["mass_MLSS"],  "kg", help_key="MLSS",
                   sec_val=kg_to_lb(s3_out["mass_MLSS"]), sec_unit="lb",
                   changed="mass_MLSS" in changed_keys)

    s3_out = calc_step3(inp, s1_out, s2_out, s3_assumed)

    # ══════════════════════════════════════════════════════
    # STEP 4 — Volume and Key Design Parameters
    # ══════════════════════════════════════════════════════
    with st.expander("**Step 4 — Volume and Key Design Parameters**", expanded=False):
        st.markdown(
            "<p style='font-size:0.82rem;color:#555;'>Use MLSS sludge mass and basin assumptions to compute reactor volume, HRT, and major performance metrics. (Merger of original Steps 4 & 5.)</p>",
            unsafe_allow_html=True)
        c_a, c_p, c_o = st.columns(3, gap="small")

        s4_out = calc_step4(inp, s1_out, s2_out, s3_out, {})

        with c_a:
            st.markdown('<div class="section-title">Assumed Parameters</div>', unsafe_allow_html=True)
            st.markdown(
                f"""<div class="ro-field" title="{help_text('MLSS')}">
                    <span class="ro-label">Target MLSS (from sidebar)</span><br>
                    <span class="ro-val">{MLSS:,.0f} mg/L</span>
                </div>""", unsafe_allow_html=True)
            st.markdown(
                f"""<div class="ro-field" title="{help_text('SRT')}">
                    <span class="ro-label">SRT (from sidebar)</span><br>
                    <span class="ro-val">{SRT:.1f} d</span>
                </div>""", unsafe_allow_html=True)
            st.markdown(
                f"""<div class="ro-field" title="{help_text('Basin Depth')}">
                    <span class="ro-label">Basin Depth (from sidebar)</span><br>
                    <span class="ro-val">{depth:.1f} m &nbsp; <span style="color:#999;font-size:0.8rem;">({m_to_ft(depth):.1f} ft)</span></span>
                </div>""", unsafe_allow_html=True)

        with c_p:
            st.markdown('<div class="section-title">Process Parameters</div>', unsafe_allow_html=True)
            ro_row("MLVSS conc.", s4_out["MLVSS_conc"], "mg/L", help_key="MLVSS",
                   changed="MLVSS_conc" in changed_keys)
            ro_row("HRT t", s4_out["t_d"], "d",
                   changed="t_d" in changed_keys)

        with c_o:
            st.markdown('<div class="section-title">Output Parameters</div>', unsafe_allow_html=True)
            ro_row("V — Basin Volume", s4_out["V"], "m³", help_key="V",
                   sec_val=m3_to_ft3(s4_out["V"]), sec_unit="ft³",
                   changed="V" in changed_keys)
            ro_row("HRT t", s4_out["t_h"], "h", help_key="t",
                   changed="t_h" in changed_keys)
            ro_row("VSS/TSS fraction", s4_out["fVSS"], "",
                   changed="fVSS" in changed_keys)
            ro_row("F/M", s4_out["FM"], "g bCOD/g MLVSS·d", help_key="F/M",
                   changed="FM" in changed_keys)
            ro_row("BOD Loading", s4_out["BOD_load"], "kg BOD/m³·d", help_key="BOD loading",
                   changed="BOD_load" in changed_keys)

    # ══════════════════════════════════════════════════════
    # STEP 5 — Diffuser
    # ══════════════════════════════════════════════════════
    with st.expander("**Step 5 — Diffuser / Aeration Sizing**", expanded=False):
        st.markdown(
            "<p style='font-size:0.82rem;color:#555;'>Compute oxygen demand and aeration/diffuser requirements; map onto tank geometry. (Merger of original Steps 7 & 8.)</p>",
            unsafe_allow_html=True)
        c_a, c_p, c_o = st.columns(3, gap="small")

        with c_a:
            st.markdown('<div class="section-title">Assumed Parameters</div>', unsafe_allow_html=True)
            st.session_state.s5_alpha = st.number_input(
                "α — Alpha factor", value=st.session_state.s5_alpha,
                min_value=0.1, max_value=1.0, step=0.01, key="inp_s5_alpha",
                help=help_text("α"))
            st.session_state.s5_beta = st.number_input(
                "β — Beta factor", value=st.session_state.s5_beta,
                min_value=0.5, max_value=1.0, step=0.01, key="inp_s5_beta",
                help=help_text("β"))
            st.session_state.s5_F = st.number_input(
                "F — Fouling factor", value=st.session_state.s5_F,
                min_value=0.3, max_value=1.0, step=0.01, key="inp_s5_F",
                help=help_text("F"))
            st.session_state.s5_E = st.number_input(
                "E — Transfer efficiency", value=st.session_state.s5_E,
                min_value=0.05, max_value=0.60, step=0.01, key="inp_s5_E",
                help=help_text("E"))
            st.session_state.s5_Df = st.number_input(
                "Df — Diffuser depth (m)", value=float(st.session_state.s5_Df),
                min_value=0.5, max_value=15.0, step=0.1, key="inp_s5_Df",
                help=help_text("Df"))
            st.session_state.s5_de = st.number_input(
                "de — Effective sat. depth (m)", value=float(st.session_state.s5_de),
                min_value=0.1, max_value=10.0, step=0.1, key="inp_s5_de",
                help=help_text("de"))
            st.session_state.s5_LW = st.number_input(
                "L:W ratio", value=st.session_state.s5_LW,
                min_value=1.0, max_value=6.0, step=0.5, key="inp_s5_LW",
                help=help_text("L:W"))
            st.markdown(
                f"""<div class="ro-field" title="{help_text('P_b')}">
                    <span class="ro-label">P_b — Barometric pressure (atm) [from sidebar]</span><br>
                    <span class="ro-val">{P_b:.3f} atm</span>
                </div>""", unsafe_allow_html=True)

        s5_assumed = dict(alpha=st.session_state.s5_alpha,
                          beta=st.session_state.s5_beta,
                          F=st.session_state.s5_F,
                          E=st.session_state.s5_E,
                          Df=st.session_state.s5_Df,
                          de=st.session_state.s5_de,
                          LW=st.session_state.s5_LW)
        s5_out_local = calc_step5(inp, s1_out, s2_out, s4_out, s5_assumed)

        with c_p:
            st.markdown('<div class="section-title">Process Parameters</div>', unsafe_allow_html=True)
            ro_row("C*_s,20 (standard)", s5_out_local["C_s20"], "mg/L", help_key="C*",
                   changed="C_s20" in changed_keys)
            ro_row("C*_s,T (at T°C, 1 atm)", s5_out_local["C_sT"], "mg/L", help_key="C_s,T",
                   changed="C_sT" in changed_keys)
            ro_row("C_inf (field saturation)", s5_out_local["C_inf"], "mg/L", help_key="C*",
                   changed="C_inf" in changed_keys)
            ro_row("Temp. correction (1.024^(T-20))", s5_out_local["temp_corr"], "",
                   changed="temp_corr" in changed_keys)
            ro_row("DO deficit (C_inf − DO)", s5_out_local["DO_deficit"], "mg/L",
                   changed="DO_deficit" in changed_keys)
            ro_row("Rₒ — O₂ Demand", s5_out_local["Ro"], "kg O₂/d", help_key="Ro",
                   changed="Ro" in changed_keys)

        with c_o:
            st.markdown('<div class="section-title">Output Parameters</div>', unsafe_allow_html=True)
            ro_row("Rₒ — Actual O₂ demand", s5_out_local["Ro"], "kg O₂/d", help_key="Ro",
                   sec_val=kg_to_lb(s5_out_local["Ro"]), sec_unit="lb/d",
                   changed="Ro" in changed_keys)
            ro_row("SOTR", s5_out_local["SOTR"], "kg O₂/d", help_key="SOTR",
                   sec_val=kg_to_lb(s5_out_local["SOTR"]), sec_unit="lb/d",
                   changed="SOTR" in changed_keys)
            ro_row("SOTR rate", s5_out_local["SOTR"] / 24.0, "kg O₂/h",
                   changed="SOTR" in changed_keys)
            ro_row("Air flowrate", s5_out_local["Q_air_min"], "m³/min", help_key="Air flowrate",
                   sec_val=m3min_to_cfm(s5_out_local["Q_air_min"]), sec_unit="cfm",
                   changed="Q_air_min" in changed_keys)
            ro_row("Tank Length L", s5_out_local["L"], "m",
                   sec_val=m_to_ft(s5_out_local["L"]), sec_unit="ft",
                   changed="L" in changed_keys)
            ro_row("Tank Width W", s5_out_local["W"], "m",
                   sec_val=m_to_ft(s5_out_local["W"]), sec_unit="ft",
                   changed="W" in changed_keys)
            ro_row("Tank Depth H", inp["depth"], "m",
                   sec_val=m_to_ft(inp["depth"]), sec_unit="ft")

    # ─────────────────────────────────────────────────────
    # FOOTER
    # ─────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown(
        "<p style='font-size:0.73rem;color:#aaa;text-align:center;'>"
        "UT Austin CAEE Hackathon · Complete-Mix AS Design · BOD Removal Only · "
        "Based on Metcalf & Eddy (5th ed.) · Not for regulatory use"
        "</p>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
