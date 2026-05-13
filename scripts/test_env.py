import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pybullet_data
import structlog
from src.simulation.config import SimConfig
from src.simulation.environment import BrewBotEnv
from src.simulation.workspace import Workspace

structlog.configure(processors=[
    structlog.processors.TimeStamper(fmt="iso"),
    structlog.dev.ConsoleRenderer()
])
logger = structlog.get_logger()

def main():
    config = SimConfig(gui=True)
    env = BrewBotEnv(config)
    env.setup()
    logger.info("PyBullet connected")

    # 加载机器人（优先 UR5e，回退到 Panda）
    urdf_candidates = [
        os.path.join(pybullet_data.getDataPath(), "ur5e/ur5e.urdf"),
        os.path.join(pybullet_data.getDataPath(), "franka_panda/panda.urdf"),
    ]
    urdf_path = next((p for p in urdf_candidates if os.path.exists(p)), None)
    assert urdf_path, "No robot URDF found in pybullet_data"
    
    robot_id = env.load_robot(urdf_path)
    env.reset()
    logger.info("Robot loaded and reset", urdf=urdf_path)

    # 构建工作台场景
    workspace = Workspace(env.client_id, env)
    workspace.build()
    cup_id = workspace.spawn_cup()
    logger.info("Workspace built", cup_id=cup_id)

    # 打印关节状态
    joint_states = env.get_joint_states()
    for js in joint_states:
        logger.info("Joint state", name=js.name, position=round(js.position, 4))

    # 验证杯子位置
    cup_pos = workspace.get_cup_pos()
    logger.info("Cup position", pos=cup_pos.tolist())
    assert cup_pos[2] > 0.85, "Cup Z position too low"

    logger.info("Running 500 simulation steps...")
    env.step(500)

    print("\nEnvironment OK")
    input("Press Enter to close...")
    env.close()

if __name__ == "__main__":
    main()
