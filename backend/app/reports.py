"""Evidence-bound health reporting. Reports never infer unentered measurements."""
from __future__ import annotations

from datetime import datetime
from typing import Any


DEFAULT_GOALS = {
    "waterMl": 2500,
    "sleepHours": 8,
    "steps": 8000,
    "exerciseMinutes": 30,
    "proteinG": 75,
    "fruitVegServings": 5,
}


def _number(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def sleep_hours(bedtime: str | None, wake_time: str | None) -> float | None:
    if not bedtime or not wake_time:
        return None
    try:
        start = datetime.strptime(bedtime, "%H:%M")
        end = datetime.strptime(wake_time, "%H:%M")
    except ValueError:
        return None
    hours = (end - start).total_seconds() / 3600
    return round(hours + 24 if hours <= 0 else hours, 1)


def completed_habits(data: dict[str, Any]) -> tuple[list[str], list[str], int]:
    habits = data.get("habits") or {}
    labels = data.get("habitLabels") or {}
    completed: list[str] = []
    missed: list[str] = []
    for key, value in habits.items():
        label = labels.get(key, key.replace("_", " ").capitalize())
        if value is True:
            completed.append(label)
        elif value is False:
            missed.append(label)
    return completed, missed, len(completed) + len(missed)


def calculate_score(data: dict[str, Any], goals: dict[str, Any] | None = None) -> int:
    """Returns a transparent 0–100 score from entered data only."""
    goal = {**DEFAULT_GOALS, **(goals or {})}
    completed, _, habit_count = completed_habits(data)
    points = 0.0
    weights_used = 0.0
    if habit_count:
        points += 50 * len(completed) / habit_count
        weights_used += 50

    water = _number(data.get("waterMl"))
    if water is not None:
        points += 15 * min(water / max(_number(goal.get("waterMl")) or 1, 1), 1)
        weights_used += 15

    hours = sleep_hours(data.get("bedtime"), data.get("wakeTime"))
    if hours is not None:
        target = _number(goal.get("sleepHours")) or 8
        points += 15 * min(hours / target, 1)
        weights_used += 15

    exercise = _number(data.get("exerciseMinutes"))
    if exercise is not None:
        points += 10 * min(exercise / max(_number(goal.get("exerciseMinutes")) or 1, 1), 1)
        weights_used += 10

    protein = _number((data.get("nutrition") or {}).get("proteinG"))
    servings = (_number((data.get("nutrition") or {}).get("fruitServings")) or 0) + (
        _number((data.get("nutrition") or {}).get("vegetableServings")) or 0
    )
    if protein is not None or servings:
        protein_score = min((protein or 0) / max(_number(goal.get("proteinG")) or 1, 1), 1)
        servings_score = min(servings / max(_number(goal.get("fruitVegServings")) or 1, 1), 1)
        points += 10 * ((protein_score + servings_score) / 2)
        weights_used += 10

    return round(points / weights_used * 100) if weights_used else 0


def build_daily_report(data: dict[str, Any], goals: dict[str, Any] | None = None) -> dict[str, Any]:
    """Create a conservative, user-data-only daily health summary."""
    goal = {**DEFAULT_GOALS, **(goals or {})}
    completed, missed, tracked_habits = completed_habits(data)
    nutrition = data.get("nutrition") or {}
    score = calculate_score(data, goal)
    water = _number(data.get("waterMl"))
    water_goal = _number(goal.get("waterMl")) or 0
    sleep = sleep_hours(data.get("bedtime"), data.get("wakeTime"))
    sleep_goal = _number(goal.get("sleepHours")) or 0
    exercise = _number(data.get("exerciseMinutes"))
    exercise_goal = _number(goal.get("exerciseMinutes")) or 0
    protein = _number(nutrition.get("proteinG"))
    calories = _number(nutrition.get("calories"))
    fruits = _number(nutrition.get("fruitServings"))
    vegetables = _number(nutrition.get("vegetableServings"))
    mood = data.get("mood")

    hydration = (
        f"{round(water)} ml logged — {'target met' if water >= water_goal else f'{round(max(water_goal - water, 0))} ml below your target'}.")
        if water is not None else "No water intake was logged."
    )
    sleep_note = (
        f"{sleep:g} hours recorded — {'at or above your goal' if sleep >= sleep_goal else f'{sleep_goal - sleep:g} hours below your goal'}.")
        if sleep is not None else "No complete bedtime and wake-up time were entered."
    )
    activity = (
        f"{exercise:g} minutes of {data.get('exerciseType') or 'activity'} recorded — "
        f"{'goal met' if exercise >= exercise_goal else f'{exercise_goal - exercise:g} minutes short of your goal'}.")
        if exercise is not None else "No exercise duration was logged."
    )
    nutrition_bits: list[str] = []
    if calories is not None:
        nutrition_bits.append(f"{calories:g} kcal")
    if protein is not None:
        nutrition_bits.append(f"{protein:g} g protein")
    if fruits is not None or vegetables is not None:
        nutrition_bits.append(f"{(fruits or 0) + (vegetables or 0):g} fruit/vegetable servings")
    nutrition_note = ", ".join(nutrition_bits) + " logged." if nutrition_bits else "No nutrition details were entered."
    mental = f"Mood recorded as {mood}." if mood else "No mood was recorded."

    positives: list[str] = []
    improvement: list[str] = []
    if completed:
        positives.append(f"Completed {len(completed)} of {tracked_habits} tracked habits.")
    if water is not None and water_goal and water >= water_goal:
        positives.append("Reached the water target.")
    elif water is not None:
        improvement.append("Hydration was below the selected daily target.")
    if sleep is not None and sleep_goal and sleep >= sleep_goal:
        positives.append("Reached the sleep-duration target.")
    elif sleep is not None:
        improvement.append("Sleep duration was below the selected goal.")
    if exercise is not None and exercise_goal and exercise >= exercise_goal:
        positives.append("Reached the exercise-duration target.")
    elif exercise is not None:
        improvement.append("Exercise duration was below the selected goal.")
    if protein is not None and protein < (_number(goal.get("proteinG")) or 0):
        improvement.append("Protein logged was below the selected target.")
    if missed:
        improvement.append(f"{len(missed)} tracked habits were left incomplete.")

    recommendations: list[str] = []
    if water is None or (water_goal and water < water_goal):
        recommendations.append("Keep a water bottle nearby and log each refill toward your water goal.")
    if sleep is None or (sleep_goal and sleep < sleep_goal):
        recommendations.append("Choose a consistent wind-down time that supports your sleep goal.")
    if exercise is None or (exercise_goal and exercise < exercise_goal):
        recommendations.append("Schedule one realistic movement block that fits your exercise goal.")
    if protein is not None and protein < (_number(goal.get("proteinG")) or 0):
        recommendations.append("Plan one protein-rich food you enjoy for tomorrow.")
    if len(recommendations) < 3 and missed:
        recommendations.append("Pick one missed habit and make its cue visible before the day starts.")
    while len(recommendations) < 3:
        recommendations.append("Continue the routines that felt sustainable today.")

    conclusion = (
        "This report reflects only the habits and measurements you entered. "
        + ("You logged a well-rounded set of health inputs today." if score >= 75 else
           "Your log highlights a few practical areas to focus on tomorrow." if score else
           "Add entries through the day to unlock a more complete picture.")
    )
    return {
        "score": score,
        "completedHabits": completed,
        "missedHabits": missed,
        "analyses": {
            "nutrition": nutrition_note,
            "hydration": hydration,
            "sleep": sleep_note,
            "activity": activity,
            "mentalWellbeing": mental,
        },
        "positiveHabits": positives or ["No completed goal or habit was available to highlight yet."],
        "areasToImprove": improvement or ["No entered value was below a selected target."],
        "recommendations": recommendations[:3],
        "conclusion": conclusion,
        "disclaimer": "This is a wellbeing tracker, not medical advice or a diagnosis.",
    }
