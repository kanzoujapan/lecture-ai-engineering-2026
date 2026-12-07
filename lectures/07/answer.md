# 第7回　AWSへのデプロイと段階的な切り替え

## 演習

講座用SSOの `Student` ロールと対象アカウントの一致を確認し、米国東部（バージニア北部）で作業した。受講者1名を許可した構成で、フロントエンドのビルドと `terraform validate` に成功した。

### STEP 3　初回の変更計画

`Plan: 36 to add, 0 to change, 0 to destroy.`　Lambda に付与する推論権限は `bedrock:InvokeModel` と `bedrock:InvokeModelWithResponseStream`。共有ロールを使うための `sts:AssumeRole` は講座指定のロールに限られていた。

```text
  # aws_lambda_function.chat will be created
  + resource "aws_lambda_function" "chat" {
      + architectures                  = (known after apply)
      + arn                            = (known after apply)
      + code_sha256                    = (known after apply)
      + filename                       = "./.build/chat_lambda.zip"
      + function_name                  = "simplechat-chat"
      + handler                        = "index.lambda_handler"
      + id                             = (known after apply)
      + invoke_arn                     = (known after apply)
      + last_modified                  = (known after apply)
      + memory_size                    = 128
      + package_type                   = "Zip"
      + publish                        = false
      + qualified_arn                  = (known after apply)
      + qualified_invoke_arn           = (known after apply)
      + region                         = "us-east-1"
      + reserved_concurrent_executions = -1
      + response_streaming_invoke_arn  = (known after apply)
      + role                           = (known after apply)
      + runtime                        = "python3.14"
      + signing_job_arn                = (known after apply)
      + signing_profile_version_arn    = (known after apply)
      + skip_destroy                   = false
      + source_code_hash               = "brxEawySDbKyPxuBaYHMWxOTTst568fAsfmeVyulcu0="
      + source_code_size               = (known after apply)
      + tags_all                       = {
          + "Environment" = "Dev"
          + "ManagedBy"   = "Terraform"
          + "Project"     = "simplechat"
        }
      + timeout                        = 30
      + version                        = (known after apply)

      + environment {
          + variables = {
              + "MODEL_ID"                = "us.amazon.nova-lite-v1:0"
              + "SHARED_BEDROCK_ROLE_ARN" = "arn:aws:iam::<ACCOUNT_ID>:role/simplechat-shared-bedrock"
            }
        }

      + ephemeral_storage (known after apply)

      + logging_config (known after apply)

      + tracing_config (known after apply)
    }
```

### STEP 4・5　配信と認証

`Apply complete! Resources: 36 added, 0 changed, 0 destroyed.`

CloudFront 配信IDは `E234KK45EV2AT9`。配信したHTMLでチャット画面と `/config.js` の読み込みを確認した。トークンを付けずに同じ `POST /chat` を呼ぶと `HTTP/2 401` が返った。

受講者本人がログインして「日本の首都を漢字二文字で答えてください。」と送信した。12月7日 16:37:23（日本時間）のCloudWatchログで、Nova Liteが「東京」と答えたあとに説明を続けたことを確認した。首都は正答だったが、二文字の指定には従わなかった。入力13・出力188トークン、Lambdaの実行時間は1820.34 msだった。

```text
Using model: us.amazon.nova-lite-v1:0
Bedrock response: {"output": {"message": {"content": [{"text": "日本の首都は「東京」です。東京は「とうきょう」と読みます。東京は、日本の政治、経済、文化の中心地であり、世界有数の大都市です。東京は「東」と「京」の二文字から成り、「東の京」つまり「東の都」を意味しています。東京は、古くは「江戸」として知られ、江戸時代には徳川将軍家の居城があり、その後明治維新を経て、1868年に東京と改称されました。東京は、数多くの観光名所や文化施設があり、また、様々な食べ物やショッピングを楽しむことができます。東京は、新宿、渋谷、銀座、秋葉原、原宿などの有名な地域や、東京スカイツリーや東京タワーなどの象徴的な建物で知られています。"}], "role": "assistant"}}, "stopReason": "end_turn", "usage": {"inputTokens": 13, "outputTokens": 188, "totalTokens": 201, "cacheReadInputTokenCount": 0, "cacheWriteInputTokenCount": 0}}
REPORT RequestId: 2e618b4d-d7ff-48b3-9633-027e7098d9d1    Duration: 1820.34 ms    Billed Duration: 1821 ms    Memory Size: 128 MB    Max Memory Used: 90 MB
```

## 宿題

**進捗**　講座用AWSで初回デプロイ、入力上限変更、発展1のGemini接続を実測。発展2-1では受講者本人がNova Microへの10%配信を適用した。初回と追加測定を合わせて90件の結果を得た。

### 基礎

CloudFront から画面を配信し、S3 の静的ファイルは CloudFront の署名付きリクエストで取得する。画面の URL はログイン前でも開ける。API Gateway は `POST /chat` で Cognito のトークンを検証する。サインアップは管理者に限定され、招待された利用者がログインできる。Lambda が Bedrock を呼び、CloudWatch Logs にモデル名・トークン数・実行時間を残す。

