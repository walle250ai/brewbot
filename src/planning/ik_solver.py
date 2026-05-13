
import numpy as np
from ikpy.chain import Chain
from ikpy.link import OriginLink, URDFLink


class IKSolver:
    def __init__(self):
        self.chain = Chain(name="ur5e", links=[
            OriginLink(),
            URDFLink(
                name="base",
                origin_translation=[0, 0, 0.1625],
                origin_orientation=[0, 0, 0],
                rotation=[0, 0, 0]
            ),
            URDFLink(
                name="shoulder",
                origin_translation=[0, 0, 0],
                origin_orientation=[0, 1.5708, 0],
                rotation=[0, 0, 1],
                bounds=(-6.28, 6.28)
            ),
            URDFLink(
                name="upper_arm",
                origin_translation=[-0.425, 0, 0],
                origin_orientation=[0, 0, 0],
                rotation=[0, 0, 1],
                bounds=(-6.28, 0.0)
            ),
            URDFLink(
                name="forearm",
                origin_translation=[-0.3922, 0, 0],
                origin_orientation=[0, 0, 0],
                rotation=[0, 0, 1],
                bounds=(-3.14, 3.14)
            ),
            URDFLink(
                name="wrist1",
                origin_translation=[0, 0, 0.1333],
                origin_orientation=[0, 1.5708, 0],
                rotation=[0, 0, 1],
                bounds=(-6.28, 6.28)
            ),
            URDFLink(
                name="wrist2",
                origin_translation=[0, 0.0997, 0],
                origin_orientation=[0, 0, 1.5708],
                rotation=[0, 0, 1],
                bounds=(-6.28, 6.28)
            ),
            URDFLink(
                name="wrist3",
                origin_translation=[0, 0, 0.0996],
                origin_orientation=[0, 0, 0],
                rotation=[0, 0, 0]
            )
        ])
        self.joint_bounds = [
            (-6.28, 6.28),  # shoulder
            (-6.28, 0.0),    # upper_arm
            (-3.14, 3.14),   # forearm
            (-6.28, 6.28),  # wrist1
            (-6.28, 6.28),  # wrist2
            (-6.28, 6.28)   # wrist3
        ]

    def solve(self, target_pos: np.ndarray, target_rot: np.ndarray | None = None, initial_joints: list[float] | None = None) -> list[float]:
        if initial_joints is None:
            initial_joints = [0.0] * 6
        initial_joints_full = [0.0] + initial_joints + [0.0]  # origin + 6 joints + fixed wrist3
        if target_rot is not None:
            target_matrix = np.eye(4)
            target_matrix[:3, :3] = target_rot
            target_matrix[:3, 3] = target_pos
            joint_angles_full = self.chain.inverse_kinematics(target_matrix, initial_position=initial_joints_full, orientation_mode="all")
        else:
            joint_angles_full = self.chain.inverse_kinematics(target_pos, initial_position=initial_joints_full)
        return joint_angles_full[1:7].tolist()  # indices 1-6 are the 6 active joints

    def forward(self, joint_angles: list[float]) -> tuple[np.ndarray, np.ndarray]:
        joint_angles_full = [0.0] + joint_angles + [0.0]  # origin + 6 joints + fixed wrist3
        frame_matrix = self.chain.forward_kinematics(joint_angles_full)
        pos = frame_matrix[:3, 3]
        rot = frame_matrix[:3, :3]
        return pos, rot

    def validate(self, joint_angles: list[float]) -> bool:
        if len(joint_angles) != 6:
            return False
        for angle, (min_angle, max_angle) in zip(joint_angles, self.joint_bounds):
            if angle < min_angle or angle > max_angle:
                return False
        return True
