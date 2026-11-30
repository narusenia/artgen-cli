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

## モデルの系統ごとのワークフロー

ジョブでは `workflow` でワークフローを選ぶ。同梱のワークフローは 3 つのモデルの系統に分かれる。作品のワークフローは、`artgen.toml` の `workflows` で指定したディレクトリに足せる（[docs/workflows.md](docs/workflows.md)）。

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

3 本とも T4 で動いた。T4 でメモリが足りないときは L4 を使う。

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

| 深度の下絵 | `control` なし（65 秒） | `control` あり、strength 1.0（37 秒） |
| --- | --- | --- |
| ![下絵](docs/gallery/anima_depth_underlay.jpg) | ![control なし](docs/gallery/anima_depth_none.jpg) | ![control あり](docs/gallery/anima_depth.jpg) |

右の 2 枚は、プロンプトと seed が同じ。下絵を使うと、剣の角度、体の位置と大きさ、地面の傾きが下絵に寄る。腕の形はそこまで合わない。1 枚目の時間は、モデルの読み込みを含む。

```json
{"workflow": "anima_t2i", "prompt": "1boy, solo, knight, armor, holding sword, sword raised, full body, from below, castle courtyard",
 "control": [{"image": "underlay/hero_stance_depth.png", "strength": 1.0}]}
```

- SDXL では、深度と OpenPose の下絵を ControlNet で使う。既定は strength 0.7、end_at 0.8。
- Anima で使えるのは深度の下絵だけで、ControlNet-LLLite（kohya-ss/Anima-LLLite）を使う。既定は strength 1.0、end_at 1.0。効きは控えめなので、ポーズを細かく合わせるより、構図を決めるのに使う。重みは前の版の Anima で学習したもので、base v1.0 では品質が少し落ちると作者が書いている。
- Anima では、下絵を 1 回目と 2 回目の描画に効かせ、顔と手の描き直しには効かせない。顔と手の描き直しは、画像の一部を切り出して描くため。
- 下絵は 3 枚まで同時に渡せる。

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

![Outputs タブ](docs/features/tui_outputs.svg)

出力フォルダを新しい順に並べる。右側には、選んだフォルダの 1 枚目のサムネイルと、画像のファイル名を表示する。`y` と `n` でフォルダに yes か no の印を付け、`u` で印を消す。印は `<out>/.marks.json` に残るので、エージェントも作者の判定を読める。上の行には、yes・no・未判定のフォルダの数が出る。`o` で、フォルダの画像をシステムのビューアで開く。

### Workflows

![Workflows タブ](docs/features/tui_workflows.svg)

同梱と作品側のワークフローを、保存される画像から各ローダーまでさかのぼるツリーで表示する。各行には、ノードの種類、番号、値が出る。2 回目以降に出てくるノードは、`↑` と番号だけで示す。Outputs タブで `w` を押すと、選んだフォルダを作った `workflow.json` を表示する。実際に使った seed とモデルが値として入っている。プロンプトのような長い文字列は、ツリーには出さない。

### Runs

![Runs タブ](docs/features/tui_runs.svg)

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
- ワークフローで使えないキーがある。Krea 2 での `control`、Anima での OpenPose の `control`、2 回目の描画が無いワークフローでの `stages`、`image` が無いときの `denoise` と `mask`、4 つ以上の `control`、`refs` と同時に指定した `ref_weight`
- `model` が、ワークフローのモデルと違う folder か違う系統のもの
- `loras` が、モデル一覧の `loras` の folder に無い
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
