import pybullet as p
import pybullet_data
import structlog
from typing import List
from .config import SimConfig, JointState


logger = structlog.get_logger()


class BrewBotEnv:
    def __init__(self, config: SimConfig):
        self.config = config
        self.client_id = -1
        self.plane_id = -1
        self.robot_id = -1
        self.non_fixed_joints = []
        logger.info("Initializing BrewBotEnv")

    def setup(self):
        logger.info("Setting up PyBullet environment")
        if self.config.gui:
            self.client_id = p.connect(p.GUI)
            logger.debug("Connected to PyBullet in GUI mode")
        else:
            self.client_id = p.connect(p.DIRECT)
            logger.debug("Connected to PyBullet in DIRECT mode")

        p.setGravity(0, 0, self.config.gravity, physicsClientId=self.client_id)
        p.setTimeStep(self.config.timestep, physicsClientId=self.client_id)
        p.setAdditionalSearchPath(pybullet_data.getDataPath())
        self.plane_id = p.loadURDF("plane.urdf", physicsClientId=self.client_id)
        logger.info("Loaded plane URDF", plane_id=self.plane_id)

    def load_robot(self, urdf_path: str) -> int:
        logger.info("Loading robot URDF", urdf_path=urdf_path)
        self.robot_id = p.loadURDF(
            urdf_path,
            basePosition=[0, 0, 0.8],
            physicsClientId=self.client_id,
        )

        self.non_fixed_joints = []
        num_joints = p.getNumJoints(self.robot_id, physicsClientId=self.client_id)
        for joint_idx in range(num_joints):
            joint_info = p.getJointInfo(self.robot_id, joint_idx, physicsClientId=self.client_id)
            if joint_info[2] != p.JOINT_FIXED:
                self.non_fixed_joints.append(joint_idx)

        logger.info("Robot loaded successfully", robot_id=self.robot_id, non_fixed_joints=len(self.non_fixed_joints))
        return self.robot_id

    def step(self, n: int = 1):
        for _ in range(n):
            p.stepSimulation(physicsClientId=self.client_id)

    def reset(self):
        logger.info("Resetting robot to home position")
        home_config = [0, -1.57, 1.57, -1.57, -1.57, 0]
        for joint_idx, pos in zip(self.non_fixed_joints, home_config):
            p.resetJointState(
                self.robot_id,
                joint_idx,
                targetValue=pos,
                physicsClientId=self.client_id
            )
        logger.debug("Reset robot joint states", home_config=home_config)

    def get_joint_states(self) -> List[JointState]:
        joint_states = []
        for joint_idx in self.non_fixed_joints:
            joint_info = p.getJointInfo(self.robot_id, joint_idx, physicsClientId=self.client_id)
            joint_state = p.getJointState(self.robot_id, joint_idx, physicsClientId=self.client_id)
            joint_states.append(JointState(
                joint_index=joint_idx,
                position=joint_state[0],
                velocity=joint_state[1],
                torque=joint_state[3],
                name=joint_info[1].decode('utf-8')
            ))
        return joint_states

    def close(self):
        logger.info("Disconnecting PyBullet")
        if self.client_id != -1:
            p.disconnect(physicsClientId=self.client_id)