米国東部のNova Liteの推論料は、1,000トークンあたり入力0.00006ドル、出力0.00024ドル。100人が1日10問を月20日送り、1問あたりの使用量が今回のブラウザ送信と同じなら、月の推論料は 20,000 × (13 × 0.00006 + 188 × 0.00024) ÷ 1,000 = **0.918ドル**になる。今回は二文字で答えるよう頼んでも出力が188トークンに達したため、質問文の長さだけで利用料を見積もると過小評価になる。無料枠適用前の試算で、配信・API・Lambda・ログなどの料金は別途かかる。[AWS米国東部の料金表](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.csv)

### 実装

長い入力をモデル呼び出し前に拒否するため、`MAX_MESSAGE_CHARS` を4,000文字から1,000文字に下げる。この定数は過去の各発言にも効くため、以前は送信できた履歴を引き継ぐとエラーになる場合がある。ローカルでモデルをモックにして境界値を確認した。変更後は1,000文字でHTTP 200、1,001文字でHTTP 400になり、後者ではモデルの呼び出しが0回だった。

AWS上でも、Lambdaに同じ1,001文字の質問を送って比較した。入力上限の変更時と復元時のplanはいずれも `Plan: 0 to add, 1 to change, 0 to destroy.` で、変わるリソースは `aws_lambda_function.chat` のみだった。

| 設定 | 入力 | Lambdaが返したHTTPステータス・結果 |
|---|---:|---|
| 変更前・上限4,000文字 | 1,001文字 | 200、東京と回答。 |
| 変更後・上限1,000文字 | 1,001文字 | 400、`message must be at most 1000 characters`。ログは入力エラーで終了した。 |
| 同じ設定で境界を確認 | 1,000文字 | 200、東京と回答。Bedrock の入力346・出力10トークンを記録した。 |
| 復元後・上限4,000文字 | 1,001文字 | 200、同じ質問に再び東京と回答。 |

### 発展1　Gemini APIへの接続

