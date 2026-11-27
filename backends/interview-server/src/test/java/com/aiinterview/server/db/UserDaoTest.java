package com.aiinterview.server.db;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class UserDaoTest {

    @Test
    void optionalEnumColumnsAreStoredAsNullInsteadOfBlank() {
        // 共享 users / applicants 表：Flask 的 Enum 列遇到空串会在加载整行时抛错
        assertNull(UserDao.blankToNull(""));
        assertNull(UserDao.blankToNull("   "));
        assertNull(UserDao.blankToNull(null));
        assertEquals("male", UserDao.blankToNull(" male "));
    }
}
