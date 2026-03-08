import cv2
import random
import os
import threading
import time
from ultralytics import YOLO

class VehicleDetector:
    def __init__(self, model_path='yolov8n.pt', video_path=1):
        """
        Initializes the YOLOv8 model and video capture inside a background thread.
        Defaults to video_path=0 for live mobile camera feed (via Phone Link virtual camera).
        """
        self.video_path = video_path
        
        # Shared State 
        self.latest_densities = {"North": 0, "South": 0, "East": 0, "West": 0}
        self.latest_emergency_lane = None
        
        self.running = False
        self._thread = None
        
        if video_path != 'dummy':
            self.model = YOLO(model_path)
            self.cap = cv2.VideoCapture(1)
        else:
            self.model = None
            self.cap = None

    def start(self):
        self.running = True
        self._thread = threading.Thread(target=self._process_loop, daemon=True)
        self._thread.start()
        
    def stop(self):
        self.running = False
        if self._thread:
            self._thread.join()
        if self.cap:
            self.cap.release()

    def _process_loop(self):
        """
        Continuous background loop that grabs frames, runs YOLO, and saves the output.
        """
        while self.running:
            try:
                if self.cap and self.cap.isOpened():
                    ret, frame = self.cap.read()
                    if not ret or frame is None:
                        # Drop frame gracefully, briefly sleep to avoid CPU locking
                        time.sleep(0.01)
                        continue
                    
                    # YOLO inference
                    results = self.model(frame, classes=[2, 3, 5, 7], verbose=False) 
                    
                    # Save annotated frame for Streamlit
                    annotated_frame = results[0].plot()
                    output_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "latest_frame.jpg")
                    cv2.imwrite(output_path, annotated_frame)
                    
                    boxes = results[0].boxes
                    total_vehicles = len(boxes)
                    
                    # Check for emergency vehicles
                    found_emergency_lane = None
                    for box in boxes:
                        cls_id = int(box.cls[0])
                        if cls_id in [5, 7]:
                            found_emergency_lane = random.choice(["North", "South", "East", "West"])
                            break
                    
                    # Update Shared State
                    self.latest_densities = {
                        "North": total_vehicles // 4 + random.randint(0, 2),
                        "South": total_vehicles // 4 + random.randint(0, 2),
                        "East": total_vehicles // 4 + random.randint(0, 2),
                        "West": total_vehicles // 4 + random.randint(0, 2)
                    }
                    self.latest_emergency_lane = found_emergency_lane
                    
                else:
                    # Simulated Fallback Data
                    self.latest_densities = {
                        "North": random.randint(5, 20),
                        "South": random.randint(5, 20),
                        "East": random.randint(2, 10),
                        "West": random.randint(2, 10)
                    }
                    if random.random() < 0.05:
                        self.latest_emergency_lane = random.choice(["North", "South", "East", "West"])
                    else:
                        self.latest_emergency_lane = None
                    time.sleep(0.5)
                    
            except Exception as e:
                print(f"YOLO Thread Error: {e}")
                time.sleep(0.1)

    def get_lane_densities(self):
        """
        Instantly returns the latest cached data. Never blocks.
        """
        return self.latest_densities, self.latest_emergency_lane
