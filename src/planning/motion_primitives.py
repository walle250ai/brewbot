
import numpy as np
from typing import List
from .trajectory import TrajectoryPlanner, Trajectory, TrajectoryPoint
from ..simulation.workspace import Workspace


class MotionLibrary:
    home_joints: List[float] = [0.0, -1.57, 1.57, -1.57, -1.57, 0.0]

    def __init__(self, planner: TrajectoryPlanner, workspace: Workspace):
        self.planner = planner
        self.workspace = workspace

    def move_to_home(self, current_joints: List[float]) -> Trajectory:
        return self.planner.plan_joint(
            current_joints, self.home_joints, n_steps=50, duration=2.0
        )

    def move_to_dispenser(self, current_joints: List[float], dispenser_index: int) -> Trajectory:
        dispenser_pos = self.workspace.get_dispenser_pos(dispenser_index)
        target_pos = dispenser_pos.copy()
        target_pos[2] += 0.05  # offset +0.05m above dispenser
        return self.planner.plan_linear(current_joints, target_pos)

    def activate_dispenser(self, current_joints: List[float], dispenser_index: int, press_depth: float = 0.03) -> Trajectory:
        dispenser_pos = self.workspace.get_dispenser_pos(dispenser_index)
        target_pos_down = dispenser_pos.copy()
        target_pos_down[2] += 0.05 - press_depth  # move down press_depth
        target_pos_up = dispenser_pos.copy()
        target_pos_up[2] += 0.05  # back up to original position

        t1 = self.planner.plan_linear(current_joints, target_pos_down, n_steps=20, duration=0.5)
        t2 = self.planner.plan_linear(
            t1.points[-1].joint_angles, target_pos_up, n_steps=20, duration=0.5
        )
        return self.planner.blend(t1, t2)

    def move_to_cup(self, current_joints: List[float]) -> Trajectory:
        cup_pos = self.workspace.get_cup_pos()
        target_pos = cup_pos.copy()
        target_pos[2] += 0.15  # position above cup
        return self.planner.plan_linear(current_joints, target_pos)

    def stir(self, current_joints: List[float], n_circles: int = 3) -> Trajectory:
        cup_pos = self.workspace.get_cup_pos()
        center_pos = cup_pos.copy()
        center_pos[2] += 0.1  # stir height above cup holder
        radius = 0.02

        # Number of steps per circle
        steps_per_circle = 40
        total_steps = n_circles * steps_per_circle
        duration_per_circle = 0.8
        total_duration = n_circles * duration_per_circle

        points = []
        step_joints = current_joints
        for i in range(total_steps):
            theta = 2 * np.pi * (i / steps_per_circle)
            x = center_pos[0] + radius * np.cos(theta)
            y = center_pos[1] + radius * np.sin(theta)
            z = center_pos[2]
            current_pos = np.array([x, y, z])
            step_joints = self.planner.ik_solver.solve(
                current_pos, initial_joints=step_joints
            )
            timestamp = (i / (total_steps - 1)) * total_duration
            points.append(TrajectoryPoint(joint_angles=step_joints, timestamp=timestamp))
        
        return Trajectory(points=points, duration=total_duration)
