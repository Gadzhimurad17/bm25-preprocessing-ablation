import { charts } from "./charts.js";
const $ = (s) => document.querySelector(s);
const esc = (v) =>
  String(v ?? "—").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const f = (x) => (typeof x === "number" ? x.toFixed(4) : esc(x));
const names = [
  "Обзор",
  "Поисковая лаборатория",
  "Предобработка текста",
  "Сравнение конфигураций",
  "Результаты эксперимента",
  "Влияние факторов",
  "Анализ ошибок",
  "Параметры BM25",
  "Датасет",
  "Методология",
];
const icons = [
  "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  "M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0M16 16l6 6",
  "M4 7V4h16v3M12 4v16M8 20h8",
  "M3 4h7v16H3z M14 4h7v16h-7z",
  "M4 20V9M12 20V3M20 20V13",
  "M2 18l6-7 5 4 8-11",
  "M12 3L2 21h20zM12 10v5m0 2v1",
  "M3 6h18M3 17h18M9 3v6M15 14v6",
  "M3 4h18v16H3z M3 10h18M3 15h18M10 4v16",
  "M5 3h14v18H5z M8 8h8M8 12h8M8 16h5",
];
const factors = ["Регистр", "Леммы", "Стоп-слова", "Токенизация"];
const metrics = ["nDCG", "MRR", "Recall", "Precision", "MAP", "F1", "HitRate"];
const panel = $("#panel");
let r,
  page = 0,
  metric = "nDCG",
  mask = 11,
  q = "",
  ticket = 0;
const opt = (v, t = v, selected = false) =>
  '<option value="' +
  esc(v) +
  '" ' +
  (selected ? "selected" : "") +
  ">" +
  esc(t) +
  "</option>";
const table = (heads, rows) =>
  "<table><thead><tr>" +
  heads.map((h) => "<th>" + h + "</th>").join("") +
  "</tr></thead><tbody>" +
  rows
    .map(
      (row) => "<tr>" + row.map((v) => "<td>" + v + "</td>").join("") + "</tr>",
    )
    .join("") +
  "</tbody></table>";
const pill = (x) => '<span class="tag">' + esc(x) + "</span>";
const btn = (label, attr) => "<button " + attr + ">" + esc(label) + "</button>";
const delta = (x) =>
  '<span class="' +
  (x < 0 ? "down" : "up") +
  '">' +
  (x > 0 ? "+" : "") +
  f(x) +
  "</span>";
const chips = (words) => words.map(pill).join(" ") || "—";
const box = (title, body) =>
  "<section><h2>" + title + "</h2>" + body + "</section>";
async function request(path, data) {
  const res = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const result = await res.json();
  if (!res.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "Проверьте запрос и параметры",
    );
  return result;
}
const err = (e) => ($("#status").textContent = e.message);
$("nav").innerHTML = names
  .map(
    (n, i) =>
      '<button data-page="' +
      i +
      '"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="' +
      icons[i] +
      '"/></svg>' +
      n +
      "</button>",
  )
  .join("");
