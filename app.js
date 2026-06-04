const categoryLabels = {
  all: "今日の重要ニュース",
  interests: "関心テーマのニュース",
  ai: "AI",
  youtube: "YouTube",
  music: "音楽",
  realestate: "不動産",
  game: "ゲーム",
  anime: "アニメ",
};

let newsData = { items: [], suggestions: [], daily_digest: null, default_interests: [] };
let currentCategory = "all";
let interests = [];

const newsList = document.getElementById("newsList");
const newsCount = document.getElementById("newsCount");
const updatedDate = document.getElementById("updatedDate");
const sectionTitle = document.getElementById("sectionTitle");
const suggestionsList = document.getElementById("suggestionsList");
const themeToggle = document.getElementById("themeToggle");
const dailyDigest = document.getElementById("dailyDigest");
const interestForm = document.getElementById("interestForm");
const interestInput = document.getElementById("interestInput");
const interestList = document.getElementById("interestList");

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

function normalizeText(value) {
  return String(value ?? "").trim().toLowerCase();
}

function loadInterests() {
  try {
    const saved = JSON.parse(localStorage.getItem("interests") || "[]");
    interests = Array.isArray(saved) ? saved.filter(Boolean) : [];
  } catch {
    interests = [];
  }
}

function saveInterests() {
  localStorage.setItem("interests", JSON.stringify(interests));
}

function getAllInterests() {
  const defaults = newsData.default_interests || [];
  return [...new Set([...defaults, ...interests].map((item) => item.trim()).filter(Boolean))];
}

function getInterestMatches(item) {
  const text = normalizeText(
    `${item.title} ${item.why_important} ${getAiSummary(item)} ${(item.matched_keywords || []).join(" ")}`
  );
  return getAllInterests().filter((interest) => text.includes(normalizeText(interest)));
}

function getAiSummary(item) {
  if (item.ai_summary) return item.ai_summary;
  if (item.summary_30s) return item.summary_30s;
  if (item.ai_commentary) return item.ai_commentary;
  return "";
}

function getDisplayScore(item) {
  return Number(item.score) + getInterestMatches(item).length * 10;
}

function getFilteredItems() {
  const items = [...newsData.items].sort((a, b) => getDisplayScore(b) - getDisplayScore(a));
  if (currentCategory === "all") return items;
  if (currentCategory === "interests") return items.filter((item) => getInterestMatches(item).length > 0);
  return items.filter((item) => item.category === currentCategory);
}

function renderDailyDigest() {
  const digest = newsData.daily_digest;

  if (!digest) {
    dailyDigest.innerHTML = `<p class="empty">総まとめはまだありません。</p>`;
    return;
  }

  const points = (digest.key_points || [])
    .slice(0, 3)
    .map((point) => `<li>${escapeHtml(point)}</li>`)
    .join("");

  const links = (digest.items || [])
    .slice(0, 3)
    .map(
      (item, index) => `
        <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">
          <span>${index + 1}</span>
          <strong>${escapeHtml(item.title)}</strong>
        </a>
      `
    )
    .join("");

  dailyDigest.innerHTML = `
    <h3>${escapeHtml(digest.title || "今日の重要3件まとめ")}</h3>
    <p>${escapeHtml(digest.overview || "")}</p>
    <ul>${points}</ul>
    <div class="digest-links">${links}</div>
  `;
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

function renderInterests() {
  const customItems = interests
    .map(
      (interest) => `
        <span class="interest-chip">
          ${escapeHtml(interest)}
          <button type="button" data-interest="${escapeHtml(interest)}" aria-label="${escapeHtml(interest)}を削除">×</button>
        </span>
      `
    )
    .join("");

  const defaultItems = (newsData.default_interests || [])
    .map((interest) => `<span class="interest-chip default">${escapeHtml(interest)}</span>`)
    .join("");

  interestList.innerHTML = `${defaultItems}${customItems}`;

  interestList.querySelectorAll("button[data-interest]").forEach((button) => {
    button.addEventListener("click", () => {
      interests = interests.filter((interest) => interest !== button.dataset.interest);
      saveInterests();
      renderInterests();
      renderNews();
    });
  });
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
      (item) => {
        const matches = getInterestMatches(item);
        const matchMarkup = matches.length
          ? `<div class="match-line">関心テーマ: ${matches.map((match) => escapeHtml(match)).join(" / ")}</div>`
          : "";

        return `
        <article class="news-card${matches.length ? " matched" : ""}">
          <div class="news-meta">
            <span class="stars" aria-label="重要度 ${escapeHtml(item.score)}">${escapeHtml(item.stars)}</span>
            <span class="category-pill">${escapeHtml(item.category_label)}</span>
            <span>${escapeHtml(item.source)}</span>
            <span>${escapeHtml(formatDate(item.published))}</span>
          </div>
          ${matchMarkup}
          <h3>${escapeHtml(item.title)}</h3>
          <dl>
            <div>
              <dt>なぜ重要？</dt>
              <dd>${escapeHtml(item.why_important)}</dd>
            </div>
            <div>
              <dt>AI要約</dt>
              <dd>${escapeHtml(getAiSummary(item))}</dd>
            </div>
          </dl>
          <a class="read-link" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">元記事を読む</a>
        </article>
      `;
      }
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

function setupInterests() {
  loadInterests();

  interestForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const value = interestInput.value.trim();
    if (!value) return;

    const exists = getAllInterests().some((interest) => normalizeText(interest) === normalizeText(value));
    if (!exists) {
      interests.push(value);
      saveInterests();
    }

    interestInput.value = "";
    renderInterests();
    renderNews();
  });
}

async function loadNews() {
  try {
    const response = await fetch(window.NEWS_DATA_FILE);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    newsData = await response.json();
    updatedDate.textContent = newsData.date || updatedDate.textContent;
    renderDailyDigest();
    renderInterests();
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
setupInterests();
setupTabs();
loadNews();
