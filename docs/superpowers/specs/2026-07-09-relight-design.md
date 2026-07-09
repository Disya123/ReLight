# ReLight — Design Spec

- **Дата:** 2026-07-09
- **Статус:** Approved (brainstorming)
- **Автор:** совместно с пользователем

## 1. Назначение и скоуп

ReLight — десктопное приложение для переосвещения обычных фотографий. На вход подаётся одно RGB-изображение; программа самостоятельно оценивает карту нормалей и карту глубины, после чего даёт интерактивный превью переосвещения (перетаскивание источников света мышью, несколько источников) и финальный качественный рендер нейросетевой моделью. Поддерживается экспорт результата и экспорт оцененных карт.

### Скоуп v1 (входит)

- Загрузка одного RGB-изображения (PNG/JPG).
- Оценка карты глубины (DepthPro как топовая, MiDaS DPT как fallback) и карты нормалей (DSINE).
- Интерактивный OpenGL-превью с перетаскиванием источников света по холсту.
- Несколько источников света: point, directional, ambient.
- Финальный рендер нейросетью (IC-Light) по кнопке.
- Экспорт результата (PNG/JPG) и экспорт карт глубины/нормалей.
- Сохранение/загрузка проекта `.relight` (изображение + сцена света + конфиг моделей).

### Скоуп v1 (не входит)

- Видео/последовательности кадров.
- Пакетная обработка папок.
- Готовая сборка под Mac/Linux (Windows в приоритете; кросс-платформенность «бесплатно» от Qt, но не тестируется в v1).
- Сетевые/облачные рендеры.

## 2. Архитектура (слои снизу вверх)

1. **Models** — оценка карт. Protocol `Estimator.estimate(rgb: np.ndarray) -> np.ndarray`, плагин-реестр с регистрацией по имени. Реализации:
   - `DepthProEstimator` (apple/DepthPro, топовая).
   - `MiDaSDPTEstimator` (fallback при отсутствии весов/оффлайне).
   - `DSINEEstimator` (нормали, дефолт).
   - Устройство выбирается автоматически: CUDA → CPU (MPS не в приоритете, но допустим).
2. **Relight engine** — два рендера:
   - `GLRelightRenderer` на базе `QOpenGLWidget` + фрагментный шейдер для real-time превью.
   - `ICLightRenderer` (diffusers community pipeline) для финального качества.
3. **Light model** — dataclass `Light` (тип point/directional/ambient, RGB-цвет, intensity, radius, позиция XYZ) и `LightScene` (список источников + сериализация). Ambient — это источник типа `ambient`, отдельных настроек не требуется.
4. **UI** — PySide6: главное окно, canvas, панели света/моделей/инспектора/экспорта, тумбнейлы.

## 3. Структура проекта

```
relight/
  __main__.py
  app.py                     # MainWindow, связка компонентов
  config.py                  # пути, дефолты, кэш-директория
  core/
    lights.py                # Light, LightScene, сериализация
    device.py                # auto-detect cuda/cpu
    estimator.py             # Protocol Estimator + реестр
    cache.py                 # кэш оцененных карт по хэшу изображения
    depth/
      base.py
      depthpro.py            # apple/DepthPro
      midas.py               # MiDaS DPT fallback
    normals/
      base.py
      dsine.py
  render/
    gl/
      relight_widget.py      # QOpenGLWidget subclass
      textures.py            # загрузка albedo/normal/depth в GL-текстуры
      shaders/
        relight.vert
        relight.frag
    iclight/
      renderer.py            # IC-Light через diffusers
      env_from_lights.py     # LightScene -> описание среды для IC-Light
  ui/
    main_window.py
    canvas.py                # обёртка над GLRelightWidget, drag света
    state.py                 # состояние приложения + Qt-сигналы
    panels/
      light_list.py          # добавить/удалить/переупорядочить
      light_inspector.py     # type/color/intensity/radius/pos
      model_selector.py      # выбор depth/normal оценщика
      export_panel.py        # PNG/JPG + карты
      thumbnails.py          # albedo | normals | depth | lit
  io/
    image_io.py              # загрузка/экспорт PNG/JPG, нормализация
    project_io.py            # .relight проект
  tests/
    test_lights.py
    test_env_from_lights.py
    test_image_io.py
    test_shader_vs_numpy.py
    test_ui_smoke.py
```

## 4. Data flow

1. Пользователь открывает изображение → `image_io.load` → RGB `np.ndarray` (float32, 0..1, sRGB→linear по необходимости).
2. Асинхронно запускаются оценщики (через `QThread`/`QThreadPool`):
   - depth: DepthPro (или MiDaS fallback) → карта глубины float32.
   - normals: DSINE → карта нормалей float32 XYZ в диапазоне [-1, 1].
