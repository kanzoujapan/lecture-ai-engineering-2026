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

ブラウザからの認証済み送信は確認待ち。次は、初回構成でLambdaを直接呼び出した際のログ（12月7日 16:24 JST）。同じ質問を入力上限の実装でも使用した。

```text
Using model: us.amazon.nova-lite-v1:0
Bedrock response: {"output": {"message": {"content": [{"text": "日本の首都は「東京」です。"}], "role": "assistant"}}, "stopReason": "end_turn", "usage": {"inputTokens": 346, "outputTokens": 10, "totalTokens": 356, "cacheReadInputTokenCount": 0, "cacheWriteInputTokenCount": 0}}
REPORT RequestId: c1e698a0-8bcb-42c1-8a99-f9e97a79efb5    Duration: 2653.40 ms    Billed Duration: 3012 ms    Memory Size: 128 MB    Max Memory Used: 90 MB    Init Duration: 358.33 ms
```

## 宿題

**進捗**　講座用AWSで初回デプロイ、入力上限変更、発展1のGemini接続を実測。発展2はTerraform構成と事前テストまで。

### 基礎

CloudFront から画面を配信し、S3 の静的ファイルは CloudFront の署名付きリクエストで取得する。画面の URL はログイン前でも開ける。API Gateway は `POST /chat` で Cognito のトークンを検証する。サインアップは管理者に限定され、招待された利用者がログインできる。Lambda が Bedrock を呼び、CloudWatch Logs にモデル名・トークン数・実行時間を残す。

米国東部の Nova Lite オンデマンド単価は入力1,000トークンあたり0.00006ドル、出力1,000トークンあたり0.00024ドル。月間質問数は100人 × 1日10問 × 20日で20,000問と仮定する。比較用に、Lambdaへ直接送った1,001文字の質問では入力346・出力10トークンだった。仮に月の全質問がこの長さなら、20,000 × (346 × 0.00006 + 10 × 0.00024) ÷ 1,000 = **月0.4632ドル**。無料枠を差し引く前の推論料で、Lambda・API Gateway・配信・ログの料金は別途かかる。[AWS米国東部の料金表](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.csv)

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

実測時には、[集計スクリプト](measure_canary.py) で `live` を30回呼び、実行版・HTTPステータス・終了理由・ウォーム実行時間を照合する。地名が指定順かを自動チェックし、表示された回答例も読む。

### AIの利用と本人確認

Codex が実装・テスト・コマンド実行と記録の整理を担当した。受講者本人が講座用AWSポータルにログインした。

## 片付け

発展課題を継続するため、実測と提出を終えたあとでアプリ、state用バケット、発展1のシークレットを片付ける。
