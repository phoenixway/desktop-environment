# Hyprland + Ambxst

Налаштування для чистого профілю Hyprland і Ambxst на Fedora. Тут зібрано Lua-конфіг Hyprland, поточні візуальні налаштування Ambxst, локальні моди й інструменти перемикання профілів.

| Мод | Що додає |
|---|---|
| [Vicinae як Пуск](mods/vicinae-launcher/README.md) | Лівий Super і штатна кнопка запуску відкривають Vicinae |
| [Режим шпалер](mods/wallpaper-fill/README.md) | Заповнення або показ цілого зображення окремо для моніторів |
| [Температура на панелі](mods/bar-weather-temperature/README.md) | Температура поряд з іконкою погоди |
| [Годинник у центрі](mods/center-clock/README.md) | Штатний годинник у центральній області без прев’ю сповіщень |
| [Кнопка дашборда](mods/dashboard-button/README.md) | Кнопка перед живленням, яке лишається крайнім праворуч |
| [Максимальна частота](mods/native-refresh/README.md) | Найбільша доступна частота у поточній роздільній здатності кожного монітора |

## Встановлення

1. Встановіть [Ambxst](https://github.com/Axenide/Ambxst) і Hyprland із підтримкою Lua. Для мода запуску також потрібен [Vicinae](https://github.com/vicinaehq/vicinae).
2. Перегляньте [hyprland.lua](profiles/clean/hyprland.lua). Підставте свої монітори, клавіатуру й термінал. Перед заміною збережіть чинний конфіг, а потім перевірте підготовлений файл командою `Hyprland --verify-config -c /absolute/path/to/hyprland.lua`.
3. У [profiles/ambxst/config](profiles/ambxst/config) лежать окремі домени налаштувань. За потреби скопіюйте вибрані JSON до `~/.config/ambxst/config/` із резервною копією своїх файлів. Зовнішні зміни файлів краще робити, коли Ambxst зупинено.
4. Встановіть потрібні каталоги з `mods/` через **Settings → Mods** → встановлення з локального каталогу або командою `ambxst mods install /absolute/path/to/this/repo/mods/<name>`. Увімкніть вибрані моди, виконайте `ambxst mods check-compatibility` і перезапустіть Ambxst. Початкова перевірена версія Ambxst — 1.4.2. Плагіни можуть потребувати адаптації після оновлення.
5. Папку шпалер можна задати в налаштуваннях теми Ambxst, наприклад `~/Pictures`. Окремі режими заповнення задаються в налаштуваннях мода. [Приклад режимів](profiles/ambxst/wallpaper-fill.example.json) відображає два монітори цієї конфігурації.

Для мода частоти також скопіюйте [Lua-хук](profiles/clean/ambxst-monitor-policy.lua)
поруч із конфігом Hyprland. Щоб знімати екран клавішею **Print Screen**,
встановіть її в **Settings → Binds → Ambxst → Screenshot Keybind**.
[Приклад прив’язки](profiles/ambxst/screenshot-bind.example.json) відповідає
полю `ambxst.system.screenshot` у `~/.config/ambxst/binds.json`.

[Перемикання профілів](docs/profile-switching.md) розраховане на два вже підготовлені набори. Звичайне встановлення clean його не потребує. Вихідний приватний форк та дані застосунків у ці файли не включені.

Ліцензія патчів Ambxst — [AGPL-3.0-only](LICENSES/AGPL-3.0-only.txt).
