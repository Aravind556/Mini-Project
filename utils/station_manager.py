class StationManager:
    def __init__(self):
        # Configured manually or parsed from XML
        self.stations = {
            "cs_0": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_4_4_to_n_4_5",
                "pos": 25.0, # Approximate midpoint
                "wait_time_per_car": 300, # Estimated seconds to charge
                "active": True
            },
            "cs_1": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_5_5_to_n_5_4",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": True
            },
            "cs_2": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_3_3_to_n_3_4",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": True
            },
            "cs_3": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_6_6_to_n_6_5",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": True
            },
            "cs_4": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_2_2_to_n_2_3",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": True
            },
            "cs_5": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_0_0_to_n_0_1",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": True
            },
            "cs_6": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_7_7_to_n_7_6",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": True
            },
            "cs_7": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_4_1_to_n_4_2",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": False # New Station (High Area)
            },
            "cs_8": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_7_2_to_n_7_3",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": False # New Station (Medium Area)
            },
            "cs_9": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_0_2_to_n_0_3",
                "pos": 25.0,
                "wait_time_per_car": 300,
                "active": False # New Station (Low Area)
            }
        }
    
    def set_station_active(self, station_id, active: bool):
        if station_id in self.stations:
            self.stations[station_id]["active"] = active

    
    
    # get_station_info is kept simple, but external callers should check 'active'
    # Moved definition below to avoid duplicates
        
    def increment_queue(self, station_id):
        if station_id in self.stations:
            self.stations[station_id]["queue"] += 1
            
    def decrement_queue(self, station_id):
        if station_id in self.stations and self.stations[station_id]["queue"] > 0:
            self.stations[station_id]["queue"] -= 1

    def handle_low_battery_signal(self, ev_id, ev_pos):
        """
        Simulate all stations hearing the signal and responding effectively.
        Returns a dictionary of responses keyed by station_id.
        """
        responses = {}
        for sid, data in self.stations.items():
            # Response content as per spec 4.2
            resp = {
                "target_ev": ev_id,
                "station_id": sid,
                "queue_length": data["queue"] if data.get("active", True) else 999, # Mask queue if inactive
                "power": data["power"],
                "est_wait_time": (data["queue"] * data["wait_time_per_car"]) if data.get("active", True) else 99999,
                "location_edge": data["edge"] if data.get("active", True) else "None", # Hide location if inactive
                "active": data.get("active", True)
            }
            responses[sid] = resp
        return responses
    
    # --- New Optimized Methods ---
    def get_active_station_locations(self):
        """Returns static map data {sid: edge} for active stations only."""
        return {sid: d["edge"] for sid, d in self.stations.items() if d.get("active", True)}

    def query_specific_stations(self, station_ids, ev_id):
        """Returns dynamic status ONLY for the requested list of stations."""
        responses = {}
        for sid in station_ids:
            if sid in self.stations:
                data = self.stations[sid]
                # Dynamic Query Response
                resp = {
                     "station_id": sid,
                     "queue_length": data["queue"],
                     "est_wait_time": data["queue"] * data["wait_time_per_car"],
                     "active": data.get("active", True),
                     "location_edge": data["edge"] # Included for convenience
                }
                responses[sid] = resp
        return responses

    def get_station_info(self, station_id):
        return self.stations.get(station_id)

    def reset_queues(self):
        """Clears queues while preserving 'active' status and other config."""
        for sid in self.stations:
            self.stations[sid]["queue"] = 0
