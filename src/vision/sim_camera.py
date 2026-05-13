import numpy as np
import pybullet as p
import cv2
from typing import Tuple
import yaml
from pathlib import Path
from ..simulation.environment import BrewBotEnv


class SimCamera:
    def __init__(self, env: BrewBotEnv, width: int = 640, height: int = 480):
        self.env = env
        self.width = width
        self.height = height
        self.camera_pos = [0.0, -0.8, 1.2]
        self.camera_target = [0.5, 0.0, 0.85]
        self.fov = 60
        self.near = 0.1
        self.far = 5.0

    @property
    def view_matrix(self):
        return p.computeViewMatrix(
            cameraEyePosition=self.camera_pos,
            cameraTargetPosition=self.camera_target,
            cameraUpVector=[0, 0, 1],
            physicsClientId=self.env.client_id
        )

    @property
    def projection_matrix(self):
        return p.computeProjectionMatrixFOV(
            fov=self.fov,
            aspect=self.width / self.height,
            nearVal=self.near,
            farVal=self.far,
            physicsClientId=self.env.client_id
        )

    def get_rgb(self) -> np.ndarray:
        _, _, rgb, _, _ = p.getCameraImage(
            width=self.width,
            height=self.height,
            viewMatrix=self.view_matrix,
            projectionMatrix=self.projection_matrix,
            physicsClientId=self.env.client_id
        )
        rgb_array = np.array(rgb, dtype=np.uint8).reshape((self.height, self.width, 4))
        return rgb_array[:, :, :3]

    def get_depth(self) -> np.ndarray:
        _, _, _, raw_depth, _ = p.getCameraImage(
            width=self.width,
            height=self.height,
            viewMatrix=self.view_matrix,
            projectionMatrix=self.projection_matrix,
            physicsClientId=self.env.client_id
        )
        depth_buffer = np.array(raw_depth).reshape((self.height, self.width))
        depth_meters = self.far * self.near / (self.far - (self.far - self.near) * depth_buffer)
        return depth_meters.astype(np.float32)

    def get_rgbd(self) -> Tuple[np.ndarray, np.ndarray]:
        _, _, rgb, depth, _ = p.getCameraImage(
            width=self.width,
            height=self.height,
            viewMatrix=self.view_matrix,
            projectionMatrix=self.projection_matrix,
            physicsClientId=self.env.client_id
        )
        rgb_array = np.array(rgb, dtype=np.uint8).reshape((self.height, self.width, 4))[:, :, :3]
        depth_buffer = np.array(depth).reshape((self.height, self.width))
        depth_array = self.far * self.near / (self.far - (self.far - self.near) * depth_buffer)
        depth_array = depth_array.astype(np.float32)
        return rgb_array, depth_array

    def project_to_world(self, pixel_x: int, pixel_y: int, depth_map: np.ndarray) -> np.ndarray:
        depth = depth_map[pixel_y, pixel_x]

        view_mat = np.array(self.view_matrix).reshape(4, 4).T
        proj_mat = np.array(self.projection_matrix).reshape(4, 4).T
        vp_mat = proj_mat @ view_mat
        inv_vp_mat = np.linalg.inv(vp_mat)

        ndc_x = (2.0 * pixel_x) / self.width - 1.0
        ndc_y = 1.0 - (2.0 * pixel_y) / self.height

        point_ndc = np.array([ndc_x, ndc_y, 2 * depth - 1, 1.0])
        point_world_homo = inv_vp_mat @ point_ndc
        point_world = point_world_homo[:3] / point_world_homo[3]

        return point_world

    def save_frame(self, path: str):
        rgb = self.get_rgb()
        cv2.imwrite(path, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))


def load_camera_config(config_path: str):
    config_path = Path(config_path)
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    return config
