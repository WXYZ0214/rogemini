# -*- coding: utf-8 -*-
"""
make_test_exe.py — 由「原始」freero.exe 產生可選載入 FreeRO_UI.dll 的測試版 exe（不修改來源檔）。
做法：新增一個 .froui 區段放入口 stub，入口點改指向 stub：
    pushad / pushfd / push "FreeRO_UI.dll" / call [IAT:KERNEL32!LoadLibraryA] / popfd / popad / push OEP / ret
DLL 不存在時 LoadLibraryA 只回傳 NULL，遊戲照常啟動（不再是硬性匯入）。
用法：python make_test_exe.py <原始exe> <輸出exe>
      （不帶參數＝讀 %USERPROFILE%\\Desktop\\自由仙境\\freero.exe.bak_pre_froui，輸出到 out\\freero_froui_test.exe）
"""
import sys, struct, shutil
import pefile

DLL_NAME = b"FreeRO_UI.dll\0"

def align(v, a):
    return (v + a - 1) // a * a

def main(src, dst):
    pe = pefile.PE(src)
    if pe.FILE_HEADER.Machine != 0x14c:
        raise SystemExit("不是 32 位元 exe")
    for s in pe.sections:
        if s.Name.rstrip(b"\0") == b".froui":
            raise SystemExit("來源 exe 已含 .froui 區段，請使用原始 exe")
    if pe.OPTIONAL_HEADER.DllCharacteristics & 0x40:
        raise SystemExit("exe 啟用 DYNAMICBASE，stub 的絕對位址不適用")
    base = pe.OPTIONAL_HEADER.ImageBase
    iat_lla = None
    for d in pe.DIRECTORY_ENTRY_IMPORT:
        if d.dll.lower() == b"kernel32.dll":
            for imp in d.imports:
                if imp.name == b"LoadLibraryA":
                    iat_lla = imp.address  # 絕對位址（ImageBase + IAT RVA）
    if not iat_lla:
        raise SystemExit("找不到 KERNEL32!LoadLibraryA 匯入")
    for d in pe.DIRECTORY_ENTRY_IMPORT:
        if b"freero_ui" in d.dll.lower():
            raise SystemExit("來源 exe 已硬性匯入 FreeRO_UI.dll，請使用原始 exe")

    fa = pe.OPTIONAL_HEADER.FileAlignment
    sa = pe.OPTIONAL_HEADER.SectionAlignment
    last = pe.sections[-1]
    data = bytearray(open(src, "rb").read())
    overlay_off = last.PointerToRawData + last.SizeOfRawData
    if len(data) != overlay_off:
        raise SystemExit("exe 有 overlay，未處理")

    # 新區段標頭位置要有空間
    sh_off = pe.sections[-1].get_file_offset() + 40
    if sh_off + 40 > pe.OPTIONAL_HEADER.SizeOfHeaders or any(data[sh_off:sh_off + 40]):
        raise SystemExit("區段表後沒有空間")
    if pe.sections[0].PointerToRawData < sh_off + 40:
        raise SystemExit("區段表空間不足")

    new_rva = align(last.VirtualAddress + max(last.Misc_VirtualSize, last.SizeOfRawData), sa)
    new_raw = overlay_off
    oep = base + pe.OPTIONAL_HEADER.AddressOfEntryPoint
    str_va = base + new_rva + 0x40
    stub = bytearray()
    stub += b"\x60\x9c"                                  # pushad; pushfd
    stub += b"\x68" + struct.pack("<I", str_va)           # push offset "FreeRO_UI.dll"
    stub += b"\xff\x15" + struct.pack("<I", iat_lla)      # call dword ptr [LoadLibraryA]
    stub += b"\x9d\x61"                                  # popfd; popad
    stub += b"\x68" + struct.pack("<I", oep) + b"\xc3"    # push OEP; ret
    body = bytearray(0x80)
    body[0:len(stub)] = stub
    body[0x40:0x40 + len(DLL_NAME)] = DLL_NAME
    raw_size = align(len(body), fa)
    body += b"\0" * (raw_size - len(body))

    hdr = struct.pack("<8sIIIIIIHHI", b".froui\0\0", len(body), new_rva, raw_size, new_raw,
                      0, 0, 0, 0, 0x60000020)  # CODE | EXECUTE | READ
    data[sh_off:sh_off + 40] = hdr
    data += body

    fh = pe.FILE_HEADER.get_file_offset()
    struct.pack_into("<H", data, fh + 2, pe.FILE_HEADER.NumberOfSections + 1)
    oh = pe.OPTIONAL_HEADER.get_file_offset()
    struct.pack_into("<I", data, oh + 16, new_rva)                         # AddressOfEntryPoint
    struct.pack_into("<I", data, oh + 56, align(new_rva + len(body), sa))  # SizeOfImage
    open(dst, "wb").write(data)

    chk = pefile.PE(dst)
    chk.OPTIONAL_HEADER.CheckSum = chk.generate_checksum()
    chk.write(dst)
    print("OK", dst)
    print("  OEP 0x%08x  stub VA 0x%08x  LoadLibraryA IAT 0x%08x  size %d" % (oep, base + new_rva, iat_lla, len(data)))

if __name__ == "__main__":
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    if len(sys.argv) == 3:
        main(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 1:
        src = os.path.join(os.environ.get("USERPROFILE", ""), "Desktop", "自由仙境", "freero.exe.bak_pre_froui")
        os.makedirs(os.path.join(here, "out"), exist_ok=True)
        main(src, os.path.join(here, "out", "freero_froui_test.exe"))
    else:
        raise SystemExit(__doc__)