講座の `gemini-3.5-flash-lite` を使用した。画面との会話履歴では `assistant` を保ち、Googleに送るときに `model` に変換した。認証には `x-goog-api-key` ヘッダーを使う。回答は `candidates[0].content.parts` の表示用テキストをつなぎ、`finishReason` と `usageMetadata` をログに残す。[GoogleのAPI仕様](https://ai.google.dev/api/generate-content)

| Googleの実APIに送った内容 | 観測した結果 |
|---|---|
| Bedrock と同じ `content` フィールドに「日本の首都を漢字二文字で答えてください。」を入れた | HTTP 400 `INVALID_ARGUMENT`。エラーは `contents[0]` の `content` が不明と示した。 |
| 同じ質問を `parts` に入れた | HTTP 200、回答「東京」、合計13トークン。 |
| ローカルからLambdaハンドラーを実行。会話で「若葉」を伝え、最後に合言葉を質問した | 回答「若葉」、入力28・出力2トークン、終了理由 `STOP`。画面に返す履歴は `user → assistant → user → assistant` の順を保った。 |

`assistant` をそのまま付けたリクエストも今回のAPIではHTTP 200だった。400の原因は本文のフィールド名と切り分けられた。Lambda用の実装では、Terraform はシークレットのARNを参照し、実行ロールはその1件について `GetSecretValue` を持つ。キーの値は実行時に読み出して再利用する。[発展1の実装](https://github.com/kanzoujapan/lecture-ai-engineering-2026/commit/f1fc4dd)

AWS上では `Plan: 1 to add, 1 to change, 1 to destroy.`。Geminiキー読取用のポリシーを追加し、Lambdaのコードと環境変数を更新し、Bedrock呼び出し用のポリシーを削除した。保存したplanを適用後、同じ合言葉の質問を講座のLambdaから送ると、HTTP 200で「若葉」と返った。実行ログは次のとおり。Bedrockの変更前にも同じ履歴を渡したところ、今回は「前回の合言葉は教えることができません」と答えた。どちらも1回分の観測で、正答率の比較には使えない。

```text
Gemini response: {"model": "gemini-3.5-flash-lite", "finishReason": "STOP", "usage": {"promptTokenCount": 28, "candidatesTokenCount": 2, "totalTokenCount": 30, "promptTokensDetails": [{"modality": "TEXT", "tokenCount": 28}], "serviceTier": "standard"}}
REPORT RequestId: 7dffb9e0-4bcb-47e4-a2b0-47171b4644c2    Duration: 2879.61 ms    Billed Duration: 3212 ms    Memory Size: 128 MB    Max Memory Used: 91 MB    Init Duration: 331.63 ms
```

発展1の検証後にコードとモデル設定を戻した。復元時も `Plan: 1 to add, 1 to change, 1 to destroy.`。キー読取権限が外れ、Lambdaが再びHTTP 200を返し、ログに `Using model: us.amazon.nova-lite-v1:0` が出た。続く `terraform plan` は `No changes. Your infrastructure matches the configuration.` だった。

### 発展2　カナリア公開と切り戻し

事前に決めた切り替え条件は、両版でエラー0件、新版のウォーム実行時間の中央値が旧版の2倍以内、同じ質問に正しく最後まで答えることとする。新版のウォーム実行が3件未満なら、追加で呼び出してから判断する。

`live` エイリアスを経由して公開済みの2版に配分するTerraform構成を用意した。プロバイダーをモックにした4件のテストで、初期状態では単一の公開版に100%、カナリアが旧版90%・新版10%、切り戻しが旧版100%、同じ版を配分先と切り替え先に指定すると失敗することを確認した。[発展2の構成](https://github.com/kanzoujapan/lecture-ai-engineering-2026/commit/edaf98f)

2-1の開始時点で、講座用の `Student` ロールと対象アカウントが一致し、Nova Liteの構成で `terraform plan` が `No changes.` を返すことを確認した。続いて、API Gateway が公開版を指す `live` エイリアス経由で呼び出すように設定し、次のplanを保存した。削除2件の内訳はAPI GatewayのデプロイとLambda呼び出し許可の置き換えである。

```text
  # aws_api_gateway_deployment.chatbot must be replaced
  # aws_api_gateway_integration.chat_post will be updated in-place
  # aws_api_gateway_stage.prod will be updated in-place
  # aws_lambda_alias.live will be created
  # aws_lambda_function.chat will be updated in-place
  # aws_lambda_permission.api_gateway must be replaced
Plan: 3 to add, 3 to change, 2 to destroy.
```

受講者本人がこのplanを確認して適用した。結果は `Apply complete! Resources: 3 added, 3 changed, 2 destroyed.`。AWSで `live` の向き先が版1、追加配分が空、版1のモデルが `us.amazon.nova-lite-v1:0` であることを確認した。

エイリアス導入後、受講者が画面から「1足す1は？」と送った。16:45:54（日本時間）の版1のログでNova Liteが「1 足す 1 は 2 です。」と回答したことを確認した。次に、旧版を版1に固定し、Nova Microを使う新版に10%を配る計画を保存した。結果は `Plan: 0 to add, 2 to change, 0 to destroy.` で、変更対象は `aws_lambda_function.chat` と `aws_lambda_alias.live` のみだった。

受講者本人が保存済みのplanを適用し、[集計スクリプト](measure_canary.py) で30回呼び出した。AWS上の `live` は版1を主に指し、版2の重みは0.1だった。初回は30件すべてが版1に届き、エラー0件、正常終了30件、ウォーム実行時間の中央値は535.9 msだった。独立に10%で振り分けると仮定した場合、30件すべてが旧版に届く確率は 0.9³⁰ ≈ 4.2% である。新版の実測がなく、ここでは切り替えを判断できない。

初回の表では都市名の正答順が0件と表示された。回答例には「北海道・青森県・岩手県の県庁所在地は、札幌市・青森市・盛岡市です」とある。集計が「青森県」の最初の2文字を回答の「青森」と数えていたため、県名を除いて再集計した。同じ30件で三都市の並びは30件とも正しかった。この列は都市名の有無と順序を評価する。句読点などの書式は評価対象外とした。

初回30件に続き、Codexが同じ質問を30件ずつ2回追加し、新版のウォーム実行が3件以上になったところで止めた。中央値は初回と追加分の各実行時間から計算し、コールドスタート1件を除いた。

| 版・モデル | 呼び出し | HTTP・関数エラー | 正常終了 | 3都市が指定順 | ウォーム件数 | ウォーム中央値 |
|---|---:|---:|---:|---:|---:|---:|
| 1・Nova Lite | 85 | 0 | 85 | 85 | 85 | 565.15 ms |
| 2・Nova Micro | 5 | 0 | 5 | 5 | 4 | 632.00 ms |

新版は旧版の1.12倍の時間で、事前に決めた2倍以内に収まった。新版の5件はすべて「札幌市、青森市、盛岡市」を正しい順に含んだ。ただし1件は同じ回答の中で、北海道の所在地は「特に定められておらず、札幌市が事実上の中心都市」と説明した。道庁所在地は札幌市であり、この補足は誤解を招く。都市名の順序だけを採点すると、この問題を見逃す。[国立公文書館アジア歴史資料センター「北海道」](https://www.jacar.go.jp/exhibition/glossary/term3/0010-0030-0040-0020-0030-0010.html)

### AIの利用と本人確認

Codex が実装・テスト・コマンド実行と記録の整理を担当した。受講者本人が講座用AWSポータルとチャット画面にログインし、首都を尋ねる質問を送信した。Codexがその質問と同じ実行の応答・使用量をCloudWatchで照合した。

## 片付け

発展課題を継続するため、実測と提出を終えたあとでアプリ、state用バケット、発展1のシークレットを片付ける。
