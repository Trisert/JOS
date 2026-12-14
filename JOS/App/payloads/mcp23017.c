/* mcp23017.c - I2C GPIO expander register driver.
 *
 * Flight backend: I2C4 (PD12/PD13), from the OBC V2.0 gerbers. The 7-bit
 * device address is a caller argument because the strap wiring A0-A2 is not
 * fixed in the delivered corpus. No pin-to-chip-select mapping is invented
 * here; callers pass pin numbers and masks.
 *
 * Host seam: bus primitives go through mcp23017_bus_ops_t, as in temp.c.
 * Transfers are bounded, never infinite waits.
 */

#include "mcp23017.h"

#ifndef HOST_UNIT_TEST
#include "main.h"
#include "stm32l4xx_hal.h"

/* Bounded I2C transfer. HAL_I2C_Mem_Write and HAL_I2C_Mem_Read poll I2C
 * status flags with a 100 ms timeout, as the FRAM driver does on hi2c1. No
 * flight task calls this backend yet; task use requires I2C4 IRQ or DMA. */
#define MCP23017_I2C_TIMEOUT_MS 100u

static int flight_write(uint8_t addr, uint8_t reg, uint8_t value)
{
    I2C_HandleTypeDef *bus = &hi2c4;
    uint16_t dev = (uint16_t)((uint16_t)addr << 1); /* HAL takes 8-bit address */
    HAL_StatusTypeDef st = HAL_I2C_Mem_Write(bus, dev, reg,
                                             I2C_MEMADD_SIZE_8BIT,
                                             &value, 1u,
                                             MCP23017_I2C_TIMEOUT_MS);
    return (st == HAL_OK) ? 0 : -1;
}

static int flight_read(uint8_t addr, uint8_t reg, uint8_t *value)
{
    I2C_HandleTypeDef *bus = &hi2c4;
    uint16_t dev = (uint16_t)((uint16_t)addr << 1);
    HAL_StatusTypeDef st = HAL_I2C_Mem_Read(bus, dev, reg,
                                            I2C_MEMADD_SIZE_8BIT,
                                            value, 1u,
                                            MCP23017_I2C_TIMEOUT_MS);
    return (st == HAL_OK) ? 0 : -1;
}
#else
/* Host build: no HAL. Restoring the flight backend leaves a bus that always
 * refuses, so a test that forgets to inject a model fails closed. */
static int flight_write(uint8_t addr, uint8_t reg, uint8_t value)
{
    (void)addr; (void)reg; (void)value;
    return -1;
}

static int flight_read(uint8_t addr, uint8_t reg, uint8_t *value)
{
    (void)addr; (void)reg; (void)value;
    return -1;
}
#endif

static const mcp23017_bus_ops_t flight_ops = {
    .write = flight_write,
    .read  = flight_read,
};

static const mcp23017_bus_ops_t *g_ops = &flight_ops;

/* 0 means unconfigured; a valid address is never 0. */
static uint8_t s_addr;
static uint16_t s_latch;
/* 0 when the cached latch may not match the hardware: a write failed after the
 * chip may have applied it, so the next set_pin would clobber unknown outputs. */
static int s_latch_valid;
/* Direction is read from the device at init and updated only after both IODIR
 * writes succeed. Any partial/failed direction write makes it unknown. */
static uint16_t s_direction;
static int s_direction_valid;

static void forget(void)
{
    s_addr = 0u;
    s_latch = 0u;
    s_latch_valid = 0;
    s_direction = 0u;
    s_direction_valid = 0;
}

#ifdef HOST_UNIT_TEST
void mcp23017_inject_ops(const mcp23017_bus_ops_t *ops)
{
    g_ops = (ops != NULL) ? ops : &flight_ops;
}

void mcp23017_restore_flight_ops(void)
{
    g_ops = &flight_ops;
}
#endif

static int configured(void)
{
    return s_addr != 0u;
}

