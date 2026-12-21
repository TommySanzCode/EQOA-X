/* ===== 0000379c FUN_0000379c ===== */

void FUN_0000379c(uint param_1,uint param_2)

{
  ushort *puVar1;
  
  puVar1 = (ushort *)
           (*(int *)(&DAT_00004930 + (param_1 >> 6 & 0x3fc)) + (param_1 & 1) * 0x400 +
           (param_1 & 0x3e) * 6);
  *puVar1 = (ushort)(param_2 >> 0x11);
  if ((undefined1 *)(param_1 & 0xff00) != &LAB_00001d00) {
    puVar1[1] = (ushort)(param_2 >> 1) & 0xfff8;
  }
  return;
}



