class StationManager:
    def __init__(self):
        # Configured manually or parsed from XML
        self.stations = {
            "cs_0": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_4_4_to_n_4_5",
                "pos": 25.0, # Approximate midpoint
                "wait_time_per_car": 300 # Estimated seconds to charge
            },
            "cs_1": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_5_5_to_n_5_4",
                "pos": 25.0,
                "wait_time_per_car": 300
            },
            "cs_2": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_1_1_to_n_1_2",
                "pos": 25.0,
                "wait_time_per_car": 300
            },
            "cs_3": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_7_7_to_n_7_6",
                "pos": 25.0,
                "wait_time_per_car": 300
            },
            "cs_4": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_3_3_to_n_3_4",
                "pos": 25.0,
                "wait_time_per_car": 300
            },
            "cs_5": {
                "queue": 0,
                "power": 20000,
                "edge": "e_n_6_6_to_n_6_5",
                "pos": 25.0,
                "wait_time_per_car": 300
            }
        }
    
    def get_station_info(self, station_id):
        return self.stations.get(station_id)
        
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
                "queue_length": data["queue"],
                "power": data["power"],
                "est_wait_time": data["queue"] * data["wait_time_per_car"],
                "location_edge": data["edge"]
            }
            responses[sid] = resp
        return responses
