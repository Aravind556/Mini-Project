# Signal-Based Queue Management Implementation Plan

## Objective
Implement a realistic "Signal-Based" communication protocol where EVs broadcast a "Low Battery" signal to nearby charging stations. Stations respond with real-time wait estimates, which update immediately as other cars commit, allowing subsequent cars to make informed decisions based on current queue lengths and estimated wait times.

## Core Components

### 1. Verification of "Signal" Logic
- **Current State**: The `StationManager` has a placeholder `handle_low_battery_signal`.
- **Proposed Enahncement**: 
  - **Broadcast**: When an EV's battery drops below 25%, it triggers a broadcast to all stations.
  - **Filtering**: The `StationManager` will calculate the distance from the EV to each station and return a sorted list of "Relevant Stations" (e.g., top 3 nearest or within a radius), simulating a localized broadcast.
  - **Payload**: The signal payload will include `EV_ID`, `Location`, and `Battery_Level`.

### 2. Station "Real-Time" Response
- **Logic**: Each station will maintain a precise `total_wait_time` based on:
  - `Charging_Cars`: Number of cars currently connected (fetched via TraCI).
  - `Waiting_Cars`: Number of cars en route (committed but not arrived).
  - `Average_Charge_Time`: A configurable constant (e.g., 5 minutes per car).
- **Calculation**: `Estimated_Wait = (Charging_Cars + Waiting_Cars) * Avg_Charge_Time`.
- **Response**: The station replies to the EV with `{Station_ID, Queue_Length, Estimated_Wait, Distance}`.

### 3. Immediate "Waiting" Counter Updates
- **Critical Requirement**: "When other cars see this...".
- **Implementation**: 
  - The moment an EV selects a station (Action), the environment **immediately** calls `StationManager.increment_queue(station_id)`.
  - This updates the shared state *before* the next simulation step completes.
  - **Concurrency Handling**: In the simulation loop, if multiple cars need a decision in the exact same step, they currently see the same state. To strictly enforce "sequential visibility", we will explore iterating through agents sequentially within the `step()` function, allowing the second car to see the first car's commitment immediately.

### 4. Visualization (Signal Lines)
- **Visual Feedback**: When a signal is sent, we will draw a temporary colored line in the SUMO GUI from the EV to the responding stations.
  - **Yellow Line**: "Ping" / Request sent.
  - **Green Line**: "Commitment" / Confirmed path to chosen station.
- This satisfies the "User sees the signal" aspect of the simulation.

## Workflow

1.  **EV Loop**: Check Battery % every step.
2.  **Trigger**: If `< 25%` and `not_committed`:
    - **Step 2.1**: Call `station_manager.broadcast_request(ev_id, ev_pos)`.
    - **Step 2.2**: `StationManager` computes distances, sorts by proximity, and returns `[Station_A, Station_B, ...]`.
    - **Step 2.3**: Agent receives this data in `Observation`.
3.  **Decision**: Agent picks best station (e.g., `Station_A`) based on `Min(Distance + Wait_Time_Cost)`.
4.  **Commitment**: 
    - **Step 4.1**: `Station_A` queue counter increments **instantly**.
    - **Step 4.2**: EV status updates to `Committed`.
    - **Step 4.3**: A green line is drawn from EV to `Station_A`.
5.  **Next EV**: If another EV queries in the next millisecond (or next step), it sees the updated queue for `Station_A`.

## Files to Modify
1.  `utils/station_manager.py`: Enhance `handle_low_battery_signal` to filter/sort by distance and return precise wait times.
2.  `env/ev_charging_env.py`:
    - Update `_get_observation` to use the new "Filtered" signal response.
    - Implement the "Visual Line" drawing using `traci.polygon.add`.
    - Verify `_commit_to_station` updates the queue immediately.
3.  `rl/train.py`: (No major changes needed, as it relies on the environment's observation).

## Next Steps
- Approve this plan to proceed with code modifications.
