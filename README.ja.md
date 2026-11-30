# artgen

[English](README.md)

設定画と構図の参照を作るための、コマンドラインの画像パイプライン。ComfyUI を [Modal](https://modal.com) の GPU で動かして生成と編集を行い、ポーズの下絵は手元の CPU で Blender を使って描く。特定の作品には依存せず、作品ごとの設定は `artgen.toml` に書く。

機能ごとの説明は、画像付きで [FEATURES.ja.md](FEATURES.ja.md) にまとめた。

## 作例

T4 で、低い解像度・1 枚ずつ描いた試し描き。時間はジョブ 1 本あたりで、初回のモデルの読み込みを含む。動作確認のために描いたもので、プロンプトや設定は詰めていない。画質は参考程度に見てほしい。

| `anima_t2i`（107 秒） | `anima_turbo_t2i`（14 秒） | `anima_hires_detailer`（133 秒） | `ref` の SnapRef `char`（93 秒） |
| --- | --- | --- | --- |
| ![anima_t2i](docs/gallery/anima_t2i.jpg) | ![anima_turbo_t2i](docs/gallery/anima_turbo_t2i.jpg) | ![anima_hires_detailer](docs/gallery/anima_hires_detailer.jpg) | ![snapref char](docs/gallery/snapref_char.jpg) |

SnapRef の例は、左端の `anima_t2i` の画像を参照画像にして、別の場面に置いたもの。

| `krea2_t2i`（73 秒） | `krea2_hires`（75 秒） | `artgen compose` 重ねた直後 | `artgen compose` 描き直し後（全体で 125 秒） |
| --- | --- | --- | --- |
| ![krea2_t2i](docs/gallery/krea2_t2i.jpg) | ![krea2_hires](docs/gallery/krea2_hires.jpg) | ![composite](docs/gallery/compose_composite.jpg) | ![blend](docs/gallery/compose_blend.jpg) |

compose の例は、背景に `krea2_hires` の画像、キャラクターに `anima_t2i` の画像を使い、Anima で描き直したもの。

| 深度の下絵 | `anima_t2i`、`control` なし（65 秒） | `control` あり（37 秒） | `krea2_t2i`、`control` なし（76 秒） | `control` あり（31 秒） |
| --- | --- | --- | --- | --- |
| ![下絵](docs/gallery/anima_depth_underlay.jpg) | ![Anima、control なし](docs/gallery/anima_depth_none.jpg) | ![Anima、control あり](docs/gallery/anima_depth.jpg) | ![Krea 2、control なし](docs/gallery/krea2_depth_none.jpg) | ![Krea 2、control あり](docs/gallery/krea2_depth.jpg) |

どちらのモデルも、`control` のありとなしの 2 枚はプロンプトと seed が同じ。深度の下絵を使うと、剣と体の位置が下絵に寄る。Krea 2 のほうが、Anima より強く下絵に従う。

## インストール

Python 3.13 が必要（bpy 5.2 LTS が 3.13 用しかないため）。

おすすめは [mise](https://mise.jdx.dev) で入れる方法。作品の `mise.toml` に次を書いておけば、その作品のディレクトリで `mise install` を実行するだけで入る。`version = "latest"` なので、`mise upgrade` で最新の版に上がる。

```toml
[tools]
"pipx:git+ssh://git@github.com/narusenia/artgen-cli.git" = { version = "latest", uvx_args = "--python 3.13" }
```

mise を使わない場合は、uv で直接入れる。

```bash
uv tool install --python 3.13 git+ssh://git@github.com/narusenia/artgen-cli.git
```

続けて、マシンごとに 1 回だけ次を実行する。

```bash
artgen auth    # Modal にログインする（対話）
artgen check   # T4 を数秒借りて、GPU を使えるか確かめる
```

## コマンド

| コマンド | すること |
| --- | --- |
| `artgen gen` | Modal の ComfyUI で生成する。`--backend local` を付けると手元の ComfyUI で生成する。入力は `--preset <人物>/<名前>`、`--prompt`、まとめて流すなら `--jobs <file.json>`。`--dry-run` は展開したジョブを表示して止まる |
| `artgen edit <画像> "<指示>"` | P-H3-Image（`ph3_edit`）で、指示どおりに画像を直す。`--images` で、指示の中で `<Picture 2>` … と呼ぶ画像を足す。初回に約 20GB の重みを取得する。T4 で `--megapixels 1` なら約 3 分半 |
| `artgen compose <compose.json>` | 背景とキャラクターを別々のモデルで描いて重ね、1 枚の絵に仕上げる（[背景とキャラクターの合成](#背景とキャラクターの合成)） |
| `artgen tui` | 作者向けの画面。出力の確認と採否の記録、ワークフローの表示、実行の監視を行う（[TUI](#tui)） |
| `artgen wait` | バックグラウンドで実行した `gen` が終わるまで待ち、出力フォルダを表示する。失敗した実行や途中で止まった実行があれば、終了コードが 0 以外になる。`gen` に `--out` を付けたときは、同じ `--out` を付ける。エージェント向け |
| `artgen stop` | Modal のアカウントで動いている artgen の App をすべて止める |
| `artgen underlay <shot.json>` | 撮影指示から深度と OpenPose の下絵を描く（手元の CPU） |
| `artgen sheet <sheet.toml>` | 設定画に見出し・注記・項目表・配色見本を重ねる |
| `artgen show <path>...` | 画像やフォルダを OS のビューアで開く |
| `artgen auth` / `artgen check` | Modal へのログイン / GPU の確認 |
| `artgen skill [--install DIR]` | エージェント向けの Skill を表示する。`DIR/artgen/SKILL.md`（例: `.claude/skills`）に書き出すこともできる |

オプションは `artgen <コマンド> --help` で確認できる。

## 作品の設定

artgen は今いるフォルダから上へたどって `artgen.toml` を探す。パスはこのファイルからの相対パスで書く。どのキーも省略できる。

```toml
out = "art/out"            # 生成した画像
prompts = "art/prompts"    # 採用したプロンプト（_style.toml と <人物>.toml）
poses = "art/poses"        # 追加のポーズの棚。同梱の棚より先に探す
workflows = "art/workflows"  # 追加の ComfyUI ワークフロー（API 形式）。同梱のものより先に探す

[comfy]
backend = "modal"          # "modal" か "local"（自分で起動した ComfyUI）
url = "http://127.0.0.1:8188"  # 手元の ComfyUI

[modal]
gpu = "T4"                 # 既定の GPU
gpus = ["T4", "L4"]        # --gpu やプリセットの gpu で使ってよい GPU
max_apps = 1               # Modal のアカウントで同時に動かしてよい artgen の App の数
timeout = 900              # ComfyUI のコンテナ 1 つの制限時間（秒）
scaledown = 30             # 使っていないコンテナを残す時間（秒）

[gen]                      # artgen gen の既定値。コマンドで指定した値が優先される
workflow = "sdxl_txt2img"  # 同梱のワークフローは下の表を参照
width = 832
height = 1216
n = 2
negative = ""
```

`max_apps` は、どのマシン・どの作品から起動した App も数える。上限に達していると、`gen` と `check` は起動しない。`artgen wait` で終わるのを待つか、`artgen stop` で止める。

### 手元の ComfyUI

`backend = "local"`（または `--backend local`）にすると、`gen` は `url` の ComfyUI にワークフローを送り、Modal の App は使わない。その ComfyUI には、Modal のイメージ（`src/artgen/remote.py`）と同じ custom node と、使うモデルを、下のモデル一覧と同じ名前で置いておく。

### モデル

同梱のモデル一覧は [src/artgen/models.toml](src/artgen/models.toml)。ワークフローはモデルをキー（`$checkpoint`）で参照する。作品の `artgen.toml` に同じキーの `[[model]]` を書けば差し替えられ、新しいキーも足せる。

```toml
[[model]]
key = "checkpoint"                       # 同梱の checkpoint を差し替える
folder = "checkpoints"                   # ComfyUI のモデルフォルダの種類
repo = "OnomaAIResearch/Illustrious-XL-v2.0"
file = "Illustrious-XL-v2.0.safetensors"
# rev = "<commit>"                       # 版の固定。url = "https://…" と sha256 = "…" でも書ける
```

Modal では、実行ごとに、ワークフローが使うモデルだけを `artgen-models` の volume の `/models/<folder>/<file>` に取得する。取得は 1 回だけで、2 回目からは volume のものを使う。

主モデル（checkpoint や UNET）には `arch`（`sdxl`、`anima`、`krea2`）を書ける。`ref` がどの仕組みで効くかと、ジョブで使えるキーは `arch` で決まる。作品で足した checkpoint や UNET にも書いておく。

`license` には重みのライセンスを書く。非商用（non-commercial）と書かれたモデルを使うと、実行のたびに注意が表示される。Anima や SnapRef など、同梱のモデルでこの条件があるものは `models.toml` に書いてある。

### 同梱のワークフロー

| ワークフロー | モデル | 内容 |
| --- | --- | --- |
| `sdxl_txt2img` | NoobAI-XL（SDXL） | 1 回描く |
| `sdxl_hires_detailer` | NoobAI-XL（SDXL） | 2 回描き、顔と手を描き直す |
| `sdxl_hires_eyes` | NoobAI-XL（SDXL） | `sdxl_hires_detailer` に加えて、モデルで拡大し、目も描き直す |
| `anima_t2i` | Anima base v1.0 | 30 steps、cfg 4。`ref`（SnapRef）と `artists` を使える |
| `anima_turbo_t2i` | Anima Turbo v1.1 | 10 steps、cfg 1。構図を安く探す用。選んだ構図は base で描き直す |
| `anima_hires_detailer` | Anima base v1.0 | 2 回描き、顔と手を描き直す |
| `krea2_t2i`、`krea2_gguf_t2i` | Krea 2 Turbo（12B） | 8 steps、cfg 1。negative は効かない。重みは fp8 か GGUF Q5_1。まず T4 で試し、メモリが足りなければ L4 を使う |
| `krea2_hires` | Krea 2 Turbo | モデルで 1.5 倍に拡大し、軽く描き直す（denoise 0.35）。背景の描き込み用 |
| `ph3_edit` | P-H3-Image | 指示で画像を直す（`artgen edit`） |
| `post` | — | `image` に `upscale` と `rembg` だけをかける |

## ジョブのキー

ジョブ（`--jobs`、プリセット、コマンド）には、プロンプト・大きさ・シードのほかに次のキーを書ける。

| キー | すること |
| --- | --- |
| `ref`、`ref_*` | 参照画像。SDXL では IP-Adapter、Anima では SnapRef で効く |
| `refs`、`ref_mode`、`ref_fidelity` | Anima だけ。参照画像を 3 枚まで `[{image, weight}]` で渡す。モードは `cs`（キャラクターと画風）、`char`（キャラクター）、`style`（画風だけ） |
| `artists` | Anima だけ。Anima-Artist-Mixer で絵師を混ぜる。`"@a, @b"`、重みを付けるなら `"1::@a, 2::@b"` |
| `image`、`denoise` | img2img。`image` を `denoise`（既定 0.55）で描き直す |
| `mask` | `image` の中を塗り直す（inpaint）。白い所を描き直す（`denoise` の既定は 0.9） |
| `control` | 下絵。`[{image, type = "depth" \| "openpose", strength, start_at, end_at}]`。SDXL では ControlNet を使う。Anima では `depth` だけで、ControlNet-LLLite を使う（既定は strength 1.0、end_at 1.0）。Krea 2 では `depth` の下絵 1 枚だけで、制御用の LoRA を使う。設定できるのは `strength`（既定は 1.0）だけ |
| `upscale` | アップスケーラーで、この倍率に拡大する |
| `rembg` | 背景を抜いて透過 PNG にする |
| `style` | `<prompts>/styles/<名前>.toml`（positive、negative、loras）の画風。プロンプトの前に付く |
| `loras` | `[{model, strength}]`。`folder = "loras"` の `[[model]]` で宣言した LoRA。`trigger` の語がプロンプトに入る。画風の LoRA と合わせて 10 個まで |
| `images`、`megapixels` | `ph3_edit` だけ。追加の画像と、直す大きさ（既定 4 メガピクセル） |
| `model` | ワークフローの checkpoint か UNET を差し替える `[[model]]` のキー。同じ folder のモデルに限る |
| `steps`、`cfg`、`sampler`、`scheduler` | サンプリングの設定。`steps` は 1 回目の描画だけ、ほかはすべての描画にかかる |
| `hires`、`detailer` | `{steps, denoise, cfg}`。2 回目の描き直しと、顔・手・目の描き直しの設定 |
| `stages` | 1 回目と 2 回目の途中の絵も保存する（hires のワークフロー） |

存在しないキーや、そのワークフローで使えないキーがあると、GPU を借りる前に止まる。

`post` ワークフローは `image` を読み込み、`upscale` と `rembg` だけをかける。例: `artgen gen --workflow post --image a.png --upscale 2 --rembg`

## 背景とキャラクターの合成

`artgen compose <compose.json>` は、背景とキャラクターを別々のモデルで描き（例: 背景を Krea 2、キャラクターを Anima）、1 枚の絵に仕上げる。処理は次の順に進む。

1. 背景とキャラクターを描く。キャラクターは背景を抜いて透過にする
2. キャラクターを背景に重ねる。位置と大きさは `place` で指定する
3. 重ねた絵全体を、キャラクター側のモデル・プロンプト・参照画像で軽く描き直す（`blend`。既定の denoise は 0.3）

ジョブで描く段はすべて 1 回の Modal セッションで実行する。背景やキャラクターには、既にある画像を `{"file": "<画像>"}` で渡すこともできる。気に入った背景を残したまま、キャラクターだけ描き直せる。背景・キャラクター・重ねた直後・描き直した後の画像は、すべて出力フォルダに残る。サンプルは [examples/compose.json](examples/compose.json)。

## TUI

`artgen tui` は作者が使う画面で、3 つのタブがある。

- Outputs: 出力フォルダの一覧。選んだフォルダの 1 枚目のサムネイルと、yes・no・未判定の数を表示する。採否の印は `<out>/.marks.json` に残る
- Workflows: 同梱と作品側のワークフローを、出力から各ローダーまでさかのぼるツリーで表示する
- Runs: 実行中の生成（ジョブの進み具合をバーで表示）と、Modal の App を表示する

| キー | すること |
| --- | --- |
| `1` / `2` / `3` | タブを切り替える |
| `y` / `n` / `u` | 選んだフォルダに yes / no の印を付ける / 印を消す |
| `o` | 選んだフォルダの画像を開く |
| `w` | 選んだ出力の `workflow.json`（値を埋めた後のもの）を Workflows のタブに表示する |
| `r` | 一覧を読み直す |
| `S` を 2 回 | Modal の artgen の App をすべて止める |
| `q` | 終了する |

## サンプル

[examples/](examples/) に、`artgen.toml`、`prompts/_style.toml`、`prompts/<人物>.toml`、ジョブファイル、撮影指示、設定画のサンプルを置いた。[examples/templates/](examples/templates/) には、モデルの系統ごとの出発点（`[gen]` の既定値、`[[model]]`、ジョブファイル）を置いた。作品にコピーして使える。

## プリセット

採用したプロンプトは、もう一度生成できるように保存しておく。`<prompts>/_style.toml` に全員に共通する部分を、`<prompts>/<人物>.toml` に採用した絵ごとの `[[preset]]` を書く。

```toml
[[preset]]
name = "stance"
uses = ["uniform.female"]      # _style.toml から追加で使う表。style の後ろにつなぐ
positive = "1girl, standing"   # 人物の部分だけ
negative = "..."
seeds = [1234]
width = 832
height = 1216
workflow = "sdxl_hires_detailer"
ref = "art/refs/uniform.png"   # IP-Adapter の参照画像（任意）
note = "何を採用したか、なぜか"
```

`artgen gen --preset <人物>/stance` は、seed ごとに 1 ジョブを実行する。0 以外の `--seed` を渡すと、seeds の代わりにその値を使う。

## 形式

- 撮影指示（下絵）: [docs/shots.md](docs/shots.md)
- ポーズ: [docs/poses.md](docs/poses.md)
- 設定画の型紙: [docs/sheets.md](docs/sheets.md)
- 自前のワークフロー: [docs/workflows.md](docs/workflows.md)

## 費用

Modal は秒単位で課金される。既定値は費用を抑える設定にしてある。T4 を使い、制限時間は短く、使っていないコンテナは 30 秒で止まる。重みは Volume `artgen-models` に置き、ダウンロードは 1 回だけで済む。月の上限は Modal のワークスペースの設定で掛けておく。

## 開発

```bash
mise run setup   # uv sync
mise run test    # 単体テスト
uv run artgen …  # チェックアウトから動かす
```

変更履歴は [CHANGELOG.ja.md](CHANGELOG.ja.md) に、予定は [TODO.md](TODO.md) に、このリポジトリで作業するエージェント向けの決まりは [AGENTS.md](AGENTS.md) に書いてある。
