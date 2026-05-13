
import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.simulation.config import SimConfig
from src.simulation.environment import BrewBotEnv
from src.simulation.workspace import Workspace
from src.planning import IKSolver, TrajectoryPlanner, MotionLibrary
from src.control import RobotController
import time


def main():
    # Initialize config with GUI enabled
    config = SimConfig(gui=True)
    
    # Initialize environment
    env = BrewBotEnv(config)
    env.setup()
    
    # Load UR5e robot from pybullet data
    # Let's check pybullet_data for urdf
    import pybullet_data
    urdf_path = os.path.join(pybullet_data.getDataPath(), "ur5e/ur5e.urdf")
    
    # If that's not available, let's use "urdf/ur5.urdf"
    if not os.path.exists(urdf_path):
        urdf_path = os.path.join(pybullet_data.getDataPath(), "urdf/ur5.urdf")
    if not os.path.exists(urdf_path):
        # Try "franka_panda/panda.urdf" as fallback?
        urdf_path = os.path.join(pybullet_data.getDataPath(), "franka_panda/panda.urdf")
        print("WARNING: Using Franka Panda instead of UR5e!")
    
    robot_id = env.load_robot(urdf_path)
    env.reset()
    
    # Initialize workspace
    workspace = Workspace(env.client_id, env)
    workspace.build()
    
    # Spawn a cup
    workspace.spawn_cup()
    
    # Initialize planning modules
    ik_solver = IKSolver()
    planner = TrajectoryPlanner(ik_solver)
    motion_lib = MotionLibrary(planner, workspace)
    
    # Initialize robot controller
    controller = RobotController(env, robot_id)
    
    print("=== Starting Motion Test ===")
    
    # 1. Home position
    print("\n1. Moving to home position")
    current_joints = controller.get_current_joints()
    traj_home = motion_lib.move_to_home(current_joints)
    controller.execute_trajectory(traj_home, realtime=True)
    print(f"End-effector position: {controller.get_end_effector_pos()}")
    time.sleep(1.0)
    
    # 2. Move to dispenser 0
    print("\n2. Moving to dispenser 0")
    current_joints = controller.get_current_joints()
    traj_dispenser = motion_lib.move_to_dispenser(current_joints, 0)
    controller.execute_trajectory(traj_dispenser, realtime=True)
    print(f"End-effector position: {controller.get_end_effector_pos()}")
    time.sleep(1.0)
    
    # 3. Activate dispenser
    print("\n3. Activating dispenser")
    current_joints = controller.get_current_joints()
    traj_activate = motion_lib.activate_dispenser(current_joints, 0)
    controller.execute_trajectory(traj_activate, realtime=True)
    print(f"End-effector position: {controller.get_end_effector_pos()}")
    time.sleep(1.0)
    
    # 4. Move back to home
    print("\n4. Moving back to home")
    current_joints = controller.get_current_joints()
    traj_home2 = motion_lib.move_to_home(current_joints)
    controller.execute_trajectory(traj_home2, realtime=True)
    print(f"End-effector position: {controller.get_end_effector_pos()}")
    
    print("\n=== Motion Test Complete ===")
    print("Press Ctrl+C to exit")
    
    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nExiting...")
    finally:
        env.close()


if __name__ == "__main__":
    main()
