import os
import sys
import time
import numpy as np
from train import QLearningAgent, discretize_state

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env.ev_charging_env import EVChargingEnv

def evaluate():
    # Run with GUI to visualize
    env = EVChargingEnv("city.sumocfg", gui=True)
    agent = QLearningAgent(env.action_space_size, epsilon=0.0) # Greedy
    agent.load("q_table.pkl")
    
    print("Starting Evaluation - Watch the GUI window (it will auto-start)")
    print("!!! LIVE DASHBOARD WILL APPEAR BELOW IN THIS TERMINAL !!!")
    obs_dict, info = env.reset()
    done = False
    
    total_rewards = {}
    step_count = 0
    
    while not done:
        step_count += 1
        action_dict = {}
        for ev_id, obs in obs_dict.items():
            state = discretize_state(obs)
            action = agent.get_action(state)
            action_dict[ev_id] = action
            print(f"Step {step_count} | Agent {ev_id} chooses Action {action}")
        
        obs_dict, rewards, terminated, truncated, info = env.step(action_dict)
        done = terminated or truncated
        
        # Reduced sleep for better "play" feel
        time.sleep(0.02)
        
        for ev, r in rewards.items():
            total_rewards[ev] = total_rewards.get(ev, 0) + r
            
        if step_count % 100 == 0:
            print(f"Progress: Step {step_count} completed...")
            
    print("Evaluation Complete")
    print("Total Rewards per Agent:", total_rewards)
    env.close()

if __name__ == "__main__":
    try:
        evaluate()
    except Exception as e:
        import traceback
        with open("crash_log_eval.txt", "w") as f:
            f.write(traceback.format_exc())
        print("CRASH DETECTED! See crash_log_eval.txt for details.")
        traceback.print_exc()
        input("Press Enter to exit...")
