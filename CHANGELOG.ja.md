# 変更履歴

[English](CHANGELOG.md)

## 0.5.1（2026-11-30）

### 修正

- `artgen stop` と TUI の S キーで、App を止められるようにした。Modal が App を止める前に確認を求めるようになり、停止が終わらなかったため、artgen が確認に yes で答える。止められない App があっても残りは止め、失敗した App はそれぞれ表示する。
- `artgen wait` は、失敗した実行や途中でプロセスが止まった実行があると、終了コードが 0 以外になる。以前は、それまでに書いたフォルダを表示して 0 で終わっていた。`gen --out` で始めた実行のために、`--out` も付けられる。
- `artgen wait` が、実行中の記録を書き換えている途中に読んで、早く終わることがなくなった。
- `$100 budget` のように `$` で始まるプロンプトを、文章のまま扱う。以前はモデル名として読み、ジョブが止まっていた。
- LoRA が 10 個を超えると、Anima の 2 回目の描画の下絵ノードを LoRA が置き換えることがあった。10 個を超える LoRA は、GPU を借りる前に止める。
- ローカルの ComfyUI で、同時に並んだ 2 つのジョブが、同じ名前の入力画像を取り違えることがなくなった。アップロードする画像に、中身から作った名前を付ける。
- ローカルの ComfyUI で、HTTP の呼び出しは 120 秒でタイムアウトする。応答しなくなったサーバーを、実行がいつまでも待つことはない。
- Windows で、JSON とテキストのファイルを UTF-8 で読み書きする。日本語のプロンプトで、`workflow.json` の保存に失敗することはなくなった。
- Linux で、`artgen show` に複数のパスを渡せるようにした。
- シート用のフォントのダウンロードは 5 分でタイムアウトする。URL からのダウンロードで接続に失敗したとき、一時ファイルを閉じる。

## 0.5.0（2026-11-30）

### 追加

- Krea 2 でも `control` を使えるようにした。`artgen underlay` で作る深度の下絵 1 枚を、制御用の LoRA（Patil/Krea-2-depth-controlnet、Krea 2 Community License）で効かせる。読み込みにはカスタムノードの facok/comfyui-krea2-controlnet（79ebfd3 に固定）を使う。このノードのリポジトリには LICENSE ファイルがなく、artgen は Modal のイメージに clone するだけで再配布はしない。設定できるのは `strength`（既定は 1.0）だけ。`krea2_hires` では 2 回目の描画にも効く。T4 で動くことを確かめた。
- `FEATURES.md` と `FEATURES.ja.md` に「設定の一覧」を足した。`artgen.toml`、ジョブ、プリセット、画風、`compose.json` に書けるキーを、既定値付きで全部載せた。

### 変更

- Krea 2 で `control` を使えるようにした。2 枚以上の下絵、`start_at`、`end_at`、`type = "openpose"` は、GPU を借りる前に、原因のキーを示して止まる。
- `FEATURES.md` の TUI のスクリーンショットを、SVG から PNG に変えた。SVG は、見る環境によって違うフォントで表示されていた。

## 0.4.0（2026-11-30）

### 追加

- Anima でも `control` を使えるようにした。`artgen underlay` で作る深度の下絵を、ControlNet-LLLite（kohya-ss/Anima-LLLite の depth、非商用ライセンス）で効かせる。既定は strength 1.0、end_at 1.0。下絵は 1 回目と 2 回目の描画に効かせ、顔と手の描き直しには効かせない。ComfyUI 本体の LLLite ノードを使うので、カスタムノードは増えない。T4 では、生成の時間はほとんど増えない。
- 機能ごとの説明を画像付きでまとめた `FEATURES.md`（英語）と `FEATURES.ja.md`（日本語）を追加した。

### 変更

- Anima で `type = "openpose"` の `control` を指定したときと、Krea 2 で `control` を指定したときは、GPU を借りる前に、原因のキーを示して止まるようにした。

## 0.3.0（2026-11-30）

### 追加

