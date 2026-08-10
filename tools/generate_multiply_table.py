#!/usr/bin/env python3
"""Generate the exact quarter-square int8×int16 multiplication table."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    # 0..510 covers the unsigned probability byte plus an activation byte.
    # The signed int8 kernel only needs 0..383, but sharing the larger table
    # lets attention use the same exact multiplier for probabilities 128..255.
    values = [index * index // 4 for index in range(512)]
    header = """#ifndef MULTIPLY_TABLE_H
#define MULTIPLY_TABLE_H
#include <stdint.h>
int32_t macmul_quarter(int8_t weight, int16_t activation);
int32_t macmul_lr35902(int8_t weight, int16_t activation);
int32_t macmul_lr35902_quarter(int8_t weight, int16_t activation);
int32_t macmul_u8_i16_lr35902_quarter(uint8_t weight, int16_t activation);
#ifdef __SDCC
int32_t dot24_lr35902(const int8_t *weights, const int16_t *values,
                      const uint8_t *bias) __sdcccall(0);
int32_t dot32_lr35902(const int8_t *weights, const int16_t *values,
                      const uint8_t *bias) __sdcccall(0);
int32_t dot24_i16_lr35902(const int16_t *left, const int16_t *right) __sdcccall(0);
#else
int32_t dot24_lr35902(const int8_t *weights, const int16_t *values, const uint8_t *bias);
int32_t dot32_lr35902(const int8_t *weights, const int16_t *values, const uint8_t *bias);
int32_t dot24_i16_lr35902(const int16_t *left, const int16_t *right);
#endif
#endif
"""
    rows = [", ".join(map(str, values[i:i + 12])) for i in range(0, len(values), 12)]
    source = "\n".join([
        '#include "multiply_table.h"', "",
        "/* floor(n*n/4); parity makes the two floors cancel exactly in",
        " * floor((a+b)^2/4)-floor((a-b)^2/4) == a*b. */",
        f"static const uint16_t quarter_square[{len(values)}] = {{",
        *("    " + row + "," for row in rows), "};", "",
        "static uint16_t multiply_unsigned(uint8_t a, uint8_t b) {",
        "    uint16_t sum = (uint16_t)a + b;",
        "    uint16_t difference = a >= b ? (uint16_t)(a - b) : (uint16_t)(b - a);",
        "    return (uint16_t)(quarter_square[sum] - quarter_square[difference]);",
        "}", "",
        "int32_t macmul_quarter(int8_t weight, int16_t activation) {",
        "    uint8_t magnitude = weight < 0 ? (uint8_t)(-(int16_t)weight) : (uint8_t)weight;",
        "    uint8_t low = (uint8_t)activation;",
        "    int8_t high = (int8_t)(activation >> 8);",
        "    uint8_t high_magnitude = high < 0 ? (uint8_t)(-(int16_t)high) : (uint8_t)high;",
        "    int32_t product = multiply_unsigned(magnitude, low);",
        "    int32_t upper = (int32_t)multiply_unsigned(magnitude, high_magnitude) << 8;",
        "    product = high < 0 ? product - upper : product + upper;",
        "    return weight < 0 ? -product : product;",
        "}", "",
        "#ifndef __SDCC",
        "int32_t macmul_lr35902(int8_t weight, int16_t activation) {",
        "    return (int32_t)weight * activation;",
        "}",
        "int32_t macmul_lr35902_quarter(int8_t weight, int16_t activation) {",
        "    return (int32_t)weight * activation;",
        "}",
        "int32_t macmul_u8_i16_lr35902_quarter(uint8_t weight, int16_t activation) {",
        "    return (int32_t)weight * activation;",
        "}",
        "static int32_t dot_fallback(const int8_t *weights, const int16_t *values, const uint8_t *bias, uint8_t count) {",
        "    uint8_t i; uint32_t bits=(uint32_t)bias[0]|((uint32_t)bias[1]<<8)|((uint32_t)bias[2]<<16)|((uint32_t)bias[3]<<24);",
        "    int32_t acc=(int32_t)bits; for(i=0;i<count;i++) acc+=(int32_t)weights[i]*values[i]; return acc;",
        "}",
        "int32_t dot24_lr35902(const int8_t *w,const int16_t *x,const uint8_t *b){return dot_fallback(w,x,b,24);}",
        "int32_t dot32_lr35902(const int8_t *w,const int16_t *x,const uint8_t *b){return dot_fallback(w,x,b,32);}",
        "int32_t dot24_i16_lr35902(const int16_t *a,const int16_t *b){uint8_t i;int32_t s=0;for(i=0;i<24;i++)s+=(int32_t)a[i]*b[i];return s;}",
        "#endif", "",
    ])
    for directory in (ROOT / "native", ROOT / "gb/src"):
        (directory / "multiply_table.h").write_text(header, encoding="utf-8")
        (directory / "multiply_table.c").write_text(source, encoding="utf-8")
    assembly = ["; AUTO-GENERATED quarter-square table", ".module quarter_square_table",
                ".area _CODE", ".globl _quarter_square_table", "_quarter_square_table::"]
    assembly += ["    .dw " + ", ".join(map(str, values[i:i + 12]))
                 for i in range(0, len(values), 12)]
    (ROOT / "gb/src/quarter_square_table.s").write_text("\n".join(assembly) + "\n",
                                                         encoding="utf-8")


if __name__ == "__main__": main()
