import pyaudio
import numpy as np
import threading
import time

class SirenDetector:
    def __init__(self, chunk_size=2048, rate=44100):
        self.chunk_size = chunk_size
        self.rate = rate
        self.siren_active = False
        self.running = False
        self._thread = None
        
        # Typical Siren frequency bounds (ambulance/police/fire)
        self.freq_min = 500
        self.freq_max = 1600
        
    def start(self):
        """Starts the background audio listening thread."""
        self.running = True
        self._thread = threading.Thread(target=self._listen, daemon=True)
        self._thread.start()
        
    def stop(self):
        """Stops the audio thread."""
        self.running = False
        if self._thread:
            self._thread.join()
            
    def _listen(self):
        p = pyaudio.PyAudio()
        try:
            stream = p.open(format=pyaudio.paInt16,
                            channels=1,
                            rate=self.rate,
                            input=True,
                            frames_per_buffer=self.chunk_size)
            
            history = []
            
            while self.running:
                try:
                    # Read raw audio chunk
                    data = np.frombuffer(stream.read(self.chunk_size, exception_on_overflow=False), dtype=np.int16)
                    
                    # Compute FFT to analyze frequencies
                    fft_data = np.abs(np.fft.rfft(data))
                    freqs = np.fft.rfftfreq(self.chunk_size, 1.0/self.rate)
                    
                    # Find max amplitude frequency
                    dom_idx = np.argmax(fft_data)
                    dom_freq = freqs[dom_idx]
                    
                    # Calculate total energy to ensure we aren't picking up background noise/silence
                    peak_energy = fft_data[dom_idx]
                    
                    # If the loudest frequency is in the siren range and volume is notable
                    if self.freq_min <= dom_freq <= self.freq_max and peak_energy > 500000:
                        history.append(1)
                    else:
                        history.append(0)
                        
                    # Keep track of the last 15 chunks (~0.7 seconds of audio)
                    if len(history) > 15:
                        history.pop(0)
                        
                    # If it's consistently in the siren band (e.g. 10 of last 15 chunks)
                    self.siren_active = sum(history) >= 10
                    
                except Exception as e:
                    time.sleep(0.1)
                    
        except Exception as e:
            print(f"SirenDetector Error: Failed to open audio stream - {e}")
        finally:
            if 'stream' in locals() and stream.is_active():
                stream.stop_stream()
                stream.close()
            p.terminate()

    def is_siren_active(self):
        return self.siren_active

if __name__ == "__main__":
    print("Testing SirenDetector. Make some high-pitched siren noises!")
    detector = SirenDetector()
    detector.start()
    try:
        while True:
            if detector.is_siren_active():
                print("🚨 SIREN DETECTED! 🚨")
            else:
                print("Listening...")
            time.sleep(0.5)
    except KeyboardInterrupt:
        detector.stop()