int mcp23017_init(unsigned int addr)
{
    uint8_t iocon = 0u;
    uint8_t iodira = 0u;
    uint8_t iodirb = 0u;
    uint8_t ipola = 0u;
    uint8_t ipolb = 0u;
    uint8_t olata = 0u;
    uint8_t olatb = 0u;

    /* A failed init must not leave the previous device callable. */
    forget();
    if ((addr < MCP23017_ADDR_MIN) || (addr > MCP23017_ADDR_MAX)) {
        return -1;
    }
    /* Bank 1 moves every register; this driver implements bank 0 only.
     * IOCON sits at 0x05 in bank 1, while 0x0A is OLATA there and cannot
     * reveal the bank bit. 0x05 is GPINTENB in bank 0 and is zero at
     * power-on, so a set bit 7 there is read as bank-1 IOCON.BANK. A bank-0
     * device with GPINTENB.7=1 aliases that value and is refused as well:
     * the probe is fail-closed, not proof of the layout. */
    if (g_ops->read((uint8_t)addr, MCP23017_REG_IOCON_BANK1, &iocon) != 0) {
        return -1;
    }
    if ((iocon & MCP23017_IOCON_BANK) != 0u) {
        return -1;
    }
    /* Cache the real direction as well as the latches. Writing OLAT on an
     * input-only power-on device is not evidence that a pin was driven. */
    if (g_ops->read((uint8_t)addr, MCP23017_REG_IODIRA, &iodira) != 0) {
        return -1;
    }
    if (g_ops->read((uint8_t)addr, MCP23017_REG_IODIRB, &iodirb) != 0) {
        return -1;
    }
    /* Input polarity is expander state that survives an MCU-only warm reset.
     * A non-zero IPOL bit inverts the corresponding GPIO bit, so presenting
     * those reads as samples would report every inverted input as valid.
     * This driver only supports the power-on polarity (0): refuse instead of
     * guessing, and require the caller to clear IPOL out of band and re-init
     * (or to add an explicit inversion contract). */
    if (g_ops->read((uint8_t)addr, MCP23017_REG_IPOLA, &ipola) != 0) {
        return -1;
    }
    if (g_ops->read((uint8_t)addr, MCP23017_REG_IPOLB, &ipolb) != 0) {
        return -1;
    }
    if ((ipola != 0u) || (ipolb != 0u)) {
        return -1;
    }
    /* Warm reset keeps the expander's latches while the MCU forgets them.
     * Seed the cache from the hardware instead of assuming zero. */
    if (g_ops->read((uint8_t)addr, MCP23017_REG_OLATA, &olata) != 0) {
        return -1;
    }
    if (g_ops->read((uint8_t)addr, MCP23017_REG_OLATB, &olatb) != 0) {
        return -1;
    }
    s_direction = (uint16_t)((uint16_t)iodira | ((uint16_t)iodirb << 8));
    s_direction_valid = 1;
    s_latch = (uint16_t)((uint16_t)olata | ((uint16_t)olatb << 8));
    s_latch_valid = 1;
    s_addr = (uint8_t)addr;
    return 0;
}

void mcp23017_close(void)
{
    forget();
}

int mcp23017_set_direction(uint16_t mask)
{
    if (!configured()) {
        return -1;
    }
    /* GPA7/GPB7 are output-only on the MCP23017 (DS20001952 Rev D, 3.5.1). */
    if ((mask & (uint16_t)~MCP23017_INPUT_MASK) != 0u) {
        return -1;
    }
    /* With an unknown latch the OLAT bytes may hold anything: writing IODIR=0
     * for a pin would immediately drive that stale level, so an active-low
     * chip-select could assert. No direction write is safe until a full
     * write_output() (which writes both latches without relying on the cache)
     * or a successful init() restores a known latch. */
    if (!s_latch_valid) {
        return -1;
    }
    if (g_ops->write(s_addr, MCP23017_REG_IODIRA,
                     (uint8_t)(mask & 0xFFu)) != 0) {
        s_direction_valid = 0;
        return -1;
    }
    if (g_ops->write(s_addr, MCP23017_REG_IODIRB,
                     (uint8_t)(mask >> 8)) != 0) {
        /* Port A may have changed while port B kept its old direction. */
        s_direction_valid = 0;
        return -1;
    }
    s_direction = mask;
    s_direction_valid = 1;
    return 0;
}

