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
        # RL definition (Gymnasium Spaces)
        # RL definition (Gymnasium Spaces)
        self.action_space_size = 7  # 0: Keep, 1-6: Goto CS_0-5
        self.action_space = spaces.Discrete(self.action_space_size)
        
        # Obs: [Bat, Dist1, Q1, ... Dist6, Q6]
        self.observation_space_size = 13
        # Dynamic bounds
        low = [0] + [0, 0] * 6
        high = [100] + [10000, 100] * 6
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
            
        self.start_sumo()
        self.sim_step = 0
        self.station_manager = StationManager() # Reset queues
        self.ev_states = {}
        
        # Reset logs
        self.step_logs = []
        self.station_pois_initialized = False
        self.poi_labels = {} # Clear dynamic labels
        self._init_station_visuals()
        
        # Initial step to populate vehicles
        traci.simulationStep()
        return {}, {} # obs_dict, info

    def _save_episode_summary(self):
        """Calculate and store summary metrics for the finished episode"""
        if not self.step_logs:
            return
            
        df = pd.DataFrame(self.step_logs)
        
        # Metrics
        # Avg Queue
        avg_q0 = df['cs_0_queue'].mean()
        avg_q1 = df['cs_1_queue'].mean()
        
        summary = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "episode_steps": len(df['timestep'].unique()),
            "avg_queue_cs0": avg_q0,
            "avg_queue_cs1": avg_q1,
            "total_logs": len(df)
        }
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
                    
                    # 1. Physical Map Markers (Colored Boxes)
                    # BLUE Box for Charging Zone (Width of road, 20m long)
                    c_box_id = f"box_c_{s_id}"
                    c_shape = [(x-10, y-2), (x+10, y-2), (x+10, y+2), (x-10, y+2)]
                    traci.polygon.add(c_box_id, c_shape, (0, 0, 255, 120), fill=True, layer=100)
                    
                    # ORANGE Line for Waiting Zone (Extending from the box)
                    w_box_id = f"box_w_{s_id}"
                    # Grow ORANGE line downwards/away from the charger
                    w_shape = [(x-10, y-10), (x+10, y-10), (x+10, y-2), (x-10, y-2)]
                    traci.polygon.add(w_box_id, w_shape, (255, 165, 0, 120), fill=True, layer=100)

                    # 2. Status Labels (POIs) - Place labels much lower to keep road clear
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
                    
                except Exception as e:
                    print(f"Failed to init visuals for {s_id}: {e}")
                
            self.station_pois_initialized = True
        except Exception as e:
            print(f"Error init visuals: {e}")
            
    def _update_visualization(self, active_evs):
        """Update EV colors and Station Counters"""
        if not self.gui:
            return
            
        # 0. Debug info
        vehicle_ids = active_evs
        all_traci_types = [traci.vehicle.getTypeID(v) for v in vehicle_ids]
        print(f"DEBUG Step {self.sim_step}: Total Cars={len(vehicle_ids)} | EvStates={len(self.ev_states)}")
        
        stations = self.station_manager.stations
        counts = {sid: {"charging": 0, "waiting": 0} for sid in stations}
        
        # 1. Get Charging Counts using TraCI-Native calls (100% Accurate)
        for s_id in stations.keys():
            try:
                # Actual cars plugged in
                charging_ids = traci.chargingstation.getVehicleIDs(s_id)
                counts[s_id]["charging"] = len(charging_ids)
                
                # Sync ev_states for these cars
                for ev_id in charging_ids:
                    if ev_id in self.ev_states:
                        self.ev_states[ev_id]["status"] = "charging"
            except:
                pass

        # 2. Calculate Waiting Counts (Committed cars not yet plugged in)
        for ev_id, state in self.ev_states.items():
            sid = state.get("committed_station")
            if sid in counts:
                status = state.get("status")
                # If they are committed but NOT in the charging list, they are 'waiting'
                try:
                    if status != "charging":
                        counts[sid]["waiting"] += 1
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
                
                # BAR 1: CHARGING (Left, BLUE to match station)
                poly_c = f"poly_c_{s_id}"
                c_h = max(1.0, charging * 5.0) 
                # Grow DOWNWARDS from y-35
                c_base = y - 35
                c_shape = [(x-10, c_base), (x-5, c_base), (x-5, c_base - c_h), (x-10, c_base - c_h)]
                c_color = (0, 0, 255, 220) # BLUE
                
                if poly_c in existing_polys:
                    traci.polygon.setShape(poly_c, c_shape)
                else:
                    traci.polygon.add(poly_c, c_shape, c_color, fill=True, layer=1000)
                
                # BAR 2: WAITING (Right, Orange)
                poly_w = f"poly_w_{s_id}"
                w_h = max(1.0, waiting * 5.0)
                # Grow DOWNWARDS from y-35
                w_base = y - 35
                w_shape = [(x+5, w_base), (x+10, w_base), (x+10, w_base - w_h), (x+5, w_base - w_h)]
                w_color = (255, 140, 0, 220) # Darker Orange for contrast
                if waiting > 3: w_color = (255, 0, 0, 220)
                
                if poly_w in existing_polys:
                    traci.polygon.setShape(poly_w, w_shape)
                else:
                    traci.polygon.add(poly_w, w_shape, w_color, fill=True, layer=1000)

        # Terminal Dashboard (Guaranteed way to see numbers)
        # Using the local 'counts' dictionary
        dash = " | ".join([f"{sid}: C={d['charging']} Q={d['waiting']}" for sid, d in counts.items()])
        print(f"\r[DASHBOARD Step {self.sim_step}] {dash}", end="")

        # Update Floating Dashboard
        if hasattr(self, 'dashboard') and self.dashboard:
            self.dashboard.update(counts)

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
        active_agents = []
        rewards = {}
        
        # REMOVED: Moved to the end of step() to ensure status updates are captured
        # self._update_visualization(vehicle_ids)
        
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
        if self.sim_step > 2000:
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
                     r = traci.vehicle.getRoute(ev_id)
                     idx = traci.vehicle.getRouteIndex(ev_id)
                     if idx < len(r) - 1:
                         continue
                     # If we are at the last edge but committed
                     if not traci.vehicle.isStopped(ev_id):
                         # Missed the stop!
                         print(f"DEBUG: {ev_id} Missed station! Resetting commitment to try again.")
                         self.ev_states[ev_id]["committed_station"] = None
                         # Allow falling through to roaming logic to keep moving
                     else:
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
        
        if action == 1:
            print(f"DEBUG: {ev_id} Committing to CS_0")
            self._commit_to_station(ev_id, "cs_0")
        elif action == 2:
            print(f"DEBUG: {ev_id} Committing to CS_1")
            self._commit_to_station(ev_id, "cs_1")
        elif action == 3:
            print(f"DEBUG: {ev_id} Committing to CS_2")
            self._commit_to_station(ev_id, "cs_2")
        elif action == 4:
            print(f"DEBUG: {ev_id} Committing to CS_3")
            self._commit_to_station(ev_id, "cs_3")
        elif action == 5:
            print(f"DEBUG: {ev_id} Committing to CS_4")
            self._commit_to_station(ev_id, "cs_4")
        elif action == 6:
            print(f"DEBUG: {ev_id} Committing to CS_5")
            self._commit_to_station(ev_id, "cs_5")
            
    def _commit_to_station(self, ev_id, station_id):
        current_edge = traci.vehicle.getRoadID(ev_id)
        # Fix for crash: Cannot route from internal edges (start with :)
        if current_edge.startswith(":") or not self.net.hasEdge(current_edge):
             print(f"DEBUG: {ev_id} on internal edge {current_edge}, delaying commitment.")
             return


        
        # Route logic using A*
        info = self.station_manager.get_station_info(station_id)
        target_edge = info["edge"]
        # current_edge already defined above
        
        # A* Route
        route_edges = self.router.find_route(current_edge, target_edge)
        if route_edges:
            try:
                traci.vehicle.setRoute(ev_id, route_edges)
                
                # Use explicit setStop to ensure it works
                # Lane ID: e.g. e_n_4_4_to_n_4_5_0
                # We assume lane 0 for now as per XML
                target_lane = target_edge + "_0" 
                
                # Flags: 0=STOP, 1=PARKING, 2=TRIGGERED, ...
                # We want it to stop for a duration OR until charged. 
                # For simplicity, fixed duration 300s (5 mins sim time) or use duration=2000 if we want it to fill up.
                # Actually, 300s is fine.
                
                traci.vehicle.setStop(ev_id, target_edge, pos=info["pos"], laneIndex=0, duration=180, flags=0)
                # print(f"DEBUG: Sent {ev_id} to {station_id} at {target_edge}")
                
                # SUCCESS: Now we commit
                self.ev_states[ev_id]["committed_station"] = station_id
                self.station_manager.increment_queue(station_id)
            except Exception as e:
                # print(f"Failed to set stop for {ev_id}: {e}")
                # Ensure clean state
                self.ev_states[ev_id]["committed_station"] = None
                
                # Force Departure (Circle Block)
                # If we missed the stop, we need to get off this edge to try again
                try:
                    out_edges = self.net.getEdge(target_edge).getOutgoing()
                    if out_edges:
                         next_edge = list(out_edges)[0].getID() # Deterministic escape
                         traci.vehicle.changeTarget(ev_id, next_edge)
                         # print(f"DEBUG: {ev_id} Forced to circle layout due to missed stop.")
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

            # must be at station edge AND actually stopped
            if edge == info["edge"] and is_stopped and speed < 0.5:
                if st["status"] != "charging":
                    st["status"] = "charging"
                    print(f"DEBUG: {ev_id} STARTED CHARGING at {station_id}")
                return

            # if it was charging and started moving -> done
            if st["status"] == "charging" and speed > 0.5:
                print(f"DEBUG: {ev_id} FINISHED CHARGING. Resetting.")
                st["committed_station"] = None
                st["status"] = "driving"
                return

        except:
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
        responses = self.station_manager.handle_low_battery_signal(ev_id, None)
        
        bat = self._get_battery_pct(ev_id)
        obs = [bat]

        
        current_edge = traci.vehicle.getRoadID(ev_id)
        
        station_ids = ["cs_0", "cs_1", "cs_2", "cs_3", "cs_4", "cs_5"]
        for sid in station_ids:
            resp = responses.get(sid, {"location_edge": "None", "queue_length": 0})
            s_edge = resp["location_edge"]
            dist_val = 5000.0
            
            # Robust distance check: Avoid internal edges crash or bad math
            if s_edge != "None" and not current_edge.startswith(":"):
                try:
                    dist_val = traci.simulation.getDistanceRoad(current_edge, 0, s_edge, 0, isDriving=True)
                    if dist_val < 0: dist_val = 5000.0 # Fallback for unreachable
                except:
                    pass
            
            obs.append(dist_val)
            obs.append(float(resp["queue_length"]))
            
        # Speed removed to keep vector size 11
        # obs.append(speed)
        
        return np.array(obs, dtype=np.float32)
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
            row = {
                "timestep": self.sim_step,
                "ev_id": ev_id,
                "position": pos,
                "battery": bat,
                "target": target,
                "cs_0_queue": queues.get("cs_0", 0),
                "cs_1_queue": queues.get("cs_1", 0),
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
