"""Strictly synthetic pantry items, recipes, and grocery price catalog.

All names, quantities, prices, and recipes are fictional toy data created for
demonstration and automated testing.
"""

from __future__ import annotations

from datetime import date, timedelta

from pantrypilot.models import (
    CatalogPrice,
    NutritionPerServing,
    PantryItem,
    Recipe,
    RecipeIngredient,
)


def build_default_pantry(today: date | None = None) -> list[PantryItem]:
    """Return a realistic synthetic pantry anchored to `today` for expiry tests."""
    base = today or date.today()
    return [
        PantryItem(
            name="baby spinach",
            category="produce",
            quantity=250,
            unit="g",
            expires_on=base + timedelta(days=2),
        ),
        PantryItem(
            name="cherry tomatoes",
            category="produce",
            quantity=300,
            unit="g",
            expires_on=base + timedelta(days=3),
        ),
        PantryItem(
            name="greek yogurt",
            category="dairy",
            quantity=400,
            unit="g",
            expires_on=base + timedelta(days=2),
            allergens=["dairy"],
        ),
        PantryItem(
            name="eggs",
            category="protein",
            quantity=8,
            unit="count",
            expires_on=base + timedelta(days=6),
            allergens=["egg"],
        ),
        PantryItem(
            name="firm tofu",
            category="protein",
            quantity=400,
            unit="g",
            expires_on=base + timedelta(days=4),
            allergens=["soy"],
        ),
        PantryItem(
            name="chicken breast",
            category="protein",
            quantity=500,
            unit="g",
            expires_on=base + timedelta(days=2),
        ),
        PantryItem(
            name="rolled oats",
            category="grains",
            quantity=600,
            unit="g",
            expires_on=base + timedelta(days=120),
        ),
        PantryItem(
            name="brown rice",
            category="grains",
            quantity=750,
            unit="g",
            expires_on=base + timedelta(days=180),
        ),
        PantryItem(
            name="chickpeas",
            category="canned",
            quantity=480,
            unit="g",
            expires_on=base + timedelta(days=240),
        ),
        PantryItem(
            name="black beans",
            category="canned",
            quantity=420,
            unit="g",
            expires_on=base + timedelta(days=210),
        ),
        PantryItem(
            name="olive oil",
            category="other",
            quantity=250,
            unit="ml",
            expires_on=base + timedelta(days=150),
        ),
        PantryItem(
            name="garlic",
            category="produce",
            quantity=6,
            unit="cloves",
            expires_on=base + timedelta(days=14),
        ),
        PantryItem(
            name="bell pepper",
            category="produce",
            quantity=2,
            unit="count",
            expires_on=base + timedelta(days=4),
        ),
        PantryItem(
            name="lemon",
            category="produce",
            quantity=2,
            unit="count",
            expires_on=base + timedelta(days=7),
        ),
        PantryItem(
            name="whole wheat pasta",
            category="grains",
            quantity=500,
            unit="g",
            expires_on=base + timedelta(days=160),
            allergens=["gluten"],
        ),
    ]


