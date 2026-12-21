#pragma once
// Top-down renderer for streamable MAP2 files. +X is east, +Z south.
namespace survey {
constexpr int width=544,height=256;
bool open(unsigned world);
void close();
void clamp(float &x,float &z);
unsigned label(float x,float z);
bool render(unsigned *pixels,unsigned pitch,float x,float z,int scale);
}
