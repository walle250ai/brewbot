# BrewBot — Robotic Arm Barista Simulation

[![Python Version](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![PyBullet](https://img.shields.io/badge/PyBullet-physics-orange.svg)](https://pybullet.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-green.svg)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A full-stack robotic arm barista simulation built on the Universal Robots UR5e (with Franka Panda fallback). The system autonomously detects a cup via a simulated RGB-D camera, plans collision-free trajectories, and executes a configurable drink recipe — all inside a PyBullet physics environment with a REST API and real-time Streamlit dashboard.

---

## System Architecture

```
Recipe YAML
    │
    ▼
BrewStateMachine (FSM)
    │
    ├── VisionPipeline ──► SimCamera (RGB-D) ──► YOLOv8 CupDetector
    │                                              (sliding-window stability)
    ├── MotionLibrary
    │       ├── TrajectoryPlanner (Cartesian + joint space, trapezoidal profile)
    │       └── IKSolver (ikpy, UR5e DH parameters)
    │
    └── RobotController ──► PyBullet UR5e / Panda
                                │
                        Physics Simulation
```

---

## Capabilities

| Feature | Implementation |
|---|---|
| Physics simulation | PyBullet with UR5e URDF |
| Inverse kinematics | ikpy (DH-parameter chain) |
| Trajectory smoothing | Trapezoidal velocity profile |
| Cup detection | YOLOv8n + sliding-window stability filter |
| 3D cup localisation | RGB-D unprojection (NDC → world) |
| Drink recipes | YAML-configurable (milk tea · espresso · latte) |
| Task management | Thread-safe FSM with cancel support |
| REST API | FastAPI with Prometheus metrics |
| Dashboard | Streamlit real-time monitor |
| Deployment | Docker Compose |

---

## Quick Start

```bash
git clone https://github.com/walle250ai/brewbot.git
cd brewbot
cp .env.example .env
pip install poetry && poetry install

# Verify environment (opens PyBullet GUI)
python scripts/test_env.py

# Run full brew sequence
python scripts/test_full_brew.py

# Start API + dashboard
docker-compose up
```

| Service | URL |
|---|---|
| REST API + Swagger | http://localhost:8000/docs |
| Streamlit Dashboard | http://localhost:8501 |

---

## Drinks Menu

Defined in `configs/recipes.yaml`:

| Drink | Dispensers Used | Steps |
|---|---|---|
| Classic Milk Tea | milk tea base + milk | dispense × 3 → stir × 3 |
| Espresso Shot | espresso | dispense × 1 |
| Cafe Latte | espresso + milk | dispense × 3 → stir × 2 |

---

## API Usage

```bash
# List available recipes
curl http://localhost:8000/recipes

# Start brewing a latte
curl -X POST http://localhost:8000/brew \
  -H "Content-Type: application/json" \
  -d '{"recipe": "latte"}'

# Poll task status
curl http://localhost:8000/brew/{task_id}

# Emergency stop
curl -X POST http://localhost:8000/cancel
```

---

## Design Decisions

**Why PyBullet over ROS2/Gazebo?**
PyBullet runs headless on any OS without a ROS installation. The physics engine is accurate enough for trajectory validation, and URDF loading is native — making it the fastest path from code to visible robot motion.

**Why trapezoidal velocity profile?**
Linear interpolation creates instantaneous velocity jumps at waypoints, which causes joint torque spikes. A trapezoidal profile ramps velocity up and down smoothly, matching the behaviour of industrial robot controllers (UR's PolyScope uses the same approach).

**Why sliding-window cup detection?**
Single-frame YOLO inference is noisy in simulation due to aliasing and lighting variation. Requiring majority agreement across 5 consecutive frames reduces false positives without adding latency.

---

## Project Structure

```
brewbot/
├── src/
│   ├── simulation/     # PyBullet env, workspace, config
│   ├── planning/       # IK solver, trajectory planner, motion primitives
│   ├── vision/         # Simulated camera, YOLOv8 detector, pipeline
│   ├── control/        # Robot controller, FSM, recipe loader
│   └── api/            # FastAPI app, Prometheus metrics
├── dashboard/          # Streamlit UI
├── configs/
│   ├── recipes.yaml    # Drink definitions
│   └── camera_config.yaml
├── scripts/
│   ├── test_env.py     # Phase 1 smoke test
│   ├── test_motion.py  # Phase 2 motion test
│   ├── test_vision.py  # Phase 3 vision test
│   └── test_full_brew.py  # End-to-end integration test
├── docker-compose.yml
├── Dockerfile.api
├── Dockerfile.dashboard
└── pyproject.toml
```

---

## License

MIT
