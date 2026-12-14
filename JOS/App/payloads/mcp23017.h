/* mcp23017.h - I2C GPIO expander used for payload/subsystem chip-selects.
 *
 * The MCP23017 datasheet fixes the register map (bank 0, the power-on
 * default). The I2C address is set by straps A0-A2 and is NOT fixed by the
 * shipped corpus: the caller must supply a validated 7-bit address, and
 * the driver refuses to operate until then (AGENTS.md section 1 and 4).
 *
 * This module owns the expander register state. The mapping from its 16
 * output pins to individual chip-selects is an ICD decision and is kept
 * outside this driver. It is NOT internally thread/ISR safe: before the first
 * flight caller, exactly one task must own every public call (including init
 * and close), with an external mutex if another task could use the driver.
 */
#ifndef MCP23017_H
#define MCP23017_H

#include <stddef.h>
#include <stdint.h>

/* 7-bit I2C address range selected by straps A0-A2 (DS20001952 Rev D, 3.1). */
#define MCP23017_ADDR_MIN 0x20u
#define MCP23017_ADDR_MAX 0x27u

/* GPA7 and GPB7 are output-only on the MCP23017 (DS20001952 Rev D, Table 2-1
 * and 3.5.1); IO7 must stay an output. Reading them as inputs can corrupt SDA. */
#define MCP23017_INPUT_MASK 0x7F7Fu
/* IO7 of each port (bits 7 and 15). These must stay outputs; a GPIO read
 * while either is an input can corrupt SDA. */
#define MCP23017_OUTPUT_ONLY_MASK 0x8080u

/* Bank 0 register addresses, power-on default (MCP23017 datasheet). */
#define MCP23017_REG_IODIRA 0x00u
#define MCP23017_REG_IODIRB 0x01u
#define MCP23017_REG_IPOLA  0x02u
#define MCP23017_REG_IPOLB  0x03u
#define MCP23017_REG_GPIOA  0x12u
#define MCP23017_REG_GPIOB  0x13u
#define MCP23017_REG_OLATA  0x14u
#define MCP23017_REG_OLATB  0x15u
/* BANK=1 moves IOCON to 0x05/0x15 (MCP23017 datasheet, register map).
 * Reading 0x05 is a read-only way to tell the two maps apart: it is IOCON
 * with BANK=1, and GPINTENB (zero at power-on) with BANK=0. Reading 0x0A
 * cannot distinguish them because it is OLATA in bank 1. A bank-0 device
 * with GPINTENB.7=1 aliases the same value, so it is refused too: a
 * deliberate fail-closed false refusal, recorded in docs/api/mcp23017.md. */
#define MCP23017_REG_IOCON_BANK1 0x05u

#define MCP23017_PIN_COUNT 16u

/* IOCON.BANK = 1 moves the registers into bank 1; that layout is not
 * supported here, so init refuses such a device. */
#define MCP23017_IOCON_BANK 0x80u

/* Bus primitive. Returns 0 on success, negative on failure.
 * addr is the 7-bit address; the flight backend shifts it for HAL. */
typedef int (*mcp23017_write_fn)(uint8_t addr, uint8_t reg, uint8_t value);
typedef int (*mcp23017_read_fn)(uint8_t addr, uint8_t reg, uint8_t *value);

typedef struct {
    mcp23017_write_fn write;
    mcp23017_read_fn read;
} mcp23017_bus_ops_t;

/* Probe the device, seed direction from IODIR, check input polarity and seed
 * the output cache from OLAT, then latch its address. Refuses an out-of-range
 * address (no truncation), a missing device, a bank-1 device, unreadable state,
 * or a non-zero IPOLA/IPOLB: input polarity survives an MCU-only warm reset, and
 * inverted GPIO reads would otherwise be presented as valid samples. Clear IPOL
 * out of band (or add an explicit inversion contract) before retrying. A failed
 * init leaves the driver deconfigured: earlier address and caches are dropped
 * first. Power-on IODIR is 0xFF, so the seeded direction is all-input;
 * set_direction() must make a pin an output before set_pin() will drive it. */
int mcp23017_init(unsigned int addr);

/* Forget the address and cached direction/latch. Every operation refuses until
 * init succeeds again. */
void mcp23017_close(void);

/* 1 = input, 0 = output, bit n = pin n. Refuses an input request on GPA7/GPB7,
 * which are output-only. Refuses every call while the latch cache is unknown:
 * writing IODIR=0 then would drive a stale OLAT level and could assert an
 * active-low chip-select. A full write_output() or a successful init() restores
 * a known latch and unlocks direction changes. A partial/failed write
 * invalidates the direction cache; dependent operations refuse until both IODIR
 * writes succeed. */
int mcp23017_set_direction(uint16_t mask);

/* Write both output latches (bit n = pin n). This is two separate I2C writes,
 * NOT an atomic 16-pin update: a transient mixed old/new state is possible and
 * any failure invalidates the latch cache. Callers must account for that when
 * assigning chip-selects across ports. A full successful write also restores a
 * known latch after a failure, re-enabling set_pin() and set_direction(). */
int mcp23017_write_output(uint16_t value);

/* Read both GPIO ports and mask output-only pins plus pins configured as
 * outputs. Requires a known direction and refuses before the bus transfer if
 * either port's IO7 is configured as input, because that read can corrupt
 * SDA (DS20001952 Rev D 3.5.1; Microchip KB 000014776). Output is written only
 * on success. */
int mcp23017_read_input(uint16_t *value);

/* Modify one output pin without disturbing the other latch byte. Refuses when
 * direction/latch are unknown or when the selected pin is configured input.
 * GPA7/GPB7 must be configured as outputs (IODIR=0) before they can be driven;
 * they cannot be used as inputs. */
int mcp23017_set_pin(int pin, int high);

/* Read one input pin; *high is written only on success. Refuses GPA7/GPB7,
 * unknown direction and pins configured as outputs (GPIO would return the
 * output latch, not an external input sample). */
int mcp23017_get_pin(int pin, int *high);

/* Open-drain emulation for a line that must only sink current (NRST_EPS,
 * NRST_AOCS, CS_CLOUD per YMINUS-REQ-018/020). The MCP23017 has push-pull
 * outputs, so the line is driven low as an output with OLAT=0 and released by
 * returning the pin to input (Hi-Z); the external pull-up then defines high.
 *
 * asserted != 0: clear OLAT for the pin first, then make it an output. The
 *                 order prevents a one-byte window in which a stale high
 *                 latch reaches the net.
 * asserted == 0: make the pin an input first (release the line), then clear
 *                 any stale high latch. Clearing the latch first would briefly
 *                 drive the line low and assert an active-low reset/CS.
 *
 * IODIR is per port: the call rewrites exactly one port's IODIR byte and
 * preserves the other seven bits. Refuses GPA7/GPB7 (release would require
 * them to be inputs, which this driver forbids), unconfigured or unknown
 * direction/latch, and any bus failure invalidates the affected cache.
 * The caller still owns the pin-to-signal mapping (ICD decision). */
int mcp23017_open_drain_set(int pin, int asserted);

#ifdef HOST_UNIT_TEST
/* Replace the I2C4 HAL backend with a scripted bus model. */
void mcp23017_inject_ops(const mcp23017_bus_ops_t *ops);
void mcp23017_restore_flight_ops(void);
#endif

#endif /* MCP23017_H */