$("#theme").onclick = () => document.body.classList.toggle("dark");
$("nav").onclick = (e) => {
  const b = e.target.closest("button");
  if (b && r) show(+b.dataset.page);
};
async function load() {
  const t = ++ticket;
  r = null;
  panel.innerHTML = "";
  $("#status").textContent = "Загрузка…";
  const data = await request("experiments/" + $("#dataset").value);
  if (t !== ticket) return;
  r = data;
  mask = r.best;
  q = r.dataset === "original" ? "вершины графа" : r.queries[0].text;
  show(page);
}
$("#dataset").onchange = () => load().catch(err);
function show(i) {
  ticket++;
  page = i;
  $("#status").textContent = "";
  $("h1").textContent = names[i];
  document
    .querySelectorAll("nav button")
    .forEach((b, j) => b.classList.toggle("active", j === i));
  if (i >= 1 && i <= 3) return lab();
  const top = r.rows[r.best],
    factor = r.effects.slice(0, 4).sort((a, b) => b.mean - a.mean)[0];
  const info =
    '<div class="row">' +
    chips([
      r.count + " док.",
      r.queries.length + " запросов",
      r.rows.length + " масок",
      r.split === "original" ? "Исходная" : "Разработка",
      new Date(r.date).toLocaleDateString("ru"),
    ]) +
    "</div>";
  const cards = [
    ...metrics
      .slice(0, 3)
      .map((m) => [
        "Лучший " + m + "@5",
        f(Math.max(...r.rows.map((x) => x[m]))),
      ]),
    ["Прирост nDCG@5", delta(top.delta)],
    ["Главный фактор", esc(factor.name)],
    ["Поиск · маска " + r.best, f(top.ms) + " мс"],
  ];
  const method = box(
    "Как читать результаты",
    "<p>Сравниваем 16 масок при k₁ = " +
      r.k1 +
      " и b = " +
      r.b +
      ". Маска " +
      r.best +
      " лидирует по nDCG@5 на " +
      (r.split === "original" ? "исходных запросах" : "выборке разработки") +
      ". Наибольший средний вклад даёт фактор «" +
      esc(factor.name) +
      "» (" +
      delta(factor.mean) +
      ").</p>Коллекция учебная. Результаты зависят от разметки и пунктуации. Баллы разных индексов напрямую несопоставимы.",
  );
  const plots =
    '<div class="row"><label>Метрика диаграмм <select id="metric">' +
    metrics.map((m) => opt(m, m, m === metric)).join("") +
    '</select></label></div><div id="charts" class="grid"></div>';
  if (i === 0)
    panel.innerHTML =
      info +
      '<div class="grid cards">' +
      cards
        .map(
          ([n, v]) =>
            "<article><small>" + n + "</small><b>" + v + "</b></article>",
        )
        .join("") +
      "</div>" +
      plots +
      method;
  if (i === 4)
    panel.innerHTML =
      box(
        "Сравнение 16 масок",
        '<div class="row"><input id="filter" placeholder="Маска или фактор" aria-label="Фильтр"><a href="/api/experiments/' +
          r.dataset +
          '/export">Скачать CSV</a></div><div id="rows"></div>',
      ) +
      plots +
      box(
        "Методы при маске 11",
        table(
          ["Метод", ...metrics, "мс"],
          r.algorithms.map((a) => [
            a.algorithm,
            ...metrics.map((m) => f(a[m])),
            f(a.ms),
          ]),
        ),
      );
  if (i === 5)
    panel.innerHTML =
      plots +
      box(
        "Порядок включения и отключения · nDCG@5",
        r.paths
          .map(
            (path, j) =>
              "<p>" +
              (j === 2 ? "Отключение по одному от 15" : "Добавление") +
              "</p>" +
              path
                .map((v) => pill(v + " · " + f(r.rows[v].nDCG)))
                .join(j === 2 ? " " : " → "),
          )
          .join("<hr>"),
      ) +
      box(
        "Эффект по типам запросов · nDCG@5",
        table(
          ["Тип", "База", "Лидер", "Δ"],
          Object.entries(r.categories.query_type).map(([t, a]) => [
            esc(t),
            f(a[0].nDCG),
            f(a[r.best].nDCG),
            delta(a[r.best].nDCG - a[0].nDCG),
          ]),
        ),
      );
  if (i === 6)
    panel.innerHTML = box(
      "Маска 0 → " + r.best + " · от потерь к улучшениям",
      "<p>Метки факторов сравнивают соседние маски при остальных настройках лидера. Это наблюдения, причины требуют проверки.</p>" +
        r.errors
          .map(
            (e) =>
              "<details><summary>" +
              delta(e.delta.nDCG) +
              " · " +
              esc(e.query) +
              "</summary>" +
              chips(e.flags) +
              "<p>Ожидаемые ID и оценки " +
              esc(JSON.stringify(e.labels)) +
              "</p>" +
              ["A", "B"]
                .map(
                  (x) =>
                    "<p>" +
                    x +
                    " · " +
                    chips(e[x].tokens) +
                    "</p>" +
                    table(
                      ["Ранг", "ID", "Балл"],
                      e[x].top.map(([id, v], n) => [n + 1, esc(id), f(v)]),
                    ),
                )
                .join("") +
              btn("Открыть сравнение", 'data-query="' + esc(e.query) + '"') +
              "</details>",
          )
          .join(""),
    );
  if (i === 7)
    panel.innerHTML =
      (r.grid.length
        ? plots
        : box(
            "Подбор отключён",
            "У исходного корпуса нет выборки разработки. Выберите расширенную коллекцию.",
          )) + method;
  if (i === 8)
    panel.innerHTML =
      info +
      box(
        "Запросы и разметка",
        "<p>Показана рабочая выборка. Разметка учебная. Полные данные и отложенные запросы находятся в data/.</p>" +
          table(
            ["Запрос", "Тема", "Тип", "Сложность", "Группа"],
            r.queries.map((x) => [
              btn(x.text, 'data-query="' + esc(x.text) + '"'),
              ...["category", "query_type", "difficulty", "group"].map((k) =>
                esc(x[k]),
              ),
            ]),
          ),
      );
  if (i === 9)
    panel.innerHTML =
      method +
      box(
        "Протокол",
        "Биты 1, 2, 4, 8 отвечают за регистр, леммы, удаление стоп-слов и токенизацию. Порядок выполнения — 8 → 1 → 4 → 2. Выбор модели выполняется до оценки на отложенных запросах. На исходном наборе сравнение описательное.",
      ) +
      box(
        "Оценка",
        "nDCG учитывает порядок и степень релевантности. MRR — обратную позицию первого ответа, Recall — охват, Precision — точность. Интервалы получены парным бутстрепом. Единица выборки — группа запросов. Порог для бинарных метрик — 1.",
      );
  if (i === 0 && r.heldout) {
    const labels = {
      base: "База",
      preprocessing: "Предобработка",
      fixed_11: "Маска 11",
      tuning_11: "Параметры при 11",
      joint: "Совместный выбор",
    };
    panel.insertAdjacentHTML(
      "beforeend",
      box(
        "Отложенная выборка · " + r.heldout.count + " запросов",
        table(
          ["Проверка", "Маска", "k₁", "b", "nDCG@5", "MRR@5", "Recall@5"],
          Object.entries(r.heldout.scores).map(([key, x]) => [
            esc(labels[key] || key),
            x.mask,
            x.k1,
            x.b,
            f(x.nDCG),
            f(x.MRR),
            f(x.Recall),
          ]),
        ),
      ),
    );
  }
  if ($("#metric")) {
    const draw = () => charts($("#charts"), r, metric, i);
    $("#metric").onchange = (e) => {
      metric = e.target.value;
      draw();
    };
    draw();
  }
  if (i === 4) results();
  panel.querySelectorAll("[data-query]").forEach(
    (b) =>
      (b.onclick = () => {
        q = b.dataset.query;
        mask = r.best;
        show(3);
      }),
  );
}
function results() {
  let sort = "nDCG",
    dir = -1;
  const keys = ["mask", ...factors, ...metrics, "delta", "ms"];
  const value = (x, k) =>
    factors.includes(k) ? Number(!!(x.mask & (1 << factors.indexOf(k)))) : x[k];
  function draw() {
    const entries = r.rows
      .filter((x) =>
        (x.mask + " " + factors.filter((k) => value(x, k)).join(" "))
          .toLowerCase()
          .includes($("#filter").value.toLowerCase()),
      )
      .sort((a, b) => dir * (value(a, sort) - value(b, sort)));
    $("#rows").innerHTML = table(
      keys.map((k) =>
        btn(
          { mask: "Маска", delta: "Δ", ms: "мс" }[k] || k,
          'data-sort="' + k + '"',
        ),
      ),
      entries.map((x) =>
        keys.map((k) =>
          k === "mask"
            ? btn(x.mask, 'data-mask="' + x.mask + '"')
            : factors.includes(k)
              ? value(x, k)
                ? "Да"
                : "—"
              : '<span title="' + x[k] + '">' + f(x[k]) + "</span>",
        ),
      ),
    );
    panel.querySelectorAll("[data-sort]").forEach(
      (b) =>
        (b.onclick = () => {
          dir = b.dataset.sort === sort ? -dir : -1;
          sort = b.dataset.sort;
          draw();
        }),
    );
    panel.querySelectorAll("[data-mask]").forEach((b) => {
      const row = b.closest("tr");
      row.classList.toggle("best", +b.dataset.mask === r.best);
      row.onclick = () => {
        mask = +b.dataset.mask;
        show(1);
      };
    });
  }
  $("#filter").oninput = draw;
  draw();
}
function controls(id, m) {
  const presets = [
    [0, "Без предобработки"],
    [15, "Все операции"],
    [11, "Все операции, кроме удаления стоп-слов"],
    [2, "Только леммы"],
    [1, "Только регистр"],
    [8, "Только токенизация"],
    [r.best, "Лидер выборки"],
  ];
  return (
    '<section id="' +
    id +
    '"><h2>' +
    (page === 3 ? id : "Настройки") +
    '</h2><select aria-label="Набор настроек" class="preset">' +
    presets.map(([v, t]) => opt(v, t, v === m)).join("") +
    opt(-1, "Вручную", !presets.some(([v]) => v === m)) +
    '</select><div class="row">' +
    factors
      .map(
        (n, i) =>
          '<label><input type="checkbox" class="bit" ' +
          (m & (1 << i) ? "checked" : "") +
          ">" +
          n +
          "</label>",
      )
      .join("") +
    '</div><div class="row"><select aria-label="Метод" class="algorithm">' +
    ["BM25", "TF-IDF", "Boolean"]
      .map((x) => opt(x, x === "Boolean" ? "Булев поиск" : x))
      .join("") +
    '</select><label>k₁ <input class="k1" type="number" min=".01" max="10" step="any" value="1.5"></label><label>b <input class="b" type="number" min="0" max="1" step="any" value=".75"></label></div><details><summary>Дополнительные операции</summary><div class="row"><select class="tokenizer" aria-label="Токенизация">' +
    opt("", "По маске") +
    opt("tech", "Технические термины") +
    opt("hyphen", "С дефисами") +
    "</select>" +
    [
      ["normalize_yo", "ё → е"],
      ["after", "Стоп-слова после лемм"],
      ["extended", "Расширенный стоп-лист"],
      ["stemming", "Стемминг вместо лемм"],
    ]
      .map(
        ([k, n]) =>
          '<label><input class="' + k + '" type="checkbox">' + n + "</label>",
      )
      .join("") +
    '<input aria-label="Свои стоп-слова" class="custom" placeholder="Стоп-слова через пробел"></div></details></section>'
  );
}
function read(id) {
  const root = $("#" + id),
    find = (c) => root.querySelector("." + c);
  const p = {
    dataset: r.dataset,
    q,
    k: +$("#k").value,
    mask: [...root.querySelectorAll(".bit")].reduce(
      (v, c, j) => v + (c.checked ? 1 << j : 0),
      0,
    ),
    algorithm: find("algorithm").value,
    k1: +find("k1").value,
    b: +find("b").value,
    custom: find("custom").value,
    tokenizer: find("tokenizer").value || null,
  };
  for (const key of ["after", "extended", "normalize_yo", "stemming"])
    p[key] = find(key).checked;
  if (p.stemming) p.mask &= 13;
  return p;
}
function renderHit(h, i, algo) {
  const chars = Array.from(h.text);
  let from = 0,
    text = "";
  for (const [a, b] of h.spans) {
    text +=
      esc(chars.slice(from, a).join("")) +
      "<mark>" +
      esc(chars.slice(a, b).join("")) +
      "</mark>";
    from = b;
  }
  text += esc(chars.slice(from).join(""));
  const x = h.explain;
  return (
    '<article class="hit"><small>№ ' +
    (i + 1) +
    " · " +
    esc(h.id) +
    " · " +
    algo +
    " " +
    f(h.score) +
    (h.grade === null ? "" : " · Релевантность " + h.grade) +
    "</small><h3>" +
    esc(h.title) +
    "</h3>" +
    text +
    "<details><summary>Почему найден этот документ?</summary>" +
    (algo === "BM25"
      ? "<p>Длина " +
        x.length +
        " · средняя " +
        f(x.avg) +
        " · нормировка " +
        f(x.norm) +
        "</p>"
      : "") +
    table(
      ["Термин", "TF", "DF", ...(algo === "Boolean" ? [] : ["IDF"]), "Вклад"],
      x.terms.map((t) => [
        esc(t.term),
        t.tf,
        t.df,
        ...(algo === "Boolean" ? [] : [f(t.idf)]),
        f(t.value),
      ]),
    ) +
    "Σ = " +
    x.score +
    "</details></article>"
  );
}
function ranking(data, p) {
  return (
    "<div><p>" +
    chips(data.tokens) +
    " · " +
    f(data.ms) +
    " мс</p>" +
    (data.metrics
      ? "<p>" +
        metrics
          .slice(0, 4)
          .map((m) => m + "@" + p.k + " " + f(data.metrics[m]))
          .join(" · ") +
        "</p>"
      : "<p>Запрос без разметки</p>") +
    (data.results.map((h, i) => renderHit(h, i, p.algorithm)).join("") ||
      "Нет совпадений") +
    "</div>"
  );
}
function positions(a, b) {
  const ids = (x) => x.results.map((h) => h.id);
  return box(
    "Изменение позиций",
    table(
      ["ID", "A", "B", "Сдвиг", "Оценка"],
      [...new Set([...ids(a), ...ids(b)])].map((id) => {
        const x = ids(a).indexOf(id) + 1,
          y = ids(b).indexOf(id) + 1;
        return [
          esc(id),
          x || "—",
          y || "—",
          !x
            ? '<span class="up">Новый</span>'
            : !y
              ? '<span class="down">Выбыл</span>'
              : x === y
                ? "Без изменений"
                : delta(x - y),
          [...a.results, ...b.results].find((h) => h.id === id).grade ?? "—",
        ];
      }),
    ),
  );
}
function lab() {
  panel.innerHTML =
    '<form><div class="row"><input id="q" aria-label="Запрос" required maxlength="300" value="' +
    esc(q) +
    '"><select id="k" aria-label="Количество результатов">' +
    [1, 3, 5, 10, 20].map((x) => opt(x, "Топ " + x, x === 5)).join("") +
    '</select><button class="primary">' +
    (page === 2 ? "Разобрать" : page === 3 ? "Сравнить" : "Найти") +
    '</button></div></form><div class="row">' +
    r.queries
      .slice(0, 4)
      .map((x) => btn(x.text, 'class="example"'))
      .join("") +
    btn("Сбросить", 'id="reset"') +
    (page === 3 ? btn("Поменять A и B", 'id="swap"') : "") +
    '</div><div id="controls" class="' +
    (page === 3 ? "grid" : "") +
    '">' +
    (page === 3 ? controls("A", 0) : "") +
    controls("B", mask) +
    '</div><div id="out"></div>';
  for (const root of document.querySelectorAll("#controls section")) {
    const preset = root.querySelector(".preset"),
      bits = root.querySelectorAll(".bit");
    preset.onchange = () => {
      if (+preset.value >= 0) {
        bits.forEach((b, i) => (b.checked = !!(+preset.value & (1 << i))));
        root.querySelector(".tokenizer").value = "";
        root.querySelectorAll("details input").forEach((x) => {
          x.checked = false;
          if (x.type === "text") x.value = "";
        });
      }
    };
    bits.forEach((b) => (b.onchange = () => (preset.value = -1)));
  }
  async function run() {
    const t = ++ticket;
    q = $("#q").value.trim();
    $("#out").innerHTML = "";
    $("#status").textContent = "";
    const b = read("B"),
      a = page === 3 ? read("A") : null;
    try {
      const data = await request(
        page === 2 ? "preprocess" : a ? "compare" : "explain",
        a ? { a, b } : b,
      );
      if (t !== ticket) return;
      if (page === 2) {
        const s = data.steps;
        $("#out").innerHTML = box(
          "Этапы обработки",
          "<p>" +
            esc(s["исходный"]) +
            "</p>" +
            Object.keys(s)
              .filter((key) => !["исходный", "spans"].includes(key))
              .map(
                (x) =>
                  "<p>" +
                  (x === "tokens" ? "Итоговые токены" : x) +
                  " · " +
                  chips(s[x]) +
                  "</p>",
              )
              .join("") +
            "<h3>Морфологический разбор</h3>" +
            Object.entries(data.alternatives)
              .map(
                ([w, items]) =>
                  "<details><summary>" +
                  esc(w) +
                  " → " +
                  esc(items[0]?.word) +
                  "</summary>" +
                  table(
                    ["Лемма", "Признаки", "Вес"],
                    items.map((y) => [esc(y.word), esc(y.tag), f(y.score)]),
                  ) +
                  "</details>",
              )
              .join(""),
        );
      } else
        $("#out").innerHTML = a
          ? positions(...data) +
            '<div class="grid">' +
            ranking(data[0], a) +
            ranking(data[1], b) +
            "</div>"
          : ranking(data, b);
    } catch (e) {
      if (t === ticket) err(e);
    }
  }
  $("form").onsubmit = (e) => {
    e.preventDefault();
    run();
  };
  document.querySelectorAll(".example").forEach(
    (btn) =>
      (btn.onclick = () => {
        $("#q").value = btn.textContent;
        run();
      }),
  );
  $("#reset").onclick = () => {
    mask = 11;
    show(page);
  };
  if ($("#swap"))
    $("#swap").onclick = () => {
      const a = $("#A"),
        b = $("#B");
      a.id = "B";
      b.id = "A";
      a.querySelector("h2").textContent = "B";
      b.querySelector("h2").textContent = "A";
      $("#controls").prepend(b);
      run();
    };
  $("#controls").onchange = run;
  $("#k").onchange = run;
  run();
}
load().catch(err);
