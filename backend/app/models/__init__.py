"""ORM models. Importing this package registers every table on `Base.metadata`."""

from app.models.admin import AIUsage, AuditLog, FeatureFlag, NotificationPreference, SafetyRule
from app.models.food import AllergenSynonym, Food, FoodAlias, FoodAllergen, FoodIngredient, FoodServing
from app.models.logs import BodyMetric, FavouriteMeal, FoodLog, WaterLog
from app.models.nutrition import NutritionTarget
from app.models.order import Order, ProviderConnection
from app.models.profile import Consent, HealthProfile, MealSchedule, Profile, UserAllergy
from app.models.recipe import (
    GroceryItem,
    GroceryList,
    MealPlan,
    MealPlanItem,
    PantryItem,
    Recipe,
    RecipeIngredient,
)
from app.models.user import RefreshToken, User

__all__ = [
    "AIUsage",
    "AllergenSynonym",
    "AuditLog",
    "BodyMetric",
    "Consent",
    "FavouriteMeal",
    "FeatureFlag",
    "Food",
    "FoodAlias",
    "FoodAllergen",
    "FoodIngredient",
    "FoodLog",
    "FoodServing",
    "GroceryItem",
    "GroceryList",
    "HealthProfile",
    "MealPlan",
    "MealPlanItem",
    "MealSchedule",
    "NotificationPreference",
    "NutritionTarget",
    "Order",
    "PantryItem",
    "Profile",
    "ProviderConnection",
    "Recipe",
    "RecipeIngredient",
    "RefreshToken",
    "SafetyRule",
    "User",
    "UserAllergy",
    "WaterLog",
]
