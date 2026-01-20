import os
import subprocess
import sys
import shutil

def check_dependencies():
    if 'SUMO_HOME' not in os.environ:
        print("Error: SUMO_HOME environment variable is not set.")
        print("Please install SUMO and follow the instructions.")
        input("Press Enter to exit...")
        sys.exit(1)

def build_network():
    net_file = os.path.join("net", "city.net.xml")
    if not os.path.exists(net_file):
        print("Building SUMO network...")
        # Check if netconvert is in path
        if shutil.which("netconvert") is None:
             # Try using SUMO_HOME/bin
             bin_path = os.path.join(os.environ['SUMO_HOME'], 'bin')
             os.environ['PATH'] += os.pathsep + bin_path
        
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
    print("1. Train Agent (100 episodes)")
    print("2. Evaluate Agent (GUI)")
    
    choice = input("Enter choice (1/2): ")
    
    if choice == "1":
        subprocess.run([sys.executable, "rl/train.py"])
    elif choice == "2":
        subprocess.run([sys.executable, "rl/evaluate.py"])
    else:
        print("Invalid choice")

if __name__ == "__main__":
    main()
