import numpy as np
import cv2
from pydantic import BaseModel

try:
    from ultralytics import YOLO
    _YOLO_AVAILABLE = True
except ImportError:
    _YOLO_AVAILABLE = False
from typing import List, Optional
from .sim_camera import SimCamera


class DetectionResult(BaseModel):
    detected: bool
    bbox: Optional[List[int]] = None
    center_pixel: Optional[List[int]] = None
    world_pos: Optional[np.ndarray] = None
    confidence: float

    class Config:
        arbitrary_types_allowed = True


class CupDetector:
    def __init__(
        self,
        camera: SimCamera,
        model_path: str = "yolov8n.pt",
        conf_threshold: float = 0.4,
        use_color_fallback: bool = True
    ):
        self._model = YOLO(model_path) if _YOLO_AVAILABLE else None
        self._camera = camera
        self.conf_threshold = conf_threshold
        self.use_color_fallback = use_color_fallback
        self._history: list[DetectionResult] = []
        self._history_size: int = 5

    def _detect_by_color(self, rgb: np.ndarray, depth: np.ndarray) -> DetectionResult:
        """
        OpenCV 后备检测：在 PyBullet 仿真中，杯子是白色圆柱体（RGB ≈ [230,230,230]）。
        使用亮度阈值 + 圆形度过滤找到杯子轮廓。
        """
        # 转灰度，提取高亮区域（白色物体）
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        _, mask = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
        
        # 形态学去噪
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        best_contour = None
        best_score = 0.0
        
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 200 or area > 50000:   # 面积过滤
                continue
            # 圆形度：4π×面积/周长²，圆形=1.0，矩形≈0.78
            perimeter = cv2.arcLength(cnt, True)
            if perimeter == 0:
                continue
            circularity = 4 * np.pi * area / (perimeter ** 2)
            if circularity < 0.4:            # 过滤非圆形
                continue
            score = circularity * np.sqrt(area)
            if score > best_score:
                best_score = score
                best_contour = cnt
        
        if best_contour is None:
            return DetectionResult(detected=False, confidence=0.0)
        
        x, y, w, h = cv2.boundingRect(best_contour)
        cx, cy = x + w // 2, y + h // 2
        world_pos = self._camera.project_to_world(cx, cy, depth)
        
        return DetectionResult(
            detected=True,
            bbox=[x, y, x + w, y + h],
            center_pixel=[cx, cy],
            world_pos=world_pos,
            confidence=min(best_score / 5000.0, 0.85)   # 归一化，最高 0.85（低于 YOLO）
        )

    def detect(
        self,
        rgb: np.ndarray,
        depth: np.ndarray
    ) -> DetectionResult:
        # 先用 YOLO（不可用时直接跳到颜色后备）
        detections = []
        if self._model is not None:
            results = self._model(rgb, verbose=False)
            for result in results:
                for box in result.boxes:
                    cls_id = int(box.cls[0])
                    conf = float(box.conf[0])
                    if cls_id in [39, 41] and conf > self.conf_threshold:
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        detections.append((conf, x1, y1, x2, y2))
        
        if detections:
            # YOLO 检测成功，使用 YOLO 结果
            detections.sort(reverse=True, key=lambda x: x[0])
            best_conf, x1, y1, x2, y2 = detections[0]
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
            world_pos = self._camera.project_to_world(cx, cy, depth)
            return DetectionResult(
                detected=True,
                bbox=[x1, y1, x2, y2],
                center_pixel=[cx, cy],
                world_pos=world_pos,
                confidence=best_conf
            )
        
        # YOLO 无结果，尝试颜色后备
        if self.use_color_fallback:
            return self._detect_by_color(rgb, depth)
        
        return DetectionResult(detected=False, confidence=0.0)

    def detect_stable(self, rgb: np.ndarray, depth: np.ndarray) -> DetectionResult:
        result = self.detect(rgb, depth)
        self._history.append(result)
        if len(self._history) > self._history_size:
            self._history.pop(0)
        
        successful = [r for r in self._history if r.detected]
        if len(successful) < len(self._history) // 2 + 1:
            return DetectionResult(detected=False, confidence=0.0)
        
        avg_pos = np.mean([r.world_pos for r in successful if r.world_pos is not None], axis=0)
        avg_conf = float(np.mean([r.confidence for r in successful]))
        best = successful[-1]
        return DetectionResult(
            detected=True,
            bbox=best.bbox,
            center_pixel=best.center_pixel,
            world_pos=avg_pos,
            confidence=avg_conf
        )

    def reset_history(self):
        self._history.clear()

    def draw_detection(
        self,
        rgb: np.ndarray,
        result: DetectionResult
    ) -> np.ndarray:
        annotated = rgb.copy()

        if result.detected and result.bbox is not None and result.center_pixel is not None:
            x1, y1, x2, y2 = result.bbox
            cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cx, cy = result.center_pixel
            cv2.drawMarker(annotated, (cx, cy), (0, 255, 0), cv2.MARKER_CROSS, 20, 2)
            
            if result.world_pos is not None:
                pos_str = f"Pos: ({result.world_pos[0]:.2f}, {result.world_pos[1]:.2f}, {result.world_pos[2]:.2f})"
                conf_str = f"Conf: {result.confidence:.2f}"
                cv2.putText(annotated, pos_str, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                cv2.putText(annotated, conf_str, (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                source = "YOLO" if result.confidence > 0.85 else "Color Fallback"
                source_str = f"Source: {source}"
                cv2.putText(annotated, source_str, (10, 90), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 165, 0), 2)

        return annotated