SYNTHETIC_RECIPES: list[Recipe] = [
    Recipe(
        id="rec_spinach_tomato_egg_skillet",
        title="Spinach & Cherry Tomato Egg Skillet",
        meal_type="breakfast",
        servings=2,
        prep_minutes=15,
        diet_tags=["vegetarian", "gluten-free", "high-protein"],
        allergens=["egg"],
        ingredients=[
            RecipeIngredient(name="eggs", quantity=4, unit="count", allergens=["egg"]),
            RecipeIngredient(name="baby spinach", quantity=100, unit="g"),
            RecipeIngredient(name="cherry tomatoes", quantity=150, unit="g"),
            RecipeIngredient(name="olive oil", quantity=15, unit="ml"),
            RecipeIngredient(name="garlic", quantity=2, unit="cloves"),
        ],
        nutrition=NutritionPerServing(calories=340, protein_g=20, carbs_g=10, fat_g=24, fiber_g=3),
        summary="Quick one-pan skillet that rescues wilting spinach and tomatoes.",
        steps=[
            "Warm olive oil over medium heat and saute minced garlic for 30 seconds.",
            "Blister halved cherry tomatoes for 3 minutes, then wilt spinach.",
            "Crack eggs into wells, cover, and cook 4-5 minutes until set.",
        ],
    ),
    Recipe(
        id="rec_yogurt_berry_oat_bowl",
        title="Greek Yogurt Berry Oat Bowl",
        meal_type="breakfast",
        servings=2,
        prep_minutes=10,
        diet_tags=["vegetarian", "gluten-free", "high-protein"],
        allergens=["dairy"],
        ingredients=[
            RecipeIngredient(name="greek yogurt", quantity=300, unit="g", allergens=["dairy"]),
            RecipeIngredient(name="rolled oats", quantity=100, unit="g"),
            RecipeIngredient(name="blueberries", quantity=150, unit="g"),
            RecipeIngredient(name="honey", quantity=20, unit="ml"),
        ],
        nutrition=NutritionPerServing(calories=410, protein_g=22, carbs_g=60, fat_g=8, fiber_g=7),
        summary="Chilled high-protein breakfast bowl using soon-to-expire yogurt.",
        steps=[
            "Divide Greek yogurt across two bowls.",
            "Top with rolled oats, rinsed blueberries, and a drizzle of honey.",
        ],
    ),
    Recipe(
        id="rec_cinnamon_apple_oats",
        title="Warm Cinnamon Apple Oats",
        meal_type="breakfast",
        servings=2,
        prep_minutes=12,
        diet_tags=["vegan", "vegetarian", "dairy-free", "gluten-free", "nut-free"],
        allergens=[],
        ingredients=[
            RecipeIngredient(name="rolled oats", quantity=120, unit="g"),
            RecipeIngredient(name="apple", quantity=2, unit="count"),
            RecipeIngredient(name="chia seeds", quantity=20, unit="g"),
        ],
        nutrition=NutritionPerServing(calories=360, protein_g=11, carbs_g=62, fat_g=8, fiber_g=11),
        summary="Allergen-friendly fiber-rich oatmeal with diced apples and chia.",
        steps=[
            "Simmer rolled oats with water and diced apples for 8 minutes.",
            "Stir in chia seeds and rest 2 minutes before serving.",
        ],
    ),
    Recipe(
        id="rec_peanut_banana_oats",
        title="Peanut Butter Banana Power Oats",
        meal_type="breakfast",
        servings=2,
        prep_minutes=10,
        diet_tags=["vegan", "vegetarian", "dairy-free", "gluten-free"],
        allergens=["peanut"],
        ingredients=[
            RecipeIngredient(name="rolled oats", quantity=120, unit="g"),
            RecipeIngredient(name="peanut butter", quantity=60, unit="g", allergens=["peanut"]),
            RecipeIngredient(name="banana", quantity=2, unit="count"),
        ],
        nutrition=NutritionPerServing(calories=480, protein_g=16, carbs_g=68, fat_g=18, fiber_g=9),
        summary="Hearty oat bowl with peanut butter and sliced banana.",
        steps=[
            "Cook rolled oats until creamy.",
            "Swirl in peanut butter and top with sliced banana.",
        ],
    ),
    Recipe(
        id="rec_lemon_chicken_spinach_bowl",
        title="Lemon Garlic Chicken & Spinach Rice Bowl",
        meal_type="lunch",
        servings=2,
        prep_minutes=25,
        diet_tags=["gluten-free", "dairy-free", "high-protein", "nut-free"],
        allergens=[],
        ingredients=[
            RecipeIngredient(name="chicken breast", quantity=350, unit="g"),
            RecipeIngredient(name="brown rice", quantity=180, unit="g"),
            RecipeIngredient(name="baby spinach", quantity=120, unit="g"),
            RecipeIngredient(name="lemon", quantity=1, unit="count"),
            RecipeIngredient(name="olive oil", quantity=15, unit="ml"),
            RecipeIngredient(name="garlic", quantity=2, unit="cloves"),
        ],
        nutrition=NutritionPerServing(calories=590, protein_g=46, carbs_g=62, fat_g=16, fiber_g=6),
        summary="High-protein lunch bowl designed to finish chicken and spinach early.",
        steps=[
            "Cook brown rice according to package directions.",
            "Pan-sear diced chicken breast with olive oil, garlic, and lemon juice.",
            "Fold in spinach off the heat and spoon over warm rice.",
        ],
    ),
    Recipe(
        id="rec_mediterranean_chickpea_salad",
        title="Mediterranean Chickpea & Tomato Salad",
        meal_type="lunch",
        servings=2,
        prep_minutes=15,
        diet_tags=["vegan", "vegetarian", "gluten-free", "dairy-free", "nut-free"],
        allergens=[],
        ingredients=[
            RecipeIngredient(name="chickpeas", quantity=240, unit="g"),
            RecipeIngredient(name="cherry tomatoes", quantity=150, unit="g"),
            RecipeIngredient(name="cucumber", quantity=1, unit="count"),
            RecipeIngredient(name="baby spinach", quantity=80, unit="g"),
            RecipeIngredient(name="lemon", quantity=1, unit="count"),
            RecipeIngredient(name="olive oil", quantity=20, unit="ml"),
        ],
        nutrition=NutritionPerServing(calories=420, protein_g=14, carbs_g=46, fat_g=18, fiber_g=12),
        summary="Bright no-cook chickpea salad that stays crisp for meal prep.",
        steps=[
            "Rinse chickpeas and toss with halved tomatoes, diced cucumber, and spinach.",
            "Whisk olive oil with lemon juice and drizzle before serving.",
        ],
    ),
    Recipe(
        id="rec_black_bean_quinoa_bowl",
        title="Smoky Black Bean & Quinoa Bowl",
        meal_type="lunch",
        servings=2,
        prep_minutes=25,
        diet_tags=["vegan", "vegetarian", "gluten-free", "dairy-free", "nut-free", "high-protein"],
        allergens=[],
        ingredients=[
            RecipeIngredient(name="black beans", quantity=240, unit="g"),
            RecipeIngredient(name="quinoa", quantity=150, unit="g"),
            RecipeIngredient(name="bell pepper", quantity=1, unit="count"),
            RecipeIngredient(name="avocado", quantity=1, unit="count"),
            RecipeIngredient(name="lemon", quantity=1, unit="count"),
        ],
        nutrition=NutritionPerServing(calories=540, protein_g=21, carbs_g=74, fat_g=18, fiber_g=16),
        summary="Complete plant-protein lunch bowl with roasted bell pepper.",
        steps=[
            "Simmer quinoa for 15 minutes until fluffy.",
            "Warm black beans with diced bell pepper, serve over quinoa with avocado.",
        ],
    ),
    Recipe(
        id="rec_crispy_tofu_pepper_stirfry",
        title="Crispy Tofu & Bell Pepper Rice Stir-Fry",
        meal_type="dinner",
        servings=2,
        prep_minutes=30,
        diet_tags=["vegan", "vegetarian", "dairy-free", "gluten-free", "high-protein"],
        allergens=["soy"],
        ingredients=[
            RecipeIngredient(name="firm tofu", quantity=300, unit="g", allergens=["soy"]),
            RecipeIngredient(name="bell pepper", quantity=1, unit="count"),
            RecipeIngredient(name="broccoli", quantity=250, unit="g"),
            RecipeIngredient(name="brown rice", quantity=180, unit="g"),
            RecipeIngredient(name="olive oil", quantity=15, unit="ml"),
            RecipeIngredient(name="garlic", quantity=2, unit="cloves"),
        ],
        nutrition=NutritionPerServing(calories=560, protein_g=26, carbs_g=68, fat_g=20, fiber_g=9),
        summary="Crisp pan-seared tofu tossed with broccoli and bell pepper over rice.",
        steps=[
            "Press and cube tofu, then sear in olive oil until golden.",
            "Stir-fry garlic, sliced bell pepper, and broccoli florets until tender-crisp.",
            "Serve immediately over steamed brown rice.",
        ],
    ),
    Recipe(
        id="rec_garlic_tomato_chickpea_pasta",
        title="Garlic Tomato & Chickpea Whole Wheat Pasta",
        meal_type="dinner",
        servings=2,
        prep_minutes=20,
        diet_tags=["vegan", "vegetarian", "dairy-free", "nut-free"],
        allergens=["gluten"],
        ingredients=[
            RecipeIngredient(
                name="whole wheat pasta", quantity=200, unit="g", allergens=["gluten"]
            ),
            RecipeIngredient(name="chickpeas", quantity=240, unit="g"),
            RecipeIngredient(name="cherry tomatoes", quantity=200, unit="g"),
            RecipeIngredient(name="baby spinach", quantity=80, unit="g"),
            RecipeIngredient(name="olive oil", quantity=20, unit="ml"),
            RecipeIngredient(name="garlic", quantity=3, unit="cloves"),
        ],
        nutrition=NutritionPerServing(calories=610, protein_g=23, carbs_g=88, fat_g=18, fiber_g=15),
        summary="Pantry-first weeknight pasta bursting with blistered cherry tomatoes.",
        steps=[
            "Boil whole wheat pasta until al dente, reserving a splash of water.",
            "Simmer olive oil, garlic, tomatoes, and chickpeas until jammy.",
            "Toss pasta and spinach through the sauce until glossy.",
        ],
    ),
    Recipe(
        id="rec_herb_salmon_sweet_potato",
        title="Lemon Herb Salmon & Roasted Sweet Potato",
        meal_type="dinner",
        servings=2,
        prep_minutes=35,
        diet_tags=["pescatarian", "gluten-free", "dairy-free", "high-protein", "nut-free"],
        allergens=["fish"],
        ingredients=[
            RecipeIngredient(name="salmon fillet", quantity=350, unit="g", allergens=["fish"]),
            RecipeIngredient(name="sweet potato", quantity=400, unit="g"),
            RecipeIngredient(name="broccoli", quantity=250, unit="g"),
            RecipeIngredient(name="olive oil", quantity=20, unit="ml"),
            RecipeIngredient(name="lemon", quantity=1, unit="count"),
        ],
        nutrition=NutritionPerServing(calories=640, protein_g=40, carbs_g=46, fat_g=32, fiber_g=8),
        summary="Sheet-pan dinner rich in omega-3s with minimal cleanup.",
        steps=[
            "Roast cubed sweet potato at 200C for 15 minutes.",
            "Add salmon fillets and broccoli tossed in olive oil and lemon.",
            "Roast 14-16 minutes more until salmon flakes cleanly.",
        ],
    ),
    Recipe(
        id="rec_red_lentil_spinach_curry",
        title="Warming Red Lentil & Spinach Curry",
        meal_type="dinner",
        servings=2,
        prep_minutes=30,
        diet_tags=["vegan", "vegetarian", "gluten-free", "dairy-free", "nut-free", "high-protein"],
        allergens=[],
        ingredients=[
            RecipeIngredient(name="red lentils", quantity=200, unit="g"),
            RecipeIngredient(name="coconut milk", quantity=400, unit="ml"),
            RecipeIngredient(name="baby spinach", quantity=100, unit="g"),
            RecipeIngredient(name="brown rice", quantity=160, unit="g"),
            RecipeIngredient(name="garlic", quantity=2, unit="cloves"),
        ],
        nutrition=NutritionPerServing(calories=680, protein_g=25, carbs_g=82, fat_g=28, fiber_g=14),
        summary="Budget-friendly creamy lentil curry that folds in leftover spinach.",
        steps=[
            "Saute garlic briefly, add rinsed red lentils, coconut milk, and water.",
            "Simmer 18 minutes until lentils soften, then wilt spinach in.",
            "Serve over warm brown rice.",
        ],
    ),
    Recipe(
        id="rec_truffle_steak_premium",
        title="Seared Ribeye & Asparagus Tasting Plate",
        meal_type="dinner",
        servings=2,
        prep_minutes=25,
        diet_tags=["gluten-free", "dairy-free", "high-protein", "nut-free"],
        allergens=[],
        ingredients=[
            RecipeIngredient(name="ribeye steak", quantity=600, unit="g"),
            RecipeIngredient(name="asparagus", quantity=300, unit="g"),
            RecipeIngredient(name="truffle oil", quantity=30, unit="ml"),
        ],
        nutrition=NutritionPerServing(calories=820, protein_g=62, carbs_g=6, fat_g=60, fiber_g=3),
        summary="High-cost celebratory dinner useful for verifying budget guardrails.",
        steps=[
            "Sear seasoned ribeye steak to desired doneness and rest.",
            "Roast asparagus until tender and finish with a drop of truffle oil.",
        ],
    ),
    Recipe(
        id="rec_almond_yogurt_parfait",
        title="Toasted Almond & Yogurt Crunch Snack",
        meal_type="snack",
        servings=2,
        prep_minutes=5,
        diet_tags=["vegetarian", "gluten-free"],
        allergens=["dairy", "tree nut"],
        ingredients=[
            RecipeIngredient(name="greek yogurt", quantity=150, unit="g", allergens=["dairy"]),
            RecipeIngredient(name="almonds", quantity=50, unit="g", allergens=["tree nut"]),
            RecipeIngredient(name="honey", quantity=15, unit="ml"),
        ],
        nutrition=NutritionPerServing(calories=260, protein_g=13, carbs_g=18, fat_g=15, fiber_g=3),
        summary="Quick afternoon snack using remaining Greek yogurt.",
        steps=["Spoon yogurt into cups and top with chopped almonds and honey."],
    ),
    Recipe(
        id="rec_hummus_pepper_sticks",
        title="Bell Pepper & Cucumber Dipper Pack",
        meal_type="snack",
        servings=2,
        prep_minutes=8,
        diet_tags=["vegan", "vegetarian", "gluten-free", "dairy-free", "nut-free"],
        allergens=[],
        ingredients=[
            RecipeIngredient(name="bell pepper", quantity=1, unit="count"),
            RecipeIngredient(name="cucumber", quantity=1, unit="count"),
            RecipeIngredient(name="chickpeas", quantity=150, unit="g"),
            RecipeIngredient(name="lemon", quantity=1, unit="count"),
        ],
        nutrition=NutritionPerServing(calories=210, protein_g=9, carbs_g=32, fat_g=5, fiber_g=8),
        summary="Crisp afternoon snack using pantry chickpeas and fresh produce.",
        steps=[
            "Blend chickpeas with lemon juice and a splash of water for quick dip.",
            "Serve alongside sliced bell pepper and cucumber spears.",
        ],
    ),
]


