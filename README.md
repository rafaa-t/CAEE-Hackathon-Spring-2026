# Complete-Mix Activated Sludge Design Dashboard
### UT Austin CAEE Hackathon Project

A **Streamlit engineering dashboard** for designing a **Complete-Mix Activated Sludge (CSTR) Aeration Tank for BOD Removal Only** (no nitrification).

Based on Metcalf & Eddy, *Wastewater Engineering: Treatment and Resource Recovery*, 5th Edition — Tables 8-10, 8-14, 7-8, and Table E-1 (oxygen solubility vs temperature).

---

## What to Install in VS Code

Before running the app, ensure the following are installed:

| Tool | Notes |
|---|---|
| **Python 3.9+** | Verify with `python --version` |
| **pip** | Comes with Python; upgrade with `pip install --upgrade pip` |
| **streamlit** | Core UI framework |
| **pandas** | Data manipulation and Excel export |
| **numpy** | Numerical calculations |
| **plotly** | 3D tank visualization |
| **openpyxl** | Excel (.xlsx) export engine |
| **kaleido** | Plotly static PNG/JPG export (optional but recommended) |

Recommended VS Code extensions:
- Python (ms-python.python)
- Pylance
- GitLens

---

## Setup & Installation

### 1. Clone or download this project

Place `app.py`, `README.md`, and `requirements.txt` in a folder, e.g., `activated-sludge-dashboard/`.

### 2. (Recommended) Create a virtual environment

```bash
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On macOS/Linux:
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

To install kaleido separately if needed:
```bash
pip install kaleido
```

### 4. Run the app

```bash
streamlit run app.py
```

The app will open at `http://localhost:8501` in your browser.

---

## File Structure

```
activated-sludge-dashboard/
├── app.py            ← Main Streamlit application (all logic self-contained)
├── README.md         ← This file
└── requirements.txt  ← Python package dependencies
```

No additional config or data files are needed. The app is entirely self-contained.

---

## App Structure Overview

### Sidebar
- **System Configuration**: Reactor type (CSTR / Other), # influents, # effluents, state
- **Measured Influent Values**: Q, BOD, COD, VSS, TSS, sBOD, sCOD, T
- **Design Choices**: SRT, Target MLSS, Basin DO, Basin Depth, P_b

> If any configuration deviates from CSTR / 1 influent / 1 effluent / Steady-State, the app shows a "Coming Soon" disabled panel.

### Main Page — Top Section (two columns)
- **Left**: Final Design Specifications — KPI cards showing V, t, MLSS, MLVSS, F/M, BOD loading, Ro, SOTR, Air flowrate, tank dimensions
- **Right**: 3D Plotly visualization of the aeration basin with diffuser zone and bubble markers

Both panels update automatically when any input changes.

### Main Page — 5 Collapsible Step Panels

Each step has 3 columns:
1. **Assumed Parameters** — user-editable inputs specific to that step
2. **Process Parameters** — intermediate computed values (read-only)
3. **Output Parameters** — final outputs of that step (read-only)

Changed computed values are highlighted in amber.

---

## Step-by-Step Engineering Logic

### Step 1 — Wastewater Characteristics
Derives biodegradable and non-biodegradable COD/VSS fractions from measured influent data.

**Key equations:**
```
bCOD = bCOD/BOD_ratio × BOD₅
nbCOD = COD − bCOD
nbsCOD = (nbsCOD/sCOD_fraction) × sCOD
nbpCOD = nbCOD − nbsCOD
iTSS = TSS − VSS
nbVSS = fd_step1 × VSS
```

**Assumed parameters:**
- `bCOD/BOD ratio` — typically 1.6 for domestic wastewater (M&E Table 8-10)
- `VSS/COD ratio` — g COD per g VSS; 1.42 is standard (cell formula)
- `nbsCOD/sCOD fraction` — fraction of soluble COD that is non-biodegradable; ~0.10
- `fd_step1` — fraction of influent VSS that is non-biodegradable; ~0.10–0.25

---

### Step 2 — Biomass Production
Computes effluent soluble substrate (S) and net biological sludge production using Monod kinetics with Arrhenius temperature correction.

