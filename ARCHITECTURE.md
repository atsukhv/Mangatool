# Manga Tool — Architecture

manga_tool/
├── main.py                  # Точка входа, запуск GUI
├── core/
│   ├── __init__.py
│   ├── browser.py           # Playwright браузер (без изменений — проверен)
│   ├── downloader.py        # Скачивание глав (бывший manga_chan_downloader.py)
│   ├── scraper.py           # Парсинг имён глав (бывший fetch_chapters_name.py)
│   ├── processor.py         # Сортировка + очистка (extract_and_sort + cleanup)
│   └── models.py            # Dataclass-модели: MangaInfo, DownloadConfig
├── gui/
│   ├── __init__.py
│   ├── app.py               # Главное окно (бывший основной файл GUI)
│   └── bridge.py            # Мост GUI ↔ core (async runner, callbacks)
├── configs/                 # Пользовательские конфиги удаления
│   └── example.txt
└── assets/
    └── ui.html              # Фронтенд (текущий manga-tool.html)
