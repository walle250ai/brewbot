from pydantic_settings import BaseSettings
from pydantic import BaseModel


class JointState(BaseModel):
    joint_index: int
    position: float
    velocity: float
    torque: float
    name: str


class SimConfig(BaseSettings):
    gravity: float = -9.81
    timestep: float = 0.002
    gui: bool = True
    camera_width: int = 640
    camera_height: int = 480

    class Config:
        env_prefix = "SIM_"
