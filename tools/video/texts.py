"""The bubbles' texts, by key and language; a scene asks for one with t(key) in the language EEG_VIDEO_LANG names
(default en). A text missing in that language fails the scene: a render never mixes languages."""
import os

LANG = os.environ.get("EEG_VIDEO_LANG", "en")

TEXTS = {
    # The demo profile's name and its notes (demo_db.py)
    "profile.name": {
        "en": "Anna",
        "ua": "Анна",
    },
    "program.evening": {
        "en": "Evening sit",
        "ua": "Вечірня",
    },
    "program.ladder": {
        "en": "Ladder",
        "ua": "Сходинки",
    },
    "note.1": {
        "en": "Settled quickly today; the sound faded within the first few minutes.",
        "ua": "Сьогодні швидко заспокоїлася; звук стих у перші хвилини.",
    },
    "note.6": {
        "en": "Restless start, steadier after ten minutes.",
        "ua": "Неспокійний початок, стабільніше після десяти хвилин.",
    },
    "note.15": {
        "en": "Evening sit after a long day. Drowsy towards the end.",
        "ua": "Вечірня практика після довгого дня. Під кінець сонливість.",
    },
    "note.29": {
        "en": "Second week. Holding the breath in view is getting easier.",
        "ua": "Другий тиждень. Утримувати увагу на диханні стає легше.",
    },
    # Scene: first start and connecting
    "connect.profile": {
        "en": "The first start asks who is practising: each person's sessions and settings are their own.",
        "ua": "Під час першого запуску додаток питає, хто практикує: сесії та налаштування в кожного свої.",
    },
    "connect.pair": {
        "en": "Pair the headset in your phone's Bluetooth settings first. Then switch it on and tap Start.",
        "ua": "Спершу сполучіть гарнітуру в налаштуваннях Bluetooth телефона. Потім увімкніть її й натисніть Start.",
    },
    "connect.connecting": {
        "en": "The app finds the paired MindWave and connects to it.",
        "ua": "Додаток знаходить сполучений MindWave і підключається до нього.",
    },
    "connect.connected": {
        "en": "Connected: the session has started. In this video the headset's signal is simulated.",
        "ua": "Підключено: сесія почалася. У цьому відео сигнал гарнітури змодельований.",
    },
    "connect.device": {
        "en": "Settings > Device lists the paired headsets and marks the one in use. With several, pick one here.",
        "ua": "Settings > Device показує сполучені гарнітури й позначає ту, що в роботі. Якщо їх кілька, оберіть тут.",
    },
    # Scene: the sections
    "tour.tabs": {
        "en": "Three tabs: Session to practise, History for past sessions, Settings to set the app up.",
        "ua": "Три вкладки: Session для практики, History для минулих сесій, Settings для налаштувань.",
    },
    "tour.history": {
        "en": "History lists every session, by day and one by one. It fills up as you practise.",
        "ua": "History показує кожну сесію, по днях і окремо. Вона наповнюється з практикою.",
    },
    "tour.settings": {
        "en": "Settings is a list of sections; one opens at a time.",
        "ua": "Settings складається з розділів; відкритий лише один за раз.",
    },
    "tour.profile": {
        "en": "User Profile: the profiles on this device. Create one for each person, switch between them here.",
        "ua": "User Profile: профілі на цьому пристрої. Створіть по одному для кожної людини, перемикайтеся тут.",
    },
    "tour.setup_sections": {
        "en": "Programs, Threshold and Audio set up a session.",
        "ua": "Programs, Threshold і Audio налаштовують сесію.",
    },
    "tour.backup": {
        "en": "Data Backup saves all profiles and sessions to a file, and restores them from one.",
        "ua": "Data Backup зберігає всі профілі й сесії у файл і відновлює їх із нього.",
    },
    "tour.display": {
        "en": "Display: the text size, the colours of the score line and its width.",
        "ua": "Display: розмір тексту, кольори лінії оцінки та її товщина.",
    },
    "tour.theme": {
        "en": "Theme: four colour themes, two dark and two light.",
        "ua": "Theme: чотири колірні теми, дві темні й дві світлі.",
    },
    "tour.help": {
        "en": "Help: a quick start, and what to check when the headset won't connect.",
        "ua": "Help: швидкий старт і що перевірити, коли гарнітура не підключається.",
    },
    # Scene: setting up a session
    "setup.duration": {
        "en": "The button beside Start says what it runs, and sets it.",
        "ua": "Кнопка поруч зі Start каже, що він запускає, і задає це.",
    },
    "setup.picker": {
        "en": "Pick a length. With No limit the session runs until you stop it.",
        "ua": "Оберіть тривалість. З No limit сесія триває, доки ви її не зупините.",
    },
    "setup.duration_set": {
        "en": "10 minutes: the session stops by itself and is saved.",
        "ua": "10 хвилин: сесія зупиниться сама й збережеться.",
    },
    "setup.metric": {
        "en": "The feedback sound follows one score: Shamatha Score unless you pick another here.",
        "ua": "Звуковий зворотний зв'язок іде за однією оцінкою: Shamatha Score, якщо тут не обрано іншу.",
    },
    "setup.threshold": {
        "en": "The threshold is your target score. Below it the feedback sound plays; it fades out as the score "
              "reaches the threshold.",
        "ua": "Поріг — ваша цільова оцінка. Нижче порогу грає звук зворотного зв'язку; він стихає, коли оцінка сягає порогу.",
    },
    "setup.threshold_step": {
        "en": "− and + move it by 5; the presets jump to a value.",
        "ua": "− і + змінюють його на 5; пресети ставлять значення одразу.",
    },
    "setup.audio": {
        "en": "Settings > Audio: the feedback sound is rain unless you pick another, or your own file.",
        "ua": "Settings > Audio: звук зворотного зв'язку — дощ, якщо не обрати інший або власний файл.",
    },
    "setup.test_audio": {
        "en": "Test Audio plays the rain from silence to full and back, then the alert sounds.",
        "ua": "Test Audio грає дощ від тиші до повної гучності й назад, потім звуки сповіщень.",
    },
    # Scene: a session
    "session.line": {
        "en": "The line is the Shamatha Score, updated twice a second.",
        "ua": "Лінія — це Shamatha Score, оновлюється двічі на секунду.",
    },
    "session.threshold": {
        "en": "The level line is the threshold: below it the rain plays, above it the rain fades out.",
        "ua": "Рівна лінія — це поріг: нижче неї грає дощ, вище дощ стихає.",
    },
    "session.stats": {
        "en": "The score now, the target it is scored against, and the streak: how long it has stayed above.",
        "ua": "Оцінка зараз, ціль, з якою її порівнюють, і серія: скільки вона тримається вище.",
    },
    "session.badge": {
        "en": "While the score holds at or above the threshold, the state turns into a green SHAMATHA badge.",
        "ua": "Поки оцінка тримається на порозі чи вище, стан стає зеленим значком SHAMATHA.",
    },
    "session.mark": {
        "en": "Mark draws a line on the graph to tag a moment; it is saved with the session.",
        "ua": "Mark ставить на графіку лінію, що позначає момент; вона зберігається разом із сесією.",
    },
    "session.pause": {
        "en": "Pause stops recording until Resume; paused time doesn't count.",
        "ua": "Pause зупиняє запис до Resume; час паузи не рахується.",
    },
    "session.end_card": {
        "en": "Every session is saved. The card sums it up; add a note if you like.",
        "ua": "Кожна сесія зберігається. Картка підсумовує її; за бажання додайте нотатку.",
    },
    "session.note": {
        "en": "Calm after the first minute.",
        "ua": "Спокійно після першої хвилини.",
    },
    # Scene: History
    "history.weeks": {
        "en": "After some weeks of practice, History looks like this.",
        "ua": "За кілька тижнів практики History виглядає так.",
    },
    "history.calendar": {
        "en": "Cal: a square per day, coloured by its average score; brighter green, a better day.",
        "ua": "Cal: квадрат на кожен день, колір за середньою оцінкою; яскравіший зелений — кращий день.",
    },
    "history.bars": {
        "en": "14d: a bar per day for the last two weeks, as tall as its average score.",
        "ua": "14d: стовпчик на кожен день останніх двох тижнів, заввишки як його середня оцінка.",
    },
    "history.totals": {
        "en": "Totals for the day, its week, its month and all time: time meditated, time on target, best streak.",
        "ua": "Підсумки за день, його тиждень, місяць і весь час: час медитації, час на цілі, найкраща серія.",
    },
    "history.list": {
        "en": "Every session, newest first: its score, length, longest streak and your note. Tap one to open it.",
        "ua": "Кожна сесія, від найновішої: оцінка, тривалість, найдовша серія й ваша нотатка. Торкніться, щоб відкрити.",
    },
    "history.detail": {
        "en": "The session's numbers: its length, average, threshold, time above it and longest streak.",
        "ua": "Числа сесії: тривалість, середня оцінка, поріг, час вище нього й найдовша серія.",
    },
    "history.try_threshold": {
        "en": "Try another threshold: the time above it and the streak, recounted for any threshold. Nothing is saved.",
        "ua": "Try another threshold: час вище порогу й серія, перераховані для будь-якого порогу. Нічого не зберігається.",
    },
    "history.graph": {
        "en": "The whole session's graph: drag it to scroll back, pinch to zoom.",
        "ua": "Графік усієї сесії: перетягніть, щоб гортати назад, зведіть пальці, щоб змінити масштаб.",
    },
    # Cards
    "card.title": {
        "en": "EEG Meditation Trainer",
        "ua": "EEG Тренажер Медитації",
    },
    "card.subtitle": {
        "en": "Shamatha meditation with EEG neurofeedback from a NeuroSky MindWave Mobile 2.",
        "ua": "Медитація Шаматха з ЕЕГ-нейрозворотним зв'язком від NeuroSky MindWave Mobile 2.",
    },
    "card.platforms": {
        "en": "Android, Linux, Windows and macOS",
        "ua": "Android, Linux, Windows і macOS",
    },
    "card.headset": {
        "en": "Before the first session",
        "ua": "Перед першою сесією",
    },
    "card.battery": {
        "en": "An AAA battery in the headset. A weak one is the most common cause of connection trouble.",
        "ua": "Батарейка AAA в гарнітурі. Слабка батарейка — найчастіша причина проблем із підключенням.",
    },
    "card.skin": {
        "en": "Wash the skin of your forehead and earlobe; wipe the sensor pads with alcohol.",
        "ua": "Вимийте шкіру на лобі й мочці вуха; протріть контакти сенсора спиртом.",
    },
    "card.wear": {
        "en": "The sensor on your forehead, pressed firmly to the skin; the clip on your earlobe.",
        "ua": "Сенсор на лоб, щільно до шкіри; кліпсу на мочку вуха.",
    },
    "card.power": {
        "en": "Switch the headset on.",
        "ua": "Увімкніть гарнітуру.",
    },
    "card.pair": {
        "en": "Pair it once in your phone's Bluetooth settings.",
        "ua": "Один раз сполучіть її в налаштуваннях Bluetooth телефона.",
    },
    "card.end_title": {
        "en": "Download, manual and source",
        "ua": "Завантаження, посібник і код",
    },
    "card.url": {
        "en": "kirill-levenets.github.io/\neeg-meditation-trainer",
        "ua": "kirill-levenets.github.io/\neeg-meditation-trainer/ua",
    },
    "card.free": {
        "en": "Free and open source (MIT licence).",
        "ua": "Безкоштовно, відкритий код (MIT).",
    },
    "card.disclaimer": {
        "en": "Not a medical device.",
        "ua": "Це не медичний пристрій.",
    },
}


def t(key: str) -> str:
    """The text for `key` in this render's language."""
    try:
        return TEXTS[key][LANG]
    except KeyError:
        raise KeyError(f"no {LANG!r} text for {key!r}") from None
