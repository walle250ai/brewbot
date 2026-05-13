
import sys
import os
import json
import time
import structlog

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.simulation.config import SimConfig
from src.simulation.environment import BrewBotEnv
from src.simulation.workspace import Workspace
from src.planning import IKSolver, TrajectoryPlanner, MotionLibrary
from src.control import RobotController
from src.vision.sim_camera import SimCamera
from src.vision.cup_detector import CupDetector
from src.vision.pipeline import VisionPipeline
from src.control.recipe import RecipeLoader
from src.control.state_machine import BrewStateMachine


logger = structlog.get_logger()


def main():
    # 1. Initialize simulation
    config = SimConfig(gui=True)
    env = BrewBotEnv(config)
    env.setup()

    import pybullet_data

    urdf_path = os.path.join(pybullet_data.getDataPath(), "ur5e/ur5e.urdf")
    if not os.path.exists(urdf_path):
        urdf_path = os.path.join(pybullet_data.getDataPath(), "urdf/ur5.urdf")
    if not os.path.exists(urdf_path):
        urdf_path = os.path.join(pybullet_data.getDataPath(), "franka_panda/panda.urdf")
        logger.warning("Using Franka Panda instead of UR5e")

    robot_id = env.load_robot(urdf_path)
    env.reset()

    workspace = Workspace(env.client_id, env)
    workspace.build()
    workspace.spawn_cup()

    # 2. Initialize planning
    ik_solver = IKSolver()
    planner = TrajectoryPlanner(ik_solver)
    motion_lib = MotionLibrary(planner, workspace)
    controller = RobotController(env, robot_id)

    # 3. Initialize vision
    camera = SimCamera(env)
    detector = CupDetector(camera)
    vision = VisionPipeline(camera, detector)

    # 4. Initialize recipe and state machine
    recipe_loader = RecipeLoader("configs/recipes.yaml")
    machine = BrewStateMachine(controller, motion_lib, vision, recipe_loader)

    task = None
    try:
        # 5. Start brew
        task = machine.start_brew("milk_tea")
        logger.info("Brew task started", task_id=task.task_id)

        # 6. Poll status
        start_time = time.time()
        timeout = 120
        while time.time() - start_time < timeout:
            current_task = machine.get_task_status(task.task_id)
            logger.info(
                "Brew status",
                status=current_task.status,
                step=f"{current_task.current_step}/{current_task.total_steps}",
            )
            if current_task.status in ["COMPLETE", "ERROR"]:
                break
            time.sleep(0.5)

        # 7-10. Final checks
        final_task = machine.get_task_status(task.task_id)
        print("\nFinal task dict:")
        print(json.dumps(final_task.model_dump(), indent=2))
        assert final_task.status == "COMPLETE", f"Task failed with status: {final_task.status}"
        print("\nFull brew test PASSED")

    except KeyboardInterrupt:
        logger.info("KeyboardInterrupt received, canceling brew")
        if machine:
            machine.cancel()
    finally:
        logger.info("Closing simulation environment")
        env.close()


if __name__ == "__main__":
    main()
