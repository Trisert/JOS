/* test_mcp23017.c - behaviour of the MCP23017 register driver.
 *
 * The I2C bus is a scripted model: register values and per-register failure
 * injection. Every test drives the public API only, so a change in register
 * use or in fail-closed behaviour breaks an assertion.
 */
#include "unity.h"
#include "mcp23017.h"
#include <string.h>

#define ADDR 0x20u

static uint8_t regs[256];
static uint8_t fail_read_reg;
static uint8_t fail_write_reg;
static uint8_t land_then_fail_reg;
static uint8_t last_addr;
static uint8_t last_read_reg;
static uint8_t first_read_reg;
static int reads;
static int writes;
static uint8_t write_log_reg[16];
static uint8_t write_log_value[16];
static int write_log_count;

static int fake_write(uint8_t addr, uint8_t reg, uint8_t value)
{
    last_addr = addr;
    if (write_log_count < 16) {
        write_log_reg[write_log_count] = reg;
        write_log_value[write_log_count] = value;
    }
    write_log_count++;
    writes++;
    if (reg == land_then_fail_reg) {
        regs[reg] = value;   /* the byte lands, the transfer still reports an error */
        return -1;
    }
    if (reg == fail_write_reg) {
        return -1;
    }
    regs[reg] = value;
    return 0;
}

static int fake_read(uint8_t addr, uint8_t reg, uint8_t *value)
{
    last_addr = addr;
    last_read_reg = reg;
    if (reads == 0) {
        first_read_reg = reg;
    }
    reads++;
    if (reg == fail_read_reg) {
        return -1;
    }
    *value = regs[reg];
    return 0;
}

static const mcp23017_bus_ops_t fake_ops = {
    .write = fake_write,
    .read  = fake_read,
};

void setUp(void)
{
    memset(regs, 0, sizeof(regs));
    fail_read_reg = 0xFFu;
    fail_write_reg = 0xFFu;
    land_then_fail_reg = 0xFFu;
    last_addr = 0u;
    last_read_reg = 0u;
    first_read_reg = 0u;
    reads = 0;
    writes = 0;
    write_log_count = 0;
    mcp23017_close();
    mcp23017_inject_ops(&fake_ops);
}

void tearDown(void)
{
    mcp23017_close();
    mcp23017_restore_flight_ops();
}

static void init_ok(void)
{
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    reads = 0;
    writes = 0;
}

void test_init_rejects_addresses_outside_strap_range(void)
{
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(MCP23017_ADDR_MIN - 1u));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(MCP23017_ADDR_MAX + 1u));
    TEST_ASSERT_EQUAL_INT(0, reads);
}

void test_init_probes_iocon_and_accepts_bank_zero(void)
{
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(0x27u));
    TEST_ASSERT_EQUAL_INT(7, reads);  /* bank probe + IODIR A/B + IPOL A/B + OLAT A/B */
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_IOCON_BANK1, first_read_reg);
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_OLATB, last_read_reg);
    TEST_ASSERT_EQUAL_UINT8(0x27u, last_addr);
}

void test_init_seeds_latch_from_hardware(void)
{
    /* Warm reset: the expander keeps its output latches, the MCU does not. */
    regs[MCP23017_REG_OLATA] = 0xFFu;
    regs[MCP23017_REG_OLATB] = 0xFFu;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(0u, 0));
    TEST_ASSERT_EQUAL_UINT8(0xFEu, regs[MCP23017_REG_OLATA]);
    TEST_ASSERT_EQUAL_UINT8(0xFFu, regs[MCP23017_REG_OLATB]);
}

void test_init_fails_when_olat_is_unreadable(void)
{
    fail_read_reg = MCP23017_REG_OLATA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0u));
    TEST_ASSERT_EQUAL_INT(0, writes);

    fail_read_reg = MCP23017_REG_OLATB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0u));
    TEST_ASSERT_EQUAL_INT(0, writes);
}

void test_init_fails_when_direction_is_unreadable(void)
{
    fail_read_reg = MCP23017_REG_IODIRA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0u));
    TEST_ASSERT_EQUAL_INT(0, writes);

    fail_read_reg = MCP23017_REG_IODIRB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0u));
    TEST_ASSERT_EQUAL_INT(0, writes);
}

