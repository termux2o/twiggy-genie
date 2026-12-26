from .db import Dish, User


def violates_diet(user: User, dish: Dish) -> bool:
    if user.diet == "veg" and not dish.veg:
        return True
    if user.diet == "jain" and not dish.jain:
        return True
    if user.diet == "eggetarian" and not dish.veg:
        # demo: eggetarian allows veg + egg; simplified
        return not dish.veg
    return False


def violates_allergens(user: User, dish: Dish) -> bool:
    user_all = {a.lower() for a in (user.allergens or [])}
    dish_all = {a.lower() for a in (dish.allergens or [])}
    return bool(user_all & dish_all)


def check_dish(user: User, dish: Dish) -> str | None:
    if violates_allergens(user, dish):
        return f"'{dish.name}' contains your allergen"
    if violates_diet(user, dish):
        return f"'{dish.name}' breaks your {user.diet} diet"
    return None