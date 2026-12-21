/* ===== 00000000 FUN_00000000 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00000000(void)

{
  undefined4 uVar1;
  int unaff_gp;
  undefined4 local_20;
  undefined4 local_1c;
  undefined4 local_18;
  undefined4 local_14;
  undefined4 local_10;
  undefined4 local_c;
  
  FUN_00008d84("SdInitBgmSystem()\n");
  FUN_00008d84("BGM CHANNEL SIZE: %d\n",0x10000);
  *(undefined4 *)(unaff_gp + -0x7fec) = 0;
  local_20 = 0x2000000;
  local_18 = 0x614;
  local_10 = 0x1d;
  local_14 = 0x800;
  local_1c = 0;
  uVar1 = FUN_00008de4(&local_20);
  *(undefined4 *)(unaff_gp + -0x7ff0) = uVar1;
  FUN_00008df4(*(undefined4 *)(unaff_gp + -0x7ff0),0);
  FUN_00008f10(1,0xc4c,0);
  FUN_00008cf8(&local_c);
  DAT_00011248 = FUN_00008ccc(0,0x20000,0);
  DAT_0001124c = FUN_00008ccc(0,0x20000,0);
  if ((DAT_00011248 == 0) || (DAT_0001124c == 0)) {
    FUN_00008d84("BGM AllocSysMemory Failed!\n");
  }
  FUN_00008d00(local_c);
  DAT_00011258 = 0xffffffff;
  _DAT_00011260 = 0x3fff;
  DAT_0001125c = 0;
  DAT_00011228 = 0;
  DAT_0001122c = 0;
  FUN_00008f34();
  return 0;
}



