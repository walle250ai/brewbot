import time
import threading
import numpy as np
from pathlib import Path
from typing import Callable
from .sim_camera import SimCamera
from .cup_detector import CupDetector
from .workspace_state import WorkspaceState
import cv2


class VisionPipeline:
    def __init__(self, camera: SimCamera, detector: CupDetector):
        self.camera = camera
        self.detector = detector
        self._running = False
        self._thread: threading.Thread | None = None

    def run_once(self) -> WorkspaceState:
        rgb, depth = self.camera.get_rgbd()
        detection = self.detector.detect_stable(rgb, depth)
        cup_world_pos = None
        if detection.world_pos is not None:
            cup_world_pos = detection.world_pos.tolist()
        return WorkspaceState(
            cup_detected=detection.detected,
            cup_world_pos=cup_world_pos,
            timestamp=time.time()
        )

    def run_continuous(self, callback: Callable[[WorkspaceState], None], fps: int = 10):
        self._running = True
        interval = 1.0 / fps

        def loop():
            while self._running:
                state = self.run_once()
                callback(state)
                time.sleep(interval)

        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join()

    def save_debug_frame(self, output_dir: str = "outputs/vision/"):
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        rgb, depth = self.camera.get_rgbd()
        detection = self.detector.detect(rgb, depth)
        annotated_rgb = self.detector.draw_detection(rgb, detection)
        
        cv2.imwrite(str(output_path / "frame_test.png"), cv2.cvtColor(annotated_rgb, cv2.COLOR_RGB2BGR))
        np.save(output_path / "depth_raw.npy", depth)
