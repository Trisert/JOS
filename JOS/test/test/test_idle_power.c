#include "unity.h"

#include "idle_power.h"

static unsigned int s_entries;
static unsigned int s_other_entries;

static void count_entry(void)
{
    ++s_entries;
}

static void count_other_entry(void)
{
    ++s_other_entries;
}

void setUp(void)
{
    s_entries = 0U;
    s_other_entries = 0U;
}

void tearDown(void)
{
}

void test_idle_power_refuses_missing_entry(void)
{
    TEST_ASSERT_FALSE(idle_power_enter_once(NULL));
    TEST_ASSERT_EQUAL_UINT(0U, s_entries);
}

void test_idle_power_enters_once_and_returns_after_wake(void)
{
    TEST_ASSERT_TRUE(idle_power_enter_once(count_entry));
    TEST_ASSERT_EQUAL_UINT(1U, s_entries);
}

void test_idle_power_has_no_hidden_latch_between_idle_iterations(void)
{
    TEST_ASSERT_TRUE(idle_power_enter_once(count_entry));
    TEST_ASSERT_TRUE(idle_power_enter_once(count_entry));
    TEST_ASSERT_EQUAL_UINT(2U, s_entries);
}

void test_idle_power_uses_the_supplied_primitive_each_call(void)
{
    /* A cached function pointer would make the second call hit the first one. */
    TEST_ASSERT_TRUE(idle_power_enter_once(count_entry));
    TEST_ASSERT_TRUE(idle_power_enter_once(count_other_entry));
    TEST_ASSERT_EQUAL_UINT(1U, s_entries);
    TEST_ASSERT_EQUAL_UINT(1U, s_other_entries);
}