void test_failed_reinit_releases_previous_device(void)
{
    init_ok();
    fail_read_reg = MCP23017_REG_IOCON_BANK1;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(0x21u));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0x00FFu));
    TEST_ASSERT_EQUAL_INT(0, writes);
    fail_read_reg = 0xFFu;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(0x21u));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x0000u));
    TEST_ASSERT_EQUAL_INT(2, writes);
}

void test_init_rejects_runtime_address_above_uint8(void)
{
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(0x120u));
    TEST_ASSERT_EQUAL_INT(0, reads);
}

void test_init_refuses_bank_one_layout(void)
{
    /* Bank 1: IOCON is at 0x05 with BANK set, and 0x0A is OLATA (clear).
     * Reading only 0x0A would wrongly accept this device. */
    regs[MCP23017_REG_IOCON_BANK1] = MCP23017_IOCON_BANK;
    regs[0x0A] = 0u;  /* bank-1 OLATA: BANK bit must not be read here */
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0u));
    TEST_ASSERT_EQUAL_INT(0, writes);
}

void test_bank_probe_refuses_bank_zero_gpintenb_bit7(void)
{
    /* Precondition of the 0x05 probe: 0x05 is GPINTENB in bank 0. A bank-0
     * device whose GPINTENB.7 is set is indistinguishable from bank-1 IOCON
     * with BANK=1, so init refuses it (fail-closed false refusal) rather than
     * guessing the register map. Any other GPINTEN bit remains acceptable. */
    regs[MCP23017_REG_IOCON_BANK1] = MCP23017_IOCON_BANK;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));

    /* Bits 0..6 of the same bank-0 register do not look like IOCON.BANK. */
    regs[MCP23017_REG_IOCON_BANK1] = 0x7Fu;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
}

void test_init_refuses_nonzero_input_polarity(void)
{
    uint16_t value = 0xAAAAu;
    int high = -1;

    /* A warm reset of the MCU alone does not reset the expander: IPOLA/IPOLB
     * written by an earlier boot survive in the chip. Inverted GPIO reads
     * would otherwise look like valid samples, so init must refuse. */
    regs[MCP23017_REG_IPOLA] = 0x01u;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(1u, &high));
    TEST_ASSERT_EQUAL_HEX16(0xAAAAu, value);
    TEST_ASSERT_EQUAL_INT(0, writes);

    regs[MCP23017_REG_IPOLA] = 0u;
    regs[MCP23017_REG_IPOLB] = 0x80u;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_HEX16(0xAAAAu, value);

    /* Both registers zero again: the device becomes usable. */
    regs[MCP23017_REG_IPOLB] = 0u;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
}

void test_init_fails_when_input_polarity_is_unreadable(void)
{
    fail_read_reg = MCP23017_REG_IPOLA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0u));
    TEST_ASSERT_EQUAL_INT(0, writes);

    fail_read_reg = MCP23017_REG_IPOLB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
}

void test_init_refuses_missing_device(void)
{
    fail_read_reg = MCP23017_REG_IOCON_BANK1;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0xFFFFu));
}

void test_operations_refuse_before_init(void)
{
    uint16_t value = 0xABCDu;
    int high = 0;

    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0xFFFFu));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0xFFFFu));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(0u, &high));
    TEST_ASSERT_EQUAL_INT(0, writes);
    TEST_ASSERT_EQUAL_INT(0, reads);
    TEST_ASSERT_EQUAL_HEX16(0xABCDu, value);
}

void test_direction_writes_both_ports_in_little_endian_order(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(0x2543u));
    TEST_ASSERT_EQUAL_UINT8(0x43u, regs[MCP23017_REG_IODIRA]);
    TEST_ASSERT_EQUAL_UINT8(0x25u, regs[MCP23017_REG_IODIRB]);
    TEST_ASSERT_EQUAL_UINT8(ADDR, last_addr);
}

void test_direction_propagates_write_failure(void)
{
    init_ok();
    fail_write_reg = MCP23017_REG_IODIRB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0x2543u));
    TEST_ASSERT_EQUAL_UINT8(0x43u, regs[MCP23017_REG_IODIRA]);
}

