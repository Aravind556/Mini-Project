import os
import sys
import time
import numpy as np
from train import QLearningAgent, discretize_state

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env.ev_charging_env import EVChargingEnv

def evaluate():
    # High‑level description for anyone reading the console
    print("=== EV CHARGING RL EVALUATION ===")
    print("This script loads the trained Q-learning agent and evaluates it in the")
    print("SUMO-based EV charging environment. The agent uses a greedy policy")
    print("(epsilon = 0.0) to route low-battery EVs to charging stations.\n")

    # Run with GUI to visualize the behaviour in SUMO
    env = EVChargingEnv("city.sumocfg", gui=True)
    agent = QLearningAgent(env.action_space_size, epsilon=0.0)  # Greedy policy during evaluation
    agent.load("q_table.pkl")
    
    print("The SUMO GUI window should open automatically.")
    print("This terminal will show which actions the agent takes and a final")
    print("summary of cumulative rewards per EV.\n")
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
            print(f"[Decision] Step {step_count:4d} | EV {ev_id} -> Action {action}")
        
        obs_dict, rewards, terminated, truncated, info = env.step(action_dict)
        done = terminated or truncated
        
        # Reduced sleep for better "play" feel
        time.sleep(0.02)
        
        for ev, r in rewards.items():
            total_rewards[ev] = total_rewards.get(ev, 0) + r
            
        if step_count % 100 == 0:
            print(f"[Progress] {step_count} simulation steps completed...")
    
    # Final evaluation summary
    total_reward_all = sum(total_rewards.values())
    num_evs = len(total_rewards)

    print("\n=== EVALUATION COMPLETE ===")
    print(f"Total simulation steps: {step_count}")
    print(f"Number of EVs that received rewards: {num_evs}")
    print(f"Total reward over all EVs: {total_reward_all:.2f}")
    if num_evs > 0:
        print(f"Average reward per EV: {total_reward_all / num_evs:.2f}")
    print("\nDetailed reward per EV (more negative values usually mean more penalties")
    print("for low battery or waiting in queues):")
    print(total_rewards)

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