- Anima のワークフローを追加した。`anima_t2i`、`anima_turbo_t2i`（10 steps・cfg 1 で、構図を安く探す用）、`anima_hires_detailer`（2 回描き、顔と手を描き直す）の 3 本。
- Anima では、既存の `ref` キーで SnapRef v2s を使えるようにした。`refs`（参照画像を 3 枚まで、1 枚ずつ重みを付けられる）、`ref_mode`（`cs`、`char`、`style`）、`ref_fidelity` も足した。
- `artists` キーを追加した。Anima で Anima-Artist-Mixer を使い、絵師を混ぜる（例: `"1::@a, 2::@b"`）。
- 同梱のモデルに、LoRA の Anima Detail Tweaker を足した。
- Krea 2 Turbo のワークフローを追加した。`krea2_t2i`（fp8）、`krea2_gguf_t2i`（GGUF Q5_1）、`krea2_hires`（モデルで拡大して軽く描き直す。背景の描き込み用）の 3 本で、どれも T4 で動く。
- `artgen compose` を追加した。背景とキャラクターを別々のモデルで描き、キャラクターを背景に重ね、全体をキャラクター側のモデルで描き直す。どの段にも、既にある画像を渡せる。
- `artgen tui` を追加した。出力をサムネイル付きで一覧し、採用か却下かの印を付ける（`<out>/.marks.json` に残る）。ワークフローをツリーで表示し、実行中の生成を進捗バーで見て、Modal の App を止められる。
- ジョブのキーを追加した。`model`（checkpoint か UNET を差し替える）、`scheduler`、`hires` と `detailer`（2 回目以降の描画の `{steps, denoise, cfg}`）。
- 作品のワークフローを、`artgen.toml` の `workflows` で指定したディレクトリに置けるようにした。同梱のものより先に探す。ノード番号の決まりは `docs/workflows.md` に書いた。
- モデルに `arch`（checkpoint や UNET の系統）と `license` を書けるようにした。非商用の重みを使う実行では、注意が表示される。
- `examples/templates/` にモデルの系統ごとのテンプレート（anima、krea2、sdxl）を、`examples/compose.json` に compose のサンプルを置いた。README に作例を載せた。

### 変更

これまで動いていたジョブが止まることがある変更。どれも GPU を借りる前に、原因のキーを示して止まる。

- 存在しないジョブのキーと、プリセットの存在しないキーを、無視せずにエラーにした。
- そのワークフローで使えないキーもエラーにした。たとえば Anima での `control`、2 回目の描画が無いワークフローでの `stages`、`image` が無いときの `denoise` と `mask`、4 つ以上の `control`、`refs` と同時に指定した `ref_weight`。
- `ref` と `control` が使えるかどうかは、モデルの `arch` で決まるようにした。作品で同梱のキーを上書きした checkpoint は、同梱側の `arch` を引き継ぐ。新しく足した checkpoint や UNET で `ref` を使うには、`arch` を書く必要がある。
- `model` と `loras` を、モデル一覧と照らし合わせるようにした。`model` は、ワークフローのモデルと同じ folder・同じ系統のものに限る。`loras` は、`loras` の folder にあるモデルに限る。

### 修正

- ローダーをノードの種類で探すようにした。img2img、inpaint、LoRA、ControlNet が、checkpoint のワークフローだけでなく、UNET のワークフロー（Anima、Krea 2）でも動く。
- URL からのモデルの取得で、ファイル全体をメモリに載せず、ハッシュを計算しながらディスクに書くようにした。失敗したときは途中のファイルを消す。
- ダウンロード用のイメージに numpy を入れた。`strip` の重みを書き直すときに `safetensors` が使う。
- モデルの volume を 1 ファイルごとに保存するようにした。取得の途中で失敗しても、それまでに取得したファイルは残る。
- `repo`、`rev`、`url`、`sha256` を変えた重みは、取り直すようにした。このリリースより前に取得したファイルは、そのまま使う。
- ComfyUI の完了を待つ時間を、固定の 840 秒から `[modal] timeout` に合わせるようにした。モデルの取得には 1 時間まで使える。
- 同じ秒に作られた出力フォルダが上書きし合わないよう、`-2`、`-3` … を付けるようにした。
- ファイル名が同じ 2 枚の入力画像が、互いに置き換わらないようにした。
