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
    # Obs: [Bat, D1, Q1, D2, Q2, D3, Q3, D4, Q4, D5, Q5]
    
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
    # 5 stations, starts at index 1
    for i in range(5):
        base = 1 + i*2
        d = obs[base]
        q = obs[base+1]
        state_list.append(bin_dist(d))
        state_list.append(bin_queue(q))
        
    return tuple(state_list)

def train():
    # Check for headless flag
    gui_mode = True
    if len(sys.argv) > 1 and "--headless" in sys.argv:
        gui_mode = False
        
    env = EVChargingEnv("city.sumocfg", gui=gui_mode)
    agent = QLearningAgent(env.action_space_size)
    
    num_episodes = 50
    
    # Logging Setup
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"training_log_{timestamp}.csv")
    
    with open(log_file, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Episode", "Total_Reward", "Steps", "Epsilon", "Avg_Q_Value"])
    
    print(f"Logging training data to: {log_file}")

    for episode in range(num_episodes):
        print(f"Starting Episode {episode+1}")
        obs_dict, info = env.reset()
        
        episode_reward = 0
        steps = 0
        total_q_values = 0
        q_count = 0 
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

            obs_dict = next_obs_dict
            
            if env.gui:
                time.sleep(0.1)
        
        agent.save()
        
        # Log Episode Stats
        avg_q = total_q_values / q_count if q_count > 0 else 0
        print(f"Episode {episode+1} Complete. Reward: {episode_reward:.2f}, Steps: {steps}, Avg Q: {avg_q:.2f}")
        
        with open(log_file, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([episode+1, episode_reward, steps, agent.epsilon, avg_q])
    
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
