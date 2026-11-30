# 第6回 解答

## 演習

ローカル環境で実行した。STEP 1 の `--list-tools` では、直接登録した場合は `search_materials`、用語集の MCP サーバーに接続した場合は `glossary_search_glossary` が表示された。どちらも検索語を文字列の `query` で受け取る。

| STEP | 質問 | `--trace` に表示された呼び出し（実行順） | モデル応答 |
|---|---|---|---|
| 2 | 宿題の「3レベル」とは何か | `[tool call]   glossary_search_glossary({'query': '3レベル'})` | 2回 |
| 3 | MCP 公式サイトの冒頭を3行で要約 | `[tool call]   fetch_fetch({'url': 'https://modelcontextprotocol.io/'})` | 2回 |
| 4 | Amazon S3 のバージョニングを2行で説明 | `[tool call]   aws_aws___search_documentation({'search_phrase': 'Amazon S3 バージョニング 概要'})`<br>`[tool call]   aws_aws___search_documentation({'search_phrase': 'What is S3 Versioning'})` | 3回 |

STEP 4 では、最初の検索結果の先頭が S3 オブジェクトのメタデータを調べるための項目だった。英語で検索し直すと、Amazon S3 FAQ のバージョニングの説明が先頭に返った。同じ検索ツールでも、どの語を渡したかが回答の根拠に影響した。

## 宿題

**発展（調査日 2026年11月30日）**

普段使っている Codex を選び、公式ドキュメントと講義の `app/mcp_agent.py` を読んだ。用語集と AWS Knowledge を例に、同じサーバーへの接続をどこに、どう書くかを比べた。

| 比較項目 | 講義エージェント | Codex |
|---|---|---|
| 設定を書く場所 | リポジトリ内の `app/mcp_servers.json`。JSON の `mcpServers` の下にサーバー名を書く。 | ユーザー共通は `~/.codex/config.toml`、プロジェクト用はリポジトリ内の `.codex/config.toml`。TOML の `[mcp_servers.サーバー名]` に書く。 |
| コマンドで起動（stdio） | `glossary` に `"command": "uv"` と `"args": ["run", "python", "-m", "app.mcp_server"]` を指定する。 | `[mcp_servers.glossary]` に `command = "uv"` と `args = ["run", "python", "-m", "app.mcp_server"]` を指定する。どちらもクライアントが用語集を子プロセスとして起動する。 |
| URL で接続（Streamable HTTP） | `aws` に `"url": "https://knowledge-mcp.global.api.aws"` を指定する。 | `[mcp_servers.aws]` に `url = "https://knowledge-mcp.global.api.aws"` を指定する。どちらも AWS が稼働させているサーバーに接続する。 |
| 設定が効く範囲 | この設定を読み込む `app.mcp_agent` に効く。同じリポジトリの `app.agent` はツールを直接登録している。 | ユーザー共通の設定は複数のプロジェクトで使える。プロジェクト用の設定は、そのプロジェクトを信頼した場合に読み込まれる。 |

**確認結果**　Codex CLI 0.153.4 で、上の設定を `-c` で一時的に渡して `codex mcp get` を実行した。用語集には `transport: stdio`、AWS には `transport: streamable_http` と表示された。ここで確認したのは Codex の設定の読み取りまでで、ツールの実行結果は演習欄の講義エージェントで確認した。

**気づき**　用語集の起動には、このリポジトリの Python モジュール `app.mcp_server` が必要になる。ユーザー共通の設定に同じコマンドを書くと、別の作業ディレクトリではモジュールが見つからない可能性がある。今回の用語集は講座プロジェクトの設定に置き、共通化する場合は Codex の `cwd` に講座リポジトリを指定するのがよい。

**参照した公式ドキュメント**　[OpenAI「Model Context Protocol」](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) ／ [OpenAI「Config basics」](https://learn.chatgpt.com/docs/config-file/config-basic)
