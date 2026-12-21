/* ===== 00003cbc FUN_00003cbc ===== */

void FUN_00003cbc(ushort param_1,uint param_2)

{
  uint uVar1;
  ushort uVar2;
  undefined4 local_18 [2];
  
  if ((param_1 & 0xfffe) == 10) {
    FUN_00003af0(param_2 & 0xffff);
  }
  else if ((param_1 & 0xfffe) == 8) {
    FUN_00004744(local_18);
    uVar2 = param_1 & 1 | 0x2300;
    uVar1 = FUN_000036cc(uVar2);
    FUN_00003670(uVar2,uVar1 & 0xc0ff | (param_2 & 0x3f) << 8);
    FUN_0000474c(local_18[0]);
  }
  else {
    FUN_00003c20(param_1,param_2 & 0xffff);
  }
  return;
}



