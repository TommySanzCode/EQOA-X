/* ===== 00003c20 FUN_00003c20 ===== */

void FUN_00003c20(uint param_1,uint param_2)

{
  short sVar1;
  uint uVar2;
  uint uVar3;
  uint uVar4;
  undefined4 local_18 [2];
  
  sVar1 = *(short *)((int)&DAT_00005270 + (param_1 & 0xe) + 2);
  FUN_00004744(local_18);
  uVar3 = param_1 & 1 | 0x2300;
  uVar2 = FUN_000036cc(uVar3);
  uVar4 = (uint)sVar1;
  FUN_00003670(uVar3,(uVar2 & ~(1 << (uVar4 & 0x1f)) | (param_2 & 1) << (uVar4 & 0x1f)) & 0xffff);
  FUN_0000474c(local_18[0]);
  return;
}



