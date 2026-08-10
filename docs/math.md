# DMGFormer integer math

`train/quant_infer.py` is the source-of-truth integer forward pass. The native C and Game Boy C implementations mirror it so the same tokens and logits are produced bit-identically.

## Numeric types

The inference path uses:

- int8 weights
- int16 activations
- int32 accumulators and biases
- uint8 attention probabilities

There is no floating point and no 64-bit integer arithmetic in inference. Floating point is used only offline during training, calibration, and quantization.

## Power-of-two weight quantization

Weights are symmetric int8 with one power-of-two scale per tensor. For a floating-point weight tensor `W`, quantization chooses fractional bits:

```text
fw = floor(log2(127 / max(abs(W))))
qW = clip(round(W * 2^fw), -127, 127)
```

Biases are quantized into the matmul accumulator scale:

```text
acc_frac = input_activation_frac + fw
qb = round(b * 2^acc_frac)
```

Because all scales are powers of two, requantization is a shift, not a multiply.

## Activation fractional bits

Activations are int16 with calibrated per-tensor fractional bits:

```text
residual stream: 9
q:               9
k:               9
v:               11
ffn hidden:      10
logits:          8
```

The selected D24 adventure exporter records these values and validates observed
plus synthetic Q/K bounds before compiling the ROM.

## Matmul and requantization

Each linear layer computes:

```text
acc[o] = bias[o] + sum_i(weight[o,i] * x[i])
y[o]   = clamp16(rshift_round(acc[o], shift))
```

The rounding shift is:

```python
def rshift_round(x, s):
    if s <= 0:
        return x << (-s)
    return (x + (1 << (s - 1))) >> s
```

The generated `ModelMetadata` currently contains these requantization shifts:

```text
SHIFT_WQ   = 5
SHIFT_WK   = 6
SHIFT_WV   = 3
SHIFT_WO   = 7
SHIFT_W1   = 4
SHIFT_W2   = 6
SHIFT_HEAD = 8
```

## Attention scores

For each causal attention row `i`, scores are int32 dot products:

```text
score[i,j] = sum_d(q[i,d] * k[j,d])    for j <= i
```

There is no floating-point `1/sqrt(d)` operation at runtime. Its trained and
calibrated effect is represented by the exported quantized scale rather than an
undocumented runtime constant.

## Exp-LUT softmax

Softmax is approximated with a 64-entry lookup table:

```text
LUT_N = 64
exp_lut[k] = round(255 * exp(-k / 8))
```

For each row:

```text
rowmax = max_j(score[j])
delta  = rowmax - score[j]
idx    = rshift_round(delta, DSHIFT)
idx    = clamp(idx, 0, LUT_N - 1)
prob[j] = exp_lut[idx]
psum    = sum_j(prob[j])
```

The selected model package explicitly exports:

```text
DSHIFT = 19
MULTIPLIER = 1
INDEX_CLAMP = [0, 63]
PROBABILITY_SCALE = 255
PROBABILITY_SUM_BITS = 16
DIVISION = truncate_toward_zero
LOGIT_SHIFT = 6
```

The value mix uses integer probabilities and divides by `psum`:

```text
attn_out[d] = clamp16(cdiv(sum_j(prob[j] * v[j,d]), psum))
```

`cdiv` is important: C integer division truncates toward zero, while Python `//` floors negative results. The Python reference therefore implements explicit truncating division:

```python
def cdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q
```

Display scores in the native binary and ROM are raw logits shifted by `LOGIT_SHIFT`:

```text
display_score = rshift_round(logit, LOGIT_SHIFT)
```

The greedy next token uses the raw int16 logits, not the display scores.

## Why Python, native C, and Game Boy match

Bit identity depends on a few non-obvious details:

1. **Rounding right shift** uses `(x + half) >> s`. Python's `>>` floors negative values, and the C targets use arithmetic right shift of signed integers in the same way for this code path.
2. **Attention normalization** must divide with truncation toward zero. Python uses `cdiv`, not `//`, to match C `/` for negative numerators.
3. **No floating point appears in inference.** The forward pass is int8/int16/int32 arithmetic plus table lookup.
4. **No 64-bit integer arithmetic is required.** Calibrated Q/K ranges and int32 accumulators keep the implementation small enough for the Game Boy target.
5. **Shared C implementation.** The same transformer and fixed-point C are used by the native reference and copied into the Game Boy source tree for the ROM build.

`tests/test_native.py` builds the native binary, runs its self-test, then compares the full int16 logits vector from native C against the Python quantized model for every corpus prefix. The verified result is 52 corpus prefixes with 0 mismatches.

The normative tensor-by-tensor specification, all clamp/overflow behavior, and
the LR35902 golden vectors are in `quantized-tensor-contract.md`.
