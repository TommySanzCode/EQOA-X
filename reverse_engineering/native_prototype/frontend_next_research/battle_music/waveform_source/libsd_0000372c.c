/* ===== 0000372c FUN_0000372c ===== */

void FUN_0000372c(uint param_1,undefined4 param_2)

{
  undefined2 *puVar1;
  
  puVar1 = (undefined2 *)(*(int *)(&DAT_00004930 + (param_1 >> 6 & 0x3fc)) + (param_1 & 1) * 0x400);
  *puVar1 = (short)param_2;
  puVar1[1] = (ushort)((uint)param_2 >> 0x10) & 0xff;
  return;
}



