/* ===== 00000614 FUN_00000614 ===== */

undefined4 FUN_00000614(void)

{
  bool bVar1;
  uint uVar2;
  uint uVar3;
  int iVar4;
  int unaff_gp;
  
  uVar2 = DAT_0001120c;
  uVar3 = *(uint *)(unaff_gp + -0x7fe8);
  while( true ) {
    FUN_00008e9c();
    if (DAT_0001122c != 0) {
      DAT_00011220 = 6;
      DAT_0001122c = 0;
    }
    if (*(int *)(unaff_gp + -0x7fec) != 0) break;
    if ((DAT_00011258 != -1) && (DAT_00011220 != 6)) {
      if (DAT_00011220 < 7) {
        if (DAT_00011220 == 3) {
          DAT_00011224 = 0;
          DAT_0001125c = 0;
          iVar4 = FUN_00000bb0(0);
          if (iVar4 < 0) {
            if (-1 < DAT_00011258) {
              FUN_00001528(DAT_00011258);
              DAT_00011258 = -1;
            }
            DAT_00011220 = 6;
          }
          else {
            iVar4 = FUN_00000bb0(1);
            if (iVar4 < 0) {
              if (-1 < DAT_00011258) {
                FUN_00001528(DAT_00011258);
                DAT_00011258 = -1;
              }
              DAT_00011220 = 6;
            }
            else {
              FUN_00000c90(0);
              while ((iVar4 = FUN_00000e34(), iVar4 == 0 && (DAT_00011220 != 6))) {
                FUN_00008e9c();
              }
              if (DAT_00011220 != 6) {
                FUN_00000c90(1);
                while ((iVar4 = FUN_00000e34(), iVar4 == 0 && (DAT_00011220 != 6))) {
                  FUN_00008e9c();
                }
                if (DAT_00011220 != 6) {
                  FUN_00008ee0(uVar3 & 0xffff | 0x2040,DAT_00011250);
                  FUN_00008ee0(uVar2 & 0xffff | 0x2040,DAT_00011254);
                  FUN_00008ec8(uVar3 & 0xffff | 0x200,0xeb3);
                  FUN_00008ec8(uVar2 & 0xffff | 0x200,0xeb3);
                  FUN_00008ec8(uVar3 & 0xffff,DAT_00011260);
                  FUN_00008ec8(uVar3 & 0xffff | 0x100,0);
                  FUN_00008ec8(uVar2 & 0xffff,0);
                  FUN_00008ec8(uVar2 & 0xffff | 0x100,DAT_00011260);
                  FUN_00008ed8(0x1501,0xc00000);
                  if (DAT_00011220 != 6) {
                    DAT_00011220 = 7;
                  }
                }
              }
            }
          }
        }
      }
      else if ((DAT_00011220 == 7) && (iVar4 = FUN_00000e34(), iVar4 != 0)) {
        iVar4 = FUN_00008ee8(uVar3 & 0xffff | 0x2240);
        bVar1 = false;
        if ((DAT_00011224 == 0) && (DAT_00011250 + 0x10000 <= iVar4)) {
          DAT_00011224 = 1;
          bVar1 = true;
        }
        else if ((DAT_00011224 == 1) && (iVar4 < DAT_00011250 + 0x10000)) {
          DAT_00011224 = 0;
          bVar1 = true;
        }
        if (bVar1) {
          iVar4 = FUN_00000bb0(1 - DAT_00011224);
          if (iVar4 < 0) {
            DAT_00011220 = 6;
            FUN_00008ef0(5,0);
            FUN_00008ed8(0x1601,0xc00000);
            if (-1 < DAT_00011258) {
              FUN_00001528(DAT_00011258);
              DAT_00011258 = -1;
            }
          }
          else {
            FUN_00000c90(1 - DAT_00011224);
          }
        }
      }
    }
  }
  return 0;
}



