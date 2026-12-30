"""Fictional applications. Dates are in the school's local time (UTC+3)."""

COURSES = [
    {"id": "python", "title": "Python-разработка", "capacity": 5},
    {"id": "design", "title": "UX/UI-дизайн", "capacity": 6},
    {"id": "data", "title": "Аналитика данных", "capacity": 4},
]

# id, name, course, channel, date and time, initial status
_ROWS = [
    (1042, "Анастасия Волкова", "python", "Telegram", "2026-12-29T14:32", "new"),
    (1041, "Михаил Соколов", "design", "Сайт", "2026-12-29T13:15", "contacted"),
    (1040, "Елизавета Ким", "data", "ВКонтакте", "2026-12-29T12:40", "enrolled"),
    (1039, "Артём Белов", "python", "Сайт", "2026-12-29T11:24", "new"),
    (1038, "Дарья Власова", "data", "Telegram", "2026-12-29T10:52", "contacted"),
    (1037, "Никита Орлов", "design", "ВКонтакте", "2026-12-29T09:05", "enrolled"),
    (1036, "Полина Смирнова", "python", "Telegram", "2026-12-28T19:41", "enrolled"),
    (1035, "Роман Васильев", "design", "Сайт", "2026-12-28T17:15", "new"),
    (1034, "Юлия Павлова", "python", "Сайт", "2026-12-28T16:13", "enrolled"),
    (1033, "Алексей Петров", "design", "Telegram", "2026-12-28T15:02", "declined"),
    (1032, "Виктория Фомина", "data", "Сайт", "2026-12-28T14:55", "new"),
    (1031, "Андрей Марков", "python", "ВКонтакте", "2026-12-28T12:03", "enrolled"),
    (1030, "Ольга Чернова", "design", "Telegram", "2026-12-28T11:38", "enrolled"),
    (1029, "Иван Антонов", "python", "Сайт", "2026-12-27T18:46", "enrolled"),
    (1028, "София Громова", "data", "Telegram", "2026-12-27T17:33", "enrolled"),
    (1027, "Алина Лукина", "design", "Сайт", "2026-12-27T13:44", "contacted"),
    (1026, "Сергей Зайцев", "data", "ВКонтакте", "2026-12-27T11:25", "declined"),
    (1025, "Анна Медведева", "design", "Сайт", "2026-12-27T10:00", "enrolled"),
    (1024, "Лев Миронов", "python", "ВКонтакте", "2026-12-27T09:45", "new"),
    (1023, "Мария Зуева", "python", "Сайт", "2026-12-27T09:30", "new"),
]

APPLICATIONS = [
    dict(id=pk, name=name, course_id=course, source=channel, created_at=date + ":00+03:00", status=status)
    for pk, name, course, channel, date, status in _ROWS
]
