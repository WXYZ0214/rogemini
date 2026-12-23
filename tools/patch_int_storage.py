# -*- coding: utf-8 -*-
path = 'src/char/int_storage.cpp'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

target = """#ifdef Pandas_Fix_Storage_CharSelect_Dupe
/**
 * Log unique_id that exists in both inventory and account storage (detect-only, never delete).
 */
static void storage_warn_duplicate_unique_id(uint32 account_id, uint32 char_id) {
\tif( SQL_ERROR == Sql_Query(sql_handle,
\t\t"SELECT i.`unique_id`, i.`nameid` FROM `%s` i INNER JOIN `%s` s ON i.`unique_id` = s.`unique_id` "
\t\t"WHERE i.`char_id` = '%u' AND i.`unique_id` <> 0 LIMIT 20",
\t\tschema_config.inventory_db, schema_config.storage_db, char_id) )
\t{
\t\tSql_ShowDebug(sql_handle);
\t\treturn;
\t}

\twhile( SQL_SUCCESS == Sql_NextRow(sql_handle) ){
\t\tchar* uid_str = nullptr;
\t\tchar* nameid_str = nullptr;

\t\tSql_GetData(sql_handle, 0, &uid_str, nullptr);
\t\tSql_GetData(sql_handle, 1, &nameid_str, nullptr);
\t\tShowWarning("Duplicate unique_id %s (nameid %s) in inventory (char %u) and storage (account %u).\\n",
\t\t\tuid_str ? uid_str : "?", nameid_str ? nameid_str : "?", char_id, account_id);
\t}
\tSql_FreeResult(sql_handle);
}
#endif // Pandas_Fix_Storage_CharSelect_Dupe"""

replacement = """#ifdef Pandas_Fix_Storage_CharSelect_Dupe
/**
 * Log unique_id that exists across inventory, cart, storage, and premium storages (detect-only, never delete).
 */
static void storage_warn_duplicate_unique_id(uint32 account_id, uint32 char_id) {
\tstruct {
\t\tconst char* name;
\t\tconst char* table;
\t\tconst char* owner_col;
\t\tuint32 owner_id;
\t} targets[] = {
\t\t{ "storage", schema_config.storage_db, "account_id", account_id },
\t\t{ "cart", schema_config.cart_db, "char_id", char_id },
\t\t{ "stor1", inter_premiumStorage_getTableName(1), "account_id", account_id },
\t\t{ "stor2", inter_premiumStorage_getTableName(2), "account_id", account_id },
\t\t{ "stor3", inter_premiumStorage_getTableName(3), "account_id", account_id },
\t};

\tfor (const auto& t : targets) {
\t\tif (!t.table || !t.table[0]) continue;

\t\tif (SQL_ERROR == Sql_Query(sql_handle,
\t\t\t"SELECT i.`unique_id`, i.`nameid` FROM `%s` i INNER JOIN `%s` s ON i.`unique_id` = s.`unique_id` "
\t\t\t"WHERE i.`char_id` = '%u' AND s.`%s` = '%u' AND i.`unique_id` <> 0 LIMIT 10",
\t\t\tschema_config.inventory_db, t.table, char_id, t.owner_col, t.owner_id))
\t\t{
\t\t\tSql_ShowDebug(sql_handle);
\t\t\tcontinue;
\t\t}

\t\twhile (SQL_SUCCESS == Sql_NextRow(sql_handle)) {
\t\t\tchar* uid_str = nullptr;
\t\t\tchar* nameid_str = nullptr;

\t\t\tSql_GetData(sql_handle, 0, &uid_str, nullptr);
\t\t\tSql_GetData(sql_handle, 1, &nameid_str, nullptr);
\t\t\tShowWarning("Duplicate unique_id %s (nameid %s) in inventory (char %u) and %s (%s %u).\\n",
\t\t\t\tuid_str ? uid_str : "?", nameid_str ? nameid_str : "?", char_id, t.name, t.owner_col, t.owner_id);
\t\t}
\t\tSql_FreeResult(sql_handle);
\t}
}
#endif // Pandas_Fix_Storage_CharSelect_Dupe"""

# 處理 CRLF 與 LF
norm_content = content.replace('\r\n', '\n')
norm_target = target.replace('\r\n', '\n')
norm_replacement = replacement.replace('\r\n', '\n')

if norm_target in norm_content:
    if '\r\n' in content:
        content = content.replace(target.replace('\n', '\r\n'), replacement.replace('\n', '\r\n'), 1)
    else:
        content = norm_content.replace(norm_target, norm_replacement, 1)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("int_storage.cpp successfully patched!")
else:
    print("Error: target not found in int_storage.cpp!")
