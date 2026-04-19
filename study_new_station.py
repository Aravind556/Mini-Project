import os
import sys
import numpy as np
import matplotlib.pyplot as plt
from collections import defaultdict
import pandas as pd
import json
import random
# import seaborn as sns

from datetime import datetime

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from env.ev_charging_env import EVChargingEnv
from rl.train import QLearningAgent, discretize_state

# --- CONFIGURATION ---
STATION_MAPPING = {
    '1-1-178-824': 'cs_0', # High Load (0.55)
    '1-1-193-816': 'cs_1', # High Load (0.54)
    '1-1-179-813': 'cs_2', # Medium Load (0.43)
    '1-1-191-808': 'cs_3', # Medium Load (0.39)
    '1-1-193-820': 'cs_4', # Changed to Medium-High (0.56) -> Wait, 820 is also High.
    # Let's use the actual Medium profiles for 2, 3, 4
    '1-1-179-813': 'cs_2',
    '1-1-191-808': 'cs_3',
    '1-1-191-786': 'cs_4', # We have to use what we have, but labeling it clearly.
    '2-39-130-564': 'cs_5', # Low Load
    '2-39-128-562': 'cs_6'  # Low Load
}

# Pre-defined Station Edges (Extracted from additional/charging_stations.add.xml)
STATION_EDGES = {
    'cs_0': 'e_n_4_4_to_n_4_5', # High (Center)
    'cs_1': 'e_n_5_5_to_n_5_4', # High (Center)
    'cs_2': 'e_n_3_3_to_n_3_4', # Medium (Mid)
    'cs_3': 'e_n_6_6_to_n_6_5', # Medium (Mid)
    'cs_4': 'e_n_2_2_to_n_2_3', # Medium (Mid)
    'cs_5': 'e_n_0_0_to_n_0_1', # Low (NW Corner)
    'cs_6': 'e_n_7_7_to_n_7_6', # Low (SE Corner)
    'cs_7': 'e_n_4_1_to_n_4_2',
    'cs_8': 'e_n_7_2_to_n_7_3',
    'cs_9': 'e_n_0_2_to_n_0_3'
}

def load_profiles():
    try:
        with open("station_profiles.json", "r") as f:
            data = json.load(f)
        return data
    except FileNotFoundError:
        print("Error: station_profiles.json not found. Run dataset.py first.")
        sys.exit(1)

