#ifndef IDLE_POWER_H
#define IDLE_POWER_H

#include <stdbool.h>

/* Target-specific entry primitive supplied by the caller. It must be called
 * from task context (not an ISR) and must return after the interrupt wake so
 * the FreeRTOS idle task can perform deferred cleanup. The caller must keep a
 * periodic tick or another bounded wake source: an interrupt serviced between
 * the wake decision and WFI is otherwise unbounded. */
typedef void (*idle_power_entry_t)(void);

/* Enter the shallow idle Sleep path once through the supplied primitive.
 * Returns false without side effects when no primitive was supplied. A true
 * return means the primitive ran and returned; it is not a power measurement. */
bool idle_power_enter_once(idle_power_entry_t enter_sleep);

#endif /* IDLE_POWER_H */
