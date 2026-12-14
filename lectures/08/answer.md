# 第8回 解答

## 演習

### STEP 1〜3 の判定

`lec08-start`（`9975018`）から始め、`gemini-3.5-flash-lite` に同じ3問を出した。STEP 2 では `app/agent.py` の `INSTRUCTIONS` から出典を指定する1行だけを消し、STEP 3 で元に戻した。

| STEP | MLflow の run 名 | 指示のハッシュ | 段階0 | 段階1の合格数 | 出典付与率 | 判定（終了コード） |
|---|---|---|---|---|---|---|
| 1 | `9975018` | `b922c00126d0` | 28件合格 | 3/3 | 100% | 合格（0） |
| 2 | 出典の指示なし | `f5b3ae3f5037` | 28件合格 | 0/3 | 0% | 不合格（1） |
| 3 | 元に戻した | `b922c00126d0` | 28件合格 | 3/3 | 100% | 合格（0） |

### STEP 2 で不合格になった原因

MLflow で STEP 1 と 2 を比べると、モデルの版、ツール、検索索引、検索件数の設定、評価セットは同じだった。回答条件のうち変わったのは `instructions_sha` だけで、未コミットの編集を示す `git_dirty` も STEP 2 だけ `True` だった。

第1問の `search_materials` のトレースを見ると、どちらも「AIエンジニアリング 5つの工程」で検索し、第1回の p.34、54、51、53、32 を同じ順に取得していた。STEP 1 では「問題設定」に「第1回・PDF p.34」と付いた。STEP 2 では冒頭に「第1回資料（ページ34、54など）」と書いたため、ページに言及していても正規表現に一致しなかった。

3問とも検索に成功し、検索エラーは0件だった。「出典」と「根拠の回」はどちらも同じ正規表現で取り出した回番号を使う。出典の書式を指定する行を消した結果、回番号を抽出できず、2項目が同時に不合格になった。指示を戻すと両方とも回復した。

### 気づき

通常テストは、決められた回答に対してルールが正しく動くことを確かめられる。実際のモデルが指示を受けてどんな書式で答えるかは、段階1で初めて確認できた。今回の出典付与率0%は、3問とも指定の書式を満たさなかったという意味で、回答内容の正誤は別に評価する必要がある。

STEP 1 の第3問では API が2回 503 を返し、自動再試行で合格した。記録された平均応答時間は2.66秒だが、再試行の待ち時間は含まれていない。利用者の待ち時間を評価するなら、最初の試行からの経過時間も測りたい。

## 宿題

**取り組んだレベル　発展**

### やったこと

配布された [gate.yml](gate.yml) を [.github/workflows/gate.yml](../../.github/workflows/gate.yml) に置き、fork の Actions に `GEMINI_API_KEY` を登録した。[検証用 PR #8](https://github.com/kanzoujapan/lecture-ai-engineering-2026/pull/8)（`lec08-gate-test` → `lec08`）で演習と同じ1行を消し、チェックが失敗するのを待ってから `git revert` で復元した。

### 結果

| 検証用ブランチの変更 | 段階0のテストと変更検出 | 段階1の合格数 | 出典付与率 | PR のチェック |
|---|---|---|---|---|
| `55125f6` で削除 | 28件合格、指示が変化 | 0/3 | 0% | [失敗（✗）](https://github.com/kanzoujapan/lecture-ai-engineering-2026/actions/runs/49236821199/job/151473584081) |
| `93b41d2` で復元 | 28件合格、変化なし | 3/3 | 100% | [成功（✓）](https://github.com/kanzoujapan/lecture-ai-engineering-2026/actions/runs/49237108569/job/151474524465) |

削除後は `lec01-5steps`、`lec02-lora`、`lec03-loop` の全問で「検索」「検索エラーなし」が通り、「出典」「根拠の回」が落ちた。段階1の終了コードは1で、PR に「All checks have failed」と表示された。復元後は自動で再実行され、3問とも4項目に合格し、表示が「All checks have passed」に変わった。最後に `lec08` との差分が0件になったことを確認し、検証用 PR はマージせずに閉じた。

### 気づき・疑問

失敗時も PR にマージボタンが表示されていた。今回の `lec08` はブランチ保護が無効で、実際に確認できたのはチェックの失敗までだった。チームで運用するなら次の2点を分けて対策したい。

- **合格をマージ条件にする。** [ブランチ保護](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)で `gate` を必須にする。ただし、雛形ではキーが空だと段階1を省略して警告だけで終わる。退行検査も必須にする場合は、信頼できる実行環境で3問すべての判定が完了したことを確認し、未実行のまま通さないようにする。
- **判定基準を守る。** 例えば、指示の変更と同じ PR で出典チェックを消せば、今回の退行を見逃す。マージ先の [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) で `.github/`（CODEOWNERS 自体を含む）、`app/gate.py`、`data/eval/`、`tests/` に評価担当者を指定し、ブランチ保護で変更者以外の担当者の承認を必須にする。
