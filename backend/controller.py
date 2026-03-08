import os
import sys
import json
import time
import traci
from yolo_detector import VehicleDetector
from siren_detector import SirenDetector

# Ensure SUMO_HOME is set
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    print("Warning: Please declare environment variable 'SUMO_HOME' to use SUMO Python tools.")

SUMO_CMD = ["sumo", "-c", "../sumo_data/cross.sumocfg"]

def get_simulated_density():
    """Fallback: Gets true vehicle density from SUMO edges to feed realistic data to UI"""
    try:
        n = traci.edge.getLastStepVehicleNumber("N2C")
        s = traci.edge.getLastStepVehicleNumber("S2C")
        e = traci.edge.getLastStepVehicleNumber("E2C")
        w = traci.edge.getLastStepVehicleNumber("W2C")
        return {"North": n, "South": s, "East": e, "West": w}
    except Exception as e:
        return {"North": 0, "South": 0, "East": 0, "West": 0}

def main():
    # Initialize YOLO detector with camera index 0 (Mobile camera feed)
    detector = VehicleDetector(video_path=0)
    detector.start()
    
    # Initialize Audio Siren detector for dual-verification
    audio_detector = SirenDetector()
    audio_detector.start()
    
    try:
        traci.start(SUMO_CMD)
    except Exception as e:
        print(f"Failed to start TraCI: {e}")
        print("Please ensure you have generated the cross.net.xml file using 'netconvert'.")
        return

    step = 0
    metrics_file = "../metrics.json"
    tls_id = "center"
    
    print("Starting simulation...")
    while step < 3600:
        traci.simulationStep()
        
        # Every 10 steps, record metrics and make AI-based light adjustments
        if step % 10 == 0:
            # For demonstration, we use SUMO's reported density.
            # To use YOLO density with emergency detection: 
            densities, emergency_lane = detector.get_lane_densities()
            # densities = get_simulated_density() # Uncomment to revert to SUMO data
            
            siren_active = audio_detector.is_siren_active()
            
            ns_traffic = densities["North"] + densities["South"]
            ew_traffic = densities["East"] + densities["West"]
            
            current_phase = traci.trafficlight.getPhase(tls_id)
            
            # Simple AI Traffic Logic & Emergency Override
            phase_name = "Unknown"
            effective_emergency_lane = None
            try:
                # DUAL VERIFICATION: Must visually see proxy vehicle AND hear the siren
                if emergency_lane and siren_active:
                    effective_emergency_lane = emergency_lane
                    if emergency_lane in ["North", "South"]:
                        traci.trafficlight.setPhase(tls_id, 0) # Phase 0 is typically N/S Green
                        phase_name = "🚨 EMERGENCY (N/S)"
                    else:
                        traci.trafficlight.setPhase(tls_id, 2) # Phase 2 is typically E/W Green
                        phase_name = "🚨 EMERGENCY (E/W)"
                else:
                    # Normal logic (just reads current phase for now)
                    phase_name = f"Phase {current_phase}"
            except Exception:
                phase_name = "Unknown"

            # Calculate Next Switch time in seconds
            try:
                # getNextSwitch returns the absolute simulation time the phase ends
                next_switch_sim_time = traci.trafficlight.getNextSwitch(tls_id)
                current_sim_time = traci.simulation.getTime()
                time_remaining = max(0.0, next_switch_sim_time - current_sim_time)
            except Exception:
                time_remaining = 0.0

            state = {
                "step": step,
                "densities": densities,
                "ns_traffic": ns_traffic,
                "ew_traffic": ew_traffic,
                "current_phase": phase_name,
                "current_phase_index": current_phase,
                "time_remaining_sec": time_remaining,
                "emergency_override": effective_emergency_lane,
                "siren_active": siren_active,
                "visual_emergency_spotted": bool(emergency_lane),
                "timestamp": time.time()
            }
            
            with open(metrics_file, "w") as f:
                json.dump(state, f)
                
            time.sleep(0.1) # Slow down execution to allow dashboard to read in real-time
                
        step += 1

    detector.stop()
    audio_detector.stop()
    traci.close()

if __name__ == "__main__":
    main()
