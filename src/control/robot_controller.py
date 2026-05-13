
import numpy as np
import time
import pybullet as p
import structlog
from typing import List
from ..simulation.environment import BrewBotEnv
from ..planning.trajectory import Trajectory

logger = structlog.get_logger()


class RobotController:
    def __init__(self, env: BrewBotEnv, robot_id: int):
        self.env = env
        self.robot_id = robot_id
        self._joint_indices = []
        
        # Detect controllable joints (non-fixed)
        num_joints = p.getNumJoints(self.robot_id, physicsClientId=self.env.client_id)
        for joint_idx in range(num_joints):
            joint_info = p.getJointInfo(self.robot_id, joint_idx, physicsClientId=self.env.client_id)
            if joint_info[2] != p.JOINT_FIXED:
                self._joint_indices.append(joint_idx)
        
        # 只取前 6 个可控关节（兼容 UR5e 6DOF 和 Panda 7DOF 等不同机械臂）
        if len(self._joint_indices) > 6:
            logger.warning(
                "Robot has more than 6 controllable joints, using first 6",
                total_joints=len(self._joint_indices)
            )
            self._joint_indices = self._joint_indices[:6]
        elif len(self._joint_indices) < 6:
            raise ValueError(f"Robot has only {len(self._joint_indices)} controllable joints, need at least 6")

    def execute_trajectory(self, trajectory: Trajectory, realtime: bool = False):
        if not trajectory.points:
            return
        
        start_time = time.time() if realtime else None
        prev_timestamp = 0.0
        
        for point in trajectory.points:
            # Set target positions
            p.setJointMotorControlArray(
                self.robot_id,
                self._joint_indices,
                p.POSITION_CONTROL,
                targetPositions=point.joint_angles,
                forces=[150.0] * 6,
                targetVelocities=[0.0] * 6,
                positionGains=[0.1] * 6,
                velocityGains=[1.0] * 6,
                physicsClientId=self.env.client_id
            )
            
            # Calculate time delta
            delta_t = point.timestamp - prev_timestamp
            prev_timestamp = point.timestamp
            
            # Number of simulation steps needed
            num_steps = int(delta_t / self.env.config.timestep)
            
            if realtime:
                # Realtime execution: step simulation and sleep to match wall time
                target_wall_time = start_time + point.timestamp
                for _ in range(num_steps):
                    self.env.step()
                    remaining = target_wall_time - time.time()
                    if remaining > 0:
                        time.sleep(remaining / num_steps)
            else:
                # Non-realtime: just step simulation
                self.env.step(num_steps)

    def get_current_joints(self) -> List[float]:
        joint_states = p.getJointStates(
            self.robot_id,
            self._joint_indices,
            physicsClientId=self.env.client_id
        )
        return [state[0] for state in joint_states]

    def get_end_effector_pos(self) -> np.ndarray:
        # Link 6 is end effector
        link_state = p.getLinkState(
            self.robot_id,
            6,
            computeForwardKinematics=True,
            physicsClientId=self.env.client_id
        )
        return np.array(link_state[0])

    def emergency_stop(self):
        # Set all joint velocities to 0
        p.setJointMotorControlArray(
            self.robot_id,
            self._joint_indices,
            p.VELOCITY_CONTROL,
            targetVelocities=[0.0] * 6,
            forces=[150.0] * 6,
            physicsClientId=self.env.client_id
        )
        self.env.step(10)
