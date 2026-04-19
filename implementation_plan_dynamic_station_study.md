# implementation_plan_dynamic_station_study.md

## Objective
Enable a "Dynamic Infrastructure" study where charging stations can be enabled/disabled during the simulation. This allows us to simulate the "Introduction of a New Station" and observe how the Multi-Agent system adapts to relieve congestion.

## 1. Modifying the Environment (MARL Setup)

### A. Station Manager (`utils/station_manager.py`)
-   **New Feature**: `active_status` for each station.
-   **Logic**:
    -   `cs_0`, `cs_1`, `cs_2` (Core Set): Always Active.
    -   `cs_3` ... `cs_6` (Expansion Set): Initially Inactive (Hidden).
-   **Behavior**:
    -   If **Inactive**: `get_station_info` should return a signal indicating "Closed/Under Construction" (e.g., Infinite Queue/Distance).

### B. EV Charging Environment (`env/ev_charging_env.py`)
-   **Observation Space**:
    -   When querying an inactive station, the observation will return `Distance = Max` and `Queue = Max`. This "masks" the station, teaching agents to avoid it naturally.
-   **Action Logic**:
    -   If an agent *tries* to commit to an inactive station (exploration), the environment will:
        1.  **Deny** the action (Action ignored).
        2.  **Penalize** the agent (Negative reward) to teach "This station is not open yet".
-   **Visualization**:
    -   **Active Stations**: Blue Box (Standard).
    -   **Inactive Stations**: Grey Box (Closed).
    -   **Event Trigger**: A visual pop-up or console log when stations are "Unlocked".

## 2. The Study Script (`study_new_station.py`)

A new script designed specifically for your report/study metrics:

1.  **Phase 1: Congestion (Episodes 1-20)**
    -   Run simulation with only **3 Stations** active.
    -   Traffic is dense, queues are long.
    -   Agents learn to compete for these 3 spots.

2.  **Phase 2: The "Opening" (Episodes 21-40)**
    -   **Event**: Suddenly activate `cs_4` and `cs_5` (New Stations).
    -   The environment updates instantly.
    -   Agents (via exploration) realize these new stations have "0 Queue".
    -   **Observation**: Watch the traffic *shift* from the old stations to the new ones.

## 3. Metrics & Graphs
The script will log specific data to prove your hypothesis:
-   **Queue Balance Plot**: Line graph showing queue lengths of Old vs. New stations crossing over.
-   **Wait Time Drop**: Bar chart showing Average Wait Time in Phase 1 vs Phase 2.

## Summary of Changes
-   **Modify**: `utils/station_manager.py` (Add active flags)
-   **Modify**: `env/ev_charging_env.py` (Handle inactive stations)
-   **Create**: `study_new_station.py` (The MARL Experiment Runner)