**Key equations:**
```
μmax,T = μmax,20 × θ_μ^(T−20)
bH,T   = bH,20   × θ_b^(T−20)

S = Ks × (1 + bH,T × SRT) / [SRT × (μmax,T − bH,T) − 1]
  (from steady-state CSTR mass balance)

P_x,Bio = Q × YH × (S₀−S) / [(1 + bH,T × SRT) × 1000]
        + Q × fd × bH,T × YH × (S₀−S) × SRT / [(1 + bH,T × SRT) × 1000]
  [kg VSS/d]  — active heterotrophs + cell debris
```

**Assumed parameters (M&E Table 8-14, 20°C reference):**
- `μmax,20` — maximum specific growth rate; ~3–13 d⁻¹ for heterotrophs
- `bH,20` — endogenous decay; ~0.06–0.20 d⁻¹
- `YH` — true yield; 0.35–0.55 g VSS/g bCOD
- `fd` — cell debris fraction; 0.10–0.20 (dimensionless)
- `Ks` — half-saturation constant; 5–15 mg/L bCOD
- `θ_μ`, `θ_b` — Arrhenius correction coefficients; typically 1.04–1.08

---

### Step 3 — Determine Mass of Sludge
Converts net biomass production into total sludge production and basin solids inventory.

**Key equations:**
```
P_x,nbVSS = Q × nbVSS / 1000           [kg/d]
P_x,iTSS  = Q × iTSS  / 1000           [kg/d]
P_x,VSS   = P_x,Bio + P_x,nbVSS        [kg VSS/d]
P_x,TSS   = P_x,VSS / (VSS/TSS_ratio)  [kg TSS/d]

Mass_MLVSS = P_x,VSS × SRT             [kg]
Mass_MLSS  = P_x,TSS × SRT             [kg]
```

**Assumed parameters:**
- `VSS/TSS ratio` — fraction of sludge that is volatile; typically 0.75–0.85

---

### Step 4 — Volume and Key Design Parameters
Sizes the aeration basin and computes performance metrics.

**Key equations:**
```
V = Mass_MLSS / (MLSS_target / 1000)   [m³]
t = V / Q                               [d] → × 24 for hours
MLVSS_conc = Mass_MLVSS × 1000 / V     [mg/L]
fVSS = MLVSS_conc / MLSS
F/M = Q × bCOD / (V × MLVSS_conc)      [g bCOD / g MLVSS·d]
BOD_load = Q × BOD / (V × 1000)        [kg BOD/m³·d]
```

*Target MLSS and SRT are set in the sidebar.*

---

### Step 5 — Diffuser / Aeration Sizing
Computes oxygen demand, standard oxygen transfer rate (SOTR), required airflow, and tank geometry.

**Key equations:**
```
Ro = Q × bCOD_removed / 1000 − 1.42 × P_x,Bio   [kg O₂/d]
  (M&E Eq. 8-28; 1.42 g O₂/g VSS for cell oxidation)

C_s,T  = interpolated from Table E-1 at temperature T
C_inf  = β × C_s,T × (P_b + de/10.33)   [field oxygen saturation, mg/L]
  (mid-depth pressure correction; 10.33 m H₂O per atm)

SOTR = Ro × C_s,20 / [α × F × (C_inf − DO) × 1.024^(T−20)]
  (M&E Eq. 10-17 form; C_s,20 normalizes to standard conditions)

Q_air = SOTR / (E × ρ_air × 0.232)   [m³/d]  → ÷ (24×60) for m³/min
  (ρ_air = 1.204 kg/m³; 23.2% O₂ by mass)

Tank geometry (rectangular):
  W = √(V / (L:W × depth))
  L = (L:W) × W
```

**Assumed parameters:**
- `α` — alpha factor (process water vs clean water O₂ transfer); 0.4–0.8
- `β` — beta factor (DO saturation correction); 0.95–0.99
- `F` — diffuser fouling factor; 0.65–0.90
- `E` — oxygen transfer efficiency; 0.25–0.35 for fine-bubble diffusers
- `Df` — diffuser submergence depth (m)
- `de` — effective saturation depth (m); ≈ 0.4 × Df
- `L:W` — length-to-width ratio; default 2:1
- `P_b` — barometric pressure at plant site (atm); entered in sidebar