void test_output_latches_and_input_merge_ports(void)
{
    uint16_t value = 0u;

    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x1234u));
    TEST_ASSERT_EQUAL_UINT8(0x34u, regs[MCP23017_REG_OLATA]);
    TEST_ASSERT_EQUAL_UINT8(0x12u, regs[MCP23017_REG_OLATB]);

    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    regs[MCP23017_REG_GPIOA] = 0x78u;
    regs[MCP23017_REG_GPIOB] = 0x56u;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_HEX16(0x5678u, value);
}

void test_read_input_refuses_null_and_bus_error(void)
{
    uint16_t value = 0xAAAAu;

    init_ok();
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(NULL));
    fail_read_reg = MCP23017_REG_GPIOA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_HEX16(0xAAAAu, value);

    fail_read_reg = MCP23017_REG_GPIOB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_HEX16(0xAAAAu, value);
}

void test_set_pin_modifies_only_one_latch_byte(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x1A34u));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(3u, 1));
    TEST_ASSERT_EQUAL_UINT8(0x3Cu, regs[MCP23017_REG_OLATA]);
    TEST_ASSERT_EQUAL_UINT8(0x1Au, regs[MCP23017_REG_OLATB]);

    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(11u, 0));
    TEST_ASSERT_EQUAL_UINT8(0x3Cu, regs[MCP23017_REG_OLATA]);
    TEST_ASSERT_EQUAL_UINT8(0x12u, regs[MCP23017_REG_OLATB]);

    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(3u, 0));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(11u, 1));
    TEST_ASSERT_EQUAL_UINT8(0x34u, regs[MCP23017_REG_OLATA]);
    TEST_ASSERT_EQUAL_UINT8(0x1Au, regs[MCP23017_REG_OLATB]);
}

void test_set_pin_rejects_out_of_range_pin(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x1234u));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(MCP23017_PIN_COUNT, 1));
    TEST_ASSERT_EQUAL_INT(2, writes);
}

void test_set_pin_failure_invalidates_cached_latch(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x1234u));
    fail_write_reg = MCP23017_REG_OLATA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(3u, 1));

    /* The byte may have landed: the cache is unknown, so a later pin write
     * refuses instead of clobbering outputs. */
    fail_write_reg = 0xFFu;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(3u, 1));
    TEST_ASSERT_EQUAL_UINT8(0x34u, regs[MCP23017_REG_OLATA]);

    /* A full write re-establishes a known state. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x1234u));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(3u, 1));
    TEST_ASSERT_EQUAL_UINT8(0x3Cu, regs[MCP23017_REG_OLATA]);
}

void test_get_pin_reads_correct_port_and_bit(void)
{
    int high = -1;

    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    regs[MCP23017_REG_GPIOA] = 0x08u;
    regs[MCP23017_REG_GPIOB] = 0x40u;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_get_pin(3u, &high));
    TEST_ASSERT_EQUAL_INT(1, high);
    TEST_ASSERT_EQUAL_INT(0, mcp23017_get_pin(2u, &high));
    TEST_ASSERT_EQUAL_INT(0, high);
    TEST_ASSERT_EQUAL_INT(0, mcp23017_get_pin(14u, &high));
    TEST_ASSERT_EQUAL_INT(1, high);
}

void test_input_only_pins_reject_gpa7_gpb7(void)
{
    int high = 7;

    init_ok();
    /* DS20001952 Rev D: GPA7/GPB7 are output-only on the MCP23017. */
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0x0080u));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0x8000u));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(7, &high));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(15, &high));
    TEST_ASSERT_EQUAL_INT(7, high);
    TEST_ASSERT_EQUAL_INT(0, writes);

    /* Driving them as outputs stays legal once IODIR has made IO7 an output. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(7, 1));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(15, 1));
}

void test_set_pin_refuses_io7_while_still_configured_input(void)
{
    /* Power-on IODIR=0xFF: IO7 is not driven yet. Success here would be a
     * false claim and would leave the pin in the forbidden input state. */
    regs[MCP23017_REG_IODIRA] = 0x80u;
    regs[MCP23017_REG_IODIRB] = 0x80u;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    writes = 0;

    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(7, 1));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(15, 1));
    TEST_ASSERT_EQUAL_INT(0, writes);

    /* Recovering IO7 as an output makes the same requests legal. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(7, 1));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(15, 1));
}

void test_read_input_refuses_when_io7_is_input(void)
{
    uint16_t value = 0u;

    regs[MCP23017_REG_IODIRA] = 0x80u;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    reads = 0;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_INT(0, reads);
    TEST_ASSERT_EQUAL_HEX16(0u, value);

    /* Port B's IO7 is also enough to make the two-port read unsafe. */
    regs[MCP23017_REG_IODIRA] = 0x00u;
    regs[MCP23017_REG_IODIRB] = 0x80u;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    reads = 0;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_INT(0, reads);
}