def generate_nhpp_routes(profiles, h_star, duration_seconds=14400, output_file="routes/ev_routes.rou.xml"):
    """
    Generates a SUMO route file based on Non-Homogeneous Poisson Process.
    TARGETED SPAWNING: 
    1. 10 Background agents spawn all around the map.
    2. Hotspot agents spawn AT station edges during peak, prefixed by station ID.
    """
    print(f"[Generator] generating NHPP routes for peak h*={h_star}...")
    
    start_hour = h_star - 1
    if start_hour < 0: start_hour = 0
    
    vehicles = []
    
    # 1. Parse edges first to have a list for background cars
    import xml.etree.ElementTree as ET
    edges = []
    known_valid_edges = list(STATION_EDGES.values())
    
    try:
        tree = ET.parse("net/city.net.xml")
        root = tree.getroot()
        for edge in root.findall('edge'):
            eid = edge.get('id')
            if eid and not eid.startswith(":"):
                edges.append(eid)
    except:
        print("Warning: Could not parse net.xml for edges. Using Station Edges as fallback.")
        edges = known_valid_edges

    if not edges:
        edges = known_valid_edges

    # 2. Add 10 BACKGROUND vehicles SPAWNED AT THE 4 CORNERS
    # This proves routing capability from outside the 'Cluster Bias' area
    total_vehicles = 0
    # Corner Nodes: (0,0), (0,7), (7,0), (7,7)
    # Search for edges starting/ending at these border nodes
    corner_edges = [e for e in edges if "n_0_0" in e or "n_0_7" in e or "n_7_0" in e or "n_7_7" in e]
    if not corner_edges: corner_edges = edges # Fallback

    for i in range(10):
        src = random.choice(corner_edges)
        vid = f"BACKGROUND_{i}"
        vehicles.append((1, vid, src))
        total_vehicles += 1

    # SIMULATION SCALING for peak:
    # 60.0 was way too high (gridlock). 10.0 is a strong hotspot (10x real data).
    DEMAND_SCALE = 10.0
    
    # 3. Add STATION-PREFIXED Hotspot vehicles during peak loop
    for station_id, hourly_lambdas in profiles["profiles"].items():
        if station_id not in STATION_MAPPING: continue
        
        sim_cs_id = STATION_MAPPING[station_id]
        target_edge = STATION_EDGES.get(sim_cs_id, "E0")
        
        for step in range(duration_seconds):
            current_sim_hour = (start_hour * 3600 + step) // 3600
            hour_idx = int(current_sim_hour % 24)
            
            rate = hourly_lambdas[hour_idx] * DEMAND_SCALE
            p = rate / 3600.0
            
            if random.random() < p:
                depart_time = step
                # Prefix with Station ID as requested
                vid = f"{sim_cs_id}_HOTSPOT_{step}"
                vehicles.append((depart_time, vid, target_edge))
                total_vehicles += 1

    vehicles.sort(key=lambda x: x[0])
    
    # 4. Write to XML
    with open(output_file, "w") as f:
        f.write('<routes>\n')
        f.write('    <vType id="electric_car" accel="2.5" decel="4.5" sigma="0.5" length="4.5" minGap="2.5" maxSpeed="55.0" guiShape="evehicle" emissionClass="Energy/unknown">\n')
        f.write('        <param key="has.battery.device" value="true"/>\n')
        f.write('        <param key="device.battery.capacity" value="15000"/>\n')
        f.write('        <param key="maximumPower" value="1000"/>\n')
        f.write('        <param key="mass" value="1000"/>\n')
        f.write('        <param key="frontSurfaceArea" value="2.0"/>\n')
        f.write('        <param key="airDragCoefficient" value="0.3"/>\n')
        f.write('        <param key="constantPowerIntake" value="25000"/>\n')
        f.write('        <param key="propulsionEfficiency" value="0.9"/>\n')
        f.write('    </vType>\n')
        
        for depart, vid, src in vehicles:
            dst = random.choice(edges)
            while dst == src and len(edges) > 1:
                dst = random.choice(edges)
                
            # Low battery initialization for agents
            max_cap = 15000
            # Hotspot cars get low battery; Background cars get normal battery
            if "_HOTSPOT_" in vid:
                # Slightly higher buffer (45%) to survive reasonable queues
                initial_soc = np.clip(np.random.normal(0.45, 0.1), 0.25, 0.65)
            else:
                initial_soc = np.clip(np.random.normal(0.65, 0.1), 0.40, 0.90)
                
            initial_charge = int(max_cap * initial_soc)
            
            f.write(f'    <trip id="{vid}" type="electric_car" depart="{depart}" from="{src}" to="{dst}">\n')
            f.write(f'        <param key="device.battery.charge" value="{initial_charge}"/>\n')
            f.write('    </trip>\n')
            
        f.write('</routes>')
    
    print(f"[Generator] Created {output_file} with {total_vehicles} total vehicles (10 Background + Targeted Hotspots).")
    return total_vehicles

