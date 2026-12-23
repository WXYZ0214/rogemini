// Copyright (c) rAthena Dev Teams - Licensed under GNU GPL
// For more information, see LICENCE in the main folder

#ifndef MAPREG_HPP
#define MAPREG_HPP

#include <common/cbasetypes.hpp>
#include <common/db.hpp>

struct mapreg_save {
	int64 uid;         ///< 唯一識別碼
	union {
		int64 i;         ///< 數值
		char *str;     ///< 字串值
	} u;
	bool is_string;    ///< true＝字串，false＝數值
	bool save;         ///< 是否有待寫入的儲存操作
};

extern struct reg_db regs;
extern bool skip_insert;

void mapreg_reload(void);
void mapreg_final(void);
void mapreg_init(void);
bool mapreg_config_read(const char* w1, const char* w2);

int64 mapreg_readreg(int64 uid);
char* mapreg_readregstr(int64 uid);
bool mapreg_setreg(int64 uid, int64 val);
bool mapreg_setregstr(int64 uid, const char* str);
int mapreg_destroyreg(DBKey key, DBData *data, va_list ap);

#endif /* MAPREG_HPP */
