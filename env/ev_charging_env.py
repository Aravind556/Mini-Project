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
        self.action_space_size = 3 
        # Action: 0: Keep, 1: Goto CS_0, 2: Goto CS_1
        self.action_space = spaces.Discrete(self.action_space_size)
        
        # Obs: [Bat, Dist1, Q1, Dist2, Q2, Speed]
        self.observation_space_size = 6 
        self.observation_space = spaces.Box(
            low=np.array([0, 0, 0, 0, 0, 0]), 
            high=np.array([100, 10000, 100, 10000, 100, 50]), 
            dtype=np.float32
        ) 
        
        self.ev_states = {} # {ev_id: {state...}}
        self.charging_time = 300 # seconds fixed for simplicity or based on power
        self.low_battery_threshold = 25 # percent
        
        self.sim_step = 0
        self.done = False
        
        # Logging & Viz
        self.log_dir = "logs"
        os.makedirs(self.log_dir, exist_ok=True)
        self.step_logs = []
        self.episode_summaries = []
        self.episode_history = []
        self.station_pois_initialized = False

    def start_sumo(self):
        sumo_binary = "sumo-gui" if self.gui else "sumo"
        traci.start([sumo_binary, "-c", self.sumocfg, "--step-length", "1.0"])
        
        # Init router with the running network
        # Using sumolib to parse the net file
        net_file = "net/city.net.xml"
        if not os.path.exists(net_file):
            print("Network file not found. Please run net/build_network.bat")
            sys.exit(1)
            
        self.net = sumolib.net.readNet(net_file)
        self.router = AStarRouter(self.net)

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        
        # Save previous episode summary if exists
        if self.step_logs:
            self._save_episode_summary()

        try:
            traci.close()
        except:
            pass
            
        self.start_sumo()
        self.sim_step = 0
        self.station_manager = StationManager() # Reset queues
        self.ev_states = {}
        
        # Reset logs
        self.step_logs = []
        self.station_pois_initialized = False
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
        """Initialize POIs for queues at stations"""
        if self.station_pois_initialized:
            return
            
        try:
            stations = self.station_manager.stations
            for s_id, data in stations.items():
                edge_id = data["edge"]
                pos = data["pos"]
                
                # Calculate coordinates
                edge = self.net.getEdge(edge_id)
                # Helper to get coordinate from position
                shape = edge.getShape() 
                # Simple approximation: get 'from' node or interpolate
                # Let's just use the lane shape
                lane = edge.getLane(0)
                coords = lane.getShape()
                try:
                    # Interpolate
                    x, y = sumolib.geomhelper.positionAtShapeOffset(coords, pos)
                    # Shift slightly to be "above" (y-axis)
                    y += 10 
                    
                    traci.poi.add(s_id, x, y, (255, 255, 255, 255), "Queue: 0", 0) # layer 0, hidden?
                    # Set type to text
                    traci.poi.setType(s_id, "Queue: 0")
                    traci.poi.setWidth(s_id, 10.0) # Size
                    traci.poi.setHeight(s_id, 5.0)
                    traci.poi.setColor(s_id, (0, 0, 0, 255)) 
                except Exception as e:
                    print(f"Failed to add POI: {e}")
            self.station_pois_initialized = True
        except Exception:
            pass
            
    def _update_visualization(self, active_evs):
        """Update EV colors and Queue Texts"""
        if not self.gui:
            return
            
        # 1. Update Queues
        stations = self.station_manager.stations
        for s_id, data in stations.items():
            q = data["queue"]
            label = f"Q: {q}"
            try:
                traci.poi.setType(s_id, label) # Update Label
            except:
                pass
                
        # 2. Update EV Colors
        for ev_id in active_evs:
            try:
                bat_pct = self._get_battery_pct(ev_id)
                color = self._get_battery_color(bat_pct)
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
        
        # Viz Update
        self._update_visualization(vehicle_ids)
        
        for ev_id in vehicle_ids:
            if traci.vehicle.getTypeID(ev_id) != "electric_car":
                continue
            
            if ev_id not in self.ev_states:
                self._init_ev_state(ev_id)
            
            self._update_ev_state(ev_id)
            
            # Check for decision trigger
            if self._needs_decision(ev_id):
                active_agents.append(ev_id)
                
                # VISUAL EVENT: Highligth decision
                if self.gui:
                     traci.vehicle.setColor(ev_id, (0, 0, 255, 255)) # Blue flash

            # Collect rewards
            rewards[ev_id] = self._calculate_reward(ev_id)
            
        # Roaming Logic
        self._manage_roaming(vehicle_ids)
        
        # Logging
        self._log_step(vehicle_ids, active_agents, rewards)
            
        terminated = False
        truncated = False
        if self.sim_step > 1000 and len(vehicle_ids) == 0:
            terminated = True
            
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
                
                if traci.vehicle.isStopped(ev_id):
                    continue
                
                # Check execution state
                current_edge = traci.vehicle.getRoadID(ev_id)
                # Handle internal edges or off-road
                if current_edge.startswith(":") or current_edge == "":
                    continue

                route = traci.vehicle.getRoute(ev_id)
                index = traci.vehicle.getRouteIndex(ev_id)
                
                # If we are nearing the end of the route
                remaining_edges = len(route) - index
                
                if remaining_edges < 5:
                    # with open("roaming_debug.txt", "a") as f:
                    #     f.write(f"{ev_id} needs route update. Current: {current_edge}, Remaining: {remaining_edges}\n")

                    new_route = None
                    
                    # Strategy 1: Find path to random destination
                    for _ in range(10): 
                        target = np.random.choice(all_edges)
                        if target == current_edge: continue
                        
                        path = self.router.find_route(current_edge, target)
                        if path and len(path) > 2: 
                            new_route = path
                            break
                    
                    # Strategy 2: Just pick a random neighbor and go there (Random Walk)
                    if not new_route:
                        edge_obj = self.net.getEdge(current_edge)
                        outgoing = edge_obj.getOutgoing()
                        valid_neighbors = []
                        for c in outgoing:
                            # robustly handle sumolib return types
                            if hasattr(c, 'getTo'):
                                valid_neighbors.append(c.getTo().getID())
                            elif hasattr(c, 'getID'): # Check if it is an edge itself
                                valid_neighbors.append(c.getID())
                        
                        if valid_neighbors:
                            next_edge = np.random.choice(valid_neighbors)
                            new_route = [current_edge, next_edge]
                        else:
                            with open("roaming_debug.txt", "a") as f:
                                 f.write(f"{ev_id}: No neighbors for {current_edge}\n")

                    
                    if new_route:
                        try:
                            # Verify route continuity
                            if new_route[0] != current_edge:
                                # This should not happen if logic is correct
                                with open("roaming_debug.txt", "a") as f:
                                     f.write(f"{ev_id} Invalid route start: {new_route[0]} vs {current_edge}\n")
                            else:
                                traci.vehicle.setRoute(ev_id, new_route)
                                # with open("roaming_debug.txt", "a") as f:
                                #      f.write(f"{ev_id} Updated route length: {len(new_route)}\n")
                        except Exception as e:
                            with open("roaming_debug.txt", "a") as f:
                                f.write(f"Failed to set route for {ev_id}: {e}\n")

            except Exception as e:
                with open("roaming_debug.txt", "a") as f:
                    f.write(f"Error in roaming {ev_id}: {e}\n")

    def _init_ev_state(self, ev_id):
        self.ev_states[ev_id] = {
            "committed_station": None,
            "status": "driving", # driving, queuing, charging
            "last_action": 0
        }

    def _update_ev_state(self, ev_id):
        # Update battery, pos
        # Check if arrived at station
        st = self.ev_states[ev_id]
        if st["committed_station"]:
            # Check distance to station
            # If close, start charging logic (simulated or using sumo charging)
            pass

    def _needs_decision(self, ev_id):
        # Logic: Battery < 25% AND not committed
        bat = traci.vehicle.getParameter(ev_id, "device.battery.actualBatteryCapacity")
        if bat == "": # Fallback to new key if old key is empty, or vice-versa
             bat = traci.vehicle.getParameter(ev_id, "device.battery.energy")
             
        max_bat = traci.vehicle.getParameter(ev_id, "device.battery.maximumBatteryCapacity")
        if max_bat == "":
             max_bat = traci.vehicle.getParameter(ev_id, "device.battery.capacity")
             
        try:
            bat_pct = (float(bat) / float(max_bat)) * 100
        except:
            bat_pct = 100
            
        if bat_pct <= self.low_battery_threshold and self.ev_states[ev_id]["committed_station"] is None:
            return True
        return False

    def _apply_action(self, ev_id, action):
        # 0: Continue (do nothing, but if low battery and ignored, it might die. Agent should learn)
        # 1: Commit CS_0
        # 2: Commit CS_1
        
        if action == 1:
            self._commit_to_station(ev_id, "cs_0")
        elif action == 2:
            self._commit_to_station(ev_id, "cs_1")
            
    def _commit_to_station(self, ev_id, station_id):
        self.ev_states[ev_id]["committed_station"] = station_id
        self.station_manager.increment_queue(station_id)
        
        # Route logic using A*
        info = self.station_manager.get_station_info(station_id)
        target_edge = info["edge"]
        current_edge = traci.vehicle.getRoadID(ev_id)
        
        # A* Route
        route_edges = self.router.find_route(current_edge, target_edge)
        if route_edges:
            traci.vehicle.setRoute(ev_id, route_edges)
            # traci.vehicle.setStop(ev_id, target_edge, pos=info["pos"], duration=300, flags=2) # Charging stop
            # Note: SUMO charging station takes over if stop is defined
            # We must use proper stop definitions for charging station
            traci.vehicle.setChargingStationStop(ev_id, station_id, duration=300)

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
        
        bat = traci.vehicle.getParameter(ev_id, "device.battery.actualBatteryCapacity")
        if bat == "":
            bat = traci.vehicle.getParameter(ev_id, "device.battery.energy")
        bat = float(bat)
        
        obs = [bat]
        
        current_edge = traci.vehicle.getRoadID(ev_id)
        
        for sid in ["cs_0", "cs_1"]:
            resp = responses[sid]
            obs.append(100.0) # Mock dist
            obs.append(resp["queue_length"])
            float(resp["queue_length"])
            
        speed = traci.vehicle.getSpeed(ev_id)
        obs.append(speed)
        
        return np.array(obs, dtype=np.float32)
    def _calculate_reward(self, ev_id):
        # Spec 7.3
        return -0.1 # Existence penalty

    def _get_battery_pct(self, ev_id):
        # Helper to get battery
        bat = traci.vehicle.getParameter(ev_id, "device.battery.actualBatteryCapacity")
        if bat == "":
             bat = traci.vehicle.getParameter(ev_id, "device.battery.energy")
        max_bat = traci.vehicle.getParameter(ev_id, "device.battery.maximumBatteryCapacity")
        if max_bat == "":
             max_bat = traci.vehicle.getParameter(ev_id, "device.battery.capacity")
             
        try:
            return (float(bat) / float(max_bat)) * 100
        except:
            return 100

    def _get_battery_color(self, pct):
        # Green -> Yellow -> Red
        # RGB
        if pct > 50:
            # Green (0, 255, 0) to Yellow (255, 255, 0)
            # 50 -> 255red
            # 100 -> 0red
            # Green always 255
            factor = (100 - pct) / 50.0
            r = int(255 * factor)
            g = 255
            b = 0
            return (r, g, b, 255)
        else:
            # Yellow (255, 255, 0) to Red (255, 0, 0)
            # 50 -> 255green
            # 0 -> 0green
            # Red always 255
            factor = pct / 50.0
            r = 255
            g = int(255 * factor)
            b = 0
            return (r, g, b, 255)
    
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
