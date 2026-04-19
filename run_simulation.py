import os
import subprocess
import sys
import shutil

def check_dependencies():
    # Attempt to auto-detect SUMO_HOME if not set
    if 'SUMO_HOME' not in os.environ:
        # Common default paths
        possible_paths = [
            r"C:\Program Files (x86)\Eclipse\Sumo",
            r"C:\Users\praya\AppData\Local\Eclipse\Sumo", # User specific
            r"C:\Program Files\Eclipse\Sumo"
        ]
        for p in possible_paths:
            if os.path.exists(p):
                os.environ['SUMO_HOME'] = p
                print(f"Auto-detected SUMO_HOME: {p}")
                break
                
    if 'SUMO_HOME' not in os.environ:
        print("Error: SUMO_HOME environment variable is not set.")
        print("Please install SUMO and follow the instructions.")
        input("Press Enter to exit...")
        sys.exit(1)
        
    # Ensure bin is in PATH
    bin_path = os.path.join(os.environ['SUMO_HOME'], 'bin')
    if bin_path not in os.environ['PATH']:
        os.environ['PATH'] += os.pathsep + bin_path

def build_network():
    net_file = os.path.join("net", "city.net.xml")
    if not os.path.exists(net_file):
        print("Building SUMO network...")
        
        cmd = ["netconvert", "--node-files", "net/city.nod.xml", "--edge-files", "net/city.edg.xml", "--output-file", "net/city.net.xml", "--tls.guess"]
        try:
            subprocess.run(cmd, check=True)
            print("Network built successfully.")
        except Exception as e:
            print(f"Failed to build network: {e}")
            print("Please run net/build_network.bat manually.")
            sys.exit(1)

def main():
    check_dependencies()
    build_network()
    
    print("Select mode:")
    print("1. Train Agent (50 episodes)")
    print("2. Evaluate Agent (GUI)")
    print("3. Train Agent (Headless - 10 episodes)")
    
    choice = input("Enter choice (1/2/3): ")
    
    if choice == "1":
        subprocess.run([sys.executable, "rl/train.py"])
    elif choice == "2":
        subprocess.run([sys.executable, "rl/evaluate.py"])
    elif choice == "3":
        subprocess.run([sys.executable, "rl/train.py", "--headless"])
    else:
        print("Invalid choice")

if __name__ == "__main__":
    main()
