"""
個人用AIニュースアプリの生成スクリプト。

このファイルは GitHub Actions から毎日実行されます。
やっていることは大きく4つです。

1. RSSからニュースを集める
2. 興味ジャンルや監視キーワードに合わせて重要度を付ける
3. Gemini APIで日本語の要約・解説を作る
4. data/YYYY-MM-DD.json と index.html を生成する

初心者向けに、少しコメントを多めにしています。
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import feedparser
import requests


ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
INDEX_FILE = ROOT_DIR / "index.html"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

# GitHub Actions は UTC で動くため、日本時間で日付を作ります。
JST = dt.timezone(dt.timedelta(hours=9))
TODAY = dt.datetime.now(JST).date().isoformat()


# アプリで表示するカテゴリ。
CATEGORIES = {
    "ai": {
        "label": "AI",
        "keywords": ["AI", "人工知能", "生成AI", "LLM", "OpenAI", "ChatGPT", "Gemini", "Claude", "Anthropic"],
    },
    "youtube": {
        "label": "YouTube",
        "keywords": ["YouTube", "ユーチューブ", "動画投稿", "クリエイター", "収益化", "ショート動画", "VTuber"],
    },
    "music": {
        "label": "音楽",
        "keywords": [
            "音楽",
            "アーティスト",
            "ライブ",
            "フェス",
            "配信",
            "Billboard",
            "Vaundy",
            "ずっと真夜中でいいのに。",
            "ずとまよ",
            "TOMOO",
            "BUMP OF CHICKEN",
        ],
    },
    "realestate": {
        "label": "不動産",
        "keywords": ["不動産", "住宅", "マンション", "地価", "賃貸", "住宅ローン", "空き家", "リノベーション"],
    },
    "game": {
        "label": "ゲーム",
        "keywords": ["ゲーム", "Nintendo", "Switch", "PlayStation", "Steam", "Xbox", "eスポーツ", "ソシャゲ"],
    },
    "anime": {
        "label": "アニメ",
        "keywords": ["アニメ", "漫画", "声優", "劇場版", "配信アニメ", "Netflix", "Crunchyroll"],
    },
}

PRIORITY_KEYWORDS = ["Vaundy", "ずっと真夜中でいいのに。", "ずとまよ", "TOMOO", "BUMP OF CHICKEN"]


def google_news_rss(query: str) -> str:
    """Google NewsのRSS検索URLを作ります。"""
    encoded = quote_plus(query)
    return f"https://news.google.com/rss/search?q={encoded}&hl=ja&gl=JP&ceid=JP:ja"


# RSS中心で無料運用できる情報源です。RSSは急に止まることがあるので、失敗しても継続します。
RSS_FEEDS = [
    {"name": "ITmedia AI+", "category": "ai", "url": "https://rss.itmedia.co.jp/rss/2.0/aiplus.xml"},
    {"name": "CNET Japan", "category": "ai", "url": "https://japan.cnet.com/rss/index.rdf"},
    {"name": "Google News - 生成AI", "category": "ai", "url": google_news_rss("生成AI OR Gemini OR ChatGPT OR OpenAI")},
    {"name": "YouTube Official Blog", "category": "youtube", "url": "https://blog.youtube/rss/"},
    {"name": "Social Media Today", "category": "youtube", "url": "https://www.socialmediatoday.com/feeds/news/"},
    {"name": "Google News - 音楽業界", "category": "music", "url": google_news_rss("音楽業界 OR 新曲 OR ライブ OR フェス")},
    {"name": "Google News - Vaundy", "category": "music", "url": google_news_rss("Vaundy")},
    {"name": "Google News - ずとまよ", "category": "music", "url": google_news_rss("ずっと真夜中でいいのに OR ずとまよ")},
    {"name": "Google News - TOMOO", "category": "music", "url": google_news_rss("TOMOO アーティスト")},
    {"name": "Google News - BUMP", "category": "music", "url": google_news_rss("BUMP OF CHICKEN")},
    {"name": "Google News - 不動産", "category": "realestate", "url": google_news_rss("不動産 OR 住宅ローン OR マンション OR 地価")},
    {"name": "Google News - ゲーム", "category": "game", "url": google_news_rss("ゲーム OR Nintendo OR PlayStation OR Steam")},
    {"name": "4Gamer.net", "category": "game", "url": "https://www.4gamer.net/rss/index.xml"},
    {"name": "アニメ！アニメ！", "category": "anime", "url": "https://animeanime.jp/rss/index.rdf"},
    {"name": "Google News - アニメ", "category": "anime", "url": google_news_rss("アニメ OR 声優 OR 劇場版アニメ")},
]


@dataclass
class Article:
    title: str
    url: str
    source: str
    category: str
    published: str
    summary: str
    score: int
    matched_keywords: list[str]


def clean_text(value: str) -> str:
    """HTMLタグや余分な空白を取り除きます。"""
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def parse_date(entry: Any) -> str:
    """RSSに含まれる日付を、できるだけ読みやすい形式にします。"""
    if getattr(entry, "published_parsed", None):
        parsed = dt.datetime(*entry.published_parsed[:6], tzinfo=dt.timezone.utc)
        return parsed.astimezone(JST).isoformat()
    if getattr(entry, "updated_parsed", None):
        parsed = dt.datetime(*entry.updated_parsed[:6], tzinfo=dt.timezone.utc)
        return parsed.astimezone(JST).isoformat()
    return dt.datetime.now(JST).isoformat()


def guess_category(title: str, summary: str, default_category: str) -> tuple[str, list[str]]:
    """タイトルと概要から、カテゴリと一致キーワードを推測します。"""
    text = f"{title} {summary}".lower()
    best_category = default_category
    best_matches: list[str] = []

    for category, config in CATEGORIES.items():
        matches = [kw for kw in config["keywords"] if kw.lower() in text]
        if len(matches) > len(best_matches):
            best_category = category
            best_matches = matches

    return best_category, best_matches


def score_article(title: str, summary: str, matched_keywords: list[str]) -> int:
    """重要度を1〜5で計算します。5が最重要です。"""
    text = f"{title} {summary}".lower()
    score = 2

    if matched_keywords:
        score += min(2, len(matched_keywords))

    if any(keyword.lower() in text for keyword in PRIORITY_KEYWORDS):
        score += 2

    if any(word in text for word in ["発表", "公開", "開始", "新曲", "ライブ", "大型", "規制", "値上げ", "決算"]):
        score += 1

    return max(1, min(score, 5))


def fetch_feed(feed: dict[str, str]) -> list[Article]:
    """1つのRSSを取得します。失敗しても空配列を返します。"""
    try:
        # feedparserにURLを直接渡すと、環境によって証明書エラーになることがあります。
        # 先にrequestsで取得してからfeedparserで解析すると、証明書検証を保ったまま安定しやすいです。
        response = requests.get(feed["url"], timeout=20)
        response.raise_for_status()
        parsed = feedparser.parse(response.content)
    except Exception as exc:
        print(f"[WARN] RSS取得失敗: {feed['name']} / {exc}")
        return []

    if getattr(parsed, "bozo", False):
        print(f"[WARN] RSSに問題があります: {feed['name']} / {getattr(parsed, 'bozo_exception', '')}")

    articles: list[Article] = []
    for entry in parsed.entries[:12]:
        title = clean_text(getattr(entry, "title", ""))
        url = getattr(entry, "link", "").strip()
        summary = clean_text(getattr(entry, "summary", getattr(entry, "description", "")))

        if not title or not url:
            continue

        category, matched_keywords = guess_category(title, summary, feed["category"])
        score = score_article(title, summary, matched_keywords)

        articles.append(
            Article(
                title=title,
                url=url,
                source=feed["name"],
                category=category,
                published=parse_date(entry),
                summary=summary[:260],
                score=score,
                matched_keywords=matched_keywords,
            )
        )

    return articles


def fetch_all_articles() -> list[Article]:
    """すべてのRSSから記事を集めます。"""
    all_articles: list[Article] = []

    for feed in RSS_FEEDS:
        print(f"[INFO] RSS取得中: {feed['name']}")
        all_articles.extend(fetch_feed(feed))
        time.sleep(0.5)

    # 同じURLの記事を重複排除します。
    unique: dict[str, Article] = {}
    for article in all_articles:
        unique[article.url] = article

    return sorted(unique.values(), key=lambda item: item.score, reverse=True)


def fallback_ai_fields(article: Article) -> dict[str, str]:
    """Geminiが使えない時の簡易テキストです。"""
    reason = "あなたの関心ジャンルに一致しています。"
    if article.matched_keywords:
        reason = f"「{', '.join(article.matched_keywords[:3])}」に関連しています。"

    summary = article.summary or "RSSから概要を取得できませんでした。タイトルと元記事を確認してください。"

    return {
        "why_important": reason,
        "ai_summary": summary,
        # 古いデータ形式との互換用です。画面では ai_summary を使います。
        "ai_commentary": summary,
        "summary_30s": summary,
    }


def call_gemini(prompt: str) -> str | None:
    """Gemini APIを呼び出します。APIキーがない場合はNoneを返します。"""
    if not GEMINI_API_KEY:
        return None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    params = {"key": GEMINI_API_KEY}
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        response = requests.post(url, params=params, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as exc:
        print(f"[WARN] Gemini API失敗: {exc}")
        return None


def select_articles_for_ai(articles: list[Article]) -> list[Article]:
    """AI要約する記事を選びます。各カテゴリが空になりにくいようにします。"""
    selected: list[Article] = []
    selected_urls: set[str] = set()

    # まずカテゴリごとに重要度の高い記事を3件ずつ入れます。
    for category in CATEGORIES:
        category_articles = [article for article in articles if article.category == category]
        for article in category_articles[:3]:
            selected.append(article)
            selected_urls.add(article.url)

    # その後、全体の重要度順で最大30件まで足します。
    for article in articles:
        if len(selected) >= 30:
            break
        if article.url in selected_urls:
            continue
        selected.append(article)
        selected_urls.add(article.url)

    return selected


def enrich_articles_with_ai(articles: list[Article]) -> list[dict[str, Any]]:
    """重要度の高い記事を中心に、AI要約を追加します。"""
    enriched: list[dict[str, Any]] = []

    # 無料運用を意識し、AI処理は最大30件に絞ります。
    target_articles = select_articles_for_ai(articles)

    for article in target_articles:
        fields = fallback_ai_fields(article)
        prompt = f"""
