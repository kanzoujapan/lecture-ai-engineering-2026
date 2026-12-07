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

## 宿題

**進捗**　初回デプロイ済み。以下ではAWSでの観測、ローカルでの検証、今後の判定条件を区別した。

### 基礎

CloudFront から画面を配信し、S3 の静的ファイルは CloudFront の署名付きリクエストで取得する。画面の URL はログイン前でも開ける。API Gateway は `POST /chat` で Cognito のトークンを検証する。サインアップは管理者に限定され、招待された利用者がログインできる。Lambda が Bedrock を呼び、CloudWatch Logs にモデル名・トークン数・実行時間を残す。

米国東部の Nova Lite オンデマンド単価は入力1,000トークンあたり0.00006ドル、出力1,000トークンあたり0.00024ドル。月間質問数は100人 × 1日10問 × 20日で20,000問と仮定する。画面からの1問の実測を使い、推論費を算出する。[AWS米国東部の料金表](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.csv)

### 実装

長い入力をモデル呼び出し前に拒否するため、`MAX_MESSAGE_CHARS` を4,000文字から1,000文字に下げる。この定数は過去の各発言にも効くため、以前は送信できた履歴を引き継ぐとエラーになる場合がある。ローカルでモデルをモックにして境界値を確認した。変更後は1,000文字でHTTP 200、1,001文字でHTTP 400になり、後者ではモデルの呼び出しが0回だった。

### 発展1　Gemini APIへの接続

講座の `gemini-3.5-flash-lite` を使用した。画面との会話履歴では `assistant` を保ち、Googleに送るときに `model` に変換した。認証には `x-goog-api-key` ヘッダーを使う。回答は `candidates[0].content.parts` の表示用テキストをつなぎ、`finishReason` と `usageMetadata` をログに残す。[GoogleのAPI仕様](https://ai.google.dev/api/generate-content)

| Googleの実APIに送った内容 | 観測した結果 |
|---|---|
| Bedrock と同じ `content` フィールドに「日本の首都を漢字二文字で答えてください。」を入れた | HTTP 400 `INVALID_ARGUMENT`。エラーは `contents[0]` の `content` が不明と示した。 |
| 同じ質問を `parts` に入れた | HTTP 200、回答「東京」、合計13トークン。 |
| ローカルからLambdaハンドラーを実行。会話で「若葉」を伝え、最後に合言葉を質問した | 回答「若葉」、入力28・出力2トークン、終了理由 `STOP`。画面に返す履歴は `user → assistant → user → assistant` の順を保った。 |

`assistant` をそのまま付けたリクエストも今回のAPIではHTTP 200だった。400の原因は本文のフィールド名と切り分けられた。Lambda用の実装では、Terraform はシークレットのARNを参照し、実行ロールはその1件について `GetSecretValue` を持つ。キーの値は実行時に読み出して再利用する。[発展1の実装](https://github.com/kanzoujapan/lecture-ai-engineering-2026/commit/f1fc4dd)

### 発展2　カナリア公開と切り戻し

事前に決めた切り替え条件は、両版でエラー0件、新版のウォーム実行時間の中央値が旧版の2倍以内、同じ質問に正しく最後まで答えることとする。新版のウォーム実行が3件未満なら、追加で呼び出してから判断する。

`live` エイリアスを経由して公開済みの2版に配分するTerraform構成を用意した。プロバイダーをモックにした4件のテストで、初期状態が新版100%、カナリアが旧版90%・新版10%、切り戻しが旧版100%、同じ版を配分先と切り替え先に指定すると失敗することを確認した。[発展2の構成](https://github.com/kanzoujapan/lecture-ai-engineering-2026/commit/edaf98f)

実測時には、[集計スクリプト](measure_canary.py) で `live` を30回呼び、実行版・HTTPステータス・終了理由・ウォーム実行時間を照合する。地名が指定順かを自動チェックし、表示された回答例も読む。

### AIの利用と本人確認

Codex が実装・テスト・コマンド実行と記録の整理を担当した。受講者本人が講座用AWSポータルにログインした。

## 片付け

発展課題を継続するため、実測と提出を終えたあとでアプリ、state用バケット、発展1のシークレットを片付ける。