def generate_analysis(log_data, run_name="simulation_results", output_dir="results"):
    """
    Generates detailed graphs and a comprehensive report from simulation logs.
    """
    if not log_data:
        print("[Analysis] No log data to analyze.")
        return

    os.makedirs(output_dir, exist_ok=True)
    df = pd.DataFrame(log_data)
    
    print(f"[Analysis] Processing {len(df)} log entries for {run_name}...")
    
    # 1. Preprocessing
    unique_timesteps = df['timestep'].unique()
    stations = [col.replace('_queue', '') for col in df.columns if '_queue' in col]
    step_df = df.drop_duplicates(subset=['timestep']).sort_values('timestep') # One row per time step
    
    # 2. Graph: Queue Lengths Over Time
    plt.figure(figsize=(12, 6))
    for station in stations:
        plt.plot(step_df['timestep'], step_df[f'{station}_queue'], label=station, alpha=0.7)
    
    plt.title(f"Station Queue Lengths Over Time - {run_name}")
    plt.xlabel("Simulation Step (s)")
    plt.ylabel("Queue Length")
    plt.legend()
    plt.grid(True, alpha=0.3)
    queue_plot_path = os.path.join(output_dir, f"{run_name}_queues.png")
    plt.savefig(queue_plot_path)
    plt.close()
    
    # 3. New Graph: Station Utilization Bar Chart
    util_data = {}
    for station in stations:
        # Utilization = % of time queue > 0 (meaning busy or waiting)
        busy_steps = step_df[step_df[f'{station}_queue'] > 0].shape[0]
        util_data[station] = (busy_steps / len(step_df)) * 100

    plt.figure(figsize=(10, 6))
    plt.bar(util_data.keys(), util_data.values(), color='skyblue')
    plt.title(f"Station Utilization Percentage - {run_name}")
    plt.ylabel("Utilization % (Busy/Queue > 0)")
    plt.grid(axis='y', alpha=0.3)
    util_plot_path = os.path.join(output_dir, f"{run_name}_utilization.png")
    plt.savefig(util_plot_path)
    plt.close()

    # --- RESEARCH SECTION B PLOTS ---

    # 4. Graph 4: Queue Length vs Time (Worst Station Peak Window)
    # Find worst station by max queue
    worst_station = max(stations, key=lambda s: step_df[f'{s}_queue'].max())
    
    # Identify Peak (h* is 6:00, so window is 3600-14400)
    # Let's take the window where current_q > 0
    plt.figure(figsize=(10, 6))
    plt.plot(step_df['timestep'], step_df[f'{worst_station}_queue'], color='red', linewidth=2)
    plt.fill_between(step_df['timestep'], step_df[f'{worst_station}_queue'], color='red', alpha=0.1)
    plt.title(f"Graph 4: Hotspot Formation (Worst Station: {worst_station})", fontsize=14)
    plt.xlabel("Simulation Time (s)", fontsize=12)
    plt.ylabel("Queue Length", fontsize=12)
    plt.grid(True, alpha=0.3)
    g4_path = os.path.join(output_dir, f"{run_name}_G4_peak_queue.png")
    plt.savefig(g4_path)
    plt.close()

    # 5. Graph 5: Utilization vs Time (Heterogeneity)
    # Pick one of each
    h_st = 'cs_0' # High
    m_st = 'cs_3' # Medium (New)
    l_st = 'cs_6' # Low
    
    plt.figure(figsize=(12, 6))
    for st, label, color in [(h_st, 'High', 'red'), (m_st, 'Medium', 'orange'), (l_st, 'Low', 'green')]:
        if f'{st}_queue' in step_df.columns:
            # Binary utilization: 1 if queue > 0, else 0. Use rolling window for smoother visual.
            util_series = (step_df[f'{st}_queue'] > 0).astype(int).rolling(window=300, min_periods=1).mean() * 100
            plt.plot(step_df['timestep'], util_series, label=f"{label} Load ({st})", color=color)
            
    plt.title("Graph 5: Temporal Station Utilization (Moving Average)", fontsize=14)
    plt.xlabel("Simulation Steps (s)", fontsize=12)
    plt.ylabel("Active Utilization %", fontsize=12)
    plt.legend()
    plt.grid(True, alpha=0.3)
    g5_path = os.path.join(output_dir, f"{run_name}_G5_utilization_time.png")
    plt.savefig(g5_path)
    plt.close()

    # 4. Graph: Battery Profile
    plt.figure(figsize=(12, 6))
    avg_bat = df.groupby('timestep')['battery'].mean()
    plt.plot(avg_bat.index, avg_bat.values, color='green', label='Avg Fleet Battery %')
    plt.axhline(y=20, color='red', linestyle='--', label='Critical Threshold (20%)')
    plt.title(f"Average Fleet Battery SoC - {run_name}")
    plt.xlabel("Simulation Step (s)")
    plt.ylabel("Battery %")
    plt.legend()
    plt.grid(True, alpha=0.3)
    bat_plot_path = os.path.join(output_dir, f"{run_name}_battery.png")
    plt.savefig(bat_plot_path)
    plt.close()
    
    # 5. Station-Specific Detailed Metrics
    station_stats = {}
    for station in stations:
        # Unique cars that committed to this station
        served_ids = df[df['target'] == station]['ev_id'].unique()
        # Avg queue length
        avg_q = step_df[f'{station}_queue'].mean()
        # Max queue length
        max_q = step_df[f'{station}_queue'].max()
        
        station_stats[station] = {
            "served": len(served_ids),
            "avg_queue": avg_q,
            "max_queue": max_q,
            "utilization": util_data[station]
        }

    # 6. EV-Specific Detailed Metrics
    ev_stats = {}
    all_evs = df['ev_id'].unique()
    for ev in all_evs:
        ev_data = df[df['ev_id'] == ev]
        committed_steps = ev_data[ev_data['target'] != 'None']
        charging_steps = ev_data[ev_data['status'] == 'charging']
        
        wait_steps = len(committed_steps) - len(charging_steps)
        if wait_steps < 0: wait_steps = 0
        
        did_charge = len(charging_steps) > 0
        final_bat = ev_data.iloc[-1]['battery']
        
        ev_stats[ev] = {
            "wait_time_s": wait_steps,
            "charge_time_s": len(charging_steps),
            "did_charge": did_charge,
            "final_battery": final_bat
        }
        
    stats_df = pd.DataFrame.from_dict(ev_stats, orient='index')

    # 6. Graph 6: Waiting Time Distribution (Baseline)
    plt.figure(figsize=(10, 6))
    wait_times = stats_df['wait_time_s'] / 60.0 # in minutes
    plt.hist(wait_times, bins=20, color='purple', alpha=0.6, label='Wait Time Dist')
    plt.title("Graph 6: Vehicle Waiting Time Distribution", fontsize=14)
    plt.xlabel("Wait Time (Minutes)", fontsize=12)
    plt.ylabel("Number of Vehicles", fontsize=12)
    plt.grid(True, alpha=0.2)
    g6_path = os.path.join(output_dir, f"{run_name}_G6_wait_distribution.png")
    plt.savefig(g6_path)
    plt.close()

    avg_wait = stats_df['wait_time_s'].mean()
    max_wait = stats_df['wait_time_s'].max()
    total_charged = stats_df['did_charge'].sum()
    critically_low = stats_df[stats_df['final_battery'] < 10].shape[0]
    
    # 7. Generate Comprehensive Markdown Report
    report_content = f"""# Detailed Research Study Report: {run_name}
Date: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## 1. Global Performance Metrics
- **Total Fleet Size**: {len(all_evs)} vehicles
- **Successful Charging Sessions**: {total_charged} ({(total_charged/len(all_evs)*100):.1f}%)
- **Average Fleet Delay**: {avg_wait:.1f} seconds per vehicle
- **Worst-Case Delay**: {max_wait} seconds
- **Energy Deficit Risk**: {critically_low} vehicles ended with <10% battery

## 2. Charging Station Bottleneck Analysis
| Station ID | Unique Cars Served | Avg Queue | Max Queue | Utilization % |
|------------|---------------------|-----------|-----------|---------------|
"""
    for sid, sdata in station_stats.items():
        report_content += f"| {sid} | {sdata['served']} | {sdata['avg_queue']:.2f} | {sdata['max_queue']} | {sdata['utilization']:.1f}% |\n"

    report_content += f"""
### 📊 Research Graph 4: Hotspot Formation
Detailed look at the worst station ({worst_station}) and its queue dynamics.
![Graph 4]({os.path.basename(g4_path)})

### 📊 Research Graph 5: Heterogeneous Utilization
Comparison of High, Medium, and Low load station behaviors.
![Graph 5]({os.path.basename(g5_path)})

## 3. Waiting Time Distribution
Crucial for understanding the impact on infrastructure and driver frustration.
![Graph 6]({os.path.basename(g6_path)})

## 4. Fleet Battery Health
![Battery Graph]({os.path.basename(bat_plot_path)})

## 5. Critical Failures & Anomalies
Vehicles that experienced extreme wait times (>600s) or critical battery depletion (<5%):
"""
    anomalies = stats_df[(stats_df['wait_time_s'] > 600) | (stats_df['final_battery'] < 5)]
    if not anomalies.empty:
        report_content += "\n| EV ID | Wait Time (s) | Final Battery % | Status |\n"
        report_content += "|---|---|---|---|\n"
        for ev, row in anomalies.iterrows():
            status = "CRITICAL BATT" if row['final_battery'] < 5 else "EXTREME DELAY"
            report_content += f"| {ev} | {row['wait_time_s']} | {row['final_battery']:.1f} | {status} |\n"
    else:
        report_content += "\nNo critical anomalies (Wait > 10m or Battery < 5%) detected.\n"
        
    report_content += """
## 💡 Research Support & Suggestions
To strengthen your study, consider adding these analysis dimensions:
1. **Gini Coefficient of Wait Times**: Measures the "Fairness" of the charging network. A high Gini indicates that a few users suffer significantly while others don't.
2. **Cluster Impact**: Analyze if Caltech vs JPL sites behave differently under the same global demand.
3. **P95 Latency**: Instead of average wait, focus on the 95th percentile, which is what drivers actually "feel" in worst-case scenarios.
4. **Energy Throughput**: Total kWh delivered per station vs its capacity to identify under-utilized capital investment.
"""

    report_file = os.path.join(output_dir, f"{run_name}_Detailed_Report.md")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report_content)
        
    print(f"[Analysis] Detailed study findings saved to: {report_file}")
    print(f"[Analysis] Graphs saved to: {output_dir}")
    print(f"[Analysis] Graphs saved to: {output_dir}")