RECIPES_BY_ID: dict[str, Recipe] = {recipe.id: recipe for recipe in SYNTHETIC_RECIPES}


SYNTHETIC_PRICE_CATALOG: dict[str, CatalogPrice] = {
    item.name: item
    for item in [
        CatalogPrice(
            name="baby spinach", unit="g", pack_size=250, price_usd=3.20, category="produce"
        ),
        CatalogPrice(
            name="cherry tomatoes", unit="g", pack_size=300, price_usd=3.50, category="produce"
        ),
        CatalogPrice(
            name="greek yogurt", unit="g", pack_size=500, price_usd=4.50, category="dairy"
        ),
        CatalogPrice(name="eggs", unit="count", pack_size=12, price_usd=4.20, category="protein"),
        CatalogPrice(name="firm tofu", unit="g", pack_size=400, price_usd=2.80, category="protein"),
        CatalogPrice(
            name="chicken breast", unit="g", pack_size=500, price_usd=6.50, category="protein"
        ),
        CatalogPrice(
            name="rolled oats", unit="g", pack_size=500, price_usd=2.90, category="grains"
        ),
        CatalogPrice(
            name="brown rice", unit="g", pack_size=1000, price_usd=3.60, category="grains"
        ),
        CatalogPrice(name="chickpeas", unit="g", pack_size=400, price_usd=1.40, category="canned"),
        CatalogPrice(
            name="black beans", unit="g", pack_size=400, price_usd=1.40, category="canned"
        ),
        CatalogPrice(name="olive oil", unit="ml", pack_size=500, price_usd=8.00, category="other"),
        CatalogPrice(
            name="garlic", unit="cloves", pack_size=10, price_usd=1.00, category="produce"
        ),
        CatalogPrice(
            name="bell pepper", unit="count", pack_size=2, price_usd=2.60, category="produce"
        ),
        CatalogPrice(name="lemon", unit="count", pack_size=3, price_usd=2.10, category="produce"),
        CatalogPrice(
            name="whole wheat pasta", unit="g", pack_size=500, price_usd=2.20, category="grains"
        ),
        CatalogPrice(
            name="blueberries", unit="g", pack_size=200, price_usd=3.80, category="produce"
        ),
        CatalogPrice(name="honey", unit="ml", pack_size=250, price_usd=5.50, category="other"),
        CatalogPrice(name="apple", unit="count", pack_size=4, price_usd=3.60, category="produce"),
        CatalogPrice(name="chia seeds", unit="g", pack_size=200, price_usd=4.90, category="grains"),
        CatalogPrice(
            name="peanut butter", unit="g", pack_size=450, price_usd=4.20, category="other"
        ),
        CatalogPrice(name="banana", unit="count", pack_size=5, price_usd=1.80, category="produce"),
        CatalogPrice(
            name="cucumber", unit="count", pack_size=1, price_usd=1.30, category="produce"
        ),
        CatalogPrice(name="quinoa", unit="g", pack_size=500, price_usd=4.80, category="grains"),
        CatalogPrice(name="avocado", unit="count", pack_size=2, price_usd=3.40, category="produce"),
        CatalogPrice(name="broccoli", unit="g", pack_size=400, price_usd=2.70, category="produce"),
        CatalogPrice(
            name="salmon fillet", unit="g", pack_size=400, price_usd=11.50, category="protein"
        ),
        CatalogPrice(
            name="sweet potato", unit="g", pack_size=500, price_usd=2.90, category="produce"
        ),
        CatalogPrice(
            name="red lentils", unit="g", pack_size=500, price_usd=2.60, category="grains"
        ),
        CatalogPrice(
            name="coconut milk", unit="ml", pack_size=400, price_usd=2.40, category="canned"
        ),
        CatalogPrice(
            name="ribeye steak", unit="g", pack_size=300, price_usd=22.00, category="protein"
        ),
        CatalogPrice(name="asparagus", unit="g", pack_size=300, price_usd=4.80, category="produce"),
        CatalogPrice(
            name="truffle oil", unit="ml", pack_size=100, price_usd=18.50, category="other"
        ),
        CatalogPrice(name="almonds", unit="g", pack_size=200, price_usd=4.60, category="other"),
    ]
}
