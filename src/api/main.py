import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

from ..simulation.environment import BrewBotEnv
from ..simulation.config import SimConfig
from ..simulation.workspace import Workspace
from ..planning.ik_solver import IKSolver
from ..planning.trajectory import TrajectoryPlanner
from ..planning.motion_primitives import MotionLibrary
from ..control.robot_controller import RobotController
from ..control.recipe import RecipeLoader
from ..control.state_machine import BrewStateMachine, BrewTask
from ..vision.sim_camera import SimCamera
from ..vision.cup_detector import CupDetector
from ..vision.pipeline import VisionPipeline
from ..vision.workspace_state import WorkspaceState

logger = structlog.get_logger()

# Prometheus metrics
tasks_total = Counter("brewbot_tasks_total", "Total brew tasks", ["recipe", "status"])
task_duration = Histogram("brewbot_task_duration_seconds", "Task duration", ["recipe"])

# Global state
state_machine: BrewStateMachine | None = None
vision: VisionPipeline | None = None
recipe_loader: RecipeLoader | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global state_machine, vision, recipe_loader

    logger.info("Initializing BrewStateMachine")

    # Initialize components
    config = SimConfig()
    env = BrewBotEnv(config)
    env.setup()

    import pybullet_data, os
    urdf_path = os.path.join(pybullet_data.getDataPath(), "franka_panda/panda.urdf")
    robot_id = env.load_robot(urdf_path)
    env.reset()

    workspace = Workspace(env.client_id, env)
    workspace.build()
    workspace.spawn_cup()

    ik_solver = IKSolver()
    planner = TrajectoryPlanner(ik_solver)
    motion_lib = MotionLibrary(planner, workspace)
    controller = RobotController(env, robot_id)

    camera = SimCamera(env)
    detector = CupDetector(camera)
    vision_pipeline = VisionPipeline(camera, detector)

    recipe_loader = RecipeLoader("configs/recipes.yaml")
    recipe_loader.load_all()
    state_machine = BrewStateMachine(controller, motion_lib, vision_pipeline, recipe_loader)

    vision = vision_pipeline

    yield

    logger.info("Shutting down")


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models for requests/responses
class BrewRequest(BaseModel):
    recipe: str


class StatusResponse(BaseModel):
    state: str
    current_task: BrewTask | None = None


class CancelResponse(BaseModel):
    ok: bool


@app.middleware("http")
async def log_requests(request, call_next):
    logger.info("Request received", method=request.method, path=request.url.path)
    response = await call_next(request)
    logger.info("Response sent", method=request.method, path=request.url.path, status_code=response.status_code)
    return response


@app.post("/brew", response_model=BrewTask)
async def start_brew(req: BrewRequest):
    assert state_machine is not None
    try:
        task = state_machine.start_brew(req.recipe)
        return task
    except RuntimeError:
        raise HTTPException(status_code=409, detail="Robot is busy")
    except KeyError:
        raise HTTPException(status_code=404, detail="Recipe not found")


@app.get("/brew/{task_id}", response_model=BrewTask)
async def get_task(task_id: str):
    assert state_machine is not None
    try:
        task = state_machine.get_task_status(task_id)
        return task
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")


@app.get("/status", response_model=StatusResponse)
async def get_status():
    assert state_machine is not None
    info = state_machine.get_state_info()
    return StatusResponse(state=info["state"], current_task=info["current_task"])


@app.post("/cancel", response_model=CancelResponse)
async def cancel_task():
    assert state_machine is not None
    state_machine.cancel()
    return CancelResponse(ok=True)


@app.get("/recipes")
async def get_recipes():
    assert recipe_loader is not None
    recipes = recipe_loader.recipes
    return [
        {"name": key, "display_name": recipes[key].name}
        for key in recipes.keys()
    ]


@app.get("/workspace/vision", response_model=WorkspaceState)
async def get_vision():
    assert vision is not None
    return vision.run_once()


@app.get("/metrics")
async def get_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
