import os
import sys
import numpy as np
import traci
import sumolib
import gymnasium as gym
from gymnasium import spaces
import math
import csv
import time
import pandas as pd
from datetime import datetime
from utils.astar_router import AStarRouter
from utils.station_manager import StationManager
from utils.dashboard import StationDashboard
from utils.color_manager import ColorManager
from utils.route_generator import generate_random_routes
import random

# Check for SUMO_HOME
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("Please declare environment variable 'SUMO_HOME'")

class EVChargingEnv(gym.Env):
    def __init__(self, sumocfg_file, gui=False):
        super().__init__()
        self.sumocfg = sumocfg_file
        self.gui = gui
        
        # Load Net for Router (Assuming net.xml exists now, or will be built)
        # If not built, router init will fail. We'll handle inside reset if needed.
        self.router = None 
        self.station_manager = StationManager()
        
        # RL definition (Gymnasium Spaces)
        self.action_space_size = 11  # 0: Keep, 1-10: Goto CS_0-9
        self.action_space = spaces.Discrete(self.action_space_size)
        
        # Obs: [Bat, Dist1, Q1, ... Dist10, Q10]
        self.observation_space_size = 21  # 1 battery + 10 stations * 2 (dist, queue)
        # Dynamic bounds
        low = [0] + [0, 0] * 10
        high = [100] + [10000, 100] * 10
        self.observation_space = spaces.Box(
            low=np.array(low), 
            high=np.array(high), 
            dtype=np.float32
        ) 
        
        self.ev_states = {} # {ev_id: {state...}}
        self.charging_time = 300 # seconds fixed for simplicity or based on power
        self.low_battery_threshold = 25 # percent (User requested 25)
        
        self.sim_step = 0
        self.done = False
        
        # Logging & Viz
        self.log_dir = "logs"
        os.makedirs(self.log_dir, exist_ok=True)
        self.step_logs = []
        self.episode_summaries = []
        self.episode_history = []
        self.station_pois_initialized = False
        self.poi_labels = {} # {station_id: {'charging': 'id', 'waiting': 'id'}}
        self.dashboard = None
        
        # Visualization: Signal Lines
        # {ev_id: {'type': 'query'|'commit', 'lines': [poly_ids], 'timestamp': step}}
        self.visual_signals = {} 

    def start_sumo(self):
        sumo_binary = "sumo-gui" if self.gui else "sumo"
        traci.start([sumo_binary, "-c", self.sumocfg, "--step-length", "1.0", "--time-to-teleport", "-1", "--start", "--gui-settings-file", "view_settings.xml"])
        
        # Init router with the running network
        # Using sumolib to parse the net file
        net_file = "net/city.net.xml"
        if not os.path.exists(net_file):
            print("Network file not found. Please run net/build_network.bat")
            sys.exit(1)
            
        self.net = sumolib.net.readNet(net_file)
        self.router = AStarRouter(self.net)
        
        # Force GUI settings if available
        if self.gui:
            try:
                # Give SUMO a moment to init GUI
                time.sleep(1.0)
                traci.gui.setSchema("View #0", "real world")
            except:
                pass

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        
        # Save previous episode summary if exists
        if self.step_logs:
            self._save_episode_summary()

        try:
            traci.close()
            time.sleep(3.0) # Wait for port release
        except:
            pass
        
        # Generate random EV routes for this episode so that
        # SUMO starts with a different traffic pattern each run.
        if options and options.get("skip_route_gen"):
             print("[ENV] Skipping route generation (Using external/custom file).")
        else:
            try:
                # You can change num_vehicles here if you want denser or sparser traffic.
                num_routes = generate_random_routes(num_vehicles=15, output_file="routes/ev_routes.rou.xml")
                print(f"[ENV] Randomized EV routes for this episode (vehicles: {num_routes}).")
            except Exception as e:
                print(f"Warning: Could not generate random routes: {e}")
            
        self.start_sumo()
        self.sim_step = 0
        # self.station_manager = StationManager() # CRITICAL BUG: Do not overwrite, use existing instance to preserve active status
        self.station_manager.reset_queues() # New method to clear state without wiping config
        self.ev_states = {}
        
        # Reset logs
        self.step_logs = []
        self.station_pois_initialized = False
        self.poi_labels = {} # Clear dynamic labels
        self.visual_signals = {} # Clear signals
        self._init_station_visuals()
        
        # Initial step to populate vehicles
        # Run a few steps to let SUMO spawn vehicles
        for _ in range(10):
            traci.simulationStep()
            self.sim_step += 1
        return {}, {} # obs_dict, info

    def _save_episode_summary(self):
        """Calculate and store summary metrics for the finished episode"""
        if not self.step_logs:
            return
            
        df = pd.DataFrame(self.step_logs)
        
        # Metrics
        # Avg Queue for all stations
        queue_cols = [col for col in df.columns if 'queue' in col]
        avg_queues = {col: df[col].mean() for col in queue_cols} if queue_cols else {}
        max_queues = {col: df[col].max() for col in queue_cols} if queue_cols else {}
        
        # Count unique EVs that charged
        unique_evs = df['ev_id'].nunique() if 'ev_id' in df.columns else 0
        evs_that_charged = len(df[df['target'] != 'None']['ev_id'].unique()) if 'target' in df.columns else 0
        
        # Battery statistics
        avg_battery = df['battery'].mean() if 'battery' in df.columns else 0
        min_battery = df['battery'].min() if 'battery' in df.columns else 0
        
        summary = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "episode_steps": len(df['timestep'].unique()),
            "total_evs": unique_evs,
            "evs_that_charged": evs_that_charged,
            "avg_battery": avg_battery,
            "min_battery": min_battery,
            "total_logs": len(df)
        }
        
        # Add queue metrics for all stations
        for col in queue_cols:
            summary[f"avg_{col}"] = avg_queues.get(col, 0)
            summary[f"max_{col}"] = max_queues.get(col, 0)
        
        self.episode_summaries.append(summary)

    def _init_station_visuals(self):
        """Initialize POIs for counters at stations"""
        if self.station_pois_initialized:
            return
            
        try:
            self.station_positions = {}
            stations = self.station_manager.stations
            existing_pois = traci.poi.getIDList()
            for s_id in stations.keys():
                # Skip inactive stations
                if not stations[s_id].get("active", True):
                    continue

                try:
                    # Get Lane and Position
                    lane_id = traci.chargingstation.getLaneID(s_id)
                    edge_id = traci.lane.getEdgeID(lane_id)
                    try:
                        lane_index = int(lane_id.split("_")[-1])
                    except:
                        lane_index = 0
                    
                    start_pos = traci.chargingstation.getStartPos(s_id)
                    end_pos = traci.chargingstation.getEndPos(s_id)
                    mid_pos = (start_pos + end_pos) / 2.0
                    
                    x, y = traci.simulation.convert2D(edge_id, mid_pos, laneIndex=lane_index)
                    self.station_positions[s_id] = (x, y)
                    
                    # 1. Physical Map Markers (BLUE Box for Charging Zone)
                    c_box_id = f"box_c_{s_id}"
                    c_shape = [(x-10, y-2), (x+10, y-2), (x+10, y+2), (x-10, y+2)]
                    traci.polygon.add(c_box_id, c_shape, (0, 0, 255, 150), fill=True, layer=100)
                    
                    # ORANGE Line for Waiting Zone
                    w_box_id = f"box_w_{s_id}"
                    w_shape = [(x-10, y-15), (x+10, y-15), (x+10, y-5), (x-10, y-5)]
                    traci.polygon.add(w_box_id, w_shape, (255, 140, 0, 150), fill=True, layer=100)

                    # 2. Status Labels (POIs)
                    c_id = f"{s_id} CHARGE: 0"
                    w_id = f"{s_id} QUEUE: 0"
                    
                    # Cleanup
                    for p in existing_pois:
                        if s_id in p: 
                            try: traci.poi.remove(p)
                            except: pass

                    traci.poi.add(c_id, x, y - 15, (255, 255, 255, 255), "C", layer=1000)
                    traci.poi.add(w_id, x, y - 25, (255, 255, 255, 255), "W", layer=1000)
                    
                    self.poi_labels[s_id] = {'charging': c_id, 'waiting': w_id}

                    # 3. Initialize Bar Graphs (RED for Charging, YELLOW for Queue)
                    # These will be updated in _update_visualization
                    bar_base_y = y + 12 # Start just above the blue box
                    
                    # BAR 1: CHARGING (Left, RED)
                    poly_c = f"poly_c_{s_id}"
                    c_h = 1.0 # Initial height
                    c_shape = [(x-10, bar_base_y), (x-2, bar_base_y), (x-2, bar_base_y + c_h), (x-10, bar_base_y + c_h)]
                    c_color = (255, 0, 0, 240) # Bright RED
                    traci.polygon.add(poly_c, c_shape, c_color, fill=True, layer=1000)
                    
                    # BAR 2: WAITING (Right, YELLOW)
                    poly_w = f"poly_w_{s_id}"
                    w_h = 1.0 # Initial height
                    w_shape = [(x+2, bar_base_y), (x+10, bar_base_y), (x+10, bar_base_y + w_h), (x+2, bar_base_y + w_h)]
                    w_color = (255, 255, 0, 240) # Bright YELLOW
                    traci.polygon.add(poly_w, w_shape, w_color, fill=True, layer=1000)
                    
                    print(f"[ENV] Initialized visuals for active station: {s_id}")
                except Exception as e:
                    print(f"Failed to init visuals for {s_id}: {e}")
                
            self.station_pois_initialized = True
        except Exception as e:
            print(f"Error init visuals: {e}")
            
    def _update_visualization(self, active_evs):
        """Update EV colors and Station Counters"""
        if not self.gui:
            return
            
        # 0. Debug info - Filter to only existing vehicles to avoid TraCI Exception
        all_traci_ids = set(traci.vehicle.getIDList())
        vehicle_ids = [v for v in active_evs if v in all_traci_ids]
        
        if not vehicle_ids:
            return

        all_traci_types = [traci.vehicle.getTypeID(v) for v in vehicle_ids]
        print(f"DEBUG Step {self.sim_step}: Total Cars={len(vehicle_ids)} | EvStates={len(self.ev_states)}")
        
        stations = self.station_manager.stations
        # Only include active stations in counts visualization
        active_stations = [s for s, d in stations.items() if d.get("active", True)]
        counts = {sid: {"charging": 0, "waiting": 0, "waiting_list": []} for sid in active_stations}
        
        # 1. Get Charging Counts using TraCI-Native calls (100% Accurate)
        all_charging_vehicles = set()  # Track all vehicles currently charging
        for s_id in stations.keys():
            try:
                # Actual cars plugged in
                charging_ids = list(traci.chargingstation.getVehicleIDs(s_id))
                
                # FALLBACK: Check lane occupancy if getVehicleIDs fails (common SUMO quirk)
                # If a car is committed to this station AND is on its lane AND stopped
                lane_id = stations[s_id]["edge"] + "_0"
                specs = stations[s_id]
                
                try:
                    on_lane = traci.lane.getLastStepVehicleIDs(lane_id)
                    for v in on_lane:
                        if v not in charging_ids and v in self.ev_states:
                             # STRICT CHECK: Use stop state bitmask (Bit 6 = Charging Station)
                             # This is more reliable than getParameter for some SUMO versions
                             try:
                                 stop_state = traci.vehicle.getStopState(v)
                                 # Check bit 6 (64) -> "stopped at charging station"
                                 if (stop_state & 64) != 0:
                                      charging_ids.append(v)
                             except:
                                 pass
                except:
                    pass
                
                if s_id in counts:
                     counts[s_id]["charging"] = len(set(charging_ids)) # Unique count
                all_charging_vehicles.update(charging_ids)
                
                # Sync ev_states for these cars
                for ev_id in charging_ids:
                    if ev_id in self.ev_states:
                        self.ev_states[ev_id]["status"] = "charging"
            except:
                pass

        # 2. Calculate Waiting Counts (Committed cars not yet plugged in)
        for ev_id, state in self.ev_states.items():
            sid = state.get("committed_station")
            if sid and sid in counts:
                # Only count as waiting if:
                # 1. They are committed to this station
                # 2. They are NOT currently charging (not in all_charging_vehicles)
                # 3. They are still in the simulation
                if ev_id not in all_charging_vehicles:
                    try:
                        # Double check they're not charging
                        if state.get("status") != "charging":
                            counts[sid]["waiting"] += 1
                            counts[sid]["waiting_list"].append(ev_id)
                        else:
                            # This should not happen if not in all_charging_vehicles, but for safety
                            pass
                    except:
                        pass
        for s_id, data in counts.items():
            charging = data["charging"]
            waiting = data["waiting"]
            total = charging + waiting
            
            # Update StationManager
            self.station_manager.stations[s_id]["queue"] = total
            
            # Update Dual Labels
            if s_id in self.poi_labels and s_id in self.station_positions:
                x, y = self.station_positions[s_id]
                old_c = self.poi_labels[s_id]['charging']
                old_w = self.poi_labels[s_id]['waiting']
                
                new_c = f"{s_id} CHARGE: {charging}"
                new_w = f"{s_id} QUEUE: {waiting}"
                
                # Only update if changed to avoid flicker
                if old_c != new_c:
                    try: traci.poi.remove(old_c)
                    except: pass
                    traci.poi.add(new_c, x, y - 15, (255, 255, 255, 255), "C", layer=1000)
                    self.poi_labels[s_id]['charging'] = new_c
                    
                if old_w != new_w:
                    try: traci.poi.remove(old_w)
                    except: pass
                    traci.poi.add(new_w, x, y - 25, (255, 255, 255, 255), "W", layer=1000)
                    self.poi_labels[s_id]['waiting'] = new_w

            # 2. Update Dual Bar Graphs
            if s_id in self.station_positions:
                x, y = self.station_positions[s_id]
                existing_polys = traci.polygon.getIDList()
                
                # BAR 1: CHARGING (Left, BLUE)
                poly_c = f"poly_c_{s_id}"
                c_h = max(1.0, charging * 5.0) 
                c_base = y - 35
                c_shape = [(x-10, c_base), (x-5, c_base), (x-5, c_base - c_h), (x-10, c_base - c_h)]
                c_color = (0, 0, 255, 220) # BLUE
                
                if poly_c in existing_polys:
                    traci.polygon.setShape(poly_c, c_shape)
                    traci.polygon.setColor(poly_c, c_color)
                else:
                    traci.polygon.add(poly_c, c_shape, c_color, fill=True, layer=1000)
                
                # BAR 2: WAITING (Right, Orange)
                poly_w = f"poly_w_{s_id}"
                w_h = max(1.0, waiting * 5.0)
                w_base = y - 35
                w_shape = [(x+5, w_base), (x+10, w_base), (x+10, w_base - w_h), (x+5, w_base - w_h)]
                w_color = (255, 140, 0, 220) # Orange
                if waiting > 3: w_color = (255, 0, 0, 220) # Red if crowded
                
                if poly_w in existing_polys:
                    traci.polygon.setShape(poly_w, w_shape)
                    traci.polygon.setColor(poly_w, w_color)
                else:
                    traci.polygon.add(poly_w, w_shape, w_color, fill=True, layer=1000)

        # Terminal Dashboard (Guaranteed way to see numbers)
        # Using the local 'counts' dictionary
        dash = " | ".join([f"{sid}: C={d['charging']} Q={d['waiting']}" for sid, d in counts.items()])
        print(f"\r[DASHBOARD Step {self.sim_step}] {dash}", end="")

        # Update Floating Dashboard
        if hasattr(self, 'dashboard') and self.dashboard:
            try:
                self.dashboard.update(counts)
            except:
                pass

        # 1.5 Update Signal Lines (Cleanup old ones)
        self._update_signal_visuals()

        # 2. Update EV Colors
        for ev_id in active_evs:
            try:
                 ev_state = self.ev_states.get(ev_id, {})
                 color = ColorManager.get_color(ev_id, ev_state)
                 traci.vehicle.setColor(ev_id, color)
            except:
                 pass

    def step(self, action_dict):
        """
        Apply actions for agents that requested them.
        Run simulation until next agent needs a decision or done.
        """
        # Apply actions
        for ev_id, action in action_dict.items():
            self._apply_action(ev_id, action)

        # Run simulation
        traci.simulationStep()
        self.sim_step += 1
        
        # Update edge weights for routing
        self._update_edge_weights()
        
        # Manage EV lifecycles
        vehicle_ids = traci.vehicle.getIDList()
        current_ev_ids = set(vehicle_ids)
        
        # PRUNE DEAD VEHICLES: Remove cars that left from self.ev_states
        # This prevents the "Ghost Car" bug where queues grow indefinitely
        to_remove = [ev for ev in self.ev_states if ev not in current_ev_ids]
        for ev in to_remove:
            # If the car was in a queue, the StationManager needs to know
            state = self.ev_states[ev]
            if state.get("committed_station"):
                 print(f"DEBUG: Pruning ghost vehicle {ev} left simulation. Clearing state.")
            del self.ev_states[ev]

        active_agents = []
        rewards = {}
        
        for ev_id in vehicle_ids:
            if traci.vehicle.getTypeID(ev_id) != "electric_car":
                continue
            
            if ev_id not in self.ev_states:
                self._init_ev_state(ev_id)
            
            self._update_ev_state(ev_id)
            
            # Check for decision trigger
            if self._needs_decision(ev_id):
                active_agents.append(ev_id)
                


            # Collect rewards
            rewards[ev_id] = self._calculate_reward(ev_id)
            
        # Roaming Logic
        self._manage_roaming(vehicle_ids)
        
        # Check charging status for committed vehicles
        for ev_id in vehicle_ids:
             if ev_id in self.ev_states and self.ev_states[ev_id]["committed_station"]:
                 self._check_charging_status(ev_id)
        
        # FINAL VIZ UPDATE (Ensures charging status is accurate in counts)
        if self.gui:
            if self.dashboard is None:
                self.dashboard = StationDashboard(list(self.station_manager.stations.keys()))
            self._update_visualization(vehicle_ids)

        # Logging
        self._log_step(vehicle_ids, active_agents, rewards)
            
        terminated = False
        truncated = False
        if self.sim_step > 20000:
            truncated = True
            
        obs = {agent: self._get_observation(agent) for agent in active_agents}
        
        return obs, rewards, terminated, truncated, {}

    def _manage_roaming(self, vehicle_ids):
        """
        Ensure vehicles never disappear by extending their route indefinitely.
        """
        # Debug log
        try:
             with open("roaming_debug.txt", "a") as f:
                 pass
        except:
             pass

        all_edges = [e.getID() for e in self.net.getEdges()]
        
        for ev_id in vehicle_ids:
            try:
                # 1. Skip if committed to a station and not finished
                is_committed = (ev_id in self.ev_states and self.ev_states[ev_id]["committed_station"] is not None)
                if is_committed:
                     # BE PATIENT: Let the vehicle arrive at its committed station.
                     # We only intervene if it's stuck (handled in _update_ev_state)
                     # or if it has physically left the station (handled in _check_charging_status).
                     continue
                
                if traci.vehicle.isStopped(ev_id):
                    continue
                
                # Check execution state
                current_edge = traci.vehicle.getRoadID(ev_id)
                # Handle internal edges or off-road
                # ROBUST CHECK: internal edges start with :
                if current_edge.startswith(":") or current_edge == "":
                    continue

                # Verify edge exists in net to avoid KeyError
                if not self.net.hasEdge(current_edge):
                    # print(f"Warning: Edge {current_edge} unknown to sumolib")
                    continue

                route = traci.vehicle.getRoute(ev_id)
                index = traci.vehicle.getRouteIndex(ev_id)
                
                # If we are nearing the end of the route
                remaining_edges = len(route) - index
                
                # Critical: If remaining edges is small, OR we just finished charging and are at the last edge
                if remaining_edges < 3:
                    # Strategy 1: Find path to random destination
                    new_route = None
                    all_edges_ids = [e.getID() for e in self.net.getEdges()] 
                    # Re-fetch or use cached all_edges. Assuming all_edges from outer scope is fine but let's be safe.
                    # all_edges variable is available from outer scope? Yes line 284.
                    
                    for _ in range(10): 
                        target = np.random.choice(all_edges) # Uses outer scope all_edges
                        if target == current_edge: continue
                        
                        path = self.router.find_route(current_edge, target)
                        if path and len(path) > 2: 
                            new_route = path
                            break
                    
                    # Strategy 2: Random Neighbor
                    if not new_route:
                        edge_obj = self.net.getEdge(current_edge) # Safe now due to hasEdge check
                        outgoing = edge_obj.getOutgoing()
                        valid_neighbors = []
                        for c in outgoing:
                            if hasattr(c, 'getTo'):
                                valid_neighbors.append(c.getTo().getID())
                            elif hasattr(c, 'getID'):
                                valid_neighbors.append(c.getID())
                        
                        if valid_neighbors:
                            next_edge = np.random.choice(valid_neighbors)
                            new_route = [current_edge, next_edge]
                    
                    if new_route:
                        try:
                            if new_route[0] != current_edge:
                                pass
                            else:
                                traci.vehicle.setRoute(ev_id, new_route)
                        except Exception as e:
                             pass
                             
            except Exception as e:
                # Catch ALL exceptions for this vehicle to prevent main loop crash
                # with open("roaming_debug.txt", "a") as f:
                #    f.write(f"Error in roaming {ev_id}: {e}\n")
                pass

    def _init_ev_state(self, ev_id):
        self.ev_states[ev_id] = {
            "committed_station": None,
            "status": "driving", # driving, queuing, charging
            "last_action": 0,
            "waiting_steps": 0
        }
        
        # Avoid Redundant/Error-Prone Initialization:
        # If the vehicle already has a battery charge (e.g. from XML) or doesn't support the device,
        # we skip the runtime setParameter to avoid console spam.
        try:
            # 1. Check if battery device exists and has a value
            current_charge = traci.vehicle.getParameter(ev_id, "device.battery.actualBatteryCapacity")
            
            # If current_charge is valid and > 0, we assume it was handled by the Route XML
            if current_charge and float(current_charge) > 0:
                # print(f"DEBUG: {ev_id} already initialized via XML.")
                return

            # 2. Otherwise, try initialization (Fall back for purely random traffic)
            max_cap = float(traci.vehicle.getParameter(ev_id, "device.battery.capacity") or 15000)
            initial_soc = np.clip(np.random.normal(0.5, 0.15), 0.25, 0.90) 
            current_energy = max_cap * initial_soc
            
            try:
                traci.vehicle.setParameter(ev_id, "device.battery.charge", str(current_energy))
            except:
                # Silently fail if not supported - prevents console clutter
                pass
        except:
            pass

    def _update_ev_state(self, ev_id):
        # Update battery, pos
        # Check if arrived at station
        st = self.ev_states[ev_id]
        if st["committed_station"]:
            # Check speed to detect gridlock
            if traci.vehicle.getSpeed(ev_id) < 0.5 and st["status"] != "charging":
                 st["waiting_steps"] += 1
            else:
                 st["waiting_steps"] = 0
                 
            # If stuck for > 60s, Force Reroute (Reverse Logic)
            if st["waiting_steps"] > 60:
                 print(f"DEBUG: {ev_id} STUCK for 60s! Forcing Reroute (Reverse/Escape).")
                 st["committed_station"] = None
                 st["waiting_steps"] = 0
            
            # Check distance to station
            # If close, start charging logic (simulated or using sumo charging)
            pass

    def _needs_decision(self, ev_id):
        bat_pct = self._get_battery_pct(ev_id)

        if bat_pct <= self.low_battery_threshold and self.ev_states[ev_id]["committed_station"] is None:
            print(f"DEBUG: {ev_id} Battery Low: {bat_pct:.2f}% <= {self.low_battery_threshold}% -> NEEDS DECISION")
            return True

        return False


    def _apply_action(self, ev_id, action):
        # 0: Continue (do nothing, but if low battery and ignored, it might die. Agent should learn)
        # 1: Commit CS_0
        # 2: Commit CS_1
        
        target_station = None
        if action == 1: target_station = "cs_0"
        elif action == 2: target_station = "cs_1"
        elif action == 3: target_station = "cs_2"
        elif action == 4: target_station = "cs_3"
        elif action == 5: target_station = "cs_4"
        elif action == 6: target_station = "cs_5"
        elif action == 7: target_station = "cs_6"
        elif action == 8: target_station = "cs_7"
        elif action == 9: target_station = "cs_8"
        elif action == 10: target_station = "cs_9"
            
            
        if target_station:
            # VALIDATION: Only allow committing to Top 3 Nearest
            # This prevents "teleporting" awareness or dumb far choices
            if not self._is_station_valid_choice(ev_id, target_station):
                 # print(f"DEBUG: {ev_id} chose FAR/INVALID station {target_station}. Ignoring.")
                 return # Penalize? The time step cost is -0.1 already.
            
            print(f"DEBUG: {ev_id} Committing to {target_station}")
            self._commit_to_station(ev_id, target_station)
            
            # VISUALIZATION: GREEN LINE (Commitment)
            if self.gui and ev_id in self.ev_states:
                # Clear previous query lines
                self._clear_vehicle_signals(ev_id)
                # Add commit line
                self._add_signal_visual(ev_id, "commit", [target_station])
            
    def _commit_to_station(self, ev_id, station_id):
        current_edge = traci.vehicle.getRoadID(ev_id)
        # Fix for crash: Cannot route from internal edges (start with :)
        if current_edge.startswith(":") or not self.net.hasEdge(current_edge):
             return

        info = self.station_manager.get_station_info(station_id)
        if not info or not info.get("active", True):
             return

        target_edge = info["edge"]
        station_pos = info.get("pos", 20.0) 
        
        # 1. Position Check: If already on edge, ensure we haven't passed it
        if current_edge == target_edge:
            try:
                current_pos = traci.vehicle.getLanePosition(ev_id)
                if current_pos > station_pos - 10.0: # 10m buffer for braking
                    # Vehicle passed station. Force exit to circle back.
                    out_edges = self.net.getEdge(target_edge).getOutgoing()
                    if out_edges:
                        next_edge = list(out_edges)[0].getID()
                        traci.vehicle.changeTarget(ev_id, next_edge)
                    return
            except:
                pass
        
        # 2. Routing logic using A*
        route_edges = self.router.find_route(current_edge, target_edge)
        if route_edges:
            try:
                # Ensure target edge is included
                if route_edges[-1] != target_edge:
                    route_edges.append(target_edge)
                
                traci.vehicle.setRoute(ev_id, route_edges)
                
                # 3. Apply Charging Stop
                # setChargingStationStop is the most reliable API for charging devices
                # Use a VERY LONG duration (20000s) to ensure they stay until we manually release them when full
                traci.vehicle.setChargingStationStop(ev_id, station_id, duration=20000)
                
                # Success: Now we commit
                self.ev_states[ev_id]["committed_station"] = station_id
                self.station_manager.increment_queue(station_id)
                
            except Exception as e:
                # If we catch a 'not downstream' or other routing error
                self.ev_states[ev_id]["committed_station"] = None
                try:
                    # Force move to avoid blocking the charger entrance/lane
                    if current_edge == target_edge:
                        out_edges = self.net.getEdge(target_edge).getOutgoing()
                        if out_edges:
                             next_edge = list(out_edges)[0].getID()
                             # Replace current target to prevent stuck vehicle
                             traci.vehicle.changeTarget(ev_id, next_edge)
                except:
                    pass

    def _check_charging_status(self, ev_id):
        st = self.ev_states[ev_id]
        station_id = st.get("committed_station")

        if not station_id:
            return

        info = self.station_manager.get_station_info(station_id)
        if not info:
            return

        try:
            edge = traci.vehicle.getRoadID(ev_id)
            speed = traci.vehicle.getSpeed(ev_id)
            is_stopped = traci.vehicle.isStopped(ev_id)
            
            # Check if vehicle is actually at the charging station using TraCI
            try:
                charging_stations = traci.chargingstation.getIDList()
                if station_id in charging_stations:
                    vehicles_at_station = traci.chargingstation.getVehicleIDs(station_id)
                    is_at_station = ev_id in vehicles_at_station
                else:
                    is_at_station = False
            except:
                is_at_station = False

            # START CHARGING LOGIC
            # must be at station edge AND actually stopped OR confirmed at station by TraCI
            if (edge == info["edge"] and is_stopped and speed < 0.5) or is_at_station:
                if st["status"] == "driving":
                    st["status"] = "charging"
                    print(f"DEBUG: {ev_id} STARTED CHARGING at {station_id}")
                
                # Check Battery Level for COMPLETION
                bat_pct = self._get_battery_pct(ev_id)
                if bat_pct >= 99.5 and st["status"] == "charging":
                    print(f"DEBUG: {ev_id} FULLY CHARGED ({bat_pct:.1f}%). Releasing from station.")
                    st["status"] = "full" # ONE-SHOT transition to avoid multiple resume() calls
                    try:
                        traci.vehicle.resume(ev_id)
                    except Exception as e:
                        print(f"Warning: Failed to resume {ev_id}: {e}")
                return

            # FINISHED LOGIC
            # If it was charging/full and started moving/left station -> done
            if (st["status"] in ["charging", "full"]) and (speed > 0.5 or not is_at_station) and not is_stopped:
                print(f"DEBUG: {ev_id} FINISHED CHARGING session. Leaving {station_id}.")
                st["committed_station"] = None
                st["status"] = "driving"
                # Decrement queue when vehicle leaves
                self.station_manager.decrement_queue(station_id)
                return

        except Exception as e:
            # print(f"Error checking charging status for {ev_id}: {e}")
            return


    def _update_edge_weights(self):
        # Update congestion for A*
        # Simplified: Use mean speed
        for edge_id in self.net.getEdges():
            eid = edge_id.getID()
            # This is slow every step, optimize in real impl
            # speed = traci.edge.getLastStepMeanSpeed(eid)
            # cost = length / speed (time)
            pass 

    def _get_observation(self, ev_id):
        # Spec 7.1
        # [Battery, Dist1, Q1, Dist2, Q2, Speed]
        # Get targeted responses
        # responses = self.station_manager.handle_low_battery_signal(ev_id, None) 
        # DEPRECATED: We now query specifically based on location. See below.
        
        bat = self._get_battery_pct(ev_id)
        obs = [bat]

        
        current_edge = traci.vehicle.getRoadID(ev_id)
        
        
        
        # 1. Local Map Check (Static Locations Only)
        # Querying network for ALL queue lengths is unrealistic/expensive.
        active_locations = self.station_manager.get_active_station_locations() # {sid: edge}
        
        candidates = [] # (dist, sid, edge)
        
        # Calculate distances locally (Onboard GPS simulation)
        for sid, s_edge in active_locations.items():
            dist_val = 5000.0
            if s_edge and not current_edge.startswith(":"):
                try:
                    dist_val = traci.simulation.getDistanceRoad(current_edge, 0, s_edge, 0, isDriving=True)
                    if dist_val < 0: dist_val = 5000.0 
                except:
                    pass
            candidates.append((dist_val, sid, s_edge))
            
        # 2. Filter: Find Top 3 Nearest Stations
        candidates.sort(key=lambda x: x[0])
        top_3 = candidates[:3]
        top_3_sids = [x[1] for x in top_3]
        
        # 3. Network Query: Ping ONLY the top 3 stations for status
        # This is the "Ping" step. We only ask these specific stations.
        ping_responses = self.station_manager.query_specific_stations(top_3_sids, ev_id)
        
        # 4. Construct Full Observation Vector (7 slots)
        # For non-pinged stations, we assume they are "Invisible/Far/Bad"
        
        ordered_ids = ["cs_0", "cs_1", "cs_2", "cs_3", "cs_4", "cs_5", "cs_6", "cs_7", "cs_8", "cs_9"]
        
        for sid in ordered_ids:
            if sid in ping_responses:
                # We have real data
                data = ping_responses[sid]
                # Find the distance we already calculated
                # Optimization: Could store in dict, but list is small
                d = next((x[0] for x in top_3 if x[1] == sid), 5000.0)
                obs.append(d)
                obs.append(float(data["queue_length"]))
            else:
                # Masked / Not Queried
                obs.append(5000.0) # Max distance
                obs.append(99.0)   # Max queue (Unchecked)

        # Visualize Signal (YELLOW LINES to Targets)
        if self.gui:
            valid_targets = [sid for sid in top_3_sids]
            if valid_targets:
                 self._add_signal_visual(ev_id, "query", valid_targets)


        return np.array(obs, dtype=np.float32)

    # --- Signal Visualization Helpers ---
    def _add_signal_visual(self, ev_id, sig_type, station_ids):
        """Draw lines from EV to stations"""
        if not self.gui: return
        
        # Clear existing for this EV
        self._clear_vehicle_signals(ev_id)
        
        try:
            ev_x, ev_y = traci.vehicle.getPosition(ev_id)
        except:
            return
            
        lines = []
        color = (255, 255, 0, 180) if sig_type == "query" else (0, 255, 0, 255) # Yellow vs Green
        width = 0.5 if sig_type == "query" else 1.0
        
        for sid in station_ids:
            if sid in self.station_positions:
                sx, sy = self.station_positions[sid]
                
                poly_id = f"sig_{ev_id}_{sid}_{self.sim_step}"
                traci.polygon.add(poly_id, [(ev_x, ev_y), (sx, sy)], color, fill=False, lineWidth=width, layer=2000)
                lines.append(poly_id)
        
        self.visual_signals[ev_id] = {
            'type': sig_type,
            'lines': lines,
            'timestamp': self.sim_step
        }

    def _update_signal_visuals(self):
        """Cleanup old signals"""
        if not self.gui: return
        
        to_remove = []
        for ev_id, data in self.visual_signals.items():
            # Query lines last 1 step (flash), Commit lines last 50 steps (persist a bit)
            age = self.sim_step - data['timestamp']
            limit = 20 if data['type'] == 'commit' else 2
            
            if age > limit:
                to_remove.append(ev_id)
            else:
                # Update line start position to follow car? 
                # Doing so is expensive (delete/redraw). Let's keep them static traces or update if easy.
                # Updating is better for "Connection".
                if data['type'] == 'commit':
                    self._update_line_positions(ev_id, data)

        for ev_id in to_remove:
            self._clear_vehicle_signals(ev_id)

    def _update_line_positions(self, ev_id, data):
        try:
            ev_x, ev_y = traci.vehicle.getPosition(ev_id)
            for poly_id in data['lines']:
                # extracting station id from poly_id is messy, let's assume end points are static
                # We can read current shape
                shape = traci.polygon.getShape(poly_id)
                if shape:
                    # shape[0] is start, shape[1] is end
                    # Update start to new EV pos
                    new_shape = [(ev_x, ev_y), shape[1]]
                    traci.polygon.setShape(poly_id, new_shape)
        except:
            pass

    def _clear_vehicle_signals(self, ev_id):
        if ev_id in self.visual_signals:
            for poly_id in self.visual_signals[ev_id]['lines']:
                try:
                    traci.polygon.remove(poly_id)
                except:
                    pass
            del self.visual_signals[ev_id]                
    def _is_station_valid_choice(self, ev_id, target_sid):
        """Returns True if target_sid is among the Top 3 Nearest Active Stations"""
        # 1. Local Map Check
        active_locations = self.station_manager.get_active_station_locations()
        current_edge = traci.vehicle.getRoadID(ev_id)
        
        candidates = []
        for sid, s_edge in active_locations.items():
            dist_val = 5000.0
            if s_edge and not current_edge.startswith(":"):
                try:
                    dist_val = traci.simulation.getDistanceRoad(current_edge, 0, s_edge, 0, isDriving=True)
                    if dist_val < 0: dist_val = 5000.0
                except:
                    pass
            candidates.append((dist_val, sid))
            
        candidates.sort(key=lambda x: x[0])
        
        # Consider ONLY stations within valid range (e.g. 3000m)
        # and Top 3 nearest
        valid_candidates = [x for x in candidates if x[0] < 3000.0]
        top_3_valid = valid_candidates[:3]
        
        valid_sids = [x[1] for x in top_3_valid]
        
        is_valid = target_sid in valid_sids
        if not is_valid and self.gui:
             # print(f"DEBUG: Station {target_sid} invalid for {ev_id}. Candidates: {valid_sids}")
             pass
             
        return is_valid

    def _calculate_reward(self, ev_id):
        # Spec 7.3
        
        reward = -0.1 # Existence penalty (minimize time)
        
        # Check status
        if ev_id in self.ev_states:
             st = self.ev_states[ev_id]
             if st.get("status") == "charging":
                 reward += 50.0 # Huge reward for charging
                 
        # Penalty for low battery
        bat_pct = self._get_battery_pct(ev_id)
        if bat_pct < 10:
            reward -= 50.0 # Danger zone
        elif bat_pct < 25:
             reward -= 1.0
             
        # Check if dead? (Not easy here, handled in step)
        
        return reward

    def _get_battery_pct(self, ev_id):
        """
        Robust battery % for SUMO battery device.
        Tries multiple common TraCI parameter keys.
        """
        try:
            # Try primary standard keys
            bat = traci.vehicle.getParameter(ev_id, "device.battery.actualBatteryCapacity")
            max_bat = traci.vehicle.getParameter(ev_id, "device.battery.maximumBatteryCapacity")
            
            # Fallback to energy/capacity if empty
            if not bat or bat == "":
                bat = traci.vehicle.getParameter(ev_id, "device.battery.energy")
            if not max_bat or max_bat == "":
                max_bat = traci.vehicle.getParameter(ev_id, "device.battery.capacity")

            if not bat or not max_bat or float(max_bat) <= 0:
                return 100.0

            pct = (float(bat) / float(max_bat)) * 100.0
            return max(0.0, min(100.0, pct))
        except:
            return 100.0


    def _get_battery_color(self, pct):
        # Discrete Colors as per User Request
        if pct >= 75:
            return (0, 255, 0, 255) # Green
        elif pct >= 30:
            return (255, 255, 0, 255) # Yellow
        else:
            return (255, 0, 0, 255) # Red
    
    def _log_step(self, vehicle_ids, active_decisions, rewards):
        """Log state for this step"""
        for ev_id in vehicle_ids:
            if traci.vehicle.getTypeID(ev_id) != "electric_car":
                continue
                
            pos = traci.vehicle.getRoadID(ev_id)
            bat = self._get_battery_pct(ev_id)
            target = self.ev_states.get(ev_id, {}).get("committed_station", "None")
            
            # Queue info
            queues = {k: v["queue"] for k, v in self.station_manager.stations.items()}
            
            # Action/Reward if applicable
            # We don't track action per step unless it just happened.
            # Use 'active_decisions' if needed, but it's passed differently.
            # Simplified log
            # Get status for this EV
            ev_status = self.ev_states.get(ev_id, {}).get("status", "driving")
            
            row = {
                "timestep": self.sim_step,
                "ev_id": ev_id,
                "position": pos,
                "battery": bat,
                "target": target,
                "status": ev_status,
                "cs_0_queue": queues.get("cs_0", 0),
                "cs_1_queue": queues.get("cs_1", 0),
                "cs_2_queue": queues.get("cs_2", 0),
                "cs_3_queue": queues.get("cs_3", 0),
                "cs_4_queue": queues.get("cs_4", 0),
                "cs_5_queue": queues.get("cs_5", 0),
                "cs_6_queue": queues.get("cs_6", 0),
                "cs_7_queue": queues.get("cs_7", 0),
                "cs_8_queue": queues.get("cs_8", 0),
                "cs_9_queue": queues.get("cs_9", 0),
                "reward": rewards.get(ev_id, 0)
            }
            self.step_logs.append(row)
            
    def close(self):
        # Save logs
        if self.step_logs:
            self._save_episode_summary() # Save last one
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(self.log_dir, f"simulation_log_{timestamp}.csv")
            keys = self.step_logs[0].keys()
            try:
                with open(filename, 'w', newline='') as output_file:
                    dict_writer = csv.DictWriter(output_file, keys)
                    dict_writer.writeheader()
                    dict_writer.writerows(self.step_logs)
                print(f"Logs saved to {filename}")
            except Exception as e:
                print(f"Error saving logs: {e}")
                
        # Save Summary
        if self.episode_summaries:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(self.log_dir, f"summary_metrics_{timestamp}.csv")
            try:
                pd.DataFrame(self.episode_summaries).to_csv(filename, index=False)
                print(f"Summary saved to {filename}")
            except Exception as e:
                print(f"Error saving summary: {e}")
                
        traci.close()
