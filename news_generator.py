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
