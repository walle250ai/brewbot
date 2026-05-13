
import numpy as np
from pydantic import BaseModel
from typing import List
from .ik_solver import IKSolver


class TrajectoryPoint(BaseModel):
    joint_angles: List[float]
    timestamp: float


class Trajectory(BaseModel):
    points: List[TrajectoryPoint]
    duration: float


class TrajectoryPlanner:
    def __init__(self, ik_solver: IKSolver):
        self.ik_solver = ik_solver

    def apply_trapezoidal_profile(self, trajectory: Trajectory,
                                  accel_ratio: float = 0.2) -> Trajectory:
        n = len(trajectory.points)
        if n < 3:
            return trajectory
        
        total = trajectory.duration
        t_accel = total * accel_ratio
        t_decel = total * accel_ratio
        t_cruise = total - t_accel - t_decel
        
        new_points = []
        for i, point in enumerate(trajectory.points):
            s = i / (n - 1)
            if s < accel_ratio:
                t = (s / accel_ratio) ** 2 * t_accel / 2
            elif s < 1 - accel_ratio:
                t = t_accel / 2 + (s - accel_ratio) / (1 - 2 * accel_ratio) * t_cruise + t_accel / 2
            else:
                s_decel = (s - (1 - accel_ratio)) / accel_ratio
                t = total - t_decel / 2 * (1 - s_decel) ** 2
            new_points.append(TrajectoryPoint(
                joint_angles=point.joint_angles,
                timestamp=min(t, total)
            ))
        
        return Trajectory(points=new_points, duration=total)

    def plan_linear(self, start_joints: List[float], target_pos: np.ndarray,
                    n_steps: int = 50, duration: float = 2.0) -> Trajectory:
        # Get start position from forward kinematics
        start_pos, _ = self.ik_solver.forward(start_joints)
        
        points = []
        for i in range(n_steps):
            alpha = i / (n_steps - 1)
            # Interpolate in Cartesian space
            current_pos = start_pos * (1 - alpha) + target_pos * alpha
            # Solve IK
            if i == 0:
                current_joints = start_joints
            else:
                current_joints = self.ik_solver.solve(
                    current_pos, initial_joints=points[-1].joint_angles
                )
            # Create trajectory point
            timestamp = alpha * duration
            points.append(TrajectoryPoint(joint_angles=current_joints, timestamp=timestamp))
        
        trajectory = Trajectory(points=points, duration=duration)
        return self.apply_trapezoidal_profile(trajectory)

    def plan_joint(self, start_joints: List[float], end_joints: List[float],
                   n_steps: int = 30, duration: float = 1.5) -> Trajectory:
        points = []
        for i in range(n_steps):
            alpha = i / (n_steps - 1)
            # Interpolate in joint space
            current_joints = [
                start * (1 - alpha) + end * alpha
                for start, end in zip(start_joints, end_joints)
            ]
            timestamp = alpha * duration
            points.append(TrajectoryPoint(joint_angles=current_joints, timestamp=timestamp))
        
        trajectory = Trajectory(points=points, duration=duration)
        return self.apply_trapezoidal_profile(trajectory)

    def blend(self, t1: Trajectory, t2: Trajectory) -> Trajectory:
        blended_points = []
        # Add all points from t1
        blended_points.extend(t1.points)
        # Add all points from t2 with adjusted timestamps
        t1_duration = t1.duration
        for point in t2.points:
            blended_points.append(TrajectoryPoint(
                joint_angles=point.joint_angles,
                timestamp=t1_duration + point.timestamp
            ))
        total_duration = t1.duration + t2.duration
        return Trajectory(points=blended_points, duration=total_duration)
