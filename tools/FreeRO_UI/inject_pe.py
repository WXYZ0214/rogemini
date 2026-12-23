import os
import sys
import shutil
import pefile

def inject_dll_to_exe(exe_path, dll_name, func_name, output_path=None):
    if not os.path.exists(exe_path):
        print(f"Error: {exe_path} not found!")
        return False

    if output_path is None:
        output_path = exe_path

    print(f"Loading PE: {exe_path}")
    pe = pefile.PE(exe_path)

    # 檢查是否已經導入該 DLL
    for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        if entry.dll.decode("ascii", errors="ignore").lower() == dll_name.lower():
            print(f"Notice: {dll_name} is already imported in {exe_path}!")
            pe.close()
            return True

    # 對齊計算輔助函數
    def align(val, alignment):
        return (val + alignment - 1) & ~(alignment - 1)

    file_align = pe.OPTIONAL_HEADER.FileAlignment
    sec_align = pe.OPTIONAL_HEADER.SectionAlignment

    last_sec = pe.sections[-1]
    new_sec_rva = align(last_sec.VirtualAddress + last_sec.Misc_VirtualSize, sec_align)
    new_sec_raw = align(last_sec.PointerToRawData + last_sec.SizeOfRawData, file_align)

    # 準備注入的導入表資料結構
    # 包含：
    # 1. 舊的 Import Descriptors
    # 2. 新增的 Import Descriptor (FreeRO_UI.dll)
    # 3. 結尾 NULL Descriptor
    # 4. ILT (OriginalFirstThunk)
    # 5. IAT (FirstThunk)
    # 6. DLL 名稱字串
    # 7. Hint / Name (函數名字串)

    dll_name_bytes = dll_name.encode("ascii") + b"\x00"
    func_name_bytes = b"\x00\x00" + func_name.encode("ascii") + b"\x00" # Hint (2 bytes) + Name + NULL

    # 讀取現有 Import Directory
    import_dir_rva = pe.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]].VirtualAddress
    import_dir_size = pe.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]].Size

    raw_data = bytearray(pe.get_memory_mapped_image())

    # 讀取既有的所有 Import Descriptors (直到全 0 結束)
    old_descriptors = b""
    cur_rva = import_dir_rva
    while True:
        desc_bytes = pe.get_data(cur_rva, 20)
        if desc_bytes == b"\x00" * 20 or len(desc_bytes) < 20:
            break
        old_descriptors += desc_bytes
        cur_rva += 20

    # 關閉 pe 避免 Windows 記憶體映射鎖定檔案
    pe.close()

    # 規劃新 Section 內的相對位移
    # Offset 0: All descriptors (old + new + null)
    num_descs = (len(old_descriptors) // 20) + 1 + 1 # old + new + null
    descs_size = num_descs * 20

    # ILT / IAT: 8 bytes each (1 thunk + 1 null thunk)
    ilt_offset = descs_size
    iat_offset = ilt_offset + 8
    dll_name_offset = iat_offset + 8
    hint_name_offset = dll_name_offset + len(dll_name_bytes)
    total_data_size = hint_name_offset + len(func_name_bytes)

    sec_raw_size = align(total_data_size, file_align)
    sec_virt_size = align(total_data_size, sec_align)

    # 填充新 Section 內容
    sec_content = bytearray(sec_raw_size)

    # 複製舊 descriptors
    sec_content[0:len(old_descriptors)] = old_descriptors

    # 計算各組件在新 section 中的 RVA
    new_desc_idx = len(old_descriptors)
    ilt_rva = new_sec_rva + ilt_offset
    iat_rva = new_sec_rva + iat_offset
    dll_name_rva = new_sec_rva + dll_name_offset
    hint_name_rva = new_sec_rva + hint_name_offset

    # 建構新 descriptor (20 bytes)
    # struct IMAGE_IMPORT_DESCRIPTOR {
    #     DWORD OriginalFirstThunk; (ILT)
    #     DWORD TimeDateStamp;
    #     DWORD ForwarderChain;
    #     DWORD Name;
    #     DWORD FirstThunk; (IAT)
    # };
    import struct
    new_desc = struct.pack("<IIIII", ilt_rva, 0, 0, dll_name_rva, iat_rva)
    sec_content[new_desc_idx : new_desc_idx + 20] = new_desc
    # 結尾是 20 bytes 的 0 (已預設為 0)

    # 填充 ILT 與 IAT
    thunk = struct.pack("<II", hint_name_rva, 0)
    sec_content[ilt_offset : ilt_offset + 8] = thunk
    sec_content[iat_offset : iat_offset + 8] = thunk

    # 填充字串
    sec_content[dll_name_offset : dll_name_offset + len(dll_name_bytes)] = dll_name_bytes
    sec_content[hint_name_offset : hint_name_offset + len(func_name_bytes)] = func_name_bytes

    # 建立新 Section Header
    # IMAGE_SECTION_HEADER is 40 bytes
    sec_name = b".froui\x00\x00"
    sec_characteristics = 0xC0000040 # IMAGE_SCN_MEM_READ | IMAGE_SCN_MEM_WRITE | IMAGE_SCN_CNT_INITIALIZED_DATA
    sec_header = struct.pack(
        "<8sIIIIIIHHI",
        sec_name,
        sec_virt_size,
        new_sec_rva,
        sec_raw_size,
        new_sec_raw,
        0, 0, 0, 0,
        sec_characteristics
    )

    # 檢查 PE Header 空間是否足夠塞入一個 40 bytes 的 section header
    pe_raw = bytearray(open(exe_path, "rb").read())
    pe_off = struct.unpack_from("<I", pe_raw, 0x3C)[0]
    num_sections = struct.unpack_from("<H", pe_raw, pe_off + 6)[0]
    opt_header_size = struct.unpack_from("<H", pe_raw, pe_off + 20)[0]
    first_sec_offset = pe_off + 24 + opt_header_size
    new_sec_header_offset = first_sec_offset + (num_sections * 40)

    # 檢查是否超出 SizeOfHeaders
    size_of_headers = struct.unpack_from("<I", pe_raw, pe_off + 24 + 60)[0]
    if new_sec_header_offset + 40 > size_of_headers:
        print("Error: Not enough space in PE header for new section!")
        return False

    # 寫入新的 Section Header
    pe_raw[new_sec_header_offset : new_sec_header_offset + 40] = sec_header

    # 更新 NumberOfSections
    struct.pack_into("<H", pe_raw, pe_off + 6, num_sections + 1)

    # 更新 SizeOfImage
    new_size_of_image = new_sec_rva + sec_virt_size
    struct.pack_into("<I", pe_raw, pe_off + 24 + 56, new_size_of_image)

    # 更新 Import Directory RVA 與 Size
    import_dir_offset = pe_off + 24 + 96 + (pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"] * 8)
    struct.pack_into("<II", pe_raw, import_dir_offset, new_sec_rva, descs_size)

    # 將新的 Section 資料追加到檔案末尾（對齊到 new_sec_raw）
    if len(pe_raw) < new_sec_raw:
        pe_raw.extend(b"\x00" * (new_sec_raw - len(pe_raw)))
    pe_raw.extend(sec_content)

    # 存檔
    with open(output_path, "wb") as f:
        f.write(pe_raw)

    print(f"Successfully injected {dll_name} -> {func_name} into {output_path}!")
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python inject_pe.py <path_to_freero.exe> [--apply]")
        sys.exit(1)

    target_exe = sys.argv[1]
    apply_mode = "--apply" in sys.argv

    if not apply_mode:
        print("=== DRY RUN MODE ===")
        print(f"Target: {target_exe}")
        print("Run with --apply to perform actual modification.")
    else:
        backup = target_exe + ".bak_pre_froui"
        if not os.path.exists(backup):
            shutil.copy2(target_exe, backup)
            print(f"Created backup: {backup}")
        inject_dll_to_exe(target_exe, "FreeRO_UI.dll", "FreeRO_UI_Init")
