# LeadFinder

ホームページ制作の営業先を自動収集し、Google スプレッドシートへ直接出力するツールです。

「エリア・業種を入力 → 店舗を検索 → HPの有無などを確認 → 営業優先度を付ける → Googleスプレッドシートへ追加」だけを行います。

## 技術構成

- Python 3.11 / FastAPI
- Google Places API（店舗検索。無許可スクレイピングではなく公式APIのみ使用）
- Google Sheets API / Google Drive API（OAuth 2.0）
- SQLite（実行履歴の記録）
- httpx / BeautifulSoup（HPの調査）
- pandas
- フロントエンドはビルド不要のシンプルな HTML + Vanilla JS

## セットアップ

Python環境を直接構築する方法と、Dockerで動かす方法のどちらでも利用できます。

### 方法A: Python環境を直接使う

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 方法B: Docker を使う（Pythonのインストール・venv管理が不要）

Docker Desktop（または Docker Engine + Docker Compose）だけインストールしてください。Pythonのインストールやバージョン管理は一切不要です。

```bash
cp .env.example .env
docker compose up --build
```

初回はイメージのビルドに数分かかります。起動後は http://localhost:8000 にブラウザでアクセスできます。OAuthのリダイレクトURIも `http://localhost:8000/api/auth/callback` のまま（ホストの8000番ポートにマッピングされているため）変更不要です。

`.env` は `docker compose` がホスト側のファイルをコンテナに読み込みます。SQLiteのデータ（`./data`）とOAuthトークン（`./.secrets`）はホスト側のフォルダにボリュームとして永続化されるので、コンテナを再作成してもログインし直す必要はありません。

停止する場合は `Ctrl+C`、バックグラウンド起動する場合は `docker compose up --build -d`、停止・削除は `docker compose down` です。コードを変更した場合は `docker compose up --build` で再ビルドしてください。

### MOCK_MODE で動かす（Google APIの認証情報なしで開発・動作確認）

`.env` の `MOCK_MODE=true` のまま、以下を実行するだけで一連の流れ（検索 → 店舗データ取得 → HP判定 → スコアリング → Googleスプレッドシートへの書き込み）を確認できます。書き込み結果はローカルの `data/mock_sheet_store.json` に保存されます（実際のGoogle Sheetsには書き込みません）。

```bash
uvicorn app.main:app --reload
```

ブラウザで http://localhost:8000 を開き、エリア・業種・取得件数を入力して「営業先を収集開始」を押してください。

### 本番モード（実際にGoogleスプレッドシートへ書き込む）

1. **Google Places API キーを取得**
   - Google Cloud Console でプロジェクトを作成し、「Places API」を有効化
   - APIキーを発行し、`.env` の `GOOGLE_PLACES_API_KEY` に設定

2. **Google OAuth クライアントを作成**
   - Google Cloud Console → 「APIとサービス」→「認証情報」→「OAuthクライアントID」を作成（種類: ウェブアプリケーション）
   - 承認済みのリダイレクトURIに `http://localhost:8000/api/auth/callback` を登録
   - 「Google Sheets API」「Google Drive API」を有効化
   - クライアントIDとシークレットを `.env` の `GOOGLE_OAUTH_CLIENT_ID` / `GOOGLE_OAUTH_CLIENT_SECRET` に設定

3. **`.env` を編集**

   ```
   MOCK_MODE=false
   GOOGLE_PLACES_API_KEY=xxxxx
   GOOGLE_OAUTH_CLIENT_ID=xxxxx
   GOOGLE_OAUTH_CLIENT_SECRET=xxxxx
   GOOGLE_OAUTH_REDIRECT_URI=http://localhost:8000/api/auth/callback
   ```

4. **起動して認証**

   ```bash
   uvicorn app.main:app --reload
   ```

   Dockerを使う場合は代わりに `docker compose up --build` を実行してください。

   ブラウザで http://localhost:8000 を開くと認証ボタンが表示されるので、Googleアカウントでログインしてください。認証情報は `.secrets/token.json`（gitignore対象。Docker利用時はホスト側の `./.secrets/token.json`）に保存され、以降は再ログイン不要です。

5. **出力先スプレッドシートを指定**

   認証後、マイドライブ内のスプレッドシート一覧がプルダウンに表示されます。一覧から選ぶか、スプレッドシートIDを直接入力してください。既存のスプレッドシートを指定できます（新規作成はしません）。

## 出力される列

1行目をヘッダーとして、以下の列で営業優先度の高い順に出力されます。

| 店舗名 | 業種 | エリア | 住所 | 電話番号 | Webサイト | Instagram | HP有無 | スマホ対応 | HP状態 | 営業優先度 | 営業理由 | 情報元URL | 調査日時 |

## 重複防止

同じスプレッドシートに対して、以下の優先順位でキーを作り重複判定します。既に存在する店舗は書き込みをスキップします。

1. WebサイトURL
2. 電話番号
3. 店舗名＋住所

## 営業優先度スコアについて

AI APIを使わないルールベースのスコアリングです（0〜100点、`app/scoring/rules.py`）。

- HPなし / HPが古い / スマホ非対応 / 問い合わせ導線なし → 加点
- HPが充実している（HTTPS対応・スマホ対応・新しい・問い合わせ導線あり）→ 減点
- 既知の大手チェーン名に一致 → 減点
- 閉業・休業中（Google Placesのbusiness_status）→ 0点固定

判定できない項目は「不明」として出力します。

### 既知の制限

- Instagram URLは、店舗自身のWebサイトのトップページに掲載されているリンクからのみ取得します（HPがない店舗のInstagramを外部から検索する機能は、Instagram側の公式APIでは実現できないため実装していません）。

## テスト

```bash
pytest
```

MOCK_MODE を強制した状態でスコアリング・サイト判定・重複排除・収集パイプライン全体（FastAPI TestClient経由）をテストします。外部ネットワークやGoogle APIの認証情報は不要です。

## セキュリティ

- `.env`・`.secrets/`（OAuthトークン）・`credentials/`・SQLiteファイルはすべて `.gitignore` 済みです
- APIキー・OAuthクライアントシークレットはサーバー側（`.env`）でのみ保持し、フロントエンドには一切渡していません
- OAuthトークンはローカルファイル（`.secrets/token.json`）にのみ保存されます

## 今回実装していないもの

CRM、ログイン機能、営業管理・メモ、メール送信、Instagram DM送信、AI営業文作成、複雑なダッシュボード、CSV出力、Google Apps Script は仕様通り実装していません。