void test_get_pin_refuses_port_io7_input(void)
{
    int high = 7;

    regs[MCP23017_REG_IODIRA] = 0x81u;   /* GPA0 is an input, GPA7 is not */
    regs[MCP23017_REG_IODIRB] = 0x01u;   /* GPB0 is an input, GPB7 is output */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    reads = 0;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(0u, &high));
    TEST_ASSERT_EQUAL_INT(7, high);
    TEST_ASSERT_EQUAL_INT(0, reads);

    /* Port B is independent: GPA7 input does not block a GPB input read. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_get_pin(8u, &high));
}

void test_read_input_masks_output_only_pins(void)
{
    uint16_t value = 0u;

    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    regs[MCP23017_REG_GPIOA] = 0xFFu;
    regs[MCP23017_REG_GPIOB] = 0xFFu;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_HEX16(MCP23017_INPUT_MASK, value);
}

void test_partial_output_write_invalidates_latch_cache(void)
{
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x1234u));

    fail_write_reg = MCP23017_REG_OLATB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0x00FFu));
    fail_write_reg = 0xFFu;

    /* OLATA now holds 0xFF while the cache says 0x34: the cache is unknown. */
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_UINT8(0xFFu, regs[MCP23017_REG_OLATA]);

    /* A full write re-establishes a known state. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x0000u));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_UINT8(0x01u, regs[MCP23017_REG_OLATA]);
}

void test_set_direction_refuses_outputs_while_latch_is_unknown(void)
{
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x00FFu));

    fail_write_reg = MCP23017_REG_OLATB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0x0000u));
    fail_write_reg = 0xFFu;

    /* Enabling any output now would drive an unknown OLAT byte: with
     * active-low chip-selects that can assert a line the moment IODIR clears.
     * Refuse before touching IODIR. */
    writes = 0;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0x0000u));
    TEST_ASSERT_EQUAL_INT(0, writes);
    TEST_ASSERT_EQUAL_UINT8(0x7Fu, regs[MCP23017_REG_IODIRA]);
    TEST_ASSERT_EQUAL_UINT8(0x7Fu, regs[MCP23017_REG_IODIRB]);

    /* Every IODIR write is refused while the latch is unknown, even one that
     * would not add an input-capable output; a full write_output() is the
     * recovery path. */
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(MCP23017_INPUT_MASK));
    TEST_ASSERT_EQUAL_INT(0, writes);

    /* A full latch write restores a known state and unlocks outputs again. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0xFFFFu));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(0x0000u));
    TEST_ASSERT_EQUAL_UINT8(0x00u, regs[MCP23017_REG_IODIRA]);
    TEST_ASSERT_EQUAL_UINT8(0x00u, regs[MCP23017_REG_IODIRB]);
}

void test_first_byte_lands_then_reports_failure_invalidates_cache(void)
{
    /* Devin review: HAL can fail after the byte reached the expander. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x1234u));

    land_then_fail_reg = MCP23017_REG_OLATA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0x00FFu));
    land_then_fail_reg = 0xFFu;

    TEST_ASSERT_EQUAL_UINT8(0xFFu, regs[MCP23017_REG_OLATA]);
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(3u, 1));
    TEST_ASSERT_EQUAL_UINT8(0xFFu, regs[MCP23017_REG_OLATA]);

    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x0000u));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(3u, 1));
    TEST_ASSERT_EQUAL_UINT8(0x08u, regs[MCP23017_REG_OLATA]);
}

void test_pin_arguments_are_not_truncated(void)
{
    int high = 7;

    init_ok();
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(256, 1));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(256, &high));
    TEST_ASSERT_EQUAL_INT(7, high);
    TEST_ASSERT_EQUAL_INT(0, writes);
}

void test_get_pin_refuses_bad_arguments_and_bus_error(void)
{
    int high = 7;

    init_ok();
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(MCP23017_PIN_COUNT, &high));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(0u, NULL));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    fail_read_reg = MCP23017_REG_GPIOB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(8u, &high));
    TEST_ASSERT_EQUAL_INT(7, high);
}

void test_close_disables_all_operations(void)
{
    uint16_t value = 0u;

    init_ok();
    mcp23017_close();
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0xFFFFu));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_INT(0, writes);
    TEST_ASSERT_EQUAL_INT(0, reads);
}

void test_set_pin_refuses_pin_configured_as_input(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_UINT8(0u, regs[MCP23017_REG_OLATA]);
}

void test_partial_direction_write_invalidates_direction_until_recovery(void)
{
    init_ok();
    fail_write_reg = MCP23017_REG_IODIRB;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0x0000u));
    fail_write_reg = 0xFFu;

    /* IODIRA may have changed while IODIRB stayed behind: no pin direction is
     * trustworthy until both writes succeed again. */
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_UINT8(0u, regs[MCP23017_REG_OLATA]);

    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(0x0000u));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_UINT8(1u, regs[MCP23017_REG_OLATA]);
}

