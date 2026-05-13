import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.simulation.config import SimConfig
from src.simulation.environment import BrewBotEnv
from src.simulation.workspace import Workspace
from src.vision.sim_camera import SimCamera
from src.vision.cup_detector import CupDetector
from src.vision.pipeline import VisionPipeline


def main():
    config = SimConfig(gui=False)
    env = BrewBotEnv(config)
    env.setup()
    workspace = Workspace(env.client_id, env)
    workspace.build()
    # Spawn cup at [0.3, 0.0, 0.92]
    cup_pos = [0.3, 0.0, 0.92]
    # Create a cup manually at the specified position (since workspace.spawn_cup uses get_cup_pos())
    import pybullet as p
    collision_shape = p.createCollisionShape(
        p.GEOM_CYLINDER,
        radius=0.04,
        height=0.12,
        physicsClientId=env.client_id
    )
    visual_shape = p.createVisualShape(
        p.GEOM_CYLINDER,
        radius=0.04,
        length=0.12,
        rgbaColor=[0.9, 0.9, 0.9, 1.0],
        physicsClientId=env.client_id
    )
    p.createMultiBody(
        baseMass=0.1,
        baseCollisionShapeIndex=collision_shape,
        baseVisualShapeIndex=visual_shape,
        basePosition=cup_pos,
        physicsClientId=env.client_id
    )

    camera = SimCamera(env)
    detector = CupDetector(camera, use_color_fallback=True)
    pipeline = VisionPipeline(camera, detector)

    # 预热：先跑 5 次让滑动窗口积累历史
    print("Warming up sliding window...")
    for _ in range(5):
        pipeline.run_once()

    # 正式检测：统计 5 次结果
    detected_count = 0
    for i in range(5):
        state = pipeline.run_once()
        print(f"Cycle {i+1}: detected={state.cup_detected}, pos={state.cup_world_pos}")
        if state.cup_detected:
            detected_count += 1

    pipeline.save_debug_frame(output_dir="outputs/vision/")
    assert detected_count >= 4, f"Expected >= 4 detections, got {detected_count}"
    print("Vision OK")
    env.close()


if __name__ == "__main__":
    main()
