# Research Findings: EV MARL Charging Hotspot Study

## 1. Executive Summary
This report details the findings of a simulation study analyzing the performance of a Multi-Agent Reinforcement Learning (MARL) system during a high-demand "hotspot" event. The study emulates a peak morning arrival window where localized charging demand spikes at specific network nodes.

## 2. Experimental Setup
- **Simulation Environment**: SUMO (Simulation of Urban Mobility) with custom TraCI integration.
- **Topology**: City-scale network with 7 strategically placed charging stations (`cs_0` to `cs_6`).
- **Vehicle Type**: Electric Vehicles (EVs) with a **15,000 unit battery capacity** (~15kWh) and a detailed energy consumption model (mass, air drag, propulsion efficiency).
- **Traffic Model**: 
    - **Background Window**: 10 RL-controlled agents scattered globally.
    - **Hotspot Modeling**: Non-Homogeneous Poisson Process (NHPP) based on ACN Data (2019).
    - **Demand Scaling**: **10x** multiplier applied to peak hour arrival rates to simulate extreme localized demand.
- **Simulation Timing**: 14,400 seconds (4 hours), starting 1 hour before the identified peak ($h^* = 8$ AM).

## 3. Hotspot Injection Profile
Vehicles were injected at station-specific "source" edges with a low initial state-of-charge (SoC) to simulate localized demand pressure.

| Station ID | Role | Source Edge | Initial SoC (Mean/Std) |
|------------|------|-------------|-------------------------|
| `cs_0` | High-Load Root | `e_n_4_4_to_n_4_5` | 45% / 10% |
| `cs_1` | High-Load | `e_n_5_5_to_n_5_4` | 45% / 10% |
| `cs_2` | High-Load | `e_n_1_1_to_n_1_2` | 45% / 10% |
| `cs_3` | Medium-Load (New) | `e_n_7_7_to_n_7_6` | 45% / 10% |
| Others | Auxiliary | Various | Background only |

## 4. Key Observations & Findings
During the peak window ($t=3600s$ to $t=7200s$):

1. **Coordination Reliability**:
   - The MARL agents successfully utilized **"Signal Pinging"** (Yellow GUI indicators) to evaluate station congestion before commitment.
   - Commitment transitions (Green GUI indicators) showed zero routing failures after the implementation of the "Loop-Around" re-routing logic for missed stops.

2. **Wait Time & Congestion**:
   - **Baseline Max Queue**: Observed at 2-3 vehicles at `cs_0` during the peak (approx. $t=5000s$).
   - **Queue Dynamics**: Queues were clearing within 300-600 seconds per vehicle.

3. **Infrastructure Resilience**:
   - **Zero Battery Depletion Cases**: Unlike the 60x overload test, the 10x demand scale combined with the 45% initial SoC "survival buffer" allowed all agents to reach chargers.
   - All **10 Background agents** maintained continuous mobility throughout the 4-hour window.

4. **Hotspot Cleanup**:
   - At $t=14,400s$, all hotspot-prefixed vehicles were successfully depleted (removed), allowing for a clean transition back to background traffic levels.

## 5. Conclusion
The MARL system demonstrates strong robustness in handling localized hotspots. By prioritizing nearest-neighbor awareness and congestion-aware routing, the agents avoided the gridlock scenarios seen in static routing models. The "survival buffer" (initial SoC) is a critical parameter for small-battery fleet resilience in high-congestion urban environments.

---
*Report Generated: 2026-02-20*
*Dataset Source: ACN Charging Data (2019)*
