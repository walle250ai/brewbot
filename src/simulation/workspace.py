import pybullet as p
import numpy as np
import structlog
from typing import Dict, Optional
from .environment import BrewBotEnv


logger = structlog.get_logger()


class Workspace:
    def __init__(self, pybullet_client, env: BrewBotEnv):
        self.client = pybullet_client
        self.env = env
        self.object_ids: Dict[str, int] = {}
        self.cup_ids: list[int] = []
        self._active_cup_id: int | None = None
        logger.info("Initializing Workspace")

    def build(self) -> Dict[str, int]:
        logger.info("Building workspace objects")
        self._create_table()
        self._create_dispensers()
        self._create_cup_holder()
        self._create_stirrer_holder()
        logger.info("Workspace built successfully", object_ids=self.object_ids)
        return self.object_ids

    def _create_table(self):
        collision_shape = p.createCollisionShape(
            p.GEOM_BOX,
            halfExtents=[0.6, 0.4, 0.025],
            physicsClientId=self.client
        )
        visual_shape = p.createVisualShape(
            p.GEOM_BOX,
            halfExtents=[0.6, 0.4, 0.025],
            rgbaColor=[0.5, 0.5, 0.5, 1.0],
            physicsClientId=self.client
        )
        self.object_ids["table"] = p.createMultiBody(
            baseMass=0,
            baseCollisionShapeIndex=collision_shape,
            baseVisualShapeIndex=visual_shape,
            basePosition=[0.5, 0, 0.775],
            physicsClientId=self.client
        )

    def _create_dispensers(self):
        dispenser_configs = [
            {"name": "dispenser_0", "pos": [0.6, -0.2, 0.9], "color": [1.0, 0.9, 0.7, 1.0]},
            {"name": "dispenser_1", "pos": [0.6, 0.0, 0.9], "color": [0.6, 0.3, 0.0, 1.0]},
            {"name": "dispenser_2", "pos": [0.6, 0.2, 0.9], "color": [1.0, 1.0, 1.0, 1.0]},
        ]
        for config in dispenser_configs:
            collision_shape = p.createCollisionShape(
                p.GEOM_CYLINDER,
                radius=0.04,
                height=0.25,
                physicsClientId=self.client
            )
            visual_shape = p.createVisualShape(
                p.GEOM_CYLINDER,
                radius=0.04,
                length=0.25,
                rgbaColor=config["color"],
                physicsClientId=self.client
            )
            self.object_ids[config["name"]] = p.createMultiBody(
                baseMass=0,
                baseCollisionShapeIndex=collision_shape,
                baseVisualShapeIndex=visual_shape,
                basePosition=config["pos"],
                physicsClientId=self.client
            )

    def _create_cup_holder(self):
        collision_shape = p.createCollisionShape(
            p.GEOM_CYLINDER,
            radius=0.045,
            height=0.01,
            physicsClientId=self.client
        )
        visual_shape = p.createVisualShape(
            p.GEOM_CYLINDER,
            radius=0.045,
            length=0.01,
            rgbaColor=[0.0, 0.0, 0.0, 1.0],
            physicsClientId=self.client
        )
        self.object_ids["cup_holder"] = p.createMultiBody(
            baseMass=0,
            baseCollisionShapeIndex=collision_shape,
            baseVisualShapeIndex=visual_shape,
            basePosition=[0.3, 0.0, 0.86],
            physicsClientId=self.client
        )

    def _create_stirrer_holder(self):
        collision_shape = p.createCollisionShape(
            p.GEOM_BOX,
            halfExtents=[0.03, 0.03, 0.02],
            physicsClientId=self.client
        )
        visual_shape = p.createVisualShape(
            p.GEOM_BOX,
            halfExtents=[0.03, 0.03, 0.02],
            rgbaColor=[0.7, 0.7, 0.7, 1.0],
            physicsClientId=self.client
        )
        self.object_ids["stirrer_holder"] = p.createMultiBody(
            baseMass=0,
            baseCollisionShapeIndex=collision_shape,
            baseVisualShapeIndex=visual_shape,
            basePosition=[0.45, 0.25, 0.82],
            physicsClientId=self.client
        )

    def get_dispenser_pos(self, index: int) -> np.ndarray:
        if index not in [0, 1, 2]:
            raise ValueError(f"Dispenser index must be 0, 1, or 2, got {index}")
        name = f"dispenser_{index}"
        pos, _ = p.getBasePositionAndOrientation(
            self.object_ids[name],
            physicsClientId=self.client
        )
        return np.array(pos)

    def get_cup_pos(self) -> np.ndarray:
        if self._active_cup_id is not None:
            pos, _ = p.getBasePositionAndOrientation(
                self._active_cup_id, physicsClientId=self.client
            )
            return np.array(pos)
        # 没有杯子时返回杯托位置作为默认值
        pos, _ = p.getBasePositionAndOrientation(
            self.object_ids["cup_holder"], physicsClientId=self.client
        )
        return np.array(pos)

    def spawn_cup(self) -> int:
        logger.info("Spawning a cup")
        # 如果已有杯子，先移除
        if self._active_cup_id is not None:
            self.remove_cup(self._active_cup_id)
        
        cup_pos = self.get_cup_pos()
        cup_pos[2] += 0.06
        collision_shape = p.createCollisionShape(
            p.GEOM_CYLINDER,
            radius=0.04,
            height=0.12,
            physicsClientId=self.client
        )
        visual_shape = p.createVisualShape(
            p.GEOM_CYLINDER,
            radius=0.04,
            length=0.12,
            rgbaColor=[0.9, 0.9, 0.9, 1.0],
            physicsClientId=self.client
        )
        cup_id = p.createMultiBody(
            baseMass=0.1,
            baseCollisionShapeIndex=collision_shape,
            baseVisualShapeIndex=visual_shape,
            basePosition=cup_pos,
            physicsClientId=self.client
        )
        self.cup_ids.append(cup_id)
        self._active_cup_id = cup_id
        return cup_id

    def remove_cup(self, body_id: int):
        logger.info("Removing cup", cup_id=body_id)
        if body_id in self.cup_ids:
            p.removeBody(body_id, physicsClientId=self.client)
            self.cup_ids.remove(body_id)
            if self._active_cup_id == body_id:
                self._active_cup_id = None
