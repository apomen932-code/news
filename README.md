# 個人用AIニュースアプリ

RSSでニュースを集め、Gemini APIで要約し、あなたの興味に合うニュースを優先表示する個人用ダッシュボードです。GitHub Pagesで無料公開し、GitHub Actionsで毎日自動更新できます。

## できること

- 毎日、日本時間7時に自動更新
- AI、YouTube、音楽、不動産、ゲーム、アニメのカテゴリ表示
- Vaundy、ずっと真夜中でいいのに。、TOMOO、BUMP OF CHICKENを優先監視
- 重要度を★★★★★で表示
- 「なぜ重要？」「AI解説」「30秒要約」を日本語で表示
- 重要ニュース3件の「今日の総まとめ」を表示
- サイト上で関心テーマを追加・削除
- スマホ対応
- ダークモード対応

## ファイル構成

- `news_generator.py`: RSS取得、重要度計算、Gemini要約、JSON保存、`index.html`生成を行うPythonファイル
- `requirements.txt`: Pythonで使うライブラリ一覧
- `index.html`: GitHub Pagesで表示されるトップページ。Pythonで自動生成されます
- `style.css`: 画面デザイン
- `app.js`: カテゴリ切り替え、ニュース表示、ダークモード切り替え、関心テーマ管理
- `data/YYYY-MM-DD.json`: その日のニュースデータ
- `.github/workflows/update-news.yml`: GitHub Actionsの自動実行設定

## 関心テーマの追加・削除について

サイト上の「関心テーマ」欄から、好きなテーマを追加・削除できます。

追加したテーマはブラウザの保存領域に保存されます。そのため、同じスマホや同じブラウザでは次回も残ります。

注意点として、GitHub Pagesは静的サイトなので、サイト上で追加したテーマをGitHub ActionsのRSS収集条件へ直接保存することはできません。サイト上で追加したテーマは、収集済みニュースの中から優先表示・強調するために使われます。

毎日の収集条件そのものを増やしたい場合は、`news_generator.py` の `RSS_FEEDS` や `PRIORITY_KEYWORDS` に追加してください。

## 1. GitHubへアップロードする方法

1. GitHubで新しいリポジトリを作ります。
2. リポジトリ名は好きな名前で大丈夫です。例: `ai-news-dashboard`
3. このフォルダのファイルをすべてGitHubへアップロードします。

ターミナルを使う場合は、以下の流れです。

```bash
git init
git add .
git commit -m "Create AI news app"
git branch -M main
git remote add origin https://github.com/あなたのユーザー名/リポジトリ名.git
git push -u origin main
```

## 2. Gemini API Keyを取得する方法

1. [Google AI Studio](https://aistudio.google.com/) を開きます。
2. Googleアカウントでログインします。
3. 「Get API key」または「APIキーを取得」を選びます。
4. 新しいAPIキーを作成します。
5. 表示されたAPIキーをコピーします。

APIキーは他人に見せないでください。

## 3. GitHub Secretを設定する方法

1. GitHubのリポジトリを開きます。
2. `Settings` を開きます。
3. 左メニューの `Secrets and variables` → `Actions` を開きます。
4. `New repository secret` を押します。
5. `Name` に `GEMINI_API_KEY` と入力します。
6. `Secret` にGemini APIキーを貼り付けます。
7. `Add secret` を押します。

## 4. GitHub Pagesを有効化する方法

1. GitHubのリポジトリを開きます。
2. `Settings` を開きます。
3. 左メニューの `Pages` を開きます。
4. `Build and deployment` の `Source` を `Deploy from a branch` にします。
5. `Branch` を `main`、フォルダを `/root` にします。
6. `Save` を押します。
7. 少し待つと公開URLが表示されます。

## 5. 手動で初回実行する方法

GitHub上で初回ニュース生成を行います。

1. GitHubリポジトリの `Actions` を開きます。
2. `Update AI News` を選びます。
3. `Run workflow` を押します。
4. 実行が完了するまで待ちます。
5. 完了後、`data/YYYY-MM-DD.json` と `index.html` が更新されます。

自分のパソコンで確認したい場合は、以下を実行します。

```bash
pip install -r requirements.txt
python news_generator.py
```

その後、`index.html` をブラウザで開くと確認できます。

## 6. スマホのホーム画面に追加する方法

1. スマホでGitHub Pagesの公開URLを開きます。
2. iPhoneの場合は共有ボタンを押します。
3. `ホーム画面に追加` を選びます。
4. 名前を付けて追加します。

## うまく動かない時

- `GEMINI_API_KEY` のSecret名が正しいか確認してください。
- GitHub Actionsのログでエラー内容を確認してください。
- RSS取得に失敗しても、他のRSSは継続して処理されます。
- Gemini APIが失敗した場合でも、簡易要約でページは生成されます。
