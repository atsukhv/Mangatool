<div align="center">

# マンガ　ツール　／　MANGA.TOOL

**Загрузчик и органайзер манги с manga-chan.me**

![screenshot](assets/screenshot.png)

[![Release](https://img.shields.io/github/v/release/atsukhv/Mangatool?style=flat-square&color=e84a1a)](https://github.com/atsukhv/Mangatool/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-blue?style=flat-square)](https://github.com/atsukhv/Mangatool/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)

<a href="https://github.com/atsukhv/Mangatool/releases/latest/download/MangaTool-Setup.exe">
  <img src="https://img.shields.io/badge/⬇ Скачать установщик-MangaTool--Setup.exe-e84a1a?style=for-the-badge" alt="Download">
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

1. Скачай `MangaTool-Setup.exe` со страницы [Releases](https://github.com/atsukhv/Mangatool/releases/latest)
2. Запусти установщик → Next → Next → Install
3. Ярлык появится на рабочем столе

> Интернет при установке **не нужен** — браузер Chromium включён в установщик.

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

**3. Сортировка и очистка**
После скачивания нажми **Запустить сортировку** — архивы распакуются по томам и главам с правильными названиями.

Чтобы удалять мусорные файлы — создай конфиг (кнопка 📄) и перечисли имена файлов:
```
cover.jpg
manga-chan.me.txt
avifdec.exe
```

## Структура проекта

```
manga_tool/
├── main.py              # Точка входа
├── core/
│   ├── browser.py       # Playwright браузер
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
pip install -r requirements.txt
playwright install chromium
python main.py
```

Сборка установщика:
```bash
pyinstaller manga_tool.spec
# затем открой manga_tool.iss в Inno Setup и нажми Ctrl+F9
```

## Требования

- Windows 10 / 11
- Python 3.12+ (для запуска из исходников)