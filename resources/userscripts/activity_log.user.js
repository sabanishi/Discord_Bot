// Scrapbox標準UserScriptへ貼り付ける。

(() => {
  "use strict";

  const KEY = "__activityLogTooltip";
  const PAGE_TITLE = "活動ログ";
  const RECORD_PATTERN = /^\s(\d{4}-\d{2}-\d{2})\t(\d+)\t(\d+)$/;
  const WEEKDAYS = "日月火水木金土";
  const DAY_MS = 24 * 60 * 60 * 1000;

  // app/activity_log/charts.pyの配置と同じ値にする
  const IMAGE_WIDTH = 1800;
  const YEAR_IMAGE_HEIGHT = 375;
  const GRID_LEFT = 94;
  const GRID_TOP = 100;
  const CELL_SIZE = 31;
  const CELL_MARGIN = 0.1;
  const LINE_IMAGE_HEIGHT = 450;
  const PLOT_LEFT = 94;
  const PLOT_RIGHT = 1780;
  const PLOT_INSET = 50;
  const PLOT_TOP = 20;
  const PLOT_BOTTOM = 400;
  const PLOT_HEADROOM = 1.1;
  const RECENT_DAYS = 90;

  const TOOLTIP_GAP = 6;

  window[KEY]?.destroy();

  const tooltip = document.createElement("div");
  tooltip.setAttribute("role", "tooltip");
  Object.assign(tooltip.style, {
    display: "none",
    position: "fixed",
    zIndex: "10001",
    padding: "4px 8px",
    borderRadius: "6px",
    background: "#25292e",
    color: "#ffffff",
    fontSize: "12px",
    lineHeight: "1.5",
    textAlign: "center",
    whiteSpace: "pre",
    pointerEvents: "none",
  });
  document.body.appendChild(tooltip);

  const hide = () => {
    tooltip.style.display = "none";
  };

  // 見出しの直後から空行までに並ぶ画像を返す
  const findImages = (lines, heading) => {
    const start = lines.findIndex((line) => line.text === `[* ${heading}]`) + 1;
    if (start === 0) return [];
    const end = lines.findIndex((line, index) => index >= start && line.text === "");
    return lines
      .slice(start, end)
      .map(({ id }) => document.getElementById(`L${id}`)?.querySelector("img") ?? null);
  };

  const readRecords = (lines) =>
    lines
      .map(({ text }) => RECORD_PATTERN.exec(text))
      .filter((match) => match !== null)
      .map(([, day, updatedLines, addedPages]) => ({
        time: Date.parse(day),
        updatedLines: Number(updatedLines),
        addedPages: Number(addedPages),
      }))
      .sort((a, b) => a.time - b.time);

  const formatMonth = (time) => {
    const date = new Date(time);
    return `${date.getUTCFullYear()}年${date.getUTCMonth() + 1}月`;
  };

  const formatDay = (time) => {
    const date = new Date(time);
    return `${formatMonth(time)}${date.getUTCDate()}日（${WEEKDAYS[date.getUTCDay()]}）`;
  };

  const locateCell = (rect, clientX, clientY, records, imageIndex) => {
    const scaleX = rect.width / IMAGE_WIDTH;
    const scaleY = rect.height / YEAR_IMAGE_HEIGHT;
    const x = (clientX - rect.left) / scaleX;
    const y = (clientY - rect.top) / scaleY;
    const column = Math.floor((x - GRID_LEFT) / CELL_SIZE);
    const row = Math.floor((y - GRID_TOP) / CELL_SIZE);
    if (column < 0 || row < 0 || row > 6) return null;

    const insideX = (x - GRID_LEFT) / CELL_SIZE - column;
    const insideY = (y - GRID_TOP) / CELL_SIZE - row;
    if (Math.min(insideX, insideY, 1 - insideX, 1 - insideY) < CELL_MARGIN) return null;

    // 画像は新しい年から順に並んでいる
    const year = new Date(records.at(-1).time).getUTCFullYear() - imageIndex;
    const firstDay = Date.UTC(year, 0, 1);
    const offset = column * 7 + row - new Date(firstDay).getUTCDay();
    const time = firstDay + offset * DAY_MS;
    const record = records.find((candidate) => candidate.time === time);
    if (!record || new Date(time).getUTCFullYear() !== year) return null;
    return {
      text: `${formatDay(time)}\n更新 ${record.updatedLines}行`,
      center: rect.left + (GRID_LEFT + (column + 0.5) * CELL_SIZE) * scaleX,
      top: rect.top + (GRID_TOP + (row + CELL_MARGIN) * CELL_SIZE) * scaleY,
    };
  };

  const locatePoint = (rect, clientX, clientY, points, formatTime) => {
    const scaleX = rect.width / IMAGE_WIDTH;
    const scaleY = rect.height / LINE_IMAGE_HEIGHT;
    const x = (clientX - rect.left) / scaleX;
    const y = (clientY - rect.top) / scaleY;
    if (x < PLOT_LEFT || x > PLOT_RIGHT || y < PLOT_TOP || y > PLOT_BOTTOM) return null;

    const first = points[0].time;
    const period = points.at(-1).time - first;
    const firstX = PLOT_LEFT + PLOT_INSET;
    const lastX = PLOT_RIGHT - PLOT_INSET;
    const pointX = ({ time }) =>
      firstX + (lastX - firstX) * (period === 0 ? 0.5 : (time - first) / period);
    const nearest = points.reduce((best, point) =>
      Math.abs(pointX(point) - x) < Math.abs(pointX(best) - x) ? point : best,
    );
    const axisMax = Math.max(1, ...points.map(({ count }) => count)) * PLOT_HEADROOM;
    const pointY = PLOT_BOTTOM - (PLOT_BOTTOM - PLOT_TOP) * (nearest.count / axisMax);
    return {
      text: `${formatTime(nearest.time)}\n追加 ${nearest.count}ページ`,
      center: rect.left + pointX(nearest) * scaleX,
      top: rect.top + pointY * scaleY,
    };
  };

  const recentPoints = (records) =>
    records.slice(-RECENT_DAYS).map(({ time, addedPages }) => ({ time, count: addedPages }));

  const monthlyPoints = (records) => {
    const totals = new Map();
    for (const { time, addedPages } of records) {
      const date = new Date(time);
      const month = Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), 1);
      totals.set(month, (totals.get(month) ?? 0) + addedPages);
    }
    return [...totals].map(([time, count]) => ({ time, count }));
  };

  const CHARTS = [
    { heading: "更新行数", locate: locateCell },
    {
      heading: "追加ページ数（直近90日）",
      locate: (rect, x, y, records) => locatePoint(rect, x, y, recentPoints(records), formatDay),
    },
    {
      heading: "追加ページ数（全期間）",
      locate: (rect, x, y, records) =>
        locatePoint(rect, x, y, monthlyPoints(records), formatMonth),
    },
  ];

  const onMouseMove = ({ target, clientX, clientY }) => {
    if (scrapbox.Layout !== "page" || scrapbox.Page.title !== PAGE_TITLE) return hide();
    const lines = scrapbox.Page.lines ?? [];
    const chart = CHARTS.find(({ heading }) => findImages(lines, heading).includes(target));
    const records = chart ? readRecords(lines) : [];
    if (records.length === 0) return hide();

    const imageIndex = findImages(lines, chart.heading).indexOf(target);
    const rect = target.getBoundingClientRect();
    const found = chart.locate(rect, clientX, clientY, records, imageIndex);
    if (!found) return hide();

    tooltip.textContent = found.text;
    tooltip.style.display = "block";
    const maxLeft = document.documentElement.clientWidth - tooltip.offsetWidth;
    const left = Math.max(0, Math.min(found.center - tooltip.offsetWidth / 2, maxLeft));
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${found.top - tooltip.offsetHeight - TOOLTIP_GAP}px`;
  };

  document.addEventListener("mousemove", onMouseMove);
  document.addEventListener("mouseleave", hide);
  window.addEventListener("scroll", hide, true);

  window[KEY] = {
    destroy: () => {
      document.removeEventListener("mousemove", onMouseMove);
      document.removeEventListener("mouseleave", hide);
      window.removeEventListener("scroll", hide, true);
      tooltip.remove();
    },
  };
})();
