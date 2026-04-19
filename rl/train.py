import os
import sys
import numpy as np
import pickle
import time
from collections import defaultdict
import csv
import datetime

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env.ev_charging_env import EVChargingEnv

class QLearningAgent:
    def __init__(self, action_space_size, alpha=0.1, gamma=0.99, epsilon=0.1):
        self.q_table = defaultdict(lambda: np.zeros(action_space_size))
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.action_space_size = action_space_size

    def get_action(self, state):
        if np.random.random() < self.epsilon:
            return np.random.randint(self.action_space_size)
        
        # Random tie breaking for argmax
        q_values = self.q_table[state]
        max_q = np.max(q_values)
        actions = np.flatnonzero(q_values == max_q)
        return np.random.choice(actions)

    def update(self, state, action, reward, next_state):
        # Q(s,a) = Q(s,a) + alpha * (r + gamma * max(Q(s',a')) - Q(s,a))
        best_next_action = np.argmax(self.q_table[next_state])
        td_target = reward + self.gamma * self.q_table[next_state][best_next_action]
        td_error = td_target - self.q_table[state][action]
        self.q_table[state][action] += self.alpha * td_error

    def save(self, filename="q_table.pkl"):
        with open(filename, "wb") as f:
            pickle.dump(dict(self.q_table), f)

    def load(self, filename="q_table.pkl"):
        try:
            with open(filename, "rb") as f:
                self.q_table = defaultdict(lambda: np.zeros(self.action_space_size), pickle.load(f))
        except FileNotFoundError:
            print("No saved model found, starting fresh.")

def discretize_state(obs):
    # Obs: [Bat, D1, Q1, D2, Q2, D3, Q3, D4, Q4, D5, Q5, D6, Q6, D7, Q7]
    
    # Simple binning
    def bin_dist(d):
        if d < 500: return 0
        if d < 1000: return 1
        return 2

    def bin_queue(q):
        if q < 1: return 0
        if q < 3: return 1
        return 2
        
    state_list = []
    # 7 stations, starts at index 1
    for i in range(7):
        base = 1 + i*2
        if base < len(obs):
            d = obs[base]
            q = obs[base+1] if base+1 < len(obs) else 0
            state_list.append(bin_dist(d))
            state_list.append(bin_queue(q))
        else:
            # Fallback for shorter observations
            state_list.append(2)  # Far distance
            state_list.append(2)  # High queue
        
    return tuple(state_list)

