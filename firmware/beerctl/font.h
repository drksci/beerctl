// 7-segment font. Bit order: 0=a 1=b 2=c 3=d 4=e 5=f 6=g 7=dp
//
//    aaa
//   f   b
//    ggg
//   e   c
//    ddd  dp
#pragma once
#include <Arduino.h>
#if defined(__AVR__)
#include <avr/pgmspace.h>
#endif

#define SEG_DP    0x80
#define SEG_MINUS 0x40

const uint8_t FONT_DIGITS[10] PROGMEM = {
  0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F
};

// A..Z, best-effort. M and W are approximations; K looks like H.
const uint8_t FONT_ALPHA[26] PROGMEM = {
  0x77, // A
  0x7C, // b
  0x39, // C
  0x5E, // d
  0x79, // E
  0x71, // F
  0x3D, // G
  0x76, // H
  0x30, // I
  0x1E, // J
  0x75, // K
  0x38, // L
  0x37, // M (upside-down U)
  0x54, // n
  0x3F, // O
  0x73, // P
  0x67, // q
  0x50, // r
  0x6D, // S
  0x78, // t
  0x3E, // U
  0x1C, // v
  0x2A, // W
  0x76, // X
  0x6E, // y
  0x5B, // Z
};

inline uint8_t segDigit(uint8_t d) { return pgm_read_byte(&FONT_DIGITS[d % 10]); }

inline uint8_t segChar(char ch) {
  if (ch >= '0' && ch <= '9') return segDigit(ch - '0');
  if (ch >= 'a' && ch <= 'z') ch -= 32;
  if (ch >= 'A' && ch <= 'Z') return pgm_read_byte(&FONT_ALPHA[ch - 'A']);
  switch (ch) {
    case '-':  return SEG_MINUS;
    case '_':  return 0x08;
    case '?':  return 0x53;           // a b g e
    case '!':  return 0x02 | SEG_DP;  // b + dp
    case '\'': return 0x20;
    case '*':  return 0x63;           // degree sign
    case '=':  return 0x48;
    default:   return 0x00;           // space and anything unknown
  }
}

// Render text into segment cells. A '.' merges into the previous cell's dp.
// Returns the number of cells written.
inline uint8_t renderText(const char *s, uint8_t *out, uint8_t maxCells) {
  uint8_t n = 0;
  for (; *s && n <= maxCells; s++) {
    if (*s == '.' && n > 0) { out[n - 1] |= SEG_DP; continue; }
    if (n == maxCells) break;
    out[n++] = segChar(*s);
  }
  return n;
}