あなたは日本語のニュース編集者です。
次の記事を、個人用ニュースアプリ向けに短く分析してください。

関心ジャンル:
AI、YouTube運営、音楽業界、不動産業界、ゲーム、アニメ

優先監視:
Vaundy、ずっと真夜中でいいのに。、TOMOO、BUMP OF CHICKEN

出力は必ずJSONのみ。前後に説明文を付けないでください。
キーは why_important, ai_summary の2つです。
why_importantは「なぜあなたが読むべきか」を1文で。
ai_summaryは記事内容を120〜180文字で、背景や意味が分かるように自然な日本語で要約してください。

記事タイトル: {article.title}
記事概要: {article.summary}
カテゴリ: {CATEGORIES[article.category]["label"]}
重要度: {article.score}
URL: {article.url}
"""
        gemini_text = call_gemini(prompt)

        if gemini_text:
            try:
                # Geminiが ```json を付けることがあるので取り除きます。
                cleaned = gemini_text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                parsed = json.loads(cleaned)
                fields.update(
                    {
                        "why_important": clean_text(str(parsed.get("why_important", fields["why_important"]))),
                        "ai_summary": clean_text(str(parsed.get("ai_summary", fields["ai_summary"]))),
                    }
                )
                fields["ai_commentary"] = fields["ai_summary"]
                fields["summary_30s"] = fields["ai_summary"]
            except Exception as exc:
                print(f"[WARN] Gemini応答のJSON解析失敗: {article.title} / {exc}")

        enriched.append(
            {
                "title": article.title,
                "url": article.url,
                "source": article.source,
                "category": article.category,
                "category_label": CATEGORIES[article.category]["label"],
                "published": article.published,
                "score": article.score,
                "stars": "★" * article.score + "☆" * (5 - article.score),
                "matched_keywords": article.matched_keywords,
                **fields,
            }
        )

        time.sleep(0.5)

    return enriched


def build_suggestions(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    """今日の提案を1〜3件作ります。"""
    suggestions = []
    sorted_items = sorted(items, key=lambda item: int(item.get("score", 0)), reverse=True)
    for item in sorted_items[:3]:
        suggestions.append(
            {
                "title": item["title"],
                "url": item["url"],
                "reason": item["why_important"],
            }
        )
    return suggestions


def build_daily_digest(items: list[dict[str, Any]]) -> dict[str, Any]:
    """重要度上位3件をもとに、ホームに出す総まとめを作ります。"""
    top_items = sorted(items, key=lambda item: int(item.get("score", 0)), reverse=True)[:3]

    fallback_digest = {
        "title": "今日の重要3件まとめ",
        "overview": "重要度の高いニュースを3件ピックアップしました。まずはこの3本を読むと、今日の流れを短時間で把握できます。",
        "key_points": [item.get("ai_summary") or item.get("summary_30s", "") for item in top_items],
        "items": [
            {
                "title": item["title"],
                "url": item["url"],
                "summary": item.get("ai_summary") or item.get("summary_30s", ""),
                "why": item["why_important"],
            }
            for item in top_items
        ],
    }

    if not top_items:
        return fallback_digest

    source_text = "\n".join(
        [
            f"{index + 1}. {item['title']}\n重要理由: {item['why_important']}\n要約: {item.get('ai_summary') or item.get('summary_30s', '')}"
            for index, item in enumerate(top_items)
        ]
    )
    prompt = f"""
