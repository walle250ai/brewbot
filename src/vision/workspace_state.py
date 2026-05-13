from pydantic import BaseModel
from typing import List, Optional


class WorkspaceState(BaseModel):
    cup_detected: bool
    cup_world_pos: Optional[List[float]] = None
    dispensers_ready: List[bool] = [True, True, True]
    timestamp: float
