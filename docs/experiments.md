# Повторение

Выполняйте из корня после установки зависимостей. Для Linux используйте активированное окружение из README.

~~~sh
python experiment.py > results.csv
python experiment.py --dataset original --statistics --benchmark
python experiment.py --dataset extended --k 5 --all-configs
python experiment.py --dataset extended --statistics
python experiment.py --dataset extended --grid-search
python experiment.py --dataset extended --export results/
python experiment.py --benchmark
python experiment.py --config experiments/configs/extended.json
python experiment.py --dataset extended --k1 1.2 --b 0.5 --seed 42
python -m experiments.benchmark_service
~~~

Все маски включены всегда. Флаг --all-configs принимается для явного указания режима. Запуск без параметров выводит прежний CSV, путь к артефактам идёт в stderr. Исходные результаты хранятся в tests/original.csv. Новые запуски не перезаписывают закреплённые результаты. Запустите python experiment.py --config runs/ID/config.json, подставив путь к сохранённому прогону. Проверьте checksum и версии. В первом выпуске commit был null. В новом при отсутствии HEAD записана база SOURCE_REVISION и хеш кода. При запуске в клоне Git оно заполняется.

В каталоге runs/ID находятся summary.csv, per_query.csv, interactions.csv, effects.csv, algorithms.csv, statistics.json, benchmark.json, config.json, report.md и report.json. Дополнительно создаются grid.csv при подборе и frozen.json при --freeze. Только отдельный запуск --evaluate-test по плану создаёт test.json в новом каталоге. Поля per, curves, categories, paths, errors, extras содержат подробные срезы и альтернативные обработки. Варианты extras сравниваются со своей базовой маской. Не выбирайте по ним новую модель на test.

Для обновления интерфейса сохраните резервную копию results/имя, замените содержимое каталогом полного прогона с K=5 и перезапустите сервер. Для extended используйте готовый конфиг. Для original отключите сетку. Время и даты между запусками отличаются.

## Производительность

Таймер perf_counter. Время первого прохода в first_ms, среднее прогретого в ms. При --benchmark пять повторных проходов, p99 только со 100 измерений. Леммы и токены могут быть в памяти от предыдущих масок, поэтому первый проход не равен старту нового процесса. peak_rss_native — максимум процесса в КиБ на Linux, на Windows без resource будет null. Отдельный скрипт benchmark_service измеряет создание сервиса после импорта, первый вызов и медиану 1000 повторов на «вершины графа», маска 11. Для сравнения запустите этот же скрипт на исходном коде cb3728f. Вывод в мс.
