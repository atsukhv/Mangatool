<div align="center">

# マンガ　ツール　／　MANGA.TOOL

**Загрузчик и органайзер манги с manga-chan.me**

![Загрузка манги](assets/screenshot-download.png)

![Сортировка и очистка](assets/screenshot-processing.png)

[![Release](https://img.shields.io/github/v/release/atsukhv/Mangatool?style=flat-square&color=e84a1a)](https://github.com/atsukhv/Mangatool/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-blue?style=flat-square)](https://github.com/atsukhv/Mangatool/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)

<a href="https://github.com/atsukhv/Mangatool/releases/latest/download/MangaTool.exe">
  <img src="https://img.shields.io/badge/⬇ Скачать-MangaTool.exe-e84a1a?style=for-the-badge" alt="Download">
</a>

</div>

---

## Что умеет

- **Поиск** — вставь ссылку на мангу с manga-chan.me, приложение найдёт название и количество глав
- **Скачивание** — выбери диапазон глав, папку сохранения; главы скачиваются автоматически в фоне
- **Сортировка** — архивы распаковываются по папкам `Том X / Глава Y. Название`; названия глав берутся с сайта
- **Очистка** — конфиги удаления позволяют автоматически убирать мусорные файлы (обложки, доп. страницы, бонусы)
- **Конвертация** — AVIF файлы автоматически конвертируются в PNG
- Интерфейс на **русском и английском**

## Установка

1. Скачай `MangaTool.exe` со страницы [Releases](https://github.com/atsukhv/Mangatool/releases/latest)
2. Запусти файл — установка не требуется

> Для интерфейса используется системный Microsoft Edge WebView2 Runtime. В Windows 10/11 он обычно уже установлен вместе с Edge.

## Использование

**1. Поиск**
Вставь ссылку на мангу в поле поиска, например:
```
https://im.manga-chan.me/manga/3175-berserk.html
```
Нажми **Найти** — приложение определит название и количество глав.

**2. Скачивание**
- Выбери папку сохранения
- Укажи диапазон глав (От / До) или оставь как есть чтобы скачать всё
- В поле **Пропустить** можно указать главы через запятую: `3, 7, 12`
- Нажми **Скачать мангу**

Манга сохраняется в `~/Downloads/MangaTool/<Название>/`

**3. Распаковка и сортировка**
После скачивания нажми **Распаковать и сортировать** — архивы распакуются по томам и главам с правильными названиями, а AVIF будет преобразован в PNG. На этом этапе ничего не удаляется.

Нажми **Открыть папку**, чтобы проверить получившиеся главы и определить лишние файлы.

**4. Очистка**
После проверки создай или измени конфиг и перечисли точные имена файлов:
```
cover.jpg
manga-chan.me.txt
avifdec.exe
```

Нажми **Очистить по конфигу** — только после этого перечисленные файлы будут удалены.

## Структура проекта

```
manga_tool/
├── main.py              # Точка входа
├── core/
│   ├── downloader.py    # Скачивание глав
│   ├── scraper.py       # Парсинг названий глав
│   ├── processor.py     # Сортировка + очистка + конвертация
│   └── models.py        # Модели данных
├── gui/
│   ├── app.py           # pywebview окно + Python API
│   └── bridge.py        # Async bridge
└── assets/
    └── ui.html          # Интерфейс (HTML/CSS/JS)
```

## Сборка из исходников

```bash
git clone https://github.com/atsukhv/Mangatool.git
cd Mangatool
uv sync
uv run python main.py
```

Сборка установщика:
```bash
pyinstaller manga_tool.spec
# результат: dist/MangaTool.exe
```

## Требования

- Windows 10 / 11
- Python 3.12+ (для запуска из исходников)
