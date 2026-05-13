
import uuid
import time
import threading
from enum import Enum
from pydantic import BaseModel
from typing import Optional, Dict

from .robot_controller import RobotController
from .recipe import RecipeLoader, Recipe
from ..planning.motion_primitives import MotionLibrary
from ..vision.pipeline import VisionPipeline


class State(Enum):
    IDLE = "IDLE"
    DETECTING_CUP = "DETECTING_CUP"
    MOVING_TO_DISPENSER = "MOVING_TO_DISPENSER"
    DISPENSING = "DISPENSING"
    MOVING_TO_CUP = "MOVING_TO_CUP"
    STIRRING = "STIRRING"
    RETURNING_HOME = "RETURNING_HOME"
    COMPLETE = "COMPLETE"
    ERROR = "ERROR"


class BrewTask(BaseModel):
    task_id: str
    recipe_name: str
    status: str
    current_step: int
    total_steps: int
    started_at: float
    completed_at: Optional[float] = None
    error_msg: Optional[str] = None


class BrewStateMachine:
    def __init__(
        self,
        controller: RobotController,
        motion_lib: MotionLibrary,
        vision: VisionPipeline,
        recipe_loader: RecipeLoader,
    ):
        self.controller = controller
        self.motion_lib = motion_lib
        self.vision = vision
        self.recipe_loader = recipe_loader
        self._state: State = State.IDLE
        self._current_task: Optional[BrewTask] = None
        self._task_lock = threading.Lock()
        self._tasks: Dict[str, BrewTask] = {}
        self._exec_thread: Optional[threading.Thread] = None
        self._should_cancel = False

    def start_brew(self, recipe_name: str) -> BrewTask:
        with self._task_lock:
            if self._state != State.IDLE:
                raise RuntimeError("Robot busy")

            recipe = self.recipe_loader.get(recipe_name)
            task_id = str(uuid.uuid4())
            task = BrewTask(
                task_id=task_id,
                recipe_name=recipe_name,
                status=State.IDLE.value,
                current_step=0,
                total_steps=len(recipe.steps),
                started_at=time.time(),
            )
            self._tasks[task_id] = task
            self._current_task = task
            self._state = State.DETECTING_CUP
            self._should_cancel = False

            self._exec_thread = threading.Thread(target=self._execute, args=(task, recipe), daemon=True)
            self._exec_thread.start()

            return task

    def _execute(self, task: BrewTask, recipe: Recipe):
        try:
            self._update_task(task, status=State.DETECTING_CUP.value)
            cup_detected = False
            retries = 0
            max_retries = 3
            while not cup_detected and retries < max_retries and not self._should_cancel:
                state = self.vision.run_once()
                if state.cup_detected:
                    cup_detected = True
                else:
                    retries += 1
                    time.sleep(0.5)

            if not cup_detected:
                raise RuntimeError("Failed to detect cup after 3 retries")

            if self._should_cancel:
                return

            for step_idx, step in enumerate(recipe.steps):
                self._update_task(task, current_step=step_idx + 1)

                if self._should_cancel:
                    return

                if step.action == "move_to_dispenser":
                    self._update_task(task, status=State.MOVING_TO_DISPENSER.value)
                    assert step.dispenser is not None
                    assert step.duration is not None
                    current_joints = self.controller.get_current_joints()
                    traj = self.motion_lib.move_to_dispenser(current_joints, step.dispenser)
                    self.controller.execute_trajectory(traj, realtime=True)
                elif step.action == "dispense":
                    self._update_task(task, status=State.DISPENSING.value)
                    assert step.dispenser is not None
                    assert step.press_count is not None
                    for _ in range(step.press_count):
                        if self._should_cancel:
                            return
                        current_joints = self.controller.get_current_joints()
                        traj = self.motion_lib.activate_dispenser(current_joints, step.dispenser)
                        self.controller.execute_trajectory(traj, realtime=True)
                elif step.action == "stir":
                    self._update_task(task, status=State.STIRRING.value)
                    assert step.n_circles is not None
                    current_joints = self.controller.get_current_joints()
                    traj = self.motion_lib.move_to_cup(current_joints)
                    self.controller.execute_trajectory(traj, realtime=True)
                    current_joints = self.controller.get_current_joints()
                    traj = self.motion_lib.stir(current_joints, step.n_circles)
                    self.controller.execute_trajectory(traj, realtime=True)
                elif step.action == "move_to_home":
                    self._update_task(task, status=State.RETURNING_HOME.value)
                    assert step.duration is not None
                    current_joints = self.controller.get_current_joints()
                    traj = self.motion_lib.move_to_home(current_joints)
                    self.controller.execute_trajectory(traj, realtime=True)

            self._update_task(task, status=State.COMPLETE.value, completed_at=time.time())

        except Exception as e:
            self._update_task(task, status=State.ERROR.value, error_msg=str(e))

        finally:
            with self._task_lock:
                if not self._should_cancel and self._current_task == task:
                    self._state = State.IDLE if task.status == State.COMPLETE.value else State.ERROR
                    self._current_task = None

    def _update_task(
        self,
        task: BrewTask,
        status: Optional[str] = None,
        current_step: Optional[int] = None,
        completed_at: Optional[float] = None,
        error_msg: Optional[str] = None,
    ):
        with self._task_lock:
            if status is not None:
                task.status = status
            if current_step is not None:
                task.current_step = current_step
            if completed_at is not None:
                task.completed_at = completed_at
            if error_msg is not None:
                task.error_msg = error_msg
            self._tasks[task.task_id] = task

    def get_task_status(self, task_id: str) -> BrewTask:
        with self._task_lock:
            return self._tasks[task_id]

    def cancel(self):
        with self._task_lock:
            self._should_cancel = True
            self.controller.emergency_stop()
            self._state = State.IDLE

    def is_idle(self) -> bool:
        with self._task_lock:
            return self._state == State.IDLE

    def get_state_info(self) -> dict:
        with self._task_lock:
            return {
                "state": self._state.value,
                "current_task": self._current_task.model_dump() if self._current_task else None
            }
