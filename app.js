const categoryLabels = {
  all: "今日の重要ニュース",
  ai: "AI",
  youtube: "YouTube",
  music: "音楽",
  realestate: "不動産",
  game: "ゲーム",
  anime: "アニメ",
};

let newsData = { items: [], suggestions: [] };
let currentCategory = "all";

const newsList = document.getElementById("newsList");
const newsCount = document.getElementById("newsCount");
const updatedDate = document.getElementById("updatedDate");
const sectionTitle = document.getElementById("sectionTitle");
const suggestionsList = document.getElementById("suggestionsList");
const themeToggle = document.getElementById("themeToggle");

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("ja-JP", {
    month: "numeric",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function getFilteredItems() {
  const items = [...newsData.items].sort((a, b) => Number(b.score) - Number(a.score));
  if (currentCategory === "all") return items;
  return items.filter((item) => item.category === currentCategory);
}

function renderSuggestions() {
  const suggestions = newsData.suggestions || [];

  if (!suggestions.length) {
    suggestionsList.innerHTML = `<p class="empty">今日の提案はまだありません。</p>`;
    return;
  }

  suggestionsList.innerHTML = suggestions
    .slice(0, 3)
    .map(
      (item) => `
        <a class="suggestion-item" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">
          <strong>${escapeHtml(item.title)}</strong>
          <span>${escapeHtml(item.reason)}</span>
        </a>
      `
    )
    .join("");
}

function renderNews() {
  const items = getFilteredItems();
  newsCount.textContent = `${items.length}件`;
  sectionTitle.textContent = categoryLabels[currentCategory] || "ニュース";

  if (!items.length) {
    newsList.innerHTML = `<p class="empty">このカテゴリのニュースはありません。</p>`;
    return;
  }

  newsList.innerHTML = items
    .map(
      (item) => `
        <article class="news-card">
          <div class="news-meta">
            <span class="stars" aria-label="重要度 ${escapeHtml(item.score)}">${escapeHtml(item.stars)}</span>
            <span class="category-pill">${escapeHtml(item.category_label)}</span>
            <span>${escapeHtml(item.source)}</span>
            <span>${escapeHtml(formatDate(item.published))}</span>
          </div>
          <h3>${escapeHtml(item.title)}</h3>
          <dl>
            <div>
              <dt>なぜ重要？</dt>
              <dd>${escapeHtml(item.why_important)}</dd>
            </div>
            <div>
              <dt>AI解説</dt>
              <dd>${escapeHtml(item.ai_commentary)}</dd>
            </div>
            <div>
              <dt>30秒要約</dt>
              <dd>${escapeHtml(item.summary_30s)}</dd>
            </div>
          </dl>
          <a class="read-link" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">元記事を読む</a>
        </article>
      `
    )
    .join("");
}

function setupTabs() {
  document.querySelectorAll(".tab").forEach((button) => {
    button.addEventListener("click", () => {
      currentCategory = button.dataset.category;
      document.querySelectorAll(".tab").forEach((tab) => tab.classList.remove("active"));
      button.classList.add("active");
      renderNews();
    });
  });
}

function setupTheme() {
  const savedTheme = localStorage.getItem("theme");
  if (savedTheme === "dark") {
    document.documentElement.dataset.theme = "dark";
    themeToggle.textContent = "☀";
  }

  themeToggle.addEventListener("click", () => {
    const isDark = document.documentElement.dataset.theme === "dark";
    document.documentElement.dataset.theme = isDark ? "" : "dark";
    localStorage.setItem("theme", isDark ? "light" : "dark");
    themeToggle.textContent = isDark ? "☾" : "☀";
  });
}

async function loadNews() {
  try {
    const response = await fetch(window.NEWS_DATA_FILE);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    newsData = await response.json();
    updatedDate.textContent = newsData.date || updatedDate.textContent;
    renderSuggestions();
    renderNews();
  } catch (error) {
    newsCount.textContent = "0件";
    suggestionsList.innerHTML = `<p class="empty">ニュースデータを読み込めませんでした。</p>`;
    newsList.innerHTML = `<p class="empty">data/YYYY-MM-DD.json があるか確認してください。</p>`;
    console.error(error);
  }
}

setupTheme();
setupTabs();
loadNews();
