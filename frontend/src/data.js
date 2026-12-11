export const DEFAULT_GOALS = { waterMl: 2500, sleepHours: 8, steps: 8000, exerciseMinutes: 30, proteinG: 75, fruitVegServings: 5 }

export const HABIT_GROUPS = [
  { title: 'Morning routine', icon: 'Sun', habits: [
    ['wake_on_time', 'Wake up on time'], ['water_after_waking', 'Drink water after waking up'], ['morning_stretching', 'Morning stretching'], ['morning_walk', 'Morning walk'], ['sunlight', 'Sunlight exposure'], ['oral_hygiene', 'Brush teeth and maintain oral hygiene'],
  ] },
  { title: 'Nutrition', icon: 'Apple', habits: [
    ['healthy_breakfast', 'Eat a healthy breakfast'], ['fruits', 'Eat fruits'], ['vegetables', 'Eat vegetables'], ['sufficient_protein', 'Consume sufficient protein'], ['avoid_junk', 'Avoid excessive junk food'], ['avoid_sugar', 'Avoid excessive sugar'], ['balanced_meals', 'Eat balanced meals'],
  ] },
  { title: 'Physical activity', icon: 'Activity', habits: [
    ['walking', 'Walking'], ['workout', 'Exercise or workout'], ['stretching', 'Stretching'], ['active_lifestyle', 'Maintain an active lifestyle'],
  ] },
  { title: 'Mental health', icon: 'Heart', habits: [
    ['meditation', 'Meditation'], ['screen_break', 'Spend time away from screens'], ['positive_routine', 'Maintain a positive daily routine'], ['journal', 'Journal or reflect on the day'],
  ] },
  { title: 'Personal hygiene', icon: 'Sparkles', habits: [
    ['brush_twice', 'Brush twice daily'], ['shower', 'Shower / bathe'], ['skincare', 'Maintain skincare routine'], ['hair_hygiene', 'Maintain hair hygiene'], ['clean_surroundings', 'Maintain clean clothes and surroundings'],
  ] },
]

export const habitLabels = Object.fromEntries(HABIT_GROUPS.flatMap(group => group.habits))

export function emptyDay() {
  return { habits: Object.fromEntries(Object.keys(habitLabels).map(key => [key, false])), habitLabels, waterMl: 0, nutrition: {}, exerciseType: '', exerciseMinutes: '', steps: '', bedtime: '', wakeTime: '', sleepQuality: '', mood: '', notes: '' }
}

export function sleepHours(day) {
  if (!day?.bedtime || !day?.wakeTime) return null
  const [bh, bm] = day.bedtime.split(':').map(Number)
  const [wh, wm] = day.wakeTime.split(':').map(Number)
  let minutes = wh * 60 + wm - bh * 60 - bm
  if (minutes <= 0) minutes += 1440
  return Math.round(minutes / 6) / 10
}

export function formatDate(value) { return new Intl.DateTimeFormat('en-US', { weekday: 'long', month: 'long', day: 'numeric' }).format(new Date(`${value}T12:00:00`)) }
