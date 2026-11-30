# 機能

[English](FEATURES.md)

artgen でできることを機能ごとに、使うコマンドとジョブのキーと合わせて説明する。インストールの手順と、コマンド・設定・ジョブのキーの一覧は [README](README.ja.md) にある。

ここの画像は、各機能が動くかを確かめるために T4 で低い解像度で描いた試し描き。プロンプトや設定は詰めていないので、画質は参考程度に見てほしい。時間はジョブ 1 本あたりで、初回のモデルの読み込みを含む。

- [モデルの系統ごとのワークフロー](#モデルの系統ごとのワークフロー)
- [参照画像](#参照画像)
- [下絵](#下絵)
- [絵師を混ぜる](#絵師を混ぜる)
- [描き方の設定を変える](#描き方の設定を変える)
- [背景とキャラクター](#背景とキャラクター)
- [TUI](#tui)
- [GPU を借りる前の確認](#gpu-を借りる前の確認)
- [モデルの系統とライセンス](#モデルの系統とライセンス)
- [テンプレート](#テンプレート)
- [費用を抑える](#費用を抑える)
- [設定の一覧](#設定の一覧)

## モデルの系統ごとのワークフロー

ジョブでは `workflow` でワークフローを選ぶ。同梱のワークフローは 3 つのモデルの系統に分かれる。作品のワークフローは、`artgen.toml` の `workflows` で指定したディレクトリに足せる（[docs/workflows.md](docs/workflows.md)）。

### 同梱のワークフローの一覧

| ワークフロー | モデル | 描き方 | 1 回目の描画 | 2 回目以降の描画 |
| --- | --- | --- | --- | --- |
| `sdxl_txt2img` | NoobAI-XL（SDXL） | 1 回描く | 28 steps、cfg 5、euler_ancestral / normal | なし |
| `sdxl_hires_detailer` | NoobAI-XL（SDXL） | 1 回描き、1.5 倍に拡大してもう一度描き、顔と手を描き直す | 上と同じ | 2 回目は 20 steps・denoise 0.45。顔と手は 20 steps・denoise 0.4 |
| `sdxl_hires_eyes` | NoobAI-XL（SDXL） | `sdxl_hires_detailer` と同じ流れで、拡大に拡大用のモデルを使い、顔と手のあとに目も描き直す | 上と同じ | 上と同じに加え、目を denoise 0.35 で描き直す |
| `anima_t2i` | Anima base v1.0 | 1 回描く | 30 steps、cfg 4、euler / simple | なし |
| `anima_turbo_t2i` | Anima Turbo v1.1 | 1 回描く。安く探す用 | 10 steps、cfg 1、euler / simple | なし |
| `anima_hires_detailer` | Anima base v1.0 | 1 回描き、1.5 倍に拡大してもう一度描き、顔と手を描き直す | 30 steps、cfg 4 | 2 回目は 20 steps・denoise 0.45。顔と手は 20 steps・denoise 0.4 |
| `krea2_t2i` | Krea 2 Turbo（fp8） | 1 回描く | 8 steps、cfg 1、euler / simple。ネガティブは使わない | なし |
| `krea2_gguf_t2i` | Krea 2 Turbo（GGUF Q5_1） | 1 回描く | `krea2_t2i` と同じ | なし |
| `krea2_hires` | Krea 2 Turbo（fp8） | 1 回描き、拡大用のモデルで 1.5 倍にして、軽く描き直す | `krea2_t2i` と同じ | 2 回目は 8 steps・denoise 0.35 |
| `ph3_edit` | P-H3-Image | `image` を、プロンプトの指示どおりに編集する（`artgen edit`） | なし | なし |
| `post` | なし | `image` に `upscale` と `rembg` をかけるだけで、描画はしない | なし | なし |

ジョブで足せるものは、モデルの系統で変わる。

| 系統 | `ref` | `control` | そのほか |
| --- | --- | --- | --- |
| SDXL | IP-Adapter | 深度と OpenPose、3 枚まで | なし |
| Anima | SnapRef。`refs`、`ref_mode`、`ref_fidelity` も使える | 深度、3 枚まで | `artists` |
| Krea 2 | 使えない | 深度、1 枚だけ | なし |

描画をするワークフローは、どれも `image`（img2img）、`mask`（inpaint）、`loras`、`model`、サンプリングのキー、`upscale`、`rembg` を使える。各描画の steps と denoise は、ジョブごとに変えられる（[描き方の設定を変える](#描き方の設定を変える)）。

### Anima

| `anima_t2i`（107 秒） | `anima_turbo_t2i`（14 秒） | `anima_hires_detailer`（133 秒） |
| --- | --- | --- |
| ![anima_t2i](docs/gallery/anima_t2i.jpg) | ![anima_turbo_t2i](docs/gallery/anima_turbo_t2i.jpg) | ![anima_hires_detailer](docs/gallery/anima_hires_detailer.jpg) |

- `anima_t2i`: Anima base v1.0 で 1 回描く。30 steps、cfg 4。参照画像と `artists` はこのワークフローで使う。
- `anima_turbo_t2i`: Anima Turbo v1.1 で、10 steps、cfg 1。seed や構図をたくさん試すときに安く済む。決めた構図は、`image` と `denoise` を付けて base で描き直して仕上げる。
- `anima_hires_detailer`: 1 回描いたあと、拡大してもう一度描き、顔と手を描き直す。

Anima でも深度の下絵を使える（[下絵](#下絵)）。

LoRA の Anima Detail Tweaker も同梱のモデルに入っている。ジョブの `loras` で使う。

### Krea 2

| `krea2_t2i`（73 秒） | `krea2_hires`（75 秒） |
| --- | --- |
| ![krea2_t2i](docs/gallery/krea2_t2i.jpg) | ![krea2_hires](docs/gallery/krea2_hires.jpg) |

Krea 2 Turbo（12B）は背景に向く。8 steps、cfg 1 で動き、ネガティブプロンプトは使わない。描きたいものはプロンプトに書く。

- `krea2_t2i`: fp8 の重みを使う。
- `krea2_gguf_t2i`: GGUF Q5_1 の重みを使う。
- `krea2_hires`: 拡大用のモデルで 1.5 倍にしてから、軽く描き直して（denoise 0.35）細部を足す。

3 本とも T4 で動いた。T4 でメモリが足りないときは L4 を使う。Krea 2 でも深度の下絵を使える（[下絵](#下絵)）。

### SDXL

`sdxl_txt2img`、`sdxl_hires_detailer`、`sdxl_hires_eyes` は NoobAI-XL を使う。SDXL では、`artgen underlay` で作る深度と OpenPose の下絵の両方を `control` で使える。SDXL の試し描きはここには載せていない。

## 参照画像

`ref` で、ジョブに参照画像を渡せる。何が起きるかはモデルの系統で変わる。SDXL では IP-Adapter、Anima では SnapRef v2s を使う。

| 参照画像（`anima_t2i`） | 結果（`ref_mode = "char"`、93 秒） |
| --- | --- |
| ![参照画像](docs/gallery/anima_t2i.jpg) | ![snapref char](docs/gallery/snapref_char.jpg) |

右の画像は、左の画像のキャラクターを公園のベンチに座らせたもの。ジョブは次のとおり。

```json
{"workflow": "anima_t2i",
 "prompt": "masterpiece, best quality, score_7, safe, 1girl, solo, sitting on a bench, park, autumn, smiling",
 "ref": "out/20261130-154616_a_anima/1_0.png", "ref_mode": "char", "seed": 2}
```

Anima では次のキーも使える。

- `ref_mode`: 参照画像から何を取るか。`cs` はキャラクターと画風、`char` はキャラクターだけ、`style` は画風だけを取る。
- `refs`: 参照画像を 3 枚まで渡す。1 枚ずつ重みを付けられる（`[{"image": "a.png", "weight": 1.0}, {"image": "b.png", "weight": 0.5}]`）。
- `ref_fidelity`: 結果をどれだけ参照画像に近づけるか。

## 下絵

`artgen underlay <shot.json>` は、ショットのファイルからポーズの深度の下絵と OpenPose の下絵を、手元の CPU で Blender を使って描く（[docs/shots.md](docs/shots.md)）。ジョブには `control` で渡す。

| | 深度の下絵 | `control` なし | `control` あり、strength 1.0 |
| --- | --- | --- | --- |
| `anima_t2i` | ![下絵](docs/gallery/anima_depth_underlay.jpg) | ![Anima、control なし](docs/gallery/anima_depth_none.jpg)（65 秒） | ![Anima、control あり](docs/gallery/anima_depth.jpg)（37 秒） |
| `krea2_t2i` | ![下絵](docs/gallery/anima_depth_underlay.jpg) | ![Krea 2、control なし](docs/gallery/krea2_depth_none.jpg)（76 秒） | ![Krea 2、control あり](docs/gallery/krea2_depth.jpg)（31 秒） |

どの行も、`control` のありとなしの 2 枚はプロンプトと seed が同じ。`control` なしの時間は、モデルの読み込みを含む。Anima では、剣の角度、体の位置と大きさ、地面の傾きが下絵に寄り、腕の形はそこまで合わない。Krea 2 は下絵にずっと強く従い、脚の開きまで合う。

```json
{"workflow": "anima_t2i", "prompt": "1boy, solo, knight, armor, holding sword, sword raised, full body, from below, castle courtyard",
 "control": [{"image": "underlay/hero_stance_depth.png", "strength": 1.0}]}
```

- SDXL では、深度と OpenPose の下絵を ControlNet で使う。既定は strength 0.7、end_at 0.8。
- Anima で使えるのは深度の下絵だけで、ControlNet-LLLite（kohya-ss/Anima-LLLite）を使う。既定は strength 1.0、end_at 1.0。効きは控えめなので、ポーズを細かく合わせるより、構図を決めるのに使う。重みは前の版の Anima で学習したもので、base v1.0 では品質が少し落ちると作者が書いている。
- Anima では、下絵を 1 回目と 2 回目の描画に効かせ、顔と手の描き直しには効かせない。顔と手の描き直しは、画像の一部を切り出して描くため。
- Krea 2 で使えるのは深度の下絵 1 枚だけで、制御用の LoRA（Patil/Krea-2-depth-controlnet。facok/comfyui-krea2-controlnet で読み込む）を使う。設定できるのは `strength`（既定は 1.0）だけで、`start_at` と `end_at` はエラーになる。`krea2_hires` では、2 回目の描画にも効く。このカスタムノードには LICENSE ファイルがない。artgen は Modal のイメージに clone するだけで、再配布はしない。
- SDXL と Anima では、下絵を 3 枚まで同時に渡せる。

## 絵師を混ぜる

Anima では、`artists` で絵師のタグを混ぜられる。Anima-Artist-Mixer を使う。

```json
{"workflow": "anima_t2i", "prompt": "1girl, solo, upper body, classroom", "artists": "1::@a, 2::@b"}
```

`"@a, @b"` のように並べるか、`"1::@a, 2::@b"` のように前に重みを付けて書く。`ref` と同時に使える。

## 描き方の設定を変える

ワークフローを書き換えなくても、ジョブで設定を変えられる。

| キー | 変わるもの |
| --- | --- |
| `model` | checkpoint か UNET を `[[model]]` のキーで差し替える。ワークフローのモデルと同じ folder・同じ系統のものに限る |
| `steps`、`cfg`、`sampler`、`scheduler` | サンプリングの設定。`steps` は 1 回目の描画だけ、ほかは全部の描画に効く |
| `hires` | 2 回目の描画の `{steps, denoise, cfg}` |
| `detailer` | 顔・手・目の描き直しの `{steps, denoise, cfg}` |
| `stages` | 1 回目と 2 回目の描画のあとの画像も保存する。それぞれの描画で何が変わったかを見られる |

たとえば、2 回目の描画では変化を小さく、顔の描き直しでは大きくしたいときは次のように書く。

```json
{"workflow": "anima_hires_detailer", "prompt": "...", "hires": {"denoise": 0.3}, "detailer": {"denoise": 0.5}, "stages": true}
```

## 背景とキャラクター

`artgen compose <compose.json>` は、背景とキャラクターを別々のモデルで描き、1 枚の絵に仕上げる。背景を描き込みたい作品向けの機能で、たとえば背景を Krea 2、キャラクターを Anima で描ける。

| 1. 背景（`krea2_hires`） | 2. 切り抜いたキャラクター | 3. 重ねた直後 | 4. Anima で描き直した後 |
| --- | --- | --- | --- |
| ![背景](docs/gallery/krea2_hires.jpg) | ![キャラクター](docs/features/compose_character.png) | ![重ねた直後](docs/gallery/compose_composite.jpg) | ![描き直した後](docs/gallery/compose_blend.jpg) |

1. 背景とキャラクターを描く。キャラクターは切り抜いて、背景が透明な画像にする。
2. キャラクターを背景に重ねる。位置と大きさは `place` で決める。`x` と `y` はキャラクターの下端の中央の位置で、背景の幅と高さに対する割合で書く。`scale` は、背景の高さに対するキャラクターの高さの割合。
3. 全体を軽く描き直す（`blend`、既定は denoise 0.3）。描き直しにはキャラクター側のワークフロー・モデル・プロンプト・参照画像を使うので、仕上がりはキャラクターの画風になる。

上の画像は、先に描いてあった 2 枚から作った。どの段にも、既にある画像を `{"file": "..."}` で渡せる。背景が透明でないキャラクターの画像は、先に切り抜く。キャラクターを画像で渡したときは、`blend` にプロンプトが要る。

```json
{
  "background": {"file": "out/20261130-160735_c_hires/3_0.png"},
  "character": {"file": "out/20261130-154616_a_anima/1_0.png"},
  "place": {"x": 0.5, "y": 0.97, "scale": 0.75},
  "blend": {"workflow": "anima_t2i", "prompt": "1girl, solo, standing, full body, mountain shrine, autumn, stone steps, red maple trees", "denoise": 0.3},
  "tag": "shrine"
}
```

`{"workflow": "krea2_hires", "prompt": "..."}` のようにジョブで書いた段は、全部 1 回の Modal のセッションで描く。両方の段に `n` を付けたときは、i 枚目の背景と i 枚目のキャラクターを組にする。画像で渡した段は、もう一方の段のどの画像とも組になる。気に入った背景を残して、キャラクターだけ描き直せる。`"blend": false` にすると、重ねたところで止まる。

出力フォルダには、背景、キャラクター、重ねた画像、描き直した画像、`compose.json` が残る。サンプルは [examples/compose.json](examples/compose.json)。

## TUI

`artgen tui` は作者が使う画面で、3 つのタブがある。`1`、`2`、`3` で切り替える。

### Outputs

![Outputs タブ](docs/features/tui_outputs.png)

出力フォルダを新しい順に並べる。右側には、選んだフォルダの 1 枚目のサムネイルと、画像のファイル名を表示する。`y` と `n` でフォルダに yes か no の印を付け、`u` で印を消す。印は `<out>/.marks.json` に残るので、エージェントも作者の判定を読める。上の行には、yes・no・未判定のフォルダの数が出る。`o` で、フォルダの画像をシステムのビューアで開く。

### Workflows

![Workflows タブ](docs/features/tui_workflows.png)

同梱と作品側のワークフローを、保存される画像から各ローダーまでさかのぼるツリーで表示する。各行には、ノードの種類、番号、値が出る。2 回目以降に出てくるノードは、`↑` と番号だけで示す。Outputs タブで `w` を押すと、選んだフォルダを作った `workflow.json` を表示する。実際に使った seed とモデルが値として入っている。プロンプトのような長い文字列は、ツリーには出さない。

### Runs

![Runs タブ](docs/features/tui_runs.png)

実行中の生成を、終わったジョブの数のバーと一緒に表示する。Modal で動いている artgen の App も並ぶ。`S` を 2 回押すと、Modal の artgen の App を全部止める。上の画像はサンプルのデータで表示している。

| キー | すること |
| --- | --- |
| `1` / `2` / `3` | タブを切り替える |
| `y` / `n` / `u` | 選んだフォルダに yes / no の印を付ける / 印を消す |
| `o` | 選んだフォルダの画像を開く |
| `w` | 選んだフォルダの `workflow.json` を Workflows タブに表示する |
| `r` | 読み込み直す |
| `S` を 2 回 | Modal の artgen の App を全部止める |
| `q` | 終了する |

`y`、`n`、`u`、`o`、`w` は Outputs タブでだけ効く。

## GPU を借りる前の確認

artgen は、Modal の App を起動する前に、その実行で使うワークフローを全部組み立てる。動かないジョブはそこで止まり、原因のキーをメッセージで示す。止まるのは次のとき。

- ジョブやプリセットに、存在しないキーがある
- ワークフローで使えないキーがある。Anima や Krea 2 での OpenPose の `control`、Krea 2 での 2 つ以上の `control`・`start_at`・`end_at`、2 回目の描画が無いワークフローでの `stages`、`image` が無いときの `denoise` と `mask`、4 つ以上の `control`、`refs` と同時に指定した `ref_weight`
- `model` が、ワークフローのモデルと違う folder か違う系統のもの
- `loras` が、モデル一覧の `loras` の folder に無い。または 10 個を超える
- `compose` で、読めない画像を渡した

ジョブのファイルを書き間違えても、GPU の料金はかからない。

## モデルの系統とライセンス

ワークフローは、モデルをキー（`$anima`、`$checkpoint`）で指す。同梱のモデル一覧は [src/artgen/models.toml](src/artgen/models.toml)。作品では、`artgen.toml` の `[[model]]` でモデルを差し替えたり足したりできる。

- `arch`: checkpoint や UNET の系統（`sdxl`、`anima`、`krea2`）。`ref` で何が起きるかと、ジョブでどのキーを使えるかが、これで決まる。同梱のキーを差し替えたモデルは、同梱側の `arch` を引き継ぐ。新しく足した checkpoint や UNET には `arch` を書く。
- `license`: 重みのライセンス。非商用と書いてあるモデルを使う実行では、注意が表示される。Anima と SnapRef がこれに当たる。
- 重みは `artgen-models` の volume に 1 回だけダウンロードする。ファイルごとに取得元の記録を残すので、`repo`、`rev`、`url`、`sha256` を変えた重みは取り直す。

## テンプレート

[examples/templates/](examples/templates/) に、モデルの系統ごと（`anima`、`krea2`、`sdxl`）のひな形がある。`[gen]` の既定値、`[[model]]` の登録、ジョブのファイルが入っているので、要るところを作品にコピーして使う。`sdxl` には、モデルを足す例として、背景用の LoRA の登録をコメントで書いてある。

## 費用を抑える

- 少ない枚数・小さいサイズで探してから、決めたものだけを本番のサイズで描く。Anima なら `anima_turbo_t2i`（T4 で 1 枚 14 秒）で探し、base で仕上げる。
- ジョブは 1 つのファイルにまとめて渡す。1 回の実行で起動する Modal のセッションは 1 つで、ジョブごとにコンテナを起動しない。
- まず T4 を使う。ここに試し描きを載せたワークフローは、全部 T4 で動いた。L4 は T4 でメモリが足りないときだけ使う。
- バックグラウンドで始めた生成は、`artgen wait` か TUI の Runs タブで確かめる。残った App は `artgen stop` で止める。

## 設定の一覧

artgen が読むファイルと、それぞれに書けるキーの一覧。存在しないキーはエラーになるので、キーを書き間違えたときは、無視されずにその場で止まる。

### artgen.toml

artgen は、今いるディレクトリとその親から `artgen.toml` を探す。中に書くパスは、このファイルからの相対パス。どのキーも省略できる。

| キー | 既定 | 決めるもの |
| --- | --- | --- |
| `out` | `"out"` | 生成した画像のフォルダ |
| `prompts` | `"prompts"` | プリセット（`_style.toml`、`<who>.toml`）と画風（`styles/<name>.toml`）のフォルダ |
| `poses` | なし | 追加のポーズ棚。同梱のものより先に探す |
| `workflows` | なし | 追加のワークフロー（ComfyUI の API 形式）。同梱のものより先に探す |

`[comfy]`: ComfyUI をどこで動かすか。

| キー | 既定 | 決めるもの |
| --- | --- | --- |
| `backend` | `"modal"` | `"modal"`（Modal の GPU）か `"local"`（すでに動いている ComfyUI） |
| `url` | `"http://127.0.0.1:8188"` | 手元の ComfyUI |

`[modal]`: GPU と、それを動かしておく時間。

| キー | 既定 | 決めるもの |
| --- | --- | --- |
| `gpu` | `"T4"` | `--gpu` を指定しないときの GPU |
| `gpus` | `["T4", "L4"]` | `--gpu` やプリセットの `gpu` で使ってよい GPU。Modal にあるのは T4、L4、A10G、L40S、A100、H100 |
| `max_apps` | `1` | Modal のアカウントで同時に動かしてよい artgen の App の数。ほかのマシンや作品から起動した App も数える |
| `timeout` | `900` | ComfyUI のコンテナを動かせる秒数 |
| `scaledown` | `30` | 何もしていないコンテナを残しておく秒数 |

`[gen]`: 全部のジョブの既定値。コマンドラインのオプションとジョブのキーが優先される。

| キー | 既定 |
| --- | --- |
| `workflow` | `"sdxl_txt2img"` |
| `width`、`height` | `832`、`1216` |
| `n` | `2`（ジョブ 1 本で描く枚数） |
| `seed` | `0` |
| `prompt`、`negative` | `""` |
| `style` | `""`（画風なし） |
| `tag` | `""`（出力フォルダの名前に付く） |

`[[model]]`: 同梱のモデル一覧（[src/artgen/models.toml](src/artgen/models.toml)）のモデルをキーで差し替えるか、新しく足す。モデルごとに書く。

| キー | 必須 | 決めるもの |
| --- | --- | --- |
| `key` | 必須 | ワークフロー（`"$<key>"`）とジョブ（`model`、`loras`）で使う名前 |
| `folder` | 必須 | ComfyUI のモデルのフォルダ。`checkpoints`、`diffusion_models`、`loras`、`controlnet`、`model_patches` など |
| `file` | 必須 | リポジトリの中のパス。`name` が無ければ、ComfyUI にもこの名前で見える |
| `repo` か `url` | どちらか 1 つ | Hugging Face のリポジトリか、https の直接のリンク |
| `rev` | 任意 | `repo` から取るコミット。重みが知らないうちに変わらないよう、書いておく |
| `sha256` | `url` のとき必須 | ダウンロードしたファイルのハッシュ |
| `name` | 任意 | ComfyUI に見せる名前。`file` と違うときに書く |
| `arch` | 主モデルに書く | checkpoint や UNET の系統。`sdxl`、`anima`、`krea2` |
| `license` | 任意 | 重みのライセンス。非商用と書いてあると、そのモデルを使う実行で注意が表示される |
| `trigger` | 任意 | LoRA に要る言葉。その LoRA を使うジョブのプロンプトに足す |
| `scale` | 任意 | 拡大用のモデルの倍率（同梱のものは 4） |
| `strip` | 任意 | 学習用のチェックポイントの重みの名前から外す接頭辞。ファイルは `.safetensors` で保存する |

### ジョブ

ジョブは、ジョブのファイル（`--jobs` で渡す JSON の配列）の 1 項目、プリセット、`artgen gen` のオプションのどれか。ジョブのファイルの項目には `preset = "<who>/<name>"` も書ける。そのときは、項目に書いたキーがプリセットのキーより優先される。

| キー | 既定 | すること |
| --- | --- | --- |
| `workflow`、`prompt`、`negative`、`width`、`height`、`n`、`seed`、`tag`、`style` | `[gen]` の値 | `[gen]` と同じ |
| `gpu` | `[modal] gpu` | このジョブに要る GPU。1 回の実行のジョブは、全部同じ GPU にする |
| `model` | ワークフローのもの | 別の checkpoint や UNET。`[[model]]` のキーで、同じ folder・同じ系統のものを選ぶ |
| `steps` | ワークフローのもの | 1 回目の描画の steps |
| `cfg`、`sampler`、`scheduler` | ワークフローのもの | 全部の描画に効く |
| `hires` | ワークフローのもの | 2 回目の描画の `{steps, denoise, cfg}` |
| `detailer` | ワークフローのもの | 顔・手・目の描き直しの `{steps, denoise, cfg}` |
| `stages` | `false` | 1 回目と 2 回目の描画のあとの画像も保存する |
| `image` | なし | img2img。この画像を、その画像の大きさのまま描き直す |
| `denoise` | `0.55`（`mask` があれば `0.9`） | `image` をどれだけ描き直すか |
| `mask` | なし | inpaint。白いところを描き直す |
| `ref` | なし | 参照画像（SDXL では IP-Adapter、Anima では SnapRef） |
| `ref_weight` | SDXL は `0.6`、Anima は `1.0` | `ref` の効きの強さ |
| `ref_end_at` | SDXL は `0.6`、Anima は `1.0` | サンプリングのどこで `ref` を止めるか |
| `ref_model`、`ref_weight_type`、`ref_embeds_scaling`、`ref_mask`、`ref_hires` | `plus`、`linear`、`V only`、なし、`false` | SDXL だけ。IP-Adapter のモデル（`plus` か `noob`）、その設定、効かせる範囲（白いところ）、2 回目の描画にも効かせるか |
| `refs` | なし | Anima だけ。参照画像を 3 枚まで、`[{image, weight}]`（weight の既定は 1.0） |
| `ref_mode` | `cs` | Anima だけ。`cs`（キャラクターと画風）、`char`、`style` |
| `ref_fidelity` | `1.0` | Anima だけ。結果をどれだけ参照画像に近づけるか |
| `artists` | なし | Anima だけ。`"@a, @b"` か `"1::@a, 2::@b"` |
| `control` | なし | 下絵。`[{image, type, strength, start_at, end_at}]`。系統ごとに使えるものと既定値は[下絵](#下絵)を見る |
| `loras` | なし | `[{model, strength, strength_clip}]`。`strength` の既定は 0.8、`strength_clip` の既定は `strength` と同じ。画風の LoRA と合わせて 10 個まで |
| `upscale` | なし | 仕上がった画像を、拡大用のモデルでこの倍率に拡大する |
| `rembg` | `false` | 背景を消す（背景が透明な PNG になる） |
| `images`、`megapixels` | なし、`4` | `ph3_edit` だけ。指示で使う追加の画像と、編集する大きさ |

### プリセットと画風

`<prompts>/_style.toml` には、全部のキャラクターで共通の言葉を書く。`style = {positive, negative}` の表と、`[uniform] female = {positive = "…"}` のような好きな表を置ける。

`<prompts>/<who>.toml` には、採用した画像ごとに `[[preset]]` を 1 つ書く。`artgen gen --preset <who>/<name>` で実行する。ジョブのキーのほかに、次のキーが書ける。

| キー | すること |
| --- | --- |
| `name` | `<who>/` の後ろに付ける名前 |
| `positive` | プロンプトのうち、そのキャラクターの部分。プロンプトは `style`、`uses` の表、`positive` の順につなぐ |
| `uses` | つなぐ `_style.toml` の表。`"uniform.female"` のように、ドットでたどって書く |
| `replace` | `[[old, new], …]`。つないだプロンプトの中で置き換える言葉 |
| `seeds` | seed ごとにジョブを 1 本作る（既定は `[0]`） |
| `note`、`adopted` | 人が読むためのメモ。artgen は読まない |

プリセットの中のパス（`ref`、`refs`、`image`、`mask`、`images`、`control`）は、`artgen.toml` からの相対パス。出力フォルダには `<who>_<name>` のタグが付く。

`<prompts>/styles/<name>.toml` は画風。`[gen]`、プリセット、ジョブの `style` か、`--style` で選ぶ。`positive` と `negative` はジョブの言葉の前に付き、`loras` はジョブの LoRA に足される。

### compose.json

| キー | 既定 | 決めるもの |
| --- | --- | --- |
| `background` | 必須 | ジョブか、`{"file": "<画像>"}` |
| `character` | 必須 | ジョブ（`rembg` で切り抜く）か、`{"file": "<画像>"}`（背景が透明でなければ切り抜く） |
| `place` | `{x: 0.5, y: 1.0, scale: 0.8}` | キャラクターの下端の中央を置く位置（背景に対する割合）と、背景の高さに対するキャラクターの高さの割合 |
| `blend` | `{denoise: 0.3}` | 重ねた画像を描き直すジョブのキー。`false` で描き直さない。キャラクターを画像で渡したときは `prompt` が要る |
| `seed` | なし | 全部の段に使う seed |
| `tag` | なし | 出力フォルダの名前に付く |

### そのほかのファイル

- ショット（`artgen underlay` 用）: [docs/shots.md](docs/shots.md)
- ポーズ: [docs/poses.md](docs/poses.md)
- 設定画のシート（`artgen sheet` 用）: [docs/sheets.md](docs/sheets.md)
- 自作のワークフロー: [docs/workflows.md](docs/workflows.md)
