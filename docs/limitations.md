# DMGFormer limitations

> The playable Moon Below release uses a separate 232-token, CTX=20, D24/FFN32
> trained graph (see phase7b-acceptance.md and phase7b1-acceptance.md). The
> 20-token corpus and D16 architecture below describe the retained native
> arithmetic tutorial, not the playable release ROM.

DMGFormer is a proof that a real transformer forward pass can run on 1989 Game Boy hardware. It is not a useful language model.

## Tiny vocabulary

The vocabulary has only 20 tokens:

```text
0=<pad> 1=<bos> 2=<eos> 3=. 4=ate 5=bird 6=bone 7=cat 8=chased 9=dog
10=fish 11=in 12=mat 13=on 14=pond 15=rug 16=sat 17=swam 18=the 19=tree
```

Any word outside that list is unknown to the native binary and ROM.

## Tiny corpus

The training corpus is only 8 short sentences:

```text
the cat sat on the mat .
the dog sat on the rug .
the cat ate the fish .
the dog ate the bone .
the bird sat in the tree .
the fish swam in the pond .
the cat chased the bird .
the dog chased the cat .
```

The verified built-in prompts generate valid corpus-style completions:

```text
the cat  -> the cat ate the fish .
the dog  -> the dog chased the cat .
the bird -> the bird sat in the tree .
the fish -> the fish swam in the pond .
```

This should be understood as memorized toy behavior, not broad language understanding.

## No general language ability

DMGFormer does not have meaningful open-ended generalization. It has no subword tokenizer, no large corpus, no sampling, no beam search, no instruction following, and no knowledge outside its tiny word-level dataset.

Generation is greedy argmax only. The prompt is encoded directly; no `<bos>` token is added during generation.

## Small context and architecture

The context length is only `CTX=8`. The architecture is one single-head causal self-attention block followed by one ReLU FFN and an LM head:

```text
VOCAB=20
DIM=16
FFN_DIM=32
N_HEADS=1
N_LAYERS=1
HEAD_DIM=16
```

There is no LayerNorm. This is deliberate: LayerNorm would complicate the integer-only arithmetic and make bit-exact behavior across Python, native C, and Game Boy C harder to keep small and transparent.

## DIM=8 to DIM=16 deviation

The original target spec called for `DIM=8` and `FFN_DIM=16`. That version was too small after int8 quantization: attention could not reliably route the subject-to-object dependency, for example mapping `the cat sat on the ___` to `mat`.

Empirically, the `DIM=8` quantized model produced only 2/4 valid built-in corpus sentences. The current `DIM=16`, `FFN_DIM=32` model produces 4/4. This is a real deviation from the original spec, but the model is still microscopic and fits comfortably in Game Boy work RAM.

## Timing and physical hardware

The original DMG CPU is a Sharp LR35902 at about 4.19 MHz. It has no hardware multiply or divide. The expensive part of inference is the many int8-weight by int16-activation products in the linear layers.

`fixedpoint.c` uses a specialized `macmul(int8_t w, int16_t x)` shift-add helper that is exactly equal to `w*x` but avoids SDCC's generic 32x32 software multiply path. This made a measured 2-token forward pass roughly 3x faster, dropping from about 600 emulated frames to about 194 frames.

The Phase 6 production repeated-LOOK sample contains 48 tokens averaging 101.92
frames; the worst is 107 frames (1.791 seconds at 59.7275 frames/s). Dirty UI
rendering averages 3.08 frames and is measured separately from inference.
These are PyBoy 2.7.0 DMG-mode results. Original DMG timing has not yet been
measured, so the project does not claim physical-hardware verification.

## What the project actually proves

DMGFormer proves a narrow technical point: a genuine quantized transformer forward pass, with int8 weights streamed from cartridge ROM and autoregressive generation, can run locally on Game Boy-class hardware and match a Python integer reference bit-for-bit.

It does not prove that the Game Boy can run a useful modern language model. The model is intentionally tiny, heavily constrained, and trained only for a toy corpus.
