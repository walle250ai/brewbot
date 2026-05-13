
import yaml
from pathlib import Path
from pydantic import BaseModel
from typing import Optional, Dict, List


class RecipeStep(BaseModel):
    action: str
    dispenser: Optional[int] = None
    duration: Optional[float] = None
    press_count: Optional[int] = None
    n_circles: Optional[int] = None


class Recipe(BaseModel):
    name: str
    steps: List[RecipeStep]


class RecipeLoader:
    def __init__(self, yaml_path: str | Path):
        self.yaml_path = Path(yaml_path)
        self.recipes: Dict[str, Recipe] = {}

    def load_all(self) -> Dict[str, Recipe]:
        with open(self.yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        self.recipes = {}
        for key, value in data.items():
            self.recipes[key] = Recipe(**value)
        
        return self.recipes

    def get(self, name: str) -> Recipe:
        if not self.recipes:
            self.load_all()
        
        return self.recipes[name]
