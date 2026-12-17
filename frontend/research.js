export function research(panel, data, dataset, api) {
  const { box, table, f, esc } = api;
  const code = {
    original: "O",
    extended: "A",
    extended_v2: "E",
    miracl_ru: "F",
  }[dataset];
  const r = data.studies[code];
  const studies = {
    O: "Исходная",
    A: "Карточки",
    B: "Без двоеточия",
    C: "Название в конце",
    D: "Перефразирование",
    E: "Новая",
    F: "MIRACL RU",
  };
  panel.innerHTML =
    "<p>Средние по development, для исходной коллекции — по всем запросам. MIRACL RU — отдельный сокращённый пул. Абсолютные значения разных коллекций несопоставимы.</p>";
  function plot(title, desc, rows, legend) {
    const v = rows.flatMap((x) => [x.v, x.lo ?? x.v, x.hi ?? x.v]);
    const min = Math.min(...v, 0),
      max = Math.max(...v, 0.0001);
    const xx = (a) => 207 + (300 * (a - min)) / (max - min);
    const line = (a, b, y, c) =>
      '<line stroke="' +
      c +
      '" stroke-width="3" x1="' +
      xx(a) +
      '" x2="' +
      xx(b) +
      '" y1="' +
      y +
      '" y2="' +
      y +
      '"/>';
    let svg =
      '<line x1="' +
      xx(0) +
      '" x2="' +
      xx(0) +
      '" y1="10" y2="' +
      (rows.length * 27 + 15) +
      '" stroke="#8896ab"/>';
    rows.forEach((x, i) => {
      const y = 24 + i * 27;
      const col = x.v < 0 ? "#dc524a" : "#477dea";
      svg +=
        "<g><title>" +
        esc(
          x.label +
            " · " +
            x.v +
            (x.lo == null ? "" : " [" + x.lo + ", " + x.hi + "]") +
            " " +
            (x.extra || ""),
        ) +
        '</title><text x="0" y="' +
        (y + 4) +
        '">' +
        esc(x.label) +
        "</text>" +
        (x.lo == null ? line(0, x.v, y, col) : line(x.lo, x.hi, y, col)) +
        '<circle cx="' +
        xx(x.v) +
        '" cy="' +
        y +
        '" r="5" fill="' +
        col +
        '"/><text x="525" y="' +
        (y + 4) +
        '">' +
        f(x.v) +
        (x.p != null ? " · pH " + f(x.p) : "") +
        "</text></g>";
    });
    const h = rows.length * 27 + 44;
    svg +=
      '<text x="207" y="' +
      (h - 5) +
      '">' +
      f(min) +
      '</text><text x="463" y="' +
      (h - 5) +
      '">' +
      f(max) +
      "</text>";
    panel.insertAdjacentHTML(
      "beforeend",
      box(
        title,
        "<p>" +
          esc(desc) +
          '</p><figure class="research"><svg role="img" aria-label="' +
          esc(title) +
          '" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 690 ' +
          h +
          '">' +
          svg +
          "</svg></figure><small>" +
          esc(legend) +
          "</small><details><summary>Точные значения</summary>" +
          table(
            ["Категория", "Значение", "Интервал / детали"],
            rows.map((x) => [
              esc(x.label),
              x.v,
              esc(x.extra ?? (x.lo != null ? [x.lo, x.hi].join(" … ") : "")),
            ]),
          ) +
          "</details><button>Экспорт SVG</button>",
      ),
    );
    const el = panel.lastElementChild;
    el.querySelector("button").onclick = () => {
      const a = document.createElement("a");
      a.download = title + ".svg";
      const img = el.querySelector("svg").cloneNode(true);
      img.setAttribute("style", "font:13px sans-serif;background:white");
      a.href = URL.createObjectURL(
        new Blob([img.outerHTML], { type: "image/svg+xml" }),
      );
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    };
  }
  const ci = (x) => ({
    label: x.name,
    v: x.mean,
    lo: x.ci[0],
    hi: x.ci[1],
    p: x.holm,
    extra: x.ci.join(" … ") + " · pH " + x.holm,
  });
  if (r)
    plot(
      "Главные эффекты · nDCG@5",
      "Точка — средняя разность. Полоса — 95% интервал. Вертикальная ось соответствует нулю.",
      r.effects.slice(0, 4).map(ci),
      "pH — двусторонний тест с поправкой Холма. Красным выделено снижение.",
    );
  plot(
    "Оформление и предобработка",
    "Один фактор за раз. A–D используют одинаковые запросы. D требует повторной проверки оценок.",
    Object.entries(data.studies).flatMap(([k, v]) =>
      v.effects
        .slice(0, 4)
        .map((x) => ({ label: studies[k] + " · " + x.name, v: x.mean })),
    ),
    "Изменение nDCG@5 при включении фактора",
  );
  if (!r) {
    panel.insertAdjacentHTML(
      "beforeend",
      "<p>Для демонстрационного импорта диагностический прогон не предусмотрен.</p>",
    );
    return;
  }
  const lex = r.lexical;
  plot(
    "Предел полноты · маска 11",
    "При одинаковых токенах ранг можно менять, но документ без пересечения в выдачу не попадёт.",
    lex.curves
      .filter((x) => x.threshold === 1)
      .flatMap((x) =>
        ["recall", "upper", "coverage"].map((k, i) => ({
          label: "K = " + x.k + " · " + ["Recall", "Предел", "Покрытие"][i],
          v: x[k],
        })),
      ),
    "Средняя доля известных положительных документов",
  );
  plot(
    "Потери поиска · маска 11",
    "Синонимы и ошибки разметки требуют ручной проверки. Показаны наблюдаемые категории.",
    Object.entries(lex.causes).map(([label, v]) => ({ label, v })),
    "Число пар запрос–документ при K = 5",
  );
  plot(
    "Стабильность выбора",
    "Пять повторов группового разбиения на пять частей. На равных результатах выбирается меньшая маска.",
    r.stability.methods.fold.masks.map((x) => ({
      label: "Маска " + x.mask + " · ранг " + x.rank.toFixed(2),
      v: x.win,
      extra: "SD валидации " + x.sd,
    })),
    "Доля побед на обучающей части. Разброс на валидации доступен в таблице.",
  );
  const audit = data.audit[dataset];
  if (audit)
    plot(
      "Разметка и структура",
      "Число положительных пар каждой степени. Неразмеченные пары не считаются экспертными нулями.",
      Object.entries(audit.grades)
        .filter(([k]) => +k > 0)
        .map(([k, x]) => ({
          label: "Оценка " + k,
          v: x.n,
          extra: "Доля с двоеточием после заголовка " + x.colon,
        })),
      "Пары во всей коллекции, включая структурный аудит отложенной части",
    );
  plot(
    "Длина запроса",
    "Единица анализа — запрос. Слова считаются по пробелам.",
    Object.entries(r.query_lengths).map(([k, v]) => ({
      label: k + " слов",
      v,
    })),
    "Средняя nDCG@5 маски 11",
  );
  plot(
    "Длина документа",
    "Единица анализа — положительная пара запрос–документ. Длина в словах.",
    Object.entries(lex.length).map(([k, x]) => ({
      label: (+k === 50 ? "50+" : k + "–" + (+k + 4)) + " · n=" + x.n,
      v: x.hit,
    })),
    "Доля попаданий в топ-5 маски 11",
  );
  plot(
    "Взаимодействия · nDCG@5",
    "Интервалы получены парным бутстрепом.",
    r.interactions.slice(0, 6).map(ci),
    "Контраст разностей. pH — тест с поправкой Холма.",
  );
}
