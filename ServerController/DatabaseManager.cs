using MySql.Data.MySqlClient;
using System;
using System.Collections.Generic;
using System.Data;

namespace FreeROController
{
    public class DatabaseManager
    {
        private readonly string _connStr;

        public DatabaseManager(string ip, int port, string id, string pw, string db)
        {
            _connStr = $"Server={ip};Port={port};Uid={id};Pwd={pw};Database={db};Charset=utf8mb4;SslMode=None;AllowPublicKeyRetrieval=True;";
        }

        public DataTable Query(string sql, params MySqlParameter[] parameters)
        {
            using var conn = new MySqlConnection(_connStr);
            conn.Open();
            using var cmd = new MySqlCommand(sql, conn);
            if (parameters != null) cmd.Parameters.AddRange(parameters);
            using var da = new MySqlDataAdapter(cmd);
            var dt = new DataTable();
            da.Fill(dt);
            return dt;
        }

        public int Execute(string sql, params MySqlParameter[] parameters)
        {
            using var conn = new MySqlConnection(_connStr);
            conn.Open();
            using var cmd = new MySqlCommand(sql, conn);
            if (parameters != null) cmd.Parameters.AddRange(parameters);
            return cmd.ExecuteNonQuery();
        }

        public object Scalar(string sql, params MySqlParameter[] parameters)
        {
            using var conn = new MySqlConnection(_connStr);
            conn.Open();
            using var cmd = new MySqlCommand(sql, conn);
            if (parameters != null) cmd.Parameters.AddRange(parameters);
            return cmd.ExecuteScalar();
        }

        // 線上玩家列表
        public DataTable GetOnlinePlayers()
        {
            return Query(@"
                SELECT c.account_id, c.char_id, c.name, c.base_level, c.job_level, c.class,
                       c.last_map, c.last_x, c.last_y, a.userid, a.state, a.logincount
                FROM `char` c
                INNER JOIN login a ON c.account_id = a.account_id
                WHERE c.online = 1
                ORDER BY c.base_level DESC");
        }

        // 玩家背包道具
        public DataTable GetPlayerInventory(int charId)
        {
            return Query(@"
                SELECT i.nameid, i.amount, i.identify, i.refine, i.card0, i.card1, i.card2, i.card3,
                       i.equip, i.expire_time, i.bound,
                       COALESCE(id.name_japanese, id.name_english, CONCAT('Item#', i.nameid)) AS item_name
                FROM inventory i
                LEFT JOIN item_db id ON i.nameid = id.id
                WHERE i.char_id = @charId
                ORDER BY i.nameid", new MySqlParameter("@charId", charId));
        }

        // 玩家裝備
        public DataTable GetPlayerEquip(int charId)
        {
            return Query(@"
                SELECT i.nameid, i.amount, i.identify, i.refine, i.card0, i.card1, i.card2, i.card3,
                       i.equip, i.expire_time, i.bound,
                       COALESCE(id.name_japanese, id.name_english, CONCAT('Item#', i.nameid)) AS item_name
                FROM inventory i
                LEFT JOIN item_db id ON i.nameid = id.id
                WHERE i.char_id = @charId AND i.equip != 0
                ORDER BY i.nameid", new MySqlParameter("@charId", charId));
        }

        // 玩家倉庫
        public DataTable GetPlayerStorage(int accountId)
        {
            return Query(@"
                SELECT s.nameid, s.amount, s.identify, s.refine, s.card0, s.card1, s.card2, s.card3,
                       s.expire_time, s.bound,
                       COALESCE(id.name_japanese, id.name_english, CONCAT('Item#', s.nameid)) AS item_name
                FROM storage s
                LEFT JOIN item_db id ON s.nameid = id.id
                WHERE s.account_id = @accountId
                ORDER BY s.nameid", new MySqlParameter("@accountId", accountId));
        }

        // 搜尋玩家 by name
        public DataTable SearchPlayer(string name)
        {
            return Query(@"
                SELECT c.account_id, c.char_id, c.name, c.base_level, c.job_level, c.class,
                       c.last_map, c.last_x, c.last_y, c.online, a.userid, a.state
                FROM `char` c
                INNER JOIN login a ON c.account_id = a.account_id
                WHERE c.name LIKE @name
                ORDER BY c.base_level DESC", new MySqlParameter("@name", $"%{name}%"));
        }

        // 帳號管理 - 取得帳號列表
        public DataTable GetAccounts(int limit = 100, int offset = 0)
        {
            return Query(@"
                SELECT a.account_id, a.userid, a.state, a.email, a.logincount,
                       a.lastlogin, a.unban_time, a.expiration_time,
                       COALESCE(v.vip_level, 1) AS vip_level
                FROM login a
                LEFT JOIN pandas_vip_level v ON a.account_id = v.account_id
                WHERE a.sex != 'S'
                ORDER BY a.account_id
                LIMIT @limit OFFSET @offset",
                new MySqlParameter("@limit", limit),
                new MySqlParameter("@offset", offset));
        }

        // 停權/解權
        public int SetAccountState(int accountId, int state)
        {
            return Execute("UPDATE login SET state = @state WHERE account_id = @accountId",
                new MySqlParameter("@state", state),
                new MySqlParameter("@accountId", accountId));
        }

        // 修改 VIP 等級
        public int SetVipLevel(int accountId, int level)
        {
            return Execute(@"
                INSERT INTO pandas_vip_level (account_id, vip_level)
                VALUES (@accountId, @level)
                ON DUPLICATE KEY UPDATE vip_level = @level",
                new MySqlParameter("@accountId", accountId),
                new MySqlParameter("@level", level));
        }

        // 線上人數
        public int GetOnlineCount()
        {
            var result = Scalar("SELECT COUNT(*) FROM `char` WHERE online = 1");
            return result != null ? Convert.ToInt32(result) : 0;
        }

        // 取得道具名稱 by id
        public string GetItemName(uint itemId)
        {
            var result = Scalar("SELECT name_japanese FROM item_db WHERE id = @id", new MySqlParameter("@id", itemId));
            return result?.ToString() ?? $"Item#{itemId}";
        }
    }
}