あなたは日本語のニュース編集者です。
以下の重要ニュース3件を読んで、個人用ニュースアプリのホームに出す総まとめを作ってください。

出力は必ずJSONのみ。前後に説明文を付けないでください。
キーは title, overview, key_points の3つです。
titleは20文字以内、overviewは120文字以内、key_pointsは3つの短い箇条書きにしてください。

ニュース:
{source_text}
"""
    gemini_text = call_gemini(prompt)

    if not gemini_text:
        return fallback_digest

    try:
        cleaned = gemini_text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(cleaned)
        fallback_digest["title"] = clean_text(str(parsed.get("title", fallback_digest["title"])))
        fallback_digest["overview"] = clean_text(str(parsed.get("overview", fallback_digest["overview"])))
        key_points = parsed.get("key_points", fallback_digest["key_points"])
        if isinstance(key_points, list):
            fallback_digest["key_points"] = [clean_text(str(point)) for point in key_points[:3]]
    except Exception as exc:
        print(f"[WARN] Gemini総まとめのJSON解析失敗: {exc}")

    return fallback_digest


def sample_data_when_empty() -> list[dict[str, Any]]:
    """RSSが全滅した時でも画面確認できるようにするサンプルです。"""
    return [
        {
            "title": "ニュース取得に失敗しました。GitHub Actionsのログを確認してください",
            "url": "https://github.com/",
            "source": "System",
            "category": "ai",
            "category_label": "AI",
            "published": dt.datetime.now(JST).isoformat(),
            "score": 3,
            "stars": "★★★☆☆",
            "matched_keywords": [],
            "why_important": "RSSの取得に失敗しても、アプリ自体は表示されるようにしています。",
            "ai_summary": "ネットワーク、RSS URL、GitHub Actionsの実行ログ、Gemini API Keyの設定を確認してください。設定が完了すると実ニュースに置き換わります。",
            "ai_commentary": "ネットワーク、RSS URL、GitHub Actionsの実行ログ、Gemini API Keyの設定を確認してください。",
            "summary_30s": "これは表示確認用のデータです。設定が完了すると実ニュースに置き換わります。",
        }
    ]


def load_latest_payload() -> dict[str, Any] | None:
    """RSSが全滅した時に、直近データを残すための読み込み処理です。"""
    if not DATA_DIR.exists():
        return None

    for path in sorted(DATA_DIR.glob("*.json"), reverse=True):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue

        # サンプル1件だけのデータは、退避用としては使いません。
        if len(payload.get("items", [])) > 1:
            return payload

    return None


def save_json(payload: dict[str, Any]) -> Path:
    """data/YYYY-MM-DD.json に保存します。"""
    DATA_DIR.mkdir(exist_ok=True)
    output_path = DATA_DIR / f"{TODAY}.json"
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def generate_index_html() -> None:
    """GitHub Pagesで最初に開かれる index.html を生成します。"""
    html_text = f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#10151f">
  <title>AIニュースダッシュボード</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <header class="app-header">
    <div>
      <p class="eyebrow">Personal AI News</p>
      <h1>AIニュースダッシュボード</h1>
      <p class="header-text">あなたの関心に合わせて、毎朝ニュースを重要度順に整理します。</p>
    </div>
    <button id="themeToggle" class="icon-button" type="button" aria-label="テーマ切り替え" title="テーマ切り替え">☾</button>
  </header>

  <main>
    <section class="status-bar" aria-live="polite">
      <div>
        <span class="label">更新日</span>
        <strong id="updatedDate">{TODAY}</strong>
      </div>
      <div>
        <span class="label">表示件数</span>
        <strong id="newsCount">読み込み中</strong>
      </div>
    </section>

    <section class="digest-section">
      <div class="section-heading">
        <p class="eyebrow">Digest</p>
        <h2>今日の総まとめ</h2>
      </div>
      <div id="dailyDigest" class="digest-card"></div>
    </section>

    <section class="suggestions">
      <div class="section-heading">
        <p class="eyebrow">Today</p>
        <h2>今日の提案</h2>
      </div>
      <div id="suggestionsList" class="suggestion-list"></div>
    </section>

    <section class="interest-section">
      <div class="section-heading">
        <p class="eyebrow">My Topics</p>
        <h2>関心テーマ</h2>
      </div>
      <form id="interestForm" class="interest-form">
        <input id="interestInput" type="text" placeholder="例: 米津玄師、生成AI、不動産投資" autocomplete="off">
        <button type="submit">追加</button>
      </form>
      <div id="interestList" class="interest-list"></div>
    </section>

    <nav class="tabs" aria-label="カテゴリ">
      <button class="tab active" data-category="all" type="button">トップ</button>
      <button class="tab" data-category="interests" type="button">関心テーマ</button>
      <button class="tab" data-category="ai" type="button">AI</button>
      <button class="tab" data-category="youtube" type="button">YouTube</button>
      <button class="tab" data-category="music" type="button">音楽</button>
      <button class="tab" data-category="realestate" type="button">不動産</button>
      <button class="tab" data-category="game" type="button">ゲーム</button>
      <button class="tab" data-category="anime" type="button">アニメ</button>
    </nav>

    <section class="news-section">
      <div class="section-heading">
        <p class="eyebrow">Important</p>
        <h2 id="sectionTitle">今日の重要ニュース</h2>
      </div>
      <div id="newsList" class="news-list"></div>
    </section>
  </main>

  <footer>
    <p>RSSとGemini APIで自動生成。気になる記事は必ず元記事で確認してください。</p>
  </footer>

  <script>
    window.NEWS_DATA_FILE = "data/{TODAY}.json";
  </script>
  <script src="app.js"></script>
</body>
</html>
"""
    INDEX_FILE.write_text(html_text, encoding="utf-8")


def main() -> None:
    print("[INFO] ニュース生成を開始します")
    articles = fetch_all_articles()
    enriched_items = enrich_articles_with_ai(articles)

    if not enriched_items:
        latest_payload = load_latest_payload()
        if latest_payload:
            print("[WARN] RSS取得が全滅したため、直近のニュースデータを再利用します")
            enriched_items = latest_payload.get("items", [])
        else:
            enriched_items = sample_data_when_empty()

    payload = {
        "date": TODAY,
        "generated_at": dt.datetime.now(JST).isoformat(),
        "categories": {key: value["label"] for key, value in CATEGORIES.items()},
        "default_interests": PRIORITY_KEYWORDS,
        "daily_digest": build_daily_digest(enriched_items),
        "suggestions": build_suggestions(enriched_items),
        "items": enriched_items,
    }

    json_path = save_json(payload)
    generate_index_html()

    print(f"[INFO] JSON保存完了: {json_path}")
    print(f"[INFO] HTML生成完了: {INDEX_FILE}")


if __name__ == "__main__":
    main()