---

## Assumptions and Limitations

1. **BOD removal only** — no nitrification (no autotroph kinetics, no NOB/AOB terms)
2. **Single-stage CSTR** — one reactor, one influent, one effluent
3. **Steady-state** — no dynamic/transient simulation
4. **Safety factor** — excluded from active workflow per design specification
5. **Observed yield** — not shown as a standalone panel (absorbed into Step 3/4 calculations)
6. **Oxygen demand** — carbonaceous only; no nitrification O₂ demand term
7. **BOD₅ basis** — all BOD values assumed to be 5-day BOD
8. **Rectangular basin** — assumed for 3D geometry; no circular/oval options
9. **Air composition** — 23.2% O₂ by mass; ideal gas; ρ_air = 1.204 kg/m³ at 20°C
10. **Temperature range** — oxygen saturation table covers 0–35°C; extrapolation outside this range not validated
11. **Kinetic constants** — starter values from M&E Table 8-14 (20°C); all editable by user
12. **P_b** — entered directly by user; not auto-calculated from elevation

---

## Export Notes

### Excel Export
- Click **"Download Excel Report"** in the Final Design Specifications panel
- The workbook includes:
  - **Summary** sheet: all key final outputs
  - **Influent & Design Inputs** sheet: all sidebar values
  - **Step 1–5 sheets**: assumed and output parameters per step
- Powered by `openpyxl`

### Visualization PNG Export
- Click **"Download 3D Visualization (PNG)"** below the 3D tank
- Requires `kaleido` to be installed: `pip install kaleido`
- If kaleido is not installed, the app shows a friendly install prompt instead of crashing
- PNG is exported at 2× scale (900×550 px base) for crisp rendering

---

## Glossary / Tooltip Dictionary

All tooltips in the app are sourced from this dictionary. Every variable shown in the UI has a corresponding help description accessible by hovering over the ℹ️ icon.