void test_first_direction_write_failure_invalidates_direction_until_recovery(void)
{
    init_ok();
    fail_write_reg = MCP23017_REG_IODIRA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0x0000u));
    fail_write_reg = 0xFFu;

    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_UINT8(0u, regs[MCP23017_REG_OLATA]);

    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(0x0000u));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_UINT8(1u, regs[MCP23017_REG_OLATA]);
}

void test_get_pin_refuses_output_pin(void)
{
    int high = 7;

    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(0x0000u));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_get_pin(0u, &high));
    TEST_ASSERT_EQUAL_INT(7, high);
}

void test_read_input_masks_pins_configured_as_outputs(void)
{
    uint16_t value = 0xAAAAu;

    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(0x0001u));
    regs[MCP23017_REG_GPIOA] = 0xFFu;
    regs[MCP23017_REG_GPIOB] = 0x00u;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_read_input(&value));
    TEST_ASSERT_EQUAL_HEX16(0x0001u, value);
}

void test_init_seeds_direction_from_hardware(void)
{
    regs[MCP23017_REG_IODIRA] = 0x01u;
    regs[MCP23017_REG_IODIRB] = 0x00u;
    init_ok();

    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(0u, 1));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_pin(1u, 1));
    TEST_ASSERT_EQUAL_UINT8(0x02u, regs[MCP23017_REG_OLATA]);
}

void test_flight_backend_fails_closed_in_host_build(void)
{
    mcp23017_restore_flight_ops();
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0xFFFFu));
}


/* --- open-drain emulation (YMINUS-REQ-018/020) ------------------------- */

void test_open_drain_assert_drives_low_without_driving_high(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    writes = 0;
    write_log_count = 0;
    TEST_ASSERT_EQUAL_INT(0, mcp23017_open_drain_set(2, 1));

    /* Latch already 0: only the direction byte changes. */
    TEST_ASSERT_EQUAL_INT(1, writes);
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_IODIRA, write_log_reg[0]);
    TEST_ASSERT_EQUAL_UINT8(0x7Bu, regs[MCP23017_REG_IODIRA]);
    TEST_ASSERT_EQUAL_UINT8(0x00u, regs[MCP23017_REG_OLATA]);
}

void test_open_drain_assert_clears_stale_high_latch_before_enabling_output(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x0004u)); /* pin 2 high while input */
    writes = 0;
    write_log_count = 0;

    TEST_ASSERT_EQUAL_INT(0, mcp23017_open_drain_set(2, 1));

    /* Order matters: OLATA must be 0 before IODIR makes the pin an output,
     * otherwise the expander would briefly drive the open-drain net high. */
    TEST_ASSERT_EQUAL_INT(2, writes);
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_OLATA, write_log_reg[0]);
    TEST_ASSERT_EQUAL_UINT8(0x00u, write_log_value[0]);
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_IODIRA, write_log_reg[1]);
    TEST_ASSERT_EQUAL_UINT8(0x7Bu, write_log_value[1]);
}

