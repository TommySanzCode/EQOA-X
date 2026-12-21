/* ===== 00004014 FUN_00004014 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_00004014(void)

{
  undefined2 *puVar1;
  undefined2 *puVar2;
  undefined2 *puVar3;
  undefined2 *puVar4;
  undefined2 *puVar5;
  int local_28;
  
  puVar1 = &DAT_000052e8;
  puVar3 = (undefined2 *)&DAT_bf900000;
  puVar2 = (undefined2 *)&DAT_bf900400;
  puVar5 = (undefined2 *)&DAT_bf9001c0;
  _DAT_bf9001a8 = 0;
  _DAT_bf9001aa = 0x2800;
  local_28 = 0;
  puVar4 = (undefined2 *)&DAT_bf9005c0;
  do {
    _DAT_bf9001ac = *puVar1;
    local_28 = local_28 + 1;
    puVar1 = puVar1 + 1;
  } while (local_28 < 8);
  _DAT_bf90019a = _DAT_bf90019a & 0xffcf | 0x10;
  local_28 = 0;
  do {
    if ((_DAT_bf900344 & 0x400) == 0) break;
    FUN_00002130(1);
    local_28 = local_28 + 1;
  } while (local_28 < 0x1000001);
  _DAT_bf90019a = _DAT_bf90019a & 0xffcf;
  local_28 = 0;
  do {
    *puVar2 = 0;
    *puVar3 = *puVar2;
    puVar2[1] = 0;
    puVar3[1] = puVar2[1];
    puVar2[2] = 0x3fff;
    puVar3[2] = puVar2[2];
    puVar2[3] = 0;
    puVar1 = puVar2 + 4;
    puVar3[3] = puVar2[3];
    *puVar1 = 0;
    puVar2 = puVar2 + 8;
    puVar3[4] = *puVar1;
    puVar3 = puVar3 + 8;
    *puVar4 = 0;
    *puVar5 = *puVar4;
    puVar4[1] = 0x2800;
    puVar5[1] = puVar4[1];
    puVar4 = puVar4 + 6;
    local_28 = local_28 + 1;
    puVar5 = puVar5 + 6;
  } while (local_28 < 0x18);
  _DAT_bf9005a0 = 0xffff;
  _DAT_bf9001a0 = 0xffff;
  _DAT_bf9005a2 = 0xff;
  _DAT_bf9001a2 = 0xff;
  FUN_00002130(3);
  _DAT_bf9005a4 = 0xffff;
  _DAT_bf9001a4 = 0xffff;
  _DAT_bf9005a6 = 0xff;
  _DAT_bf9001a6 = 0xff;
  FUN_00002130(3);
  _DAT_bf900342 = 0;
  _DAT_bf900340 = 0;
  return;
}



