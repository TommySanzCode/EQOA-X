/* ===== 00003670 FUN_00003670 ===== */

void FUN_00003670(uint param_1,undefined2 param_2)

{
  *(undefined2 *)
   (*(int *)(&DAT_00004930 + (param_1 >> 6 & 0x3fc)) +
    (param_1 & 1) * ((uint)((param_1 & 0x80) != 0) * -0x3d8 + 0x400) + (param_1 & 0x3e) * 8) =
       param_2;
  return;
}



