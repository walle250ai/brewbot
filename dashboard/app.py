
import streamlit as st
import requests
import time
import os
from datetime import datetime

BASE_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="BrewBot — Robotic Arm Barista", layout="wide")
st.title("BrewBot — Robotic Arm Barista")

# Initialize session state
if "task_history" not in st.session_state:
    st.session_state.task_history = []


def get_recipes():
    try:
        response = requests.get(f"{BASE_URL}/recipes")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException:
        return []


def get_status():
    try:
        response = requests.get(f"{BASE_URL}/status")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException:
        return None


def get_vision():
    try:
        response = requests.get(f"{BASE_URL}/workspace/vision")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException:
        return None


def start_brew(recipe_name):
    try:
        response = requests.post(f"{BASE_URL}/brew", json={"recipe": recipe_name})
        response.raise_for_status()
        task = response.json()
        st.session_state.task_history.insert(0, task)
        if len(st.session_state.task_history) > 10:
            st.session_state.task_history = st.session_state.task_history[:10]
        return task
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to start brew: {e}")
        return None


def cancel_task():
    try:
        response = requests.post(f"{BASE_URL}/cancel")
        response.raise_for_status()
        st.success("Cancelled")
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to cancel: {e}")


# Sidebar
st.sidebar.header("Controls")

recipes = get_recipes()
if recipes:
    recipe_names = [r["name"] for r in recipes]
    recipe_display_names = {r["name"]: r["display_name"] for r in recipes}
    selected_recipe = st.sidebar.selectbox("Recipe", recipe_names, format_func=lambda x: recipe_display_names[x])
else:
    st.sidebar.warning("No recipes found or API offline")
    selected_recipe = None

col1, col2 = st.sidebar.columns(2)
with col1:
    if st.button("Start Brew") and selected_recipe:
        start_brew(selected_recipe)
with col2:
    if st.button("Cancel"):
        cancel_task()

refresh_interval = st.sidebar.slider("Auto-refresh interval (seconds)", min_value=1, max_value=10, value=2)

# Main area
placeholder = st.empty()

while True:
    with placeholder.container():
        status = get_status()
        vision = get_vision()

        if status is None or vision is None:
            st.warning("API offline")
        else:
            # Left and right columns
            left_col, right_col = st.columns(2)

            with left_col:
                # Robot Status card
                st.subheader("Robot Status")
                state = status["state"]
                color = "gray"
                if state == "COMPLETE":
                    color = "green"
                elif state == "ERROR":
                    color = "red"
                elif state != "IDLE":
                    color = "blue"
                st.markdown(
                    f'<div style="padding: 10px; border-radius: 5px; border: 2px solid {color}; color: {color}; font-weight: bold; font-size: 18px;">{state}</div>',
                    unsafe_allow_html=True
                )

                # Current Task card
                st.subheader("Current Task")
                current_task = status.get("current_task")
                if current_task:
                    st.write(f"Task ID: {current_task['task_id']}")
                    st.write(f"Recipe: {current_task['recipe_name']}")
                    progress = current_task["current_step"] / current_task["total_steps"]
                    st.progress(progress, text=f"Step {current_task['current_step']}/{current_task['total_steps']}")
                    duration = time.time() - current_task["started_at"]
                    st.write(f"Duration: {duration:.1f}s")
                else:
                    st.info("No active task")

            with right_col:
                # Vision Feed
                st.subheader("Vision Feed")
                st.metric("Cup Detected", "Yes" if vision["cup_detected"] else "No")

                # Cup Position
                st.subheader("Cup Position")
                if vision["cup_detected"] and vision["cup_world_pos"]:
                    x, y, z = vision["cup_world_pos"]
                    st.write(f"X: {x:.4f}")
                    st.write(f"Y: {y:.4f}")
                    st.write(f"Z: {z:.4f}")
                else:
                    st.info("No cup detected")

            # Bottom: Task History
            st.subheader("Task History")
            if st.session_state.task_history:
                history_data = []
                for task in st.session_state.task_history:
                    # Try to get latest status for task
                    try:
                        task_update = requests.get(f"{BASE_URL}/brew/{task['task_id']}").json()
                    except:
                        task_update = task
                    history_data.append({
                        "Task ID": task_update["task_id"],
                        "Recipe": task_update["recipe_name"],
                        "Status": task_update["status"],
                        "Started At": datetime.fromtimestamp(task_update["started_at"]).strftime("%H:%M:%S"),
                        "Duration (s)": (task_update.get("completed_at", time.time()) - task_update["started_at"]) if task_update.get("completed_at") else None
                    })
                st.table(history_data)
            else:
                st.info("No task history")

    time.sleep(refresh_interval)
