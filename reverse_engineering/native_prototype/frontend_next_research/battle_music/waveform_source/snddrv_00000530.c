/* ===== 00000530 FUN_00000530 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00000530(uint param_1)

{
  uint uVar1;
  uint uVar2;
  int unaff_gp;
  
  uVar1 = DAT_0001120c;
  uVar2 = *(uint *)(unaff_gp + -0x7fe8);
  _DAT_00011260 = param_1;
  FUN_00008ec8(uVar2 & 0xffff,param_1 & 0xffff);
  FUN_00008ec8(uVar2 & 0xffff | 0x100,0);
  FUN_00008ec8(uVar1 & 0xffff,0);
  FUN_00008ec8(uVar1 & 0xffff | 0x100,_DAT_00011260 & 0xffff);
  return 0;
}