3. Результаты кэшируются по хэшу изображения (`core/cache.py`).
4. Тумбнейлы обновляются; albedo/normal/depth загружаются как GL-текстуры.
5. Каждый кадр фрагментный шейдер считает для каждого пикселя:
   - Lambertian: `max(dot(N, L_i), 0) * lightColor_i * intensity_i` (сумма по источникам).
   - Ambient: константный член.
   - Blinn-Phong specular (опционально, для point/directional).
   - Мягкая тень: cheap raymarch по карте глубины вдоль направления света (~8 сэмплов) для point/directional.
   - (Опционально) ambient occlusion по карте глубины.
   Карта глубины используется строго для теней/AO; parallax для плоского фото не применяется.
6. Перетаскивание света мышкой по холсту → обновление uniform’ов → мгновенный перерендер.
7. «Render HQ»: `env_from_lights(LightScene)` конвертирует сцену в описание среды (HDRI-подобное или текстовый промпт/параметры света) → `ICLightRenderer` запускает diffusion → relit RGB показывается в боковом превью; опционально «Use as new base».
8. Экспорт: финальный кадр → PNG/JPG; опционально дамп карт глубины/нормалей (16-bit PNG/EXR для глубины).

## 5. UI layout

Трёхколоночный макет:

```
┌──────────────────────────────────────────────────────────────┐
│ ReLight  [File] [Edit] [View] [Help]        device: CUDA ▼   │
├────────────┬───────────────────────────────┬─────────────────┤
│ Lights     │                               │ Inspector       │
│ ▸ Point 1  │      [ Canvas / OpenGL ]      │ Type ▼ Point    │
│ ▸ Dir  2   │   drag light sources here      │ Color  ■        │
│ ▸ Amb  3   │                               │ Intensity ━●━   │
│ + Add ▼    │                               │ Radius   ━━●━   │
│ Models     │                               │ Pos XYZ: ...    │
│ Depth: DP  │                               │                 │
│ Normal:DS  │                               │ HQ Render [Go]  │
│ Thumbnails │                               │ Export [PNG][JPG│
│ [A][N][D]  │                               │                 │
├────────────┴───────────────────────────────┴─────────────────┤
│ ● albedo  ● normals  ● depth  ● lit   [zoom][fit][1:1]       │
└──────────────────────────────────────────────────────────────┘
```

- Левая колонка: список источников + выбор моделей + тумбнейлы (albedo/normals/depth).
- Центр: GL-canvas с перетаскиваемыми источниками света.
- Правая колонка: инспектор выбранного света + кнопка HQ Render + экспорт.
- Статус-бар: текущее устройство (CUDA/CPU), прогресс оценки/рендера, сообщения.

## 6. Стек зависимостей

- Python ≥ 3.10
- PySide6 (Qt 6)
- PyOpenGL
- numpy, Pillow
- torch (auto CUDA/CPU build)
- diffusers, transformers, huggingface_hub
- pytest, pytest-qt

Модели:
- Depth: `apple/DepthPro` (через transformers или оригинальный репо).
- Normals: DSINE (torch hub).
- Финал: IC-Light (diffusers community pipeline).

Веса скачиваются лениво при первом использовании в `~/.cache/relight`.

## 7. Обработка ошибок

- **Устройство:** нет CUDA или OOM → fallback на CPU, индикатор в статус-баре.
- **Веса оффлайн:** DepthPro недоступен → автоматический переход на MiDaS, уведомление пользователю.
- **Большие изображения:** превью рендерится при ≤2048px по длинной стороне; экспорт — в полном разрешении (рендер на CPU по сохранённым картам).
- **Шейдер:** ошибка компиляции/GL-контекст недоступен → логирование + деградация к numpy-рендереру (медленнее, но работает).
- **IC-Light:** сбой пайплайна → показать ошибку, сохранить превью-результат доступным.
- **Кэш:** повреждённый кэш-файл → удалить и пересчитать.

## 8. Тестирование

- **core (моки оценщиков):** сериализация `LightScene` (round-trip), математика `env_from_lights`, `image_io` round-trip (PNG/JPG, 16-bit depth).
- **render:** выход шейдера vs numpy-эталон Lambertian для известной конфигурации (single directional light, no shadow) с допуском по пикселям.
- **ui:** smoke-тест через pytest-qt — открыть изображение, добавить свет, перетащить, экспорт.

## 9. Фазировка реализации

1. Каркас приложения + загрузка изображения + GL-виджет, рисующий albedo.
2. Шейдер: текстуры normal/depth, один directional light, Lambertian.
3. UI света: список источников + инспектор + drag по холсту.
4. Оценщики DepthPro + DSINE (async), кэш, тумбнейлы.
5. Мульти-свет + мягкие тени + ambient + specular.
6. IC-Light финальный рендер + `env_from_lights`.
7. Экспорт + сохранение/загрузка `.relight` проекта.
8. Полировка: тема оформления, горячие клавиши, настройки.

## 10. Открытые вопросы (на фазу плана)

- Точный формат описания среды для IC-Light (HDRI-генерация vs текстовый промпт vs параметр направления) — уточнить при реализации `env_from_lights`.
- Способ интеграции DepthPro (transformers-обёртка vs vendored репо) — решить на фазе 4 по доступности/качеству.
