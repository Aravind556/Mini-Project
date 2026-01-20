import pandas as pd
import matplotlib.pyplot as plt
import os
import glob

def visualize_logs(log_dir="logs"):
    # Find latest log
    list_of_files = glob.glob(os.path.join(log_dir, '*.csv'))
    if not list_of_files:
        print("No logs found.")
        return
    
    latest_file = max(list_of_files, key=os.path.getctime)
    print(f"Visualizing: {latest_file}")
    
    df = pd.read_csv(latest_file)
    
    # 1. Battery vs Time (Group by EV)
    plt.figure(figsize=(10, 6))
    for ev_id, group in df.groupby('ev_id'):
        plt.plot(group['timestep'], group['battery'], label=ev_id)
    plt.xlabel('Timestep')
    plt.ylabel('Battery %')
    plt.title('Battery Depletion Over Time')
    plt.legend()
    plt.savefig(os.path.join(log_dir, 'battery_plot.png'))
    plt.close()
    
    # 2. Queue Length vs Time
    plt.figure(figsize=(10, 6))
    plt.plot(df['timestep'], df['cs_0_queue'], label='CS_0 Output')
    plt.plot(df['timestep'], df['cs_1_queue'], label='CS_1 Output')
    # Since df has rows for each EV, we need to drop duplicates for environment state
    env_df = df[['timestep', 'cs_0_queue', 'cs_1_queue']].drop_duplicates()
    plt.plot(env_df['timestep'], env_df['cs_0_queue'], label='CS_0')
    plt.plot(env_df['timestep'], env_df['cs_1_queue'], label='CS_1')
    plt.xlabel('Timestep')
    plt.ylabel('Queue Length')
    plt.title('Station Queues Over Time')
    plt.legend()
    plt.savefig(os.path.join(log_dir, 'queue_plot.png'))
    plt.close()
    
    # 3. Actions taken
    # Filter for interesting events?
    
    print("Plots saved to logs directory.")

if __name__ == "__main__":
    visualize_logs()
