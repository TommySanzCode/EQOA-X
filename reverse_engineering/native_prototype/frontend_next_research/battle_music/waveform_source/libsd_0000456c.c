/* ===== 0000456c FUN_0000456c ===== */

undefined4 FUN_0000456c(uint param_1)

{
  undefined4 uVar1;
  
  FUN_000015f8();
  if ((param_1 & 0xf) == 0) {
    FUN_00001e8c(0);
  }
  uVar1 = FUN_000042e4(param_1);
  FUN_00004014();
  FUN_00001648(param_1 & 0xf);
  FUN_00004734(0x24);
  FUN_00004734(0x28);
  FUN_00004734(9);
  FUN_00004724(0x24,1,FUN_000027c8,&DAT_000052d8);
  FUN_00004724(0x28,1,FUN_000027c8,&DAT_000052e0);
  FUN_00004724(9,1,FUN_00003ef0,DAT_000052c4);
  DAT_000052b8 = 1;
  FUN_00001e70();
  return uVar1;
}