| Variable | Definition |
|---|---|
| **Q** | Influent flow rate (m³/d or MGD) — volumetric flow of raw wastewater entering the system |
| **BOD** | Biochemical Oxygen Demand (mg/L) — oxygen required to biologically oxidize organic matter over 5 days (BOD₅) |
| **COD** | Chemical Oxygen Demand (mg/L) — total oxygen equivalent of all oxidizable matter; includes both biodegradable and inert fractions |
| **VSS** | Volatile Suspended Solids (mg/L) — organic fraction of suspended solids in the influent; proxy for influent biomass |
| **TSS** | Total Suspended Solids (mg/L) — all suspended solids (organic + inorganic) in the influent |
| **sBOD** | Soluble BOD (mg/L) — BOD in the filtered (soluble) fraction of the influent |
| **sCOD** | Soluble COD (mg/L) — COD in the filtered fraction; includes soluble biodegradable and non-biodegradable organics |
| **T** | Wastewater temperature (°C) — used to adjust kinetic rate constants and oxygen saturation values |
| **SRT** | Solids Retention Time (d) — average time biosolids remain in the reactor; key design parameter |
| **MLSS** | Mixed Liquor Suspended Solids (mg/L) — total suspended solids in the aeration basin |
| **MLVSS** | Mixed Liquor Volatile Suspended Solids (mg/L) — volatile fraction of MLSS; represents active biomass |
| **DO** | Dissolved Oxygen (mg/L) — oxygen concentration in the aeration basin; typically 2–4 mg/L |
| **Basin Depth** | Water depth in the aeration basin (m); affects volume and diffuser submergence |
| **P_b** | Barometric pressure at the plant site (atm); used for oxygen saturation correction |
| **bCOD** | Biodegradable COD (mg/L) — fraction of COD biologically oxidizable |
| **nbCOD** | Non-biodegradable COD (mg/L) — COD fraction not biologically oxidized |
| **nbsCOD_e** | Non-biodegradable soluble COD in the effluent (mg/L) — passes through unchanged |
| **nbpCOD** | Non-biodegradable particulate COD (mg/L) — inert particulate COD |
| **nbVSS** | Non-biodegradable VSS (mg/L) — inert volatile solids that accumulate in sludge |
| **iTSS** | Inorganic TSS (mg/L) — inorganic suspended solids; iTSS = TSS − VSS |
| **bCOD/BOD** | Ratio of biodegradable COD to BOD₅; typically ~1.6 for domestic wastewater |
| **VSS/COD** | g COD per g VSS; used to convert VSS to COD-equivalent; typically 1.42 |
| **μmax** | Maximum specific growth rate (d⁻¹) of heterotrophic bacteria at design temperature |
| **bH** | Endogenous decay coefficient (d⁻¹); temperature-dependent |
| **YH** | Heterotrophic yield (g VSS/g bCOD) — biomass per unit substrate consumed |
| **fd** | Cell debris fraction — fraction of biomass remaining as inert after endogenous decay |
| **Ks** | Half-saturation constant (mg/L bCOD) — substrate at which µ = µmax/2 |
| **S** | Effluent soluble substrate (mg/L bCOD) — residual biodegradable COD in effluent |
| **P_x,Bio** | Net biological sludge production (kg VSS/d) — active biomass + cell debris |
| **P_x,VSS** | Total VSS production (kg/d) — biological VSS + influent non-biodegradable VSS |
| **P_x,TSS** | Total TSS production (kg/d) — VSS + inorganic solids; used for sludge handling |
| **VSS/TSS** | Ratio of volatile to total SS in sludge; used to convert VSS to TSS inventory |
| **V** | Aeration basin volume (m³) |
| **t** | Hydraulic detention time (h); HRT = V / Q |
| **F/M** | Food-to-Microorganism ratio (g bCOD/g MLVSS·d) — organic loading per unit biomass |
| **BOD loading** | Volumetric BOD loading rate (kg BOD/m³·d) |
| **Ro** | Actual oxygen uptake rate (kg O₂/d) — carbonaceous O₂ demand only |
| **SOTR** | Standard Oxygen Transfer Rate (kg O₂/d) — under standard conditions (20°C, clean water, 0 DO, 1 atm) |
| **α** | Alpha factor — ratio of O₂ transfer in process vs clean water; typically 0.4–0.8 |
| **β** | Beta factor — ratio of O₂ saturation in process vs clean water; typically 0.95–0.99 |
| **F** | Fouling factor — O₂ transfer reduction from diffuser aging; typically 0.65–0.90 |
| **E** | Oxygen transfer efficiency of diffusers (fraction); 0.25–0.35 for fine-bubble |
| **Df** | Diffuser submergence depth (m) |
| **de** | Effective saturation depth (m) — fraction of Df contributing to O₂ saturation; ≈ 0.4 × Df |
| **L:W** | Length-to-Width ratio of the aeration basin; default 2:1 |
| **C*** | Oxygen saturation concentration (mg/L) at process temperature and elevation |
| **θ** | Arrhenius temperature correction coefficient; typically 1.04–1.08 |
| **Air flowrate** | Volumetric airflow to deliver required SOTR (m³/min or cfm) |

---

## Package Versions (tested)

```
streamlit >= 1.32
pandas >= 2.0
numpy >= 1.24
plotly >= 5.18
openpyxl >= 3.1
kaleido >= 0.2.1  (optional, for PNG export)
```

---

## Current Version Notes

- **BOD removal only** — nitrification is not included and will not be computed
- **Safety factor** excluded from all calculations per design specification
- "Other" reactor type, multiple influents/effluents, and transient state show a "Coming Soon" placeholder and disable all workflow panels
- All kinetic constants are editable starter values; change them for your specific wastewater characterization
- Amber highlighting on changed computed values occurs on each Streamlit rerender (widget change triggers full rerun)
- P_b is entered directly by the user; typical value is 1.0 atm at sea level or ~0.87 atm at ~1300 m elevation (Austin, TX)

---

*UT Austin CAEE Hackathon · Not for regulatory use*