int mcp23017_write_output(uint16_t value)
{
    if (!configured()) {
        return -1;
    }
    if (g_ops->write(s_addr, MCP23017_REG_OLATA,
                     (uint8_t)(value & 0xFFu)) != 0) {
        /* HAL can report an error after the byte reached the expander, so a
         * failed first transfer also leaves the cache unknown. */
        s_latch_valid = 0;
        return -1;
    }
    if (g_ops->write(s_addr, MCP23017_REG_OLATB,
                     (uint8_t)(value >> 8)) != 0) {
        /* OLATA may already hold the new byte while OLATB still holds the old
         * one: the cache no longer describes the hardware. */
        s_latch_valid = 0;
        return -1;
    }
    s_latch = value;
    s_latch_valid = 1;
    return 0;
}

int mcp23017_read_input(uint16_t *value)
{
    uint8_t a = 0u;
    uint8_t b = 0u;

    if ((value == NULL) || !configured() || !s_direction_valid) {
        return -1;
    }
    /* Reading GPIO while IO7 is an input can corrupt SDA if that pin changes
     * during the transfer (DS20001952 Rev D 3.5.1; Microchip KB 000014776).
     * Masking the returned bit after the transfer is too late. */
    if ((s_direction & MCP23017_OUTPUT_ONLY_MASK) != 0u) {
        return -1;
    }
    if (g_ops->read(s_addr, MCP23017_REG_GPIOA, &a) != 0) {
        return -1;
    }
    if (g_ops->read(s_addr, MCP23017_REG_GPIOB, &b) != 0) {
        return -1;
    }
    /* Report input-capable pins only: output-only GPA7/GPB7 and every pin
     * currently configured as output read as zero in this input snapshot. */
    *value = (uint16_t)(((uint16_t)a | ((uint16_t)b << 8)) & s_direction &
                        MCP23017_INPUT_MASK);
    return 0;
}

int mcp23017_set_pin(int pin, int high)
{
    uint8_t reg;
    uint8_t value;
    uint16_t pin_mask;

    if ((pin < 0) || (pin >= (int)MCP23017_PIN_COUNT) || !configured()) {
        return -1;
    }
    pin_mask = (uint16_t)(1u << pin);
    /* After a failed write the latch/direction caches may not match hardware;
     * refuse rather than clobber outputs or claim an input pin was driven.
     * GPA7/GPB7 must be configured as outputs: with IODIR=1 they are not
     * driven, and the datasheet forbids using them as inputs. */
    if (!s_latch_valid || !s_direction_valid) {
        return -1;
    }
    if ((s_direction & pin_mask) != 0u) {
        return -1;
    }
    if (pin < 8) {
        reg = MCP23017_REG_OLATA;
        value = (uint8_t)s_latch;
        if (high) {
            value = (uint8_t)(value | (uint8_t)(1u << pin));
        } else {
            value = (uint8_t)(value & (uint8_t)~(1u << pin));
        }
    } else {
        reg = MCP23017_REG_OLATB;
        value = (uint8_t)(s_latch >> 8);
        if (high) {
            value = (uint8_t)(value | (uint8_t)(1u << (pin - 8)));
        } else {
            value = (uint8_t)(value & (uint8_t)~(1u << (pin - 8)));
        }
    }
    if (g_ops->write(s_addr, reg, value) != 0) {
        s_latch_valid = 0;  /* the byte may have landed; the cache is unknown */
        return -1;
    }
    if (pin < 8) {
        s_latch = (uint16_t)((s_latch & 0xFF00u) | value);
    } else {
        s_latch = (uint16_t)((s_latch & 0x00FFu) | ((uint16_t)value << 8));
    }
    return 0;
}