def train():
    # Check for headless flag
    gui_mode = True
    if len(sys.argv) > 1 and "--headless" in sys.argv:
        gui_mode = False
        
    # High‑level description for anyone reading the console
    print("=== EV CHARGING RL TRAINING ===")
    print("This script trains a Q-learning agent that decides which charging station")
    print("a low-battery EV should drive to in a SUMO traffic simulation.")
    print("After each episode, we log reward, queue statistics, and charging outcomes\n.")
    
    env = EVChargingEnv("city.sumocfg", gui=gui_mode)
    agent = QLearningAgent(env.action_space_size)
    
    num_episodes = 50 if gui_mode else 10
    
    # Logging Setup
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"training_log_{timestamp}.csv")
    
    with open(log_file, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Episode",           # Index of the training run
            "Total_Reward",      # Sum of step rewards; higher is better
            "Steps",             # Number of simulation steps in the episode
            "Epsilon",           # Exploration rate of the Q-learning agent
            "Avg_Q_Value",       # Average Q-value over visited state-action pairs
            "Cars_Charged",      # Unique EVs that successfully charged
            "Cars_Low_Battery",  # Unique EVs that ever requested help (low battery)
            "Total_Decisions",   # How many routing decisions the agent made
            "Avg_Queue_Length",  # Mean queue length at charging stations
            "Max_Queue_Length",  # Longest observed queue at any station
            "Charging_Stations_Used"  # How many distinct stations were used
        ])
    
    print(f"Logging training data to CSV file:\n  {log_file}\n")
    print("CSV columns (per episode):")
    print("  Episode, Total_Reward, Steps, Epsilon, Avg_Q_Value,")
    print("  Cars_Charged, Cars_Low_Battery, Total_Decisions,")
    print("  Avg_Queue_Length, Max_Queue_Length, Charging_Stations_Used\n")

    # Keep track of episode-level rewards for a final summary
    episode_rewards = []

    for episode in range(num_episodes):
        print("=" * 70)
        print(f"Starting Episode {episode+1}/{num_episodes}")
        obs_dict, info = env.reset()
        
        episode_reward = 0
        steps = 0
        total_q_values = 0
        q_count = 0
        cars_charged = set()  # Track which cars successfully charged
        cars_low_battery = set()  # Track cars that went low on battery
        total_decisions = 0  # Count of decisions made
        queue_lengths = []  # Track queue lengths over episode
        stations_used = set()  # Track which stations were used
        
        # My env reset returns get_observations() which might be empty if no one is low bat.
        
        # We need to run step loop
        done = False
        
        # Store last state/action for agents to update Q later
        last_experiences = {} # {ev_id: (state, action)}
        
        while not done:
            # Get actions for agents needing decision
            action_dict = {}
            for ev_id, obs in obs_dict.items():
                state = discretize_state(obs)
                action = agent.get_action(state)
                action_dict[ev_id] = action
                last_experiences[ev_id] = (state, action)
                total_decisions += 1
                cars_low_battery.add(ev_id)
                
                # Track which station was chosen (action 1-7 = cs_0 to cs_6)
                if 1 <= action <= 7:
                    station_idx = action - 1
                    stations_used.add(f"cs_{station_idx}")
            
            # Step
            next_obs_dict, rewards, terminated, truncated, info = env.step(action_dict)
            done = terminated or truncated
            
            # Learning Step (Delayed Reward)
            # The reward comes continuously or at end. My Env returns -0.1 step penalty.
            # Q-Learning needs (s, a, r, s').
            # Here decision is ONE SHOT. State -> Action -> (Wait...) -> Done.
            # So s' is terminal? Or we treat the whole duration as reward accumulation?
            # Simplified: Update using immediate reward (if any) and assume next state is terminal or same?
            # Actually, standard RL loop:
            
            for ev_id, reward in rewards.items():
                if ev_id in last_experiences:
                    state, action = last_experiences[ev_id]
                    # If the agent is asked for another decision, we have s'.
                    # If not, we just accumulate reward? 
                    # For Q-learning we update every step?
                    # Let's simple update: s' is current "observability" (might be stale or non-existent).
                    # If ev needs decision again, it's next state.
                    
                    next_s = None
                    if ev_id in next_obs_dict:
                        next_s = discretize_state(next_obs_dict[ev_id])
                        agent.update(state, action, reward, next_s)
                        # Update last exp
                        # last_experiences[ev_id] = (next_s, next_action) - Wait, we will get new action in next loop
                    else:
                        # Agent is "busy" (driving/charging).
                        # We can treat this as transition to "Busy State" which has value 0?
                        # Or just accumulate reward and update when done?
                        # Standard Q-learning works on Step. 
                        # Let's perform update with same state or terminal if done?
                        pass
                        # Ideally: Update accumulated reward when task finishes.
                        
            # Accumulate stats
            episode_reward += sum(rewards.values())
            steps += 1
            
            # Track Q-values for stats
            for ev_id, (state, action) in last_experiences.items():
                 q_val = agent.q_table[state][action]
                 total_q_values += q_val
                 q_count += 1
            
            # Track charging status and queue lengths from environment
            # Check if any vehicles are charging
            try:
                # Access environment's station manager if possible
                if hasattr(env, 'station_manager'):
                    for station_id, station_data in env.station_manager.stations.items():
                        queue_lengths.append(station_data.get("queue", 0))
                    
                    # Check ev_states for charging vehicles
                    if hasattr(env, 'ev_states'):
                        for ev_id, state in env.ev_states.items():
                            if state.get("status") == "charging":
                                cars_charged.add(ev_id)
            except:
                pass

            obs_dict = next_obs_dict
            
            if env.gui:
                time.sleep(0.1)
        
        agent.save()

        # Store for overall statistics
        episode_rewards.append(episode_reward)
        
        # Calculate episode statistics
        avg_q = total_q_values / q_count if q_count > 0 else 0
        num_cars_charged = len(cars_charged)
        num_cars_low_battery = len(cars_low_battery)
        avg_queue = sum(queue_lengths) / len(queue_lengths) if queue_lengths else 0
        max_queue = max(queue_lengths) if queue_lengths else 0
        num_stations_used = len(stations_used)
        
        # Log Episode Stats in a human-readable way
        print(f"\nEpisode {episode+1} summary:")
        print(f"  Total reward: {episode_reward:.2f} "
              f"(higher means fewer penalties for low battery / waiting)")
        print(f"  Steps in simulation: {steps}")
        print(f"  Average Q-value over visited state-action pairs: {avg_q:.2f}")
        print(f"  Cars charged at least once: {num_cars_charged}")
        print(f"  Cars that requested help (low battery at some point): {num_cars_low_battery}")
        print(f"  Agent routing decisions made: {total_decisions}")
        print(f"  Average queue length at stations: {avg_queue:.2f}")
        print(f"  Maximum queue length at any station: {max_queue}")
        print(f"  Number of distinct charging stations used: {num_stations_used}\n")
        
        with open(log_file, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                episode+1, episode_reward, steps, agent.epsilon, avg_q,
                num_cars_charged, num_cars_low_battery, total_decisions,
                avg_queue, max_queue, num_stations_used
            ])
    
    # Final high-level training summary
    if episode_rewards:
        avg_reward_overall = np.mean(episode_rewards)
        best_reward = np.max(episode_rewards)
        print("=" * 70)
        print("TRAINING COMPLETE")
        print(f"  Episodes run: {num_episodes}")
        print(f"  Average episode reward: {avg_reward_overall:.2f}")
        print(f"  Best episode reward: {best_reward:.2f}")
        print(f"\nDetailed per-episode metrics are available in:\n  {log_file}\n")
    else:
        print("No episodes were completed; no training statistics available.")

    env.close()

if __name__ == "__main__":
    try:
        train()
    except Exception as e:
        import traceback
        with open("crash_log_train.txt", "w") as f:
            f.write(traceback.format_exc())
        print("CRASH DETECTED! See crash_log_train.txt for details.")
        traceback.print_exc()
        input("Press Enter to exit...")
