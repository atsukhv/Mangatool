# Manga Tool

Утилита для скачивания, сортировки и очистки манги с manga-chan.me.

## Запуск

```bash
pip install -r requirements.txt
playwright install chromium
python main.py
```

## Структура проекта

```
manga_tool/
├── main.py               # Единственная точка входа
├── requirements.txt
├── core/                 # Бизнес-логика. Не знает о GUI.
│   ├── models.py         # MangaInfo, DownloadConfig, ProcessConfig
│   ├── browser.py        # Playwright-контекст (проверен, не трогали)
│   ├── downloader.py     # Скачивание глав
│   ├── scraper.py        # Парсинг названий глав
│   └── processor.py      # Сортировка архивов + очистка + конвертация AVIF
├── gui/
│   ├── app.py            # pywebview-окно + MangaToolAPI (мост Python↔JS)
│   └── bridge.py         # AsyncBridge: запуск asyncio в фоновом потоке
├── assets/
│   └── ui.html           # Весь фронтенд (HTML/CSS/JS)
└── configs/              # .txt файлы с паттернами удаления
    └── example.txt
```

## Что изменилось vs. оригинал

### Удалено / объединено

| Было | Стало | Причина |
|------|-------|---------|
| `manga_chan_downloader.py` | `core/downloader.py` | Переименование + cleanup |
| `fetch_chapters_name.py` | `core/scraper.py` | Чище название |
| `extract_and_sort.py` + `cleanup.py` | `core/processor.py` | Логически одно — обработка файлов |
| `progress.py` | удалён | Использовался только для rich CLI. GUI получает прогресс через callback |
| `launcher.py` | `main.py` | Одна точка входа |
| `overlay.py` + `buttons_click.py` + `config_editor.py` | `gui/app.py` | Всё GUI в одном месте |
| Два `validate_url_*` | `_to_info_url` / `_to_download_url` | Приватные хелперы, не нужны снаружи |
| `file_exists()` | инлайн `in existing` | Функция из одной строки не нужна |

### Архитектурные улучшения

- **`core` не зависит от `gui`** — теперь можно использовать без интерфейса
- **`DownloadConfig.chapters_to_download`** — логика фильтрации глав живёт в модели
- **`AsyncBridge`** — единый менеджер event loop вместо трёх разных подходов
- **`MangaToolAPI`** — все JS↔Python вызовы в одном классе, легко тестировать
- **Прогресс через callback** — core не знает ни о GUI, ни о rich

## Как работает GUI ↔ Python

```
JS: api.search(url)
  → pywebview вызывает MangaToolAPI.search(url)
    → AsyncBridge.run(fetch_manga_info(url))
      → результат приходит в _on_search_done(manga_info)
        → window.dispatchMangaEvent('onSearchDone', {...})
          → JS обновляет UI
```