void test_open_drain_release_rewrites_only_the_selected_port_direction(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(0x0000u)); /* all outputs */
    writes = 0;
    write_log_count = 0;

    TEST_ASSERT_EQUAL_INT(0, mcp23017_open_drain_set(3, 0));

    TEST_ASSERT_EQUAL_INT(1, writes);
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_IODIRA, write_log_reg[0]);
    TEST_ASSERT_EQUAL_UINT8(0x08u, regs[MCP23017_REG_IODIRA]);
    /* Port B and every other port-A bit keep their direction. */
    TEST_ASSERT_EQUAL_UINT8(0x00u, regs[MCP23017_REG_IODIRB]);
}

void test_open_drain_release_clears_stale_latch_while_still_input(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x0100u)); /* pin 8 high while input */
    writes = 0;
    write_log_count = 0;

    TEST_ASSERT_EQUAL_INT(0, mcp23017_open_drain_set(8, 0));

    /* Already released: only the stale latch is cleared, no IODIR write. */
    TEST_ASSERT_EQUAL_INT(1, writes);
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_OLATB, write_log_reg[0]);
    TEST_ASSERT_EQUAL_UINT8(0x00u, regs[MCP23017_REG_OLATB]);
    TEST_ASSERT_EQUAL_UINT8(0x7Fu, regs[MCP23017_REG_IODIRB]);
}

void test_open_drain_refuses_io7_on_both_ports(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(7, 1));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(15, 1));
    TEST_ASSERT_EQUAL_INT(0, writes);
}

void test_open_drain_refuses_before_init_and_with_unknown_caches(void)
{
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(0, 1));

    init_ok();
    fail_write_reg = MCP23017_REG_OLATA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_write_output(0u));
    fail_write_reg = 0xFFu;
    writes = 0;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(0, 1));
    TEST_ASSERT_EQUAL_INT(0, writes);

    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    fail_write_reg = MCP23017_REG_IODIRA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_direction(0x0000u));
    fail_write_reg = 0xFFu;
    writes = 0;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(0, 1));
    TEST_ASSERT_EQUAL_INT(0, writes);
}

void test_open_drain_assert_failure_never_enables_the_output(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x0001u)); /* pin 0 latch high */
    writes = 0;
    fail_write_reg = MCP23017_REG_OLATA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(0, 1));

    /* The failing OLAT write may have landed or not, but IODIR was not
     * touched: the pin is still an input, so it cannot drive high. */
    TEST_ASSERT_EQUAL_UINT8(0x7Fu, regs[MCP23017_REG_IODIRA]);
    TEST_ASSERT_EQUAL_INT(1, writes); /* only the failed OLATA attempt */
    fail_write_reg = 0xFFu;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(0, 1)); /* latch unknown */
}

void test_open_drain_direction_failure_invalidates_direction(void)
{
    init_ok();
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(MCP23017_INPUT_MASK));
    fail_write_reg = MCP23017_REG_IODIRA;
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(0, 1));
    fail_write_reg = 0xFFu;

    TEST_ASSERT_EQUAL_INT(-1, mcp23017_open_drain_set(0, 1));
    TEST_ASSERT_EQUAL_INT(-1, mcp23017_set_pin(1, 1));

    /* A full known-state recovery restores operation. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_init(ADDR));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_open_drain_set(0, 1));
}


void test_open_drain_release_from_output_high_never_pulses_low(void)
{
    init_ok();
    /* Pin 0 is an output driving high (the unsafe state an external caller
     * could leave behind). Release must make it an input BEFORE clearing the
     * latch, so the line is never pulled low on the way out. */
    TEST_ASSERT_EQUAL_INT(0, mcp23017_set_direction(0x7F7Eu));
    TEST_ASSERT_EQUAL_INT(0, mcp23017_write_output(0x0001u));
    writes = 0;
    write_log_count = 0;

    TEST_ASSERT_EQUAL_INT(0, mcp23017_open_drain_set(0, 0));

    TEST_ASSERT_EQUAL_INT(2, writes);
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_IODIRA, write_log_reg[0]);
    TEST_ASSERT_EQUAL_UINT8(0x7Fu, write_log_value[0]);
    TEST_ASSERT_EQUAL_UINT8(MCP23017_REG_OLATA, write_log_reg[1]);
    TEST_ASSERT_EQUAL_UINT8(0x00u, write_log_value[1]);
}