def run_experiment(env, agent, description, episode_count=1):
    """
    Runs the simulation and returns the FULL log data from the environment.
    """
    # Cleanup Threshold (End of Window)
    HOTSPOT_WINDOW_END = 14400 
    
    peak_seconds = 3600 # Peak starts 1 hour (3600s) after sim start
    has_announced_peak = False
    spawned_ids = set()
    
    # Store logs for all episodes
    all_episode_logs = []
    
    for ep in range(episode_count):
        print(f"\n>>> SIMULATION START: {description} <<<")
        obs_dict, info = env.reset(options={"skip_route_gen": True}) 
        done = False
        spawned_ids = set() # Reset for each episode
        
        while not done:
            # Timing Notification
            if not has_announced_peak and env.sim_step >= peak_seconds:
                print(f"\n[TIME] Step {env.sim_step}s: ENTERING PEAK HOUR (Hotspot Intensifying)...")
                has_announced_peak = True

            # 1. Spawn Notification Logic
            import traci
            try:
                current_vehs = set(traci.vehicle.getIDList())
                new_vehs = current_vehs - spawned_ids
                for v in new_vehs:
                    if "_HOTSPOT_" in v:
                        sid = v.split("_HOTSPOT_")[0]
                        print(f"[SPAWN] Hotspot vehicle detected for {sid} at step {env.sim_step}")
                spawned_ids.update(new_vehs)
            except:
                pass

            # 2. Hotspot Cleanup Logic
            if env.sim_step == HOTSPOT_WINDOW_END - 500:
                print(f"\n[TIME] Step {env.sim_step}s: CLOSING PEAK WINDOW. Depleting Hotspot Vehicles soon...")
                
            # 2. Study Limit Visualization (Optional cleanup handled by truncation)
            if env.sim_step == HOTSPOT_WINDOW_END - 500:
                print(f"\n[TIME] Step {env.sim_step}s: CLOSING PEAK WINDOW. Transitioning to end-of-study...")

            action_dict = {}
            for ev_id, obs in obs_dict.items():
                state = discretize_state(obs)
                action = agent.get_action(state)
                action_dict[ev_id] = action
            
            # Execute
            next_obs_dict, _, terminated, truncated, _ = env.step(action_dict)
            
            # Study Limit: Stop shortly after hotspot window ends to save time
            study_truncated = env.sim_step >= 15000
            
            done = terminated or truncated or study_truncated
            obs_dict = next_obs_dict
            
        # End of Episode - Capture logs
        print(f"[Experiment] Episode {ep+1} complete. Capturing logs...")
        if hasattr(env, 'step_logs'):
            all_episode_logs.extend(env.step_logs)
        else:
            print("Warning: Environment does not have 'step_logs' attribute.")
            
    return all_episode_logs

