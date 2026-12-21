/* ===== 00000bb0 FUN_00000bb0 ===== */

undefined4 FUN_00000bb0(int param_1)

{
  int iVar1;
  undefined4 uVar2;
  
  iVar1 = FUN_00001134(DAT_00011258,(&DAT_00011248)[param_1],0x20000);
  if (iVar1 < 0x20000) {
    uVar2 = 0xffffffff;
  }
  else {
    uVar2 = 0;
  }
  return uVar2;
}