int mcp23017_open_drain_set(int pin, int asserted)
{
    uint16_t pin_mask;
    uint8_t bit;
    uint8_t dir;
    uint8_t latch;
    uint8_t dir_reg;
    uint8_t latch_reg;

    if ((pin < 0) || (pin >= (int)MCP23017_PIN_COUNT) || !configured()) {
        return -1;
    }
    /* Releasing an IO7 pin would require IODIR=1, which this driver forbids
     * (see the IO7 guard in set_direction/read_input). */
    if ((pin & 7) == 7) {
        return -1;
    }
    if (!s_latch_valid || !s_direction_valid) {
        return -1;
    }

    pin_mask = (uint16_t)(1u << pin);
    bit = (uint8_t)(1u << (pin & 7));
    dir_reg = (pin < 8) ? MCP23017_REG_IODIRA : MCP23017_REG_IODIRB;
    latch_reg = (pin < 8) ? MCP23017_REG_OLATA : MCP23017_REG_OLATB;
    dir = (uint8_t)(s_direction >> ((pin < 8) ? 0 : 8));
    latch = (uint8_t)(s_latch >> ((pin < 8) ? 0 : 8));

    /* An open-drain output may only sink: never let a stale high latch reach
     * the pin. On assert, clear the latch while the pin is still an input,
     * then change IODIR. On release, change IODIR to input first (releasing
     * the line), then clear any stale latch — clearing it first would briefly
     * drive the line low and assert an active-low reset/CS. */
    if (asserted) {
        if ((latch & bit) != 0u) {
            if (g_ops->write(s_addr, latch_reg, (uint8_t)(latch & (uint8_t)~bit)) != 0) {
                s_latch_valid = 0;  /* the byte may have landed */
                return -1;
            }
            s_latch = (uint16_t)(s_latch & ~pin_mask);
        }
        if ((dir & bit) == 0u) {
            return 0;  /* already an output driving the cleared latch (low) */
        }
        dir = (uint8_t)(dir & (uint8_t)~bit);
        if (g_ops->write(s_addr, dir_reg, dir) != 0) {
            s_direction_valid = 0;  /* one port may have changed */
            return -1;
        }
        s_direction = (uint16_t)(s_direction & ~pin_mask);
        return 0;
    }

    if ((dir & bit) == 0u) {
        dir = (uint8_t)(dir | bit);
        if (g_ops->write(s_addr, dir_reg, dir) != 0) {
            s_direction_valid = 0;
            return -1;
        }
        s_direction = (uint16_t)(s_direction | pin_mask);
    }
    if ((latch & bit) != 0u) {
        if (g_ops->write(s_addr, latch_reg, (uint8_t)(latch & (uint8_t)~bit)) != 0) {
            s_latch_valid = 0;  /* the pin is already released; latch unknown */
            return -1;
        }
        s_latch = (uint16_t)(s_latch & ~pin_mask);
    }
    return 0;
}

int mcp23017_get_pin(int pin, int *high)
{
    uint8_t reg;
    uint8_t value = 0u;

    if ((pin < 0) || (pin >= (int)MCP23017_PIN_COUNT) || (high == NULL) ||
        !configured()) {
        return -1;
    }
    /* GPA7/GPB7 are output-only; they cannot be read as inputs. */
    if ((pin & 7) == 7) {
        return -1;
    }
    /* GPIO reads an output latch for output pins; do not present that as an
     * external input sample. Direction must also be known after every write. */
    if (!s_direction_valid ||
        ((s_direction & (uint16_t)(1u << pin)) == 0u)) {
        return -1;
    }
    /* The selected port's IO7 must be an output before any GPIO read: an
     * input there can corrupt SDA during the transfer (see read_input). */
    if ((s_direction & ((pin < 8) ? 0x0080u : 0x8000u)) != 0u) {
        return -1;
    }
    reg = (pin < 8) ? MCP23017_REG_GPIOA : MCP23017_REG_GPIOB;
    if (g_ops->read(s_addr, reg, &value) != 0) {
        return -1;
    }
    *high = ((value >> (pin & 7)) & 1u) != 0u ? 1 : 0;
    return 0;
}
