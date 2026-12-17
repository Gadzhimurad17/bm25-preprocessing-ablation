export function charts(node, r, m, page, held) {
  node.innerHTML = "";
  const names = r.rows.map((x) => "Маска " + x.mask);
  const palette = ["#2563eb", "#059669", "#c46b15"];
  function plot(title, description, svg, height, width = 510) {
    const el = document.createElement("section");
    el.innerHTML =
      "<h2>" +
      title +
      '</h2><figure><svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="' +
      title +
      '" viewBox="0 0 ' +
      width +
      " " +
      height +
      '">' +
      svg +
      "</svg></figure><p>" +
      description +
      "</p><button>Скачать SVG</button>";
    node.append(el);
    const alt = document.createElement("details");
    alt.innerHTML = "<summary>Текстовые данные</summary>";
    for (const item of el.querySelectorAll("svg title")) {
      const line = document.createElement("p");
      line.textContent = item.textContent;
      alt.append(line);
    }
    el.append(alt);
    el.querySelector("button").onclick = () => {
      const cloned = el.querySelector("svg").cloneNode(true);
      cloned.setAttribute("style", "background:white;font:13px sans-serif");
      const link = document.createElement("a");
      link.href = URL.createObjectURL(
        new Blob([cloned.outerHTML], { type: "image/svg+xml" }),
      );
      link.download = title + ".svg";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    };
  }
  const text = (x, y, t) =>
    '<text x="' + x + '" y="' + y + '">' + t + "</text>";
  const rect = (x, y, w, h, color, t) =>
    '<rect x="' +
    x +
    '" y="' +
    y +
    '" width="' +
    w +
    '" height="' +
    h +
    '" rx="3" fill="' +
    color +
    '"><title>' +
    t +
    "</title></rect>";
  function bars(title, labels, values, desc, series = [m], ci = null) {
    const grouped = series.length > 1;
    const vals = values.flat();
    const lo = Math.min(0, ...vals, ...(ci?.flat() || [])),
      hi = Math.max(0.001, ...vals, ...(ci?.flat() || []));
    const scale = (x) => 150 + (270 * (x - lo)) / (hi - lo);
    const step = grouped ? 38 : 27;
    let svg =
      text(3, 17, "Категория") +
      text(150, 17, lo.toFixed(3)) +
      text(383, 17, hi.toFixed(3));
    labels.forEach((label, i) => {
      const y = 35 + i * step;
      svg += text(3, y + 11, label);
      const row = grouped ? values[i] : [values[i]];
      row.forEach((v, j) => {
        const start = scale(Math.min(0, v));
        svg += rect(
          start,
          y + j * 10,
          Math.abs(scale(v) - scale(0)),
          grouped ? 8 : 14,
          v < 0 ? "#dc2626" : palette[j],
          label + " · " + series[j] + " " + v,
        );
        if (!grouped) svg += text(432, y + 12, v.toFixed(4));
      });
      if (ci)
        svg +=
          '<line x1="' +
          scale(ci[i][0]) +
          '" x2="' +
          scale(ci[i][1]) +
          '" y1="' +
          (y + 7) +
          '" y2="' +
          (y + 7) +
          '" stroke="#f59e0b" stroke-width="4"><title>' +
          ci[i].join(" … ") +
          "</title></line>";
    });
    const end = step * labels.length + 43;
    series.forEach(
      (s, i) =>
        (svg +=
          rect(i * 144 + 4, end, 12, 12, palette[i], s) +
          text(i * 144 + 22, end + 11, s)),
    );
    plot(title, desc, svg, end + 25);
  }
  const effects = r.effects.filter((e) => e.metric === m);
  const byMask = r.rows.map((x) => x[m]);
  if (page === 0 || page === 4)
    bars(
      "Качество · " + m + "@" + r.k,
      names,
      byMask,
      "Длина полосы показывает среднее по запросам. Больше — лучше.",
    );
  if (page === 0 || page === 5)
    bars(
      "Средний эффект · " + m,
      effects.map((e) => e.name),
      effects.map((e) => e.mean),
      "Красным отмечены потери. Каждый фактор усреднён по восьми парам.",
    );
  if (page === 4) {
    const keys = [...new Set([m, "nDCG", "MRR", "Recall"])].slice(0, 3);
    bars(
      "Метрики по маскам",
      names,
      r.rows.map((x) => keys.map((k) => x[k])),
      "Значения @" + r.k + ". Легенда под диаграммой.",
      keys,
    );
    const vals = r.per[r.best].map((x) => x[m]);
    bars(
      "Распределение · " + m,
      ["0", "(0, 0.25]", "(0.25, 0.5]", "(0.5, 0.75]", "(0.75, 1]"],
      [0, 1, 2, 3, 4].map(
        (i) => vals.filter((x) => Math.ceil(x * 4) === i).length,
      ),
      "Число запросов в каждом интервале для лидера.",
      ["Запросы"],
    );
    const change = r.per.map((p) => p.map((x, i) => x[m] - r.per[0][i][m]));
    bars(
      "Изменения · " + m,
      names,
      change.map((v) => [
        v.filter((x) => x > 1e-12).length,
        v.filter((x) => Math.abs(x) <= 1e-12).length,
        v.filter((x) => x < -1e-12).length,
      ]),
      "Число запросов относительно маски 0.",
      ["Лучше", "Так же", "Хуже"],
    );
    const ks = Object.keys(r.curves[0]);
    bars(
      "Глубина выдачи",
      ks.map((k) => "K = " + k),
      ks.map((k) => [0, r.best].map((i) => r.curves[i][k][m])),
      "Изменение " + m + " при увеличении глубины выдачи.",
      ["База", "Лидер"],
    );
    let svg = text(3, 18, m + " @" + r.k) + text(300, 248, "Время поиска, мс");
    const limit = Math.max(...r.rows.map((x) => x.ms));
    for (let j = 0; j <= 4; j++)
      svg +=
        text(8, 215 - j * 44, j / 4) +
        text(55 + j * 99, 233, ((j * limit) / 4).toFixed(3));
    r.rows.forEach((x) => {
      svg +=
        '<circle cx="' +
        (60 + (396 * x.ms) / limit) +
        '" cy="' +
        (210 - 176 * x[m]) +
        '" r="6" fill="#2563eb" opacity=".78"><title>Маска ' +
        x.mask +
        " · " +
        x.ms +
        " мс · " +
        x[m] +
        "</title></circle>";
    });
    plot(
      "Качество и время",
      "Каждая точка — маска. Выше и левее означает лучше и быстрее. Время зависит от нагрузки.",
      svg,
      260,
    );
  }
  function interval(i, j) {
    const item = r.interactions.find(
      (z) =>
        z.metric === m &&
        z.name ===
          [effects[Math.min(i, j)].name, effects[Math.max(i, j)].name].join(
            " × ",
          ),
    );
    return item?.ci
      ? " · 95% " + item.ci.join(" … ")
      : " · интервал в разделе устойчивости для nDCG";
  }
  function heat(title, ys, xs, value, desc) {
    let svg = "";
    xs.forEach((x, j) => (svg += text(107 + j * 81, 18, x)));
    ys.forEach((y, i) => {
      svg += text(4, 52 + i * 39, y);
      xs.forEach((x, j) => {
        const v = value(i, j);
        if (v == null) return;
        svg +=
          rect(
            99 + 81 * j,
            29 + i * 39,
            77,
            34,
            v < 0 ? "#b91c1c" : "#1d4ed8",
            x + " × " + y + " " + v + (page === 5 ? interval(i, j) : ""),
          ).replace(
            " rx",
            ' opacity="' +
              (0.09 + 0.38 * Math.min(1, Math.abs(v) * (page === 5 ? 10 : 1))) +
              '" rx',
          ) + text(107 + 81 * j, 51 + 39 * i, v.toFixed(4));
      });
    });
    plot(title, desc, svg, 36 + ys.length * 39);
  }
  if (page === 5) {
    const key = ["Регистр", "Леммы", "Стоп-слова", "Токены"];
    heat(
      "Взаимодействия · " + m,
      key,
      key,
      (i, j) =>
        i === j
          ? null
          : r.interactions.find(
              (t) =>
                t.metric === m &&
                t.name ===
                  [
                    effects[Math.min(i, j)].name,
                    effects[Math.max(i, j)].name,
                  ].join(" × "),
            ).mean,
      "Синий — усиление, красный — ослабление. Контраст разностей без деления на два.",
    );
    if (effects[0].ci)
      bars(
        "Интервалы 95%",
        effects.map((e) => e.name),
        effects.map((e) => e.mean),
        "Золотой отрезок — парный бутстреп для среднего эффекта.",
        [m],
        effects.map((e) => e.ci),
      );
  }
  if (page === 11) {
    const pairs = Object.entries(held.data.scores).filter(([, x]) =>
      held.dev(x),
    );
    if (pairs.length)
      bars(
        "nDCG@" + r.k,
        pairs.map(([key]) => held.labels[key]),
        pairs.map(([, x]) => [held.dev(x).nDCG, x.nDCG]),
        "Одни настройки, разные запросы.",
        ["Разработка", "Итог"],
      );
  }
  if (page === 7) {
    const vals = r.grid.filter((x) => x.mask === r.best);
    const ys = [...new Set(vals.map((v) => v.k1))],
      xs = [...new Set(vals.map((v) => v.b))];
    heat(
      "k₁ × b · " + m,
      ys.map((v) => "k₁ " + v),
      xs.map((x) => "b " + x),
      (i, j) => vals.find((v) => v.k1 === ys[i] && v.b === xs[j])[m],
      "Выборка разработки, маска " +
        r.best +
        ". Чем темнее ячейка, тем выше значение.",
    );
  }
}
