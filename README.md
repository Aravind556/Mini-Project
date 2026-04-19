# ⚡ EV Charging Station Queue Management with Reinforcement Learning

> **A data-driven, SUMO-integrated simulation platform for optimizing Electric Vehicle charging infrastructure using Q-Learning and Non-Homogeneous Poisson Process (NHPP) demand modelling.**

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Functional Requirements](#2-functional-requirements)
3. [System Architecture](#3-system-architecture)
4. [Component Architecture Diagrams](#4-component-architecture-diagrams)
   - [4.1 High-Level System Architecture](#41-high-level-system-architecture)
   - [4.2 Gymnasium Environment Internals](#42-gymnasium-environment-internals)
   - [4.3 RL Agent & Training Loop](#43-rl-agent--training-loop)
   - [4.4 Data Pipeline (Dataset → Simulation)](#44-data-pipeline-dataset--simulation)
   - [4.5 A\* Routing Subsystem](#45-a-routing-subsystem)
   - [4.6 SUMO TraCI Communication Layer](#46-sumo-traci-communication-layer)
   - [4.7 Visualization Subsystem](#47-visualization-subsystem)
   - [4.8 Station Manager & Queue State Machine](#48-station-manager--queue-state-machine)
5. [Directory Structure](#5-directory-structure)
6. [Key Algorithms & Technical Details](#6-key-algorithms--technical-details)
   - [6.1 Q-Learning Agent](#61-q-learning-agent)
   - [6.2 State Observation Vector](#62-state-observation-vector)
   - [6.3 Reward Function](#63-reward-function)
   - [6.4 Station Commitment & A\* Routing](#64-station-commitment--a-routing)
   - [6.5 NHPP Route Generation](#65-nhpp-route-generation)
   - [6.6 PAR-Based Station Selection](#66-par-based-station-selection)
7. [Data Sources & Preprocessing](#7-data-sources--preprocessing)
8. [Configuration Reference](#8-configuration-reference)
9. [Running the Project](#9-running-the-project)
10. [Output & Artefacts](#10-output--artefacts)
11. [Research Study Module](#11-research-study-module)
12. [Extension Guide](#12-extension-guide)
13. [Dependency Reference](#13-dependency-reference)

---

## 1. Project Overview

This project implements a **complete simulation-to-research pipeline** for studying EV charging infrastructure congestion and optimising station placement. It has two interlinked modules:

| Module | Purpose |
|--------|---------|
| **RL Simulation** (`env/`, `rl/`) | A custom [Gymnasium](https://gymnasium.farama.org/) environment wrapping SUMO via TraCI. A Q-Learning agent decides, in real-time, which charging station a low-battery EV should navigate to. |
| **Infrastructure Research** (`dataset.py`, `study_new_station.py`) | A data-driven demand model using real ACN-Data charging logs. A Non-Homogeneous Poisson Process (NHPP) drives synthetic demand. The study measures the impact of adding a new charging station on queue lengths and wait times. |

### What Makes This Project Unique

- **Bidirectional coupling**: Real-world ACN data (JPL + Caltech sites) drives artificial training demand, and Q-table policy decisions are evaluated against that same demand.
- **Signal-Based Architecture**: EVs do not have global knowledge. They broadcast a "low battery" signal; only the 3 nearest stations respond with queue length + ETA.
- **Digital Twin Validation**: The NHPP simulation runs over only the critical peak window (`h* − 1` to `h* + 2` hours), making it computationally efficient while capturing peak congestion faithfully.

---

## 2. Functional Requirements

### FR-1: Simulation Environment

| ID | Requirement | Implementation |
|----|-------------|----------------|
| FR-1.1 | The system SHALL load a SUMO city road network and simulate EV traffic | `EVChargingEnv.start_sumo()` via `traci.start()` |
| FR-1.2 | The system SHALL support a configurable number of EVs (default 15) | `generate_random_routes(num_vehicles=15)` in `reset()` |
| FR-1.3 | Each EV SHALL have a battery device with randomised initial State-of-Charge (20–90%) | `device.battery.charge` parameter in route XML |
| FR-1.4 | EVs SHALL continuously consume battery while driving | SUMO `Energy/unknown` emission class + physical model |
| FR-1.5 | An EV's battery SHALL drop when driving and recover when docked at a charging station | Handled natively by SUMO's battery device |
| FR-1.6 | The simulation SHALL run up to 20,000 steps per episode before truncating | `truncated = True if sim_step > 20000` |
| FR-1.7 | EVs that complete their original route SHALL roam indefinitely using A\* re-routing | `_manage_roaming()` in `EVChargingEnv` |

### FR-2: Agent Decision Making

| ID | Requirement | Implementation |
|----|-------------|----------------|
| FR-2.1 | An EV SHALL trigger a decision event when battery ≤ 25% AND no station is committed | `_needs_decision()` |
| FR-2.2 | The agent's action space SHALL be: 0 (keep driving) + 1–10 (commit to cs_0…cs_9) | `spaces.Discrete(11)` |
| FR-2.3 | The agent SHALL only commit to one of the 3 nearest active stations | `_is_station_valid_choice()` |
| FR-2.4 | Upon commitment, the EV SHALL be re-routed via A\* to the target station's edge | `_commit_to_station()` → `AStarRouter.find_route()` |
| FR-2.5 | The EV SHALL stop at the charging station dock for up to 20,000 simulation seconds (until battery full) | `traci.vehicle.setChargingStationStop(duration=20000)` |
| FR-2.6 | Upon full charge (≥99.5%), the EV SHALL be released and resume roaming | `traci.vehicle.resume()` in `_check_charging_status()` |

### FR-3: Observation & Information Model

| ID | Requirement | Implementation |
|----|-------------|----------------|
| FR-3.1 | An EV SHALL query only its 3 nearest active stations (not all) | `query_specific_stations(top_3_sids)` |
| FR-3.2 | Distance to each station SHALL be computed via road network (not Euclidean) | `traci.simulation.getDistanceRoad()` |
| FR-3.3 | The observation vector SHALL contain battery % + (distance, queue_length) for 10 station slots | `obs_size = 1 + 10*2 = 21` |
| FR-3.4 | Un-queried station slots SHALL be masked with (5000m, 99 queue) to discourage selection | `obs.append(5000.0); obs.append(99.0)` |

### FR-4: Reward & Learning

| ID | Requirement | Implementation |
|----|-------------|----------------|
| FR-4.1 | A per-step penalty SHALL be applied to encourage efficiency | `−0.1` per step |
| FR-4.2 | A penalty SHALL be applied when battery < 25% | `−1.0` per step |
| FR-4.3 | A critical penalty SHALL apply when battery < 10% | `−50.0` per step |
| FR-4.4 | A reward SHALL be given for successfully charging | `+50.0` |
| FR-4.5 | The Q-table SHALL be persisted after each episode | `agent.save("q_table.pkl")` |

### FR-5: Infrastructure Research

| ID | Requirement | Implementation |
|----|-------------|----------------|
| FR-5.1 | The system SHALL ingest real ACN charging data (`cleaned_acn_data.csv`) | `dataset.py::main()` |
| FR-5.2 | Stations SHALL be selected using Peak-to-Average Ratio (PAR) of hourly arrival rates | `par = λ_peak / λ_mean` |
| FR-5.3 | Selected stations SHALL be exported to `station_profiles.json` | `json.dump(export_data)` |
| FR-5.4 | The NHPP simulation SHALL generate routes reflecting real demand curves | `generate_nhpp_routes()` |
| FR-5.5 | A Baseline vs. Intervention comparison SHALL be runnable interactively | `study_new_station.py::run_study()` |
| FR-5.6 | Research output SHALL include: queue graphs, utilization charts, wait-time histograms, and a Markdown report | `generate_analysis()` |

### FR-6: Visualisation

| ID | Requirement | Implementation |
|----|-------------|----------------|
| FR-6.1 | Vehicle colours SHALL reflect battery level: Green >75%, Yellow >30%, Red <30% | `ColorManager.get_color()` |
| FR-6.2 | Each charging station SHALL display live CHARGE and QUEUE counts as POI labels | `traci.poi.add()` in `_update_visualization()` |
| FR-6.3 | Dual bar graphs (Blue=Charging, Orange/Red=Waiting) SHALL update at each station | `traci.polygon.setShape()` |
| FR-6.4 | Yellow signal lines SHALL flash from EV to the 3 candidate stations during query | `_add_signal_visual(sig_type="query")` |
| FR-6.5 | Green commitment lines SHALL persist from EV to committed station for ~20 steps | `_add_signal_visual(sig_type="commit")` |
| FR-6.6 | A live Tkinter dashboard window SHALL show all station charge/wait counts | `StationDashboard` class |

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          USER ENTRY POINTS                                  │
│                                                                             │
│   run_simulation.py          study_new_station.py          dataset.py       │
│   (Train / Evaluate)         (NHPP Study)                  (Data Pipeline)  │
└────────────┬────────────────────────────┬──────────────────────┬────────────┘
             │                            │                      │
             ▼                            ▼                      ▼
┌─────────────────────┐    ┌──────────────────────┐   ┌──────────────────────┐
│   rl/train.py       │    │  Route Generation    │   │  ACN Dataset CSV     │
│   QLearningAgent    │    │  (NHPP / Random)     │   │  cleaned_acn_data    │
│   Q-Table (pkl)     │    │  routes/ev_routes    │   │  → selected_stations │
└────────┬────────────┘    └──────────┬───────────┘   │  → station_profiles  │
         │                            │               └──────────────────────┘
         ▼                            ▼
┌────────────────────────────────────────────────────────────────────┐
│                     EVChargingEnv  (Gymnasium)                     │
│                                                                    │
│  reset() ──► start_sumo() ──► init_visuals()                       │
│                                                                    │
│  step(action_dict) ──► traci.simulationStep()                      │
│       │                                                            │
│       ├─ _update_ev_state()   ──► battery, speed, status          │
│       ├─ _needs_decision()    ──► triggers obs for low-bat EVs    │
│       ├─ _apply_action()      ──► commit → A* route               │
│       ├─ _check_charging()    ──► detect dock / release           │
│       ├─ _manage_roaming()    ──► extend routes indefinitely      │
│       ├─ _calculate_reward()  ──► per-EV reward signal            │
│       └─ _update_visualization() ──► colors, bars, lines, dash    │
└──────────────────────┬─────────────────────────────────────────────┘
                       │
         ┌─────────────┼────────────────┐
         ▼             ▼                ▼
  ┌────────────┐ ┌──────────────┐ ┌──────────────────┐
  │ AStarRouter│ │StationManager│ │  SUMO / TraCI    │
  │ (utils/)   │ │ (utils/)     │ │  city.net.xml    │
  │ A* routing │ │ queue state  │ │  charging_stations│
  └────────────┘ └──────────────┘ └──────────────────┘
```

---

## 4. Component Architecture Diagrams

### 4.1 High-Level System Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                         DATA LAYER                                   │
│  cleaned_acn_data.csv  ──►  dataset.py  ──►  station_profiles.json  │
│                              (PAR analysis, 8-station selection)     │
└─────────────────────────────────┬────────────────────────────────────┘
                                  │ λ_h profiles + h*
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                      DEMAND GENERATION LAYER                         │
│                                                                      │
│  generate_nhpp_routes()    OR    generate_random_routes()            │
│  (study mode: NHPP)              (training mode: uniform random)     │
│           │                               │                          │
│           └──────────────┬────────────────┘                          │
│                          ▼                                           │
│               routes/ev_routes.rou.xml                               │
└─────────────────────────────────┬────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                       SIMULATION LAYER                               │
│                                                                      │
│   SUMO Binary (sumo / sumo-gui)                                      │
│       ↕  TraCI socket                                                │
│   EVChargingEnv (Gymnasium)                                          │
│   ┌──────────────────────────────────────────────────────────┐      │
│   │  EV State Machine  ──►  Battery Monitor                  │      │
│   │  Decision Trigger  ──►  Observation Builder              │      │
│   │  Action Applier    ──►  A* Router   ──►  TraCI Routing   │      │
│   │  Reward Calculator ──►  Q-Table Update (via agent)       │      │
│   │  Charge Monitor    ──►  TraCI ChargingStation API        │      │
│   │  Roaming Manager   ──►  Random edge extension            │      │
│   └──────────────────────────────────────────────────────────┘      │
└─────────────────────────────────┬────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     INTELLIGENCE LAYER                               │
│                                                                      │
│   QLearningAgent                                                     │
│   ┌───────────────────────────────────────┐                         │
│   │  Q-Table: (state_tuple) → [Q_0…Q_10] │                         │
│   │  get_action(): ε-greedy               │                         │
│   │  update(): Bellman TD update          │                         │
│   │  save/load: q_table.pkl               │                         │
│   └───────────────────────────────────────┘                         │
└─────────────────────────────────┬────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     OUTPUT / ANALYTICS LAYER                         │
│                                                                      │
│  logs/training_log_<ts>.csv   ──►  per-episode training metrics     │
│  logs/step_*.csv              ──►  step-level EV state logs         │
│  results/<run>_queues.png     ──►  queue length over time           │
│  results/<run>_utilization.png──►  station utilization bar chart    │
│  results/<run>_battery.png    ──►  fleet average SoC               │
│  results/<run>_Detailed_Report.md ──►  full Markdown research report│
└──────────────────────────────────────────────────────────────────────┘
```

---

### 4.2 Gymnasium Environment Internals

```
EVChargingEnv (env/ev_charging_env.py)
│
├── __init__()
│     ├── action_space  = Discrete(11)   # 0=Keep, 1–10=cs_0…cs_9
│     ├── observation_space = Box(21,)   # [bat, d0, q0, d1, q1, ...]
│     ├── StationManager()               # Initialises station config
│     └── AStarRouter (lazy init)        # Set inside start_sumo()
│
├── reset(seed, options)
│     ├── _save_episode_summary()        # Archive last episode metrics
│     ├── traci.close() + sleep(3s)      # Release TraCI port
│     ├── generate_random_routes()       # Randomise traffic
│     ├── start_sumo()                   # Spawn SUMO process + TraCI
│     ├── station_manager.reset_queues() # Clear queue counts, keep config
│     ├── _init_station_visuals()        # Draw POIs, polygon bars
│     └── 10x traci.simulationStep()     # Spawn vehicles into simulation
│
├── step(action_dict)
│     ├── for ev, action: _apply_action()     ─► _commit_to_station()
│     ├── traci.simulationStep()
│     ├── _update_edge_weights()              ─► A* cost refresh
│     ├── PRUNE ghost vehicles from ev_states
│     ├── for each electric_car:
│     │     ├── _init_ev_state()              ─► first-seen EV initialisation
│     │     ├── _update_ev_state()            ─► speed/stuck detection
│     │     ├── _needs_decision()             ─► battery ≤ 25% check
│     │     └── _calculate_reward()           ─► per-step reward
│     ├── _manage_roaming()                   ─► extend routes
│     ├── for committed: _check_charging_status()
│     ├── _update_visualization()             ─► GUI + dashboard
│     ├── _log_step()                         ─► CSV row write
│     └── return obs, rewards, terminated, truncated, {}
│
├── _get_observation(ev_id) → np.float32[21]
│     ├── battery %
│     ├── get_active_station_locations() → {sid: edge}
│     ├── getDistanceRoad() for each station → sorted candidates
│     ├── top 3 sorted by distance → query_specific_stations()
│     └── Build [bat, d0, q0, d1, q1, ..., d9, q9] (masked for non-queried)
│
└── _calculate_reward(ev_id) → float
      ├── bat > 25%:  base = 0
      ├── bat < 25%:  base = -1.0  ("low battery zone")
      ├── bat < 10%:  base = -50.0 ("critical zone")
      ├── status == "charging": bonus = +50.0
      └── step penalty = -0.1 (always)
```

---

### 4.3 RL Agent & Training Loop

```
rl/train.py
│
├── QLearningAgent
│     ├── q_table: defaultdict(state_tuple → np.zeros(11))
│     ├── α = 0.1   (learning rate)
│     ├── γ = 0.99  (discount factor)
│     ├── ε = 0.1   (exploration rate)
│     │
│     ├── get_action(state_tuple)
│     │     ├── if random() < ε: return random action
│     │     └── return argmax(Q[state]) with random tie-break
│     │
│     └── update(state, action, reward, next_state)
│           └── Q[s,a] += α * (r + γ * max_a'(Q[s',a']) − Q[s,a])
│
├── discretize_state(obs_vector) → tuple
│     ├── obs[1..14] = station pairs (dist, queue)
│     ├── bin_dist(d): 0=<500m, 1=<1000m, 2=far
│     └── bin_queue(q): 0=empty, 1=<3, 2=crowded
│
└── train()
      ┌────────────────────────────────────────────────────────────┐
      │  for episode in range(50):                                  │
      │    obs_dict, _ = env.reset()                                │
      │    while not done:                                          │
      │      for ev_id, obs in obs_dict:                           │
      │        state = discretize_state(obs)                       │
      │        action = agent.get_action(state)          ← ε-greedy│
      │        action_dict[ev_id] = action                         │
      │      next_obs, rewards, term, trunc, _ = env.step(actions) │
      │      for ev_id, reward in rewards:                         │
      │        if ev_id in next_obs:                               │
      │          next_s = discretize_state(next_obs[ev_id])        │
      │          agent.update(state, action, reward, next_s)       │
      │      obs_dict = next_obs                                    │
      │      done = term or trunc                                   │
      │    agent.save("q_table.pkl")                               │
      │    Log: episode, reward, steps, ε, avg_Q, cars_charged...  │
      └────────────────────────────────────────────────────────────┘

Training CSV Columns (logs/training_log_<ts>.csv):
  Episode | Total_Reward | Steps | Epsilon | Avg_Q_Value |
  Cars_Charged | Cars_Low_Battery | Total_Decisions |
  Avg_Queue_Length | Max_Queue_Length | Charging_Stations_Used
```

---

### 4.4 Data Pipeline (Dataset → Simulation)

```
cleaned_acn_data.csv
        │
        ▼
dataset.py::main()
  ┌─────────────────────────────────────────────────────────┐
  │  1. Load & Preprocess                                   │
  │     - parse start_time, active_duration_sec             │
  │     - derive active_duration_hours                      │
  │     - extract cluster_proxy from station_id             │
  │                                                         │
  │  2. Metrics Computation                                 │
  │     - total_days = date_range(data)                     │
  │     - avg_daily_sessions = sessions / total_days        │
  │     - hourly_rates[h] = count(h) / total_days = λ_h    │
  │     - PAR = max(λ_h) / mean(λ_h)  [if sessions ≥ 50]  │
  │                                                         │
  │  3. Stratified Station Selection                        │
  │     - High-load  (top 20%): sort by PAR desc → top 3  │
  │     - Medium-load (20–80%): window around median → 3   │
  │     - Low-load  (bottom 20%): sessions > 10 → 2        │
  │     - pick_diverse_stations(): site + cluster diversity │
  │                                                         │
  │  4. Export                                              │
  │     - selected_stations.csv   (8 stations + stats)     │
  │     - station_profiles.json   (24h λ vectors + h*)     │
  │     - station_selection_validation_plot.png             │
  └─────────────────────────────────────────────────────────┘
        │
        ▼
station_profiles.json
  {
    "global_peak_hour": 6,      ← h* (System peak hour)
    "profiles": {
      "1-1-178-824": [λ_0, λ_1, ... λ_23],   ← High-load
      "1-1-193-816": [...],
      ...
      "2-39-128-562": [...]                    ← Low-load
    }
  }
        │
        ▼
generate_nhpp_routes(profiles, h_star)
  - Simulation window: [h*-1, h*+2] hours (4h peak window)
  - 10 background vehicles at city corners
  - For each station profile:
      For each second in window:
        rate = λ_h(t) × DEMAND_SCALE(10)
        p = rate / 3600          ← Poisson probability per second
        if random() < p: spawn hotspot vehicle at station edge
  → routes/ev_routes.rou.xml    ← NHPP route file for SUMO
```

---

### 4.5 A\* Routing Subsystem

```
utils/astar_router.py :: AStarRouter
│
├── __init__(sumolib.net)
│     └── build_graph(): pre-cache edge lengths → edge_costs{}
│
├── update_edge_cost(edge_id, cost)
│     └── Allows dynamic cost injection (e.g. congestion feedback)
│
├── heuristic(from_edge, to_edge) → float
│     └── Euclidean distance: from_node.coord → to_node.coord
│
└── find_route(start_edge, end_edge, forbidden_edges={}) → [edge_ids]
      │
      │  Priority Queue (min-heap):  (f_score, current_edge, path)
      │  g_scores: {edge_id: cost_from_start}
      │
      └── A* Loop:
            pop (f, current, path)
            if current == end_edge: return path
            if visited: skip
            for each outgoing connection:
              next_edge = conn.getTo()
              tentative_g = g[current] + edge_cost[next_edge]
              if tentative_g < g[next_edge]:
                h = heuristic(next_edge, end_edge)
                push (tentative_g + h, next_edge, path + [next_edge])

Constraint Applied in EVChargingEnv:
  - Cannot route from internal edges (starting with ":")
  - If vehicle is already past station position on same edge →
    force vehicle to next outgoing edge, then re-commit
```

---

### 4.6 SUMO TraCI Communication Layer

```
  Python Process                  SUMO Process
  ─────────────                  ─────────────
  traci.start([sumo, -c, ...]) ──► SUMO starts, binds TCP port
  
  Per simulation step:
  ┌────────────────────────────────────────────────────────────┐
  │ traci.simulationStep()         ← advance simulation by 1s  │
  │                                                            │
  │ Vehicle Queries:                                           │
  │   traci.vehicle.getIDList()    ← which vehicles exist?    │
  │   traci.vehicle.getTypeID()    ← is it electric_car?      │
  │   traci.vehicle.getRoadID()    ← current edge             │
  │   traci.vehicle.getSpeed()     ← current speed (m/s)      │
  │   traci.vehicle.getStopState() ← bitmask: charging=bit6   │
  │   traci.vehicle.isStopped()    ← boolean                  │
  │   traci.vehicle.getParameter() ← battery device params    │
  │                                                            │
  │ Vehicle Commands:                                          │
  │   traci.vehicle.setRoute()             ← override route   │
  │   traci.vehicle.setChargingStationStop()← dock at station │
  │   traci.vehicle.resume()               ← leave station    │
  │   traci.vehicle.setColor()             ← visual feedback  │
  │   traci.vehicle.changeTarget()         ← escape edge      │
  │                                                            │
  │ Charging Station Queries:                                  │
  │   traci.chargingstation.getIDList()    ← available IDs    │
  │   traci.chargingstation.getVehicleIDs()← who is docked?  │
  │   traci.chargingstation.getLaneID()    ← station position │
  │   traci.chargingstation.getStartPos() ← lane position     │
  │                                                            │
  │ Distance & Routing:                                        │
  │   traci.simulation.getDistanceRoad()   ← road distance    │
  │   traci.simulation.convert2D()         ← edge → XY coord  │
  │                                                            │
  │ Map Objects (Visualisation):                               │
  │   traci.poi.add() / remove()           ← floating labels  │
  │   traci.polygon.add() / setShape()     ← bars, lines      │
  └────────────────────────────────────────────────────────────┘
```

---

### 4.7 Visualization Subsystem

```
_update_visualization() [called every step when GUI=True]
│
├── 1. Get Charging Counts (TraCI-native, accurate)
│     └── traci.chargingstation.getVehicleIDs(s_id)
│         + fallback: lane stop-state bitmask check (bit 6)
│
├── 2. Get Waiting Counts
│     └── ev_states where committed_station==sid AND status!='charging'
│
├── 3. Update POI Labels  (floating text above station)
│     ├── "{s_id} CHARGE: N"  (white text)
│     └── "{s_id} QUEUE: M"   (white text, offset -10px Y)
│
├── 4. Update Dual Bar Graphs (dynamic polygon shapes)
│     ├── poly_c_{s_id}: Blue bar, height = max(1, charging * 5.0)
│     └── poly_w_{s_id}: Orange bar (Red if waiting > 3)
│
├── 5. Terminal Dashboard print (one line per step, overwritten)
│     └── "[DASHBOARD Step NNN] cs_0: C=1 Q=2 | cs_1: C=0 Q=0 ..."
│
├── 6. Tkinter Dashboard (StationDashboard)
│     └── Per-station: CHARGING (blue), WAITING (orange), waiting_list
│
└── 7. Signal Lines
      ├── Query: Yellow lines, EV → top-3 stations, decay in 2 steps
      └── Commit: Green lines, EV → committed station, 20 step lifetime,
                  line start follows car position each step

ColorManager.get_color(ev_id, ev_state) → (R, G, B, A)
  ├── battery > 75%: GREEN  (0, 255, 0, 255)
  ├── battery > 30%: YELLOW (255, 255, 0, 255)
  ├── battery > 0%:  RED    (255, 0, 0, 255)
  └── charging:      CYAN   (0, 255, 255, 255)
```

---

### 4.8 Station Manager & Queue State Machine

```
StationManager (utils/station_manager.py)
│
├── stations: dict {
│     "cs_0": { queue, power(W), edge, pos, wait_time_per_car, active }
│     ...
│     "cs_9": { ..., active=False }   ← expansion candidates
│   }
│
├── EV Station Interaction Flow:
│
│   EV battery ≤ 25%
│       │
│       ▼
│   _needs_decision() == True
│       │
│       ▼
│   Agent picks action N (1–10)
│       │
│       ▼
│   _is_station_valid_choice()  ───► station in top-3 nearest active? ──► No: ignore action
│       │ Yes
│       ▼
│   _commit_to_station(ev_id, cs_N)
│       ├── A* route → station edge
│       ├── setChargingStationStop(duration=20000)
│       ├── ev_states[ev_id]["committed_station"] = cs_N
│       └── station_manager.increment_queue(cs_N)
│               │
│               ▼
│       [EV drives to station...]
│               │
│               ▼
│   _check_charging_status()
│       ├── if at station edge AND stopped → status = "charging"
│       ├── if battery ≥ 99.5% → status = "full" → traci.vehicle.resume()
│       └── if speed > 0.5 AND not stopped → DONE
│               ├── ev_states[ev_id]["committed_station"] = None
│               ├── status = "driving"
│               └── station_manager.decrement_queue(cs_N)
│
├── Queue Redundancy Guard (Ghost Vehicle Pruning):
│     └── Every step: remove ev_id from ev_states if not in traci.vehicle.getIDList()
│
└── Methods:
      ├── handle_low_battery_signal() → responses for ALL stations (legacy)
      ├── query_specific_stations(sids) → responses for SPECIFIC stations only
      ├── get_active_station_locations() → {sid: edge} for active only
      ├── set_station_active(sid, active) → toggle for expansion study
      ├── reset_queues() → clear counts, preserve config
      ├── increment_queue() / decrement_queue()
      └── get_station_info(sid) → full station dict
```

---

## 5. Directory Structure

```
Mini-Project/
│
├── run_simulation.py           # 🚪 Main entry point (Train / Evaluate)
├── city.sumocfg                # SUMO configuration file
├── view_settings.xml           # SUMO GUI rendering settings
├── q_table.pkl                 # Persisted Q-table (binary)
│
├── env/
│   └── ev_charging_env.py      # 🧠 Core Gymnasium environment (1,125 lines)
│
├── rl/
│   ├── train.py                # Q-Learning agent + training loop
│   └── evaluate.py             # Evaluation runner with GUI
│
├── utils/
│   ├── astar_router.py         # A* shortest path (edge-graph)
│   ├── station_manager.py      # Station registry + queue state
│   ├── route_generator.py      # Random EV route XML generator
│   ├── dashboard.py            # Tkinter live dashboard
│   ├── color_manager.py        # EV RGB color coding
│   ├── plot_metrics.py         # Post-hoc metric plotter
│   └── generate_grid.py        # City grid network builder
│
├── net/
│   ├── city.net.xml            # Built SUMO road network (8×8 grid)
│   ├── city.nod.xml            # Node definitions
│   ├── city.edg.xml            # Edge definitions
│   └── build_network.bat       # Rebuild network via netconvert
│
├── routes/
│   └── ev_routes.rou.xml       # Generated EV route file (overwritten each reset)
│
├── additional/
│   └── charging_stations.add.xml # 10 charging station definitions
│
├── dataset.py                  # 📊 ACN data analysis + station selection
├── study_new_station.py        # 🔬 NHPP research simulation
├── generate_research_plots.py  # Research visualisation scripts
├── calculate_hotspot_counts.py # Hotspot counting utility
│
├── cleaned_acn_data.csv        # Real ACN charging session data
├── selected_stations.csv       # 8 statistically selected stations
├── station_profiles.json       # 24h λ-rate profiles + peak hour
├── station_selection_validation_plot.png
│
├── logs/                       # Per-episode training CSVs
├── results/                    # Study run graphs + Markdown reports
│
└── requirements.txt
```

---

## 6. Key Algorithms & Technical Details

### 6.1 Q-Learning Agent

The agent uses **tabular Q-Learning** with ε-greedy exploration:

```
Q(s, a) ← Q(s, a) + α × [r + γ × max_a' Q(s', a') − Q(s, a)]
```

| Hyperparameter | Value | Role |
|---|---|---|
| α (learning rate) | 0.1 | How fast new info overrides old |
| γ (discount factor) | 0.99 | Weight of future rewards |
| ε (exploration rate) | 0.1 | Fraction of random actions |
| Episodes (GUI) | 50 | Training rollouts |
| Episodes (headless) | 10 | Fast training without SUMO GUI |

The Q-table is a `defaultdict(lambda: np.zeros(11))` keyed by discretized state tuples. Tie-breaking in argmax is randomized to avoid deterministic lock-in.

---

### 6.2 State Observation Vector

The 21-dimensional observation space is built as:

```
obs = [battery_pct] + [dist_0, queue_0, dist_1, queue_1, ... dist_9, queue_9]
        (1 value)     (10 stations × 2 values each)
```

**Knowledge Constraints** — An EV does **not** have global awareness:
1. Distances are computed via road-network routing (not Euclidean).
2. Only the **3 nearest active stations** are queried for live queue data.
3. All other 7 slots are masked: `dist=5000.0, queue=99.0` — making them unattractive to the agent.

**Discretization** for Q-table key:
```
bin_dist(d):  0 if d < 500m  |  1 if d < 1000m  |  2 otherwise
bin_queue(q): 0 if q < 1     |  1 if q < 3       |  2 otherwise
→ state_tuple: (d0_bin, q0_bin, d1_bin, q1_bin, ...) — 14 values
```

---

### 6.3 Reward Function

```python
def _calculate_reward(ev_id):
    bat = get_battery_pct(ev_id)
    reward = -0.1                        # step penalty (always)

    if bat < 10:   reward += -50.0       # critical battery
    elif bat < 25: reward += -1.0        # low battery zone

    if status == "charging":
        reward += 50.0                   # positive: charging!

    return reward
```

The reward encourages the agent to:
- **Start charging before battery is critical** (−50 penalty deters ignoring low battery).
- **Choose efficient paths** (step penalty discourages circling or delay).
- **Reach and use charging stations** (+50 reward incentivises commitment).

---

### 6.4 Station Commitment & A\* Routing

When an EV commits to a station:

```
1. Validate: station must be in top-3 nearest AND distance < 3000m
2. A* find_route(current_edge, station_edge)
3. traci.vehicle.setRoute(ev_id, route_edges)
4. traci.vehicle.setChargingStationStop(ev_id, station_id, duration=20000)
5. ev_states[ev_id]["committed_station"] = station_id
6. station_manager.increment_queue(station_id)
```

**Edge Cases Handled:**
- **Already past station**: If `lane_position > station_pos - 10m`, force vehicle to next edge and re-route.
- **Internal edge** (starts with `:`): Routing is skipped; wait for valid edge.
- **Stuck detection**: If vehicle speed < 0.5 m/s for 60 continuous steps while committed → force un-commit and allow re-decision.
- **Routing failure**: If A* returns `None`, committed station is cleared; vehicle resumes roaming.

---

### 6.5 NHPP Route Generation

Each station's demand is modelled as a **Non-Homogeneous Poisson Process**:

```
P(arrival in second t) = λ_h(t) × DEMAND_SCALE / 3600

where:
  h(t)  = floor((t + start_offset) / 3600) mod 24
  λ_h   = avg hourly arrival rate from ACN dataset
  DEMAND_SCALE = 10   (amplification factor for meaningful simulation load)
```

**Vehicle initialisation:**
- `HOTSPOT` vehicles: initial SoC ~ N(0.45, 0.1), clipped to [0.25, 0.65] — ensures charging demand
- `BACKGROUND` vehicles: initial SoC ~ N(0.65, 0.1), clipped to [0.40, 0.90] — normal fleet

**Simulation window**: only `h*−1` to `h*+2` (4 hours = 14,400 seconds), targeting peak congestion.

---

### 6.6 PAR-Based Station Selection

**Peak-to-Average Ratio** (PAR) measures load burstiness:

```
PAR = max(λ_0, λ_1, ..., λ_23) / mean(λ_0, λ_1, ..., λ_23)

Selection criteria:
  - Only stations with ≥ 50 total sessions contribute valid PAR scores
  - High-load (top 20%): sorted by PAR desc → most congestion-prone
  - Medium-load (middle 60%): window ±10 around median utilisation
  - Low-load (bottom 20%): total sessions ≥ 10 → underutilised but real
```

Diversity enforcement via `pick_diverse_stations()`:
- Avoids two stations from the same cluster (same `station_id` prefix).
- Balances site representation (JPL vs. Caltech).

---

## 7. Data Sources & Preprocessing

### ACN-Data (Adaptive Charging Network)

Source: **Caltech ACN-Data** — a publicly available EV charging dataset.

| Field | Description |
|-------|-------------|
| `station_id` | Unique charger identifier (e.g. `1-1-178-824` for JPL site) |
| `start_time` | Session start timestamp (UTC) |
| `active_duration_sec` | Active charging duration in seconds |
| `site` | Physical site: `JPL` (Jet Propulsion Lab) or `Caltech` |

**Preprocessing Steps (`dataset.py`)**:
1. Parse `start_time` to `datetime`.
2. Derive `active_duration_hours = active_duration_sec / 3600`.
3. Compute `cluster_proxy` from station ID prefix for diversity selection.
4. Normalise hourly counts by `total_days` to get `λ_h` (arrivals per hour).

**8 Selected Stations:**

| Station ID | Site | Category | PAR | Peak λ_h |
|---|---|---|---|---|
| 1-1-178-824 | JPL | High-load | 11.3 | 0.56 cars/hr |
| 1-1-193-816 | JPL | High-load | 11.1 | 0.54 cars/hr |
| 1-1-193-820 | JPL | High-load | 10.8 | 0.57 cars/hr |
| 1-1-179-813 | JPL | Medium-load | — | 0.44 cars/hr |
| 1-1-191-808 | JPL | Medium-load | — | 0.40 cars/hr |
| 1-1-191-786 | JPL | Medium-load | — | 0.53 cars/hr |
| 2-39-130-564 | Caltech | Low-load | — | — |
| 2-39-128-562 | Caltech | Low-load | — | — |

---

## 8. Configuration Reference

### Environment Parameters (`env/ev_charging_env.py`)

| Parameter | Default | Description |
|---|---|---|
| `num_vehicles` | `15` | Number of EVs per episode (in `reset()`) |
| `low_battery_threshold` | `25` | Battery % at which decision is triggered |
| `charging_time` | `300` | Legacy fixed charge duration (overridden by SUMO) |
| `action_space_size` | `11` | Discrete: 0=keep, 1–10=cs_0…cs_9 |
| `observation_space_size` | `21` | 1 battery + 10×(dist, queue) |
| `max_steps` | `20000` | Steps before episode truncation |
| `stuck_timeout` | `60` | Steps before forcing stuck-EV un-commit |
| `commitment_range` | `3000m` | Max distance for valid station choice |
| `battery_capacity` | `15000 Wh` | EV battery capacity (SUMO param) |

### Station Configuration (`utils/station_manager.py`)

| Station | Edge | Power | Status |
|---|---|---|---|
| cs_0 | `e_n_4_4_to_n_4_5` | 20 kW | ✅ Active |
| cs_1 | `e_n_5_5_to_n_5_4` | 20 kW | ✅ Active |
| cs_2 | `e_n_3_3_to_n_3_4` | 20 kW | ✅ Active |
| cs_3 | `e_n_6_6_to_n_6_5` | 20 kW | ✅ Active |
| cs_4 | `e_n_2_2_to_n_2_3` | 20 kW | ✅ Active |
| cs_5 | `e_n_0_0_to_n_0_1` | 20 kW | ✅ Active |
| cs_6 | `e_n_7_7_to_n_7_6` | 20 kW | ✅ Active |
| cs_7 | `e_n_4_1_to_n_4_2` | 20 kW | ⚪ Disabled (expansion) |
| cs_8 | `e_n_7_2_to_n_7_3` | 20 kW | ⚪ Disabled (expansion) |
| cs_9 | `e_n_0_2_to_n_0_3` | 20 kW | ⚪ Disabled (expansion) |

### Reward Tuning (`_calculate_reward`)

| Condition | Reward Δ | Intent |
|---|---|---|
| Always | `−0.1` | Step efficiency penalty |
| Battery < 25% | `−1.0` | Discourage ignoring threshold |
| Battery < 10% | `−50.0` | Critical emergency penalty |
| Status = charging | `+50.0` | Incentivise reaching station |

---

## 9. Running the Project

### Prerequisites

```bash
# 1. Install SUMO (https://sumo.dlr.de/docs/Downloads.php)
#    Set environment variable:
set SUMO_HOME=C:\Program Files (x86)\Eclipse\Sumo

# 2. Install Python dependencies
pip install -r requirements.txt
```

**`requirements.txt`**:
```
gymnasium
numpy
pandas
matplotlib
```

> **Note**: `traci` and `sumolib` are bundled with SUMO. Ensure `%SUMO_HOME%\tools` is on your PYTHONPATH.

### Option A — RL Training & Evaluation

```bash
# Unified launcher (auto-detects SUMO, builds network if needed)
python run_simulation.py
```

Presents a menu:
```
1. Train Agent (50 episodes with GUI)
2. Evaluate Agent (GUI — uses saved q_table.pkl)
3. Train Agent (Headless — 10 episodes, faster)
```

### Option B — Research Study (NHPP Hotspot Analysis)

```bash
# Step 1: Generate station profiles from ACN data
python dataset.py

# Step 2: Run the infrastructure study
python study_new_station.py
```

Study menu:
```
1. Baseline Simulation (7-station network)
2. Infrastructure Expansion:
   A. Near cs_0/cs_1 (High-load area) → activates cs_7
   B. Near cs_3/cs_4 (Medium-load area) → activates cs_8
   C. Network balancing expansion → activates cs_9
```

### Option C — Standalone Route Generation

```bash
python -c "from utils.route_generator import generate_random_routes; generate_random_routes(20)"
```

### Option D — Network Rebuild

```bash
cd net
build_network.bat
# OR manually:
netconvert --node-files city.nod.xml --edge-files city.edg.xml --output-file city.net.xml --tls.guess
```

---

## 10. Output & Artefacts

| File | Generated By | Content |
|---|---|---|
| `q_table.pkl` | `rl/train.py` | Serialised Q-table (pickle) |
| `logs/training_log_<ts>.csv` | `rl/train.py` | Per-episode training metrics |
| `selected_stations.csv` | `dataset.py` | 8 stations with statistical parameters |
| `station_profiles.json` | `dataset.py` | 24h λ-rate vectors + global peak hour |
| `station_selection_validation_plot.png` | `dataset.py` | 3-panel validation histograms |
| `results/<run>_queues.png` | `study_new_station.py` | Queue lengths over simulation time |
| `results/<run>_utilization.png` | `study_new_station.py` | Station busy-% bar chart |
| `results/<run>_battery.png` | `study_new_station.py` | Fleet average SoC over time |
| `results/<run>_G4_peak_queue.png` | `study_new_station.py` | Worst-station queue peak detail |
| `results/<run>_G5_utilization_time.png` | `study_new_station.py` | Temporal comparison (High/Med/Low) |
| `results/<run>_G6_wait_distribution.png` | `study_new_station.py` | Wait time histogram |
| `results/<run>_Detailed_Report.md` | `study_new_station.py` | Full Markdown research report |

---

## 11. Research Study Module

`study_new_station.py` implements a **controlled digital twin experiment**:

### Study Design

```
                ┌──────────────────────────────────────┐
                │   NHPP Route File (DEMAND)            │
                │   Based on ACN real λ_h profiles      │
                └──────────────┬───────────────────────┘
                               │
              ┌────────────────┴─────────────────┐
              ▼                                   ▼
     CONDITION A: Baseline            CONDITION B: +1 Station
     (cs_0…cs_6 active)              (cs_7, cs_8, or cs_9 added)
              │                                   │
              ▼                                   ▼
     run_experiment() ────────────────► generate_analysis()
              │                                   │
              └────────────── compare ────────────┘
                    avg_queue  |  max_queue  |  avg_wait
                    utilization  |  critically_low_battery
```

### Metrics Collected

| Metric | Description |
|---|---|
| `avg_queue` | Mean queue length per station per step |
| `max_queue` | Worst observed queue at any station |
| `avg_wait_time_s` | Mean time an EV spends committed but not charging |
| `max_wait_time_s` | Worst-case wait |
| `utilization_%` | % of steps where station queue > 0 |
| `vehicles_charged` | Unique EVs that completed a charge session |
| `critically_low` | EVs ending with < 10% battery (failure cases) |

### Research Dimensions Suggested

1. **Gini Coefficient of wait times** — Network fairness index.
2. **P95 Latency** — 95th percentile wait (what drivers actually "feel").
3. **Energy Throughput** — kWh delivered vs. station capacity.
4. **Cluster Impact** — JPL vs. Caltech site behaviour under same demand.

---

## 12. Extension Guide

### Add More Charging Stations

1. Add entry to `utils/station_manager.py::stations` dict.
2. Add physical `<chargingStation>` element to `additional/charging_stations.add.xml`.
3. Increase `action_space_size` in `EVChargingEnv.__init__()`.
4. Update `observation_space_size` (add 2 per station: dist + queue).
5. Add `elif action == N: target_station = "cs_N"` in `_apply_action()`.
6. Update `ordered_ids` list in `_get_observation()`.

### Replace Q-Learning with Deep RL (DQN / PPO)

The environment is **fully Stable-Baselines3 compatible**. Replace the training loop with:

```python
from stable_baselines3 import DQN
model = DQN("MlpPolicy", env, verbose=1)
model.learn(total_timesteps=100_000)
```

Note: The multi-agent `obs_dict` / `action_dict` interface must be wrapped in a single-agent adapter first.

### Change the Road Network

1. Export a city from [OSMWebWizard](https://sumo.dlr.de/docs/Tutorials/OSMWebWizard.html) or edit `net/city.nod.xml` + `net/city.edg.xml`.
2. Run `netconvert` to rebuild `city.net.xml`.
3. Update station edges in `StationManager.stations` to valid edge IDs from the new network.

### Implement Dynamic Pricing

Add a pricing method to `StationManager`:
```python
def get_dynamic_price(self, station_id):
    q = self.stations[station_id]["queue"]
    return BASE_PRICE * (1 + 0.1 * q)  # surge pricing
```

Include price in the observation vector and let the agent optimise cost vs. wait time.

---

## 13. Dependency Reference

| Package | Version | Role |
|---|---|---|
| `sumo` | ≥ 1.18 | Traffic simulation engine |
| `traci` | (SUMO bundled) | TraCI Python API |
| `sumolib` | (SUMO bundled) | Network file parsing, sumolib.net.readNet() |
| `gymnasium` | ≥ 0.28 | RL environment interface |
| `numpy` | ≥ 1.24 | Array operations, Q-table |
| `pandas` | ≥ 2.0 | Dataset loading, step log DataFrames |
| `matplotlib` | ≥ 3.7 | Research graph generation |
| `tkinter` | (Python std) | Live dashboard window |
| `pickle` | (Python std) | Q-table serialisation |
| `heapq` | (Python std) | A* priority queue |
| `json` | (Python std) | station_profiles.json I/O |

### Environment Variable

```bash
# Windows (set once)
setx SUMO_HOME "C:\Program Files (x86)\Eclipse\Sumo"

# Or auto-detected by run_simulation.py from common install paths:
# C:\Program Files (x86)\Eclipse\Sumo
# C:\Program Files\Eclipse\Sumo
# C:\Users\<user>\AppData\Local\Eclipse\Sumo
```

---

*Generated documentation for EV Charging Station Queue Management — April 2026.*
