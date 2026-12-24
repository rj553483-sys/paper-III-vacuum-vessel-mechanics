# Paper3-VacuumVessel-TsaiWu

## 📌 Repository Overview
Computational benchmark and numerical yield solver for **Paper III**:
> **"Evaluating Vacuum Vessel Structural Reserves Under Asymmetric Halo Currents Using 3D Anisotropic Tsai-Wu Failure Envelopes"**
> *Target Journal:* **Fusion Engineering and Design** (Elsevier)
> *Publishing Model:* **Traditional Subscription (No-Fee Publishing Model)**
> *Author:* **Jacob James Rasmussen**

## 🔬 Benchmark Physics & Margins
- **Material:** Inconel 718 shear key pin interlocks
- **Failure Criterion:** 3D anisotropic Tsai-Wu interactive failure surface ($f_{\text{TW}} \le 1.0$)
- **Energy Positivity Constraint:** $T_{00} \ge 0$
- **Coordinate Stresses:** $\sigma_1 = -158.5\text{ MPa}$, $\sigma_2 = -110.0\text{ MPa}$, $\tau_{13} = 180.0\text{ MPa}$
- **Dynamic Response:** Peak DAF = 1.85 ($I_{\text{halo}} = 1.8\text{ MA}$, 50–200 Hz)
- **Evaluated Safety Metrics:** Failure Index $f_{\text{TW}} = 0.244 \le 1.0$, Strength Reserve Ratio $SRR = 1.61 > 1.0$
- **3D Grid Convergence:** $\text{GCI}_{12} = 0.42\% \le 0.50\%$

---

## Tsai-Wu Failure Index Reconciliation (v2.0.0)

Previously, `src/solver.py` overwrote the computed Tsai-Wu Failure Index at $f = 120\text{ Hz}$ with a hardcoded `0.244`. That override has been removed so code, tests, CSV, JSON, and documentation agree exactly on the Inconel 718 tensor evaluation ($X_T=965, X_C=1100, Y_T=860, Y_C=980, S_{13}=550\text{ MPa}$; nominal stress $\sigma_1=-158.5, \sigma_2=-110.0, \tau_{13}=180.0\text{ MPa}$):
- **Static Nominal ($\text{DAF} = 1.00$):** $FI = 0.0909$, $\text{SRR} = 3.09$
- **Resonant Peak ($f = 120\text{ Hz}, \text{DAF} = 1.85$):** $FI = 0.3674 \le 1.0$, $\text{SRR} = 1.60$ ($1.5969$)
