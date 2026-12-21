/* ===== 0000250c FUN_0000250c ===== */

undefined4 FUN_0000250c(void)

{
  undefined4 uVar1;
  undefined4 local_40;
  undefined4 local_3c;
  undefined2 local_38;
  undefined2 local_36;
  undefined4 local_34;
  undefined4 local_30;
  undefined4 local_2c;
  undefined4 local_28 [2];
  undefined4 *local_20;
  undefined4 local_1c;
  undefined4 local_18;
  code *local_14;
  undefined4 local_10;
  undefined4 local_c;
  
  FUN_00008d84("Iop : SdInitSpu()\n");
  FUN_00008ec0(0);
  FUN_00008ef0(10,0x800);
  FUN_00008ed8(0x1600,0xffffff);
  FUN_00008ed8(0x1601,0xffffff);
  FUN_00008ec8(0xffff,0);
  FUN_00008ec8(0xffff,0);
  FUN_00008ec8(0xffff,0);
  FUN_00008ec8(0xffff,0);
  FUN_00008ec8(0x980,0x3fff);
  FUN_00008ec8(0xa80,0x3fff);
  FUN_00008ec8(0x981,0x3fff);
  FUN_00008ec8(0xa81,0x3fff);
  local_40 = 0;
  local_3c = 0x100;
  local_38 = 0;
  local_36 = 0;
  local_34 = 0;
  local_30 = 0;
  FUN_00008f08(0,&local_40);
  FUN_00008f08(1,&local_40);
  FUN_00008ec8(0xf80,0);
  FUN_00008ec8(0x1080,0);
  FUN_00008ec8(0xf81,0);
  FUN_00008ec8(0x1081,0);
  FUN_00008ec8(0xb80,0);
  FUN_00008ec8(0xc80,0);
  FUN_00008ec8(0xb81,0);
  FUN_00008ec8(0xc81,0);
  local_2c = 10000;
  local_20 = &DAT_00010134;
  FUN_00008e2c(10000,local_28);
  local_20[2] = local_28[0];
  uVar1 = FUN_00008e50(1,0x20,1);
  local_20[1] = uVar1;
  if ((int)local_20[1] < 1) {
    FUN_00008d84("Iop : Can\'t allocate hardware timer.\n");
    uVar1 = 0xffffffff;
  }
  else {
    FUN_00008e60(local_20[1],local_20[2],FUN_00002494,local_20);
    FUN_00008e68(local_20[1],1,0,1);
    local_1c = 0x2000000;
    local_14 = FUN_000020f8;
    local_c = 0x1d;
    local_10 = 0x1000;
    local_18 = 0;
    DAT_00011264 = FUN_00008de4(&local_1c);
    FUN_00008df4(DAT_00011264,0);
    *local_20 = DAT_00011264;
    FUN_00008e70(local_20[1]);
    FUN_00000000();
    uVar1 = 0;
  }
  return uVar1;
}



