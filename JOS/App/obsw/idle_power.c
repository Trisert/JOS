/* Idle-only power entry policy. The target owns the HAL/CMSIS primitive; this
 * module keeps the callable contract host-testable without faking MCU state. */
#include "idle_power.h"

#include <stddef.h>

bool idle_power_enter_once(idle_power_entry_t enter_sleep)
{
    if (enter_sleep == NULL) {
        return false;
    }

    enter_sleep();
    return true;
}