def run_study():
    print("=== DYNAMIC STATION MARL STUDY (NHPP Hotspot Analysis) ===")
    
    # 1. Interactive Menu
    print("\n" + "="*40)
    print("   CHARGING INFRASTRUCTURE STUDY MENU")
    print("="*40)
    print("1. Baseline Simulation (Current 7-Station Hotspots)")
    print("2. Infrastructure Expansion (Add 1 New Strategic Station)")
    
    choice = input("\nSelect Option (1-2): ")
    
    selected_new_station = None
    run_name = "Baseline_Sim"
    
    if choice == "2":
        print("\n--- Expansion Strategy ---")
        print("A. Mitigate High-Load Hotspots (Near cs_0/cs_1)")
        print("B. Support Medium-Load Growth (Near cs_3/cs_4)")
        print("C. Balanced Network expansion  (Near cs_6 area)")
        loc_choice = input("\nSelect Location (A, B, or C): ").upper()
        
        if loc_choice == "A":
            selected_new_station = "cs_7"
            run_name = "Expansion_High_Load"
        elif loc_choice == "B":
            selected_new_station = "cs_8"
            run_name = "Expansion_Medium_Load"
        elif loc_choice == "C":
            selected_new_station = "cs_9"
            run_name = "Expansion_Low_Load"
        else:
            print("Invalid selection. Defaulting to Baseline.")
            choice = "1"

    # 2. Load Data & Config
    data = load_profiles()
    h_star = data.get("global_peak_hour", 6)
    
    # 3. Generate Workload
    random.seed(42)
    np.random.seed(42)
    generate_nhpp_routes(data, h_star)
    
    # Init Env
    env = EVChargingEnv("city.sumocfg", gui=True) 
    agent = QLearningAgent(env.action_space_size, epsilon=0.0) 
    
    # 4. Configuration: Set Active Stations
    # Enable all original 7 stations for a realistic baseline
    for i in range(7):
        env.station_manager.set_station_active(f"cs_{i}", True)
    
    # Enable the new station if chosen
    if selected_new_station:
        print(f"\n[STRATEGY] Activating New Station: {selected_new_station}")
        env.station_manager.set_station_active(selected_new_station, True)
    else:
        # Ensure new stations are OFF for baseline
        for sid in ["cs_7", "cs_8", "cs_9"]:
            env.station_manager.set_station_active(sid, False)

    # 5. Run Simulation
    print(f"\n>>> STARTING STUDY RUN: {run_name} <<<")
    study_logs = run_experiment(env, agent, run_name, episode_count=1)
    
    # 6. Generate Dynamic Section B Analysis
    generate_analysis(study_logs, run_name=run_name)
    
    env.close()
    print(f"\n>>> STUDY COMPLETE. <<<")
    print(f"REPORT: results/{run_name}_Detailed_Report.md")
    print(f"GRAPHS: results/{run_name}_Gx_*.png")
    print("="*40)

if __name__ == "__main__":
    run_study()
